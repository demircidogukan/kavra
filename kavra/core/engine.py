"""Duckling tarzı chart parser.

Bir kural (Rule) bir desen ve bir üretim fonksiyonundan oluşur. Desen öğeleri:
  * str  -> regex (normalize edilmiş metinde, kelime sınırına saygılı eşleşir)
  * Pred -> daha önce üretilmiş bir token'ı (Node) kabul eden predicate; hangi boyutlara
            baktığını beyan eder, motor yalnız o boyutların token'larını dener.
Ardışık öğeler arasında yalnız boşluk olabilir. Üretim fonksiyonu `prod(ctx, *items)` bir Token
ya da None döndürür; regex öğeleri re.Match, diğerleri Node olarak gelir.

Kurallar sabit noktaya kadar uygulanır. Yarı-naif değerlendirme: ilk turdan sonra yalnız bir önceki
turda üretilmiş en az bir token içeren eşleşmeler denenir ve bu token'ların boyutlarına bakmayan
kurallar hiç çalıştırılmaz.
"""
import re
from collections import defaultdict
from dataclasses import dataclass

# Eşleşmenin son karakteri, sonraki karakterle aynı sınıfta (harf-harf, rakam-rakam) olamaz.
_END_GUARD = r"(?!(?<=[^\W\d_])[^\W\d_])(?!(?<=\d)\d)"
# Kuraldan beklenen ve "eşleşme yok" anlamına gelen hatalar (geçersiz tarih vb.). Diğerleri yükselir.
_NO_MATCH_ERRORS = (ValueError, OverflowError, ArithmeticError)
MAX_PASSES = 50


@dataclass(frozen=True)
class Token:
    dim: str
    value: object
    latent: bool = False


@dataclass(frozen=True, eq=False)   # kimlik eşitliği: chart zaten (dim, aralık, değer) ile tekilleştirir
class Node:
    dim: str
    value: object
    start: int
    end: int
    latent: bool = False
    size: int = 1   # parse ağacındaki kural uygulaması sayısı (küçük = daha basit)
    prio: int = 0   # üreten kuralın sırası (eşitlikte önce gelen kazanır)


class Pred:
    """Token predicate'i. dims: bakılan boyutlar; test: Node -> bool (varsayılan: hepsi)."""
    __slots__ = ("dims", "test")

    def __init__(self, dims, test=None):
        self.dims = frozenset((dims,) if isinstance(dims, str) else dims)
        self.test = test

    def __call__(self, node):
        return node.dim in self.dims and (self.test is None or self.test(node))

    def __and__(self, other):
        return Pred(self.dims & other.dims, lambda n: self(n) and other(n))

    def __or__(self, other):
        return Pred(self.dims | other.dims, lambda n: self(n) or other(n))


def dim(*names):
    return Pred(names)


class Rule:
    __slots__ = ("name", "pattern", "prod", "pred_dims", "pred_at")

    def __init__(self, name, pattern, prod):
        if not pattern:
            raise ValueError("kural %r: boş desen" % name)
        self.name = name
        self.pattern = tuple(_compile(name, p) for p in pattern)
        self.prod = prod
        self.pred_dims = frozenset().union(*(p.dims for p in self.pattern if isinstance(p, Pred)))
        self.pred_at = tuple(k for k, p in enumerate(self.pattern) if isinstance(p, Pred))

    def __repr__(self):
        return "Rule(%r)" % self.name


def _compile(name, item):
    if isinstance(item, str):
        return re.compile("(?:%s)%s" % (item, _END_GUARD))
    if isinstance(item, Pred):
        return item
    raise TypeError("kural %r: desen öğesi regex (str) ya da Pred olmalı, %r geldi" % (name, item))


def _cls(c):
    return 1 if c.isalpha() else 2 if c.isdigit() else 0


