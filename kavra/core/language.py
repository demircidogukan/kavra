"""Dil tanımı ve kayıt defteri.

Yeni dil eklemek: `kavra/langs/<kod>/__init__.py` içinde `LANGUAGE = Language(...)` tanımlayın.
Paket otomatik keşfedilir. Paket dışından eklemek için `register(Language(...))`.
Her dile `langs/common.py` içindeki dilden bağımsız kurallar (e-posta, URL, telefon ...) eklenir.
"""
import importlib
import pkgutil
from dataclasses import dataclass, field

# Zaman çıktısındaki "formatted" alanı için strftime kalıpları (grain -> kalıp).
DEFAULT_FORMATS = {"year": "%Y", "quarter": "%m.%Y", "month": "%m.%Y", "week": "%d.%m.%Y",
                   "day": "%d.%m.%Y", "hour": "%d.%m.%Y %H:%M", "minute": "%d.%m.%Y %H:%M",
                   "second": "%d.%m.%Y %H:%M:%S"}


def lower(text):
    """Uzunluğu koruyan küçük harf: tek karaktere inmeyen harfler olduğu gibi kalır."""
    return "".join(lc if len(lc := c.lower()) == 1 else c for c in text)


@dataclass(frozen=True)
class Language:
    code: str
    name: str
    rules: tuple
    normalize: object = lower              # uzunluğu korumalı: indeksler orijinal metne denk gelir
    formats: dict = field(default_factory=lambda: dict(DEFAULT_FORMATS))
    holidays: tuple = ()      # yerleşik özel günler: [(ad, regex | None, spec)] (bkz. time.computed)
    suffix: str = ""          # adlara eklenebilen ek regex'i (özel gün adları: "bayramında")


_REGISTRY = {}


def register(lang):
    if not isinstance(lang, Language):
        raise TypeError("Language bekleniyordu, %r geldi" % (lang,))
    _REGISTRY[lang.code] = lang
    _rules_cache.pop(lang.code, None)
    return lang


def available():
    from .. import langs
    found = {m.name for m in pkgutil.iter_modules(langs.__path__) if m.ispkg and not m.name.startswith("_")}
    return sorted(found | set(_REGISTRY))


def get(code):
    if code not in _REGISTRY:
        try:
            mod = importlib.import_module("kavra.langs." + code)
        except ModuleNotFoundError:
            raise ValueError("bilinmeyen dil %r; mevcut: %s" % (code, ", ".join(available()))) from None
        register(mod.LANGUAGE)
    return _REGISTRY[code]


_rules_cache = {}


def rules_for(lang):
    """Dilin kuralları + ortak kurallar + dilin yerleşik özel günleri (dil başına bir kez derlenir)."""
    if lang.code not in _rules_cache:
        from ..dimensions.time.build import holiday_rules
        from ..langs import common
        _rules_cache[lang.code] = (tuple(lang.rules) + tuple(holiday_rules(lang.holidays, lang.normalize, lang.suffix))
                                   + tuple(common.rules))
    return _rules_cache[lang.code]
