"""
Uzbek Text Normalizer for Text-to-Speech (TTS).
Handles:
1. Apostrophe normalization (ʻ, ’, ‘, `, ʼ -> ')
2. Uzbek Cyrillic to Latin transliteration
3. Number and date expansion into natural Uzbek words
4. Punctuation and whitespace cleaning
"""

import re
from datetime import date
from typing import Dict

APOSTROPHE_VARIANTS = ["ʻ", "’", "‘", "ʼ", "`", "´", "ʹ", "′"]

CYRILLIC_TO_LATIN_MAP: Dict[str, str] = {
    "А": "A", "а": "a",
    "Б": "B", "б": "b",
    "В": "V", "в": "v",
    "Г": "G", "г": "g",
    "Д": "D", "д": "d",
    "Е": "E", "е": "e",
    "Ж": "J", "ж": "j",
    "З": "Z", "з": "z",
    "И": "I", "и": "i",
    "Й": "Y", "й": "y",
    "К": "K", "к": "k",
    "Л": "L", "л": "l",
    "М": "M", "м": "m",
    "Н": "N", "н": "n",
    "О": "O", "о": "o",
    "П": "P", "п": "p",
    "Р": "R", "р": "r",
    "С": "S", "с": "s",
    "Т": "T", "т": "t",
    "У": "U", "у": "u",
    "Ф": "F", "ф": "f",
    "Х": "X", "х": "x",
    "Ҳ": "H", "ҳ": "h",
    "Ц": "Ts", "ц": "ts",
    "Ч": "Ch", "ч": "ch",
    "Ш": "Sh", "ш": "sh",
    "Щ": "Sh", "щ": "sh",
    "Ъ": "'", "ъ": "'",
    "Ь": "", "ь": "",
    "Э": "E", "э": "e",
    "Ю": "Yu", "ю": "yu",
    "Я": "Ya", "я": "ya",
    "Ё": "Yo", "ё": "yo",
    "Ў": "O'", "ў": "o'",
    "Ғ": "G'", "ғ": "g'",
    "Қ": "Q", "қ": "q",
}

UZ_ONES = ["", "bir", "ikki", "uch", "to'rt", "besh", "olti", "yetti", "sakkiz", "to'qqiz"]
UZ_TENS = ["", "o'n", "yigirma", "o'ttiz", "qirq", "ellik", "oltmish", "yetmish", "sakson", "to'qson"]


def number_to_uzbek(n: int) -> str:
    """Converts an integer (up to trillions) into natural spoken Uzbek words."""
    if n == 0:
        return "nol"
    if n < 0:
        return f"minus {number_to_uzbek(abs(n))}"

    if n >= 10**15:
        return " ".join(number_to_uzbek(int(digit)) for digit in str(n))

    parts = []

    def process_group(num: int) -> list:
        res = []
        hundreds = num // 100
        remainder = num % 100
        tens = remainder // 10
        ones = remainder % 10

        if hundreds > 0:
            if hundreds == 1:
                res.append("yuz")
            else:
                res.append(f"{UZ_ONES[hundreds]} yuz")
        if tens > 0:
            res.append(UZ_TENS[tens])
        if ones > 0:
            res.append(UZ_ONES[ones])
        return res

    scales = [
        (10**12, "trillion"),
        (10**9, "milliard"),
        (10**6, "million"),
        (10**3, "ming"),
        (1, ""),
    ]

    for scale, name in scales:
        if n >= scale:
            chunk = n // scale
            n %= scale
            chunk_words = process_group(chunk)
            if chunk_words:
                parts.extend(chunk_words)
                if name:
                    parts.append(name)

    return " ".join(parts)


UZ_MONTHS = {
    1: "yanvar", 2: "fevral", 3: "mart", 4: "aprel",
    5: "may", 6: "iyun", 7: "iyul", 8: "avgust",
    9: "sentyabr", 10: "oktyabr", 11: "noyabr", 12: "dekabr",
}


def number_to_uzbek_ordinal(n: int) -> str:
    """Converts an integer into Uzbek ordinal words (-nchi after vowels, -inchi after consonants)."""
    words = number_to_uzbek(n)
    if words.endswith(("a", "e", "i", "o", "u", "o'")):
        return f"{words}nchi"
    return f"{words}inchi"


