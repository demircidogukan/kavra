"""Parse süre ölçümü.  python benchmarks/bench.py [çıktı.json]

Her senaryo ısınmadan sonra birkaç kez çalıştırılır, en iyi süre raporlanır.
"""
import json
import sys
import time
from datetime import datetime

from kavra import parse

REF = datetime(2013, 2, 12, 4, 30)
TR_PARA = ("Yarın akşam saat 7'de Ali ile buluşacağız, 3 kilo elma ve 2 litre süt alınacak, toplam 150 lira. "
           "Ödeme 10.12.2013 tarihine kadar yapılmalı; sorular için ali@ornek.com adresine yazın. ")
EN_PARA = ("Meet me next friday at 3pm for 2 hours, bring 3 cups of flour and $20. "
           "The deadline is march 3rd 2014, call (650) 555-1234 if you are late by more than 10 minutes. ")

CASES = [
    ("tr", "kısa: yarın akşam beşte", "yarın akşam beşte"),
    ("tr", "kısa: on on iki iki bin üç", "on on iki iki bin üç"),
    ("tr", "kısa: 5 ekim pazartesi 10-12 arası", "5 ekim pazartesi 10-12 arası"),
    ("en", "kısa: next friday at 3pm", "next friday at 3pm"),
    ("en", "kısa: twenty one thousand dollars", "twenty one thousand dollars"),
    ("tr", "paragraf x20", TR_PARA * 20),
    ("en", "paragraf x20", EN_PARA * 20),
    ("tr", "yoğun tarih/saat x40", "yarın 5'te, cuma 10-12 arası, 3 ekim 2020, " * 40),
    ("tr", "düz yazı (eşleşme yok)", "bugün hava çok güzeldi ve parka gittik " * 75),
    ("tr", "rakam dizisi x400", " ".join(str(i % 30 + 1) for i in range(400))),
    ("tr", "'on iki' x50", " ".join(["on iki"] * 50)),
    ("tr", "'on iki' x100", " ".join(["on iki"] * 100)),
    ("en", "'twelve' x100", " ".join(["twelve"] * 100)),
    ("en", "'one hundred' x50", " ".join(["one hundred"] * 50)),
]


def best(text, lang, runs):
    out = []
    for _ in range(runs):
        t = time.perf_counter()
        parse(text, lang, REF)
        out.append(time.perf_counter() - t)
    return min(out)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parse("ısınma", "tr", REF), parse("warmup", "en", REF)
    results = {}
    for lang, name, text in CASES:
        first = best(text, lang, 1)
        runs = 1 if first > 2 else 3 if first > 0.2 else 15
        t = min(first, best(text, lang, runs - 1)) if runs > 1 else first
        results["%s | %s" % (lang, name)] = {"chars": len(text), "seconds": t}
        print("%-38s %6d kar  %9.2f ms" % ("%s | %s" % (lang, name), len(text), t * 1000), flush=True)
    if len(sys.argv) > 1:
        with open(sys.argv[1], "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
