"""Zaman kurallarının yapı taşları: predicate'ler, TD kurucuları, anlam yardımcıları ve
dillerin yalnız regex vererek kullandığı kural fabrikaları (Duckling: Time/Helpers.hs)."""
import re
from dataclasses import replace
from datetime import datetime, timedelta

from ...core.engine import Pred, Rule, Token
from . import grain as G
from .computed import fixed_spec, spec_dates
from .data import TD, anchored, closest, nth_in, resolve_span

# ---------------------------------------------------------------- predicate'ler


def tp(test=None):
    return Pred("time", None if test is None else (lambda n: test(n.value)))


def form(*forms):
    return tp(lambda td: td.form in forms)


is_time = tp()
not_latent = Pred("time", lambda n: not n.latent)
is_tod = form("tod")
is_pod = form("pod")
is_month = form("month")
is_dow = form("dow")
ok_this_next = tp(lambda td: td.okthisnext)
finer_than_day = tp(lambda td: G.index(td.grain) < G.index("day"))
# latent gün numarası ("beşte" = ayın 5'i) part-of-day ile birleşmesin; latent saat birleşebilir ("akşam 7")
tod_or_not_latent = Pred("time", lambda n: not n.latent or n.value.form == "tod")
not_latent_tod = Pred("time", lambda n: not n.latent and n.value.form == "tod")


def grain_is(*gs):
    return Pred("time-grain", lambda n: n.value in gs)


# ---------------------------------------------------------------- kurucular

def T(td, latent=False):
    return Token("time", td, latent) if td is not None else None


def cycle(ref, g, n, count=None):
    """Bu/sonraki/önceki g döngüsü; count verilirse n'den başlayan count döngülük aralık."""
    s = G.add(G.trunc(ref, g), g, n)
    return anchored(s, G.add(s, g, count or 1), g, span_out=count is not None)


def tod(h, m=None, s=None, h12=None, latent=False):
    g = "second" if s is not None else "minute" if m is not None else "hour"
    return T(TD(grain=g, hour=h, minute=m, second=s, h12=(h <= 12) if h12 is None else h12, form="tod"), latent)


def date_td(y, m, d, form="date"):
    datetime(y, m, d)   # geçersiz tarih -> ValueError -> kural eşleşmez
    return TD(year=y, month=m, day=d, form=form)


def month_td(m):
    return TD(month=m, grain="month", form="month", okthisnext=True)


def dow_td(i):
    return TD(weekday=i, form="dow", okthisnext=True)


def pod_td(h1, h2):
    return TD(grain="hour", pod=(h1, h2), form="pod")


def weekend_td():
    return TD(grain="hour", weekday=4, pod=(18, 72), form="weekend", okthisnext=True)


def year_td(y):
    return TD(year=y, grain="year", form="year")


def with_day(td, d):
    return replace(td, day=d, grain="day", form="monthday", okthisnext=False)


def span_between(a, b):
    """İki sabit TD'nin başlangıçları arası ("haftanın geri kalanı": bugün -> gelecek pazartesi)."""
    return anchored(a.anchor[0], b.anchor[0], "day", span_out=True)


def interval(a, b, closed=True):
    return TD(grain=G.finer(a.grain, b.grain), interval=(a, b, closed)) if a and b else None


def year2(v, ref):
    """İki haneli yıl: ref yılının 10 yıl sonrasına kadar 20xx, sonrası 19xx."""
    if v >= 100:
        return v
    return 2000 + v if v <= ref.year % 100 + 10 else 1900 + v


# ---------------------------------------------------------------- anlam yardımcıları

def in_duration(ref, dur, sign=1):
    """"3 gün sonra" / "3 gün önce": bir alt birime yuvarlanmış an."""
    g = G.FINER[dur.grain]
    s = G.trunc(dur.shift(ref, sign), g)
    return anchored(s, G.add(s, g, 1), g)


def after_time(td, dur, ref, sign=1):
    """"<zaman>dan 30 dakika sonra"."""
    sp = resolve_span(td, ref)
    if sp:
        g = G.finer(td.grain, dur.grain)
        s = G.trunc(dur.shift(sp[0], sign), g)
        return anchored(s, G.add(s, g, 1), g)


def for_duration(td, dur, ref):
    """"<zaman>dan itibaren <süre> boyunca": [başlangıç, başlangıç + süre) yarı açık aralık.
    (Duckling kapalı aralık verir ve sonuna bir grain ekler: "10 gün" 11 gün olur; burada süre birebir korunur.)"""
    end = after_time(td, dur, ref)
    return interval(td, end, closed=False) if end else None


