"""Zaman değeri (TimeData) ve cebri.

Bir TD, zaman çizelgesinde bir küme tanımlar: alan kısıtları (yıl, ay, gün, haftanın günü, saat ...),
gün içi aralık (pod), sabit aralık (anchor), mevsim, açık tarih listesi ya da iki TD arasındaki aralık.
`occurrences` bu kümenin bir penceredeki gerçekleşmelerini sırayla üretir; `resolve_span` referans
zamana göre doğru olanı seçer; `intersect` iki TD'yi birleştirir.
"""
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta, timezone

from . import grain as G

FIELDS = ("year", "month", "day", "weekday", "hour", "minute", "second")
_WINDOW_BACK = timedelta(days=800)
_WINDOW_FORWARD = timedelta(days=3700)
_SLACK = timedelta(days=8)   # şu an içinde bulunulan aralıkları (hafta sonu vb.) kaçırmamak için


@dataclass(frozen=True)
class TD:
    grain: str = "day"
    year: int | None = None
    month: int | None = None
    day: int | None = None
    weekday: int | None = None       # 0 = pazartesi
    hour: int | None = None
    minute: int | None = None
    second: int | None = None
    h12: bool = False                # saat 12'lik belirsiz: 3 -> 03:00 ya da 15:00
    pod: tuple | None = None         # gün içi (başlangıç saati, bitiş saati); bitiş 24'ü aşabilir
    anchor: tuple | None = None      # sabit (başlangıç, bitiş)
    season: tuple | None = None      # (ay1, gün1, ay2, gün2), kapalı
    dates: tuple | None = None       # yalnız bu günler (hesaplanan / özel günler)
    interval: tuple | None = None    # (TD, TD, kapalı_mı)
    span_out: bool = False           # sonuç aralık olarak verilir
    direction: str | None = None     # "after" | "before": açık uçlu aralık
    tz: int | None = None            # ifadede belirtilen saat dilimi (UTC'ye göre dakika)
    form: str = ""                   # kural predicate'leri için tür etiketi: dow, month, tod, pod ...
    okthisnext: bool = False         # "bu/gelecek/geçen X" ile kullanılabilir mi
    holiday: str | None = None

    # ---- çözümleme

    def resolve(self, ctx):
        return resolve(self, ctx)


def has_cons(td):
    return td.pod is not None or td.dates is not None or any(getattr(td, f) is not None for f in FIELDS)


def spanlike(td):
    return bool(td.pod or td.season or td.span_out)


def anchored(s, e, grain, **kw):
    return TD(grain=grain, anchor=(s, e), **kw)


# ---------------------------------------------------------------- gerçekleşmeler

def _day_ok(td, d):
    return ((td.year is None or d.year == td.year) and (td.month is None or d.month == td.month)
            and (td.day is None or d.day == td.day) and (td.weekday is None or d.weekday() == td.weekday))


def _safe_date(y, m, d):
    try:
        return date(y, m, d)
    except ValueError:
        return None


