"""Türkçe zaman kuralları (Duckling Time/TR + TimeGrain/TR portu ve genişletmeleri)."""
from dataclasses import replace
from datetime import datetime

from ...core.engine import Pred, Rule
from ...dimensions import numeral as N
from ...dimensions.duration import Dur, is_dur, is_grain
from ...dimensions.numeral import int_between, is_num, is_ord
from ...dimensions.time import build as B
from ...dimensions.time import grain as G
from ...dimensions.time.build import T, cycle, form, is_dow, is_month, is_pod, is_time, is_tod, not_latent, tod, tp
from ...dimensions.time.computed import eid_al_adha, eid_al_fitr, nth_weekday, ramadan_start, shifted
from ...dimensions.time.data import TD, intersect, pin, spanlike

# ---------------------------------------------------------------- veri
SUF_DAY = r"(?:'?(?:s?[ıiuü](?:n(?:[dt][ae]n?|[ae]))?|n?[dt][ae]n?|y?[ae]))?"     # salısı, cumaya, pazardan
SUF_MONTH = r"(?:'?(?:[ıiuü]n(?:[dt][ae]n?)?|n[ıiuü]n|[dt][ae]n?|y?[ae]))?"     # martın, aralığın, ekimde
SUF_NAME = r"(?:'?(?:n?[ıiuü](?:n?[dt][ae]n?|n[ae])?|n?[dt][ae]n?|y?n?[ae]))?"   # bayramında, günümde
SUF_TIME = r"'?[dt][ae]n?"                                                         # 15:00'te, saat 5'ten

GRAINS = [("second", r"sa?n(?:iye)?(?:nin)?"), ("minute", r"da?k(?:ika)?(?:nın)?"), ("hour", r"sa(?:at)?(?:in)?"),
          ("day", r"gün(?:ün|ü)?"), ("week", r"hafta(?:nın|sı)?"), ("month", r"ay(?:ın|ı)?"),
          ("quarter", r"çeyrek yıl(?:ın)?"), ("year", r"(?:yıl|sene)(?:ın|nin|ı|i)?")]
GRAINS_DATIVE = {"saniyeye": "second", "dakikaya": "minute", "saate": "hour", "güne": "day", "haftaya": "week",
                 "aya": "month", "yıla": "year", "seneye": "year"}
INSTANTS = [
    ("second", 0, r"ş?imdi|şu ?an"),
    ("day", 0, r"bugün(?:kü|den|e|ün)?"),
    ("day", 1, r"yarın(?:ki|dan|a)?"),
    ("day", -1, r"dün(?:kü|den|e)?"),
    ("day", 2, r"yarından sonraki(?: gün)?|öbür gün"),
    ("day", -2, r"(?:dün değil evvelsi|dünden önceki|öbürsü|öbürki)(?: gün)?|evvelsi gün"),
    ("week", 1, r"haftaya"),
]
DAYS = [r"pazartesi|pzts?", r"salı?", r"çar(?:şamba)?", r"per(?:şembe)?", r"cuma?", r"cumartesi|cmt", r"paz(?:ar)?"]
# "ara" kısaltması bilerek yok: çok sık geçen bir kelime.
MONTHS = [r"ocak|ocağ", r"şub(?:at)?", r"mart?", r"nis(?:an)?", r"may(?:ıs)?", r"haz(?:iran)?", r"tem(?:muz)?",
          r"ağu(?:stos)?", r"eyl(?:ül)?", r"ekim?", r"kas(?:ım)?", r"aralık|aralığ"]
# Mevsimler tek başına latent ("yaz" fiil de olabilir); "bu yaz", "geçen kış" normal sonuç verir.
SEASONS = [(r"yaz(?:ın|a|dan)?", (6, 21, 9, 23)), (r"sonbahar(?:ın|a|dan)?", (9, 23, 12, 21)),
           (r"kış(?:ın|a|tan)?", (12, 21, 3, 20)), (r"ilkbahar(?:ın|a|dan)?", (3, 20, 6, 21))]
