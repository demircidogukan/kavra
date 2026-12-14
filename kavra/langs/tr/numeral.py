"""Türkçe sayılar ve sıra sayıları (Duckling Numeral/TR + Ordinal/TR, hal ekleriyle)."""
from ...core.engine import Rule
from ...dimensions import numeral as N
from ...dimensions.numeral import is_ord, num, ordinal

ZERO = {"sıfır": 0, "yok": 0, "hiç": 0}
UNITS = {"bir": 1, "bi": 1, "yek": 1, "tek": 1, "iki": 2, "üç": 3, "dört": 4, "dörd": 4, "beş": 5,
         "altı": 6, "yedi": 7, "sekiz": 8, "dokuz": 9}   # "dörd": ünsüz yumuşaması (dördü, dörde)
TENS = {"on": 10, "yirmi": 20, "otuz": 30, "kırk": 40, "elli": 50, "altmış": 60, "atmış": 60,
        "yetmiş": 70, "seksen": 80, "doksan": 90}
POWERS = {"yüz": (100, 2), "bin": (1000, 3), "milyon": (10**6, 6), "milyar": (10**9, 9), "trilyon": (10**12, 12)}
# Hal/iyelik ekleri: ikiye, ikiyi, ikide, ikiden, ikisi, ikisinde, üçünde, 5'te, 10'unda.
# Ek almış sayı latent'tir (tek başına çıktı vermez) ama tarih/saat kurallarında kullanılır.
SUFFIX = r"(y?[ıiuüea]|[dt][ae]n?|s[ıiuü](?:n(?:[dt][ae]n?|[ae]))?|[ıiuü]n(?:[dt][ae]n?|[ae])?)"


def _compound_words():
    """Bitişik yazımlar: onbir, ikiyüz, beşbin, otuzbin, üçyüzbin, ikibuçuk, onikibuçuk."""
    units = {k: v for k, v in UNITS.items() if k not in ("yek", "tek")}
    w = {k: (v, None) for k, v in {**ZERO, **UNITS, **TENS}.items()}
    for t, tv in TENS.items():
        w.update({t + u: (tv + uv, None) for u, uv in units.items()})
        w[t + "bin"] = (tv * 1000, 4)
        w[t + "buçuk"] = (tv + .5, None)
        w.update({t + u + "buçuk": (tv + uv + .5, None) for u, uv in units.items() if u != "dörd"})
    w["yüz"], w["bin"], w["yüzbin"] = (100, 2), (1000, 3), (100000, 5)
    for u, uv in units.items():
        if uv >= 2 and u != "dörd":
            w[u + "yüz"], w[u + "bin"], w[u + "yüzbin"] = (uv * 100, 2), (uv * 1000, 3), (uv * 100000, 5)
        if u != "dörd":
            w[u + "buçuk"] = (uv + .5, None)
    return w


WORDS = _compound_words()
_WORDS_RX = "(%s)%s?" % ("|".join(sorted(WORDS, key=len, reverse=True)), SUFFIX)

ORDINAL_WORDS = {"ilk": 1, "birinci": 1, "ikinci": 2, "üçüncü": 3, "dördüncü": 4, "beşinci": 5, "altıncı": 6,
                 "yedinci": 7, "sekizinci": 8, "dokuzuncu": 9, "onuncu": 10, "yirminci": 20, "otuzuncu": 30,
                 "kırkıncı": 40, "ellinci": 50, "altmışıncı": 60, "yetmişinci": 70, "sekseninci": 80,
                 "doksanıncı": 90, "yüzüncü": 100, "bininci": 1000, "milyonuncu": 10**6}
_ORDINAL_RX = "(%s)(?:s[ıiuü](?:n(?:[dt][ae]n?|[ae]))?|[dt][ae])?" % "|".join(sorted(ORDINAL_WORDS, key=len, reverse=True))


def _ordinal_compose(c, a, o):
    n, w = a.value.value, o.value.value
    if w >= 100 and n < 10:
        return ordinal(n * w, True)          # "iki yüzüncü"
    if n > w and n >= 10:
        return ordinal(n + w, True)          # "yirmi birinci", "yüz yirminci"
    return None


rules = [
    Rule("integer (numeric) with suffix", [r"(\d{1,18})'?" + SUFFIX], lambda c, m: num(int(m.group(1)), suffix=m.group(2))),
    Rule("decimal number", [r"(\d*,\d+)"], lambda c, m: num(float(m.group(1).replace(",", ".")))),
    Rule("decimal with thousands separator", [r"(\d+(?:\.\d\d\d)+,\d+)"],
         lambda c, m: num(float(m.group(1).replace(".", "").replace(",", ".")))),
    Rule("integer with thousands separator .", [r"(\d{1,3}(?:\.\d\d\d){1,5})"],
         lambda c, m: num(int(m.group(1).replace(".", "")))),
    Rule("number words", [_WORDS_RX], lambda c, m: num(WORDS[m.group(1)][0], WORDS[m.group(1)][1], suffix=m.group(2))),
    Rule("powers of tens", ["(%s)%s?" % ("|".join(POWERS), SUFFIX)],
         lambda c, m: num(*POWERS[m.group(1)], True, m.group(2))),
    Rule("dozen / group of ten", [r"(düzine|deste)"], lambda c, m: num(12 if m.group(1) == "düzine" else 10, 1, True)),
    Rule("a couple (of)", [r"(?:bir )?çift"], lambda c, m: num(2, 1)),
    Rule("half", [r"yarım"], lambda c, m: num(.5)),
    Rule("quarter", [r"çeyrek"], lambda c, m: num(.25)),
    N.tens_units_rule(set(TENS.values())),
    N.multiply_rule(),
    N.sum_rule(),
    Rule("number + half (buçuk)", [N.bare, r"buçuk(?:'?" + SUFFIX + ")?"],
         lambda c, a, m: num(a.value.value + .5, suffix=m.group(1))),
    N.decimal_word_rule(r"nokta|virgül"),
    N.negative_rule(r"-|eksi|negatif"),
    N.magnitude_suffix_rule({"k": 1e3, "b": 1e3, "g": 1e9}),   # "m" yok: Türkçede "5m" = 5 metre
    # ---- sıra sayıları
    Rule("ordinal (digits)", [r"0*(\d+) ?'?(?:inci|nci|ıncı|ncı|uncu|ncu|üncü|ncü|\.)"], lambda c, m: ordinal(m.group(1))),
    Rule("ordinal (words)", [_ORDINAL_RX], lambda c, m: ordinal(ORDINAL_WORDS[m.group(1)], True)),
    Rule("<numeral> <ordinal word>", [N.int_between(1, 10**12, suffix_ok=False), is_ord(word=True)], _ordinal_compose),
]
