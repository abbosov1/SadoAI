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

Uzbek ASR uses [Whisper Small Uzbek INT8](https://huggingface.co/Saidakbar01/whisper-small-uz-onnx-int8) with approximate phrase timing. English and Russian ASR use [Whisper tiny](https://huggingface.co/Xenova/whisper-tiny). Optional translation uses [NLLB-200](https://huggingface.co/Xenova/nllb-200-distilled-600M) for noncommercial research under CC BY-NC 4.0. Browser runtime by Transformers.js.

## Speech studio

Choose a text PDF, DOCX, TXT, Markdown or SRT file to read aloud. Check the text before generating speech. The local dictation mode transcribes short segments. Check uncertain names and suggested spelling changes against the original. Review suggestions never change the original accuracy score.

Synthetic voice conversion uses [OpenVoice V2](https://github.com/myshell-ai/OpenVoice) with [ONNX weights](https://huggingface.co/Miyauel/openvoice-v2-onnx). Use your own voice or a sample you have permission to use. Record 3–12 seconds of clean speech. Label the result as synthetic. The converted voice may differ from the reference. Conversion is limited to 240 characters.

[Studio source and browser tests](https://github.com/abbosov1/SadoAI/blob/main/WEB.md) · [Separate local API and Telegram instructions](https://github.com/abbosov1/SadoAI/blob/main/SERVICE.md)
