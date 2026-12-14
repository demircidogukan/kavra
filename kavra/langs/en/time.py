"""English time rules (Duckling Time/EN + TimeGrain/EN, US conventions: mm/dd, 12-hour clock)."""
from dataclasses import replace

from ...core.engine import Pred, Rule
from ...dimensions.duration import Dur, is_dur, is_grain
from ...dimensions.numeral import int_between, is_num, is_ord
from ...dimensions.time import build as B
from ...dimensions.time import grain as G
from ...dimensions.time.build import T, cycle, form, is_dow, is_month, is_pod, is_time, is_tod, not_latent, tod, tp
from ...dimensions.time.computed import easter, eid_al_adha, eid_al_fitr, nth_weekday, shifted
from ...dimensions.time.data import TD, intersect, pin, spanlike

GRAINS = [("second", r"sec(?:ond)?s?"), ("minute", r"min(?:ute)?s?"), ("hour", r"h(?:ou)?rs?|h"),
          ("day", r"days?"), ("week", r"weeks?|wks?"), ("month", r"months?|mos?"),
          ("quarter", r"(?:quarter|qtr)s?"), ("year", r"y(?:ea)?rs?")]
INSTANTS = [
    ("second", 0, r"(?:right |just )?now|immediately"),
    ("day", 0, r"today|tonite"),
    ("day", 1, r"tomorrow|tmrw?"),
    ("day", -1, r"yesterday"),
    ("day", 2, r"(?:the )?day after tomorrow"),
    ("day", -2, r"(?:the )?day before yesterday"),
]
DAYS = [r"mondays?|mon\.?", r"tuesdays?|tues?\.?", r"wed?nesdays?|wed\.?", r"thursdays?|thu(?:rs?)?\.?",
        r"fridays?|fri\.?", r"saturdays?|sat\.?", r"sundays?|sun\.?"]
MONTHS = [r"january|jan\.?", r"february|feb\.?", r"march|mar\.?", r"april|apr\.?", r"may", r"june|jun\.?",
          r"july|jul\.?", r"august|aug\.?", r"september|sept?\.?", r"october|oct\.?", r"november|nov\.?",
          r"december|dec\.?"]
SEASONS = [(r"summer", (6, 21, 9, 23)), (r"fall|autumn", (9, 23, 12, 21)), (r"winter", (12, 21, 3, 20)),
           (r"spring", (3, 20, 6, 21))]
PARTS_OF_DAY = [(r"mornings?", (0, 12), True), (r"afternoons?", (12, 19), True), (r"evenings?", (18, 24), True),
                (r"nights?", (18, 24), True), (r"lunch(?:time)?", (12, 14), True),
                (r"early (?:(?:in|hours of) the )?morning", (0, 9), True)]
HOLIDAYS = [
    ("New Year's Day", r"new year'?s?(?: day)?", (1, 1)),
    ("New Year's Eve", r"new year'?s? eve", (12, 31)),
    ("Valentine's Day", r"valentine'?s?(?: day)?", (2, 14)),
    ("Independence Day", r"independence day|(?:the )?4th of july|fourth of july", (7, 4)),
    ("Halloween", r"hall?owe?en", (10, 31)),
    ("Christmas Eve", r"christmas eve|xmas eve", (12, 24)),
    ("Christmas", r"(?:christmas|xmas)(?: day)?", (12, 25)),
    ("Easter Sunday", r"easter(?: sunday)?", easter),
    ("Good Friday", None, shifted(lambda y: [easter(y)], -2)),
    ("Mother's Day", r"mother'?s day", lambda y: nth_weekday(y, 5, 6, 2)),
    ("Father's Day", r"father'?s day", lambda y: nth_weekday(y, 6, 6, 3)),
    ("Martin Luther King's Day", r"(?:martin luther king'?s?|mlk)(?: jr\.?)? day", lambda y: nth_weekday(y, 1, 0, 3)),
    ("Memorial Day", None, lambda y: nth_weekday(y, 5, 0, -1)),
    ("Labor Day", r"labou?r day", lambda y: nth_weekday(y, 9, 0, 1)),
    ("Thanksgiving Day", r"thanks?giving(?: day)?", lambda y: nth_weekday(y, 11, 3, 4)),
    ("Black Friday", None, shifted(lambda y: [nth_weekday(y, 11, 3, 4)], 1)),
    ("Eid al-Fitr", r"eid al[- ]fitr|eid ul[- ]fitr", eid_al_fitr),
    ("Eid al-Adha", r"eid al[- ]adha|eid ul[- ]adha", eid_al_adha),
]
PARTS = [
    (r"(?:at )?(?:the )?(?:beginning|start) of(?: the)?", {"month": ("day", 1, 10), "year": ("month", 1, 3), "week": ("day", 1, 3)}),
    (r"(?:in )?(?:the )?middle of(?: the)?|mid-?", {"month": ("day", 11, 20), "year": ("month", 4, 8), "week": ("day", 3, 4)}),
    (r"(?:at )?(?:the )?end of(?: the)?", {"month": ("day", 21, -1), "year": ("month", 9, -1), "week": ("day", 5, -1)}),
    (r"early-?(?: in)?", {"month": ("day", 1, 10), "year": ("month", 1, 3)}),
    (r"late-?(?: in)?", {"month": ("day", 21, -1), "year": ("month", 9, -1)}),
    (r"(?:the )?first half of(?: the)?", {"month": ("day", 1, 15), "year": ("month", 1, 6)}),
    (r"(?:the )?second half of(?: the)?", {"month": ("day", 16, -1), "year": ("month", 7, -1)}),
]

