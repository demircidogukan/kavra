"""Her dilin langs/<kod>/corpus.py dosyasını otomatik bulur ve çalıştırır: yeni dil = yeni corpus, test kodu yok."""
import importlib
import pkgutil

import pytest

from kavra import langs, parse
from kavra.corpus import check

PACKAGED = sorted(m.name for m in pkgutil.iter_modules(langs.__path__) if m.ispkg)
CORPORA = {code: importlib.import_module("kavra.langs.%s.corpus" % code) for code in PACKAGED
           if importlib.util.find_spec("kavra.langs.%s.corpus" % code)}


def test_every_language_has_a_corpus():
    assert set(CORPORA) == set(PACKAGED) >= {"tr", "en"}


@pytest.mark.parametrize("lang,expected,sample", [
    pytest.param(code, exp, s, id="%s:%s" % (code, s))
    for code, mod in CORPORA.items() for exp, samples in mod.EXAMPLES for s in samples])
def test_example(lang, expected, sample):
    err = check(parse, lang, CORPORA[lang].REF, expected, sample)
    assert err is None, err


@pytest.mark.parametrize("lang,sample,dims", [
    pytest.param(code, s, d, id="%s:%s" % (code, s)) for code, mod in CORPORA.items() for s, d in mod.NEGATIVE])
def test_negative(lang, sample, dims):
    assert parse(sample, lang, CORPORA[lang].REF, dims) == []
