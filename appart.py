"""Appartements à louer en Suisse, en direct sur flatfox.ch (interface publique, sans compte ni IA). logement.py lit les alertes reçues par mail."""
import re, urllib.parse

API = "https://flatfox.ch/api/v1"
ZONES = {"lausanne": (46.52, 6.63), "geneve": (46.20, 6.14), "nyon": (46.38, 6.24), "morges": (46.51, 6.50), "renens": (46.54, 6.59), "vevey": (46.46, 6.84), "montreux": (46.43, 6.91),
         "yverdon": (46.78, 6.64), "yverdon-les-bains": (46.78, 6.64), "fribourg": (46.80, 7.15), "bulle": (46.62, 7.06), "neuchatel": (46.99, 6.93), "la chaux-de-fonds": (47.10, 6.83),
         "sion": (46.23, 7.36), "sierre": (46.29, 7.53), "martigny": (46.10, 7.07), "monthey": (46.25, 6.95), "aigle": (46.32, 6.97), "delemont": (47.36, 7.34), "bienne": (47.14, 7.25),
         "berne": (46.95, 7.45), "zurich": (47.38, 8.54), "bale": (47.56, 7.59)}


def _get(chemin, params):
    import httpx
    r = httpx.get(API + chemin, params=params, timeout=20, headers={"Accept": "application/json", "Accept-Language": "fr", "User-Agent": "Jarvis (assistant personnel)"})
    r.raise_for_status()
    d = r.json()
    return d.get("results", []) if isinstance(d, dict) else d


def liens(ville, maxi):
    from toolbox import plain
    v = re.sub(r"[ ']+", "-", plain(ville))
    p = f"?pt={maxi}" if maxi else ""
    return f"Autres sites : https://www.immoscout24.ch/fr/appartement/louer/lieu-{v}{p} et https://www.homegate.ch/louer/appartement/lieu-{v}/liste-annonces"


def rent_search(ville: str, loyer_max: int = 0, pieces_min: float = 0, pieces_max: float = 0):
    from toolbox import plain
    cle, maxi = plain(ville).strip(), int(loyer_max or 0)
    if cle not in ZONES:
        return f"Je ne cherche en direct que dans les villes suisses ({', '.join(x.title() for x in list(ZONES)[:8])}…), monsieur."
    la, lo = ZONES[cle]
    q = {"south": la - .035, "north": la + .035, "west": lo - .05, "east": lo + .05, "offer_type": "RENT", "object_category": "APARTMENT", "max_count": 400}
    if maxi:
        q["max_price"] = maxi
    try:
        pins = _get("/pin/", q)
        pks = sorted({p["pk"] for p in pins if p.get("pk") and (not maxi or (p.get("price_display") or 0) <= maxi)}, reverse=True)[:120]
        ls = _get("/public-listing/", [("pk", k) for k in pks] + [("limit", 120)]) if pks else []
    except Exception as e:
        return f"flatfox.ch ne répond pas ({type(e).__name__}), je n'ai donc vérifié aucune annonce. {liens(ville, maxi)}"
    ok = []
    for x in ls:
        prix = x.get("rent_gross") or x.get("price_display") or 0
        try:
            pi = float(x.get("number_of_rooms") or 0)
        except (TypeError, ValueError):
            pi = 0
        if x.get("pk") in pks and x.get("offer_type") == "RENT" and x.get("object_category") == "APARTMENT" and x.get("price_unit", "monthly") == "monthly" and not x.get("reserved") \
                and 200 < prix < 20000 and (not maxi or prix <= maxi) and pi >= float(pieces_min or 0) and (not pieces_max or 0 < pi <= float(pieces_max)):
            ok.append((x.get("published") or "", prix, pi, x))
    if not ok:
        return f"Aucun appartement{f' à {maxi} francs ou moins' if maxi else ''} à {ville} sur flatfox.ch en ce moment, monsieur. {liens(ville, maxi)}"
    ok.sort(key=lambda t: t[0], reverse=True)
    def ligne(prix, pi, x):
        n = [f"{pi:g} pièce{'s' if pi >= 2 else ''}".replace(".", ",")] if pi else []
        n += [f"{x['surface_living']} m²"] if x.get("surface_living") else []
        n += [f"{prix} francs {'charges comprises' if x.get('rent_gross') else 'affichés'}", x.get("public_address") or x.get("city") or ville]
        n += ["durée limitée"] if x.get("is_temporary") else []
        n += ["prix anormalement bas, méfiance"] if prix < 500 else []
        return "- " + ", ".join(n) + "\n  https://flatfox.ch" + str(x.get("url") or f"/fr/flat/{x['pk']}/").removeprefix("https://flatfox.ch")
    nb = "Plus de " if len(pks) >= 120 else ""
    return (f"{nb}{len(ok)} appartement{'s' if len(ok) > 1 else ''} à {ville} et tout près{f', {maxi} francs au plus' if maxi else ''}, sur flatfox.ch, les plus récents :\n"
            + "\n".join(ligne(p, pi, x) for _, p, pi, x in ok[:6]) + f"\nNe versez rien avant la visite. {liens(ville, maxi)}")


SPECS = [("rent_search", "Cherche en direct des appartements à louer dans une ville suisse (flatfox.ch), avec loyer maximum en francs et nombre de pièces minimum. Pour les alertes reçues par mail : logement_status.",
          {"type": "object", "properties": {"ville": {"type": "string"}, "loyer_max": {"type": "integer"}, "pieces_min": {"type": "number"}, "pieces_max": {"type": "number"}}, "required": ["ville"]})]
FUNCS = {"rent_search": rent_search}
DANGEROUS = set()