def _candidate_days(td, d0, d1, back):
    """[d0, d1] içinde td'nin gün kısıtlarına uyabilecek günler; kısıtlara göre doğrudan atlar."""
    if td.dates is not None:
        days = [d for d in td.dates if d0 <= d <= d1]
    elif td.month is not None and td.day is not None:
        days = [x for y in range(d0.year, d1.year + 1) if (x := _safe_date(y, td.month, td.day)) and d0 <= x <= d1]
    elif td.day is not None:
        months = ((y, m) for y in range(d0.year, d1.year + 1) for m in range(1, 13))
        days = [x for y, m in months if (x := _safe_date(y, m, td.day)) and d0 <= x <= d1]
    elif td.month is not None:
        days = [x for y in range(d0.year, d1.year + 1) for dd in range(1, 32)
                if (x := _safe_date(y, td.month, dd)) and d0 <= x <= d1]
    elif td.weekday is not None:
        first = d0 + timedelta(days=(td.weekday - d0.weekday()) % 7)
        days = [first + timedelta(days=7 * i) for i in range(max(0, (d1 - first).days // 7 + 1))]
    else:
        n = (d1 - d0).days
        steps = range(n, -1, -1) if back else range(n + 1)
        return (d0 + timedelta(days=i) for i in steps)
    return reversed(days) if back else days


def _day_spans(td, d):
    base = datetime(d.year, d.month, d.day)
    if td.hour is not None:
        hours = sorted({td.hour % 12, td.hour % 12 + 12}) if td.h12 and td.hour <= 12 else [td.hour]
        step = timedelta(seconds=G.SECONDS[td.grain] if G.index(td.grain) <= G.index("hour") else 3600)
        return [(s, s + step) for s in
                (base.replace(hour=h, minute=td.minute or 0, second=td.second or 0) for h in hours)]
    if td.pod:
        return [(base + timedelta(hours=td.pod[0]), base + timedelta(hours=td.pod[1]))]
    return [(base, base + timedelta(days=1))]


def occurrences(td, lo, hi, back=False):
    """td'nin [lo, hi) ile kesişen gerçekleşmeleri (başlangıç, bitiş), zaman sırasıyla (back: tersten)."""
    if td.season:
        m1, d1, m2, d2 = td.season
        spans = [(datetime(y, m1, d1), datetime(y + (m2 < m1), m2, d2) + timedelta(days=1))
                 for y in range(lo.year - 1, hi.year + 1)]
        spans = [(s, e) for s, e in spans if s < hi and e > lo]
        yield from reversed(spans) if back else spans
        return
    if not has_cons(td):
        if td.anchor and td.anchor[0] < hi and td.anchor[1] > lo:
            yield td.anchor
        return
    if td.anchor:
        lo, hi = max(lo, td.anchor[0]), min(hi, td.anchor[1])
    if td.year is not None:
        lo, hi = max(lo, datetime(td.year, 1, 1)), min(hi, datetime(td.year + 1, 1, 1))
    if lo >= hi:
        return
    last = hi - timedelta(microseconds=1)
    if td.day is None and td.weekday is None and td.hour is None and td.pod is None and td.dates is None:
        g = "month" if td.month is not None else "year"
        cur = G.trunc(last if back else lo, g)
        while (G.add(cur, g, 1) > lo) if back else (cur < hi):
            if td.month is None or cur.month == td.month:
                yield cur, G.add(cur, g, 1)
            cur = G.add(cur, g, -1 if back else 1)
        return
    # pod'lu aralıklar (hafta sonu: cuma 18 -> pazartesi 00) önceki günlerde başlayabilir
    start_day = (lo - timedelta(hours=td.pod[1]) if td.pod else lo).date()
    for d in _candidate_days(td, start_day, last.date(), back):
        if _day_ok(td, d):
            spans = _day_spans(td, d)
            for s, e in (reversed(spans) if back else spans):
                if s < hi and e > lo:
                    yield s, e


def _window(td, ref):
    if td.anchor:
        return td.anchor
    if td.year is not None:
        return datetime(td.year, 1, 1), datetime(td.year + 1, 1, 1)
    return ref - _WINDOW_BACK, ref + _WINDOW_FORWARD


def resolve_span(td, ref, mode="future", skip=0):
    """mode:
      future : ilk gelecek gerçekleşme (aralık benzerleri için içinde bulunulan dahil); yoksa penceredeki ilk
      next   : başlangıcı ref'ten sonra olan ilk
      past   : tamamen bitmiş en yakın
    skip: o kadar gerçekleşmeyi atla ("öbür salı" = skip 1, "iki salı önce" = past skip 1)."""
    lo, hi = _window(td, ref)
    if mode == "past":
        top = min(hi, ref + _SLACK) if hi > ref else hi
        found = (sp for sp in occurrences(td, lo, top, back=True) if sp[1] <= ref)
        return next((sp for i, sp in enumerate(found) if i == skip), None)
    start = max(lo, ref - _SLACK) if hi > ref else lo
    first = None
    for s, e in occurrences(td, start, hi):
        ok = s > ref if mode == "next" else (e > ref if spanlike(td) else s >= ref)
        if ok:
            if skip:
                skip -= 1
                continue
            # Duckling: gelecek bir yıldan uzaksa ve son bir yılda varsa geçmiş seçilir ("pazar 10 şubat")
            if mode == "future" and s - ref > timedelta(days=366):
                past = resolve_span(td, ref, "past")
                if past and ref - past[0] < timedelta(days=366):
                    return past
            return s, e
        first = first or (s, e)
    return first if mode == "future" and not skip else None


def pin(td, ref, mode, skip=0):
    """td'nin seçilen gerçekleşmesini sabit bir TD'ye çevirir ("gelecek salı", "geçen kış")."""
    sp = resolve_span(td, ref, mode, skip)
    if sp:
        return anchored(*sp, td.grain, span_out=spanlike(td), holiday=td.holiday, tz=td.tz)


def nth_in(inner, outer, n, back=False):
    """outer (başlangıç, bitiş) içinde inner'ın n. gerçekleşmesi (0'dan)."""
    for i, sp in enumerate(occurrences(inner, *outer, back)):
        if i == n:
            return anchored(*sp, inner.grain)


def closest(inner, target, n=0):
    """target'a en yakın n. inner gerçekleşmesi."""
    s0, e0 = target
    pad = timedelta(days=400)
    spans = sorted(occurrences(inner, s0 - pad, e0 + pad), key=lambda sp: abs(sp[0] - s0))
    if len(spans) > n:
        return anchored(*spans[n], inner.grain)


# ---------------------------------------------------------------- kesişim

def intersect(a, b):
    """İki TD'nin kesişimi; uyuşmazlarsa None. Aralıklar ve yönler noktasal TD'lerle dağıtılır
    ("yarın 10-12 arası" = yarın 10 - yarın 12)."""
    if a.interval or b.interval:
        if a.interval and b.interval:
            return None
        iv, other = (a, b) if a.interval else (b, a)
        x, y, closed = iv.interval
        x2, y2 = intersect(x, other), intersect(y, other)
        return replace(iv, interval=(x2, y2, closed)) if x2 and y2 else None
    # aynı zamanı iki kez söylemek ("5 ekim 5 ekim") bir birleşim değildir; kabul edilirse tekrar eden
    # metinde her alt dizi birbiriyle birleşir ve aday sayısı patlar
    if a.season or b.season or (a.direction and b.direction) or a == b:
        return None
    vals = {}
    for f in FIELDS:
        x, y = getattr(a, f), getattr(b, f)
        if x is not None and y is not None and x != y:
            if f == "hour" and (a.h12 or b.h12) and x % 12 == y % 12:
                vals[f] = y if a.h12 else x
                continue
            return None
        vals[f] = x if x is not None else y
    h12 = vals["hour"] is not None and (a.hour is None or a.h12) and (b.hour is None or b.h12)
    anchor = a.anchor or b.anchor
    if a.anchor and b.anchor:
        anchor = (max(a.anchor[0], b.anchor[0]), min(a.anchor[1], b.anchor[1]))
        if anchor[0] >= anchor[1]:
            return None
    if a.pod and b.pod:
        return None
    if a.tz is not None and b.tz is not None and a.tz != b.tz:
        return None
    if a.dates is not None and b.dates is not None:
        dates = tuple(sorted(set(a.dates) & set(b.dates)))
    else:
        dates = a.dates if a.dates is not None else b.dates
    pod = a.pod or b.pod
    grain = G.finer(a.grain, b.grain)
    if pod and vals["hour"] is not None:
        h = vals["hour"]
        hours = [h % 12, h % 12 + 12] if h12 and h <= 12 else [h]
        # 1 saat tolerans: "akşam beşte" = 17:00 (akşam 18-24 olsa da)
        fit = [x for x in hours if pod[0] - 1 <= x < pod[1] or pod[0] <= x + 24 < pod[1]]
        if not fit:
            return None
        vals["hour"], h12, pod = fit[0], False, None
    elif pod:
        grain = G.finer(grain, "hour")
    return TD(grain=grain, h12=h12, pod=pod, anchor=anchor, dates=dates, holiday=a.holiday or b.holiday,
              direction=a.direction or b.direction, tz=a.tz if a.tz is not None else b.tz, **vals)


# ---------------------------------------------------------------- çıktı

def _local_tz():
    return datetime.now().astimezone().tzinfo


def _fmt(dt, g, ctx):
    return {"value": dt.replace(tzinfo=ctx.tz).isoformat(timespec="milliseconds"), "grain": g,
            "formatted": dt.strftime(ctx.lang.formats.get(g, "%Y-%m-%d %H:%M"))}


def _in_frame(td, ctx):
    """Saat dilimi belirtilmişse (ör. "15:00 GMT"): ref o dilime çevrilir, sonuç geri çevrilir."""
    if td.tz is None:
        return ctx.ref, lambda dt: dt
    home = ctx.tz or _local_tz()
    there = timezone(timedelta(minutes=td.tz))
    ref = ctx.ref.replace(tzinfo=home).astimezone(there).replace(tzinfo=None)
    return ref, lambda dt: dt.replace(tzinfo=there).astimezone(home).replace(tzinfo=None)


def resolve(td, ctx):
    ref, back = _in_frame(td, ctx)
    if td.interval:
        a, b, closed = td.interval
        s1 = resolve_span(a, ref)
        s2 = s1 and resolve_span(b, s1[0])
        if not s2:
            return None
        end = s2[1] if closed else s2[0]
        if end < s1[0]:
            return None
        return {"type": "interval", "from": _fmt(back(s1[0]), a.grain, ctx), "to": _fmt(back(end), b.grain, ctx)}
    sp = resolve_span(td, ref)
    if not sp:
        return None
    s, e = back(sp[0]), back(sp[1])
    g = "hour" if td.pod and not td.anchor else td.grain
    if td.direction:
        return {"type": "interval", ("from" if td.direction == "after" else "to"): _fmt(s, g, ctx)}
    out = ({"type": "interval", "from": _fmt(s, g, ctx), "to": _fmt(e, g, ctx)} if spanlike(td)
           else {"type": "value", **_fmt(s, g, ctx)})
    if td.holiday:
        out["holiday"] = td.holiday
    return out
