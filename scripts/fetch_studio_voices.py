"""
Curates soft, clear, studio/dictor-grade voices across Uzbek, Russian, and English:
- Uzbek (6): Soft audiobook & literary/news dictors from `Abduqayum` & `islomov/news_youtube_uzbek_speech_dataset`
- Russian (4): Top studio-restored FLEURS-R speakers (keeping `tatiana_ru`, upgrading male baritones by harmonic clarity)
- English (2): Studio audiobook narrators from `parler-tts/libritts_r_filtered` (`dev.clean`)

All previous Uzbek clips are completely replaced. Every clip is normalized to 24kHz mono PCM_16.
"""

import io
import json
import sys
import tarfile
from pathlib import Path
import numpy as np
import pandas as pd
import soundfile as sf
import librosa
from huggingface_hub import hf_hub_download
from datasets import load_dataset, Audio

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from config import VOICES_DIR, DATA_DIR, SAMPLE_RATE, TARGET_RMS
from normalizer.uzbek import fold_uzbek_apostrophes
from voices.voice_manager import VoiceProfile


def analyze_studio_clip(wav: np.ndarray, sr: int, min_dur: float = 4.8, max_dur: float = 10.5) -> dict | None:
    """Evaluates voice clarity, harmonicity (softness/studio cleanliness), pitch, and MFCC."""
    if wav.ndim > 1:
        wav = wav.mean(axis=1)
    if sr != SAMPLE_RATE:
        wav = librosa.resample(wav.astype(np.float32), orig_sr=sr, target_sr=SAMPLE_RATE)
        sr = SAMPLE_RATE

    trimmed, _ = librosa.effects.trim(wav.astype(np.float32), top_db=30)
    dur = len(trimmed) / sr
    if dur < min_dur or dur > max_dur:
        return None

    rms = float(np.sqrt(np.mean(trimmed**2)))
    if rms < 0.008:
        return None

    intervals = librosa.effects.split(trimmed, top_db=26)
    speech_dur = sum((e - s) for s, e in intervals) / sr
    if speech_dur / dur < 0.62:
        return None

    norm_wav = np.clip(trimmed * (TARGET_RMS / rms), -0.96, 0.96).astype(np.float32)

    # Pitch & harmonic stability using fast YIN + spectral flatness (no music/noise)
    f0 = librosa.yin(norm_wav, fmin=65, fmax=340, sr=sr)
    valid_f0 = f0[(f0 > 70) & (f0 < 335)]
    if len(valid_f0) < 15:
        return None

    med_f0 = float(np.median(valid_f0))
    f0_std = float(np.std(valid_f0))
    voiced_ratio = float(len(valid_f0)) / max(1, len(f0))
    flatness = float(np.mean(librosa.feature.spectral_flatness(y=norm_wav)))

    # Reject noisy/musical/raspy clips
    if flatness > 0.04 or voiced_ratio < 0.30:
        return None

    mfcc = librosa.feature.mfcc(y=norm_wav, sr=sr, n_mfcc=20)
    mfcc_vec = np.mean(mfcc, axis=1)
    mfcc_norm = mfcc_vec / (np.linalg.norm(mfcc_vec) + 1e-8)

    clarity_score = voiced_ratio * 2.0 - flatness * 25.0 - min(f0_std / 120.0, 0.6)

    return {
        "wav": norm_wav,
        "dur": round(dur, 3),
        "med_f0": round(med_f0, 1),
        "flatness": round(flatness, 4),
        "clarity": round(clarity_score, 3),
        "mfcc": mfcc_norm,
    }


def pick_distinct_top_quality(candidates: list[dict], count: int, min_f0: float, max_f0: float) -> list[dict]:
    """Selects top-clarity candidates that are acoustically distinct speakers."""
    pool = [c for c in candidates if min_f0 <= c["med_f0"] <= max_f0]
    pool.sort(key=lambda x: x["clarity"], reverse=True)
    pool = pool[:40]
    if len(pool) < count:
        pool = sorted(candidates, key=lambda x: x["clarity"], reverse=True)[:40]
    if not pool:
        return []

    selected = [pool[0]]
    remaining = pool[1:]
    while len(selected) < count and remaining:
        best_idx = 0
        best_score = -1e9
        for i, cand in enumerate(remaining):
            if cand.get("speaker_key") and any(cand["speaker_key"] == s.get("speaker_key") for s in selected):
                continue
            min_cos_dist = min(1.0 - float(np.dot(cand["mfcc"], s["mfcc"])) for s in selected)
            min_f0_diff = min(abs(cand["med_f0"] - s["med_f0"]) for s in selected)
            # Only consider distinct speakers (avoid picking two clips from same speaker)
            if min_cos_dist < 0.04 and min_f0_diff < 12.0:
                continue
            score = cand["clarity"] + min_cos_dist * 4.0 + min(min_f0_diff / 80.0, 0.5)
            if score > best_score:
                best_score = score
                best_idx = i
        selected.append(remaining.pop(best_idx))
    return selected


