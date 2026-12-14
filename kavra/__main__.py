import argparse
import json
import sys
from datetime import datetime

from . import available, parse


def main():
    ap = argparse.ArgumentParser(prog="kavra", description="Metinden yapılandırılmış veri çıkarır.")
    ap.add_argument("text")
    ap.add_argument("--lang", default="tr", help="dil kodu: %s" % ", ".join(available()))
    ap.add_argument("--ref", type=datetime.fromisoformat, help="referans zaman, ör. 2013-02-12T04:30")
    ap.add_argument("--dims", nargs="*", help="ör. time numeral duration")
    ap.add_argument("--latent", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")  # Windows konsolu cp1252 olabilir
    print(json.dumps(parse(a.text, a.lang, a.ref, a.dims, a.latent), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