nv = lambda n: n.value.value  # noqa: E731
dom_int = int_between(1, 31)
period = tp(lambda td: td.grain in ("month", "year", "week") and not td.interval and not td.direction)
hour12 = Pred("time", lambda n: n.value.form == "tod" and n.value.hour is not None and n.value.hour <= 12)
minute_words = is_num(lambda v: v.is_int and 1 <= v.value <= 59)


def _ampm(c, t, m):
    td = t.value
    h = td.hour % 12 + (12 if m.group(1) == "p" else 0)
    return T(replace(td, hour=h, h12=False))


def _part_rules():
    rules = []
    for rx, table in PARTS:
        def prod(c, _, t, table=table):
            g = t.value.grain if t.value.grain in table else None
            return g and T(B.part_of(t.value, c.ref, *table[g]))
        rules.append(Rule("part of <period>", [rx, period], prod))
        for word, g in ((r"month", "month"), (r"year", "year"), (r"week", "week")):
            if g in table:
                rules.append(Rule("part of this " + g, [rx, word],
                                  (lambda g, t: lambda c, *_: T(B.part_of(cycle(c.ref, g, 0), c.ref, *t)))(g, table[g])))
    return rules


def _next_dow(c, t):
    """"next monday" = the monday of next week (Duckling EN)."""
    return T(intersect(t.value, cycle(c.ref, "week", 1)))


