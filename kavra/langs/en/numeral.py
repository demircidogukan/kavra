"""English numerals and ordinals (Duckling Numeral/EN + Ordinal/EN)."""
from ...core.engine import Rule
from ...dimensions import numeral as N
from ...dimensions.numeral import is_ord, num, ordinal

ONES = {"zero": 0, "nil": 0, "naught": 0, "nought": 0, "none": 0, "one": 1, "single": 1, "two": 2, "three": 3,
        "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
        "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19}
TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fourty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80,
        "ninety": 90}
POWERS = {"hundred": (100, 2), "thousand": (1000, 3), "million": (10**6, 6), "billion": (10**9, 9),
          "trillion": (10**12, 12)}
ORD_ONES = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8,
            "ninth": 9, "tenth": 10, "eleventh": 11, "twelfth": 12, "thirteenth": 13, "fourteenth": 14, "fifteenth": 15,
            "sixteenth": 16, "seventeenth": 17, "eighteenth": 18, "nineteenth": 19}
ORD_TENS = {"twentieth": 20, "thirtieth": 30, "fortieth": 40, "fiftieth": 50, "sixtieth": 60, "seventieth": 70,
            "eightieth": 80, "ninetieth": 90}
ORD_POWERS = {"hundredth": 100, "thousandth": 1000, "millionth": 10**6}

_ONES_9 = {k: v for k, v in ONES.items() if 1 <= v <= 9 and k != "single"}
WORDS = {**ONES, **TENS, **{"%s-%s" % (t, u): tv + uv for t, tv in TENS.items() for u, uv in _ONES_9.items()}}
ORDINALS = {**ORD_ONES, **ORD_TENS, **ORD_POWERS,
            **{"%s%s%s" % (t, sep, u): tv + uv for t, tv in TENS.items() for u, uv in ORD_ONES.items() if uv <= 9
               for sep in ("-", " ", "")}}


def _alt(d):
    return "|".join(sorted(d, key=len, reverse=True))


def _ordinal_compose(c, a, o):
    n, w = a.value.value, o.value.value
    if w >= 100 and n < w:
        return ordinal(n * w, True)          # "two hundredth"
    if n > w and n >= 100:
        return ordinal(n + w, True)          # "one hundred twenty-first"
    return None


rules = [
    Rule("decimal number", [r"(\d*\.\d+)"], lambda c, m: num(float(m.group(1)))),
    Rule("comma-separated numbers", [r"(\d{1,3}(?:,\d\d\d){1,5}(?:\.\d+)?)"],
         lambda c, m: num(float(m.group(1).replace(",", "")))),
    Rule("number words", ["(%s)" % _alt(WORDS)], lambda c, m: num(WORDS[m.group(1)])),
    Rule("a/an (one) before a power", [r"an?(?= (?:hundred|thousand|million|billion|trillion))"], lambda c, m: num(1)),
    Rule("powers of tens", ["(%ss?)" % _alt(POWERS)], lambda c, m: num(*POWERS[m.group(1).rstrip("s")], True)),
    Rule("a dozen", [r"(?:an? )?dozens?"], lambda c, m: num(12, 1, True)),
    Rule("a couple (of)", [r"(?:an? )?couple(?: of)?"], lambda c, m: num(2)),
    Rule("half", [r"(?:a |one )?half"], lambda c, m: num(.5)),
    Rule("quarter", [r"(?:a |one )?quarter"], lambda c, m: num(.25)),
    N.tens_units_rule(set(TENS.values())),
    N.multiply_rule(),
    N.sum_rule(),
    N.sum_rule(r"and"),
    N.decimal_word_rule(r"point|dot"),
    N.negative_rule(r"-|minus|negative"),
    N.magnitude_suffix_rule({"k": 1e3, "m": 1e6, "g": 1e9}),
    Rule("ordinal (digits)", [r"0*(\d+) ?(?:st|nd|rd|th)"], lambda c, m: ordinal(m.group(1))),
    Rule("ordinal (words)", ["(%s)" % _alt(ORDINALS)], lambda c, m: ordinal(ORDINALS[m.group(1)], True)),
    Rule("<numeral> <ordinal word>", [N.int_between(1, 10**12), is_ord(word=True)], _ordinal_compose),
    Rule("<numeral> and <ordinal word>", [N.int_between(100, 10**12), r"and", is_ord(word=True)],
         lambda c, a, _, o: _ordinal_compose(c, a, o)),
]
