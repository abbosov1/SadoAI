"""Bounded paired browser ASR smoke on three public, author-held-out USC rows.

Read speech only. Exact pointers absent from published GigaAM train/val manifests;
speaker independence from the model, unpublished corpus extension and Ovoz training
are not established. Never print or persist audio, identity, or transcript.
"""
from __future__ import annotations

from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import threading
import time
import unicodedata
from urllib.parse import urlencode, urlsplit
from urllib.request import urlopen
import wave

DATASET = "murodbek/uzbek-speech-corpus"
DATASET_REV = "257f7e46f0a92d81ba00f22659ec93213a3b5f7e"
MANIFEST_REV = "cb6474f656354a91091444163ab20a7a823022b6"
TEST_MANIFEST_SHA = "b89219fdb4f5a02f4e9b7cfab5e38972c750c215ddef9c745eb193f9145a46d2"
PARQUET = "usc/data/test-00000-of-00002.parquet"
# Frozen public corpus row positions, not speaker identifiers.
PCM_HASHES = {
    27: "d08b1b4b65b7ca0bd7ae4d02f267ec717b2f86c83748484a2e722b56150bbc8b",
    122: "6555e4045fc63e5c494d327fba2c6583868f17fe675847d44406ea57d8b1d861",
    208: "baaa5ad0643a66db76211e50f94708d6d4184dd51ad8f042995108e137b00f4c",
}
MODEL_KEYS = {"ovoz": "ovoz-220m", "large": "giga-600m"}
MODEL_REVISIONS = {"ovoz": "2296a867195b541cb369fcd71593b19cf5879f29",
                   "large": "b53434a0b06418831dbc1cec73d6b851054f593d"}
MODEL_ASSET_URLS = (
    *(f"https://huggingface.co/ali10x/ovoz-stt-v1-220m/resolve/{MODEL_REVISIONS['ovoz']}/onnx/{name}"
      for name in ("tokens.json", "features.onnx", "ctc.int8.onnx")),
    *(f"https://huggingface.co/Alex13/sherpa-onnx-gigaam-uzbek-600m/resolve/{MODEL_REVISIONS['large']}/{name}"
      for name in ("tokens.txt", "model.int8.onnx")),
)


def get_bytes(url, ceiling, timeout=60):
    if urlsplit(url).scheme != "https":
        raise ValueError("HTTPS required")
    with urlopen(url, timeout=timeout) as response:
        if urlsplit(response.geturl()).scheme != "https":
            raise ValueError("Unexpected non-HTTPS redirect")
        data = response.read(ceiling + 1)
    if len(data) > ceiling:
        raise ValueError("Unexpected oversized public sample")
    return data


def norm(text):
    text = unicodedata.normalize("NFC", text).lower().translate(
        str.maketrans("‘’ʻʼ" + chr(96), "'" * 5))
    return re.sub(r"[^\w']+", " ", text).strip()


def get_test_rows(raw):
    if sha256(raw).hexdigest() != TEST_MANIFEST_SHA:
        raise ValueError("Author test manifest checksum mismatch")
    selected = {}
    for line in raw.splitlines():
        row = json.loads(line)
        if row.get("parquet") == PARQUET and row.get("row") in PCM_HASHES:
            if row["row"] in selected or row.get("split") != "test" or row.get("source") != "usc":
                raise ValueError("Unexpected author hold-out pointer")
            selected[row["row"]] = row
    if set(selected) != set(PCM_HASHES):
        raise ValueError("Missing author hold-out pointer")
    return selected


def verify_sample(index, author_row, viewer_row, pcm):
    if viewer_row["row_idx"] != index:
        raise ValueError("Viewer row offset changed")
    text = viewer_row["row"]["sentence"]
    if norm(text) != norm(author_row["text"]):
        raise ValueError("Reference differs from pinned author pointer")
    seconds = len(pcm) / 32000
    if not 2 <= seconds <= 7 or abs(seconds - author_row["duration"]) > .03:
        raise ValueError("Sample duration differs from author manifest")
    if sha256(pcm).hexdigest() != PCM_HASHES[index]:
        raise ValueError("Decoded sample hash differs from frozen audit")
    wav = BytesIO()
    with wave.open(wav, "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(16000)
        output.writeframes(pcm)
    return wav.getvalue(), text, seconds


class MissingFFmpeg(RuntimeError):
    pass


def load_samples():
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise MissingFFmpeg("FFmpeg executable required for the author-test audio verification.")
    metadata = json.loads(get_bytes("https://huggingface.co/api/datasets/" + DATASET, 1_000_000))
    if metadata.get("sha") != DATASET_REV:
        raise ValueError("Dataset viewer revision drift; re-audit before use")
    if metadata.get("cardData", {}).get("license") != "cc-by-4.0":
        raise ValueError("Expected dataset license metadata changed")
    url = ("https://huggingface.co/datasets/rustam1221/uzbek-asr-train-manifests/resolve/"
           + MANIFEST_REV + "/manifests/test_manifest.jsonl")
    selected = get_test_rows(get_bytes(url, 5_000_000))

    def one(index):
        query = urlencode({"dataset": DATASET, "config": "default", "split": "test",
                           "offset": index, "length": 1})
        viewer = json.loads(get_bytes("https://datasets-server.huggingface.co/rows?" + query, 500_000))
        if len(viewer.get("rows", [])) != 1:
            raise ValueError("Unexpected dataset viewer response")
        row = viewer["rows"][0]
        source = row["row"]["audio"][0]["src"]
        audio = get_bytes(source, 2_000_000)
        pcm = subprocess.run([ffmpeg, "-v", "error", "-i", "pipe:0", "-f", "s16le",
                              "-ac", "1", "-ar", "16000", "pipe:1"],
                             input=audio, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             check=True, timeout=30).stdout
        return verify_sample(index, selected[index], row, pcm)

    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(one, PCM_HASHES))


