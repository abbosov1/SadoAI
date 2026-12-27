"""
Unified Multi-Speaker Trilingual Speech Synthesizer (Text2Speech).
Routes each language to its highest-realism specialist neural engine:
- Uzbek ('uz'): ResembleAI Chatterbox fine-tuned for Uzbek (Abduqayum/uzbek-tts-natural-speech-chatterbox)
- Russian ('ru'): Misha24-10/F5-TTS_RUSSIAN (5,000+ hrs) + RUAccent automatic word stress placement
- English ('en'): Misha24-10/F5-TTS_RUSSIAN (420+ hrs English) or custom fine-tuned F5-TTS checkpoint
Includes 6GB-VRAM smart device swapping so RTX 3060 runs all engines smoothly without OOM.
"""

import random
import re
import sys
import threading
import time
from pathlib import Path
from typing import Callable, Optional, Tuple, Union

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import librosa
import numpy as np
import soundfile as sf
import torch

from config import (
    CHATTERBOX_UZ_DIR,
    CHECKPOINTS_DIR,
    DEFAULT_ENGINE,
    DEFAULT_NFE_STEP,
    DEFAULT_SPEED,
    DEVICE,
    EN_F5_DIR,
    HF_BASE_MODEL_ID,
    HF_CHATTERBOX_BASE_ID,
    HF_CHATTERBOX_UZ_ID,
    HF_OMNIVOICE_ID,
    HF_RUSSIAN_MODEL_ID,
    KOKORO_DIR,
    KOKORO_MODEL_URL,
    KOKORO_VOICES_URL,
    OUTPUT_DIR,
    RU_F5_DIR,
    SAMPLE_RATE,
    TARGET_RMS,
)
from normalizer.trilingual import detect_language, normalize_text
from voices.voice_manager import VoiceManager


def _install_perth_shim_if_needed():
    """Ensures Chatterbox initializes cleanly even if resemble-perth pkg_resources is absent."""
    try:
        import perth
        if getattr(perth, "PerthImplicitWatermarker", None) is None:
            class _NoOpWatermarker:
                def apply_watermark(self, wav, sample_rate=None):
                    return wav

            perth.PerthImplicitWatermarker = _NoOpWatermarker
    except ImportError:
        pass


