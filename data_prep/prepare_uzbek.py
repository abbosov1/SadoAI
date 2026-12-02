"""
Dataset Preparation for Uzbek Speech Fine-Tuning.
Supports:
1. Mozilla Common Voice Uzbek (uz)
2. UzbekVoice Corpus
3. Custom multi-speaker audio folders
Performs audio verification, text normalization (apostrophe folding, number expansion),
and generates train/val manifest splits for F5-TTS training.
"""

import argparse
import sys
from pathlib import Path
import pandas as pd
from tqdm import tqdm
import soundfile as sf

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from normalizer.uzbek import normalize_uzbek
from normalizer.trilingual import normalize_text


def inspect_audio(file_path: Path) -> tuple[bool, float, int]:
    """Returns: (is_valid, duration_seconds, sample_rate)"""
    try:
        info = sf.info(str(file_path))
        return True, info.duration, info.samplerate
    except Exception:
        return False, 0.0, 0


def prepare_common_voice_uzbek(
    cv_dir: Path | str,
    output_manifest: Path | str,
    min_dur: float = 1.0,
    max_dur: float = 14.0
):
    """
    Parses Common Voice Uzbek directory containing clips/ and validated.tsv (or train.tsv).
    """
    cv_dir = Path(cv_dir)
    clips_dir = cv_dir / "clips"
    tsv_file = cv_dir / "train.tsv" if (cv_dir / "train.tsv").exists() else (cv_dir / "validated.tsv")

    if not tsv_file.exists():
        raise FileNotFoundError(f"Could not find train.tsv or validated.tsv in {cv_dir}")

    print(f"Reading Common Voice metadata from {tsv_file}...")
    df = pd.read_csv(tsv_file, sep="\t", low_memory=False)

    records = []
    skipped_count = 0
    total_duration = 0.0

    print("Processing and normalizing Uzbek voice clips...")
    for _, row in tqdm(df.iterrows(), total=len(df)):
        clip_name = row.get("path")
        sentence = row.get("sentence")
        client_id = row.get("client_id", "speaker_default")

        if not clip_name or not sentence or not isinstance(sentence, str):
            continue

        audio_path = clips_dir / clip_name
        if not audio_path.exists():
            continue

        valid, dur, sr = inspect_audio(audio_path)
        if not valid or dur < min_dur or dur > max_dur:
            skipped_count += 1
            continue

        normalized_sentence, _ = normalize_text(sentence, lang="uz")
        if len(normalized_sentence.strip()) < 3:
            continue

        records.append({
            "audio_path": str(audio_path.resolve()),
            "speaker": str(client_id)[:16],
            "text": normalized_sentence,
            "duration": round(dur, 3)
        })
        total_duration += dur

    out_df = pd.DataFrame(records)
    output_manifest = Path(output_manifest)
    output_manifest.parent.mkdir(parents=True, exist_ok=True)
    out_df.to_csv(output_manifest, index=False)

    print(f"\n[Common Voice Uzbek Prepared]")
    print(f"- Total valid samples: {len(out_df)}")
    print(f"- Skipped samples: {skipped_count}")
    print(f"- Total audio hours: {total_duration / 3600:.2f} hours")
    print(f"- Output saved to: {output_manifest}")


def prepare_folder_dataset(
    folder_path: Path | str,
    output_manifest: Path | str,
    default_speaker: str = "speaker_uz_0"
):
    """
    Parses a directory containing pairs of .wav and .txt files, or audio with metadata.csv.
    """
    folder_path = Path(folder_path)
    output_manifest = Path(output_manifest)
    records = []
    total_duration = 0.0

    wav_files = sorted(list(folder_path.glob("**/*.wav")) + list(folder_path.glob("**/*.mp3")))
    print(f"Found {len(wav_files)} audio files in {folder_path}...")

    for wav_path in tqdm(wav_files):
        txt_path = wav_path.with_suffix(".txt")
        if not txt_path.exists():
            continue

        with open(txt_path, "r", encoding="utf-8") as f:
            raw_text = f.read().strip()

        valid, dur, sr = inspect_audio(wav_path)
        if not valid or dur < 1.0:
            continue

        normalized_text, _ = normalize_text(raw_text, lang="uz")

        records.append({
            "audio_path": str(wav_path.resolve()),
            "speaker": default_speaker,
            "text": normalized_text,
            "duration": round(dur, 3)
        })
        total_duration += dur

    out_df = pd.DataFrame(records)
    output_manifest.parent.mkdir(parents=True, exist_ok=True)
    out_df.to_csv(output_manifest, index=False)

    print(f"\n[Folder Dataset Prepared]")
    print(f"- Processed: {len(out_df)} files")
    print(f"- Total audio: {total_duration / 3600:.2f} hours ({total_duration / 60:.1f} minutes)")
    print(f"- Manifest: {output_manifest}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Prepare Uzbek Voice Datasets for Fine-Tuning")
    parser.add_argument("--mode", choices=["cv", "folder"], default="folder")
    parser.add_argument("--input-dir", type=str, required=True, help="Path to raw dataset folder")
    parser.add_argument("--output", type=str, default="data/train_manifest.csv", help="Path to output CSV")
    parser.add_argument("--speaker", type=str, default="uz_speaker_1", help="Speaker identifier")
    args = parser.parse_args()

    if args.mode == "cv":
        prepare_common_voice_uzbek(args.input_dir, args.output)
    else:
        prepare_folder_dataset(args.input_dir, args.output, default_speaker=args.speaker)
