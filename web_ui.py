"""
SadoAI — Executive Liquid Glass Web Studio & Admin Panel Launcher.
Runs the FastAPI + Liquid Glass SPA on http://0.0.0.0:7860.
"""

import os
import sys
from pathlib import Path

os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")

import uvicorn

# Add project root to sys.path
BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from server.api import app  # noqa: E402


def main():
    port = int(os.environ.get("PORT", "7860"))
    print("\n========================================================")
    print("   SadoAI — Executive Liquid Glass Studio & Admin Panel")
    print(f"   URL: http://localhost:{port}")
    print("========================================================\n")
    uvicorn.run(app, host="0.0.0.0", port=port, log_level="info")


if __name__ == "__main__":
    main()