def expand_uzbek_numbers(text: str) -> str:
    """Expands dates, ordinals (2026-yil, 1-chi, 5-may), percentages (50%), and digits."""
    # Preserve long identifiers and leading zeroes without int() on arbitrary strings.
    text = re.sub(r"\d{16,}", lambda m: " ".join(number_to_uzbek(int(d)) for d in m[0]), text)
    # Full numeric dates DD.MM.YYYY or DD/MM/YYYY
    def date_repl(m):
        day, month, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        month_name = UZ_MONTHS.get(month)
        try:
            date(year, month, day)
        except ValueError:
            return m.group(0)
        return f"{number_to_uzbek_ordinal(day)} {month_name} {number_to_uzbek_ordinal(year)} yil"

    text = re.sub(r"\b(\d{1,2})[./](\d{1,2})[./](\d{4})\b", date_repl, text)

    text = re.sub(r"(?<!\w)[−-](?=\d)", "minus ", text)

    def clock(m):
        hour, minute = int(m[1]), int(m[2])
        return number_to_uzbek(hour) + (" " + number_to_uzbek(minute) if minute else "")

    text = re.sub(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", clock, text)

    def decimal(m):
        whole, part = m[1], m[2]
        unit = {1: "o'ndan", 2: "yuzdan", 3: "mingdan"}[len(part)]
        return f"{number_to_uzbek(int(whole))} butun {unit} {number_to_uzbek(int(part))}"

    text = re.sub(r"(?<![\d.])(\d+)[.,](\d{1,3})(?!\d|\.\d)", decimal, text)
    text = re.sub(r"\s*%", " foiz", text)

    # Explicit ordinal suffixes: 1-chi, 2-nchi, 3-inchi
    text = re.sub(
        r"\b(\d+)-(?:chi|nchi|inchi)\b",
        lambda m: number_to_uzbek_ordinal(int(m.group(1))),
        text,
        flags=re.IGNORECASE,
    )

    # Hyphenated ordinal expressions: 2026-yil, 2026-yilda, 5-may, 1-o'rin, 21-asr
    text = re.sub(
        r"\b(\d+)-([a-zA-Z']+)",
        lambda m: f"{number_to_uzbek_ordinal(int(m.group(1)))} {m.group(2)}",
        text,
    )

    # Space-separated year / century / month ordinals: 2026 yil, 31 avgust, 21 asrda
    text = re.sub(
        r"\b(\d+)\s+(yil(?:da|ga|gi|ning|dan|i|lar)?|asr(?:da|ga|ning|i)?|yanvar|fevral|mart|aprel|may|iyun|iyul|avgust|sentabr|sentyabr|oktabr|oktyabr|noyabr|dekabr)\b",
        lambda m: f"{number_to_uzbek_ordinal(int(m.group(1)))} {m.group(2)}",
        text,
        flags=re.IGNORECASE,
    )

    # Raw numbers
    text = re.sub(r"\b\d+\b", lambda m: number_to_uzbek(int(m.group(0))), text)
    return text


def fold_uzbek_apostrophes(text: str) -> str:
    """Unifies all apostrophe variations to standard ASCII single quote `'`."""
    for ch in APOSTROPHE_VARIANTS:
        text = text.replace(ch, "'")
    return text


def transliterate_cyrillic_to_latin(text: str) -> str:
    """Transliterates Uzbek text from Cyrillic script to Latin script."""
    # Special handling for "Е" / "е" (Ye at beginning of word or after vowels)
    vowels = "АаЕеЁёИиОоУуЭэЮюЯяЎў"

    def replace_e(m):
        full = m.group(0)
        prefix = m.group(1) or ""
        char = m.group(2)
        if char == "Е":
            lat = "Ye" if (not prefix or prefix in vowels or not prefix.isalnum()) else "E"
        else:
            lat = "ye" if (not prefix or prefix in vowels or not prefix.isalnum()) else "e"
        return prefix + lat

    text = re.sub(r"(^|[\s\W" + vowels + r"])([Ее])", replace_e, text)

    # Replace character-by-character based on map
    chars = []
    for char in text:
        chars.append(CYRILLIC_TO_LATIN_MAP.get(char, char))
    return "".join(chars)


def is_mostly_cyrillic(text: str) -> bool:
    cyr_count = len(re.findall(r"[\u0400-\u04FF]", text))
    lat_count = len(re.findall(r"[a-zA-Z]", text))
    return cyr_count > lat_count


def normalize_uzbek(text: str) -> str:
    """Complete normalization pipeline for Uzbek text."""
    if not text:
        return ""

    # 1. Unify apostrophes
    text = fold_uzbek_apostrophes(text)

    # 2. Transliterate to Latin if written in Cyrillic
    if re.search(r"[\u0400-\u04ff]", text):
        text = transliterate_cyrillic_to_latin(text)

    # 3. Clean apostrophes again after transliteration
    text = fold_uzbek_apostrophes(text)

    # 4. Expand numbers and symbols
    text = expand_uzbek_numbers(text)

    # 5. Clean extraneous whitespace
    text = re.sub(r"\s+", " ", text).strip()

    return text