class Parser:
    def __init__(self, text, rules, ctx):
        self.text = text
        self.rules = rules
        self.ctx = ctx
        self.chart = {}
        self.by_start = defaultdict(list)
        self.by_end = defaultdict(list)
        self.by_dim = defaultdict(list)
        self._rx_at_cache = {}
        self._rx_all_cache = {}
        self._rx_end_cache = {}
        self._starts = [i for i, c in enumerate(text)
                        if not c.isspace() and (i == 0 or _cls(text[i - 1]) in (0,) or _cls(text[i - 1]) != _cls(c))]
        self._start_set = set(self._starts)
        # _next_solid[i]: i'den itibaren ilk boşluk olmayan konum
        nxt, j = [0] * (len(text) + 1), len(text)
        for i in range(len(text), -1, -1):
            if i < len(text) and not text[i].isspace():
                j = i
            nxt[i] = j
        self._next_solid = nxt
        # _gap_start[i]: i'den geriye doğru boşlukların başladığı konum (i'den önce biten öğeler [_gap_start[i], i] aralığında biter)
        gap, j = [0] * (len(text) + 1), 0
        for i in range(len(text) + 1):
            if i == 0 or not text[i - 1].isspace():
                j = i
            gap[i] = j
        self._gap_start = gap

    def _rx_at(self, rx, i):
        key = (rx, i)
        if key not in self._rx_at_cache:
            # boş eşleşme yalnız desenin ilk öğesi olmayan isteğe bağlı regex'lerde geçerlidir ("(?:of )?")
            self._rx_at_cache[key] = rx.match(self.text, i) if i in self._start_set or i == len(self.text) else None
        return self._rx_at_cache[key]

    def _rx_all(self, rx):
        if rx not in self._rx_all_cache:
            # search() her konumu C içinde dener: rx.match'i her kelime başında Python'dan çağırmaktan çok hızlı
            found, p, n = [], 0, len(self.text)
            while p <= n and (m := rx.search(self.text, p)):
                q = m.start()
                if q in self._start_set and m.end() > q:
                    found.append(m)
                p = q + 1
            self._rx_all_cache[rx] = found
        return self._rx_all_cache[rx]

    def _rx_by_end(self, rx):
        if rx not in self._rx_end_cache:
            d = defaultdict(list)
            for m in self._rx_all(rx):
                d[m.end()].append(m)
            self._rx_end_cache[rx] = d
        return self._rx_end_cache[rx]

    def _match(self, pattern, k, pos, acc):
        """pattern[k:] öğelerini pos'tan itibaren ileriye doğru eşler."""
        if k == len(pattern):
            yield acc
            return
        item = pattern[k]
        if isinstance(item, re.Pattern):
            if k == 0:
                cands = self._rx_all(item)
            else:
                m = self._rx_at(item, self._next_solid[pos])
                cands = (m,) if m else ()
            for m in cands:
                yield from self._match(pattern, k + 1, m.end(), acc + [m])
            return
        if k == 0:
            cands = [n for d in item.dims for n in self.by_dim.get(d, ())]
        else:
            cands = self.by_start.get(self._next_solid[pos], ())
        for n in cands:
            if item(n):
                yield from self._match(pattern, k + 1, n.end, acc + [n])

    def _match_back(self, pattern, k, start, acc, fresh):
        """pattern[:k+1] öğelerini start'ta bitecek şekilde geriye doğru eşler; yeni token kullanmaz
        (her eşleşme, içindeki ilk yeni token'dan bir kez üretilsin diye)."""
        if k < 0:
            yield acc[::-1]
            return
        item = pattern[k]
        ends = range(self._gap_start[start], start + 1)
        if isinstance(item, re.Pattern):
            by_end = self._rx_by_end(item)
            for e in ends:
                for m in by_end.get(e, ()):
                    yield from self._match_back(pattern, k - 1, m.start(), acc + [m], fresh)
            if k > 0:   # isteğe bağlı regex boş eşleşebilir (ileri eşlemedeki gibi, ilk öğe hariç)
                m = self._rx_at(item, start)
                if m and m.end() == start:
                    yield from self._match_back(pattern, k - 1, start, acc + [m], fresh)
            return
        for e in ends:
            for n in self.by_end.get(e, ()):
                if n not in fresh and item(n):
                    yield from self._match_back(pattern, k - 1, n.start, acc + [n], fresh)

    def _matches(self, rule, new):
        """İlk turda tüm eşleşmeler; sonra yalnız en az bir yeni token içerenler, yeni token'dan başlayarak."""
        pattern = rule.pattern
        if new is None:
            yield from self._match(pattern, 0, 0, [])
            return
        fresh = new.nodes
        for j in rule.pred_at:
            item = pattern[j]
            for d in item.dims & new.by_dim.keys():
                for n in new.by_dim[d]:
                    if item(n):
                        for left in self._match_back(pattern, j - 1, n.start, [], fresh):
                            for right in self._match(pattern, j + 1, n.end, []):
                                yield left + [n] + right

    def _apply(self, fresh):
        new = []
        for prio, rule in enumerate(self.rules):
            if fresh is not None and not (rule.pred_dims & fresh.by_dim.keys()):
                continue
            for items in list(self._matches(rule, fresh)):
                try:
                    tok = rule.prod(self.ctx, *items)
                except _NO_MATCH_ERRORS:
                    tok = None
                if tok is None:
                    continue
                if not isinstance(tok, Token):
                    raise TypeError("kural %r Token ya da None döndürmeli, %r döndürdü" % (rule.name, tok))
                first, last = items[0], items[-1]
                start = first.start() if isinstance(first, re.Match) else first.start
                end = last.end() if isinstance(last, re.Match) else last.end
                key = (tok.dim, start, end, tok.value, tok.latent)
                if key not in self.chart:
                    size = 1 + sum(i.size for i in items if isinstance(i, Node))
                    node = Node(tok.dim, tok.value, start, end, tok.latent, size, prio)
                    self.chart[key] = node
                    new.append(node)
        return new

    def run(self):
        new = self._apply(None)
        for _ in range(MAX_PASSES):
            if not new:
                break
            for n in new:
                self.by_start[n.start].append(n)
                self.by_end[n.end].append(n)
                self.by_dim[n.dim].append(n)
            new = self._apply(_Fresh(new))
        return list(self.chart.values())


class _Fresh:
    """Bir önceki turda üretilmiş token'lar: kimlik kümesi + boyuta göre."""
    __slots__ = ("nodes", "by_dim")

    def __init__(self, nodes):
        self.nodes = set(nodes)
        self.by_dim = defaultdict(list)
        for n in nodes:
            self.by_dim[n.dim].append(n)
