---
title: SadoAI
emoji: 🎙️
colorFrom: blue
colorTo: green
sdk: static
app_file: index.html
pinned: false
---

# SadoAI

Public browser demo by Abbosov.

Original speech samples from SadoAI. English generation uses [Kokoro.js](https://www.npmjs.com/package/kokoro-js) and [Kokoro 82M](https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX), Apache 2.0. The default mode processes recordings in your browser. The optional fast dictation mode may send speech to the browser provider.

New text can be synthesized locally in all three languages. The selectable voices differ from the prerecorded examples.
* Uzbek uses [OvozAI Ovoz TTS v1](https://huggingface.co/ali10x/ovoz-tts-v1) and its original text frontend under Apache-2.0.
* Russian uses the [Xenova quantized ONNX conversion](https://huggingface.co/Xenova/mms-tts-rus) of [Meta MMS Russian](https://huggingface.co/facebook/mms-tts-rus), [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). This demo is for non-commercial use. The vocabulary is from the same revision. Playback rate changes the pitch of Russian audio.
* ONNX Runtime Web is distributed under MIT. See the license files in voice/. Weights are fetched from pinned upstream revisions on demand for Russian and Uzbek.

Uzbek recognition offers [Ovoz STT 220M](https://huggingface.co/ali10x/ovoz-stt-v1-220m) (Apache-2.0, 235 MB) and [GigaAM Uzbek 600M](https://huggingface.co/Alex13/sherpa-onnx-gigaam-uzbek-600m) (MIT, 592 MB). Both run on the visitor’s device. Switch to Ovoz STT if memory is limited. Optional Tashkent, Fergana or Khorezm words influence close alternatives. These are user-selected hints and can introduce errors. Check names and proposed spelling changes before accepting them. Comparing a second model preserves the previous result. Only the visible context field is updated when you choose to reuse corrected words.

For Uzbek synthesis, preview dates, numbers and abbreviations before generating. Choose a reading style or compare the previous voice settings. The [Ubuntu studio](https://github.com/abbosov1/SadoAI#readme) additionally supports local Whisper Turbo, a separate Khorezm checkpoint and two OmniVoice presets. These require the local launcher.

Other recognition options include [Whisper Small Uzbek INT8](https://huggingface.co/Saidakbar01/whisper-small-uz-onnx-int8) with approximate phrase timing. English and Russian ASR use [Whisper tiny](https://huggingface.co/Xenova/whisper-tiny). Optional translation uses [NLLB-200](https://huggingface.co/Xenova/nllb-200-distilled-600M) for noncommercial research under CC BY-NC 4.0. Browser runtime by Transformers.js.

## Speech studio

Choose a text PDF, DOCX, TXT, Markdown or SRT file to read aloud. Check the text before generating speech. The local dictation mode transcribes short segments. Check uncertain names and suggested spelling changes against the original. Review suggestions never change the original accuracy score. The WER report counts scored recognition trials, not distinct recordings. Recognizing and scoring the same audio again adds another trial; re-scoring the same result replaces its previous score. The legacy CSV column `clips` means scored recognition trials. WER is total edits divided by total reference words across the scored trials in each group.

Synthetic voice conversion uses [OpenVoice V2](https://github.com/myshell-ai/OpenVoice) with [ONNX weights](https://huggingface.co/Miyauel/openvoice-v2-onnx). Use your own voice or a sample you have permission to use. Record 3–12 seconds of clean speech. Label the result as synthetic. The converted voice may differ from the reference. Conversion is limited to 240 characters.

[Studio source and browser tests](https://github.com/abbosov1/SadoAI/blob/main/WEB.md) · [Separate local API and Telegram instructions](https://github.com/abbosov1/SadoAI/blob/main/SERVICE.md)
