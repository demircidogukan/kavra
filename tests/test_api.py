"""Genel API: parse seçenekleri, özel günler, saat dilimi, harici dil kaydı."""
from datetime import date, datetime, timedelta, timezone

import pytest

from kavra import DIMENSIONS, Language, parse, register
from kavra.core.engine import Rule
from kavra.corpus import iso

REF = datetime(2013, 2, 12, 4, 30)


def test_sentence_mixed_dimensions():
    res = parse("Toplantı on on iki iki bin üçte saat 14:30'da, bütçe 10 bin lira.", "tr", REF)
    assert [(r["dim"], r["body"]) for r in res] == [("time", "on on iki iki bin üçte saat 14:30'da"),
                                                   ("amount-of-money", "10 bin lira")]
    assert res[0]["value"]["formatted"] == "10.12.2003 14:30"


def test_sentence_english():
    res = parse("Meet me tomorrow at 5pm, budget is $200 and bring alice@example.com", "en", REF)
    assert [r["dim"] for r in res] == ["time", "amount-of-money", "email"]


def test_offsets_point_into_original_text():
    text = "İSTANBUL'da YARIN"
    r = parse(text, "tr", REF)[0]
    assert text[r["start"]:r["end"]] == r["body"] == "YARIN"


def test_dims_filter_and_validation():
    assert {r["dim"] for r in parse("yarın 5 km", "tr", REF, ["distance"])} == {"distance"}
    with pytest.raises(ValueError):
        parse("x", "tr", REF, ["zaman"])
    assert "time" in DIMENSIONS


def test_latent_flag():
    assert parse("akşam", "tr", REF) == []
    r = parse("akşam", "tr", REF, latent=True)
    assert r and r[0]["latent"]


def test_custom_holidays():
    hol = {
        "doğum günüm": (5, 14),
        "şirket kuruluşu": [date(2012, 9, 1), date(2013, 9, 2)],
        "kurban bayramı": [date(2012, 10, 26), date(2013, 10, 16)],     # yerleşik kuralı ezer
        "maaş günü": lambda y: [date(y, m, 15) for m in range(1, 13)],
    }

    def v(t):
        r = parse(t, "tr", REF, ["time"], holidays=hol)
        assert r and r[0]["body"] == t, (t, r)
        return r[0]["value"]

    assert v("doğum günümde")["value"] == iso(2013, 5, 14)
    assert v("şirket kuruluşu")["value"] == iso(2013, 9, 2)
    assert v("kurban bayramında")["value"] == iso(2013, 10, 16)
    assert v("geçen kurban bayramı")["value"] == iso(2012, 10, 26)
    assert v("maaş günü")["value"] == iso(2013, 2, 15)
    assert v("doğum günüm saat 10")["value"] == iso(2013, 5, 14, 10)
    with pytest.raises(TypeError):
        parse("x", "tr", REF, holidays={"x": ["yarın"]})


def test_aware_reference_keeps_timezone():
    ref = REF.replace(tzinfo=timezone(timedelta(hours=3)))
    v = parse("yarın saat 10", "tr", ref)[0]["value"]
    assert v["value"] == "2013-02-13T10:00:00.000+03:00"


def test_stated_timezone_converts():
    ref = REF.replace(tzinfo=timezone(timedelta(hours=3)))
    v = parse("saat 15:00 GMT", "tr", ref)[0]["value"]
    assert v["value"] == "2013-02-12T18:00:00.000+03:00"


def test_register_external_language():
    """Paket dışından yeni bir dil: yalnız kural ve veri."""
    from kavra.dimensions.numeral import num
    from kavra.dimensions.time import build as B

    words = {"uno": 1, "dos": 2, "tres": 3}
    toy = Language(
        code="es-toy", name="Toy Spanish",
        rules=(Rule("número", ["(%s)" % "|".join(words)], lambda c, m: num(words[m.group(1)])),
               *B.instant_rules([("day", 0, r"hoy"), ("day", 1, r"mañana")])),
        holidays=(("Navidad", None, (12, 25)),),
    )
    register(toy)
    res = parse("mañana dos 3 navidad", "es-toy", REF)
    assert [(r["dim"], r["value"].get("value")) for r in res] == [
        ("time", iso(2013, 2, 13)), ("numeral", 2), ("numeral", 3), ("time", iso(2013, 12, 25))]


def test_cli(capsys):
    import runpy
    import sys
    argv = sys.argv
    sys.argv = ["kavra", "yarın", "--ref", "2013-02-12T04:30"]
    try:
        runpy.run_module("kavra", run_name="__main__")
    finally:
        sys.argv = argv
    assert "2013-02-13" in capsys.readouterr().out
