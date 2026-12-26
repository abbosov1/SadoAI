"""
Master Trilingual Text Normalizer for Uzbek, Russian, and English.
Automatically detects input language or normalizes according to selected language code.
"""

import re
from typing import Literal

from normalizer.uzbek import normalize_uzbek, fold_uzbek_apostrophes
from normalizer.russian import normalize_russian
from normalizer.english import normalize_english

LanguageCode = Literal["uz", "ru", "en", "auto"]


def detect_language(text: str) -> str:
    """
    Heuristic-based language detector specialized for Uzbek, Russian, and English.
    Distinguishes between Uzbek Cyrillic and Russian, and between Uzbek Latin and English.
    """
    text_clean = fold_uzbek_apostrophes(text.strip())
    if not text_clean:
        return "uz"

    # Check for Cyrillic letters
    cyr_letters = len(re.findall(r"[\u0400-\u04FF]", text_clean))
    lat_letters = len(re.findall(r"[a-zA-Z]", text_clean))

    if cyr_letters > lat_letters:
        # It's Cyrillic: determine if Uzbek Cyrillic or Russian
        # Specific Uzbek Cyrillic characters: ў, ғ, қ, ҳ
        uz_cyr_specific = len(re.findall(r"[ғқҳўҒҚҲЎ]", text_clean))
        if uz_cyr_specific > 0:
            return "uz"

        # Check common Uzbek words written in Cyrillic
        uz_cyr_keywords = ["ва", "билан", "учун", "бўлиб", "ҳам", "эди", "бўлган", "бир", "катта", "яхши", "салом", "раҳмат", "бугун", "дунё", "ассалому", "алайкум"]
        words = re.findall(r"[а-яё]+", text_clean.lower())
        if any(w in uz_cyr_keywords for w in words):
            return "uz"

        return "ru"
    else:
        # It's Latin: determine if Uzbek Latin or English
        # A bare quotation mark or an English contraction isn't evidence of Uzbek.
        has_apostrophe_markers = bool(re.search(r"[og]'(?!s\b)[a-z]", text_clean, re.IGNORECASE))
        uz_keywords = {
            "salom", "assalomu", "alaykum", "rahmat", "uchun", "bilan", "emas", "kerak",
            "yaxshi", "juda", "bor", "yo'q", "bo'ldi", "qilish", "haqida", "o'zbek",
            "inson", "kitob", "kun", "yil", "dunyo", "bir", "ikki", "uch", "yangi"
        }
        words = set(re.findall(r"\b[a-zA-Z']+\b", text_clean.lower()))
        if has_apostrophe_markers or len(words.intersection(uz_keywords)) > 0:
            return "uz"

        # Check common English stop words
        en_keywords = {"the", "and", "is", "in", "to", "of", "it", "you", "that", "he", "was", "for", "on", "are", "as", "with", "his", "they", "at", "be", "this", "from", "i", "have", "or", "by", "one", "had", "not", "but", "what", "all", "were", "we", "when", "your", "can", "said", "there", "use", "an", "each", "which", "she", "do", "how", "their", "if", "hello", "world", "it's", "i'm", "you're", "don't", "can't", "that's", "won't", "welcome", "good", "morning"}
        if len(words.intersection(en_keywords)) > 0:
            return "en"

        # Default to uz for regional context
        return "uz"


def normalize_text(text: str, lang: LanguageCode = "auto") -> tuple[str, str]:
    """
    Normalizes input text for Text-to-Speech synthesis.
    Returns: (normalized_text, detected_or_applied_language)
    """
    if not text:
        return "", lang

    effective_lang = detect_language(text) if lang == "auto" else lang

    if effective_lang == "uz":
        normalized = normalize_uzbek(text)
    elif effective_lang == "ru":
        normalized = normalize_russian(text)
    elif effective_lang == "en":
        normalized = normalize_english(text)
    else:
        normalized = normalize_uzbek(text)

    return normalized, effective_lang
