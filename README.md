# kavra

*Serbest metni kavrar.* [Duckling](https://github.com/facebook/duckling)'den esinlenen, kural tabanlı bir Python kütüphanesi:
metinden tarih/saat, sayı, süre, para, ölçü,
yüzde, e-posta, URL, telefon ve kredi kartı numarası çıkarır. Bağımlılığı yoktur (Python 3.10+).
Hazır gelen diller **Türkçe** (`tr`) ve **İngilizce** (`en`). Yeni dil eklemek için motoru değiştirmeniz gerekmez:
bkz. [CONTRIBUTING.md](CONTRIBUTING.md).

```python
from kavra import parse

parse("on on iki iki bin üç")[0]["value"]["formatted"]            # '10.12.2003'
parse("yarın akşam saat yedide 150 lira")                          # zaman + para
parse("next friday at 3pm for 2 hours", lang="en")                 # aralık
```

```powershell
python -m kavra "yarın akşam saat yedide" --ref 2013-02-12T04:30
```

## API

`parse(text, lang="tr", ref=None, dims=None, latent=False, holidays=None)` bir sonuç listesi döndürür. Her sonuç
`{body, start, end, dim, latent, value}` biçimindedir; `start` ve `end` orijinal metindeki konumlardır.

| parametre | anlamı |
|---|---|
| `lang` | dil kodu; `kavra.available()` mevcut dilleri listeler |
| `ref` | göreli ifadelerin referans zamanı (varsayılan şimdi). Saat dilimli `datetime` verilirse çıktı o dilimde olur |
| `dims` | istenen boyutlar (`kavra.DIMENSIONS`); bilinmeyen bir boyut `ValueError` verir |
| `latent` | tek başına belirsiz sonuçları da döndürür ("akşam", "yaz", "summer") |
| `holidays` | özel günler (aşağıda) |

Zaman değerleri `{"type": "value", "value", "grain", "formatted"}` ya da
`{"type": "interval", "from", "to"}` biçimindedir. Aralığın bir ucu açık olabilir ("yarından itibaren" → yalnız
`from`). Özel günlerde ayrıca `holiday` alanı bulunur. `formatted` alanı dilin biçimini kullanır: TR `gg.aa.yyyy ss:dd`,
EN `mm/dd/yyyy hh:mm AM`.

**Boyutlar:** `time`, `numeral`, `ordinal`, `duration`, `amount-of-money`, `distance`, `volume`, `quantity`,
`temperature`, `percentage`, `email`, `url`, `phone-number`, `credit-card-number`.

## Özel günler

Yerleşik günlerin yanında kendi günlerinizi verebilirsiniz. Dilin ekleri ("bayramında", "doğum günümde"),
"geçen/bu/gelecek" ve "saat 10" gibi birleşimler bu günlerle de çalışır. Aynı adlı bir yerleşik gün varsa
sizin verdiğiniz kullanılır.

```python
from datetime import date
parse("kurban bayramında saat 10", holidays={
    "doğum günüm": (5, 14),                                          # her yıl aynı gün
    "kurban bayramı": [date(2026, 5, 27), date(2027, 5, 16)],        # resmi takvimdeki tarihler
    "maaş günü": lambda y: [date(y, m, 15) for m in range(1, 13)],   # yıl -> tarih(ler)
})
```

Yerleşik günler:
- **TR:** resmi bayramlar; Ramazan ve Kurban Bayramı ile arifeleri; Ramazan ayı (aralık olarak); Anneler Günü ve
  Babalar Günü.
- **EN:** Christmas, Easter, Thanksgiving, Memorial Day, MLK Day, Labor Day, Black Friday, Eid ve diğerleri.

Hicri tarihler 1950–2050 arası için Duckling'in gözleme dayalı tablolarından gelir. Bu aralığın dışında aritmetik
hicri takvim kullanılır; o durumda sonuç ±1-2 gün sapabilir.

## Neler anlaşılır (örnekler)

| | Türkçe | English |
|---|---|---|
| sözlü / sayısal tarih | `on on iki iki bin üç`, `10.12.03`, `aralığın 10'unda`, `02/2013` | `march 3rd 2015`, `3/3/15`, `2014q3` |
| saat | `beşi on geçe`, `beşe çeyrek var`, `akşam beşte`, `15:30:45`, `saat 3 GMT` | `quarter past 3pm`, `10 to 4pm`, `noon` |
| göreli | `öbür salı`, `iki salı önce`, `10 dakikaya`, `haftaya salı` | `tuesday after next`, `2 sundays ago`, `in 5` |
| dönem parçası | `ay sonunda`, `mart ortalarında`, `yılın başında`, `ayın ilk yarısı` | `end of the month`, `mid march`, `late march` |
| aralık / yön | `yarın 10-12 arası`, `yarından itibaren`, `cumaya kadar`, `ay sonuna kadar` | `between 2 and 4pm`, `since tomorrow`, `by friday` |
| süre boyunca | `saat 15'ten itibaren 2 saat boyunca`, `hafta boyunca`, `haftanın geri kalanı` | `3pm for 2 hours`, `rest of the week` |
| diğer | `en kısa sürede`, `5 ekime en yakın pazartesi`, `yarın sabah erken` | `asap`, `the closest monday to oct 5th`, `tonight` |
| para | `100 lira 75 kuruş`, `100-200 lira`, `50 dolardan fazla` | `$10.25`, `between 10 and 20 dollars`, `over $50` |
| ölçü | `3 km'den fazla`, `2 kilo`, `3 su bardağı`, `33 cl`, `sıfırın altında 2°` | `5 miles or more`, `2 tbsp`, `8 oz`, `37 C` |
| yüzde | `yüzde 20`, `%12,5` | `20 percent`, `12.5%` |
| iletişim | `0532 123 45 67`, `ali@ornek.com`, `www.ornek.com`, kredi kartı (Luhn kontrollü) | aynı |

Testlerin tamamı `kavra/langs/<dil>/corpus.py` dosyalarındadır. Çalıştırmak için: `python -m pytest tests`.

## Mimari

```
kavra/
  core/          motor (chart parser), sıralama, Language / kayıt, Context
  dimensions/    dilden bağımsız anlam: sayı, süre, ölçü, iletişim, zaman cebiri (time/)
  langs/common   her dile eklenen evrensel kurallar (rakamlar, ISO tarih, saat dilimi, para sembolleri, e-posta...)
  langs/tr, en   dile özgü kurallar + corpus
  corpus.py      corpus beklenti yardımcıları
```

- **Kural:** bir desen ve bir üretim fonksiyonu. Desen, regex'lerden ve `Pred`'lerden (bir boyuttaki token üzerinde
  koşul) oluşur. Kurallar sabit noktaya kadar birleştirilir; tıpkı Duckling'deki gibi.
- **Hız:** semi-naive değerlendirme kullanılır: ilk turdan sonra eşleşmeler yalnız bir önceki turun yeni token'larından
  başlatılır (sola geri, sağa ileri genişletilir) ve yeni boyutlara dokunmayan kurallar atlanır. Token'lar boyuta,
  başlangıca ve bitişe göre indekslenir. İlk öğesi regex olan desenler tek bir C taraması ile bulunur. Sonuçlar yalnız
  seçilen adaylar için hesaplanır (lazy). Aynı zamanı iki kez söyleyen kesişimler ("5 ekim 5 ekim") reddedilir; tekrar
  eden metinde aday patlamasını bu önler. Yaklaşık 3.500 karakterlik bir metin 0,08–0,12 saniyede işlenir ve süre metin
  uzunluğuyla doğrusal artar. Bu `tests/test_performance.py` ile korunur. Ölçüm için: `python benchmarks/bench.py`.

## Duckling'den bilinçli farklar

- Sıralayıcı naive-Bayes değil, kurala dayalıdır. Öncelik sırası: kapsamı uzun olan, latent olmayan, daha az
  parçadan oluşan, kural sırası önce gelen.
- `<zaman>dan itibaren <süre> boyunca` yarı açık bir aralık verir ve süre birebir korunur. Duckling bunu kapalı aralık
  olarak verir; örneğin "10 gün boyunca" 11 gün olur.
- TR "ay sonu" ve "yıl sonu" EN'deki gibi birer aralıktır: ayın 21'inden ay sonuna, eylülden yıl sonuna.
- "by <dönem>" / "<dönem>e kadar" belirsiz olduğu için yalnız anlık zamanlarla çalışır. Dönemler için
  "by the end of" / "sonuna kadar" kullanılır.
- Belirsiz kısaltmalar alınmadı: TR'de `ara` (Aralık), sayıdan sonra `m` (milyon); EN'de tek başına `in` (inç).
  Belirsiz saat dilimi kısaltmaları da (IST, CST...) desteklenmez.
- M.Ö./M.S. tarihleri desteklenmez, çünkü Python `datetime` 1. yıldan önceyi gösteremez.
