"""kavra: Facebook Duckling'in Python portu. Metinden tarih, sayı, süre, para, ölçü ... çıkarır.

    >>> from kavra import parse
    >>> parse("on on iki iki bin üç", lang="tr")[0]["value"]["formatted"]
    '10.12.2003'
"""
from datetime import datetime

from .core import language
from .core.context import DIMENSIONS, Context
from .core.engine import Parser
from .core.language import Language, available, register
from .core.ranking import winners

__all__ = ["parse", "Language", "register", "available", "DIMENSIONS"]


def parse(text, lang="tr", ref=None, dims=None, latent=False, holidays=None):
    """Metindeki yapıları bulur.

    lang     : dil kodu ("tr", "en"; bkz. available())
    ref      : göreli ifadelerin referans zamanı (varsayılan şimdi). Saat dilimli datetime verilirse
               çıktı o dilimde olur.
    dims     : döndürülecek boyutlar (varsayılan hepsi; bkz. DIMENSIONS)
    latent   : tek başına belirsiz sonuçları da döndür ("akşam", "yaz")
    holidays : özel günler {ad: (ay, gün) | [date, ...] | fonksiyon(yıl) -> date}; aynı adlı yerleşik
               kuralın önüne geçer
    """
    lng = language.get(lang)
    dims = tuple(dims) if dims else DIMENSIONS
    unknown = set(dims) - set(DIMENSIONS)
    if unknown:
        raise ValueError("bilinmeyen boyut(lar): %s; mevcut: %s" % (", ".join(sorted(unknown)), ", ".join(DIMENSIONS)))
    norm = lng.normalize(text)
    if len(norm) != len(text):
        raise ValueError("dil %r normalize fonksiyonu metin uzunluğunu korumalı" % lng.code)
    ref = ref or datetime.now()
    ctx = Context(ref=ref.replace(tzinfo=None), tz=ref.tzinfo, lang=lng, text=text)
    rules = language.rules_for(lng)
    if holidays:
        from .dimensions.time.build import holiday_rules
        rules = tuple(holiday_rules(holidays, lng.normalize, lng.suffix)) + rules
    nodes = [n for n in Parser(norm, rules, ctx).run() if n.dim in dims and (latent or not n.latent)]
    return [{"body": text[n.start:n.end], "start": n.start, "end": n.end, "dim": n.dim, "latent": n.latent,
             "value": v} for n, v in winners(nodes, lambda n: n.value.resolve(ctx))]
