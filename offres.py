"""Offres d'emploi en direct sur jobup.ch (Suisse romande) : lecture de la page publique de recherche, sans IA ni compte.

emploi.py lit les alertes reçues par mail ; ici, une vraie recherche : « offres d'agent de sécurité à Lausanne ».
"""
import html, re, urllib.parse

BASE = "https://www.jobup.ch"
SUISSE = {"geneve", "lausanne", "fribourg", "neuchatel", "sion", "martigny", "sierre", "monthey", "montreux", "vevey", "nyon", "morges", "renens", "yverdon", "yverdon-les-bains",
          "la chaux-de-fonds", "delemont", "bienne", "berne", "bulle", "aigle", "gland", "carouge", "meyrin", "vernier", "vaud", "valais", "jura", "suisse", "suisse romande", "visp", "viege", "brigue"}
SECU = re.compile(r"securite|surete|surveill|gardien|vigile|patrouill|ssiap|protection|convoyeur|portier")
TERRAIN = re.compile(r"agent|garde|gardien|surveillant|vigile|patrouill|assistant|convoyeur|portier|collaborat|intervention")
AUTRE = re.compile(r"ingenieur|chef.{0,3} de projet|informatique|cyber|\bit\b|hygiene|environnement|juriste|consultant|technicien|commercial|donnees|data|apprenti|proprete|cuisine|policier")


def _page(metier, ville):
    import httpx
    u = f"{BASE}/fr/emplois/?" + urllib.parse.urlencode({"term": metier, "location": "" if ville.lower().startswith("suisse") else ville}, quote_via=urllib.parse.quote)
    r = httpx.get(u, timeout=20, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:140.0) Gecko/20100101 Firefox/140.0", "Accept-Language": "fr-CH,fr;q=0.9"})
    r.raise_for_status()
    return u, r.text


def lire(page):
    """[{titre, lieu, taux, contrat, entreprise, quand, url}] depuis le HTML."""
    out = []
    for m in re.finditer(r'<a\b[^>]*href="(/fr/emplois/detail/[0-9a-f-]{36}/)"[^>]*>(.*?)</a>', page, re.S):
        t = re.sub(r"(?s)<(svg|button)\b.*?</\1>", "\n", m.group(2))
        ls = [" ".join(html.unescape(x).split()) for x in re.sub(r"<[^>]+>", "\n", t).split("\n")]
        ls = [x for x in ls if x.strip(" :")]          # « Lieu de travail » et « : » sont dans deux balises
        lab = {k: next((i for i, x in enumerate(ls) if x.startswith(k)), -1) for k in ("Lieu de travail", "Taux d'activité", "Type de contrat")}
        if lab["Lieu de travail"] < 1:
            continue
        val = lambda k: ls[lab[k] + 1] if 0 <= lab[k] < len(ls) - 1 else ""
        fin = max(lab.values()) + 2
        soc = next((x for x in ls[fin:] if x not in ("Sans lettre de motivation", "Mis en avant", "Candidature simplifiée", "Offre pertinente ?")), "")
        o = {"titre": ls[lab["Lieu de travail"] - 1], "quand": ls[0] if lab["Lieu de travail"] > 1 else "", "lieu": val("Lieu de travail"), "taux": val("Taux d'activité"),
             "contrat": val("Type de contrat"), "entreprise": soc, "url": BASE + m.group(1)}
        if o["url"] not in [x["url"] for x in out]:
            out.append(o)
    return out


def pertinente(titre, metier):
    from toolbox import plain, _stems
    t = plain(titre)
    if SECU.search(plain(metier)):
        return bool(SECU.search(t) and TERRAIN.search(t) and not AUTRE.search(t))
    return bool(set(_stems(metier)) & set(_stems(titre)))


def job_search(metier: str = "", ville: str = "Suisse romande"):
    from toolbox import plain
    metier, ville = metier.strip() or "agent de sécurité", (ville or "Suisse romande").strip()
    ville = {"geneve": "Genève", "neuchatel": "Neuchâtel", "delemont": "Delémont", "viege": "Viège"}.get(plain(ville), ville)
    de = "d'" if plain(metier)[:1] in "aeiouh" else "de "
    if plain(ville) not in SUISSE:
        u = "https://candidat.francetravail.fr/offres/recherche?motsCles=" + urllib.parse.quote(f"{metier} {ville}")
        return f"Je ne lis en direct que les offres suisses, monsieur. Pour {ville}, France Travail : {u}"
    try:
        u, page = _page(metier, ville)
    except Exception as e:
        return f"jobup.ch ne répond pas ({type(e).__name__}). Réessayez plus tard : {BASE}/fr/emplois/"
    tout = lire(page)
    ok = [o for o in tout if pertinente(o["titre"], metier)]
    if not ok:
        return f"Aucune offre {de}{metier} à {ville} parmi les premières de jobup.ch, monsieur. Recherche complète : {u}"
    ls = [f"- {o['titre']}, {o['entreprise'] or 'entreprise non précisée'}, {o['lieu']}" + (f", {o['taux']}" if o["taux"] else "") + (f", {o['contrat'].lower()}" if o["contrat"] else "")
          + (f" ({o['quand'].lower()})" if o["quand"] else "") + f"\n  {o['url']}" for o in ok[:6]]
    return f"{len(ok)} offre{'s' if len(ok) > 1 else ''} {de}{metier} à {ville}, sur jobup.ch :\n" + "\n".join(ls) + f"\nRecherche complète : {u}"


S = {"type": "string"}
SPECS = [("job_search", "Cherche des offres d'emploi en direct en Suisse romande (jobup.ch) par métier et ville. Pour les alertes reçues par mail : emploi_status.",
          {"type": "object", "properties": {"metier": S, "ville": S}, "required": ["ville"]})]
FUNCS = {"job_search": job_search}
DANGEROUS = set()
