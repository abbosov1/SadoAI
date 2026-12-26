"""Speech input regressions, independent of GPU and model downloads."""
import unittest

from normalizer.english import normalize_english
from normalizer.russian import normalize_russian, number_to_russian
from normalizer.trilingual import detect_language
from normalizer.uzbek import normalize_uzbek


class LanguageEdges(unittest.TestCase):
    def test_apostrophes(self):
        for sentence in ["Hello!", "I'm here", "It’s good.", "Don't", "The dog's name is Jack"]:
            self.assertEqual(detect_language(sentence), "en", sentence)
        for sentence in ["O‘rik", "gʻisht", "Салом!", "Бугун, яхши."]:
            self.assertEqual(detect_language(sentence), "uz", sentence)
        self.assertEqual(detect_language("Спасибо!"), "ru")

    def test_mixed_scripts(self):
        self.assertEqual(normalize_uzbek("O‘zbekiston (Ер) ва сув"), "O'zbekiston (Yer) va suv")

    def test_uzbek_time_date_decimal(self):
        self.assertIn("sakkiz o'ttiz", normalize_uzbek("Soat 08:30"))
        self.assertEqual(normalize_uzbek("−4.05%"), "minus to'rt butun yuzdan besh foiz")
        self.assertIn("fevral", normalize_uzbek("29.02.2024"))
        self.assertNotIn("fevral", normalize_uzbek("29.02.2025"))

    def test_russian_numbers(self):
        self.assertEqual(normalize_russian("−21%"), "минус двадцать один процент")
        self.assertEqual(normalize_russian("1,02%"), "одна целая две сотых процента")
        self.assertEqual(normalize_russian("в 2000 году"), "в двухтысячном году")
        self.assertEqual(number_to_russian(1_000_001, True), "один миллион одна")
        self.assertEqual(number_to_russian(10**12), "один триллион")

    def test_english_currency_and_ordinals(self):
        self.assertEqual(normalize_english("$1.05"), "one dollar and five cents")
        self.assertEqual(normalize_english("£3.50"), "three pounds and fifty pence")
        self.assertEqual(normalize_english("21st 30th 12th"), "twenty first thirtieth twelfth")
        self.assertEqual(normalize_english("2000"), "two thousand")
        self.assertEqual(normalize_english("−4.05%"), "minus four point zero five percent")

    def test_long_identifiers(self):
        for normalize in (normalize_uzbek, normalize_russian, normalize_english):
            for length in (16, 5000):
                self.assertEqual(len(normalize("1" * length).split()), length)
