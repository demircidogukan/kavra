"""Takvim hesapları ve zaman cebiri."""
from datetime import date, datetime

import pytest

from kavra.dimensions.time import computed as C
from kavra.dimensions.time import islamic_tables
from kavra.dimensions.time.build import cycle, dow_td, month_td, tod
from kavra.dimensions.time.data import TD, intersect, resolve_span

REF = datetime(2013, 2, 12, 4, 30)


@pytest.mark.parametrize("y,expected", [(2013, date(2013, 3, 31)), (2019, date(2019, 4, 21)), (2024, date(2024, 3, 31)),
                                        (2000, date(2000, 4, 23))])
def test_easter(y, expected):
    assert C.easter(y) == expected


def test_nth_weekday():
    assert C.nth_weekday(2013, 11, 3, 4) == date(2013, 11, 28)     # 4. perşembe
    assert C.nth_weekday(2013, 5, 0, -1) == date(2013, 5, 27)      # son pazartesi


def test_islamic_tables_win_over_algorithm():
    assert C.eid_al_adha(2026) == [date(2026, 5, 27)]
    assert date(2013, 8, 8) in C.eid_al_fitr(2013)


def test_hijri_algorithm_is_close_to_observed():
    # tablo dışı yıllar için algoritma kullanılır; gözlenen tarihlerden en fazla 2 gün sapmalı
    for d in islamic_tables.EID_AL_FITR[::10]:
        h0 = int((d.year - 622) * 33 / 32)
        assert min(abs((C.hijri_to_date(h, 10, 1) - d).days) for h in range(h0 - 1, h0 + 3)) <= 2


def test_bad_holiday_spec():
    with pytest.raises(TypeError):
        C.spec_dates("x", ["yarın"], 2013)


def test_resolve_modes():
    tue = dow_td(1)                                  # ref salı 04:30; bugünün başı geçti
    assert resolve_span(tue, REF)[0] == datetime(2013, 2, 19)
    assert resolve_span(tue, REF, "next")[0] == datetime(2013, 2, 19)
    assert resolve_span(dow_td(2), REF)[0] == datetime(2013, 2, 13)
    assert resolve_span(tue, REF, "past")[0] == datetime(2013, 2, 5)


def test_intersect_month_and_day():
    td = intersect(month_td(3), TD(day=3))
    assert resolve_span(td, REF)[0] == datetime(2013, 3, 3)


def test_intersect_contradiction_is_none_or_empty():
    td = intersect(month_td(2), TD(day=30))
    assert td is None or resolve_span(td, REF) is None


def test_intersect_day_and_time():
    td = intersect(cycle(REF, "day", 1), tod(17, h12=False).value)
    assert resolve_span(td, REF)[0] == datetime(2013, 2, 13, 17)
