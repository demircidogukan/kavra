"""Birimli ölçüler: temperature, distance, volume, quantity, amount-of-money, percentage.

Hepsi aynı değer tipini (Measure) ve aynı kural fabrikalarını kullanır; diller yalnız birim
regex'lerini ve aralık kelimelerini verir.
"""
from dataclasses import dataclass, replace

from ..core.engine import Pred, Rule, Token
from .numeral import clean, is_num, positive

MEASURES = ("temperature", "distance", "volume", "quantity", "amount-of-money", "percentage")


@dataclass(frozen=True)
class Measure:
    value: float | None
    unit: str | None = None
    lo: float | None = None      # aralık alt sınırı (value None iken)
    hi: float | None = None      # aralık üst sınırı

    def resolve(self, ctx):
        def one(v):
            out = {"value": clean(v)}
            if self.unit:
                out["unit"] = self.unit
            return out
        if self.value is not None:
            return {"type": "value", **one(self.value)}
        out = {"type": "interval"}
        if self.lo is not None:
            out["from"] = one(self.lo)
        if self.hi is not None:
            out["to"] = one(self.hi)
        return out


def measure(dim, v, unit=None):
    return Token(dim, Measure(v, unit))


def is_measure(*dims, single=True):
    return Pred(dims or MEASURES, (lambda n: n.value.value is not None) if single else None)


# ---- kural fabrikaları

def unit_rules(dim, table, source=positive):
    """<sayı> <birim>. table: [(regex, birim, çarpan)]; çarpan değeri normalize eder (kg -> 1000 gram)."""
    return [Rule("<%s> %s" % (dim, unit), [source, rx],
                 (lambda unit, k: lambda c, n, _: measure(dim, n.value.value * k, unit))(unit, k))
            for rx, unit, k in table]


def prefix_unit_rules(dim, table, source=positive):
    """<birim> <sayı>: "$20", "₺100"."""
    return [Rule("%s <%s>" % (unit, dim), [rx, source],
                 (lambda unit, k: lambda c, _, n: measure(dim, n.value.value * k, unit))(unit, k))
            for rx, unit, k in table]


def unit_on_measure_rules(dim, table):
    """<ölçü> <birim>: birimsiz ölçüye birim ekler ("37 derece C")."""
    return [Rule("<%s> %s" % (dim, unit), [Pred(dim, lambda n: n.value.unit in (None, "degree")), rx],
                 (lambda unit: lambda c, m, _: Token(dim, replace(m.value, unit=unit)))(unit))
            for rx, unit in table]


def subunit_rules(dim, rx, unit, factor, joiner=None):
    """Alt birim: "25 kuruş" -> 0.25 TRY, "100 lira 75 kuruş" -> 100.75 TRY."""
    whole = Pred(dim, lambda n: n.value.unit == unit and n.value.value is not None)
    tail = [joiner, positive, rx] if joiner else [positive, rx]
    return [
        Rule("<%s> subunit" % unit, [positive, rx], lambda c, n, _: measure(dim, n.value.value * factor, unit)),
        Rule("<%s> and <subunit>" % unit, [whole] + tail,
             lambda c, m, *r: measure(dim, m.value.value + r[-2].value.value * factor, unit)),
    ]


def _units_ok(a, b):
    ua, ub = getattr(a, "unit", None), getattr(b, "unit", None)   # a sayı (Num) olabilir
    return ua is None or ub is None or ua == ub


def _iv(dim, lo, hi, unit):
    if lo is not None and hi is not None and lo >= hi:
        return None
    return Token(dim, Measure(None, unit, lo, hi))


def interval_rules(dims, range_sep=None, between=(), at_least=(), at_most=(), more_than_suffix=None,
                   less_than_suffix=None):
    """Ölçü aralıkları (Duckling: between / under / over).
      range_sep        : "<ölçü> - <ölçü>", "<sayı> - <ölçü>"
      between          : [(önek|None, orta, sonek|None)]: "between X and Y", "X ile Y arası"
      at_least/at_most : önek regex'leri ("en az", "at least" / "en fazla", "under")
      *_than_suffix    : sonek regex'leri ("'den fazla" / "'den az")
    """
    rules = []
    for d in dims:
        m = is_measure(d)
        lead = m | is_num()

        def span(c, a, b, d=d):
            if not _units_ok(a.value, b.value):
                return None
            unit = b.value.unit or getattr(a.value, "unit", None)
            return _iv(d, a.value.value, b.value.value, unit)

        if range_sep:
            rules.append(Rule("<%s> - <%s>" % (d, d), [lead, range_sep, m], lambda c, a, _, b, f=span: f(c, a, b)))
        for pre, mid, post in between:
            pat = ([pre] if pre else []) + [lead, mid, m] + ([post] if post else [])
            na, nb = (1, 3) if pre else (0, 2)
            rules.append(Rule("between <%s> and <%s>" % (d, d), pat,
                              lambda c, *it, f=span, na=na, nb=nb: f(c, it[na], it[nb])))
        for rx in at_least:
            rules.append(Rule("at least <%s>" % d, [rx, m], lambda c, _, x, d=d: _iv(d, x.value.value, None, x.value.unit)))
        for rx in at_most:
            rules.append(Rule("at most <%s>" % d, [rx, m], lambda c, _, x, d=d: _iv(d, None, x.value.value, x.value.unit)))
        if more_than_suffix:
            rules.append(Rule("<%s> or more" % d, [m, more_than_suffix],
                              lambda c, x, _, d=d: _iv(d, x.value.value, None, x.value.unit)))
        if less_than_suffix:
            rules.append(Rule("<%s> or less" % d, [m, less_than_suffix],
                              lambda c, x, _, d=d: _iv(d, None, x.value.value, x.value.unit)))
    return rules


def negate_rules(dim, prefix=None, suffix=None):
    """"sıfırın altında 2 derece" / "2 derece sıfırın altında" -> -2."""
    m = is_measure(dim)
    rules = []
    if prefix:
        rules.append(Rule("below zero <%s>" % dim, [prefix, m],
                          lambda c, _, x: Token(dim, replace(x.value, value=-abs(x.value.value)))))
    if suffix:
        rules.append(Rule("<%s> below zero" % dim, [m, suffix],
                          lambda c, x, _: Token(dim, replace(x.value, value=-abs(x.value.value)))))
    return rules


def approx_rules(dims, prefix=None, suffix=None):
    """"yaklaşık 5 km" / "5 km kadar": değeri değiştirmez."""
    rules = []
    for d in dims:
        m = is_measure(d, single=False)
        if prefix:
            rules.append(Rule("about <%s>" % d, [prefix, m], lambda c, _, x, d=d: Token(d, x.value)))
        if suffix:
            rules.append(Rule("<%s> about" % d, [m, suffix], lambda c, x, _, d=d: Token(d, x.value)))
    return rules


def percentage_rules(prefix=None, suffix=None):
    """"%20", "20%" (ortak) + dile özgü "yüzde 20" / "20 percent"."""
    rules = [Rule("%<number>", [r"%", is_num()], lambda c, _, n: measure("percentage", n.value.value)),
             Rule("<number>%", [is_num(), r"%"], lambda c, n, _: measure("percentage", n.value.value))]
    if prefix:
        rules.append(Rule("percent <number>", [prefix, is_num()], lambda c, _, n: measure("percentage", n.value.value)))
    if suffix:
        rules.append(Rule("<number> percent", [is_num(), suffix], lambda c, n, _: measure("percentage", n.value.value)))
    return rules
