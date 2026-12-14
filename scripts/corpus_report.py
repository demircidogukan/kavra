"""Corpus raporu: her örnek için girdi, beklenen ve gerçek çıktı.  python scripts/corpus_report.py [çıktı.html]"""
import html
import importlib
import json
import pkgutil
import sys

from kavra import langs, parse
from kavra.corpus import check


def short(v):
    """Çıktı değerinin okunur özeti."""
    if v.get("type") == "interval":
        f, t = v.get("from", {}), v.get("to", {})
        side = lambda x: x.get("formatted") or "%s %s" % (x.get("value"), x.get("unit", "")) if x else "…"
        return "%s → %s" % (side(f), side(t))
    for k in ("formatted", "value"):
        if k in v:
            return "%s%s" % (v[k], (" " + v["unit"]) if "unit" in v else "")
    return json.dumps(v, ensure_ascii=False)


def rows():
    for code in sorted(m.name for m in pkgutil.iter_modules(langs.__path__) if m.ispkg):
        mod = importlib.import_module("kavra.langs.%s.corpus" % code)
        for (dim, want), samples in mod.EXAMPLES:
            for s in samples:
                out = parse(s, code, mod.REF)
                err = check(parse, code, mod.REF, (dim, want), s)
                yield code, dim, s, json.dumps(want, ensure_ascii=False), out, err
        for s, dims in mod.NEGATIVE:
            out = parse(s, code, mod.REF, dims)
            yield code, "negatif" + (" (%s)" % ",".join(dims) if dims else ""), s, "sonuç yok", out, \
                None if not out else "sonuç verdi"


def render(items):
    trs, ok = [], 0
    for code, dim, s, want, out, err in items:
        ok += err is None
        got = "<br>".join("<b>%s</b> [%s] %s%s" % (html.escape(r["body"]), r["dim"], html.escape(short(r["value"])),
                                                     " <i>(latent)</i>" if r["latent"] else "") for r in out) or "—"
        trs.append('<tr class="%s"><td>%s</td><td>%s</td><td>%s</td><td class="w">%s</td><td>%s</td><td>%s</td></tr>' % (
            "ok" if err is None else "bad", code, dim, html.escape(s), html.escape(want), got,
            "✓" if err is None else "✗ " + html.escape(err)))
    return """<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8"><title>Corpus raporu</title><style>
body{font:14px system-ui,sans-serif;margin:16px;color:#222}table{border-collapse:collapse;width:100%%}
td,th{border-bottom:1px solid #ddd;padding:4px 6px;text-align:left;vertical-align:top}th{position:sticky;top:0;background:#f4f4f4}
.w{font:12px monospace;color:#555;max-width:340px;word-break:break-word}.bad{background:#fde8e8}
input,select{font:inherit;padding:4px;margin-right:8px}</style></head><body>
<h2>Corpus raporu — %d/%d geçti</h2>
<p>Referans zaman: 12.02.2013 Salı 04:30. "Beklenen", sonucun içermesi gereken alanlardır; "Çıktı", parse'ın tüm
sonuçlarıdır (latent olmayanlar).</p>
<input id="q" placeholder="ara…" oninput="f()"><select id="l" onchange="f()"><option value="">tüm diller</option>
<option>tr</option><option>en</option></select><label><input type="checkbox" id="b" onchange="f()">yalnız başarısız</label>
<table><thead><tr><th>Dil</th><th>Boyut</th><th>Girdi</th><th>Beklenen</th><th>Çıktı</th><th>Durum</th></tr></thead>
<tbody id="t">%s</tbody></table><script>
function f(){const q=document.getElementById('q').value.toLowerCase(),l=document.getElementById('l').value,
b=document.getElementById('b').checked;for(const r of document.getElementById('t').rows){
r.hidden=(q&&!r.textContent.toLowerCase().includes(q))||(l&&r.cells[0].textContent!==l)||(b&&!r.classList.contains('bad'))}}
</script></body></html>""" % (ok, len(trs), "\n".join(trs))


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "corpus_report.html"
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(render(rows()))
    print(path)
