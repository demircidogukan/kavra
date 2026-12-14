"""Türkçe."""
from ...core.language import DEFAULT_FORMATS, Language
from . import measures, numeral, time


def normalize(text):
    """Türkçe küçük harf; uzunluk korunur ("İ".lower() iki karakter olduğu için önce elle çevrilir)."""
    return text.replace("I", "ı").replace("İ", "i").lower()


LANGUAGE = Language(
    code="tr",
    name="Türkçe",
    rules=tuple(numeral.rules + time.rules + measures.duration_rules + measures.measure_rules),
    normalize=normalize,
    formats=dict(DEFAULT_FORMATS),
    holidays=tuple(time.HOLIDAYS),
    suffix=time.SUF_NAME,
)
