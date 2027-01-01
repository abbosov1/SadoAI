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

Choose the spoken language, then use a short audio file, the microphone, or a built-in example. The Uzbek selector offers Ovoz STT (about 235 MB), GigaAM (592 MB) and Whisper Small (288 MB). The first two use an eight-path CTC decoder and frame-based approximate caption timing. Downloads start on use. The browser suggests GigaAM at widths of at least 900 px with at least 8 GB of reported device memory, six logical cores and no data saver. Otherwise it suggests Ovoz STT. Browser memory estimates are coarse. Use Ovoz STT on smaller devices. Model switches release the previous worker. Use **Bekor qilish** to stop a long transcription. A short clip may need minutes on a laptop CPU. English and Russian default to Whisper Tiny. Whisper Base is optional and uses more memory. Original and edited SRT downloads are separate. Open the subtitle editor to correct individual segments while keeping their timestamps. The translation textbox is a separate draft. Whisper times are approximate clip boundaries. If any timestamp in a recognition window cannot form a valid cue after millisecond rounding, the affected window becomes one approximate SRT cue with all its recognized words; cue times in other windows are preserved. Check names, places and timing by replaying the audio.  Changing models on the same file keeps the previous text and reference visible for comparison. Review edits can add new words to the current page’s context only when requested. A reload clears the vocabulary. WER uses the original prediction.

For native inference run `bash start-local.sh` on Ubuntu, then use the loopback URL it prints. The desktop server explicitly enables two OmniVoice presets and Whisper Turbo. It routes only their requests to a local Python process. When switching to native mode the browser releases the previous model worker. The public demo never probes the desktop server. Stopping a native request cancels the browser wait, but an already-running inference can finish in the background. Do not expose this server through a public proxy.

Natural, calm, expressive and news reading styles control sentence timing, pace and loudness. The Ovoz synthesizer also adjusts pitch. Use the pronunciation preview and a dictionary such as `SadoAI=sado ey ay`. Compare against the original reading on short passages. A successful transcription of generated audio measures intelligibility through one recognizer, not perceived realism.

The optional NLLB translation downloads over 600 MB on first use. NLLB and Russian MMS are for non-commercial use in this demo. See the linked model cards in the deployment notes.

## Repeatable integration checks

Use Python 3.12, Node 22 and Google Chrome in a clean environment. The server smoke test uses a temporary database and synthetic audio. It exercises the Studio API without running GPU synthesis or contacting an identity provider.

```bash
python -m unittest discover -s tests -v
node --test test_*.mjs
python -m pip install fastapi python-multipart httpx pandas librosa soundfile 'numpy<2' playwright reportlab
python tests/api_smoke.py
python serve_web.py --prepare
python tests/native_smoke.py
python tests/voice_quality.py
SADO_MODELS=1 SADO_BROWSER=chrome python tests/service_smoke.py
SADO_MODELS=1 python tests/browser_smoke.py
```

The Chrome check uses a simulated microphone at a 390 px viewport. It generates WAV audio, recognizes public clips, checks subtitle downloads, verifies the original hypothesis survives edits, and translates an Uzbek sentence. It repeats each default recognition run with additive noise at 20 dB global SNR (seed 42). The output logs word edit counts for one sample per language. References use spoken "sakkizda" for Uzbek and the digit 8 for Russian and English. Model selection and tuning used these samples. They are regression fixtures, not unseen data.

## Evaluation with new speakers

With permission, reserve a separate speaker set before tuning. Include distinct accents, places, dates and numbers recorded in quiet and noisy settings. Choose the actual condition in the WER panel and enter an independent reference. Use the same number spelling and normalization policy across recordings. Each scored recognition counts once. Re-scoring the same result replaces its previous score, while a new recognition of the same file adds another trial when scored. The legacy CSV column `clips` counts scored recognition trials, not distinct recordings. Group WER is total edits divided by total reference words across those trials. For a unique-recording benchmark, freeze a separate one-run-per-source/model/settings protocol; repeated UI trials are not a unique-recording evaluation. Export the group totals before reloading. For listening tests, keep a separate randomized sample order and have independent listeners rate clarity and naturalness on the 1–5 scale. Export ratings before reloading. The app does not pool results across listeners.

The optional background noise filter uses overlapping 32 ms windows. It estimates stationary noise from quieter frames in the same recording. This can attenuate faint speech. Check both versions before making edits. The WER export separates filtered runs by the model suffix `-filter`. The browser test reports `filtered` for the same 20 dB mixture.

## Paired Uzbek evaluation

