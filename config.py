"""
Configuration and settings for Text2Speech (F5-TTS Multi-Speaker Trilingual Engine).
"""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

# Directory layout
MODELS_DIR = BASE_DIR / "models"
CHECKPOINTS_DIR = MODELS_DIR / "checkpoints"
VOICES_DIR = BASE_DIR / "voices"
OUTPUT_DIR = BASE_DIR / "outputs"
DATA_DIR = BASE_DIR / "data"

for d in [MODELS_DIR, CHECKPOINTS_DIR, VOICES_DIR, OUTPUT_DIR, DATA_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# Hugging Face Model identifiers
HF_UZBEK_MODEL_ID = "mrmuminov/f5-tts-uzbek"
HF_CHATTERBOX_UZ_ID = "Abduqayum/uzbek-tts-natural-speech-chatterbox"
HF_CHATTERBOX_BASE_ID = "ResembleAI/chatterbox"
HF_BASE_MODEL_ID = "SWivid/F5-TTS"
HF_RUSSIAN_MODEL_ID = "Misha24-10/F5-TTS_RUSSIAN"
HF_OMNIVOICE_ID = "k2-fsa/OmniVoice"

# Kokoro-82M ONNX release assets (English ultra-fast CPU/GPU synthesis)
KOKORO_MODEL_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx"
KOKORO_VOICES_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin"

CHATTERBOX_UZ_DIR = CHECKPOINTS_DIR / "chatterbox_uz"
RU_F5_DIR = CHECKPOINTS_DIR / "ru_f5"
EN_F5_DIR = CHECKPOINTS_DIR / "en_f5"
OMNIVOICE_DIR = CHECKPOINTS_DIR / "omnivoice"
KOKORO_DIR = CHECKPOINTS_DIR / "kokoro"
for d in [CHATTERBOX_UZ_DIR, RU_F5_DIR, EN_F5_DIR, OMNIVOICE_DIR, KOKORO_DIR]:
    d.mkdir(parents=True, exist_ok=True)

DEFAULT_ENGINE = "omnivoice"

# Device configuration (auto-detect CUDA or fallback to CPU)
try:
    import torch
    DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
    HAS_TORCH = True
except ImportError:
    DEVICE = "cpu"
    HAS_TORCH = False

# Audio parameters
SAMPLE_RATE = 24000
HOP_LENGTH = 256
WIN_LENGTH = 1024
N_MEL_CHANNELS = 100
TARGET_RMS = 0.1

# Inference defaults
DEFAULT_NFE_STEP = 32      # Number of function evaluations (Flow Matching steps: 16-32 is optimal)
DEFAULT_SPEED = 1.0         # Speech rate (0.8 - 1.3)
DEFAULT_CROSS_FADE = 0.15   # Overlap cross-fade between sentence chunks

# Training defaults
TRAIN_CONFIG = {
    "learning_rate": 2e-5,
    "batch_size_per_gpu": 2,
    "gradient_accumulation_steps": 4,
    "max_samples": 64,
    "epochs": 50,
    "save_per_updates": 500,
    "last_per_steps": 1000,
    "mixed_precision": "fp16" if (HAS_TORCH and torch.cuda.is_available()) else "no",
    "use_8bit_adam": True,
    "weight_decay": 0.01,
}
