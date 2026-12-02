"""
Download script for F5-TTS Uzbek checkpoint from Hugging Face.
"""

import sys
import os
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import CHECKPOINTS_DIR, HF_UZBEK_MODEL_ID


def download_with_progress(url: str, output_path: Path):
    if output_path.exists() and output_path.stat().st_size > 100_000_000:
        print(f"[Exists] {output_path.name} already downloaded ({output_path.stat().st_size / (1024*1024):.1f} MB)")
        return

    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req) as resp:
        total_size = int(resp.headers.get("Content-Length", 0))
        output_path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = output_path.with_suffix(".tmp")

        print(f"Downloading {output_path.name} ({total_size / (1024*1024):.1f} MB)...")
        downloaded = 0
        last_pct = -1

        with open(temp_path, "wb") as f:
            while True:
                chunk = resp.read(2 * 1024 * 1024) # 2MB chunks
                if not chunk:
                    break
                f.write(chunk)
                downloaded += len(chunk)
                if total_size > 0:
                    pct = int((downloaded / total_size) * 100)
                    if pct >= last_pct + 10:
                        last_pct = pct
                        mb = downloaded / (1024 * 1024)
                        print(f"Progress: {pct}% ({mb:.1f} / {total_size / (1024*1024):.1f} MB)")

        temp_path.rename(output_path)
        print(f"Successfully downloaded to: {output_path}")


def main():
    target_ckpt = CHECKPOINTS_DIR / "uz_f5_model.safetensors"
    url = f"https://huggingface.co/{HF_UZBEK_MODEL_ID}/resolve/main/model.safetensors"
    download_with_progress(url, target_ckpt)


if __name__ == "__main__":
    main()
