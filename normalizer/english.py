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
    # Currency ($10 -> ten dollars)
    text = re.sub(r"\$(\d+)", lambda m: f"{number_to_english(int(m.group(1)))} dollars", text)
    text = re.sub(r"€(\d+)", lambda m: f"{number_to_english(int(m.group(1)))} euros", text)
    text = re.sub(r"£(\d+)", lambda m: f"{number_to_english(int(m.group(1)))} pounds", text)

    # Percentages (25% -> twenty five percent)
    text = re.sub(r"(\d+)%", lambda m: f"{number_to_english(int(m.group(1)))} percent", text)

    # Ordinals (1st, 2nd, 3rd, 4th...)
    ord_map = {"1": "first", "2": "second", "3": "third", "5": "fifth"}

    def ord_repl(m):
        num = m.group(1)
        if num in ord_map:
            return ord_map[num]
        return f"{number_to_english(int(num))}th"

    text = re.sub(r"\b(\d+)(?:st|nd|rd|th)\b", ord_repl, text, flags=re.IGNORECASE)

    # Years like 1995 or 2026
    def year_repl(m):
        y = int(m.group(0))
        if 1900 <= y <= 2099 and len(m.group(0)) == 4:
            first_two = y // 100
            last_two = y % 100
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
