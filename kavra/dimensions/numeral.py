"""Numeral ve Ordinal değer tipleri, predicate'ler ve dillerin ortak kullandığı birleştirme kuralları."""
from dataclasses import dataclass

from ..core.engine import Pred, Rule, Token


def clean(v):
    """Tam sayıya eşit float'ları int yapar (çıktı için)."""
    v = round(v, 10)
    return int(v) if float(v).is_integer() else v


@dataclass(frozen=True)
class Num:
    value: float
    grain: int | None = None   # 10'un kuvveti: "yüz"=2, "bin"=3 (toplama/çarpma kurallarında kullanılır)
    mult: bool = False         # çarpan olabilir mi ("bin", "milyon", "düzine")
    suffix: str | None = None  # dile özgü ek ("beşte", "5'inde"); varsa token latent'tir

    @property
    def is_int(self):
        return float(self.value).is_integer()

    def resolve(self, ctx):
        return {"type": "value", "value": clean(self.value)}


@dataclass(frozen=True)
class Ord:
    value: int
    word: bool = False   # yazıyla mı ("birinci") — yazıyla olanlar birleşebilir ("yirmi birinci")

    def resolve(self, ctx):
        return {"type": "value", "value": self.value}


def num(value, grain=None, mult=False, suffix=None):
    return Token("numeral", Num(value, grain, mult, suffix), suffix is not None)


def ordinal(value, word=False):
    return Token("ordinal", Ord(int(value), word))


# ---- predicate'ler

def is_num(test=None):
    return Pred("numeral", None if test is None else (lambda n: test(n.value)))


def int_between(lo, hi, suffix_ok=True):
    return is_num(lambda v: v.is_int and lo <= v.value <= hi and (suffix_ok or v.suffix is None))


def is_ord(lo=1, hi=10**9, word=None):
    return Pred("ordinal", lambda n: lo <= n.value.value <= hi and (word is None or n.value.word == word))


positive = is_num(lambda v: v.value > 0)
bare = is_num(lambda v: v.suffix is None)


def decimals(v):
    """'virgül' sonrası tam sayıyı kesire çevirir: 25 -> 0.25."""
    v = int(v)
    return v / 10 ** len(str(v))


# ---- dillerin ortak birleştirme kuralları (Duckling: compose by multiplication / intersect)

def multiply_rule():
    """<sayı> <çarpan>: "iki bin", "three hundred"."""
    return Rule("compose by multiplication", [bare, is_num(lambda v: v.mult)],
                lambda c, a, b: num(a.value.value * b.value.value, b.value.grain, suffix=b.value.suffix)
                if b.value.value > a.value.value else None)


def sum_rule(joiner=None):
    """<büyük basamaklı sayı> [bağlaç] <küçük sayı>: "bin dokuz yüz", "one hundred and five"."""
    head = is_num(lambda v: v.grain is not None and v.suffix is None)
    tail = is_num(lambda v: not v.mult and v.value > 0)
    pattern = [head, tail] if joiner is None else [head, joiner, tail]
    return Rule("intersect" if joiner is None else "intersect (with joiner)", pattern,
                lambda c, a, *r: num(a.value.value + r[-1].value.value, suffix=r[-1].value.suffix)
                if 10 ** a.value.grain > r[-1].value.value else None)


def tens_units_rule(tens_values):
    """<onlar> <birler>: "otuz beş", "thirty five"."""
    return Rule("integer tens + units",
                [is_num(lambda v: v.value in tens_values and v.grain is None and v.suffix is None),
                 int_between(1, 9)],
                lambda c, a, b: num(a.value.value + b.value.value, suffix=b.value.suffix))


def decimal_word_rule(point_rx):
    """<sayı> <virgül/nokta> <sayı>: "bir virgül beş", "one point five"."""
    return Rule("number point number", [bare, point_rx, is_num(lambda v: v.grain is None and v.is_int)],
                lambda c, a, _, b: num(a.value.value + decimals(b.value.value), suffix=b.value.suffix))


def negative_rule(minus_rx):
    return Rule("negative numbers", [minus_rx, positive], lambda c, _, a: num(-a.value.value, suffix=a.value.suffix))


def magnitude_suffix_rule(table):
    """<sayı>k / b / g: table = {"k": 1e3, ...}."""
    return Rule("numbers suffixes (K, M, G)", [bare, "(%s)(?=[\\W$€]|$)" % "|".join(table)],
                lambda c, a, m: num(a.value.value * table[m.group(1)]))
