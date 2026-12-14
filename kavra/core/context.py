from dataclasses import dataclass
from datetime import datetime, tzinfo

# Dışarıya döndürülen boyutlar. "time-grain" gibi iç boyutlar burada yok.
DIMENSIONS = ("amount-of-money", "credit-card-number", "distance", "duration", "email", "numeral",
              "ordinal", "percentage", "phone-number", "quantity", "temperature", "time", "url", "volume")


@dataclass(frozen=True)
class Context:
    ref: datetime        # naive; tz'deki yerel saat
    tz: tzinfo | None    # None ise sistem saat dilimi varsayılır (yalnız saat dilimi dönüşümlerinde)
    lang: object         # Language
    text: str = ""       # orijinal (normalize edilmemiş) metin: e-posta, URL gibi değerler buradan alınır
