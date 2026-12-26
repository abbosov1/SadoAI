"""
Russian Text Normalizer for Text-to-Speech (TTS).
Handles:
1. Number to Russian spoken words expansion
2. Abbreviations and percentages
3. Punctuation and whitespace cleaning
"""

import re

RU_ONES = {
    0: "", 1: "один", 2: "два", 3: "три", 4: "четыре", 5: "пять",
    6: "шесть", 7: "семь", 8: "восемь", 9: "девять", 10: "десять",
    11: "одиннадцать", 12: "двенадцать", 13: "тринадцать", 14: "четырнадцать",
    15: "пятнадцать", 16: "шестнадцать", 17: "семнадцать", 18: "восемнадцать", 19: "девятнадцать"
}

RU_TENS = {
    2: "двадцать", 3: "тридцать", 4: "сорок", 5: "пятьдесят",
    6: "шестьдесят", 7: "семьдесят", 8: "восемьдесят", 9: "девяносто"
}

RU_HUNDREDS = {
    1: "сто", 2: "двести", 3: "триста", 4: "четыреста", 5: "пятьсот",
    6: "шестьсот", 7: "семьсот", 8: "восемьсот", 9: "девятьсот"
}


def number_to_russian(n: int, feminine: bool = False) -> str:
    """Converts integer into Russian words."""
    if n == 0:
        return "ноль"
    if n < 0:
        return f"минус {number_to_russian(abs(n), feminine)}"

    if n >= 10**15:
        return " ".join(number_to_russian(int(digit)) for digit in str(n))

    parts = []

    def process_triplet(num: int, is_thousands: bool = False) -> list:
        res = []
        h = num // 100
        rem = num % 100
        if h > 0:
            res.append(RU_HUNDREDS[h])

        if rem in RU_ONES:
            if rem > 0:
                word = RU_ONES[rem]
                if is_thousands:
                    if rem == 1:
                        word = "одна"
                    elif rem == 2:
                        word = "две"
                res.append(word)
        else:
            t = rem // 10
            o = rem % 10
            if t > 0:
                res.append(RU_TENS[t])
            if o > 0:
                word = RU_ONES[o]
                if is_thousands:
                    if o == 1:
                        word = "одна"
                    elif o == 2:
                        word = "две"
                res.append(word)
        return res

    def get_form(count: int, form1: str, form2: str, form5: str) -> str:
        count = abs(count) % 100
        c1 = count % 10
        if 10 < count < 20:
            return form5
        if 1 < c1 < 5:
            return form2
        if c1 == 1:
            return form1
        return form5

    scales = [
        (10**12, "триллион", "триллиона", "триллионов", False),
        (10**9, "миллиард", "миллиарда", "миллиардов", False),
        (10**6, "миллион", "миллиона", "миллионов", False),
        (10**3, "тысяча", "тысячи", "тысяч", True),
        (1, "", "", "", False),
    ]

    for scale, f1, f2, f5, is_fem in scales:
        if n >= scale:
            chunk = n // scale
            n %= scale
            chunk_words = process_triplet(chunk, is_thousands=is_fem or (scale == 1 and feminine))
            if chunk_words:
                parts.extend(chunk_words)
                if f1:
                    parts.append(get_form(chunk, f1, f2, f5))

    return " ".join(parts)


RU_ORD_ONES = {
    1: ("первый", "первого", "первом"),
    2: ("второй", "второго", "втором"),
    3: ("третий", "третьего", "третьем"),
    4: ("четвертый", "четвертого", "четвертом"),
    5: ("пятый", "пятого", "пятом"),
    6: ("шестой", "шестого", "шестом"),
    7: ("седьмой", "седьмого", "седьмом"),
    8: ("восьмой", "восьмого", "восьмом"),
    9: ("девятый", "девятого", "девятом"),
    10: ("десятый", "десятого", "десятом"),
    11: ("одиннадцатый", "одиннадцатого", "одиннадцатом"),
    12: ("двенадцатый", "двенадцатого", "двенадцатом"),
    13: ("тринадцатый", "тринадцатого", "тринадцатом"),
    14: ("четырнадцатый", "четырнадцатого", "четырнадцатом"),
    15: ("пятнадцатый", "пятнадцатого", "пятнадцатом"),
    16: ("шестнадцатый", "шестнадцатого", "шестнадцатом"),
    17: ("семнадцатый", "семнадцатого", "семнадцатом"),
    18: ("восемнадцатый", "восемнадцатого", "восемнадцатом"),
    19: ("девятнадцатый", "девятнадцатого", "девятнадцатом"),
}

RU_ORD_TENS = {
    2: ("двадцатый", "двадцатого", "двадцатом"),
    3: ("тридцатый", "тридцатого", "тридцатом"),
    4: ("сороковой", "сорокового", "сороковом"),
    5: ("пятидесятый", "пятидесятого", "пятидесятом"),
    6: ("шестидесятый", "шестидесятого", "шестидесятом"),
    7: ("семидесятый", "семидесятого", "семидесятом"),
    8: ("восьмидесятый", "восьмидесятого", "восьмидесятом"),
    9: ("девяностый", "девяностого", "девяностом"),
}

RU_ORD_HUNDREDS = {
    1: ("сотый", "сотого", "сотом"),
    2: ("двухсотый", "двухсотого", "двухсотом"),
    3: ("трехсотый", "трехсотого", "трехсотом"),
    4: ("четырехсотый", "четырехсотого", "четырехсотом"),
    5: ("пятисотый", "пятисотого", "пятисотом"),
    6: ("шестисотый", "шестисотого", "шестисотом"),
    7: ("семисотый", "семисотого", "семисотом"),
    8: ("восьмисотый", "восьмисотого", "восьмисотом"),
    9: ("девятисотый", "девятисотого", "девятисотом"),
}

