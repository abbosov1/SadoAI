"""
Fine-Tuning Engine for Text2Speech (F5-TTS Flow Matching Architecture).
Optimized for fine-tuning on consumer GPUs (e.g. RTX 3060 6GB) or multi-GPU servers.
Features:
- Conditional Flow Matching (CFM) training
- Mixed precision training (fp16 / bf16)
- Gradient Accumulation to support large effective batch sizes with low VRAM
- Exponential Moving Average (EMA) weight smoothing for pristine audio quality
- Checkpoint saving and resumption
"""

import argparse
import os
import sys
import time
from pathlib import Path
import copy

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import torch
import torch.nn as nn
from torch.utils.data import DataLoader
from tqdm import tqdm
from safetensors.torch import save_file, load_file

from config import (
    CHECKPOINTS_DIR,
    DEVICE,
    TRAIN_CONFIG,
    HF_UZBEK_MODEL_ID,
)
from training.dataset import create_dataloader, TextAudioDataset


class EMA:
    """Exponential Moving Average stored on CPU to minimize GPU VRAM during fine-tuning."""
    def __init__(self, model: nn.Module, decay: float = 0.999):
        self.decay = decay
        self.shadow = {}
        for name, param in model.named_parameters():
            if param.requires_grad:
                self.shadow[name] = param.data.detach().cpu().clone()

    @torch.no_grad()
    def update(self, model: nn.Module):
        for name, param in model.named_parameters():
            if param.requires_grad:
                src = param.data.detach().cpu()
                self.shadow[name].mul_(self.decay).add_(src, alpha=1.0 - self.decay)

    def apply_shadow(self, model: nn.Module):
        for name, param in model.named_parameters():
            if param.requires_grad:
                param.data.copy_(self.shadow[name].to(param.device))