Run **Uzbek speech evaluation** in GitHub Actions for the two CTC models. The local equivalent requires Chrome, Playwright, pyarrow, numpy, scipy and soundfile. Run `python serve_web.py --prepare`, then `UZ_MODELS=ovoz,large python tests/uz_benchmark.py`. Set `UZ_MODELS=whisper` separately for the slower baseline. Each group uses the first six decodable examples of 2–25 seconds at fixed revisions of [Uzbek FLEURS](https://huggingface.co/datasets/google/fleurs) and [Tashkent podcasts](https://huggingface.co/datasets/islomov/podcasts_tashkent_dialect_youtube_uzbek_speech_dataset). The latter uses machine transcripts and is also repeated with Tashkent bias. The script logs counts only. Measure word edits divided by reference words after case, punctuation and apostrophe normalization. Small samples used in development are unsuitable for population accuracy claims.

Run **Native Uzbek studio** for real CPU inference. The separate `tests/native_smoke.py` uses fixtures to check the browser, local HTTP boundaries, chunking and recovery from a simulated CUDA allocation error. No CUDA hardware is required for these tests.

## Regional UzbekVoice checks

Run **Regional Uzbek speech** manually from GitHub Actions. The four jobs use the same validation file from [DavronSherbaev/uzbekvoice-filtered](https://huggingface.co/datasets/DavronSherbaev/uzbekvoice-filtered) under Apache 2.0 at revision `1a9c41e31d90a166134615a87ecb88507786fb20`. The benchmark groups clips by speaker-reported region. This is read speech. A speaker’s region cannot establish whether the utterance contains a specific dialect form.

Take up to 12 distinct prompts per region, 2–12 seconds each, in dataset order, prioritizing distinct speaker IDs and allowing at most two recordings per ID per group. Resample to mono 16 kHz WAV. Run each clip through the real studio interface and compare its unedited text with the reference using the app’s case, apostrophe and punctuation normalization. Report total word edits divided by reference words. The browser workers run twice per group, with and without the corresponding hint. The native Uzbek Turbo is the baseline for both groups. The native Khorezm Turbo runs on Khorezm only. The test does not persist recordings, transcripts or speaker IDs.

For future runs, the browser benchmark also emits a `Paired` line after the two existing `Bench` lines. In identical clip order it compares neutral vs matching-hint word-edit counts: clips improved (fewer edits), harmed (more edits), unchanged (same edit count), and net edits (hinted minus neutral, negative is better). It validates equal clip and per-clip reference-word counts; it logs only aggregates and uses the same inference runs with no additional inference. Equal edits on a clip do not mean identical transcripts, and equal corpus totals may hide improved and harmed clips. Old archived `Bench` totals cannot recover the paired counts. Native single-setting runs do not emit a paired comparison. This instrumentation is not a new audio/model result or a reason to change the default model or hint.

A deliberately mismatched hint is not part of the default run. If separately authorized in a future experiment, run it on the same ordered clips with fixed model/settings and compare against neutral separately, retaining aggregate paired counts only. Do not infer dialect accuracy from speaker-reported region.

To reproduce on Ubuntu, install Chrome and run the following from the repository. For browser-only tests, a separate Python 3.12 virtual environment with the four listed packages is sufficient. The example uses CPU for a direct comparison with the hosted runner.

```bash
bash start-local.sh --device cpu --help
source .venv-sado-cpu/bin/activate
python -m pip install pyarrow scipy soundfile playwright
for model in ovoz large uz khorezm; do
    python tests/regional_speech.py "$model" --device cpu
done
```


## Synthetic quiet-ending diagnostic (2026-12-29)

Run `node --test test_quiet_tail.mjs` from the repository root. This deterministic 24 kHz generated-PCM test uses a 200 ms strong tone and a 100 ms quiet marker, plus controls. It invokes the existing `levelVoice` and WAV `combine` functions; a decoder stub supplies synthetic mono PCM, not browser decoding or synthesized speech. Source-frame retention is measured by buffer window intersection, not audibility.

| Fixture | Current retained marker frames / 2400 | Test-only full-length control |
|---|---:|---:|
| Weak 0.003 amplitude, after one-second gap | 0 | 2400 |
| Louder 0.015 amplitude, same gap | 2400 | 2400 |
| Adjacent weak 0.001 amplitude | 1920 | 2400 |

The retained-length diagnostic prints measured results and does not require the known weak marker loss to persist. The full-length control holds filter/gain/limiter/fade math constant while disabling edge trimming for comparison only; it is **not** a production implementation or a recommended default. The test separately checks ordinary silent edges, pure silence and invalid samples, planned two-chunk PCM and exact gap, and original delivery bypass. Production processing is unchanged.

A quiet generated marker is not an Uzbek phrase ending, and retaining source frames does not demonstrate intelligibility or perceptual naturalness. This identifies a potentially important post-synthesis failure mode, not evidence that Ovoz actually clips speech. Before changing behavior, compare the same authorized raw model synthesis against the processed version, with meaning-bearing final consonants and pause cases; assess human ending completeness separately from listening naturalness and ASR round-trip WER. A no-trim approach may retain unwanted silence or noise. No model weights, downloads, real audio or deployment were used for this diagnostic.

## Completed empty ASR results (2026-12-30)

A completed file/local recognition pipeline may return zero words (including an audio window skipped by the silence gate). The result label identifies that successful empty outcome and its selected model/settings; with a nonblank independent spoken reference, WER records all reference words as deletions. No SRT is offered for empty output. A blank reference has no WER denominator; assess silence separately. Failed or cancelled attempts are labelled distinctly and cannot add the previous draft/result to a new WER row. An explicitly labelled previous draft may remain available for reference, but stale SRT controls are disabled during and after an unsuccessful attempt; previously recorded aggregate rows remain intact. The regional runner counts completed-empty clips, prints their count separately from the successful Bench total, and aborts an incomplete comparison on any non-completed outcome, emitting no Bench/Paired lines for that incomplete group. The synthetic worker-response regression exercises accounting and cancellation, not actual recognition performance. There is no evidence previous regional results encountered blank predictions.
