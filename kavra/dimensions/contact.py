"""Metin tabanlı boyutlar: email, url, phone-number, credit-card-number."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Text:
    value: str
    extra: tuple = ()   # (anahtar, değer) çiftleri: ("issuer", "visa"), ("domain", "x.com")

    def resolve(self, ctx):
        return {"type": "value", "value": self.value, **dict(self.extra)}


def luhn_ok(digits):
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2:
            d = d * 2 - 9 if d > 4 else d * 2
        total += d
    return total % 10 == 0


# (issuer, regex) — Duckling/CreditCardNumber ile aynı aileler
ISSUERS = (
    ("visa", r"4\d{12}(?:\d{3})?"),
    ("amex", r"3[47]\d{13}"),
    ("discover", r"6(?:011|5\d\d)\d{12}"),
    ("mastercard", r"(?:5[1-5]\d{2}|222[1-9]|22[3-9]\d|2[3-6]\d{2}|27[01]\d|2720)\d{12}"),
    ("diners club", r"3(?:0[0-5]|[68]\d)\d{11}"),
    ("troy", r"9792\d{12}"),
    ("jcb", r"(?:2131|1800|35\d{3})\d{11}"),
)