PARTS_OF_DAY = [
    (r"sabah(?:ı|a|tan|leyin)?", (0, 12), True), (r"öğlen?", (12, 14), True),
    (r"öğlen? (?:yemeği|arası)", (12, 14), True), (r"öğleden sonra", (12, 19), True),
    (r"akşam(?:ı|a|dan|leyin)?", (18, 24), True), (r"gece(?:si|leyin)?", (18, 24), True),
    (r"gece(?:ye|den)?", (0, 4), True), (r"sabah erken|sabahın erken saatleri(?:nde)?|erken saatte", (0, 9), True),
    (r"gece geç(?: saatte)?|geç saatte", (21, 24), True),
]
HOLIDAYS = [
    ("Yılbaşı", r"yılbaşı(?:ndan|na|nda)?|yılbaşı tatili(?:nden|ne)?", (1, 1)),
    ("Sevgililer Günü", None, (2, 14)),
    ("Ulusal Egemenlik ve Çocuk Bayramı", r"(?:ulusal egemenlik ve )?çocuk bayramı" + SUF_NAME, (4, 23)),
    ("Emek ve Dayanışma Günü", r"emek ve dayanışma günü" + SUF_NAME + r"|işçi bayramı" + SUF_NAME, (5, 1)),
    ("Atatürk’ü Anma, Gençlik ve Spor Bayramı", r"(?:gençlik ve spor|spor|gençlik) bayramı" + SUF_NAME, (5, 19)),
    ("Demokrasi ve Milli Birlik Günü", r"demokrasi ve mil+[iî] birlik günü" + SUF_NAME, (7, 15)),
    ("Zafer Bayramı", None, (8, 30)),
    ("Cumhuriyet Bayramı", None, (10, 29)),
    ("Atatürk'ü Anma Günü", r"atatürk'?ü anma günü" + SUF_NAME, (11, 10)),
    ("Öğretmenler Günü", None, (11, 24)),
    ("Anneler Günü", None, lambda y: nth_weekday(y, 5, 6, 2)),
    ("Babalar Günü", None, lambda y: nth_weekday(y, 6, 6, 3)),
    ("Ramazan Bayramı", r"ramazan bayramı" + SUF_NAME + r"|şeker bayramı" + SUF_NAME, eid_al_fitr),
    ("Kurban Bayramı", None, eid_al_adha),
    ("Ramazan Bayramı Arifesi", r"ramazan bayramı ar[eiı]fe(?:si)?" + SUF_NAME, shifted(eid_al_fitr, -1)),
    ("Kurban Bayramı Arifesi", r"kurban bayramı ar[eiı]fe(?:si)?" + SUF_NAME, shifted(eid_al_adha, -1)),
]
# dönem parçaları: (regex, {dönem grain'i: (birim, başlangıç, bitiş)}) — bitiş -1: dönemin sonu
PARTS = [
    (r"baş(?:ı|ında|ları|larında|ına|ından)", {"month": ("day", 1, 10), "year": ("month", 1, 3), "week": ("day", 1, 3)}),
    (r"orta(?:ları|larında|sında)", {"month": ("day", 11, 20), "year": ("month", 4, 8), "week": ("day", 3, 4)}),
    (r"son(?:u|unda|ları|larında|una|undan)", {"month": ("day", 21, -1), "year": ("month", 9, -1), "week": ("day", 5, -1)}),
    (r"ilk yarı(?:sı|sında)", {"month": ("day", 1, 15), "year": ("month", 1, 6)}),
    (r"(?:ikinci|son) yarı(?:sı|sında)", {"month": ("day", 16, -1), "year": ("month", 7, -1)}),
]

# ---------------------------------------------------------------- yardımcılar
dom_int = int_between(1, 31)
dom_bare = int_between(1, 31, suffix_ok=False)
nv = lambda n: n.value.value  # noqa: E731
_ACC = ("ı", "i", "u", "ü", "yı", "yi", "yu", "yü")
_DAT = ("a", "e", "ya", "ye")
minutes = is_num(lambda v: v.suffix is None and (v.value == .25 or v.is_int and 1 <= v.value <= 59))
period = tp(lambda td: td.grain in ("month", "year", "week") and not td.interval and not td.direction)


def _minutes(n):
    return 15 if nv(n) == .25 else int(nv(n))


