"""Türkçe süre, sıcaklık, mesafe, hacim, miktar, para ve yüzde kuralları."""
from ...core.engine import Rule, Token
from ...dimensions import duration as D
from ...dimensions import measure as M
from ...dimensions.duration import Dur
from ...dimensions.numeral import is_num

# ---- süre
duration_rules = [
    D.unit_rule(),
    Rule("quarter/half/three-quarters of an hour", [r"(1/4|1/2|3/4|üç çeyrek) ?sa(?:at)?"],
         lambda c, m: Token("duration", Dur({"1/4": 15, "1/2": 30}.get(m.group(1), 45), "minute"))),
    Rule("<integer> + '\"", [is_num(lambda v: v.is_int and v.value > 0), r"['\"]"],
         lambda c, n, m: D.duration(n.value.value, "minute" if m.group(0) == "'" else "second")),
    Rule("number.number hours", [r"(\d+)\.(\d+) *sa(?:at)?"], lambda c, m: D.duration(float(m.group(1) + "." + m.group(2)), "hour")),
    D.composite_rule(),
    D.composite_rule(r"ve|,"),
    *D.approx_rules(r"yaklaşık|tam(?: olarak)?|aşağı yukarı", r"gibi|civarında|kadar"),
]

# ---- birimler (kısaltmalar ortak kurallarda: km, kg, ml ...)
CURRENCY_NAMES = [
    (r"lira|türk lirası|tl", "TRY", 1), (r"dolar|amerikan doları", "USD", 1), (r"euro|avro|öro", "EUR", 1),
    (r"sterlin|ingiliz sterlini|pound", "GBP", 1), (r"yen|japon yeni", "JPY", 1), (r"yuan|çin yuanı", "CNY", 1),
    (r"ruble|rus rublesi", "RUB", 1), (r"frank|isviçre frangı", "CHF", 1), (r"rupi|hint rupisi", "INR", 1),
    (r"won", "KRW", 1), (r"riyal", "SAR", 1), (r"dirhem", "AED", 1), (r"dinar", "KWD", 1), (r"manat", "AZN", 1),
    (r"lari", "GEL", 1), (r"kron", "SEK", 1), (r"zloti", "PLN", 1), (r"bitcoin|btc", "BTC", 1),
]
UNITS = {
    "distance": [(r"kilometre", "kilometre", 1), (r"metre", "metre", 1), (r"santim(?:etre)?", "centimetre", 1),
                 (r"milimetre", "millimetre", 1), (r"mil", "mile", 1), (r"inç|inch", "inch", 1), (r"fit|feet|ayak", "foot", 1),
                 (r"yarda", "yard", 1)],
    "volume": [(r"mililitre", "millilitre", 1), (r"santilitre", "centilitre", 1), (r"hektolitre", "hectolitre", 1),
               (r"litre", "litre", 1), (r"gal(?:l?on?)?", "gallon", 1)],
    "quantity": [(r"kilogram|kilo", "gram", 1000), (r"gram", "gram", 1), (r"miligram", "gram", 0.001),
                 (r"ton", "gram", 10**6), (r"(?:su |çay )?barda(?:k|ğı)", "cup", 1), (r"fincan", "cup", 1),
                 (r"yemek kaşığı", "tablespoon", 1), (r"(?:çay|tatlı) kaşığı", "teaspoon", 1), (r"kase", "bowl", 1),
                 (r"tabak", "dish", 1), (r"libre|pound", "pound", 1), (r"ons", "ounce", 1)],
}
_SUF = r"(?:'?(?:[dt][ae]n?|y?[ae]|[ıiuü]))?"   # "5 km'den", "100 liraya"
INTERVALS = dict(
    range_sep=r"-|ila",
    between=[(None, r"ile|-", r"arası(?:nda)?")],
    at_least=[r"en az|minimum|asgari"],
    at_most=[r"en (?:fazla|çok)|maksimum|azami"],
    # ayrılma eki birime yapışık da olabilir ("50 dolardan fazla"), ayrı da ("5 km'den fazla")
    more_than_suffix=r"(?:'?[dt][ae]n )?(?:fazla|çok|yüksek|uzun|büyük|yukarı)|(?:ve )?üzeri(?:nde)?",
    less_than_suffix=r"(?:'?[dt][ae]n )?(?:az|düşük|kısa|küçük|aşağı)|(?:ve )?altı(?:nda)?",
)

measure_rules = (
    M.unit_rules("amount-of-money", [("(?:%s)%s" % (rx, _SUF), u, k) for rx, u, k in CURRENCY_NAMES])
    + M.subunit_rules("amount-of-money", r"kuruş", "TRY", 0.01)
    + M.subunit_rules("amount-of-money", r"sent", "USD", 0.01)
    + [r for d, table in UNITS.items() for r in M.unit_rules(d, [("(?:%s)%s" % (rx, _SUF), u, k) for rx, u, k in table])]
    + [Rule("<number> derece", [is_num(), r"derece"], lambda c, n, _: M.measure("temperature", n.value.value, "degree"))]
    + M.unit_rules("temperature", [(r"santigrat", "celsius", 1), (r"fahrenh?ayt", "fahrenheit", 1)], is_num())
    + M.unit_on_measure_rules("temperature", [(r"santigrat", "celsius"), (r"fahrenh?ayt", "fahrenheit")])
    + M.negate_rules("temperature", r"sıfırın altında|eksi", r"sıfırın altında")
    + M.percentage_rules(prefix=r"yüzde")
    + M.interval_rules(M.MEASURES, **INTERVALS)
    + M.approx_rules(M.MEASURES, r"yaklaşık|tahminen|aşağı yukarı", r"gibi|civarında|civarı")
)
