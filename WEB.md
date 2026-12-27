# SadoAI · web

[Online demo](https://abbosov-sadoai.static.hf.space/) · [ML Studio](https://abbosov-ml-portfolio.static.hf.space/lab.html#speech) · [GitHub](https://github.com/abbosov1/SadoAI)

Uch tilda matnni ovozga aylantirish, audio va videodan transkripsiya, SRT subtitr va matn tarjimasi.

Create speech in three languages, transcribe audio or video, export SRT and translate text.

## Studio controls

Load a text PDF (no OCR), DOCX, TXT, MD or SRT up to 15 MB. Review the extracted text before synthesis. Default voices combine chunks into one WAV up to 12,000 characters. The Uzbek and Russian male/female options convert an existing reading using a synthetic Kokoro reference. English includes native Kokoro presets. [OpenVoice V2](https://github.com/myshell-ai/OpenVoice) uses [ONNX weights](https://huggingface.co/Miyauel/openvoice-v2-onnx) and additional downloads. Personal timbre requires an authorized, clean 3–12 second sample and explicit consent. Conversion is limited to 240 characters. Label exported audio as synthetic. Similarity and naturalness vary.

Local dictation processes short windows and can lag behind speech. The optional browser recognition mode may send speech to the browser provider. Use HTTPS or loopback for the microphone. Audio/video decoding still requires memory for the whole track (up to 30 minutes / 250 MB). Try shorter files on phones. Review suggested changes for Toshkent, Farg‘ona and Xorazm or use a custom dictionary. These rules are suggestions. Names entered before Uzbek recognition bias the decoder and may also increase errors. The optional preview searches close spellings of user-supplied names and common Uzbek endings. Confirm suggestions against the recording. Compare the original and corrected versions separately.

See [SERVICE.md](SERVICE.md) for the optional local API and private Telegram bot.

## Run the web app

Python 3.11+ and curl are sufficient. Run from the repository root.

```bash
./start-web.sh
```

Open http://127.0.0.1:8913/ in a recent browser. Ctrl+C stops this server. To change the port use `PORT=9000 ./start-web.sh`. Windows users can run `python serve_web.py`.

Large browser assets live outside Git. The launcher retrieves missing assets on demand from [the manifest](web-assets.json) and checks SHA-256. `./start-web.sh --prepare` downloads and verifies the declared files in advance. Third-party models, maps and voice services loaded directly by browser code can still require an internet connection. The server listens on loopback only. The demo processes inputs in the browser.

See [webapp/README.md](webapp/README.md) for deployment notes and credits.

## Browser speech recognition

Choose the spoken language, then use a short audio file, the microphone, or a built-in example. Uzbek downloads about 288 MB for Whisper Small and runs in a dedicated worker. Use **Bekor qilish** to stop a long transcription. A short clip may need minutes on a laptop CPU. English and Russian default to Whisper Tiny. Whisper Base is optional and uses more memory. Original and edited SRT downloads are separate. Open the subtitle editor to correct individual segments while keeping their timestamps. The translation textbox is a separate draft. Uzbek times are approximate clip boundaries. Review names, numbers and places before using a transcript. The Uzbek example misrecognised the destination during testing.

The optional NLLB translation downloads over 600 MB on first use. NLLB and Russian MMS are for non-commercial use in this demo. See the linked model cards in the deployment notes.

## Repeatable integration checks

Use Python 3.12, Node 22 and Google Chrome in a clean environment. The server smoke test uses a temporary database and synthetic audio. It exercises the Studio API without running GPU synthesis or contacting an identity provider.

```bash
python -m unittest discover -s tests -v
node --test test_*.mjs
python -m pip install fastapi python-multipart httpx pandas librosa soundfile 'numpy<2' playwright reportlab
python tests/api_smoke.py
python serve_web.py --prepare
SADO_MODELS=1 SADO_BROWSER=chrome python tests/service_smoke.py
SADO_MODELS=1 python tests/browser_smoke.py
```

The Chrome check uses a simulated microphone at a 390 px viewport. It generates WAV audio, recognizes public clips, checks subtitle downloads, verifies the original hypothesis survives edits, and translates an Uzbek sentence. It repeats each default recognition run with additive noise at 20 dB global SNR (seed 42). The output logs word edit counts for one sample per language. References use spoken "sakkizda" for Uzbek and the digit 8 for Russian and English. Model selection and tuning used these samples. They are regression fixtures, not unseen data.

## Evaluation with new speakers

With permission, reserve a separate speaker set before tuning. Include distinct accents, places, dates and numbers recorded in quiet and noisy settings. Choose the actual condition in the WER panel and enter an independent reference. Use the same number spelling and normalization policy across recordings. Each recognition counts once. A new recognition of the same file counts as another trial. Export the group totals before reloading. For listening tests, keep a separate randomized sample order and have independent listeners rate clarity and naturalness on the 1–5 scale. Export ratings before reloading. The app does not pool results across listeners.

The optional background noise filter uses overlapping 32 ms windows. It estimates stationary noise from quieter frames in the same recording. This can attenuate faint speech. Check both versions before making edits. The WER export separates filtered runs by the model suffix `-filter`. The browser test reports `filtered` for the same 20 dB mixture.
