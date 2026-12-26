"""
Audio Preprocessing and Normalization Utilities for Text2Speech.
Standardizes audio to 24kHz Mono, trims silence, normalizes loudness (RMS),
and segments audio for high-fidelity speech synthesis and training.
"""

from pathlib import Path
from typing import Tuple, List, Optional
import numpy as np
import soundfile as sf
import librosa

TARGET_SR = 24000
TARGET_RMS = 0.1


def load_and_preprocess_audio(
    audio_path: Path | str,
    target_sr: int = TARGET_SR,
    normalize_volume: bool = True,
    trim_silence: bool = True,
    silence_db: float = 25.0,
    max_seconds: Optional[float] = None,
) -> Tuple[np.ndarray, int]:
    """
    Loads audio, converts to mono, resamples to target_sr, trims silence and normalizes RMS.
    Returns: (audio_waveform, sample_rate)
    """
    audio_path = Path(audio_path)
    if not audio_path.exists():
        raise FileNotFoundError(f"Audio file not found: {audio_path}")

    # Load with librosa (automatically converts multi-channel to mono)
    duration = None if max_seconds is None else max_seconds + 1
    wav, sr = librosa.load(str(audio_path), sr=target_sr, mono=True, duration=duration)
    if max_seconds is not None and len(wav) > max_seconds * sr:
        raise ValueError("Recording is too long")
    if not np.isfinite(wav).all():
        raise ValueError("Invalid audio samples")

    # Trim leading and trailing silence
    if trim_silence and len(wav) > 0:
        wav, _ = librosa.effects.trim(wav, top_db=silence_db)

    # Normalize loudness
    if normalize_volume and len(wav) > 0:
        rms = np.sqrt(np.mean(wav**2))
        if rms > 1e-6:
            wav = wav * (TARGET_RMS / rms)
            # Clip to prevent digital distortion
            wav = np.clip(wav, -0.99, 0.99)

    return wav, target_sr


def save_audio(
    wav: np.ndarray,
    output_path: Path | str,
    sample_rate: int = TARGET_SR
) -> Path:
    """Saves a numpy audio array as a 16-bit PCM WAV file."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(output_path), wav, sample_rate, subtype="PCM_16")
    return output_path


def split_audio_by_silence(
    wav: np.ndarray,
    sample_rate: int = TARGET_SR,
    min_silence_len_sec: float = 0.4,
    min_chunk_len_sec: float = 2.0,
    max_chunk_len_sec: float = 12.0,
    silence_db: float = 30.0
) -> List[np.ndarray]:
    """
    Splits long audio into optimal duration chunks (2s - 12s) along silent pauses.
    Useful for cutting long voice recordings into TTS training pairs.
    """
    intervals = librosa.effects.split(
        wav,
        top_db=silence_db,
        frame_length=int(sample_rate * 0.05),
        hop_length=int(sample_rate * 0.01)
    )

    chunks = []
    current_chunk = []
    current_len = 0
    max_samples = int(max_chunk_len_sec * sample_rate)
    min_samples = int(min_chunk_len_sec * sample_rate)

    for start, end in intervals:
        segment = wav[start:end]
        seg_len = len(segment)

        if current_len + seg_len > max_samples and current_len >= min_samples:
            chunks.append(np.concatenate(current_chunk))
            current_chunk = [segment]
            current_len = seg_len
        else:
            current_chunk.append(segment)
            current_len += seg_len

    if current_chunk and current_len >= min_samples:
        chunks.append(np.concatenate(current_chunk))

    return chunks
