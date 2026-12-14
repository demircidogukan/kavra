"""Aday token'lardan sonuç seçimi.

Sıra: daha uzun > latent olmayan > daha basit parse (az kural) > önce tanımlanmış kural.
Örtüşen adaylardan yalnız en iyisi kalır; birebir aynı aralığı kaplayan farklı boyutlar
("2014": sayı ve yıl) birlikte döner. Değer çözümlemesi (ör. tarih hesabı) tembeldir:
yalnız seçilebilecek adaylar için yapılır; çözülemeyen aday elenir ve sıradaki denenir.
"""


def winners(nodes, resolve):
    """nodes: aday Node'lar, resolve: Node -> değer | None. Dönüş: [(Node, değer)] metin sırasıyla."""
    ordered = sorted(nodes, key=lambda n: (-(n.end - n.start), n.latent, n.size, n.prio))
    chosen = []
    for n in ordered:
        if all(_compatible(n, m) for m, _ in chosen):
            v = resolve(n)
            if v is not None:
                chosen.append((n, v))
    return sorted(chosen, key=lambda c: (c[0].start, c[0].dim))


def _compatible(n, m):
    if n.end <= m.start or m.end <= n.start:
        return True
    return n.start == m.start and n.end == m.end and n.dim != m.dim
