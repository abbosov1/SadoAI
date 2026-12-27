# Three-row author-held-out USC browser diagnostic

This is a **small read-speech smoke test, not independent speaker/dialect accuracy**. The corpus is [ISSAI/TUIT Uzbek Speech Corpus](https://issai.nu.edu.kz/uzbek-asr/), licensed CC BY 4.0, credited to Musaev, Mussakhojayeva, Khujayorov, Khassanov, Ochilov and Varol, *USC: An Open-Source Uzbek Speech Corpus and Initial Speech Recognition Experiments*, SPECOM 2021, [arXiv:2107.14419](https://arxiv.org/abs/2107.14419). The [Hugging Face mirror](https://huggingface.co/datasets/murodbek/uzbek-speech-corpus/tree/257f7e46f0a92d81ba00f22659ec93213a3b5f7e) is pinned, CC BY 4.0. No corpus audio, original IDs, or transcript is stored in this repository or printed in test results.

## Why not use ordinary USC test or claim independence?

Current product GigaAM is [Alex13 int8 export](https://huggingface.co/Alex13/sherpa-onnx-gigaam-uzbek-600m/tree/b53434a0b06418831dbc1cec73d6b851054f593d), which identifies its source as rustam1221's large_full_600m. The exported model card says MIT, but the [original fine-tuned model card](https://huggingface.co/rustam1221/uzbek-asr-gigaam) specifies evaluation/noncommercial research and a separate commercial license. Treat this as evaluation only and resolve redistribution/commercial rights before any new publishing or commercial use.

The author [training manifests](https://huggingface.co/datasets/rustam1221/uzbek-asr-train-manifests/tree/cb6474f656354a91091444163ab20a7a823022b6) publish exact base corpus pointers, including USC from all three official splits. We streamed the complete published train (620,342 rows) and validation (28,543 rows) files, verifying SHA256 values against the author card. **3,603 rows from the original USC test split are present in published model training; 72 are in published model validation**. Thus the official USC test set is not a clean independent GigaAM benchmark. From the author's separate test manifest (13,439 rows, verified published hash), we selected first-shard USC test row positions 27, 122, and 208. These exact pointers occur zero times in the published base train/validation manifests. References and durations (6.822s, 2.382s, 5.543s) matched actual viewer row/audio; decoded 16kHz mono PCM hashes are frozen.

The author reports speaker-based splitting where speaker IDs exist and row-based splitting otherwise. The mirrored USC schema exposes only id/audio/sentence, so we cannot independently verify speaker-level separation for these three rows. Model pretraining and later unpublished ~660-hour YouTube extension cannot be audited; Ovoz model's exact training row/speaker inventory is not published. The selected rows therefore are author-test pointers with audited exact-row separation only, **not guaranteed model-unseen speakers or dialects**. The underlying corpus has several regions but this sample has no verified dialect metadata. It cannot validate spontaneous conversation or the existing Fergana/Xorazm feature.

## Run a bounded comparison on a compatible writable CPU machine

From the repo root, in an isolated Python environment with ffmpeg, Chromium/Chrome, and Playwright:

```bash
python -m pip install playwright==1.51.0
# Only if no compatible Chromium/Chrome is already installed:
python -m playwright install chromium
python tests/usc_author_holdout.py --samples-only
python tests/usc_author_holdout.py
```

The first command checks the three real clips and does not run inference. The second selects Uzbek/general/no context/no denoise in the actual product UI for both pinned worker modes, checks the model label, then uses the existing product WER function on untouched recognition. Browser downloads public pinned release assets; product code verifies model asset hashes. Audio stays in memory and in the loopback browser file input; no speech is sent to a speech service. Use `--browser-executable /path/to/chromium` to select an installed compatible browser. Run only with sufficient resource/network budget: roughly 827 MB of two quantized model weights, plus runtime assets; recommend at least 2 GiB free cache/scratch and 4+ GiB free RAM (not a measured requirement). The first clip's time includes model download and initialization; subsequent clip times are warm. WER uses total edits/total reference words (not average clip WER); insertion, substitution and deletion totals printed. A failed clip fails the whole pair. Runtime model/WER measurements are not yet verified in the read-only worker environment.

Current independent-corpus search found common candidates (USC, FLEURS, Common Voice, UzbekVoice) already in known upstream training sources; YouTube-derived and private voice-message corpora were not used. No fresh dialect-quality claim is made. A defensible independent benchmark would collect explicitly consented, newly recorded speaker-disjoint natural speech across regions, with documented licence and human-reviewed transcripts; keep all model tuning/dev speakers and recordings disjoint from final test speakers, and score raw predictions before bias/editing.

## Opt-in existing CI (live worker variant)

The `SadoAI checks` manual dispatch input `usc_author_holdout` is false by default. When explicitly enabled, it runs the same three source-verified clips immediately after each existing Ovoz and GigaAM voice-quality check with the active model worker on the same page. It does not navigate/reselect the model. The test checks the active model, general region, empty custom terms and context, no denoise, then blocks network requests for the five exact model asset URLs before recognizing clips. Any attempted model network fetch aborts the diagnostic rather than downloading duplicate weights. Only source-free model-level totals and elapsed time are logged; no audio, transcript, speaker ID or artifact exported. The existing normal test clip is restored after the Ovoz probe. Each probe has a 90s clip inference timeout; the normal job has a 24-minute ceiling. Normal pushes/PRs are not opt-in. The earlier cache-based attempt stopped before inference because existing CacheStorage was incomplete (run 52084871509); this variant instead relies on actual live model worker reuse.
