"""Comparateur de prix : le moins cher, avec un prix LU SUR LA PAGE du vendeur.

Avant le 24/12, une IA devinait le prix dans des extraits de recherche (Bambu Lab A1 Combo annoncée 1 099 € au lieu de ~400-500 €).
Maintenant : recherches → pages du bon modèle seulement → prix lu dans les données structurées du vendeur (JSON-LD, balises) → classement sans IA.
Les prix aperçus dans les extraits sont donnés à part, comme non vérifiés.
"""
import concurrent.futures as cf, html, ipaddress, json, re, unicodedata, urllib.parse

SITES = {"AliExpress": "aliexpress.com", "Amazon": "amazon.fr", "Temu": "temu.com", "Cdiscount": "cdiscount.com",
         "leboncoin": "leboncoin.fr", "Vinted": "vinted.fr", "Back Market": "backmarket.fr", "Idealo": "idealo.fr",
         "Ledenicheur": "ledenicheur.fr", "Fnac": "fnac.com", "Decathlon": "decathlon.fr", "Leroy Merlin": "leroymerlin.fr"}
USED = ("leboncoin", "Vinted", "Back Market")
PRICE = re.compile(r"(\d{1,3}(?:[ .\u202f\xa0]\d{3})+(?:,\d{1,2})?|\d{1,5}(?:[,.]\d{1,2})?)\s?(?:€|EUR\b|euros?\b)", re.I)
# mots qui changent le modèle : présents dans l'annonce mais pas dans la demande = autre produit
VARIANT = {"mini", "pro", "max", "plus", "ultra", "lite", "combo", "se", "air", "fe", "xl", "junior", "kids"}
ACCESS = {"coque", "housse", "etui", "buse", "buses", "plateau", "filament", "filaments", "compatible", "compatibles", "piece", "pieces", "support", "chargeur",
          "cable", "autocollant", "verre", "protection", "pour", "for", "nozzle", "hotend", "refill", "spare"}
LISTE = re.compile(r"/c/|/nav/|/search|/recherche|facettes|[?&](?:q|k|s|search|query)=|/s\?|/w-\d", re.I)
STOP = {"le", "la", "les", "un", "une", "des", "de", "du", "d", "l", "a", "au", "en", "et", "neuf", "neuve", "occasion", "prix"}
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:140.0) Gecko/20100101 Firefox/140.0", "Accept-Language": "fr-FR,fr;q=0.9"}


