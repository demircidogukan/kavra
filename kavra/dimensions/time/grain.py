"""Zaman birimleri (grain): sıralama, kesme ve ekleme."""
import calendar
from datetime import timedelta

GRAINS = ("second", "minute", "hour", "day", "week", "month", "quarter", "year")
SECONDS = {"second": 1, "minute": 60, "hour": 3600, "day": 86400, "week": 604800,
           "month": 2592000, "quarter": 7776000, "year": 31536000}
MONTHS = {"month": 1, "quarter": 3, "year": 12}
# "3 gün sonra" -> saat hassasiyetinde (Duckling: inDuration bir alt birime yuvarlar)
FINER = {"second": "second", "minute": "second", "hour": "minute", "day": "hour", "week": "day",
         "month": "day", "quarter": "month", "year": "month"}


def index(g):
    return GRAINS.index(g)


def finer(a, b):
    return a if index(a) <= index(b) else b


def trunc(dt, g):
    if g == "second":
        return dt.replace(microsecond=0)
    if g == "minute":
        return dt.replace(second=0, microsecond=0)
    if g == "hour":
        return dt.replace(minute=0, second=0, microsecond=0)
    d = dt.replace(hour=0, minute=0, second=0, microsecond=0)
    if g == "week":
        return d - timedelta(days=d.weekday())
    if g == "month":
        return d.replace(day=1)
    if g == "quarter":
        return d.replace(day=1, month=(d.month - 1) // 3 * 3 + 1)
    if g == "year":
        return d.replace(day=1, month=1)
    return d


def add(dt, g, n):
    """dt'ye n adet g ekler; ay/çeyrek/yıl eklerken ayın son gününe kırpar (31 Ocak + 1 ay = 28 Şubat)."""
    if g in MONTHS:
        y, m = divmod(dt.month - 1 + n * MONTHS[g], 12)
        y, m = dt.year + y, m + 1
        return dt.replace(year=y, month=m, day=min(dt.day, calendar.monthrange(y, m)[1]))
    return dt + timedelta(seconds=SECONDS[g] * n)
