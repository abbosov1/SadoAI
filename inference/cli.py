"""
Command-Line Interface (CLI) for Text2Speech Synthesis.
Enables fast synthesis, voice listing, and instant zero-shot voice cloning.
"""

import argparse
import sys
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import DEFAULT_NFE_STEP, DEFAULT_SPEED, OUTPUT_DIR
from voices.voice_manager import VoiceManager


def print_voices():
    vm = VoiceManager()
    print("\n" + "=" * 65)
    print("        TEXT2SPEECH VOICE BANK (MULTI-SPEAKER LIBRARY)")
    print("=" * 65)

    print("\n👩 AYOL OVOZLARI (FEMALE VOICES):")
    print("-" * 65)
    for v in vm.get_female_voices():
        print(f"  • ID: {v.id.ljust(14)} | Til: {v.native_lang.upper()} | {v.name}")
        print(f"    Tavsif: {v.description}")

    print("\n👨 O'G'IL BOLA / ERKAK OVOZLARI (MALE VOICES):")
    print("-" * 65)
    for v in vm.get_male_voices():
        print(f"  • ID: {v.id.ljust(14)} | Til: {v.native_lang.upper()} | {v.name}")
        print(f"    Tavsif: {v.description}")
    print("=" * 65 + "\n")


def main():
    parser = argparse.ArgumentParser(
        description="Text2Speech - Ultra-realistic Trilingual TTS (Uzbek, Russian, English)"
    )
    parser.add_argument("text", nargs="?", default="", help="Text to speak")
    parser.add_argument("--voice", "-v", default="nilufar_uz", help="Voice ID (e.g. nilufar_uz, jasur_uz)")
    parser.add_argument("--lang", "-l", choices=["uz", "ru", "en", "auto"], default="auto", help="Language")
    parser.add_argument("--speed", "-s", type=float, default=DEFAULT_SPEED, help="Speech rate (0.8 - 1.3)")
    parser.add_argument("--nfe", type=int, default=DEFAULT_NFE_STEP, help="Flow matching steps (16 or 32)")
    parser.add_argument("--output", "-o", type=str, default="", help="Output .wav path")
    parser.add_argument("--clone-audio", type=str, default="", help="Reference .wav for zero-shot cloning")
    parser.add_argument("--clone-text", type=str, default="", help="Exact transcript of clone audio")
    parser.add_argument("--list-voices", action="store_true", help="List all available voices")
    parser.add_argument("--model-path", type=str, default="", help="Custom model checkpoint path")

    args = parser.parse_args()

    if args.list_voices or (not args.text and not args.clone_audio):
        print_voices()
        if not args.text:
            print("Misol:")
            print('  python inference/cli.py "Assalomu alaykum, bugun havo ajoyib!" --voice nilufar_uz')
            print('  python inference/cli.py "Привет, как твои дела?" --voice dmitry_ru')
            print('  python inference/cli.py "Hello, welcome to our AI speech system." --voice emma_en\n')
            return

    from inference.synthesizer import Text2SpeechEngine

    print("\nInitializing Text2Speech Engine...")
    engine = Text2SpeechEngine(
        model_name_or_path=args.model_path if args.model_path else None
    )

    out_file = args.output if args.output else None
    custom_audio = args.clone_audio if args.clone_audio else None
    custom_text = args.clone_text if args.clone_text else None

    print(f"Synthesizing text: '{args.text}'")
    wav, sr, saved_path = engine.synthesize(
        text=args.text,
        voice_id=args.voice,
        custom_ref_audio=custom_audio,
        custom_ref_text=custom_text,
        lang=args.lang,
        speed=args.speed,
        nfe_step=args.nfe,
        output_file=out_file
    )

    duration = len(wav) / sr
    print(f"\n[Muvaffaqiyatli yakunlandi!]")
    print(f"  • Fayl:     {saved_path}")
    print(f"  • Davomiylik: {duration:.2f} soniya")
    print(f"  • Chastota:   {sr} Hz")


if __name__ == "__main__":
    main()
