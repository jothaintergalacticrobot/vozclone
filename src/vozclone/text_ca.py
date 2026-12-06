# SPDX-License-Identifier: GPL-3.0-only
"""Cifras a palabras en catalán: Matxa trabaja con letras y no sabe leer «2026» ni «3,5 %».

Cubre enteros hasta un billón (exclusive), miles con punto («12.000»), decimales con coma,
porcentajes y euros. Lo que no entiende (ordinales como «1r», «5G», horas) se deja tal cual y
el motor da entonces un error claro en vez de leerlo mal.
"""

import re

_UNITS = ["zero", "un", "dos", "tres", "quatre", "cinc", "sis", "set", "vuit", "nou", "deu", "onze", "dotze",
          "tretze", "catorze", "quinze", "setze", "disset", "divuit", "dinou"]
_TENS = {2: "vint", 3: "trenta", 4: "quaranta", 5: "cinquanta", 6: "seixanta", 7: "setanta", 8: "vuitanta", 9: "noranta"}
LIMIT = 10**12


def _below_100(n: int) -> str:
    if n < 20:
        return _UNITS[n]
    tens, unit = divmod(n, 10)
    if tens == 2:
        return "vint" if unit == 0 else f"vint-i-{_UNITS[unit]}"
    return _TENS[tens] if unit == 0 else f"{_TENS[tens]}-{_UNITS[unit]}"


def _below_1000(n: int) -> str:
    hundreds, rest = divmod(n, 100)
    if not hundreds:
        return _below_100(rest)
    head = "cent" if hundreds == 1 else f"{_UNITS[hundreds]}-cents"
    return head if rest == 0 else f"{head} {_below_100(rest)}"


def cardinal(n: int) -> str:
    """Número entero → palabras (masculino: «un», «vint-i-un»)."""
    if n < 0 or n >= LIMIT:
        raise ValueError("Número fuera de rango")
    if n < 1000:
        return _below_1000(n)
    if n < 1_000_000:
        thousands, rest = divmod(n, 1000)
        head = "mil" if thousands == 1 else f"{_below_1000(thousands)} mil"
        return head if rest == 0 else f"{head} {_below_1000(rest)}"
    millions, rest = divmod(n, 1_000_000)
    head = "un milió" if millions == 1 else f"{cardinal(millions)} milions"
    return head if rest == 0 else f"{head} {cardinal(rest)}"


_NUMBER = re.compile(
    r"(?<![\w.,])(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d+))?(?![\w])(\s*%|\s*€)?")


def _decimals(digits: str) -> str:
    if len(digits) <= 2 and not digits.startswith("0"):
        return cardinal(int(digits))
    return " ".join(_UNITS[int(d)] for d in digits)  # «0,05» → «zero coma zero cinc»


def _replace(match: re.Match) -> str:
    whole, decimals, suffix = match.group(1), match.group(2), (match.group(3) or "").strip()
    integer = int(whole.replace(".", ""))
    if integer >= LIMIT:
        return match.group(0)
    words = cardinal(integer)
    if decimals:
        words += " coma " + _decimals(decimals)
    if suffix == "%":
        words += " per cent"
    elif suffix == "€":
        words += " euro" if integer == 1 and not decimals else " euros"
    return words


def normalize_numbers(text: str) -> str:
    return _NUMBER.sub(_replace, text)
