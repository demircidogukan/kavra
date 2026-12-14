"""Dil corpus'ları için beklenti yardımcıları. Her dil `langs/<kod>/corpus.py` içinde yalnız veri tutar:

    REF = datetime(2013, 2, 12, 4, 30)
    EXAMPLES = [(beklenti, ["metin", ...]), ...]     # metnin TAMAMI tek sonuç olarak bu beklentiyi vermeli
    NEGATIVE = [("metin", dims | None), ...]          # hiç sonuç vermemeli

Beklenti `(dim, alt-sözlük)` çiftidir; sonucun değeri alt-sözlüğü (iç içe) içermelidir.
"""
from datetime import datetime


def iso(*dt):
    return datetime(*dt).isoformat(timespec="milliseconds")


def at(*dt, grain):
    """Tek zaman: at(2013, 2, 12, 15, grain="hour")."""
    return "time", {"type": "value", "value": iso(*dt), "grain": grain}


def between(a, b, **extra):
    """Zaman aralığı; a/b demet ya da None (açık uç)."""
    v = {"type": "interval", **extra}
    if a is not None:
        v["from"] = {"value": iso(*a)}
    if b is not None:
        v["to"] = {"value": iso(*b)}
    return "time", v


def after(*dt):
    return between(dt, None)


def before(*dt):
    return between(None, dt)


def holiday(name, *dt):
    return "time", {"type": "value", "value": iso(*dt), "holiday": name}


def number(v):
    return "numeral", {"value": v}


def ordinal(v):
    return "ordinal", {"value": v}


def duration(v, unit):
    return "duration", {"value": v, "unit": unit}


def measure(dim, v, unit=None):
    return dim, {"value": v, **({"unit": unit} if unit else {})}


def measure_range(dim, lo, hi, unit):
    v = {"type": "interval"}
    if lo is not None:
        v["from"] = {"value": lo, "unit": unit}
    if hi is not None:
        v["to"] = {"value": hi, "unit": unit}
    return dim, v


def text(dim, v):
    return dim, {"value": v}


def _contains(got, want):
    if isinstance(want, dict):
        return isinstance(got, dict) and all(k in got and _contains(got[k], v) for k, v in want.items())
    return got == want


def check(parse, lang, ref, expected, sample):
    """Hata mesajı ya da None."""
    dim, want = expected
    res = [r for r in parse(sample, lang, ref, [dim]) if r["dim"] == dim]
    if not res:
        return "sonuç yok"
    if res[0]["body"] != sample:
        return "tam kapsamadı: %r" % res[0]["body"]
    if not _contains(res[0]["value"], want):
        return "beklenen %r, gelen %r" % (want, res[0]["value"])
    return None