def nth_of(outer, inner, n, ref, back=False):
    """"ekimin birinci salısı" (n=0) / "ekimin son pazartesisi" (back)."""
    sp = resolve_span(outer, ref)
    return sp and nth_in(inner, sp, n, back)


def cycle_of(outer, g, n, ref):
    """"<zaman>ın n. <döngü>sü" ("2014'ün üçüncü çeyreği"); n=-1: son."""
    sp = resolve_span(outer, ref)
    if sp:
        base = G.trunc(sp[1] - timedelta(microseconds=1), g) if n < 0 else G.add(G.trunc(sp[0], g), g, n)
        return anchored(base, G.add(base, g, 1), g)


def part_of(td, ref, unit, a, b):
    """Bir dönemin parçası (kapalı): ay için gün (1,10)=başı (11,20)=ortası (21,-1)=sonu,
    yıl için ay, hafta için gün. -1 = dönemin sonu."""
    sp = resolve_span(td, ref)
    if not sp:
        return None
    s, e = sp
    start = G.add(s, unit, a - 1)
    end = e if b == -1 else G.add(s, unit, b)
    if not s <= start < end <= e:
        return None
    return anchored(start, end, "day", span_out=True)


def closest_to(inner, target, ref, n=0):
    sp = resolve_span(target, ref)
    return sp and closest(inner, sp, n)


# ---------------------------------------------------------------- kural fabrikaları

def grain_rules(table):
    """[(grain, regex)] -> time-grain token'ları."""
    return [Rule("time-grain " + g, [rx], (lambda g: lambda c, m: Token("time-grain", g))(g)) for g, rx in table]


def instant_rules(table):
    """[(grain, kayma, regex)]: "bugün" (day, 0), "yarın" (day, 1) ..."""
    return [Rule("instant %s%+d" % (g, n), [rx], (lambda g, n: lambda c, m: T(cycle(c.ref, g, n)))(g, n))
            for g, n, rx in table]


def dow_rules(patterns, suffix=""):
    """7 regex, pazartesiden başlayarak."""
    return [Rule("day of week %d" % i, ["(?:%s)%s" % (rx, suffix)], (lambda i: lambda c, m: T(dow_td(i)))(i))
            for i, rx in enumerate(patterns)]


def month_rules(patterns, suffix=""):
    """12 regex, ocaktan başlayarak."""
    return [Rule("month %d" % (i + 1), ["(?:%s)%s" % (rx, suffix)], (lambda i: lambda c, m: T(month_td(i + 1)))(i))
            for i, rx in enumerate(patterns)]


def season_rules(table, latent=False):
    """[(regex, (ay1, gün1, ay2, gün2))]."""
    return [Rule("season", [rx], (lambda s: lambda c, m: T(TD(season=s, form="season", okthisnext=True), latent))(s))
            for rx, s in table]


def pod_rules(table):
    """[(regex, (saat1, saat2), latent)] gün içi bölümler: sabah, akşam ..."""
    return [Rule("part of day", [rx], (lambda p, lt: lambda c, m: T(pod_td(*p), lt))(p, lt)) for rx, p, lt in table]


def holiday_td(name, spec, ref):
    fixed = fixed_spec(spec)
    if fixed:
        return TD(month=fixed[0], day=fixed[1], holiday=name, form="holiday", okthisnext=True)
    return TD(dates=spec_dates(name, spec, ref.year), holiday=name, form="holiday", okthisnext=True)


def holiday_rules(holidays, normalize, suffix=""):
    """holidays: [(ad, regex | None, spec)] ya da {ad: spec}. regex None ise addan üretilir
    (boşluklar esnek, sonuna dilin ek regex'i eklenir)."""
    entries = [(k, None, v) for k, v in holidays.items()] if isinstance(holidays, dict) else list(holidays)
    rules = []
    for name, rx, spec in entries:
        if rx is None:
            rx = r"\s+".join(re.escape(w) for w in normalize(name).split()) + suffix
        fixed_spec(spec) or callable(spec) or spec_dates(name, spec, 2000)   # tanım hatası hemen yükselsin
        rules.append(Rule("holiday " + name, [rx], (lambda n, s: lambda c, m: T(holiday_td(n, s, c.ref)))(name, spec)))
    return rules
