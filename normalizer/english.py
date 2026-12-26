"""
English Text Normalizer for Text-to-Speech (TTS).
Handles:
1. Number to English spoken words expansion
2. Currency, percentages, common abbreviations
3. Punctuation and whitespace cleaning
"""

import re

ONES = ["", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
TEENS = ["ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]


def number_to_english(n: int) -> str:
    """Converts integer into English spoken words."""
    if n == 0:
        return "zero"
    if n < 0:
        return f"minus {number_to_english(abs(n))}"

    if n >= 10**15:
        return " ".join(number_to_english(int(digit)) for digit in str(n))

    parts = []

    def process_chunk(num: int) -> list:
        res = []
        hundreds = num // 100
        rem = num % 100
        if hundreds > 0:
            res.append(f"{ONES[hundreds]} hundred")
        if 10 <= rem < 20:
            res.append(TEENS[rem - 10])
        else:
            t = rem // 10
            o = rem % 10
            if t > 0:
                res.append(TENS[t])
            if o > 0:
                res.append(ONES[o])
        return res

    scales = [
        (10**12, "trillion"),
        (10**9, "billion"),
        (10**6, "million"),
        (10**3, "thousand"),
        (1, ""),
    ]

    for scale, name in scales:
        if n >= scale:
            chunk = n // scale
            n %= scale
            words = process_chunk(chunk)
            if words:
                parts.extend(words)
                if name:
                    parts.append(name)

    return " ".join(parts)


def expand_english_numbers(text: str) -> str:
    """Expands currency, percentages, ordinals and numbers."""
    # Preserve long identifiers and leading zeroes without int() on arbitrary strings.
    text = re.sub(r"\d{16,}", lambda m: " ".join(number_to_english(int(d)) for d in m[0]), text)
    text = re.sub(r"(?<!\w)[−-](?=[$€£]?\d)", "minus ", text)
    text = re.sub(r"(?<=\d),(?=\d{3}(?:[,.]|\b))", "", text)

    def money(m):
        unit, minor = {"$": ("dollar", "cent"), "€": ("euro", "cent"), "£": ("pound", "penny")}[m[1]]
        integer = int(m[2])
        fraction = int((m[3] or "").ljust(2, "0"))
        result = number_to_english(integer) + " " + unit + ("" if integer == 1 else "s")
        if fraction:
            plural = "pence" if minor == "penny" else "cents"
            result += " and " + number_to_english(fraction) + " " + (minor if fraction == 1 else plural)
        return result

    text = re.sub(r"([$€£])(\d+)(?:\.(\d{1,2}))?(?!\d|\.\d)", money, text)
    text = re.sub(r"(\d+)\.(\d+)", lambda m: number_to_english(int(m[1])) + " point " +
                  " ".join(number_to_english(int(d)) for d in m[2]), text)
    text = re.sub(r"(\d+)\s*%", lambda m: number_to_english(int(m[1])) + " percent", text)
    text = text.replace("%", " percent")

    def ordinal(m):
        words = number_to_english(int(m[1])).split()
        last = words[-1]
        irregular = {"one": "first", "two": "second", "three": "third", "five": "fifth",
                     "eight": "eighth", "nine": "ninth", "twelve": "twelfth"}
        words[-1] = irregular.get(last, last[:-1] + "ieth" if last.endswith("y") else last + "th")
        return " ".join(words)

    text = re.sub(r"\b(\d+)(?:st|nd|rd|th)\b", ordinal, text, flags=re.IGNORECASE)

    # Years like 1995 or 2026
    def year_repl(m):
        y = int(m.group(0))
        if 1900 <= y <= 2099 and len(m.group(0)) == 4:
            first_two = y // 100
            last_two = y % 100
            if y == 2000:
                return "two thousand"
            if 1900 < y < 1910:
                return "nineteen oh " + number_to_english(last_two)
            if last_two == 0:
                return f"{number_to_english(first_two)} hundred"
            elif 2000 <= y <= 2009:
                return f"two thousand {number_to_english(last_two)}"
            else:
                return f"{number_to_english(first_two)} {number_to_english(last_two)}"
        return number_to_english(y)

    # Numbers
    text = re.sub(r"\b\d{4}\b", year_repl, text)
    text = re.sub(r"\b\d+\b", lambda m: number_to_english(int(m.group(0))), text)

    return text


def expand_abbreviations(text: str) -> str:
    abbrevs = {
        r"\bDr\.\s*": "Doctor ",
        r"\bMr\.\s*": "Mister ",
        r"\bMrs\.\s*": "Missus ",
        r"\bMs\.\s*": "Miss ",
        r"\betc\.\s*": "etcetera ",
        r"\be\.g\.\s*": "for example ",
        r"\bi\.e\.\s*": "that is ",
        r"\bvs\.\s*": "versus ",
        r"\bAI\b": "A I",
        r"\bTTS\b": "T T S",
    }
    for pat, rep in abbrevs.items():
        text = re.sub(pat, rep, text)
    return text


def normalize_english(text: str) -> str:
    if not text:
        return ""
    text = expand_abbreviations(text)
    text = expand_english_numbers(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text
