"""
End-to-End Verification and Benchmark Script for Text2Speech.
Synthesizes speech across Uzbek, Russian, and English using both female and male voices.
"""

import sys
import time
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from inference.synthesizer import Text2SpeechEngine
from config import OUTPUT_DIR


def run_verification():
    print("\n=======================================================")
    print("      TEXT2SPEECH TRILINGUAL END-TO-END VERIFICATION")
    print("=======================================================\n")

    start_init = time.time()
    engine = Text2SpeechEngine()
    print(f"Model initialization time: {time.time() - start_init:.2f}s\n")

    test_cases = [
        {
            "name": "Uzbek Female (Nilufar)",
            "text": "Assalomu alaykum! O'zbekistonda sun'iy intellekt texnologiyalari jadal rivojlanmoqda.",
            "voice": "nilufar_uz",
            "lang": "uz"
        },
        {
            "name": "Uzbek Male (Jasur)",
            "text": "Vatanimiz kelajagi yosh avlodning mustahkam bilimi va azm-u shijoatiga bog'liqdir.",
            "voice": "jasur_uz",
            "lang": "uz"
        },
        {
            "name": "Russian Female (Tatiana)",
            "text": "Привет! Современные нейронные модели синтезируют речь естественно и выразительно.",
            "voice": "tatiana_ru",
            "lang": "ru"
        },
        {
            "name": "Russian Male (Dmitry)",
            "text": "Мы успешно интегрировали многоязычную платформу искусственного интеллекта.",
            "voice": "dmitry_ru",
            "lang": "ru"
        },
        {
            "name": "English Female (Emma)",
            "text": "Welcome to our state-of-the-art neural speech synthesis system.",
            "voice": "emma_en",
            "lang": "en"
        },
        {
            "name": "English Male (David)",
            "text": "This model achieves natural prosody and voice cloning across multiple languages.",
            "voice": "david_en",
            "lang": "en"
        }
    ]

    results = []

    for idx, tc in enumerate(test_cases, 1):
        print(f"[{idx}/{len(test_cases)}] Sintez qilinmoqda: {tc['name']}...")
        print(f"       Matn: \"{tc['text']}\"")
        t0 = time.time()
        wav, sr, out_path = engine.synthesize(
            text=tc["text"],
            voice_id=tc["voice"],
            lang=tc["lang"],
            nfe_step=16 # 16 steps for fast verification benchmark
        )
        elapsed = time.time() - t0
        audio_dur = len(wav) / sr
        rtf = elapsed / audio_dur if audio_dur > 0 else 0

        print(f"       Natija: {out_path.name} ({audio_dur:.2f}s audio, {elapsed:.2f}s, RTF: {rtf:.2f}x)\n")
        results.append({
            "name": tc["name"],
            "path": out_path,
            "duration": audio_dur,
            "elapsed": elapsed,
            "rtf": rtf
        })

    print("=======================================================")
    print("                VERIFICATION NATIJALARI                ")
    print("=======================================================")
    for r in results:
        print(f"  • {r['name'].ljust(26)} | Audio: {r['duration']:.1f}s | Vaqt: {r['elapsed']:.1f}s | RTF: {r['rtf']:.2f}")
    print("=======================================================\n")
    print(f"Barcha fayllar muvaffaqiyatli saqlandi: {OUTPUT_DIR}\n")


if __name__ == "__main__":
    run_verification()
