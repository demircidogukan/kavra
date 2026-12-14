"""English durations, temperature, distance, volume, quantity, money and percentages."""
from ...core.engine import Rule, Token
from ...dimensions import duration as D
from ...dimensions import measure as M
from ...dimensions.duration import Dur, is_grain
from ...dimensions.numeral import is_num

duration_rules = [
    D.unit_rule(),
    Rule("a/an <unit-of-duration>", [r"an?", is_grain], lambda c, _, g: D.duration(1, g.value)),
    Rule("half an hour", [r"(?:a )?half (?:an? )?hour|(?:a )?1/2 ?h(?:ou)?r"], lambda c, m: Token("duration", Dur(30, "minute"))),
    Rule("quarter of an hour", [r"(?:a )?quarter (?:of an? )?hour|(?:a )?1/4 ?h(?:ou)?r"], lambda c, m: Token("duration", Dur(15, "minute"))),
    Rule("three-quarters of an hour", [r"three(?:-| )quarters? (?:of an? )?hour|3/4 ?h(?:ou)?r"], lambda c, m: Token("duration", Dur(45, "minute"))),
    Rule("<integer> + '\"", [is_num(lambda v: v.is_int and v.value > 0), r"['\"]"],
         lambda c, n, m: D.duration(n.value.value, "minute" if m.group(0) == "'" else "second")),
    Rule("<integer> and a half <unit>", [is_num(lambda v: v.is_int), r"and (?:a )?half", r"(hour|day|week|month|year)s?"],
         lambda c, n, _, m: D.duration(n.value.value + .5, m.group(1))),
    D.composite_rule(),
    D.composite_rule(r"and|,|, and"),
    *D.approx_rules(r"about|around|approximately|roughly|exactly", None),
]

CURRENCY_NAMES = [
    (r"dollars?|bucks?", "USD", 1), (r"euros?", "EUR", 1), (r"(?:british )?pounds?(?: sterling)?|quid", "GBP", 1),
    (r"(?:japanese )?yens?", "JPY", 1), (r"yuans?|renminbi", "CNY", 1), (r"rubles?|roubles?", "RUB", 1),
    (r"(?:swiss )?francs?", "CHF", 1), (r"rupees?", "INR", 1), (r"(?:turkish )?liras?", "TRY", 1),
    (r"(?:korean )?won", "KRW", 1), (r"riyals?", "SAR", 1), (r"dirhams?", "AED", 1), (r"dinars?", "KWD", 1),
    (r"bitcoins?", "BTC", 1),
]
UNITS = {
    "distance": [(r"kilomet(?:er|re)s?", "kilometre", 1), (r"met(?:er|re)s?", "metre", 1),
                 (r"centimet(?:er|re)s?", "centimetre", 1), (r"millimet(?:er|re)s?", "millimetre", 1),
                 (r"miles?|mi", "mile", 1), (r"inch(?:es)?|''", "inch", 1), (r"f(?:oo|ee)t|ft", "foot", 1),
                 (r"yards?|yd", "yard", 1)],
    "volume": [(r"millilit(?:er|re)s?", "millilitre", 1), (r"centilit(?:er|re)s?", "centilitre", 1),
               (r"hectolit(?:er|re)s?", "hectolitre", 1), (r"lit(?:er|re)s?", "litre", 1), (r"gal(?:lon)?s?", "gallon", 1)],
    "quantity": [(r"kilo(?:gram)?s?", "gram", 1000), (r"grams?|gr", "gram", 1), (r"milligrams?", "gram", 0.001),
                 (r"(?:metric )?tons?|tonnes?", "gram", 10**6), (r"cups?", "cup", 1), (r"tablespoons?|tbsp", "tablespoon", 1),
                 (r"teaspoons?|tsp", "teaspoon", 1), (r"bowls?", "bowl", 1), (r"dish(?:es)?", "dish", 1),
                 (r"pounds?|lbs?", "pound", 1), (r"ounces?|oz", "ounce", 1)],
}
INTERVALS = dict(
    range_sep=r"-|to",
    between=[(r"between|from", r"and|to|-", None)],
    at_least=[r"at least|no less than|minimum|min\.?", r"(?:more|over|greater|higher|above) than|over|above"],
    at_most=[r"at most|no more than|maximum|max\.?|up to", r"(?:less|fewer|under|lower|below) than|under|below"],
    more_than_suffix=r"or more|and (?:above|up|over)|\+",
    less_than_suffix=r"or less|and (?:below|under)",
)

measure_rules = (
    M.unit_rules("amount-of-money", CURRENCY_NAMES)
    + M.subunit_rules("amount-of-money", r"cents?", "USD", 0.01, r"(?:and)?")
    + M.subunit_rules("amount-of-money", r"pence|p", "GBP", 0.01, r"(?:and)?")
    + [r for d, table in UNITS.items() for r in M.unit_rules(d, table)]
    + [Rule("<number> degrees", [is_num(), r"deg(?:ree)?s?\.?"], lambda c, n, _: M.measure("temperature", n.value.value, "degree"))]
    + M.unit_rules("temperature", [(r"celsius|centigrade", "celsius", 1), (r"fahrenheit", "fahrenheit", 1)], is_num())
    + M.unit_on_measure_rules("temperature", [(r"celsius|centigrade", "celsius"), (r"fahrenheit", "fahrenheit")])
    + M.negate_rules("temperature", r"minus|negative", r"below (?:zero|0)")
    + M.percentage_rules(suffix=r"percent|per cent|pct")
    + M.interval_rules(M.MEASURES, **INTERVALS)
    + M.approx_rules(M.MEASURES, r"about|around|approximately|roughly|nearly|almost", r"or so|-?ish")
)