def measure_current(page, model, samples, *, aggregate_only=False, timeout_ms=240000):
    scores = []
    timings = []
    for ordinal, (pcm, gold, seconds) in enumerate(samples, 1):
        page.set_input_files("#clip", {"name": "sample.wav", "mimeType": "audio/wav", "buffer": pcm})
        started = time.monotonic()
        page.click("#transcribe")
        page.wait_for_function("() => !document.querySelector('#transcribe').disabled", timeout=timeout_ms)
        elapsed = time.monotonic() - started
        if f"· {MODEL_KEYS[model]} ·" not in page.inner_text("#recognizedBy"):
            raise RuntimeError("Expected model was not confirmed by the actual UI")
        stat = page.evaluate("""async ref => {
            const {measure}=await import('./quality.mjs')
            return measure(ref,document.querySelector('#script').value)
        }""", gold)
        scores.append(stat)
        timings.append(elapsed)
        if not aggregate_only:
            print("Clip", model, ordinal, "audio_s", round(seconds, 3), "elapsed_s", round(elapsed, 2),
                  "words", stat["total"], "edits", stat["edits"], flush=True)
    counts = {k: sum(x[k] for x in scores) for k in ("total", "edits", "substitutions", "deletions", "insertions")}
    if counts["total"] <= 0 or len(scores) != len(samples):
        raise RuntimeError("Incomplete paired sample")
    print("USC_AUTHOR_HOLDOUT Completed", model, len(scores), counts, "WER_percent", round(100*counts["edits"]/counts["total"], 2),
          "total_audio_s", round(sum(x[2] for x in samples), 3), "total_elapsed_s", round(sum(timings), 2), flush=True)


def requested(env):
    """Manual workflow dispatch is default-off; pushes and PRs never run this probe."""
    return (env.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
            and env.get("SADO_USC_WORKFLOW_INPUT", "").lower() == "true")


def evaluate(page, url, model, samples):
    page.goto(url, wait_until="domcontentloaded")
    page.select_option("#audioLang", "uz")
    page.select_option("#uzModel", model)
    page.select_option("#region", "")
    page.fill("#context", "")
    page.uncheck("#denoise")
    measure_current(page, model, samples)


def run_live_model(page, model, samples, *, evaluator=measure_current):
    """Recognize three clips using the worker already active on the voice-quality page."""
    expected = {"#audioLang": "uz", "#uzModel": model, "#region": "", "#context": "", "#terms": ""}
    if (any(page.input_value(selector) != value for selector, value in expected.items())
            or page.is_checked("#denoise")
            or f"· {MODEL_KEYS[model]} ·" not in page.inner_text("#recognizedBy")):
        raise RuntimeError("Author-test diagnostic requires a confirmed active general model; no model change attempted")
    if len(samples) != len(PCM_HASHES):
        raise RuntimeError("Incomplete author-test source verification")
    # The product modelJob keeps the worker alive on same-key requests; a file
    # change only resets the transcript. Absolutely no page reload/model selection.
    # Block model URLs so an unexpected worker restart cannot redownload weights.
    blocked_attempts = 0
    def block(route):
        nonlocal blocked_attempts
        blocked_attempts += 1
        route.abort()
    registered = []
    try:
        for asset in MODEL_ASSET_URLS:
            page.context.route(asset, block)
            registered.append(asset)
        evaluator(page, model, samples, aggregate_only=True, timeout_ms=90000)
        if blocked_attempts:
            raise RuntimeError("Unexpected model network request was blocked; diagnostic incomplete")
    finally:
        for asset in registered:
            page.context.unroute(asset, block)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--samples-only", action="store_true")
    parser.add_argument("--browser-executable", default=None)
    args = parser.parse_args()
    try:
        samples = load_samples()
    except MissingFFmpeg as exc:
        raise RuntimeError(str(exc)) from None
    except Exception as exc:
        # Do not print remote signed URLs, audio, transcripts, or speaker IDs.
        raise RuntimeError("Public source verification failed: " + type(exc).__name__) from None
    print("Verified source rows", len(samples), "total seconds", round(sum(x[2] for x in samples), 3),
          "dataset revision", DATASET_REV, "author manifest revision", MANIFEST_REV, flush=True)
    if args.samples_only:
        return

    root = Path(__file__).resolve().parents[1]
    worker = (root / "webapp/ovoz-asr.mjs").read_text()
    if not all(pin in worker for pin in MODEL_REVISIONS.values()):
        raise RuntimeError("Product worker model revision changed; re-audit")
    sys.path.insert(0, str(root))
    from playwright.sync_api import sync_playwright
    from serve_web import Site, ThreadingHTTPServer
    executable = args.browser_executable or shutil.which("google-chrome") or shutil.which("chromium")
    options = {"executable_path": executable} if executable else {}
    with ThreadingHTTPServer(("127.0.0.1", 0), Site) as server, sync_playwright() as pw:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(**options)
        try:
            for model in MODEL_KEYS:
                page = browser.new_page()
                try:
                    evaluate(page, f"http://127.0.0.1:{server.server_port}/", model, samples)
                finally:
                    page.close()
        finally:
            browser.close()
            server.shutdown()
    print("PAIR COMPLETE: limited read-speech diagnostic, not independent speaker/dialect benchmark.", flush=True)


if __name__ == "__main__":
    main()
