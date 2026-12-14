"""Hesaplanan günler ve özel gün tanımları (holiday spec).

Bir özel gün şu biçimlerden biriyle tanımlanır:
  * (ay, gün)                  her yıl aynı gün
  * [date, ...]                belirli tarihler (ör. Diyanet'in açıkladığı bayram günleri)
  * fonksiyon(yıl) -> date | [date, ...] | None
"""
from datetime import date, datetime, timedelta
from functools import lru_cache

from .islamic_tables import EID_AL_ADHA, EID_AL_FITR, RAMADAN

YEARS_AROUND = 10   # fonksiyonla tanımlanan günler ref yılının ±10 yılı için hesaplanır


def fixed_spec(spec):
    """(ay, gün) ise onu döndürür, değilse None. Geçersiz gün ValueError."""
    if isinstance(spec, tuple) and len(spec) == 2 and all(isinstance(x, int) for x in spec):
        date(2000, *spec)
        return spec
    return None


def spec_dates(name, spec, ref_year):
    """Tarih listesi/fonksiyon spec'ini sıralı date tuple'ına çevirir."""
    if callable(spec):
        raw = []
        for y in range(ref_year - YEARS_AROUND, ref_year + YEARS_AROUND + 1):
            r = spec(y)
            raw.extend(() if r is None else r if isinstance(r, (list, tuple, set)) else (r,))
    else:
        try:
            raw = list(spec)
        except TypeError:
            raise TypeError("özel gün %r: (ay, gün), tarih listesi ya da yıl -> tarih fonksiyonu olmalı" % name) from None
    out = set()
    for d in raw:
        if isinstance(d, datetime):
            d = d.date()
        if not isinstance(d, date):
            raise TypeError("özel gün %r: tarih olmayan değer %r" % (name, d))
        out.add(d)
    return tuple(sorted(out))


# ---------------------------------------------------------------- takvim hesapları

def nth_weekday(year, month, weekday, n):
    """Ayın n. weekday'i (n=-1: son). weekday: 0 = pazartesi."""
    if n > 0:
        first = date(year, month, 1)
        return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))
    nxt = date(year + month // 12, month % 12 + 1, 1)
    last = nxt - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - weekday) % 7 + 7 * (-n - 1))


def easter(year):
    """Batı (Gregoryen) Paskalya'sı — anonim Gregoryen algoritması."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 19 * l) // 433
    month = (h + l - 7 * m + 90) // 25
    return date(year, month, (h + l - 7 * m + 33 * month + 19) % 32)


# ---- İslami takvim: Duckling tablosu (gözlemsel) varsa o, yoksa tablo-hesap (aritmetik) takvim.
_HIJRI_EPOCH = date(622, 7, 19).toordinal()   # 1 Muharrem 1 (Gregoryen proleptik)


def hijri_to_date(y, m, d):
    """Aritmetik (tabular) hicri takvim; gözlemsel tarihten ±1-2 gün sapabilir."""
    return date.fromordinal(_HIJRI_EPOCH - 1 + (y - 1) * 354 + (3 + 11 * y) // 30 + 29 * (m - 1) + m // 2 + d)


@lru_cache(maxsize=None)
def _by_year(table):
    out = {}
    for d in table:
        out.setdefault(d.year, []).append(d)
    return out


def _hijri(year, month, day, table):
    if table[0].year <= year <= table[-1].year:
        return list(_by_year(table).get(year, ()))
    h0 = int((year - 622) * 33 / 32)
    return [d for h in range(h0 - 1, h0 + 3) if (d := hijri_to_date(h, month, day)).year == year]


def eid_al_fitr(year):
    return _hijri(year, 10, 1, EID_AL_FITR)


def eid_al_adha(year):
    return _hijri(year, 12, 10, EID_AL_ADHA)


def ramadan_start(year):
    return _hijri(year, 9, 1, RAMADAN)


def shifted(fn, days):
    """fn(yıl) günlerini kaydırır (ör. arefe = bayramdan bir gün önce)."""
    return lambda y: [d + timedelta(days=days) for d in fn(y)]
