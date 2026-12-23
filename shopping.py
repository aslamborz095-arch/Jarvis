"""Comparateur de prix : le moins cher avec le meilleur rapport qualité-prix.

price_compare : cherche le produit sur AliExpress, Amazon, Temu, Cdiscount, leboncoin, Vinted, Back Market, Idealo, Ledenicheur
(recherches parallèles), relève les prix visibles, puis l'IA classe les offres (prix, fiabilité du site, neuf/occasion, délais) et
tranche pour la meilleure. Liens directs vers les annonces.
"""
import concurrent.futures as cf, re

SITES = {"AliExpress": "aliexpress.com", "Amazon": "amazon.fr", "Temu": "temu.com", "Cdiscount": "cdiscount.com",
         "leboncoin": "leboncoin.fr", "Vinted": "vinted.fr", "Back Market": "backmarket.fr", "Idealo": "idealo.fr",
         "Ledenicheur": "ledenicheur.fr", "Fnac": "fnac.com", "Decathlon": "decathlon.fr", "Leroy Merlin": "leroymerlin.fr"}
PRICE = re.compile(r"(\d{1,5}(?:[ .\u202f]\d{3})*(?:[,.]\d{1,2})?)\s?(?:€|EUR|euros?)", re.I)


def _search(q):
    try:
        from ddgs import DDGS
        return DDGS().text(q, max_results=5, region="fr-fr") or []
    except Exception:
        return []


def price_compare(product: str, budget: str = "", used: bool = True, sites: str = ""):
    key = lambda s: re.sub(r"[^a-z]", "", s.lower().replace(".com", "").replace(".fr", ""))
    asked = {key(s) for s in re.split(r"[,;/]| et ", sites or "") if key(s)}
    names = [n for n in SITES if key(n) in asked] or [n for n in SITES if used or n not in ("leboncoin", "Vinted", "Back Market")]
    queries = {n: f"{product} prix site:{SITES[n]}" for n in names}
    queries["web"] = f"{product} meilleur prix comparatif"
    with cf.ThreadPoolExecutor(8) as ex:
        res = dict(zip(queries, ex.map(_search, queries.values())))
    offers = []
    for site, items in res.items():
        for r in items:
            txt = f"{r.get('title', '')} {r.get('body', '')}"
            prices = [p for p in PRICE.findall(txt)][:2]
            offers.append(f"[{site}] {r.get('title', '')[:110]} | prix vus : {', '.join(prices) or '?'} | {r.get('href', '')}")
    if not offers:
        return "Aucun résultat (recherche web indisponible ?)."
    import evolve
    prompt = (f"Produit cherché : {product}" + (f" ; budget max {budget}" if budget else "") + ".\n"
              "Résultats bruts (prix relevés dans les extraits, parfois imprécis) :\n" + "\n".join(offers[:60]) +
              "\n\nEn français, court : 1) tableau texte des 5 meilleures offres réellement pertinentes (site, produit, prix, neuf/occasion, lien) "
              "triées par rapport qualité-prix ; 2) LE choix recommandé et pourquoi, en une phrase nette ; 3) un piège à éviter s'il y en a "
              "(faux prix, modèle différent, vendeur douteux). N'invente aucun prix : écris « voir le lien » si inconnu.")
    out = evolve._llm(prompt, 1500, fast=False) or ""
    return out.strip() or "\n".join(offers[:15])


S = {"type": "string"}
SPECS = [
    ("price_compare", "Compare les prix d'un produit sur AliExpress, Amazon, Temu, Cdiscount, leboncoin, Vinted, Back Market, Idealo… "
     "et recommande l'offre au meilleur rapport qualité-prix, avec liens. used=false pour du neuf seulement ; sites = liste facultative.",
     {"type": "object", "properties": {"product": S, "budget": S, "used": {"type": "boolean"}, "sites": S}, "required": ["product"]}),
]
FUNCS = {"price_compare": price_compare}
DANGEROUS = set()
