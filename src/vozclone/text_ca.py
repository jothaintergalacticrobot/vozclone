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


def _unit(n: int, feminine: bool) -> str:
    if feminine and n == 1:
        return "una"
    if feminine and n == 2:
        return "dues"
    return _UNITS[n]


def _below_100(n: int, feminine: bool = False) -> str:
    if n < 20:
        return _unit(n, feminine)
    tens, unit = divmod(n, 10)
    if tens == 2:
        return "vint" if unit == 0 else f"vint-i-{_unit(unit, feminine)}"
    return _TENS[tens] if unit == 0 else f"{_TENS[tens]}-{_unit(unit, feminine)}"


def _below_1000(n: int, feminine: bool = False) -> str:
    hundreds, rest = divmod(n, 100)
    if not hundreds:
        return _below_100(rest, feminine)
    head = "cent" if hundreds == 1 else f"{_unit(hundreds, feminine)}-{'centes' if feminine else 'cents'}"
    return head if rest == 0 else f"{head} {_below_100(rest, feminine)}"


def cardinal(n: int, feminine: bool = False) -> str:
    """Número entero → palabras. `feminine`: «una», «dues», «-centes» (concuerdan con el nombre)."""
    if n < 0 or n >= LIMIT:
        raise ValueError("Número fuera de rango")
    if n < 1000:
        return _below_1000(n, feminine)
    if n < 1_000_000:
        thousands, rest = divmod(n, 1000)
        head = "mil" if thousands == 1 else f"{_below_1000(thousands, feminine)} mil"
        return head if rest == 0 else f"{head} {_below_1000(rest, feminine)}"
    millions, rest = divmod(n, 1_000_000)
    head = "un milió" if millions == 1 else f"{cardinal(millions)} milions"  # «milió» es masculino
    return head if rest == 0 else f"{head} {cardinal(rest, feminine)}"


# --- género del nombre que sigue al número -----------------------------------------------------------
# Regla práctica, no gramática completa: terminación + listas de excepciones. Sin palabra detrás se usa
# el masculino. Los fallos posibles son raros y se corrigen ampliando las listas.
_MASC_A = {"dia", "dies", "mapa", "mapes", "problema", "problemes", "programa", "programes", "tema", "temes",
           "sistema", "sistemes", "poema", "poemes", "idioma", "idiomes", "esquema", "esquemes", "teorema",
           "teoremes", "diagrama", "diagrames", "telegrama", "telegrames", "clima", "climes", "pijama", "pijames",
           "planeta", "planetes", "cinema", "cinemes", "drama", "drames", "lema", "lemes", "cometa", "cometes",
           "full", "fulls", "paradigma", "paradigmes", "dilema", "dilemes", "holograma", "hologrames",
           "gramatica", "dia", "pa", "pans"}
_FEM_OTHER = {"nit", "nits", "mà", "mans", "flor", "flors", "veu", "veus", "llum", "llums", "pell", "pells",
              "sal", "sals", "por", "pors", "imatge", "imatges", "classe", "classes", "part", "parts", "dent",
              "dents", "font", "fonts", "mort", "morts", "vall", "valls", "llet", "gent", "gents", "mare", "mares",
              "filla", "filles", "serp", "serps", "clau", "claus", "pau", "paus", "carn", "carns", "cosa", "coses"}
_FEM_SUFFIXES = ("ció", "cions", "sió", "sions", "tat", "tats", "tud", "tuds", "ència", "ències", "itud", "ituds")
_FEM_PLURAL_A = ("es",)


def is_feminine(word: str) -> bool:
    w = word.lower().strip("·'’")
    if not w:
        return False
    if w in _MASC_A:
        return False
    if w in _FEM_OTHER or w.endswith(_FEM_SUFFIXES):
        return True
    # «hora/hores», «vegada/vegades»: acabados en -a átona o en su plural -es
    return w.endswith("a") or (w.endswith("es") and len(w) > 3)


_NUMBER = re.compile(
    r"(?<![\w.,])(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d+))?(?![\w])(\s*%|\s*€)?(\s+)?")
_NEXT_WORD = re.compile(r"[A-Za-zÀ-ÿ·]+")
_INVARIABLE_BEFORE_NOUN = {"gran", "grans", "altres"}


def _decimals(digits: str) -> str:
    if len(digits) <= 2 and not digits.startswith("0"):
        return cardinal(int(digits))
    return " ".join(_UNITS[int(d)] for d in digits)  # «0,05» → «zero coma zero cinc»


def _replace(match: re.Match) -> str:
    whole, decimals = match.group(1), match.group(2)
    suffix, gap = (match.group(3) or "").strip(), match.group(4) or ""
    integer = int(whole.replace(".", ""))
    if integer >= LIMIT:
        return match.group(0)
    following = _NEXT_WORD.match(match.string, match.end())
    noun = following.group(0) if following else ""
    # «2 grans cases»: «gran/grans/altres» no marcan género; el nombre es la palabra siguiente.
    counted, position = noun, match.end()
    while counted.lower() in _INVARIABLE_BEFORE_NOUN:
        position += len(counted)
        skip = re.compile(r"\s+").match(match.string, position)
        after = _NEXT_WORD.match(match.string, skip.end()) if skip else None
        if not after:
            break
        counted, position = after.group(0), skip.end()
    plain = not decimals and not suffix and bool(noun)  # «3 hores»: hay un nombre contado detrás
    words = cardinal(integer, feminine=plain and is_feminine(counted))
    if decimals:
        words += " coma " + _decimals(decimals)
    if suffix == "%":
        words += " per cent"
    elif suffix == "€":
        words += " euro" if integer == 1 and not decimals else " euros"
    elif plain and integer >= 1_000_000 and integer % 1_000_000 == 0 and noun.lower() not in ("de", "d"):
        # «un milió d'euros», «cinc milions de persones»: milió/milions piden «de» ante el nombre.
        if noun[0].lower() in "aeiouàèéíòóúh":
            return words + " d'"  # el espacio original se consume: «d'euros»
        return words + " de" + gap
    return words + gap


def normalize_numbers(text: str) -> str:
    return _NUMBER.sub(_replace, text)