RU_MONTHS_GEN = {
    1: "января", 2: "февраля", 3: "марта", 4: "апреля",
    5: "мая", 6: "июня", 7: "июля", 8: "августа",
    9: "сентября", 10: "октября", 11: "ноября", 12: "декабря",
}


def number_to_russian_ordinal(n: int, case: str = "nom") -> str:
    """Converts integer into Russian masculine ordinal words (case: 'nom', 'gen', 'prep')."""
    idx = {"nom": 0, "gen": 1, "prep": 2}.get(case, 0)
    if n <= 0 or n >= 10000:
        return number_to_russian(n)

    last_two = n % 100
    last_one = n % 10
    head = n - last_two

    if n % 1000 == 0:
        thousands = n // 1000
        prefix = ("", "", "двух", "трех", "четырех", "пяти", "шести", "семи", "восьми", "девяти")[thousands]
        stem = "тысячн"
        suffix = ("ый", "ого", "ом")[idx]
        return f"{prefix}{stem}{suffix}"

    if last_two == 0:
        h = (n % 1000) // 100
        thousands_part = number_to_russian(n - (n % 1000)) if n >= 1000 else ""
        ord_h = RU_ORD_HUNDREDS[h][idx]
        return f"{thousands_part} {ord_h}".strip()

    prefix = number_to_russian(head) if head > 0 else ""
    if last_two in RU_ORD_ONES:
        tail = RU_ORD_ONES[last_two][idx]
    elif last_one == 0:
        tail = RU_ORD_TENS[last_two // 10][idx]
    else:
        tens_word = RU_TENS[last_two // 10]
        tail = f"{tens_word} {RU_ORD_ONES[last_one][idx]}"
    return f"{prefix} {tail}".strip()


def expand_russian_numbers(text: str) -> str:
    """Expands numbers, percentages, dates, and year ordinals."""
    # Preserve long identifiers and leading zeroes without int() on arbitrary strings.
    text = re.sub(r"\d{16,}", lambda m: " ".join(number_to_russian(int(d)) for d in m[0]), text)
    text = re.sub(r"(?<!\w)[−-](?=\d)", "минус ", text)
    # Percentages: 5% -> пять процентов
    def perc_repl(m):
        num = int(m.group(1))
        words = number_to_russian(num)
        last_digit = num % 10
        if 11 <= (num % 100) <= 19:
            unit = "процентов"
        elif last_digit == 1:
            unit = "процент"
        elif 2 <= last_digit <= 4:
            unit = "процента"
        else:
            unit = "процентов"
        return f"{words} {unit}"



    # Full numeric dates DD.MM.YYYY -> первого декабря две тысячи двадцать шестого года
    def date_repl(m):
        day, month, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        m_word = RU_MONTHS_GEN.get(month)
        if not m_word or not (1 <= day <= 31):
            return m.group(0)
        return f"{number_to_russian_ordinal(day, 'gen')} {m_word} {number_to_russian_ordinal(year, 'gen')} года"

    text = re.sub(r"\b(\d{1,2})[./](\d{1,2})[./](\d{4})\b", date_repl, text)

    def decimal(m):
        a, b = int(m[1]), int(m[2])
        def singular(n):
            return n % 10 == 1 and n % 100 != 11
        unit = ("десят", "сот", "тысячн")[len(m[2]) - 1]
        return " ".join((number_to_russian(a, True), "целая" if singular(a) else "целых",
                         number_to_russian(b, True), unit + ("ая" if singular(b) else "ых")))

    text = re.sub(r"(?<![\d.])(\d+)[.,](\d{1,3})(?!\d|\.\d)", decimal, text)
    text = re.sub(r"(\d+)\s*%", perc_repl, text)
    text = text.replace("%", " процента")

    # Prepositional years/centuries: в 2026 году / в 2026-м году -> в две тысячи двадцать шестом году
    text = re.sub(
        r"\b(\d{1,4})(?:-?(?:м|ом|ем))?\s+(году|веке|квартале)\b",
        lambda m: f"{number_to_russian_ordinal(int(m.group(1)), 'prep')} {m.group(2)}",
        text,
        flags=re.IGNORECASE,
    )

    # Genitive years/centuries/months: 2026 года / 5 мая -> две тысячи двадцать шестого года / пятого мая
    text = re.sub(
        r"\b(\d{1,4})(?:-?(?:го))?\s+(года|века|января|февраля|марта|апреля|мая|июня|июля|августа|сентября|октября|ноября|декабря)\b",
        lambda m: f"{number_to_russian_ordinal(int(m.group(1)), 'gen')} {m.group(2)}",
        text,
        flags=re.IGNORECASE,
    )

    # Nominative years/centuries: 2026 год / 2026-й год -> две тысячи двадцать шестой год
    text = re.sub(
        r"\b(\d{1,4})(?:-?(?:й|ой|ий|ый))?\s+(год|век)\b",
        lambda m: f"{number_to_russian_ordinal(int(m.group(1)), 'nom')} {m.group(2)}",
        text,
        flags=re.IGNORECASE,
    )

    # Plain numbers
    text = re.sub(r"\b\d+\b", lambda m: number_to_russian(int(m.group(0))), text)
    return text


def normalize_russian(text: str) -> str:
    """Clean and normalize Russian text for speech synthesis."""
    if not text:
        return ""
    text = expand_russian_numbers(text)
    text = re.sub(r"[«»]", '"', text)
    text = re.sub(r"\s+", " ", text).strip()
    return text
