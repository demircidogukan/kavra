"""Motor, kural tanımı ve dil kaydı."""
import pytest

from kavra.core.context import Context
from kavra.core.engine import Parser, Pred, Rule, Token, dim
from kavra.core.language import available, get, lower, rules_for
from kavra.langs.tr import normalize as tr_normalize


def run(text, rules):
    return Parser(text, rules, Context(ref=None, tz=None, lang=None, text=text)).run()


WORD = Rule("word", [r"ab"], lambda c, m: Token("w", m.group(0)))
PAIR = Rule("pair", [dim("w"), dim("w")], lambda c, a, b: Token("p", a.value + b.value))


def test_regex_respects_word_boundaries():
    assert [(n.start, n.end) for n in run("ab abc xab ab", [WORD])] == [(0, 2), (11, 13)]


def test_digits_do_not_split():
    r = Rule("d", [r"\d\d"], lambda c, m: Token("d", m.group(0)))
    assert [n.start for n in run("12 123 4123 a12", [r])] == [0, 13]     # harf->rakam geçişi sınırdır ("5km")


def test_rules_compose_to_fixpoint():
    nodes = run("ab ab", [WORD, PAIR])
    assert ("p", 0, 5) in {(n.dim, n.start, n.end) for n in nodes}


def test_prod_returning_none_means_no_match():
    r = Rule("never", [dim("w")], lambda c, a: None)
    assert {n.dim for n in run("ab", [WORD, r])} == {"w"}


def test_prod_must_return_token():
    with pytest.raises(TypeError):
        run("ab", [Rule("bad", [r"ab"], lambda c, m: "x")])


@pytest.mark.parametrize("pattern", [[], [42], [r"a", None]])
def test_invalid_rules_are_rejected(pattern):
    with pytest.raises((ValueError, TypeError)):
        Rule("bad", pattern, lambda c, *a: None)


def test_pred_combinators_keep_dims():
    p = Pred("a", lambda n: True) | Pred("b", lambda n: True)
    assert p.dims == frozenset({"a", "b"})


def test_optional_regex_item():
    r = Rule("opt", [dim("w"), r"(?:of)?", dim("w")], lambda c, a, _, b: Token("o", 1))
    assert {(n.dim, n.end) for n in run("ab of ab", [WORD, r])} >= {("o", 8)}
    assert {(n.dim, n.end) for n in run("ab ab", [WORD, r])} >= {("o", 5)}


@pytest.mark.parametrize("norm", [tr_normalize, lower])
def test_normalizers_preserve_length(norm):
    s = "İSTANBUL Iğdır ŞEHİR straße ǅ"
    assert len(norm(s)) == len(s)


def test_turkish_lowercase():
    assert tr_normalize("IĞDIR İZMİR") == "ığdır izmir"


def test_languages_are_discovered_and_rules_cached():
    assert {"tr", "en"} <= set(available())
    assert rules_for(get("tr")) is rules_for(get("tr"))


def test_unknown_language():
    with pytest.raises(ValueError):
        get("xx")


def test_language_rules_are_valid():
    for code in available():
        for r in rules_for(get(code)):
            assert isinstance(r, Rule) and r.name