def _w(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return [x for x in re.findall(r"[a-z0-9]+", s)]


def same_product(asked, title):
    """Le titre parle-t-il bien de CE produit (ni autre modèle, ni accessoire) ?"""
    q, t = [x for x in _w(asked) if x not in STOP], _w(title)
    if not q or not all(x in t for x in q):
        return False
    # variante collée au nom : « A1 Mini Combo » n'est pas « A1 Combo », mais « A1 Combo + AMS Lite » l'est
    first, last = min(t.index(x) for x in q), max(t.index(x) for x in q)
    if (set(t[first:last + 2]) - set(q)) & VARIANT:
        return False
    # accessoire : « buse pour X » (le mot vient avant le produit) ; « X avec chargeur » reste le produit
    return not any(x in ACCESS for x in t[:first])


def _num(s):
    s = re.sub(r"[ \u202f\xa0]", "", str(s))
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(?:\.\d{3})+", s):
        s = s.replace(".", "")
    try:
        v = float(s)
        return v if 0.5 <= v < 100000 else None
    except ValueError:
        return None


def _offers(node, name=""):
    """Toutes les offres (nom, prix, devise, disponible) d'un bloc JSON-LD."""
    if isinstance(node, list):
        for x in node:
            yield from _offers(x, name)
    elif isinstance(node, dict):
        kind = str(node.get("@type", ""))
        name = html.unescape(str(node.get("name") or name)) if "Offer" not in kind or node.get("name") else name
        price = node.get("price") if node.get("price") not in (None, "") else node.get("lowPrice")
        if price not in (None, "") and ("Offer" in kind or "priceCurrency" in node):
            yield name, _num(price), str(node.get("priceCurrency") or ""), "OutOfStock" not in str(node.get("availability", ""))
        for k, v in node.items():
            if isinstance(v, (dict, list)) and k not in ("review", "aggregateRating", "breadcrumb", "isRelatedTo", "isSimilarTo", "shippingDetails"):
                yield from _offers(v, name)


def page_price(text, asked):
    """Prix affiché par la page, ou None. (prix, disponible)"""
    found = []
    for b in re.findall(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", text, re.S | re.I):
        try:
            found += list(_offers(json.loads(b.strip())))
        except ValueError:
            continue
    ok = [(p, d) for n, p, c, d in found if p and (c.upper() == "EUR" or not c and "€" in text) and same_product(asked, n)]
    if ok:
        return min(ok, key=lambda x: (not x[1], x[0]))
    title = html.unescape("".join(re.findall(r"<title[^>]*>(.*?)</title>", text, re.S | re.I)[:1]))
    if same_product(asked, title):
        cur = re.search(r'(?:product|og):price:currency"\s+content="([A-Z]{3})"', text)
        m = re.search(r'(?:product|og):price:amount"\s+content="([\d.,]+)"', text) or re.search(r'itemprop="price"[^>]*content="([\d.,]+)"', text)
        if m and (not cur or cur.group(1) == "EUR") and _num(m.group(1)):
            return _num(m.group(1)), "OutOfStock" not in text[:400000]
    return None


def _public(url):
    u = urllib.parse.urlsplit(url or "")
    if u.scheme != "https" or not u.hostname or "." not in u.hostname:
        return False
    try:
        ipaddress.ip_address(u.hostname)
        return False
    except ValueError:
        return not u.hostname.endswith((".local", ".internal", ".lan"))


def _read(url, asked):
    import httpx
    try:
        with httpx.stream("GET", url, timeout=9, follow_redirects=True, headers=UA) as r:
            if r.status_code != 200 or not _public(str(r.url)):
                return None
            buf = b""
            for c in r.iter_bytes():
                buf += c
                if len(buf) > 3_000_000:
                    break
        return page_price(buf.decode("utf-8", "replace"), asked)
    except Exception:
        return None


def _search(q):
    try:
        from ddgs import DDGS
        return DDGS().text(q, max_results=8, region="fr-fr") or []
    except Exception:
        return []


def _shop(url):
    h = (urllib.parse.urlsplit(url).hostname or "").removeprefix("www.")
    return next((n for n, d in SITES.items() if h == d or h.endswith("." + d)), h)


def _eur(v):
    return (f"{v:,.2f}".replace(",", " ").replace(".", ",") + " €").replace(",00 €", " €")


def price_compare(product: str, budget: str = "", used: bool = True, sites: str = ""):
    key = lambda s: re.sub(r"[^a-z]", "", s.lower().replace(".com", "").replace(".fr", ""))
    asked = {key(s) for s in re.split(r"[,;/]| et ", sites or "") if key(s)}
    names = [n for n in SITES if key(n) in asked]
    queries = [f"{product} site:{SITES[n]}" for n in names] or \
        [f"{product} prix €", f"acheter {product}", f"{product} site officiel boutique", f"{product} site:idealo.fr", f"{product} site:ledenicheur.fr",
         f"{product} site:amazon.fr", f"{product} site:aliexpress.com"] + ([f"{product} occasion site:leboncoin.fr"] if used else [])
    with cf.ThreadPoolExecutor(4) as ex:
        res = list(ex.map(_search, queries))
    pages, seen = [], set()
    for items in res:
        for r in items:
            url, title = r.get("href", ""), r.get("title", "")
            slug = urllib.parse.unquote(url.rstrip("/").rsplit("/", 1)[-1])      # titre coupé par le moteur : le nom est souvent dans l'adresse
            if url in seen or not _public(url) or not (same_product(product, title) or same_product(product, slug)):
                continue
            if not used and _shop(url) in USED:
                continue
            seen.add(url)
            pages.append((url, title, [v for v in map(_num, PRICE.findall(title + " " + r.get("body", ""))) if v]))
    if not pages:
        return f"Je n'ai trouvé aucune annonce qui corresponde exactement à « {product} », monsieur. Précisez la marque et le modèle."
    with cf.ThreadPoolExecutor(8) as ex:
        read = list(ex.map(lambda p: _read(p[0], product), pages[:16]))
    best = {}
    for (url, title, _), v in zip(pages, read):
        s = _shop(url)
        if LISTE.search(url):              # page de rayon : son « à partir de » vient d'un reconditionné ou d'un autre modèle
            continue
        if s.startswith("us."):           # boutique américaine : ne livre pas en France
            continue
        if v and (s not in best or (not v[1], v[0]) < (not best[s][1], best[s][0])):
            best[s] = (v[0], v[1], url)
    ok = sorted(best.items(), key=lambda kv: (not kv[1][1], kv[1][0]))
    mids = sorted(v[0] for _, v in ok)
    mid = mids[len(mids) // 2] if mids else 0
    out = []
    if ok:
        good = [(s, v) for s, v in ok if v[1] and (len(ok) < 2 or v[0] >= mid * 0.6)] or ok      # prix trop beau pour être vrai : pas recommandé
        s, v = good[0]
        out.append(f"{product} : le moins cher vérifié est {_eur(v[0])} chez {s}" + ("" if v[1] else " (en rupture)") + f". {v[2]}")
        out += [f"- {s2} : {_eur(v2[0])}{'' if v2[1] else ' (rupture)'}{' (prix anormalement bas, méfiance)' if len(ok) >= 2 and v2[0] < mid * 0.6 else ''} {v2[2]}"
                for s2, v2 in ok if s2 != s][:5]
        m = re.search(r"\d+(?:[.,]\d+)?", budget or "")
        if m and _num(m.group(0)) and v[0] > _num(m.group(0)):
            out.append(f"Au-dessus de votre budget de {_eur(_num(m.group(0)))}.")
        out.append("Prix lus sur les pages des vendeurs, livraison non comprise.")
    else:
        out.append(f"Aucun prix vérifié pour « {product} » : les sites bloquent la lecture. À ouvrir :")
    vus = [(_shop(u), p, u) for u, _, p in pages if p and _shop(u) not in best]
    if vus:
        out.append("Aperçus dans la recherche, non vérifiés : " + " ; ".join(f"{s} {_eur(p[0])}" + ("" if ok else f" {u}") for s, p, u in vus[:4]) + ".")
    elif not ok:
        out += [f"- {_shop(u)} : {u}" for u, _, _ in pages[:5]]
    return "\n".join(out)


S = {"type": "string"}
SPECS = [
    ("price_compare", "Compare les prix d'un produit précis (marque + modèle) chez les vendeurs et donne le moins cher, avec liens. Prix lus sur les pages. "
     "used=false pour du neuf seulement ; sites = liste facultative (AliExpress, Amazon, leboncoin…).",
     {"type": "object", "properties": {"product": S, "budget": S, "used": {"type": "boolean"}, "sites": S}, "required": ["product"]}),
]
FUNCS = {"price_compare": price_compare}
DANGEROUS = set()