rules = (
    B.grain_rules(GRAINS) + B.instant_rules(INSTANTS) + B.dow_rules(DAYS) + B.month_rules(MONTHS)
    + B.season_rules(SEASONS, latent=True) + B.pod_rules(PARTS_OF_DAY)
    + [
        # ---- numeric dates (US: month first)
        Rule("mm/dd/yyyy", [r"(1[0-2]|0?[1-9])[/-](3[01]|[12]\d|0?[1-9])[/-](\d{4}|\d{2})"],
             lambda c, m: T(B.date_td(B.year2(int(m.group(3)), c.ref), int(m.group(1)), int(m.group(2))))),
        Rule("mm/dd", [r"(1[0-2]|0?[1-9])/(3[01]|[12]\d|0?[1-9])"],
             lambda c, m: T(TD(month=int(m.group(1)), day=int(m.group(2)), form="ddmm"))),
        Rule("mm/yyyy", [r"(1[0-2]|0?[1-9])/(\d{4})"], lambda c, m: T(TD(year=int(m.group(2)), month=int(m.group(1)), grain="month"))),
        Rule("yyyyqq", [r"(\d{4})q([1-4])"], lambda c, m: T(cycle(G.trunc(c.ref.replace(year=int(m.group(1))), "year"), "quarter", int(m.group(2)) - 1))),
        # ---- time of day
        Rule("time-of-day (latent)", [int_between(0, 23)], lambda c, n: tod(int(nv(n)), latent=True)),
        Rule("hhmm (military)", [r"((?:[01]?\d)|(?:2[0-3]))([0-5]\d)"], lambda c, m: tod(int(m.group(1)), int(m.group(2)), h12=False, latent=True)),
        Rule("at <time-of-day>", [r"at|@", is_tod], lambda c, _, t: T(t.value)),
        Rule("<time-of-day> o'clock", [is_tod, r"o.?clock"], lambda c, t, _: T(t.value)),
        Rule("<time-of-day> am|pm", [hour12, r"([ap])\.?(?:m\.?)?(?![a-z])"], _ampm),
        Rule("noon", [r"noon|midday|mid-day"], lambda c, m: tod(12, h12=False)),
        Rule("midnight|EOD|end of day", [r"midnight|eod|end of (?:the )?day"], lambda c, m: tod(0, h12=False)),
        Rule("<hour-of-day> <integer> (as relative minutes)",
             [Pred("time", lambda n: not n.latent and n.value.form == "tod" and n.value.minute is None), minute_words],
             lambda c, t, n: T(replace(t.value, minute=int(nv(n)), grain="minute"))),
        Rule("quarter|half past <hour>", [r"(quarter|half) (?:past|after)", hour12],
             lambda c, m, t: T(replace(t.value, minute=15 if m.group(1) == "quarter" else 30, grain="minute"))),
        Rule("<n> past <hour>", [minute_words, r"(?:minutes? )?(?:past|after)", hour12],
             lambda c, n, _, t: T(replace(t.value, minute=int(nv(n)), grain="minute"))),
        Rule("quarter to <hour>", [r"(?:a )?quarter (?:to|till|before|of)", hour12],
             lambda c, _, t: tod((t.value.hour - 1) % 24, 45, h12=t.value.h12)),
        Rule("<n> to <hour>", [minute_words, r"(?:minutes? )?(?:to|till|before|of)", hour12],
             lambda c, n, _, t: tod((t.value.hour - 1) % 24, 60 - int(nv(n)), h12=t.value.h12)),
        # ---- days, months, years
        Rule("year", [int_between(1000, 2100)], lambda c, n: T(B.year_td(int(nv(n))))),
        Rule("year (latent)", [is_num(lambda v: v.is_int and (25 <= v.value <= 999 or 2101 <= v.value <= 10000))],
             lambda c, n: T(B.year_td(int(nv(n))), True)),
        Rule("<named-month> <day-of-month>", [is_month, dom_int | is_ord(1, 31)], lambda c, t, n: T(B.with_day(t.value, int(nv(n))))),
        Rule("<day-of-month> (of) <named-month>", [dom_int | is_ord(1, 31), r"(?:of )?", is_month],
             lambda c, n, _, t: T(B.with_day(t.value, int(nv(n))))),
        Rule("<day-of-month> <named-month>", [dom_int | is_ord(1, 31), is_month], lambda c, n, t: T(B.with_day(t.value, int(nv(n))))),
        Rule("<day-of-week> <day-of-month> (ordinal)", [is_dow, is_ord(1, 31)],
             lambda c, d, o: T(intersect(d.value, TD(day=nv(o))))),
        Rule("the <day-of-month> (ordinal)", [r"the", is_ord(1, 31)], lambda c, _, o: T(TD(day=nv(o)))),
        Rule("<day-of-month> (ordinal)", [is_ord(1, 31)], lambda c, o: T(TD(day=nv(o)), True)),
        Rule("the ides of <named-month>", [r"the ides of", is_month],
             lambda c, _, t: T(replace(t.value, day=15 if t.value.month in (3, 5, 7, 10) else 13, grain="day", okthisnext=False))),
        Rule("week-end", [r"week[ -]?ends?|wkend"], lambda c, m: T(B.weekend_td())),
        Rule("rest of the week", [r"(?:the )?rest of (?:the|this) week"],
             lambda c, m: T(B.span_between(cycle(c.ref, "day", 0), cycle(c.ref, "week", 1)))),
        Rule("tonight", [r"(late )?toni(?:ght|gth|te)"],
             lambda c, m: T(intersect(cycle(c.ref, "day", 0), B.pod_td(21 if m.group(1) else 18, 24)))),
        Rule("last night", [r"(late )?last night"],
             lambda c, m: T(intersect(cycle(c.ref, "day", -1), B.pod_td(21 if m.group(1) else 18, 24)))),
    ]
    + _part_rules()
    + [
        # ---- cycles
        Rule("this <cycle>", [r"this|current|coming", is_grain], lambda c, _, g: T(cycle(c.ref, g.value, 0))),
        Rule("next <cycle>", [r"(?:the )?(?:next|following|upcoming)", is_grain], lambda c, _, g: T(cycle(c.ref, g.value, 1))),
        Rule("last <cycle>", [r"(?:the )?(?:last|past|previous|preceding)", is_grain], lambda c, _, g: T(cycle(c.ref, g.value, -1))),
        Rule("last n <cycle>", [r"(?:the )?(?:last|past|previous)", int_between(1, 9999), is_grain],
             lambda c, _, n, g: T(cycle(c.ref, g.value, -int(nv(n)), int(nv(n))))),
        Rule("next n <cycle>", [r"(?:the )?(?:next|following|upcoming|coming)", int_between(1, 9999), is_grain],
             lambda c, _, n, g: T(cycle(c.ref, g.value, 1, int(nv(n))))),
        Rule("<ordinal> quarter", [is_ord(1, 4), B.grain_is("quarter")],
             lambda c, o, __: T(cycle(G.trunc(c.ref, "year"), "quarter", nv(o) - 1))),
        Rule("<ordinal> <cycle> of <time>", [is_ord(), is_grain, r"of|in|from", is_time],
             lambda c, o, g, __, t: T(B.cycle_of(t.value, g.value, nv(o) - 1, c.ref))),
        Rule("last <cycle> of <time>", [r"(?:the )?last", is_grain, r"of|in", is_time],
             lambda c, _, g, __, t: T(B.cycle_of(t.value, g.value, -1, c.ref))),
        # ---- this / next / last <time>
        Rule("this <time>", [r"this|current|coming", B.ok_this_next], lambda c, _, t: T(t.value)),
        Rule("next <day-of-week>", [r"next", is_dow], lambda c, _, t: _next_dow(c, t)),
        Rule("next <time>", [r"next|following", B.ok_this_next], lambda c, _, t: T(pin(t.value, c.ref, "next"))),
        Rule("last <time>", [r"last|past|previous", B.ok_this_next], lambda c, _, t: T(pin(t.value, c.ref, "past"))),
        Rule("<time> after next", [B.ok_this_next, r"after next"], lambda c, t, _: T(pin(t.value, c.ref, "next", 1))),
        Rule("<time> before last", [B.ok_this_next, r"before last"], lambda c, t, _: T(pin(t.value, c.ref, "past", 1))),
        Rule("<n> <day-of-week> ago", [int_between(1, 99), B.ok_this_next, r"ago|back"],
             lambda c, n, t, _: T(pin(t.value, c.ref, "past", int(nv(n)) - 1))),
        Rule("this <part-of-day>", [r"this|tonight's", is_pod], lambda c, _, t: T(intersect(cycle(c.ref, "day", 0), t.value))),
        Rule("nth <day-of-week> of <time>", [is_ord(), is_dow, r"of|in", is_time],
             lambda c, o, d, __, t: T(B.nth_of(t.value, d.value, nv(o) - 1, c.ref))),
        Rule("last <day-of-week> of <time>", [r"(?:the )?last", is_dow, r"of|in", is_time],
             lambda c, _, d, __, t: T(B.nth_of(t.value, d.value, 0, c.ref, back=True))),
        Rule("the closest <day> to <time>", [r"(?:the )?closest", tp(lambda td: td.okthisnext and td.grain == "day"), r"to", is_time],
             lambda c, _, d, __, t: T(B.closest_to(d.value, t.value, c.ref))),
        Rule("the <time>", [r"the", tp(lambda td: td.form != "tod")], lambda c, _, t: T(t.value)),
        # ---- intersections
        Rule("intersect", [not_latent, not_latent], lambda c, a, b: T(intersect(a.value, b.value))),
        Rule("intersect by ',', 'of', 'on', 'at'", [not_latent, r",|of|on|at", not_latent], lambda c, a, _, b: T(intersect(a.value, b.value))),
        Rule("on <day>", [r"on", tp(lambda td: td.grain == "day")], lambda c, _, t: T(t.value)),
        Rule("in|during <named-month>|year", [r"in|during", form("month", "year")], lambda c, _, t: T(t.value)),
        Rule("in|during the <part-of-day>", [r"(?:in|during) the", is_pod], lambda c, _, t: T(t.value)),
        Rule("<time> <part-of-day>", [B.tod_or_not_latent, is_pod], lambda c, a, b: T(intersect(a.value, b.value))),
        Rule("<time> in the <part-of-day>", [B.tod_or_not_latent, r"in the", is_pod], lambda c, a, _, b: T(intersect(a.value, b.value))),
        Rule("<part-of-day> of <time>", [is_pod, r"(?:of|on)?", B.tod_or_not_latent], lambda c, a, _, b: T(intersect(a.value, b.value))),
        # ---- durations
        Rule("in|within|after <duration>", [r"in|after", is_dur], lambda c, _, d: T(B.in_duration(c.ref, d.value))),
        Rule("within <duration>", [r"within", is_dur],
             lambda c, _, d: T(B.interval(cycle(c.ref, "second", 0), B.in_duration(c.ref, d.value), False))),
        Rule("<duration> hence|from now|later", [is_dur, r"hence|from (?:now|today)|later"], lambda c, d, _: T(B.in_duration(c.ref, d.value))),
        Rule("<duration> ago", [is_dur, r"ago|back"], lambda c, d, _: T(B.in_duration(c.ref, d.value, -1))),
        Rule("in <number> (implicit minutes)", [r"in", int_between(0, 60)], lambda c, _, n: T(B.in_duration(c.ref, Dur(int(nv(n)), "minute")))),
        Rule("<duration> after|from <time>", [is_dur, r"after|from", is_time], lambda c, d, _, t: T(B.after_time(t.value, d.value, c.ref))),
        Rule("<duration> before <time>", [is_dur, r"before", is_time], lambda c, d, _, t: T(B.after_time(t.value, d.value, c.ref, -1))),
        Rule("<time> for <duration>", [not_latent, r"for", is_dur], lambda c, t, _, d: T(B.for_duration(t.value, d.value, c.ref))),
        Rule("from <time> for <duration>", [r"from|starting|beginning", not_latent, r"for", is_dur],
             lambda c, _, t, __, d: T(B.for_duration(t.value, d.value, c.ref))),
        # ---- intervals and directions
        Rule("<datetime> - <datetime> (interval)", [not_latent, r"-|to|th?ru|through|(?:un)?til(?:l)?", not_latent],
             lambda c, a, _, b: T(B.interval(a.value, b.value))),
        Rule("from <datetime> - <datetime> (interval)", [r"from", B.tod_or_not_latent, r"-|to|th?ru|through|(?:un)?til(?:l)?", B.tod_or_not_latent],
             lambda c, _, a, __, b: T(B.interval(a.value, b.value))),
        Rule("between <time> and <time>", [r"between", B.tod_or_not_latent, r"and", B.tod_or_not_latent],
             lambda c, _, a, __, b: T(B.interval(a.value, b.value))),
        Rule("<time-of-day> - <time-of-day> (interval)", [is_tod, r"-|to", is_tod], lambda c, a, _, b: T(B.interval(a.value, b.value))),
        Rule("<month> dd-dd (interval)", [is_month, dom_int, r"-|to|th?ru", dom_int],
             lambda c, t, a, _, b: T(B.interval(B.with_day(t.value, int(nv(a))), B.with_day(t.value, int(nv(b)))))),
        Rule("dd-dd <month> (interval)", [dom_int | is_ord(1, 31), r"-|to|th?ru", dom_int | is_ord(1, 31), r"(?:of )?", is_month],
             lambda c, a, _, b, __, t: T(B.interval(B.with_day(t.value, int(nv(a))), B.with_day(t.value, int(nv(b)))))),
        # "by <span>" is ambiguous (its start or its end?); spans go through "by the end of"
        Rule("by <time>", [r"by", tp(lambda td: td.interval is None and not spanlike(td))], lambda c, _, t: T(B.interval(cycle(c.ref, "second", 0), t.value, False))),
        Rule("by the end of <time>", [r"by (?:the )?end of", is_time],
             lambda c, _, t: T(B.interval(cycle(c.ref, "second", 0), t.value, True))),
        Rule("by the end of the <cycle>", [r"by (?:the )?end of(?: the| this)?", is_grain],
             lambda c, _, g: T(B.interval(cycle(c.ref, "second", 0), cycle(c.ref, g.value, 0), True))),
        Rule("until|before <time>", [r"(?:un)?till?|before|up to", is_time], lambda c, _, t: T(replace(t.value, direction="before"))),
        Rule("from|since|after <time>", [r"from|since|(?:any ?time |sometimes? )?after|starting(?: from)?", is_time],
             lambda c, _, t: T(replace(t.value, direction="after"))),
        Rule("as soon as possible", [r"asap|as soon as possible"], lambda c, m: T(replace(cycle(c.ref, "second", 0), direction="after"))),
        Rule("about|exactly <time-of-day>", [r"(?:about|around|approximately|exactly|sharp)", B.finer_than_day], lambda c, _, t: T(t.value)),
        Rule("<time-of-day> sharp|exactly", [B.finer_than_day, r"sharp|exactly|-?ish"], lambda c, t, _: T(t.value)),
    ]
)
