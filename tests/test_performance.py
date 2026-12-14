"""Uzun metinlerde hız: parse süresi metin uzunluğuyla yaklaşık doğrusal kalmalı."""
import time
from datetime import datetime

import pytest

from kavra import parse

REF = datetime(2013, 2, 12, 4, 30)
TR = ("Yarın akşam saat 7'de Ali ile buluşacağız, 3 kilo elma ve 2 litre süt alınacak, toplam 150 lira. "
      "Ödeme 10.12.2013 tarihine kadar yapılmalı; sorular için ali@ornek.com adresine yazın. ")
EN = ("Meet me next friday at 3pm for 2 hours, bring 3 cups of flour and $20. "
      "The deadline is march 3rd 2014, call (650) 555-1234 if you are late by more than 10 minutes. ")


@pytest.mark.parametrize("lang,chunk", [("tr", TR), ("en", EN)])
def test_long_text_is_fast(lang, chunk):
    parse(chunk, lang, REF)                       # kural derleme / ısınma
    t = time.perf_counter()
    small = parse(chunk * 5, lang, REF)
    t_small = time.perf_counter() - t
    t = time.perf_counter()
    big = parse(chunk * 20, lang, REF)
    t_big = time.perf_counter() - t
    assert len(big) == 4 * len(small)
    assert t_big < 3.0, "20 paragraf %.2f sn sürdü" % t_big
    assert t_big < 8 * t_small + 0.2, "doğrusal değil: %.3f -> %.3f" % (t_small, t_big)


@pytest.mark.parametrize("lang,word", [("tr", "on iki"), ("en", "twelve"), ("tr", "5"), ("en", "one hundred")])
def test_repeated_input_stays_linear(lang, word):
    """Tekrar eden sayı/tarih parçaları birbiriyle zincirleme birleşip aday sayısını patlatmamalı."""
    parse(word, lang, REF)
    t = time.perf_counter()
    parse(" ".join([word] * 50), lang, REF)
    t_small = time.perf_counter() - t
    t = time.perf_counter()
    parse(" ".join([word] * 200), lang, REF)
    t_big = time.perf_counter() - t
    assert t_big < 2.0, "200 tekrar %.2f sn sürdü" % t_big
    assert t_big < 8 * t_small + 0.2, "doğrusal değil: %.3f -> %.3f" % (t_small, t_big)
