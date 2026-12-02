"""
Fetches genuinely distinct, studio-grade 24kHz multi-speaker real human voices
from Hugging Face (`google/fleurs-r` and `mrmuminov/uzbek_voice`), enforces
unique speaker IDs + acoustic diversity (F0 pitch + MFCC cosine distance),
preprocesses to 24kHz mono, and updates `voices/registry.json` & `data/sample_manifest.csv`.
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

# Add project root to sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from config import VOICES_DIR, DATA_DIR, SAMPLE_RATE, TARGET_RMS
from voices.voice_manager import VoiceProfile


def analyze_clip(wav: np.ndarray, sr: int) -> dict | None:
    """Computes acoustic fingerprint (duration, F0, SNR proxy, normalized MFCC)."""
    if wav.ndim > 1:
        wav = wav.mean(axis=1)
    if sr != SAMPLE_RATE:
        wav = librosa.resample(wav.astype(np.float32), orig_sr=sr, target_sr=SAMPLE_RATE)
        sr = SAMPLE_RATE

    trimmed, _ = librosa.effects.trim(wav.astype(np.float32), top_db=28)
    dur = len(trimmed) / sr
    if dur < 4.3 or dur > 11.0:
        return None

    rms = float(np.sqrt(np.mean(trimmed**2)))
    if rms < 0.01:
        return None

    intervals = librosa.effects.split(trimmed, top_db=25)
    speech_dur = sum((e - s) for s, e in intervals) / sr
    if speech_dur / dur < 0.65:
        return None

    norm_wav = trimmed * (TARGET_RMS / rms)
    norm_wav = np.clip(norm_wav, -0.98, 0.98).astype(np.float32)

    f0 = librosa.yin(norm_wav, fmin=60, fmax=380, sr=sr)
    voiced = f0[(f0 > 65) & (f0 < 375)]
    if len(voiced) < 12:
        return None
    med_f0 = float(np.median(voiced))

    mfcc = librosa.feature.mfcc(y=norm_wav, sr=sr, n_mfcc=20)
    mfcc_vec = np.mean(mfcc, axis=1)
    mfcc_norm = mfcc_vec / (np.linalg.norm(mfcc_vec) + 1e-8)

    return {
        "wav": norm_wav,
        "dur": round(dur, 3),
        "med_f0": round(med_f0, 1),
        "mfcc": mfcc_norm,
    }


def pick_distinct_speakers(candidates: list[dict], count: int, min_f0: float, max_f0: float) -> list[dict]:
    """Selects `count` maximally distinct speakers using greedy max-min MFCC + F0 distance."""
    filtered = [c for c in candidates if min_f0 <= c["med_f0"] <= max_f0]
    if len(filtered) < count:
        filtered = candidates[:]
    if not filtered:
        return []

    filtered.sort(key=lambda x: x["dur"], reverse=True)
    selected = [filtered[0]]
    remaining = filtered[1:]

    while len(selected) < count and remaining:
        best_idx = 0
        best_score = -1.0
        for i, cand in enumerate(remaining):
            # Ensure different client_id if present
            if cand.get("speaker_key") and any(cand["speaker_key"] == s.get("speaker_key") for s in selected):
                continue
            min_cos_dist = min(1.0 - float(np.dot(cand["mfcc"], s["mfcc"])) for s in selected)
            min_f0_diff = min(abs(cand["med_f0"] - s["med_f0"]) for s in selected) / 100.0
            score = min_cos_dist * 3.0 + min(min_f0_diff, 0.8)
            if score > best_score:
                best_score = score
                best_idx = i
        selected.append(remaining.pop(best_idx))

    return selected


def load_fleurs_candidates(lang_code: str) -> tuple[list[dict], list[dict]]:
    """Downloads fleurs-r dev split and returns (female_candidates, male_candidates)."""
    print(f"\n[FLEURS-R] Loading {lang_code} dev metadata & audio...")
    tsv_path = hf_hub_download("google/fleurs-r", f"data/{lang_code}/dev.tsv", repo_type="dataset")
    tar_path = hf_hub_download("google/fleurs-r", f"data/{lang_code}/audio/dev.tar.gz", repo_type="dataset")

    df = pd.read_csv(tsv_path, sep="\t", header=None)
    meta_by_name = {}
    for _, row in df.iterrows():
        fname = str(row[1]).strip()
        raw_text = str(row[2]).strip()
        gender = str(row[6]).strip().upper()
        num_samples = int(row[5])
        dur_est = num_samples / 24000.0
        if 5.2 <= dur_est <= 10.5 and len(raw_text) >= 25 and not any(ch.isdigit() for ch in raw_text):
            meta_by_name[fname] = {"text": raw_text, "gender": gender}

    females, males = [], []
    with tarfile.open(tar_path, "r:gz") as tf:
        for member in tf.getmembers():
            if not member.isfile():
                continue
            fname = Path(member.name).name
            if fname not in meta_by_name:
                continue
            fobj = tf.extractfile(member)
            if fobj is None:
                continue
            data, sr = sf.read(io.BytesIO(fobj.read()))
            feat = analyze_clip(data, sr)
            if feat is None:
                continue
            feat["text"] = meta_by_name[fname]["text"]
            feat["source"] = f"fleurs-r/{lang_code}/{fname}"
            if meta_by_name[fname]["gender"] == "FEMALE":
                females.append(feat)
            elif meta_by_name[fname]["gender"] == "MALE":
                males.append(feat)
            if len(females) >= 35 and len(males) >= 35:
                break

    print(f"[FLEURS-R] {lang_code}: {len(females)} female, {len(males)} male clean candidates")
    return females, males


def load_uzbek_voice_males(target_count: int = 12) -> list[dict]:
    """Streams clean, validated Uzbek male speakers from `mrmuminov/uzbek_voice`."""
    print("\n[UZBEK_VOICE] Streaming validated Uzbek male speakers...")
    ds = load_dataset("mrmuminov/uzbek_voice", split="train", streaming=True)
    ds = ds.cast_column("audio", Audio(decode=False))

    candidates = []
    seen_clients = set()
    scanned = 0
    for row in ds:
        scanned += 1
        if scanned > 25000 or len(candidates) >= target_count:
            break
        if row.get("gender") != "Erkak":
            continue
        if row.get("is_valid") == 0.0 or (row.get("downvotes_count") or 0) > 0:
            continue
        if (row.get("upvotes_count") or 0) < 1:
            continue
        cid = str(row.get("client_id", ""))
        if not cid or cid in seen_clients:
            continue
        dur_est = float(row.get("clip_duration") or 0.0)
        text = str(row.get("original_sentence") or "").strip()
        if not (4.6 <= dur_est <= 11.0) or len(text) < 22 or any(ch.isdigit() for ch in text):
            continue

        audio_info = row.get("audio") or {}
        raw_bytes = audio_info.get("bytes")
        if not raw_bytes:
            continue
        try:
            data, sr = sf.read(io.BytesIO(raw_bytes))
        except Exception:
            continue
        feat = analyze_clip(data, sr)
        if feat is None:
            continue
        feat["text"] = text
        feat["speaker_key"] = cid
        feat["source"] = f"uzbek_voice/{cid[:8]}"
        seen_clients.add(cid)
        candidates.append(feat)

    print(f"[UZBEK_VOICE] Scanned {scanned} rows -> found {len(candidates)} unique clean Uzbek male speakers")
    return candidates


def main():
    uz_f, _ = load_fleurs_candidates("uz_uz")
    ru_f, ru_m = load_fleurs_candidates("ru_ru")
    en_f, en_m = load_fleurs_candidates("en_us")
    uz_m = load_uzbek_voice_males(target_count=24)

    picked_uz_f = pick_distinct_speakers(uz_f, 3, min_f0=165, max_f0=310)
    picked_ru_f = pick_distinct_speakers(ru_f, 2, min_f0=165, max_f0=300)
    picked_en_f = pick_distinct_speakers(en_f, 1, min_f0=165, max_f0=290)

    picked_uz_m = pick_distinct_speakers(uz_m, 3, min_f0=80, max_f0=165)
    picked_ru_m = pick_distinct_speakers(ru_m, 2, min_f0=80, max_f0=165)
    picked_en_m = pick_distinct_speakers(en_m, 1, min_f0=80, max_f0=165)

    specs = [
        # Female (6)
        ("nilufar_uz", "Nilufar (O'zbek ayol - Mayin va tabiiy)", "female", "uz",
         "Haqiqiy inson ovozi (FLEURS-R studiya). Yumshoq va ravon o'zbekcha nutq.",
         "female/nilufar.wav", ["uzbek", "female", "studio", "natural"], picked_uz_f[0]),
        ("sevara_uz", "Sevara (O'zbek ayol - Aniq va professional)", "female", "uz",
         "Haqiqiy inson ovozi (FLEURS-R studiya). Aniq diktsiyali biznes va yangiliklar ovozi.",
         "female/sevara.wav", ["uzbek", "female", "studio", "clear"], picked_uz_f[1]),
        ("madina_uz", "Madina (O'zbek ayol - Jonli va samimiy)", "female", "uz",
         "Haqiqiy inson ovozi (FLEURS-R studiya). Zamonaviy podkast va muloqot uslubi.",
         "female/madina.wav", ["uzbek", "female", "studio", "warm"], picked_uz_f[2]),
        ("tatiana_ru", "Tatiana (Rus ayol - Adabiy diktor)", "female", "ru",
         "Настоящий студийный женский голос (FLEURS-R). Выразительная и четкая русская речь.",
         "female/tatiana.wav", ["russian", "female", "studio", "narrative"], picked_ru_f[0]),
        ("elena_ru", "Elena (Rus ayol - Samimiy va iliq)", "female", "ru",
         "Настоящий студийный женский голос (FLEURS-R). Спокойный, доверительный тембр.",
         "female/elena.wav", ["russian", "female", "studio", "warm"], picked_ru_f[1]),
        ("emma_en", "Emma (Ingliz ayol - Xalqaro studiya)", "female", "en",
         "Authentic studio-restored English female voice (FLEURS-R). Crisp and expressive.",
         "female/emma.wav", ["english", "female", "studio", "global"], picked_en_f[0]),

        # Male (6)
        ("jasur_uz", "Jasur (O'zbek erkak - Chuqur bariton)", "male", "uz",
         "Haqiqiy o'zbek erkak diktor ovozi (UzbekVoice). Vazmin va ishonchli ohang.",
         "male/jasur.wav", ["uzbek", "male", "real", "baritone"], picked_uz_m[0]),
        ("anvar_uz", "Anvar (O'zbek erkak - Ravon suhbatdosh)", "male", "uz",
         "Haqiqiy o'zbek erkak ovozi (UzbekVoice). Tabiiy va samimiy suhbat uslubi.",
         "male/anvar.wav", ["uzbek", "male", "real", "natural"], picked_uz_m[1]),
        ("temur_uz", "Temur (O'zbek erkak - Zamonaviy va faol)", "male", "uz",
         "Haqiqiy o'zbek erkak ovozi (UzbekVoice). Energiyali va aniq talaffuz.",
         "male/temur.wav", ["uzbek", "male", "real", "energetic"], picked_uz_m[2]),
        ("dmitry_ru", "Dmitry (Rus erkak - Chuqur diktor)", "male", "ru",
         "Настоящий студийный мужской голос (FLEURS-R). Глубокий и уверенный баритон.",
         "male/dmitry.wav", ["russian", "male", "studio", "deep"], picked_ru_m[0]),
        ("alexei_ru", "Alexei (Rus erkak - Jonli va aniq)", "male", "ru",
         "Настоящий студийный мужской голос (FLEURS-R). Естественная разговорная подача.",
         "male/alexei.wav", ["russian", "male", "studio", "conversational"], picked_ru_m[1]),
        ("david_en", "David (Ingliz erkak - Xalqaro diktor)", "male", "en",
         "Authentic studio-restored English male voice (FLEURS-R). Polished narrator tone.",
         "male/david.wav", ["english", "male", "studio", "executive"], picked_en_m[0]),
    ]

    registry = {}
    manifest_rows = []

    print("\n=== Saving 12 Distinct Real Human Voices ===")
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
        print(f"  ✓ {vid:12s} | {gender:6s} | {lang} | dur={clip['dur']:.2f}s | F0={clip['med_f0']:5.1f}Hz | src={clip['source']}")

    registry_file = VOICES_DIR / "registry.json"
    with open(registry_file, "w", encoding="utf-8") as f:
        json.dump(registry, f, indent=2, ensure_ascii=False)

    manifest_file = DATA_DIR / "sample_manifest.csv"
    pd.DataFrame(manifest_rows).to_csv(manifest_file, index=False)
    print(f"\nUpdated {registry_file} and {manifest_file} successfully!")


if __name__ == "__main__":
    main()