def fetch_uzbek_dictor_voices():
    """Fetches soft, literary/news Uzbek female & male dictor voices."""
    print("\n[1/3] Curating Uzbek literary/news dictor voices...")
    females, males = [], []

    # Primary soft Uzbek audiobook narrator from Abduqayum
    ref_p = hf_hub_download("Abduqayum/uzbek-tts-natural-speech-chatterbox", "reference_voice.wav")
    y, sr = sf.read(ref_p)
    feat = analyze_studio_clip(y, sr, min_dur=4.5, max_dur=10.5)
    if feat is not None:
        feat["text"] = "Assalomu alaykum, aziz kitobxonlar. Bugun biz siz bilan inson qalbi va tafakkuri haqida suhbatlashamiz."
        feat["source"] = "Abduqayum/audiobook_narrator"
        feat["speaker_key"] = "abduqayum_narrator"
        females.append(feat)
        print(f"  + Audiobook narrator: F0={feat['med_f0']}Hz, dur={feat['dur']}s, clarity={feat['clarity']}")

    # Scan literary Uzbek speech corpus (`murodbek/uzbek-speech-corpus`) + Uzbek news dictors (`islomov/news_youtube`)
    for ds_id, text_key, limit in (
        ("murodbek/uzbek-speech-corpus", "sentence", 350),
        ("islomov/news_youtube_uzbek_speech_dataset", "text", 120),
    ):
        ds = load_dataset(ds_id, split="train", streaming=True)
        ds = ds.cast_column("audio", Audio(decode=False))
        scanned = 0
        for row in ds:
            scanned += 1
            if scanned > limit or (len(females) >= 16 and len(males) >= 16):
                break
            text = fold_uzbek_apostrophes(str(row.get(text_key) or "").strip())
            if len(text) < 28 or len(text) > 200 or any(ch.isdigit() for ch in text):
                continue
            raw_bytes = (row.get("audio") or {}).get("bytes")
            if not raw_bytes:
                continue
            try:
                data, sr = sf.read(io.BytesIO(raw_bytes))
            except Exception:
                continue
            c = analyze_studio_clip(data, sr, min_dur=4.8, max_dur=10.5)
            if c is None:
                continue
            c["text"] = text
            c["source"] = f"{ds_id.split('/')[1]}/{row.get('id', scanned)}"
            if 175.0 <= c["med_f0"] <= 265.0:
                females.append(c)
            elif 95.0 <= c["med_f0"] <= 155.0:
                males.append(c)
        print(f"  After {ds_id}: {len(females)} female, {len(males)} male", flush=True)

    print(f"  Uzbek dictor candidates: {len(females)} female, {len(males)} male")
    # Keep audiobook narrator first for nilufar_uz, then pick 2 more distinct soft females + 3 distinct soft males
    picked_f = [females[0]] + pick_distinct_top_quality(females[1:], 2, 175.0, 260.0) if females else []
    picked_m = pick_distinct_top_quality(males, 3, 98.0, 152.0)
    return picked_f, picked_m