class Text2SpeechEngine:
    def __init__(
        self,
        model_name_or_path: Optional[str] = None,
        vocab_path: Optional[str] = None,
        device: Optional[str] = None,
    ):
        self.device = device or DEVICE
        self.custom_model_path = (
            str(Path(model_name_or_path).resolve())
            if model_name_or_path and Path(model_name_or_path).exists()
            else None
        )
        self.vocab_path = vocab_path
        self.voice_manager = VoiceManager()

        # Specialist backends (loaded lazily and swapped cleanly on 6GB GPUs)
        self._omnivoice = None
        self._omnivoice_prompt_cache: dict = {}
        self._kokoro = None
        self._chatterbox_uz = None
        self._f5_ru = None
        self._f5_en = None
        self._f5_custom = None
        self._ru_accent = None
        self._active_cuda_backend: Optional[str] = None
        self._synth_lock = threading.Lock()

        # Pre-load Russian/English or custom checkpoint upfront for immediate readiness
        if self.custom_model_path:
            self._ensure_custom_f5_loaded()

    # ---------------------- Backend Loaders & VRAM Swap ---------------------- #
    def _move_backend_to(self, backend_name: str, target_device: str):
        if backend_name == "omnivoice" and self._omnivoice is not None:
            self._omnivoice.to(target_device)
        elif backend_name == "uz_chatterbox" and self._chatterbox_uz is not None:
            self._chatterbox_uz.t3.to(target_device)
            self._chatterbox_uz.s3gen.to(target_device)
            self._chatterbox_uz.ve.to(target_device)
            if getattr(self._chatterbox_uz, "conds", None) is not None:
                self._chatterbox_uz.conds.to(target_device)
            self._chatterbox_uz.device = target_device
        elif backend_name == "ru_f5" and self._f5_ru is not None:
            self._f5_ru.ema_model.to(target_device)
            self._f5_ru.vocoder.to(target_device)
            self._f5_ru.device = target_device
        elif backend_name == "en_f5" and self._f5_en is not None:
            self._f5_en.ema_model.to(target_device)
            self._f5_en.vocoder.to(target_device)
            self._f5_en.device = target_device
        elif backend_name == "custom_f5" and self._f5_custom is not None:
            self._f5_custom.ema_model.to(target_device)
            self._f5_custom.vocoder.to(target_device)
            self._f5_custom.device = target_device

    def _activate_backend(self, backend_name: str):
        """Keeps at most one heavy neural model on CUDA at a time to fit 6GB VRAM comfortably."""
        if self.device != "cuda":
            return
        if self._active_cuda_backend == backend_name:
            return
        if self._active_cuda_backend is not None:
            self._move_backend_to(self._active_cuda_backend, "cpu")
            torch.cuda.empty_cache()
        self._move_backend_to(backend_name, "cuda")
        self._active_cuda_backend = backend_name

    def _ensure_omnivoice_loaded(self):
        if self._omnivoice is not None:
            return
        from omnivoice import OmniVoice

        if self.device == "cuda" and self._active_cuda_backend is not None:
            self._move_backend_to(self._active_cuda_backend, "cpu")
            self._active_cuda_backend = None
            torch.cuda.empty_cache()

        print(f"[SadoAI] Loading OmniVoice ({HF_OMNIVOICE_ID}) on {self.device}...")
        if self.device == "cuda":
            torch.backends.cuda.preferred_blas_library("cublaslt")
            dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
        else:
            dtype = torch.float32
        self._omnivoice = OmniVoice.from_pretrained(
            HF_OMNIVOICE_ID,
            device_map=self.device,
            dtype=dtype,
            load_asr=False,
        )
        self._omnivoice.eval()
        if self.device == "cuda":
            self._active_cuda_backend = "omnivoice"
        print("[SadoAI] OmniVoice loaded successfully.")

    def _ensure_kokoro_loaded(self):
        if self._kokoro is not None:
            return
        import urllib.request
        from kokoro_onnx import Kokoro

        KOKORO_DIR.mkdir(parents=True, exist_ok=True)
        model_path = KOKORO_DIR / "kokoro-v1.0.onnx"
        voices_path = KOKORO_DIR / "voices-v1.0.bin"

        if not model_path.exists():
            print(f"[SadoAI] Downloading Kokoro-82M ONNX model to {model_path}...")
            urllib.request.urlretrieve(KOKORO_MODEL_URL, str(model_path))
        if not voices_path.exists():
            print(f"[SadoAI] Downloading Kokoro-82M voices pack to {voices_path}...")
            urllib.request.urlretrieve(KOKORO_VOICES_URL, str(voices_path))

        print("[SadoAI] Loading Kokoro-82M ONNX engine...")
        self._kokoro = Kokoro(str(model_path), str(voices_path))
        print("[SadoAI] Kokoro-82M ONNX loaded successfully.")

    def _ensure_chatterbox_uz_loaded(self):
        if self._chatterbox_uz is not None:
            return
        from huggingface_hub import hf_hub_download
        from safetensors.torch import load_file

        _install_perth_shim_if_needed()
        from chatterbox.tts import ChatterboxTTS, Conditionals
        from chatterbox.models.s3gen import S3Gen
        from chatterbox.models.t3 import T3
        from chatterbox.models.t3.modules.t3_config import T3Config
        from chatterbox.models.tokenizers import EnTokenizer
        from chatterbox.models.voice_encoder import VoiceEncoder

        CHATTERBOX_UZ_DIR.mkdir(parents=True, exist_ok=True)
        for fname in ("ve.safetensors", "s3gen.safetensors", "conds.pt"):
            if not (CHATTERBOX_UZ_DIR / fname).exists():
                hf_hub_download(HF_CHATTERBOX_BASE_ID, fname, local_dir=str(CHATTERBOX_UZ_DIR))
        for fname in ("t3_finetuned_merged.safetensors", "tokenizer.json"):
            if not (CHATTERBOX_UZ_DIR / fname).exists():
                hf_hub_download(HF_CHATTERBOX_UZ_ID, fname, local_dir=str(CHATTERBOX_UZ_DIR))

        print(f"[Text2Speech] Loading Chatterbox Uzbek on {self.device}...")
        ve = VoiceEncoder()
        ve.load_state_dict(load_file(str(CHATTERBOX_UZ_DIR / "ve.safetensors")))
        ve.eval()

        s3gen = S3Gen()
        s3gen.load_state_dict(load_file(str(CHATTERBOX_UZ_DIR / "s3gen.safetensors")), strict=False)
        s3gen.eval()

        t3_state = load_file(str(CHATTERBOX_UZ_DIR / "t3_finetuned_merged.safetensors"))
        hp = T3Config.english_only()
        hp.text_tokens_dict_size = t3_state["text_emb.weight"].shape[0]
        t3 = T3(hp=hp)
        missing, _ = t3.load_state_dict(t3_state, strict=False)
        if missing:
            raise RuntimeError(f"Missing Chatterbox Uzbek T3 keys: {missing[:5]}")
        t3.eval()

        tok = EnTokenizer(str(CHATTERBOX_UZ_DIR / "tokenizer.json"))
        conds = Conditionals.load(CHATTERBOX_UZ_DIR / "conds.pt", map_location="cpu")

        self._chatterbox_uz = ChatterboxTTS(t3, s3gen, ve, tok, "cpu", conds=conds)
        print("[Text2Speech] Chatterbox Uzbek loaded successfully.")

    def _ensure_ru_accent_loaded(self):
        if self._ru_accent is not None:
            return
        from ruaccent import RUAccent

        print("[Text2Speech] Loading RUAccent stress placer...")
        acc = RUAccent()
        acc.load(omograph_model_size="turbo3.1", use_dictionary=True, tiny_mode=False)
        self._ru_accent = acc

    def _ensure_f5_ru_loaded(self):
        if self._f5_ru is not None:
            return
        from huggingface_hub import hf_hub_download
        from f5_tts.api import F5TTS

        ckpt_rel = "F5TTS_v1_Base_v4_winter/model_212000.safetensors"
        vocab_rel = "F5TTS_v1_Base/vocab.txt"
        ckpt_path = RU_F5_DIR / ckpt_rel
        vocab_path = RU_F5_DIR / vocab_rel

        if not ckpt_path.exists():
            hf_hub_download(HF_RUSSIAN_MODEL_ID, ckpt_rel, local_dir=str(RU_F5_DIR))
        if not vocab_path.exists():
            hf_hub_download(HF_RUSSIAN_MODEL_ID, vocab_rel, local_dir=str(RU_F5_DIR))

        print(f"[Text2Speech] Loading F5-TTS Russian/English ({ckpt_path.name})...")
        # Initialize on target device so F5TTS picks optimal dtype (fp16 on CUDA, fp32 on CPU), then manage VRAM via _activate_backend
        if self.device == "cuda" and self._active_cuda_backend is not None:
            self._move_backend_to(self._active_cuda_backend, "cpu")
            torch.cuda.empty_cache()
        self._f5_ru = F5TTS(
            model="F5TTS_v1_Base",
            ckpt_file=str(ckpt_path),
            vocab_file=str(vocab_path),
            device=self.device,
        )
        if self.device == "cuda":
            self._active_cuda_backend = "ru_f5"
        print("[Text2Speech] F5-TTS Russian loaded successfully.")

    def _ensure_f5_en_loaded(self):
        if self._f5_en is not None:
            return
        from huggingface_hub import hf_hub_download
        from f5_tts.api import F5TTS

        ckpt_rel = "F5TTS_v1_Base/model_1250000.safetensors"
        vocab_rel = "F5TTS_v1_Base/vocab.txt"
        ckpt_path = EN_F5_DIR / ckpt_rel
        vocab_path = EN_F5_DIR / vocab_rel

        if not ckpt_path.exists():
            hf_hub_download(HF_BASE_MODEL_ID, ckpt_rel, local_dir=str(EN_F5_DIR))
        if not vocab_path.exists():
            hf_hub_download(HF_BASE_MODEL_ID, vocab_rel, local_dir=str(EN_F5_DIR))

        print(f"[Text2Speech] Loading native English F5-TTS ({ckpt_path.name})...")
        if self.device == "cuda" and self._active_cuda_backend is not None:
            self._move_backend_to(self._active_cuda_backend, "cpu")
            torch.cuda.empty_cache()
        self._f5_en = F5TTS(
            model="F5TTS_v1_Base",
            ckpt_file=str(ckpt_path),
            vocab_file=str(vocab_path),
            device=self.device,
        )
        if self.device == "cuda":
            self._active_cuda_backend = "en_f5"
        print("[Text2Speech] English F5-TTS loaded successfully.")

    def _ensure_custom_f5_loaded(self):
        if self._f5_custom is not None:
            return
        from f5_tts.api import F5TTS

        local_vocab = self.vocab_path
        if not local_vocab or not Path(local_vocab).exists():
            local_vocab = str((CHECKPOINTS_DIR / "vocab.txt").resolve())

        print(f"[Text2Speech] Loading custom F5-TTS checkpoint: {self.custom_model_path}")
        if self.device == "cuda" and self._active_cuda_backend is not None:
            self._move_backend_to(self._active_cuda_backend, "cpu")
            torch.cuda.empty_cache()
        self._f5_custom = F5TTS(
            model="F5TTS_v1_Base",
            ckpt_file=self.custom_model_path,
            vocab_file=local_vocab,
            device=self.device,
        )
        if self.device == "cuda":
            self._active_cuda_backend = "custom_f5"

    # ---------------------- Text & Audio Helpers ---------------------- #
    def _split_into_sentences(self, text: str, max_chars: int = 210) -> list[str]:
        """Splits long paragraphs into natural sentence/clause chunks."""
        text = text.strip()
        if not text:
            return [text]
        raw_parts = re.split(r"([.!?;:\n]+)", text)
        sentences, current = [], ""

        for i in range(0, len(raw_parts), 2):
            part = raw_parts[i]
            punct = raw_parts[i + 1] if i + 1 < len(raw_parts) else ""
            seg = (part + punct).strip()
            if not seg:
                continue
            if len(current) + len(seg) <= max_chars:
                current = f"{current} {seg}".strip()
            else:
                if current:
                    sentences.append(current)
                current = seg
        if current:
            sentences.append(current)

        # Further split overly long sentences along commas or words
        final_chunks = []
        for s in sentences:
            if len(s) <= max_chars:
                final_chunks.append(s)
            else:
                words = s.split()
                cur = ""
                for w in words:
                    cand = f"{cur} {w}".strip()
                    if len(cand) <= max_chars:
                        cur = cand
                    else:
                        if cur:
                            final_chunks.append(cur)
                        cur = w
                if cur:
                    final_chunks.append(cur)
        return final_chunks or [text]

    @staticmethod
    def _polish_audio(wav: np.ndarray, sr: int) -> np.ndarray:
        """Trims dead edge silence, removes DC offset, and applies soft micro-fades."""
        if len(wav) == 0:
            return wav.astype(np.float32)
        wav = wav.astype(np.float32) - float(np.mean(wav))
        trimmed, _ = librosa.effects.trim(wav, top_db=34)
        if len(trimmed) > int(0.15 * sr):
            wav = trimmed
        rms = float(np.sqrt(np.mean(wav**2)))
        if rms > 1e-6:
            wav = np.clip(wav * (TARGET_RMS / rms), -0.96, 0.96)
        fade = min(int(0.012 * sr), len(wav) // 6)
        if fade > 0:
            wav[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)
            wav[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
        return wav.astype(np.float32)

    @staticmethod
    def _set_seed(seed: Optional[int]):
        if seed is None or seed < 0:
            return
        random.seed(seed)
        np.random.seed(seed)
        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)

    # ---------------------- Main Synthesis API ---------------------- #
    def synthesize(
        self,
        text: str,
        voice_id: str = "nilufar_uz",
        custom_ref_audio: Optional[Union[str, Path]] = None,
        custom_ref_text: Optional[str] = None,
        lang: str = "auto",
        speed: float = DEFAULT_SPEED,
        nfe_step: int = DEFAULT_NFE_STEP,
        output_file: Optional[Union[str, Path]] = None,
        seed: Optional[int] = 42,
        engine: str = DEFAULT_ENGINE,
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
        cancel_event: Optional[threading.Event] = None,
    ) -> Tuple[np.ndarray, int, Path]:
        """Synthesizes natural human speech across Uzbek, Russian, and English."""
        with self._synth_lock:
            return self._synthesize_locked(
                text=text,
                voice_id=voice_id,
                custom_ref_audio=custom_ref_audio,
                custom_ref_text=custom_ref_text,
                lang=lang,
                speed=speed,
                nfe_step=nfe_step,
                output_file=output_file,
                seed=seed,
                engine=engine,
                progress_callback=progress_callback,
                cancel_event=cancel_event,
            )

    def _synthesize_locked(
        self,
        text: str,
        voice_id: str = "nilufar_uz",
        custom_ref_audio: Optional[Union[str, Path]] = None,
        custom_ref_text: Optional[str] = None,
        lang: str = "auto",
        speed: float = DEFAULT_SPEED,
        nfe_step: int = DEFAULT_NFE_STEP,
        output_file: Optional[Union[str, Path]] = None,
        seed: Optional[int] = 42,
        engine: str = DEFAULT_ENGINE,
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
        cancel_event: Optional[threading.Event] = None,
    ) -> Tuple[np.ndarray, int, Path]:
        def _report(idx: int, total: int, msg: str):
            if progress_callback:
                try:
                    progress_callback(idx, total, msg)
                except Exception:
                    pass

        def _check_cancel():
            if cancel_event is not None and cancel_event.is_set():
                raise RuntimeError("Sintez bekor qilindi")

        _check_cancel()
        # 1. Resolve voice profile
        self.voice_manager.load_registry()
        voice_profile = None
        if custom_ref_audio and custom_ref_text:
            ref_audio_path = Path(custom_ref_audio)
            ref_text = custom_ref_text
            speaker_name = "custom_cloned_voice"
        else:
            voice_profile = self.voice_manager.get_voice(voice_id)
            if not voice_profile:
                available = list(self.voice_manager.voices.keys())
                voice_id = available[0]
                voice_profile = self.voice_manager.get_voice(voice_id)
            ref_audio_path = Path(voice_profile.audio_path)
            ref_text = voice_profile.ref_text
            speaker_name = voice_profile.id

        if not ref_audio_path.exists():
            raise FileNotFoundError(f"Reference voice audio not found: {ref_audio_path}")

        # 2. Normalize text & detect language
        norm_text, detected_lang = normalize_text(text, lang=lang)
        chunks = self._split_into_sentences(norm_text)
        total_chunks = len(chunks)
        generated_wavs = []
        out_sr = SAMPLE_RATE

        req_engine = (engine or DEFAULT_ENGINE).strip().lower()
        # Kokoro-82M ONNX natively supports English preset voices; fallback to OmniVoice for UZ/RU/cloning
        if req_engine == "kokoro" and (detected_lang != "en" or custom_ref_audio):
            print(f"[SadoAI] Kokoro ONNX only supports English presets; routing {detected_lang.upper()} to OmniVoice.")
            req_engine = "omnivoice"

        # 3. Route to requested neural TTS engine
        if self.custom_model_path is not None:
            _report(0, total_chunks, "Maxsus model yuklanmoqda...")
            self._ensure_custom_f5_loaded()
            self._activate_backend("custom_f5")
            for idx, chunk in enumerate(chunks):
                _check_cancel()
                _report(idx + 1, total_chunks, f"Bo'lak {idx + 1}/{total_chunks} sintez qilinmoqda...")
                wav, out_sr, _ = self._f5_custom.infer(
                    ref_file=str(ref_audio_path),
                    ref_text=ref_text,
                    gen_text=chunk,
                    nfe_step=max(int(nfe_step), 24),
                    cfg_strength=2.0,
                    sway_sampling_coef=-1.0,
                    speed=speed,
                    seed=seed + idx if seed is not None else -1,
                )
                generated_wavs.append(self._polish_audio(wav, out_sr))

        elif req_engine == "kokoro":
            _report(0, total_chunks, "Kokoro-82M ONNX yuklanmoqda...")
            self._ensure_kokoro_loaded()
            is_male = (voice_profile.gender == "male") if voice_profile else ("david" in speaker_name)
            kokoro_voice = "am_michael" if is_male else "af_heart"
            print(f"[Synthesize:Kokoro-ONNX] Voice: {kokoro_voice} ({speaker_name}) | Chunks: {total_chunks}")
            for idx, chunk in enumerate(chunks):
                _check_cancel()
                _report(idx + 1, total_chunks, f"Kokoro ONNX: bo'lak {idx + 1}/{total_chunks}...")
                samples, out_sr = self._kokoro.create(
                    chunk,
                    voice=kokoro_voice,
                    speed=float(speed),
                    lang="en-us",
                )
                generated_wavs.append(self._polish_audio(np.asarray(samples, dtype=np.float32), out_sr))

        elif req_engine in ("omnivoice", "auto"):
            from omnivoice.models.omnivoice import OmniVoiceGenerationConfig

            _report(0, total_chunks, "OmniVoice neyron modeli yuklanmoqda...")
            self._ensure_omnivoice_loaded()
            self._activate_backend("omnivoice")
            out_sr = int(getattr(self._omnivoice, "sampling_rate", getattr(self._omnivoice, "sample_rate", SAMPLE_RATE)))
            steps = max(8, min(64, int(nfe_step)))
            gen_cfg = OmniVoiceGenerationConfig(num_step=steps, guidance_scale=2.0)

            _report(0, total_chunks, "Ovoz profili tayyorlanmoqda...")
            cache_key = (str(ref_audio_path), ref_text, ref_audio_path.stat().st_mtime_ns)
            clone_prompt = self._omnivoice_prompt_cache.get(cache_key)
            if clone_prompt is None:
                with torch.inference_mode():
                    clone_prompt = self._omnivoice.create_voice_clone_prompt(
                        ref_audio=str(ref_audio_path),
                        ref_text=ref_text,
                    )
                if not custom_ref_audio:
                    self._omnivoice_prompt_cache[cache_key] = clone_prompt
                if self.device == "cuda":
                    torch.cuda.empty_cache()

            print(f"[Synthesize:OmniVoice] Lang: {detected_lang} | Speaker: {speaker_name} | Steps: {steps} | Chunks: {total_chunks}")
            for idx, chunk in enumerate(chunks):
                _check_cancel()
                _report(idx + 1, total_chunks, f"OmniVoice: bo'lak {idx + 1}/{total_chunks} sintez qilinmoqda...")
                self._set_seed((seed + idx) if seed is not None else None)
                with torch.inference_mode():
                    audios = self._omnivoice.generate(
                        text=chunk,
                        language=detected_lang,
                        voice_clone_prompt=clone_prompt,
                        speed=float(speed),
                        generation_config=gen_cfg,
                    )
                aud = audios[0] if isinstance(audios, (list, tuple)) else audios
                if hasattr(aud, "detach"):
                    aud = aud.detach().cpu().numpy()
                wav_np = np.asarray(aud, dtype=np.float32).squeeze()
                generated_wavs.append(self._polish_audio(wav_np, out_sr))
                if self.device == "cuda":
                    torch.cuda.empty_cache()

        elif detected_lang == "uz":
            _report(0, total_chunks, "O'zbek neyron modeli yuklanmoqda...")
            self._ensure_chatterbox_uz_loaded()
            self._activate_backend("uz_chatterbox")
            out_sr = self._chatterbox_uz.sr
            print(f"[Synthesize:Chatterbox-UZ] Speaker: {speaker_name} | Chunks: {total_chunks} | Text: {norm_text[:60]}...")
            # Prepare speaker voice conditionals ONCE instead of re-encoding every chunk
            if hasattr(self._chatterbox_uz, "prepare_conditionals"):
                self._chatterbox_uz.prepare_conditionals(str(ref_audio_path), exaggeration=0.45)
                prompt_for_loop = None
            else:
                prompt_for_loop = str(ref_audio_path)

            for idx, chunk in enumerate(chunks):
                _check_cancel()
                _report(idx + 1, total_chunks, f"Bo'lak {idx + 1}/{total_chunks} sintez qilinmoqda...")
                self._set_seed((seed + idx) if seed is not None else None)
                with torch.no_grad():
                    wav_t = self._chatterbox_uz.generate(
                        text=chunk,
                        audio_prompt_path=prompt_for_loop,
                        exaggeration=0.45,
                        cfg_weight=0.45,
                        repetition_penalty=2.0,
                        temperature=0.68,
                    )
                if isinstance(wav_t, tuple):
                    wav_t = wav_t[0]
                wav_np = wav_t.squeeze().detach().cpu().numpy()
                wav_np = self._polish_audio(wav_np, out_sr)
                # Apply requested speed adjustment cleanly when speed != 1.0
                if abs(speed - 1.0) > 0.03:
                    wav_np = librosa.effects.time_stretch(wav_np, rate=float(speed))
                generated_wavs.append(wav_np)
                if self.device == "cuda":
                    torch.cuda.empty_cache()

        elif detected_lang == "ru":
            _report(0, total_chunks, "Rus tili F5-TTS modeli yuklanmoqda...")
            # Russian ('ru') -> Misha24-10/F5-TTS_RUSSIAN + RUAccent
            self._ensure_f5_ru_loaded()
            self._activate_backend("ru_f5")
            self._ensure_ru_accent_loaded()

            use_ref_text = self._ru_accent.process_all(ref_text) if detect_language(ref_text) == "ru" else ref_text
            print(f"[Synthesize:F5-TTS-RU] Speaker: {speaker_name} | Chunks: {total_chunks} | Text: {norm_text[:60]}...")
            for idx, chunk in enumerate(chunks):
                _check_cancel()
                _report(idx + 1, total_chunks, f"Bo'lak {idx + 1}/{total_chunks} sintez qilinmoqda...")
                gen_chunk = self._ru_accent.process_all(chunk)
                wav, out_sr, _ = self._f5_ru.infer(
                    ref_file=str(ref_audio_path),
                    ref_text=use_ref_text,
                    gen_text=gen_chunk,
                    nfe_step=max(int(nfe_step), 24),
                    cfg_strength=2.0,
                    sway_sampling_coef=-1.0,
                    speed=speed,
                    seed=(seed + idx) if seed is not None else -1,
                )
                generated_wavs.append(self._polish_audio(wav, out_sr))

        else:
            _report(0, total_chunks, "Ingliz tili F5-TTS modeli yuklanmoqda...")
            # English ('en') -> Official SWivid/F5-TTS (100k hrs native English)
            self._ensure_f5_en_loaded()
            self._activate_backend("en_f5")
            print(f"[Synthesize:F5-TTS-EN] Speaker: {speaker_name} | Chunks: {total_chunks} | Text: {norm_text[:60]}...")
            for idx, chunk in enumerate(chunks):
                _check_cancel()
                _report(idx + 1, total_chunks, f"Bo'lak {idx + 1}/{total_chunks} sintez qilinmoqda...")
                wav, out_sr, _ = self._f5_en.infer(
                    ref_file=str(ref_audio_path),
                    ref_text=ref_text,
                    gen_text=chunk,
                    nfe_step=max(int(nfe_step), 24),
                    cfg_strength=2.0,
                    sway_sampling_coef=-1.0,
                    speed=speed,
                    seed=(seed + idx) if seed is not None else -1,
                )
                generated_wavs.append(self._polish_audio(wav, out_sr))

        _check_cancel()
        _report(total_chunks, total_chunks, "Audio fayl birlashtirilmoqda...")

        # 4. Concatenate sentence chunks with natural breathing pause
        silence_pause = np.zeros(int(out_sr * 0.22), dtype=np.float32)
        pieces = []
        for idx, g in enumerate(generated_wavs):
            pieces.append(g)
            if idx < len(generated_wavs) - 1:
                pieces.append(silence_pause)
        final_wav = np.concatenate(pieces) if pieces else np.zeros(1, dtype=np.float32)

        # 5. Save output WAV
        if output_file is None:
            timestamp = int(time.time())
            output_file = OUTPUT_DIR / f"{speaker_name}_{detected_lang}_{timestamp}.wav"
        else:
            output_file = Path(output_file)

        output_file.parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(output_file), final_wav, out_sr, subtype="PCM_16")
        return final_wav, out_sr, output_file
