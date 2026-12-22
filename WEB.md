# SadoAI · web

[Online demo](https://abbosov-sadoai.static.hf.space/) · [ML Studio](https://abbosov-ml-portfolio.static.hf.space/lab.html#speech) · [GitHub](https://github.com/abbosov1/SadoAI)

Uch tilda matnni ovozga aylantirish, audio va videodan transkripsiya, SRT subtitr va matn tarjimasi.

Create speech in three languages, transcribe audio or video, export SRT and translate text.

## Run the web app

Python 3.11+ and curl are sufficient. Run from the repository root.

```bash
./start-web.sh
```

Open http://127.0.0.1:8913/ in a recent browser. Ctrl+C stops this server. To change the port use `PORT=9000 ./start-web.sh`. Windows users can run `python serve_web.py`.

Large browser assets live outside Git. The launcher retrieves missing assets on demand from [the manifest](web-assets.json) and checks SHA-256. `./start-web.sh --prepare` downloads and verifies the declared files in advance. Third-party models, maps and voice services loaded directly by browser code can still require an internet connection. The server listens on loopback only. The demo processes inputs in the browser. Optional browser speech recognition can use the platform's voice service.

See [webapp/README.md](webapp/README.md) for deployment notes and credits.

## Browser speech recognition

Choose the spoken language, then use a short audio file, the microphone, or a built-in example. Uzbek downloads about 288 MB for Whisper Small and runs in a dedicated worker. Use **Bekor qilish** to stop a long transcription. A short clip may need minutes on a laptop CPU. English and Russian use Whisper Tiny. The SRT file contains the original recognition result. Uzbek times are approximate clip boundaries. Review names, numbers and places before using a transcript. The Uzbek example misrecognised the destination during testing.

The optional NLLB translation downloads over 600 MB on first use. NLLB and Russian MMS are for non-commercial use in this demo. See the linked model cards in the deployment notes.
