"""Paired recognition on public UzbekVoice validation clips. Never log speech or IDs."""
from argparse import ArgumentParser
from collections import Counter
from io import BytesIO
import math
from pathlib import Path
import re
import sys
import tempfile
from threading import Thread

import pyarrow.parquet as pq
from playwright.sync_api import sync_playwright
from scipy.signal import resample_poly
import soundfile as sf

from regional_pairs import paired_edits
from uz_assets import fetch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from serve_web import Site, ThreadingHTTPServer, materialize

DATASET = "DavronSherbaev/uzbekvoice-filtered"
REVISION = "1a9c41e31d90a166134615a87ecb88507786fb20"
VALIDATE = "data/validate-00000-of-00001.parquet"
REGIONS = {"fergana": "fargona", "khorezm": "xorazm"}


def region_key(value):
    return re.sub("[^a-z]", "", (value or "").casefold())


def regional_samples(limit):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "validate.parquet"
        fetch(f"https://huggingface.co/datasets/{DATASET}/resolve/{REVISION}/{VALIDATE}", path)
        source = pq.ParquetFile(path)
        print("Source", DATASET, REVISION, source.schema_arrow.names, flush=True)
        counts = Counter()
        groups = {key: [] for key in REGIONS}
        fields = ["accent_region", "client_id", "path", "text"]
        for batch in source.iter_batches(batch_size=32, columns=fields):
            for row in batch.to_pylist():
                label = region_key(row["accent_region"])
                counts[label] += 1
                for key, match in REGIONS.items():
                    if label == match and row["client_id"] and row["text"]:
                        groups[key].append(row)
        print("Counts", dict(counts), flush=True)
        sets = {}
        for group, rows in groups.items():
            clips, speakers, sentences = [], Counter(), set()
            # Prefer new speakers, allow at most two clips per speaker.
            for occurrence in (0, 1):
                for row in rows:
                    speaker, gold = row["client_id"], row["text"].strip()
                    if speakers[speaker] != occurrence or not gold or gold.casefold() in sentences:
                        continue
                    data = row["path"]["bytes"]
                    if not data:
                        continue
                    wave, rate = sf.read(BytesIO(data), dtype="float32", always_2d=True)
                    if not 2 <= len(wave)/rate <= 12:
                        continue
                    factor = math.gcd(rate, 16000)
                    samples = resample_poly(wave.mean(axis=1), 16000//factor, rate//factor)
                    buf = BytesIO()
                    sf.write(buf, samples, 16000, format="WAV")
                    clips.append((buf.getvalue(), gold))
                    speakers[speaker] += 1
                    sentences.add(gold.casefold())
                    if len(clips) == limit:
                        break
                if len(clips) == limit:
                    break
            print("Region", group, "clips", len(clips), "speakers", len(speakers), flush=True)
            if not clips:
                raise RuntimeError("No eligible clips in " + group)
            sets[group] = clips
        return sets


def compare(page, url, model, groups):
    page.goto(url, wait_until="domcontentloaded")
    page.select_option("#uzModel", "native" if model in ("uz", "khorezm") else model)
    for group, samples in groups.items():
        if model == "khorezm" and group != "khorezm":
            continue
        settings = {"uz": [""], "khorezm": [group]}.get(model, ["", group])
        # Keep only edit/word pairs for this group's two runs, in clip order.
        scores = {}
        completed = []
        for region in settings:
            page.select_option("#region", region)
            errors = words = 0
            clip_scores = []
            empty = scored = 0
            for pcm, gold in samples:
                page.set_input_files("#clip", {"name":"clip.wav", "mimeType":"audio/wav", "buffer":pcm})
                page.click("#transcribe")
                page.wait_for_function("() => !document.querySelector('#transcribe').disabled",
                                       timeout=480000)
                outcome = page.get_attribute("#recognizedBy", "data-outcome")
                if outcome not in ("completed", "completed-empty"):
                    print("Incomplete", model, group, region or "general", scored,
                          "of", len(samples), "outcome", outcome, flush=True)
                    raise RuntimeError("Recognition did not complete; no WER for incomplete comparison")
                empty += outcome == "completed-empty"
                score = page.evaluate("""async ref => {
                    const {measure}=await import('./quality.mjs')
                    return measure(ref,document.querySelector('#script').value)
                }""", gold)
                scored += 1
                errors += score["edits"]
                words += score["total"]
                if len(settings) == 2:
                    clip_scores.append((score["edits"], score["total"]))
            completed.append((region, scored, empty, errors, words))
            if len(settings) == 2:
                scores[region] = clip_scores
        # Commit the group's aggregate only when every planned setting completed.
        for region, scored, empty, errors, words in completed:
            print("Outcomes", model, group, region or "general", "completed", scored, "empty", empty, flush=True)
            print("Bench", model, group, region or "general", scored, errors, words,
                  round(100*errors/words, 2), flush=True)
        if len(settings) == 2:
            paired = paired_edits(scores[""], scores[group])
            print("Paired", model, group, "general-to-matching",
                  *(f"{name}={value}" for name, value in paired.items()), flush=True)


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("model", choices=("ovoz", "large", "uz", "khorezm"))
    parser.add_argument("--count", type=int, default=12)
    parser.add_argument("--device", choices=("cpu", "auto", "cuda"), default="auto")
    args = parser.parse_args()
    if args.count < 1:
        parser.error("count must be positive")
    groups = regional_samples(args.count)
    if args.model in ("uz", "khorezm"):
        from local_studio import server_for, LocalModels
        models = LocalModels(args.device)
        print("Device", models.status(), flush=True)
        server = server_for(models, 0)
    else:
        materialize("voice/ort-wasm-simd-threaded.wasm", check=True)
        server = ThreadingHTTPServer(("127.0.0.1", 0), Site)
    with server, sync_playwright() as pw:
        Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(channel="chrome")
        try:
            compare(browser.new_page(), f"http://127.0.0.1:{server.server_port}/", args.model, groups)
            if args.model in ("uz", "khorezm"):
                print("Device", models.status(), flush=True)
        finally:
            browser.close()
            server.shutdown()
