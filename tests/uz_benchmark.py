"""Paired, reproducible browser comparison. No audio or transcripts in reports."""
from io import BytesIO
import os
from pathlib import Path
import sys
import tempfile
import threading

import numpy as np
import pyarrow.parquet as pq
import soundfile as sf
from playwright.sync_api import sync_playwright
from scipy.signal import resample_poly
from uz_assets import fetch, PODCAST, FLEURS

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from serve_web import Site, ThreadingHTTPServer

DATA = {
    "podcast": (PODCAST, "a397215c80771174cdc63ef83dce79bf8d6c06fd", "data/train-00000-of-00026.parquet"),
    "fleurs": (FLEURS, "70bb2e84b976b7e960aa89f1c648e09c59f894dd", "parquet-data/uz_uz/test-00000-of-00001.parquet"),
}
COUNT = int(os.environ.get("UZ_COUNT", "6"))


def load_samples(group):
    repo, rev, file = DATA[group]
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "split.parquet"
        fetch(f"https://huggingface.co/datasets/{repo}/resolve/{rev}/{file}", path)
        source = pq.ParquetFile(path)
        print("Source", group, rev, source.schema_arrow.names, flush=True)
        items = []
        for batch in source.iter_batches(batch_size=12):
            for row in batch.to_pylist():
                gold = row.get('transcription') or row.get('text') or row.get('sentence')
                audio = row['audio']
                if isinstance(audio, dict):
                    audio = audio['bytes']
                if not audio or not gold:
                    continue
                samples, rate = sf.read(BytesIO(audio), dtype='float32', always_2d=True)
                if not 2 <= len(samples)/rate <= 25:
                    continue
                wave = samples.mean(axis=1)
                if rate != 16000:
                    wave = resample_poly(wave, 16000, rate)
                buf = BytesIO()
                sf.write(buf, wave, 16000, format='WAV')
                items.append((buf.getvalue(), gold))
                if len(items) == COUNT:
                    return items
        raise RuntimeError("Insufficient samples")


def evaluate(page, url, mode, sets):
    page.goto(url, wait_until="domcontentloaded")
    page.wait_for_function("() => document.querySelector('#voice').options.length>0")
    page.evaluate("""async mode => {
        const {spokenTerms}=await import('./words.mjs')
        const worker=new Worker(mode,{type:'module'})
        window.score=async ([gold,region])=>{
            const {measure}=await import('./quality.mjs')
            const {transcribeFile}=await import('./stream.mjs')
            const started=performance.now()
            const recognize=arr=>new Promise((resolve,reject)=>{
                worker.onerror=e=>reject(Error(e.message))
                worker.onmessage=({data})=>{
                    if(data.error)reject(Error(data.error))
                    if(data.result)resolve(data.result)
                }
                worker.postMessage({arr,terms:spokenTerms(region)},[arr.buffer])
            })
            const {result}=await transcribeFile(document.querySelector('#clip').files[0],recognize,new AbortController().signal,()=>{})
            const {edits,total}=measure(gold,result.text)
            return [edits,total,Math.round(performance.now()-started)]
        }
    }""", mode)
    cases=[(group,'',items) for group,items in sets.items()]
    if 'podcast' in sets and 'ovoz-asr' in mode:
        cases.append(('podcast','tashkent',sets['podcast']))
    for group, region, samples in cases:
        errors = words = elapsed = 0
        for i, (pcm, gold) in enumerate(samples):
            page.set_input_files("#clip", {"name":"sample.wav","mimeType":"audio/wav","buffer":pcm})
            e, n, ms = page.evaluate("args => window.score(args)", [gold,region])
            errors += e
            words += n
            elapsed += ms
            print("Result", mode, group, region or "general", i, e, n, ms, flush=True)
        print("Bench", mode, group, region or "general", len(samples), errors, words,
              round(100*errors/words, 2), elapsed, flush=True)


if __name__ == '__main__':
    samples = {'demo': [((Path(__file__).resolve().parents[1]/'webapp/uz.wav').read_bytes(),
                         'Toshkentdan Samarqandga soat sakkizda jo‘naymiz.')]}
    missing = []
    for group in DATA:
        try:
            samples[group] = load_samples(group)
        except Exception as exc:
            print('WARN', group, str(exc)[:170], flush=True)
            missing.append(group)
    with ThreadingHTTPServer(("127.0.0.1",0),Site) as server, sync_playwright() as pw:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        browser=pw.chromium.launch(channel="chrome")
        try:
            choices={'ovoz':'./ovoz-asr.mjs','large':'./ovoz-asr.mjs?size=600','whisper':'./uz-asr.js'}
            # Split by model on CI so a slow Whisper run cannot hide CTC metrics.
            for key in os.getenv('UZ_MODELS','ovoz,large,whisper').split(','):
                mode=choices[key]
                page=browser.new_page()
                evaluate(page,f"http://127.0.0.1:{server.server_port}/",mode,samples)
                page.close()
        finally:
            browser.close()
            server.shutdown()
    if missing:
        raise RuntimeError(f'Missing groups: {missing}')