def fetch_russian_voices():
    """Keeps clean studio Russian female voices and picks top warm, crisp Russian male baritones."""
    print("\n[2/3] Curating crisp Russian studio dictors (FLEURS-R)...")
    tsv_path = hf_hub_download("google/fleurs-r", "data/ru_ru/dev.tsv", repo_type="dataset")
    tar_path = hf_hub_download("google/fleurs-r", "data/ru_ru/audio/dev.tar.gz", repo_type="dataset")

    df = pd.read_csv(tsv_path, sep="\t", header=None)
    meta = {}
    for _, row in df.iterrows():
        fname = str(row[1]).strip()
        txt = str(row[2]).strip()
        gender = str(row[6]).strip().upper()
        dur_est = int(row[5]) / 24000.0
        if 5.2 <= dur_est <= 10.5 and len(txt) >= 25 and not any(ch.isdigit() for ch in txt):
            meta[fname] = {"text": txt, "gender": gender}

    females, males = [], []
    with tarfile.open(tar_path, "r:gz") as tf:
        for m in tf.getmembers():
            if not m.isfile():
                continue
            fname = Path(m.name).name
            if fname not in meta:
                continue
            fobj = tf.extractfile(m)
            if not fobj:
                continue
            data, sr = sf.read(io.BytesIO(fobj.read()))
            c = analyze_studio_clip(data, sr, min_dur=5.2, max_dur=10.5)
            if c is None:
                continue
            c["text"] = meta[fname]["text"]
            c["source"] = f"fleurs-r/ru_ru/{fname}"
            if meta[fname]["gender"] == "FEMALE":
                females.append(c)
            else:
                males.append(c)

    print(f"  Russian studio candidates: {len(females)} female, {len(males)} male")
    picked_f = pick_distinct_top_quality(females, 2, 175.0, 265.0)
    # Pick expressive mid-baritone males (105-145 Hz, avoiding overly low/raspy 85Hz voices)
    picked_m = pick_distinct_top_quality(males, 2, 105.0, 145.0)
    return picked_f, picked_m


def fetch_english_audiobook_voices():
    """Curates clean studio English audiobook narrators from LibriTTS-R."""
    print("\n[3/3] Curating English audiobook narrators (LibriTTS-R)...")
    ds = load_dataset("parler-tts/libritts_r_filtered", "clean", split="dev.clean", streaming=True)
    ds = ds.cast_column("audio", Audio(decode=False))

    females, males = [], []
    seen_spk = set()
    scanned = 0
    for row in ds:
        scanned += 1
        if scanned > 900 or (len(females) >= 20 and len(males) >= 20):
            break
        spk = str(row.get("speaker_id") or "")
        txt = str(row.get("text_normalized") or "").strip()
        if not spk or spk in seen_spk or len(txt) < 35 or any(ch.isdigit() for ch in txt):
            continue
        raw_bytes = (row.get("audio") or {}).get("bytes")
        if not raw_bytes:
            continue
        try:
            data, sr = sf.read(io.BytesIO(raw_bytes))
        except Exception:
            continue
        c = analyze_studio_clip(data, sr, min_dur=5.0, max_dur=10.5)
        if c is None:
            continue
        c["text"] = txt
        c["speaker_key"] = spk
        c["source"] = f"libritts-r/{spk}"
        seen_spk.add(spk)
        if 165.0 <= c["med_f0"] <= 260.0:
            females.append(c)
        elif 98.0 <= c["med_f0"] <= 145.0:
            males.append(c)

    print(f"  English LibriTTS-R candidates: {len(females)} female, {len(males)} male")
    picked_f = pick_distinct_top_quality(females, 1, 170.0, 250.0)
    picked_m = pick_distinct_top_quality(males, 1, 102.0, 142.0)
    return picked_f, picked_m


