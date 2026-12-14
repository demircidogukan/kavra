# Katkı rehberi

Temel ilke: **yeni bir davranış, yeni bir kuraldır.** Motorda dile özgü bir `if` olmaz. Bir dilin ihtiyacı
genelleştirilebiliyorsa `dimensions/` altına bir fabrika olarak eklenir, ve diller onu veriyle çağırır.

## Kural nasıl yazılır

```python
from kavra.core.engine import Rule
from kavra.dimensions.numeral import int_between
from kavra.dimensions.time.build import T, tod

Rule("<hour> o'clock",                    # ad: hata mesajlarında ve okurken işe yarar
     [int_between(0, 23), r"o.?clock"],   # desen: regex (str) ve/veya Pred öğeleri; aralarında yalnız boşluk olabilir
     lambda ctx, n, m: tod(int(n.value.value)))   # üretim: eşleşen öğeleri alır, Token ya da None döndürür
```

- **Regex öğeleri** normalize edilmiş (küçük harfli) metne uygulanır. Kelime sınırı otomatik eklenir: `"on"`
  `"bonus"` içinde eşleşmez. Desenin ilk öğesi dışındaki bir regex isteğe bağlı olabilir: `r"(?:of )?"`.
- **Pred öğeleri** belirli bir boyuttaki token'ları seçer: `is_num(...)`, `int_between(1, 31)`, `is_ord()`,
  `is_dur`, `is_grain`, `is_time`, `not_latent`, `is_tod`, `is_pod`, `is_month`, `is_dow`, `form("monthday")`,
  `tp(lambda td: ...)`. Pred'ler `&` ve `|` ile birleşir. Kendi Pred'inizi yazmak için:
  `Pred("boyut", lambda node: ...)`.
- **Üretim** `None` döndürürse kural uygulanmamış sayılır. `ValueError`, `OverflowError` ve `ArithmeticError` de aynı
  anlama gelir; bu sayede örneğin `datetime(2013, 2, 30)` kuralı sessizce eler.
- **Latent token**, tek başına sonuç olarak gösterilmeyen ama başka kurallarda kullanılabilen bir token'dır: ek almış
  sayılar ("beşte"), çıplak saat ("5"), mevsimler. Örnek: `T(td, latent=True)`.
- Aynı kapsamdaki adaylardan önce tanımlanan kural kazanır. Belirsiz durumlarda sıralamayı buna göre yapın
  (TR'de `dd.mm` kuralı `hh.mm`'den önce gelir).

## Yeni dil eklemek

1. `kavra/langs/<kod>/` paketini oluşturun.
2. `__init__.py` içinde `LANGUAGE` tanımlayın:

```python
from ...core.language import DEFAULT_FORMATS, Language
from . import measures, numeral, time

LANGUAGE = Language(
    code="de", name="Deutsch",
    rules=tuple(numeral.rules + time.rules + measures.duration_rules + measures.measure_rules),
    normalize=str.lower,               # uzunluğu korumalı (indeksler orijinal metne denk gelir)
    formats=dict(DEFAULT_FORMATS),     # grain -> strftime
    holidays=(("Weihnachten", None, (12, 25)),),   # (ad, regex|None, (ay, gün) | [date] | yıl -> date(ler))
    suffix=r"(?:s)?",                  # özel gün adlarından sonra gelebilecek ekler
)
```

3. Kuralları fabrikalarla, veri vererek kurun. `langs/tr` ve `langs/en` iki farklı dil yapısı için birer örnektir:

| alan | fabrikalar |
|---|---|
| sayı | `numeral.multiply_rule`, `sum_rule`, `tens_units_rule`, `decimal_word_rule`, `negative_rule`, `magnitude_suffix_rule` |
| süre | `duration.unit_rule`, `composite_rule`, `approx_rules` |
| zaman | `build.grain_rules`, `instant_rules`, `dow_rules`, `month_rules`, `season_rules`, `pod_rules`, `holiday_rules`; anlam: `cycle`, `pin`, `intersect`, `in_duration`, `after_time`, `for_duration`, `nth_of`, `cycle_of`, `part_of`, `closest_to`, `interval`, `span_between` |
| ölçü | `measure.unit_rules`, `prefix_unit_rules`, `unit_on_measure_rules`, `subunit_rules`, `interval_rules`, `negate_rules`, `approx_rules`, `percentage_rules` |
| hesaplanan günler | `computed.nth_weekday`, `easter`, `eid_al_fitr`, `eid_al_adha`, `ramadan_start`, `shifted` |

4. Rakamlar, ISO tarihleri, saat dilimleri, para sembolleri ve kodları, e-posta, URL, telefon ve kart numaraları
   `langs/common.py` içinden otomatik gelir; bunları yeniden yazmayın.
5. `corpus.py` dosyasını ekleyin. Test kodu yazmanız gerekmez, çünkü `tests/test_corpus.py` her dilin corpus'unu
   kendisi bulur:

```python
from datetime import datetime
from ...corpus import at, between, number

REF = datetime(2013, 2, 12, 4, 30)
EXAMPLES = [
    (at(2013, 2, 13, grain="day"), ["morgen"]),
    (number(21), ["einundzwanzig"]),
]
NEGATIVE = [("morgenstern", ["time"])]
```

Paketin dışında tanımlanan bir dil `kavra.register(LANGUAGE)` ile de eklenebilir (bkz. `tests/test_api.py`).

## Testler

```powershell
python -m pytest tests
```

- `test_corpus.py`: her dilin örnekleri ve negatif örnekleri.
- `test_engine.py`: motor, kural doğrulama, normalize.
- `test_time_algebra.py`: takvim hesapları, çözümleme modları, kesişim.
- `test_api.py`: parametreler, özel günler, saat dilimi, harici dil kaydı, CLI.
- `test_performance.py`: uzun metinde süre ve doğrusallık.

Bir hata bulduğunuzda önce corpus'a başarısız bir örnek ekleyin, sonra kuralı düzeltin.
