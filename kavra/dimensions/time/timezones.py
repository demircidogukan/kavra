"""Saat dilimi kısaltmaları (küçük harf, normalize edilmiş metne göre) -> UTC farkı (dakika)."""

ABBREVIATIONS = {
    "utc": 0, "gmt": 0, "wet": 0, "bst": 60, "cet": 60, "west": 60, "cest": 120, "eet": 120,
    "eest": 180, "trt": 180, "tsi": 180, "msk": 180, "gst": 240,
    "pkt": 300, "ist": 330, "ict": 420, "wib": 420, "hkt": 480, "sgt": 480, "awst": 480, "jst": 540,
    "kst": 540, "acst": 570, "aest": 600, "aedt": 660, "nzst": 720, "nzdt": 780,
    "est": -300, "edt": -240, "cst": -360, "cdt": -300, "mst": -420, "mdt": -360, "pst": -480,
    "pdt": -420, "akst": -540, "akdt": -480, "hst": -600, "brt": -180, "art": -180,
}
_NAMES = "|".join(sorted(ABBREVIATIONS, key=len, reverse=True))
# "gmt", "utc+3", "gmt-05:30", "(cet)"
REGEX = r"\(?(%s)(?:\s?([+-])(\d{1,2})(?::?(\d\d))?)?\)?" % _NAMES


def offset(m):
    """REGEX eşleşmesinden dakika cinsinden fark."""
    base = ABBREVIATIONS[m.group(1)]
    if m.group(2):
        delta = int(m.group(3)) * 60 + int(m.group(4) or 0)
        if delta > 14 * 60:
            raise ValueError("geçersiz saat dilimi farkı")
        base += delta if m.group(2) == "+" else -delta
    return base
