"""
PyTorch Dataset and DataLoader for F5-TTS Fine-Tuning.
Loads paired audio and text transcripts, computes Mel Spectrograms,
and applies tokenization for trilingual speech training.
"""

from pathlib import Path
from typing import List, Dict, Optional
import torch
from torch.utils.data import Dataset, DataLoader
import torchaudio
import pandas as pd
import numpy as np

from config import SAMPLE_RATE, HOP_LENGTH, WIN_LENGTH, N_MEL_CHANNELS, TARGET_RMS
from normalizer.trilingual import normalize_text


class TextAudioDataset(Dataset):
    def __init__(
        self,
        manifest_path: Path | str,
        vocab_path: Path | str,
        sample_rate: int = SAMPLE_RATE,
        max_duration_sec: float = 14.0,
        min_duration_sec: float = 1.0,
    ):
        self.manifest_path = Path(manifest_path)
        self.sample_rate = sample_rate
        self.max_duration_sec = max_duration_sec
        self.min_duration_sec = min_duration_sec

        # Load vocab
        self.char2idx, self.idx2char = self.load_vocab(vocab_path)

        # Load metadata
        df = pd.read_csv(self.manifest_path)
        self.samples = df.to_dict(orient="records")

        # Mel Spectrogram transform (matches Vocos / F5-TTS MelSpec settings)
        self.mel_transform = torchaudio.transforms.MelSpectrogram(
            sample_rate=self.sample_rate,
            n_fft=WIN_LENGTH,
            win_length=WIN_LENGTH,
            hop_length=HOP_LENGTH,
            n_mels=N_MEL_CHANNELS,
            power=1.0,
            center=True,
            normalized=False,
            norm=None,
        )

    @staticmethod
    def load_vocab(vocab_path: Path | str) -> tuple[Dict[str, int], Dict[int, str]]:
        char2idx = {}
        idx2char = {}
        with open(vocab_path, "r", encoding="utf-8") as f:
            for idx, line in enumerate(f):
                char = line.rstrip("\r\n")
                char2idx[char] = idx
                idx2char[idx] = char
        return char2idx, idx2char

    def text_to_sequence(self, text: str) -> List[int]:
        """Maps character sequence to token IDs in vocabulary."""
        seq = []
        for ch in text:
            if ch in self.char2idx:
                seq.append(self.char2idx[ch])
            elif ch.lower() in self.char2idx:
                seq.append(self.char2idx[ch.lower()])
            else:
                # Fallback to space or unknown token
                seq.append(self.char2idx.get(" ", 0))
        return seq

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, idx: int) -> dict:
        item = self.samples[idx]
        audio_path = item["audio_path"]
        raw_text = str(item["text"])
        speaker = str(item.get("speaker", "default"))

        # Normalize text trilingually
        norm_text, lang = normalize_text(raw_text)
        token_ids = self.text_to_sequence(norm_text)

        # Load and resample audio
        wav, sr = torchaudio.load(audio_path)
        if wav.shape[0] > 1:
            wav = torch.mean(wav, dim=0, keepdim=True)
        if sr != self.sample_rate:
            resampler = torchaudio.transforms.Resample(orig_freq=sr, new_freq=self.sample_rate)
            wav = resampler(wav)

        # RMS volume normalization
        rms = torch.sqrt(torch.mean(wav**2))
        if rms > 1e-6:
            wav = wav * (TARGET_RMS / rms)
            wav = torch.clamp(wav, -0.99, 0.99)

        # Compute Mel Spectrogram
        mel = self.mel_transform(wav).squeeze(0)  # [n_mels, time]
        mel = torch.log(torch.clamp(mel, min=1e-5))

        return {
            "mel": mel,
            "text_tokens": torch.tensor(token_ids, dtype=torch.long),
            "text": norm_text,
            "speaker": speaker,
            "duration": wav.shape[-1] / self.sample_rate
        }


def collate_fn(batch: list[dict]) -> dict:
    """Pads variable length mel spectrograms and text token sequences."""
    mel_list = [b["mel"].transpose(0, 1) for b in batch] # [time, n_mels]
    token_list = [b["text_tokens"] for b in batch]

    mel_lens = torch.tensor([m.shape[0] for m in mel_list], dtype=torch.long)
    token_lens = torch.tensor([len(t) for t in token_list], dtype=torch.long)

    # Pad mel
    max_mel_len = max(m.shape[0] for m in mel_list)
    padded_mels = torch.zeros(len(batch), max_mel_len, mel_list[0].shape[-1])
    for i, m in enumerate(mel_list):
        padded_mels[i, :m.shape[0], :] = m

    # Pad tokens with -1 (F5-TTS filler/padding token; 0 is space ' ')
    max_token_len = max(len(t) for t in token_list)
    padded_tokens = torch.full((len(batch), max_token_len), -1, dtype=torch.long)
    for i, t in enumerate(token_list):
        padded_tokens[i, :len(t)] = t

    return {
        "mels": padded_mels,               # [B, max_mel_len, n_mels]
        "mel_lens": mel_lens,              # [B]
        "tokens": padded_tokens,           # [B, max_token_len]
        "token_lens": token_lens,          # [B]
        "texts": [b["text"] for b in batch],
        "speakers": [b["speaker"] for b in batch]
    }


def create_dataloader(
    manifest_path: Path | str,
    vocab_path: Path | str,
    batch_size: int = 4,
    shuffle: bool = True,
    num_workers: int = 2
) -> DataLoader:
    dataset = TextAudioDataset(manifest_path=manifest_path, vocab_path=vocab_path)
    return DataLoader(
        dataset,
        batch_size=batch_size,
        shuffle=shuffle,
        collate_fn=collate_fn,
        num_workers=num_workers,
        pin_memory=torch.cuda.is_available()
    )
