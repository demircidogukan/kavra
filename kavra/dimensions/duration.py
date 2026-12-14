"""Duration değer tipi ve süre aritmetiği."""
from dataclasses import dataclass

from ..core.engine import Rule, Token, dim
from .numeral import positive
from .time.grain import MONTHS, SECONDS, add, index

_DOWN = {"year": ("month", 12), "quarter": ("month", 3), "month": ("day", 30), "week": ("day", 7),
         "day": ("hour", 24), "hour": ("minute", 60), "minute": ("second", 60)}


@dataclass(frozen=True)
class Dur:
    value: int
    grain: str

    def resolve(self, ctx):
        return {"type": "value", "value": self.value, "unit": self.grain, self.grain: self.value,
                "normalized": {"value": self.value * SECONDS[self.grain], "unit": "second"}}

    def shift(self, dt, sign=1):
        return add(dt, self.grain, sign * self.value)


def duration(v, grain):
    """Kesirli süreyi tam sayılı alt birime indirir: 1.5 saat -> 90 dakika."""
    while not float(v).is_integer() and grain in _DOWN:
        grain, k = _DOWN[grain]
        v *= k
    return Token("duration", Dur(int(round(v)), grain))


def combine(a, b):
    """'1 saat 30 dakika' -> 90 dakika. Büyükten küçüğe sıralı olmalı."""
    if index(a.grain) <= index(b.grain):
        return None
    if a.grain in MONTHS and b.grain in MONTHS:
        return duration(a.value * MONTHS[a.grain] // MONTHS[b.grain] + b.value, b.grain)
    if a.grain in MONTHS:
        return None
    return duration(a.value * SECONDS[a.grain] // SECONDS[b.grain] + b.value, b.grain)


is_dur = dim("duration")
is_grain = dim("time-grain")


def grain_token(g):
    return Token("time-grain", g)


# ---- dillerin ortak kural fabrikaları

def unit_rule():
    """<sayı> <birim>: "3 gün", "two hours"."""
    return Rule("<integer> <unit-of-duration>", [positive, is_grain], lambda c, n, g: duration(n.value.value, g.value))


def composite_rule(joiner=None):
    """<süre> [bağlaç] <süre>: "1 saat 30 dakika", "1 hour and 30 minutes"."""
    pattern = [is_dur, is_dur] if joiner is None else [is_dur, joiner, is_dur]
    return Rule("composite <duration>", pattern, lambda c, a, *r: combine(a.value, r[-1].value))


def approx_rules(prefix_rx, suffix_rx=None):
    """"yaklaşık 3 gün" / "3 gün gibi": değeri değiştirmez, kapsamı genişletir."""
    rules = [Rule("about|exactly <duration>", [prefix_rx, is_dur], lambda c, _, d: Token("duration", d.value))]
    if suffix_rx:
        rules.append(Rule("<duration> about", [is_dur, suffix_rx], lambda c, d, _: Token("duration", d.value)))
    return rules