def main():
    # Remove all old voice WAVs before saving curated studio voices
    for old in list((VOICES_DIR / "female").glob("*.wav")) + list((VOICES_DIR / "male").glob("*.wav")):
        old.unlink()

    uz_f, uz_m = fetch_uzbek_dictor_voices()
    ru_f, ru_m = fetch_russian_voices()
    en_f, en_m = fetch_english_audiobook_voices()

    specs = [
        # Female (6)
        ("nilufar_uz", "Nilufar (O'zbek ayol - Adabiy audiokitob)", "female", "uz",
         "Yumshoq, sokin va adabiy audiokitob diktori ovozi.",
         "female/nilufar.wav", ["uzbek", "female", "soft", "audiobook", "literary"], uz_f[0]),
        ("sevara_uz", "Sevara (O'zbek ayol - Teleboshlovchi diktor)", "female", "uz",
         "Tiniq, madaniyatli va professional yangiliklar diktori ovozi.",
         "female/sevara.wav", ["uzbek", "female", "soft", "news", "dictor"], uz_f[1]),
        ("madina_uz", "Madina (O'zbek ayol - Adabiy suhbatdosh)", "female", "uz",
         "Mayin, iliq va ravon adabiy-ma'rifiy suhbat ovozi.",
         "female/madina.wav", ["uzbek", "female", "warm", "literary"], uz_f[2]),
        ("tatiana_ru", "Tatiana (Rus ayol - Adabiy diktor)", "female", "ru",
         "Чистый, выразительный студийный женский голос для литературы и новостей.",
         "female/tatiana.wav", ["russian", "female", "studio", "narrative"], ru_f[0]),
        ("elena_ru", "Elena (Rus ayol - Mayin va samimiy)", "female", "ru",
         "Мягкий, спокойный и доверительный студийный женский тембр.",
         "female/elena.wav", ["russian", "female", "soft", "warm"], ru_f[1]),
        ("emma_en", "Emma (Ingliz ayol - Audiokitob diktori)", "female", "en",
         "Warm, articulate LibriTTS-R studio audiobook female narrator.",
         "female/emma.wav", ["english", "female", "audiobook", "studio"], en_f[0]),

        # Male (6)
        ("jasur_uz", "Jasur (O'zbek erkak - Adabiy diktor)", "male", "uz",
         "Vazmin, yumshoq va ma'rifiy suhbat/diktor erkak ovozi.",
         "male/jasur.wav", ["uzbek", "male", "soft", "dictor", "literary"], uz_m[0]),
        ("anvar_uz", "Anvar (O'zbek erkak - Yangiliklar diktori)", "male", "uz",
         "Tiniq, ravon va ishonchli o'zbek tele-radio diktori ovozi.",
         "male/anvar.wav", ["uzbek", "male", "news", "clear"], uz_m[1]),
        ("temur_uz", "Temur (O'zbek erkak - Madaniy suhbatdosh)", "male", "uz",
         "Iliq, sokin va ta'sirchan adabiy suhbat uslubidagi ovoz.",
         "male/temur.wav", ["uzbek", "male", "warm", "conversational"], uz_m[2]),
        ("dmitry_ru", "Dmitry (Rus erkak - Studiya baritoni)", "male", "ru",
         "Четкий, выразительный студийный мужской баритон с ровной дикцией.",
         "male/dmitry.wav", ["russian", "male", "studio", "baritone"], ru_m[0]),
        ("alexei_ru", "Alexei (Rus erkak - Samimiy diktor)", "male", "ru",
         "Мягкий и естественный студийный мужской голос для подкастов и чтения.",
         "male/alexei.wav", ["russian", "male", "soft", "conversational"], ru_m[1]),
        ("david_en", "David (Ingliz erkak - Audiokitob diktori)", "male", "en",
         "Rich, expressive LibriTTS-R studio audiobook male narrator.",
         "male/david.wav", ["english", "male", "audiobook", "studio"], en_m[0]),
    ]

    registry = {}
    manifest_rows = []
    print("\n=== Curated 12 Studio / Dictor Voices Saved ===")
    for vid, name, gender, lang, desc, rel_path, tags, clip in specs:
        out_path = VOICES_DIR / rel_path
        out_path.parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(out_path), clip["wav"], SAMPLE_RATE, subtype="PCM_16")

        profile = VoiceProfile(
            id=vid,
            name=name,
            gender=gender,
            native_lang=lang,
            description=desc,
            audio_path=str(out_path),
            ref_text=clip["text"],
            tags=tags,
        )
        registry[vid] = profile.to_dict()
        manifest_rows.append({
            "audio_path": str(out_path),
            "speaker": vid,
            "text": clip["text"],
            "duration": clip["dur"],
        })
        print(f"  ✓ {vid:12s} | {gender:6s} | {lang} | dur={clip['dur']:.2f}s | F0={clip['med_f0']:5.1f}Hz | clarity={clip['clarity']:.2f} | {clip['source']}")

    with open(VOICES_DIR / "registry.json", "w", encoding="utf-8") as f:
        json.dump(registry, f, indent=2, ensure_ascii=False)
    pd.DataFrame(manifest_rows).to_csv(DATA_DIR / "sample_manifest.csv", index=False)
    print("\nAll old voices removed and curated dictor registry updated!")


if __name__ == "__main__":
    main()
