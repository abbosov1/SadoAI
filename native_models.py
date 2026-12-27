"""Optional, isolated local inference. Keep only one large checkpoint in memory."""
import gc
from io import BytesIO
import json
import math
import os
from pathlib import Path
import threading

import numpy as np

BASE = Path(__file__).resolve().parent
CHECKPOINTS = {
    "uz": ("qirol4006/Whisper-3-turbo-uzbek", "7717d9863f37510c54a088d090e6edab09baeae2"),
    "khorezm": ("ruzikajon/xorazm-whisper-turbo", "9e9a8425adde99f4e86d4df3bbfae68b4d025517"),
    "voice": ("k2-fsa/OmniVoice", "3fc979d1cd72492cd679c5ac2611e0d7ac047ba1"),
}


def checkpoint(key):
    from huggingface_hub import snapshot_download
    repo, revision = CHECKPOINTS[key]
    return snapshot_download(repo, revision=revision, max_workers=2, allow_patterns=[
        "config.json", "model.safetensors", "generation_config.json", "processor_config.json",
        "tokenizer.json", "tokenizer_config.json", "chat_template.jinja",
        "audio_tokenizer/config.json", "audio_tokenizer/model.safetensors",
        "audio_tokenizer/preprocessor_config.json", "audio_tokenizer/LICENSE"
    ])


def pauses(x, rate=16000):
    start = 0
    while start < len(x):
        end = min(len(x), start+rate*22)
        if end < len(x):
            # Avoid cutting mid-word. Prefer the last quiet 80 ms within the search range.
            frames = x[end-rate*4:end].reshape(-1, 1280)
            energy = (frames**2).mean(axis=1)
            quiet = np.flatnonzero(energy <= max(energy.min()*1.2, 1e-7))
            end = end-rate*4+int(quiet[-1])*1280+640
        yield start, end
        start = end


class LocalModels:
    def __init__(self, device="auto"):
        import torch
        self.torch = torch
        self.lock = threading.Lock()
        self.active = self.model = self.processor = None
        self.prompts = {}
        torch.set_num_threads(max(1, min(6, (os.cpu_count() or 2)-1)))
        self.device = "cuda" if device != "cpu" and torch.cuda.is_available() else "cpu"
        if self.device == "cuda" and device == "auto":
            if torch.cuda.mem_get_info()[0] < 3000*1024**2:
                self.device = "cpu"
        self.fallback = False

    def status(self):
        name = self.torch.cuda.get_device_name(0) if self.device == "cuda" else "CPU"
        return {"device": name, "active": self.active, "fallback": self.fallback}

    def clear(self):
        self.active = self.model = self.processor = None
        self.prompts.clear()
        gc.collect()
        if self.torch.cuda.is_available():
            self.torch.cuda.empty_cache()

    def load(self, key):
        if self.active == key:
            return
        self.clear()
        torch = self.torch
        path = checkpoint(key)
        dtype = torch.float32
        if self.device == "cuda":
            dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
        if key == "voice":
            from omnivoice import OmniVoice
            self.model = OmniVoice.from_pretrained(path, device_map=self.device, dtype=dtype, load_asr=False)
        else:
            from transformers import WhisperForConditionalGeneration, WhisperProcessor
            self.processor = WhisperProcessor.from_pretrained(path, local_files_only=True)
            self.model = WhisperForConditionalGeneration.from_pretrained(
                path, local_files_only=True, use_safetensors=True, dtype=dtype,
                device_map=self.device, attn_implementation="sdpa")
        self.model.eval()
        self.active = key

    def execute(self, operation, *args):
        with self.lock, self.torch.inference_mode():
            try:
                return operation(*args)
            except self.torch.cuda.OutOfMemoryError:
                if self.device != "cuda":
                    raise
            # Retry outside the exception handler so the traceback no longer
            # holds device tensors. Stay on CPU for subsequent requests.
            self.clear()
            self.device, self.fallback = "cpu", True
            return operation(*args)

    def hear(self, pcm, region="general", context=""):
        if region not in ("general", "tashkent", "fergana", "khorezm"):
            raise ValueError("region")
        if not isinstance(context, str) or len(context)>160 or len(pcm)%4 or not 0<len(pcm)<=60*16000*4:
            raise ValueError("input")
        x=np.frombuffer(pcm, dtype="<f4").copy()
        if not np.isfinite(x).all() or np.max(np.abs(x))>2:
            raise ValueError("samples")
        key = "khorezm" if region == "khorezm" else "uz"
        self.load(key)
        decoder = self.processor
        opts = dict(language="uz", task="transcribe", num_beams=4 if self.device=="cuda" else 3,
                    do_sample=False, max_new_tokens=300, no_repeat_ngram_size=6,
                    return_timestamps=False)
        if context.strip():
            prompt=decoder.get_prompt_ids(context.strip(), return_tensors="pt")
            opts["prompt_ids"]=prompt[:48].to(self.device)
        chunks=[]
        for start,end in pauses(x):
            part=x[start:end]
            if len(part)<2000 or np.mean(part**2)<1e-7:
                continue
            features=decoder(part,sampling_rate=16000,return_tensors="pt",return_attention_mask=True)
            generated=self.model.generate(
                input_features=features.input_features.to(device=self.device,dtype=self.model.dtype),
                attention_mask=features.attention_mask.to(self.device),**opts)
            result=decoder.batch_decode(generated,skip_special_tokens=True)[0].strip()
            if result:
                chunks.append({"text":result,"timestamp":[start/16000,end/16000]})
        return dict(chunks=chunks,text=" ".join(c["text"] for c in chunks),**self.status())

    def speak(self, text, voice, speed=1., steps=32):
        if not isinstance(text,str) or not 0<len(text.strip())<=220 or voice not in ("nilufar_uz","jasur_uz"):
            raise ValueError("text/voice")
        if not math.isfinite(speed) or not .7<=speed<=1.3 or steps not in (16,24,32,40):
            raise ValueError("speed/steps")
        import soundfile as sf
        from omnivoice.models.omnivoice import OmniVoiceGenerationConfig
        self.load("voice")
        if voice not in self.prompts:
            profile=json.loads((BASE/"voices/registry.json").read_text())[voice]
            ref=(BASE/profile["audio_path"]).resolve()
            if not ref.is_relative_to(BASE/"voices") or not ref.is_file():
                raise ValueError("voice")
            pcm,sr=sf.read(ref,dtype="float32",always_2d=True)
            self.prompts[voice]=self.model.create_voice_clone_prompt(
                ref_audio=(pcm.mean(axis=1),sr),ref_text=profile["ref_text"])
        audio=self.model.generate(text=text.strip(),language="uz",speed=speed,
            generation_config=OmniVoiceGenerationConfig(num_step=steps,guidance_scale=2.),
            voice_clone_prompt=self.prompts[voice])[0]
        if hasattr(audio, "detach"):
            audio=audio.detach().float().cpu().numpy()
        wave=np.asarray(audio,dtype=np.float32).reshape(-1)
        if not 2000<=len(wave)<=24000*90 or not np.isfinite(wave).all():
            raise RuntimeError("invalid waveform")
        peak=np.max(np.abs(wave))
        if peak<.0001:
            raise RuntimeError("silent waveform")
        out=BytesIO()
        sf.write(out,wave*(.94/peak),24000,format="WAV",subtype="PCM_16")
        return out.getvalue()