def _part_rules():
    rules = []
    for rx, table in PARTS:
        def prod(c, t, _, table=table):
            g = t.value.grain if t.value.grain in table else None
            return g and T(B.part_of(t.value, c.ref, *table[g]))
        rules.append(Rule("part of <period>", [period, rx], prod))
        for word, g in ((r"ay(?:ın)?", "month"), (r"yıl(?:ın)?|sene(?:nin)?", "year"), (r"hafta(?:nın)?", "week")):
            if g in table:
                rules.append(Rule("part of this " + g, [word, rx],
                                  (lambda g, t: lambda c, *_: T(B.part_of(cycle(c.ref, g, 0), c.ref, *t)))(g, table[g])))
    return rules


def _ramadan(c, m):
    starts = [d for y in range(c.ref.year - 10, c.ref.year + 11) for d in ramadan_start(y)]
    ends = [d for y in range(c.ref.year - 10, c.ref.year + 11) for d in eid_al_fitr(y)]
    return T(TD(grain="day", interval=(TD(dates=tuple(starts)), TD(dates=tuple(ends)), False)))


# ---------------------------------------------------------------- kurallar
rules = (
    B.grain_rules(GRAINS) + B.instant_rules(INSTANTS) + B.dow_rules(DAYS, SUF_DAY) + B.month_rules(MONTHS, SUF_MONTH)
    + B.season_rules(SEASONS, latent=True) + B.pod_rules(PARTS_OF_DAY)
    + [
        Rule("ramazan (ayı)", [r"ramazan(?: ayı)?" + SUF_NAME], _ramadan),
        # ---- sayısal tarihler (saat biçimlerinden önce: "10.12" eşitlikte tarih kazansın)
        Rule("dd.mm.yyyy", [r"(3[01]|[12]\d|0?[1-9])[./-](1[0-2]|0?[1-9])[./-](\d{4}|\d{2})"],
             lambda c, m: T(B.date_td(B.year2(int(m.group(3)), c.ref), int(m.group(2)), int(m.group(1))))),
        Rule("dd.mm", [r"(3[01]|[12]\d|0?[1-9])[./](1[0-2]|0?[1-9])\.?"],
             lambda c, m: T(TD(month=int(m.group(2)), day=int(m.group(1)), form="ddmm"))
             if datetime(2000, int(m.group(2)), int(m.group(1))) else None),
        Rule("mm.yyyy", [r"(1[0-2]|0?[1-9])[./](\d{4})"],
             lambda c, m: T(TD(year=int(m.group(2)), month=int(m.group(1)), grain="month"))),
        # ---- saat
        Rule("hh.mm", [r"((?:[01]?\d)|(?:2[0-3]))\.([0-5]\d)"], lambda c, m: tod(int(m.group(1)), int(m.group(2)), h12=False)),
        Rule("hhmm (military)", [r"((?:[01]?\d)|(?:2[0-3]))([0-5]\d)"],
             lambda c, m: tod(int(m.group(1)), int(m.group(2)), h12=False, latent=True)),
        Rule("time-of-day (latent)", [int_between(0, 23)], lambda c, n: tod(int(nv(n)), latent=True)),
        Rule("at <time-of-day>", [r"saat", is_tod], lambda c, _, t: T(t.value)),
        Rule("at <time-of-day> + case suffix", [r"saat", is_tod, SUF_TIME], lambda c, _, t, __: T(t.value)),
        Rule("<time-of-day> + case suffix", [B.not_latent_tod, SUF_TIME], lambda c, t, _: T(t.value)),
        Rule("<hour-of-day> <integer> (as relative minutes)",
             [Pred("time", lambda n: not n.latent and n.value.form == "tod" and n.value.minute is None), int_between(1, 59)],
             lambda c, t, n: T(replace(t.value, minute=int(nv(n)), grain="minute"))),
        Rule("saat <n> buçuk", [r"saat", is_num(lambda v: v.value % 1 == .5 and 0 < v.value < 24)],
             lambda c, _, n: tod(int(nv(n)), 30)),
        Rule("<hour> <minutes> geçe", [is_num(lambda v: v.is_int and 0 <= v.value <= 23 and v.suffix in _ACC), minutes,
                                       r"geçe(?:[ny]?[dt]?[ae])?"],
             lambda c, h, mn, _: tod(int(nv(h)), _minutes(mn))),
        Rule("<hour> <minutes> var", [is_num(lambda v: v.is_int and 1 <= v.value <= 24 and v.suffix in _DAT), minutes,
                                      r"var(?:[dt]a)?"],
             lambda c, h, mn, _: tod((int(nv(h)) - 1) % 24, 60 - _minutes(mn), h12=int(nv(h)) <= 13)),
        Rule("noon", [r"öğle(?:n|den|ye)?"], lambda c, m: tod(12, h12=False)),
        Rule("midnight", [r"gece yarısı(?:nda)?|gün sonu|gün bitimi"], lambda c, m: tod(0, h12=False)),
        # ---- günler, aylar, yıllar
        Rule("spoken <day> <month> <year>", [dom_bare, int_between(1, 12, suffix_ok=False),
                                             is_num(lambda v: v.is_int and (1000 <= v.value <= 2100 or 10 <= v.value <= 99))],
             lambda c, d, m, y: T(B.date_td(B.year2(int(nv(y)), c.ref), int(nv(m)), int(nv(d)), "spoken"))),
        Rule("year", [int_between(1000, 2100)], lambda c, n: T(B.year_td(int(nv(n))))),
        Rule("year (latent)", [is_num(lambda v: v.is_int and (25 <= v.value <= 999 or 2101 <= v.value <= 10000))],
             lambda c, n: T(B.year_td(int(nv(n))), True)),
        Rule("<year> yılı", [form("year"), r"yıl(?:ı(?:n(?:da|dan|a|ın)?)?|ında)"], lambda c, t, _: T(t.value)),
        Rule("<day-of-month> (non ordinal) <named-month>", [dom_bare, is_month], lambda c, n, t: T(B.with_day(t.value, int(nv(n))))),
        Rule("<day-of-month> (ordinal) <named-month>", [is_ord(1, 31), is_month], lambda c, o, t: T(B.with_day(t.value, nv(o)))),
        Rule("<named-month> <day-of-month>", [is_month, dom_int], lambda c, t, n: T(B.with_day(t.value, int(nv(n))))),
        Rule("ayın <day-of-month>", [r"ayın", dom_int | is_ord(1, 31)],
             lambda c, _, n: T(replace(cycle(c.ref, "month", 0), day=int(nv(n)), grain="day"))),
        Rule("<day-of-month> (ordinal)", [is_ord(1, 31)], lambda c, o: T(TD(day=nv(o)), True)),
        Rule("<day-of-month> (suffixed)", [is_num(lambda v: v.is_int and 1 <= v.value <= 31 and v.suffix)],
             lambda c, n: T(TD(day=int(nv(n))), True)),
        Rule("the ides of <named-month>", [is_month, r"ortası(?:nda)?"],
             lambda c, t, _: T(replace(t.value, day=15 if t.value.month in (3, 5, 7, 10) else 13, grain="day", okthisnext=False))),
        Rule("week-end", [r"hafta ?sonu(?:nda|na|ndan)?"], lambda c, m: T(B.weekend_td())),
        Rule("(this) whole week", [r"(?:bu )?hafta boyunca"], lambda c, m: T(cycle(c.ref, "week", 0, 1))),
        Rule("rest of the week", [r"haftanın geri kalanı(?:nda)?"],
             lambda c, m: T(B.span_between(cycle(c.ref, "day", 0), cycle(c.ref, "week", 1)))),
    ]
    + _part_rules()
    + [
        # ---- döngüler
        Rule("this <cycle>", [r"bu", is_grain], lambda c, _, g: T(cycle(c.ref, g.value, 0))),
        Rule("next <cycle>", [r"(?:bir )?sonraki|önümüzdeki|gelecek", is_grain], lambda c, _, g: T(cycle(c.ref, g.value, 1))),
        Rule("last <cycle>", [r"son|geçen|geçtiğimiz|(?:bir )?önceki", is_grain], lambda c, _, g: T(cycle(c.ref, g.value, -1))),
        Rule("last n <cycle>", [r"son|geçen|geçtiğimiz|önceki", int_between(1, 9999), is_grain],
             lambda c, _, n, g: T(cycle(c.ref, g.value, -int(nv(n)), int(nv(n))))),
        Rule("next n <cycle>", [r"önümüzdeki|sonraki|gelecek", int_between(1, 9999), is_grain],
             lambda c, _, n, g: T(cycle(c.ref, g.value, 1, int(nv(n))))),
        Rule("<ordinal> quarter", [is_ord(1, 4), B.grain_is("quarter")],
             lambda c, o, _: T(cycle(G.trunc(c.ref, "year"), "quarter", nv(o) - 1))),
        Rule("<time> <ordinal> <cycle>", [is_time, is_ord(), is_grain], lambda c, t, o, g: T(B.cycle_of(t.value, g.value, nv(o) - 1, c.ref))),
        Rule("<time> son <cycle>", [is_time, r"son", is_grain], lambda c, t, _, g: T(B.cycle_of(t.value, g.value, -1, c.ref))),
        # ---- bu / gelecek / geçen / öbür <zaman>
        Rule("this <time>", [r"bu", B.ok_this_next], lambda c, _, t: T(t.value)),
        Rule("next <time>", [r"önümüzdeki|gelecek|(?:bir )?sonraki", B.ok_this_next], lambda c, _, t: T(pin(t.value, c.ref, "next"))),
        Rule("last <time>", [r"geçen|(?:bir )?önceki|geçtiğimiz|son", B.ok_this_next], lambda c, _, t: T(pin(t.value, c.ref, "past"))),
        Rule("<time> after next", [r"öbür(?:kü)?", B.ok_this_next], lambda c, _, t: T(pin(t.value, c.ref, "next", 1))),
        Rule("<n> <time> ago", [int_between(1, 99), B.ok_this_next, r"önce"],
             lambda c, n, t, _: T(pin(t.value, c.ref, "past", int(nv(n)) - 1))),
        Rule("<n> <time> later", [int_between(1, 99), B.ok_this_next, r"sonra"],
             lambda c, n, t, _: T(pin(t.value, c.ref, "next", int(nv(n)) - 1))),
        Rule("this <part-of-day>", [r"bu", is_pod], lambda c, _, t: T(intersect(cycle(c.ref, "day", 0), t.value))),
        Rule("nth <time> of <time>", [is_time, is_ord(), is_time], lambda c, a, o, b: T(B.nth_of(a.value, b.value, nv(o) - 1, c.ref))),
        Rule("last <day-of-week> of <time>", [is_time, r"son", is_dow], lambda c, a, _, b: T(B.nth_of(a.value, b.value, 0, c.ref, back=True))),
        Rule("closest <day> to <time>", [not_latent, r"en yakın", tp(lambda td: td.okthisnext and td.grain == "day")],
             lambda c, a, _, b: T(B.closest_to(b.value, a.value, c.ref))),
        # ---- kesişimler
        Rule("intersect", [not_latent, not_latent], lambda c, a, b: T(intersect(a.value, b.value))),
        Rule("intersect by ','", [not_latent, r",", not_latent], lambda c, a, _, b: T(intersect(a.value, b.value))),
        Rule("absorption of , after named day", [is_dow, r","], lambda c, t, _: T(t.value)),
        Rule("<time> <part-of-day>", [B.tod_or_not_latent, is_pod], lambda c, a, b: T(intersect(a.value, b.value))),
        Rule("<part-of-day> of <time>", [is_pod, B.tod_or_not_latent], lambda c, a, b: T(intersect(a.value, b.value))),
        # ---- süreye göre
        Rule("in <duration>", [is_dur, r"içinde|içerisinde|zarfında"], lambda c, d, _: T(B.in_duration(c.ref, d.value))),
        Rule("<duration> hence", [is_dur, r"sonra"], lambda c, d, _: T(B.in_duration(c.ref, d.value))),
        Rule("<duration> from now", [r"(?:bugünden |şu andan )?sonra(?:ki)?", is_dur], lambda c, _, d: T(B.in_duration(c.ref, d.value))),
        Rule("<duration> ago", [is_dur, r"önce"], lambda c, d, _: T(B.in_duration(c.ref, d.value, -1))),
        Rule("in <number> <unit> (dative)", [N.positive, "(%s)" % "|".join(GRAINS_DATIVE)],
             lambda c, n, m: T(B.in_duration(c.ref, Dur(int(nv(n)), GRAINS_DATIVE[m.group(1)])))),
        Rule("<duration> after <time>", [is_time, r"sonra(?:ki)?", is_dur], lambda c, t, _, d: T(B.after_time(t.value, d.value, c.ref))),
        Rule("<duration> after <time>", [is_time, is_dur, r"sonra"], lambda c, t, d, _: T(B.after_time(t.value, d.value, c.ref))),
        Rule("<duration> before <time>", [is_time, r"önceki", is_dur], lambda c, t, _, d: T(B.after_time(t.value, d.value, c.ref, -1))),
        Rule("<duration> before <time>", [is_time, is_dur, r"önce"], lambda c, t, d, _: T(B.after_time(t.value, d.value, c.ref, -1))),
        Rule("for <duration> from <time>", [is_time, r"itibaren", is_dur, r"boyunca|süresince"],
             lambda c, t, _, d, __: T(B.for_duration(t.value, d.value, c.ref))),
        Rule("<time> for <duration>", [not_latent, is_dur, r"boyunca|süresince"],
             lambda c, t, d, _: T(B.for_duration(t.value, d.value, c.ref))),
        # ---- aralıklar ve yönler
        Rule("<datetime> - <datetime> (interval)", [not_latent, r"-", not_latent],
             lambda c, a, _, b: T(B.interval(replace(a.value, year=b.value.year)
                                             if a.value.form in ("ddmm", "monthday") and a.value.year is None else a.value, b.value))),
        Rule("<interval> arası", [tp(lambda td: td.interval is not None), r"arası(?:nda)?"], lambda c, t, _: T(t.value)),
        Rule("<time-of-day> - <time-of-day> (interval)", [is_tod, r"-|/", is_tod], lambda c, a, _, b: T(B.interval(a.value, b.value))),
        Rule("<day> - <day> <month> (interval)", [dom_bare, r"-|ile", form("monthday")],
             lambda c, n, _, b: T(B.interval(B.with_day(b.value, int(nv(n))), b.value))),
        Rule("between <time> and <time> (interval)", [B.tod_or_not_latent, r"ile", B.tod_or_not_latent, r"arası(?:nda)?"],
             lambda c, a, _, b, __: T(B.interval(a.value, b.value))),
        Rule("<time>'den <time>'e kadar", [not_latent, not_latent, r"kadar"], lambda c, a, b, _: T(B.interval(a.value, b.value))),
        # "<dönem> kadar" belirsiz (başına mı sonuna mı?); dönemler "sonuna kadar" ile
        Rule("by <time>", [tp(lambda td: td.interval is None and not spanlike(td)), r"kadar"],
             lambda c, t, _: T(B.interval(cycle(c.ref, "second", 0), t.value, False))),
        Rule("by the end of the <cycle>", [is_grain, r"sonuna kadar"],
             lambda c, g, _: T(B.interval(cycle(c.ref, "second", 0), cycle(c.ref, g.value, 0), True))),
        Rule("by the end of <time>", [B.ok_this_next, r"sonuna kadar"],
             lambda c, t, _: T(B.interval(cycle(c.ref, "second", 0), t.value, True))),
        Rule("from|since <time>", [not_latent, r"itibaren|beri"], lambda c, t, _: T(replace(t.value, direction="after"))),
        Rule("after <time-of-day>", [B.not_latent_tod, r"sonra"], lambda c, t, _: T(replace(t.value, direction="after"))),
        Rule("before <time-of-day>", [B.not_latent_tod, r"önce"], lambda c, t, _: T(replace(t.value, direction="before"))),
        Rule("after <time-of-day> (next)", [r"sonraki|önümüzdeki", is_tod], lambda c, _, t: T(replace(t.value, direction="after"))),
        Rule("as soon as possible", [r"en kısa (?:sürede|zamanda)|bir an önce|derhal|hemen"],
             lambda c, m: T(replace(cycle(c.ref, "second", 0), direction="after"))),
        Rule("about|exactly <time>", [B.finer_than_day | form("dow", "monthday", "date", "ddmm"), r"gibi|civarı(?:nda)?"],
             lambda c, t, _: T(t.value)),
        Rule("about|exactly <time>", [r"yaklaşık|tam(?: olarak)?", B.finer_than_day], lambda c, _, t: T(t.value)),
    ]
)
