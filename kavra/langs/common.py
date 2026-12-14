"""Dilden bağımsız kurallar: her dile otomatik eklenir (Duckling: Rules/Common.hs + evrensel biçimler).

Rakamlar, ISO tarih/saat biçimleri, saat dilimleri, sembollü birimler ve para birimleri,
e-posta, URL, telefon ve kredi kartı numaraları.
"""
import re
from dataclasses import replace

from ..core.engine import Rule, Token
from ..dimensions import measure as M
from ..dimensions.contact import ISSUERS, Text, luhn_ok
from ..dimensions.numeral import is_num, num
from ..dimensions.time import timezones
from ..dimensions.time.build import T, date_td, tod, tp
from ..dimensions.time.data import TD

# ---------------------------------------------------------------- sayılar
numeral_rules = [
    Rule("integer (numeric)", [r"\d{1,18}"], lambda c, m: num(int(m.group(0)))),
    # payda 1-1000 ve pay paydadan küçükse kesir ("1/2", "3/4"); "02/2013" gibi tarihler kesir değil
    Rule("fraction", [r"(\d{1,3})/(\d{1,4})"],
         lambda c, m: num(int(m.group(1)) / int(m.group(2))) if 0 < int(m.group(1)) < int(m.group(2)) <= 1000 else None),
]

# ---------------------------------------------------------------- zaman (evrensel biçimler)
_HH, _MM = r"((?:[01]?\d)|(?:2[0-3]))", r"([0-5]\d)"
time_rules = [
    Rule("hh:mm", [_HH + ":" + _MM], lambda c, m: tod(int(m.group(1)), int(m.group(2)), h12=False)),
    Rule("hh:mm:ss", [_HH + ":" + _MM + ":" + _MM],
         lambda c, m: tod(int(m.group(1)), int(m.group(2)), int(m.group(3)), h12=False)),
    Rule("yyyy-mm-dd", [r"(\d{4})-(1[0-2]|0?[1-9])-(3[01]|[12]\d|0?[1-9])"],
         lambda c, m: T(date_td(int(m.group(1)), int(m.group(2)), int(m.group(3))))),
    Rule("yyyy-mm-ddThh:mm(:ss)", [r"(\d{4})-(1[0-2]|0[1-9])-(3[01]|[12]\d|0[1-9])t" + _HH + ":" + _MM + r"(?::" + _MM + ")?"],
         lambda c, m: T(TD(year=int(m.group(1)), month=int(m.group(2)), day=int(m.group(3)), hour=int(m.group(4)),
                           minute=int(m.group(5)), second=int(m.group(6)) if m.group(6) else None,
                           grain="second" if m.group(6) else "minute"))),
    Rule("yyyy-mm", [r"(\d{4})-(1[0-2]|0[1-9])"],
         lambda c, m: T(TD(year=int(m.group(1)), month=int(m.group(2)), grain="month"))),
    Rule("<time> timezone", [tp(lambda td: td.tz is None and td.hour is not None), timezones.REGEX],
         lambda c, t, m: T(replace(t.value, tz=timezones.offset(m)))),
]

# ---------------------------------------------------------------- sembollü / kısaltmalı birimler
CURRENCY_CODES = ("try", "usd", "eur", "gbp", "jpy", "cny", "rub", "chf", "cad", "aud", "nzd", "inr", "krw", "sek",
                  "nok", "dkk", "pln", "czk", "huf", "ron", "bgn", "uah", "azn", "gel", "kzt", "sar", "aed", "qar",
                  "kwd", "bhd", "omr", "jod", "egp", "ils", "irr", "iqd", "mad", "brl", "mxn", "ars", "zar", "hkd",
                  "sgd", "myr", "idr", "thb", "php", "vnd", "pkr")
CURRENCY_SYMBOLS = (("₺", "TRY"), (r"\$", "USD"), ("€", "EUR"), ("£", "GBP"), ("¥", "JPY"), ("₽", "RUB"),
                    ("₹", "INR"), ("₩", "KRW"), ("₪", "ILS"), ("₴", "UAH"), ("₼", "AZN"), ("₾", "GEL"))
CURRENCIES = [(c, c.upper(), 1) for c in CURRENCY_CODES] + [(s, u, 1) for s, u in CURRENCY_SYMBOLS]

UNIT_ABBREVIATIONS = {
    "distance": [(r"km", "kilometre", 1), (r"cm", "centimetre", 1), (r"mm", "millimetre", 1), (r"m", "metre", 1)],
    "volume": [(r"ml", "millilitre", 1), (r"cl", "centilitre", 1), (r"hl", "hectolitre", 1), (r"lt?", "litre", 1)],
    "quantity": [(r"kg", "gram", 1000), (r"mg", "gram", 0.001), (r"gr?", "gram", 1)],
}

measure_rules = (
    M.unit_rules("amount-of-money", CURRENCIES) + M.prefix_unit_rules("amount-of-money", CURRENCIES)
    + [r for d, table in UNIT_ABBREVIATIONS.items() for r in M.unit_rules(d, table)]
    + [Rule("<number> °", [is_num(), r"°"], lambda c, n, _: M.measure("temperature", n.value.value, "degree"))]
    + M.unit_on_measure_rules("temperature", [(r"c", "celsius"), (r"f", "fahrenheit")])
    + [Rule("<number> (°)c|f", [is_num(), r"(?:°\s?)?([cf])"],
            lambda c, n, m: M.measure("temperature", n.value.value, {"c": "celsius", "f": "fahrenheit"}[m.group(1)]))]
    + M.percentage_rules()
)

# ---------------------------------------------------------------- e-posta, URL, telefon, kart


def _original(c, m):
    return c.text[m.start():m.end()]


def _url(c, m):
    v = _original(c, m)
    host = re.sub(r"^[a-z]+://", "", v.lower()).split("/")[0].split(":")[0]
    return Token("url", Text(v, (("domain", host.removeprefix("www.")),)))


def _phone(c, m):
    v = _original(c, m)
    digits = re.sub(r"\D", "", v)
    lead = v.lstrip()[:1]
    if not (10 <= len(digits) <= 15 or (lead == "+" and 7 <= len(digits) <= 15)):
        return None
    return Token("phone-number", Text(("+" if lead == "+" else "") + digits))


def _card(c, m):
    digits = re.sub(r"\D", "", m.group(0))
    issuer = next((name for name, rx in ISSUERS if re.fullmatch(rx, digits)), None)
    if issuer is None or not luhn_ok(digits):
        return None
    return Token("credit-card-number", Text(digits, (("issuer", issuer),)))


_TLD = r"[^\W\d_]{2,24}"
contact_rules = [
    Rule("email", [r"[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.%s" % _TLD],
         lambda c, m: Token("email", Text(_original(c, m)))),
    Rule("url", [r"(?:(?:https?|ftp)://)?(?:www\.)?(?:[\w-]+\.)+%s(?::\d{1,5})?(?:/[^\s]*[^\s.,;:!?)\]'\"])?" % _TLD],
         _url),
    Rule("local url", [r"(?:https?://)?localhost(?::\d{1,5})?(?:/[^\s]*[^\s.,;:!?)\]'\"])?"], _url),
    Rule("phone number", [r"(?:\+\d{1,3}[\s.-]?)?(?:\(\d{1,4}\)[\s.-]?)?\d{2,4}(?:[\s.-]?\d{2,4}){1,4}"], _phone),
    Rule("credit card number", [r"\d(?:[\s-]?\d){12,18}"], _card),
]

rules = numeral_rules + time_rules + measure_rules + contact_rules