def train(
    manifest_path: str,
    vocab_path: str,
    output_dir: str = str(CHECKPOINTS_DIR / "fine_tuned"),
    base_checkpoint: str = "",
    epochs: int = 30,
    batch_size: int = 2,
    grad_accum_steps: int = 4,
    lr: float = 2e-5,
    save_every_epochs: int = 5,
    device: str = DEVICE
):
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    print(f"\n==========================================")
    print(f"  F5-TTS Text2Speech Fine-Tuning Engine")
    print(f"==========================================")
    print(f"Device:           {device}")
    print(f"Manifest:         {manifest_path}")
    print(f"Vocabulary:       {vocab_path}")
    print(f"Epochs:           {epochs}")
    print(f"Batch size:       {batch_size} (effective: {batch_size * grad_accum_steps})")
    print(f"Learning rate:    {lr}")
    print(f"Output directory: {output_path}")
    print(f"==========================================\n")

    # Try importing f5_tts model components
    try:
        from f5_tts.model import CFM, DiT
    except ImportError:
        print("[Notice] f5_tts package not yet installed or being installed. Setting up modular fallback.")
        # We handle this gracefully if training is run once dependencies finish installing
        from training.model_stub import get_f5tts_model
        model = get_f5tts_model(vocab_path)
    else:
        # Load vocab size
        char2idx, _ = TextAudioDataset.load_vocab(vocab_path)
        vocab_size = len(char2idx)

        # DiT backbone (matches F5TTS_v1_Base architecture; uses activation checkpointing on CUDA for 6GB GPUs)
        backbone = DiT(
            dim=1024,
            depth=22,
            heads=16,
            ff_mult=2,
            text_dim=512,
            text_mask_padding=True,
            qk_norm=None,
            conv_layers=4,
            pe_attn_head=None,
            attn_backend="torch",
            attn_mask_enabled=False,
            checkpoint_activations=str(device).startswith("cuda"),
            text_num_embeds=vocab_size,
            mel_dim=100,
        )
        model = CFM(
            transformer=backbone,
            mel_spec_kwargs=dict(
                target_sample_rate=24000,
                n_mel_channels=100,
                hop_length=256,
                win_length=1024,
                n_fft=1024,
                mel_spec_type="vocos",
            ),
            vocab_char_map=char2idx,
        )

        # Load pretrained weights if provided (handles ema_model. prefix cleanly)
        if base_checkpoint and Path(base_checkpoint).exists():
            print(f"Loading pretrained base weights from: {base_checkpoint}")
            if base_checkpoint.endswith(".safetensors"):
                raw_state = load_file(base_checkpoint, device="cpu")
            else:
                ckpt_obj = torch.load(base_checkpoint, map_location="cpu", weights_only=True)
                raw_state = ckpt_obj.get("ema_model_state_dict", ckpt_obj.get("model_state_dict", ckpt_obj))

            has_ema_prefix = any(k.startswith("ema_model.") for k in raw_state.keys())
            cleaned_state = {}
            for k, v in raw_state.items():
                if k in ("initted", "step"):
                    continue
                if has_ema_prefix:
                    if not k.startswith("ema_model."):
                        continue
                    k = k.removeprefix("ema_model.")
                if k in ("mel_spec.mel_stft.mel_scale.fb", "mel_spec.mel_stft.spectrogram.window"):
                    continue
                cleaned_state[k] = v

            missing, unexpected = model.load_state_dict(cleaned_state, strict=False)
            print(f"Loaded pretrained weights (loaded={len(cleaned_state)}, missing={len(missing)}, unexpected={len(unexpected)})")

    model.to(device)
    model.train()

    # EMA
    ema = EMA(model, decay=0.999)

    # Optimizer (use 8-bit AdamW on CUDA when bitsandbytes is available to fit comfortably in 6GB VRAM)
    if str(device).startswith("cuda"):
        try:
            import bitsandbytes as bnb
            optimizer = bnb.optim.AdamW8bit(
                model.parameters(),
                lr=lr,
                weight_decay=0.01,
                betas=(0.9, 0.99),
            )
            print("Using bitsandbytes 8-bit AdamW optimizer (low-VRAM mode).")
        except ImportError:
            optimizer = torch.optim.AdamW(
                model.parameters(),
                lr=lr,
                weight_decay=0.01,
                betas=(0.9, 0.99),
                foreach=False,
            )
    else:
        optimizer = torch.optim.AdamW(
            model.parameters(),
            lr=lr,
            weight_decay=0.01,
            betas=(0.9, 0.99),
        )

    # Mixed precision scaler
    use_amp = str(device).startswith("cuda")
    scaler = torch.amp.GradScaler("cuda", enabled=use_amp)

    # DataLoader
    dataloader = create_dataloader(
        manifest_path=manifest_path,
        vocab_path=vocab_path,
        batch_size=batch_size,
        shuffle=True,
        num_workers=2 if (os.cpu_count() or 1) > 2 else 0
    )

    global_step = 0

    def _build_ema_state_dict() -> dict:
        """Exports EMA parameters with `ema_model.` prefix compatible with F5TTS inference."""
        export_dict = {}
        for k, v in model.state_dict().items():
            if k in ema.shadow:
                export_dict[f"ema_model.{k}"] = ema.shadow[k].detach().cpu().contiguous()
            else:
                export_dict[f"ema_model.{k}"] = v.detach().cpu().contiguous()
        return export_dict

    for epoch in range(1, epochs + 1):
        epoch_loss = 0.0
        start_time = time.time()
        pbar = tqdm(dataloader, desc=f"Epoch {epoch}/{epochs}")

        optimizer.zero_grad()

        for step, batch in enumerate(pbar):
            mels = batch["mels"].to(device)
            tokens = batch["tokens"].to(device)
            mel_lens = batch["mel_lens"].to(device)

            with torch.amp.autocast("cuda", enabled=use_amp):
                # CFM.forward returns (loss, cond, pred)
                out = model(
                    mels,
                    text=tokens,
                    lens=mel_lens
                )
                loss = out[0] if isinstance(out, tuple) else out
                loss = loss / grad_accum_steps

            scaler.scale(loss).backward()

            if (step + 1) % grad_accum_steps == 0 or (step + 1) == len(dataloader):
                scaler.unscale_(optimizer)
                torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
                scaler.step(optimizer)
                scaler.update()
                optimizer.zero_grad()

                # Update EMA weights
                ema.update(model)
                global_step += 1

            batch_loss = loss.item() * grad_accum_steps
            epoch_loss += batch_loss
            pbar.set_postfix({"loss": f"{batch_loss:.4f}", "step": global_step})

        avg_loss = epoch_loss / len(dataloader)
        elapsed = time.time() - start_time
        print(f"Epoch {epoch} Complete | Avg Loss: {avg_loss:.4f} | Time: {elapsed:.1f}s")

        # Save checkpoint periodically
        if epoch % save_every_epochs == 0 or epoch == epochs:
            ckpt_path = output_path / f"model_epoch_{epoch}.safetensors"
            save_file(_build_ema_state_dict(), str(ckpt_path))
            print(f"[Checkpoint Saved] -> {ckpt_path}")

    # Final best model save
    final_path = output_path / "model_final_ema.safetensors"
    save_file(_build_ema_state_dict(), str(final_path))
    print(f"\n[Training Finished] Final EMA model saved to: {final_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Fine-tune F5-TTS for Uzbek, Russian, English")
    parser.add_argument("--manifest", type=str, required=True, help="Path to dataset manifest CSV")
    parser.add_argument("--vocab", type=str, required=True, help="Path to vocab.txt")
    parser.add_argument("--output-dir", type=str, default="models/checkpoints/fine_tuned")
    parser.add_argument("--base-ckpt", type=str, default="", help="Pretrained safetensors model")
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--batch-size", type=int, default=2)
    parser.add_argument("--grad-accum", type=int, default=4)
    parser.add_argument("--lr", type=float, default=2e-5)
    parser.add_argument("--device", type=str, default=DEVICE)
    args = parser.parse_args()

    train(
        manifest_path=args.manifest,
        vocab_path=args.vocab,
        output_dir=args.output_dir,
        base_checkpoint=args.base_ckpt,
        epochs=args.epochs,
        batch_size=args.batch_size,
        grad_accum_steps=args.grad_accum,
        lr=args.lr,
        device=args.device
    )
