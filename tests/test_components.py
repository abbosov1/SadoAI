"""
Unit and Integration Tests for Text2Speech Components.
Verifies text normalizers, language detection, voice registry, and audio integrity.
"""

import sys
import unittest
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from normalizer.uzbek import normalize_uzbek, fold_uzbek_apostrophes, transliterate_cyrillic_to_latin
from normalizer.russian import normalize_russian, number_to_russian
from normalizer.english import normalize_english, number_to_english
from normalizer.trilingual import normalize_text, detect_language
from voices.voice_manager import VoiceManager


class TestTextNormalizers(unittest.TestCase):
    def test_uzbek_apostrophes(self):
        raw = "Oʻzbekiston va ma’naviyat hamda sanʼat"
        expected = "O'zbekiston va ma'naviyat hamda san'at"
        self.assertEqual(fold_uzbek_apostrophes(raw), expected)

    def test_uzbek_numbers(self):
        text = "1991-yilda, 2026-yil va 25% chegirma"
        normalized = normalize_uzbek(text)
        self.assertIn("bir ming to'qqiz yuz to'qson birinchi yilda", normalized)
        self.assertIn("ikki ming yigirma oltinchi yil", normalized)
        self.assertIn("yigirma besh foiz", normalized)

    def test_uzbek_cyrillic_to_latin(self):
        cyr = "Ўзбекистон мустақил давлат"
        normalized = normalize_uzbek(cyr)
        self.assertIn("O'zbekiston", normalized)
        self.assertIn("mustaqil", normalized)

    def test_russian_numbers(self):
        self.assertEqual(number_to_russian(10), "десять")
        self.assertEqual(number_to_russian(25), "двадцать пять")
        self.assertIn("пять процентов", normalize_russian("5%"))
        self.assertIn("две тысячи двадцать шестой год", normalize_russian("2026 год"))
        self.assertIn("две тысячи двадцать шестом году", normalize_russian("в 2026 году"))
        self.assertIn("две тысячи двадцать шестого года", normalize_russian("2026 года"))

    def test_english_normalizer(self):
        self.assertEqual(number_to_english(42), "forty two")
        self.assertIn("Doctor", normalize_english("Dr. Smith"))
        self.assertIn("ten dollars", normalize_english("$10"))

    def test_language_detection(self):
        self.assertEqual(detect_language("Assalomu alaykum, yaxshimisiz?"), "uz")
        self.assertEqual(detect_language("Привет, как твои дела сегодня?"), "ru")
        self.assertEqual(detect_language("Hello, this is an automated test."), "en")


class TestVoiceManager(unittest.TestCase):
    def setUp(self):
        self.vm = VoiceManager()

    def test_voice_count(self):
        female = self.vm.get_female_voices()
        male = self.vm.get_male_voices()
        # Curated voice bank: 3 female (nilufar_uz, tatiana_ru, emma_en) + 3 male (jasur_uz, dmitry_ru, david_en)
        self.assertGreaterEqual(len(female), 3, "Kamida 3 ta ayol ovozi bo'lishi kerak")
        self.assertGreaterEqual(len(male), 3, "Kamida 3 ta erkak ovozi bo'lishi kerak")

    def test_audio_files_exist(self):
        for v in self.vm.voices.values():
            path = Path(v.audio_path)
            self.assertTrue(path.exists(), f"Audio namuna topilmadi: {path}")
            self.assertGreater(path.stat().st_size, 1000, f"Audio fayl bo'sh: {path}")


if __name__ == "__main__":
    unittest.main()
