"""Vie pratique sans IA ni clé : prix des carburants (données officielles), cinéma du jour à Tours, jours fériés, compte à rebours."""
import datetime, html, re

API = "https://data.economie.gouv.fr/api/explore/v2.1/catalog/datasets/prix-des-carburants-en-france-flux-instantane-v2/records"
CARB = {"sp98": "SP98", "e10": "SP95-E10", "sp95": "SP95", "gazole": "gazole", "e85": "E85", "gplc": "GPL"}
CGR = "https://www.allocine.fr/seance/salle_gen_csalle=P5756.html"
STUDIO = "https://www.studiocine.com/seances-en-cours.html"
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


def _get(url, **params):
    import httpx
    r = httpx.get(url, params=params or None, timeout=20, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:140.0) Gecko/20100101 Firefox/140.0", "Accept-Language": "fr-FR,fr;q=0.9"})
    r.raise_for_status()
    return r


# ---------- Carburants ----------
def carburant(texte):
    from toolbox import plain
    t = plain(texte)
    for rx, k in ((r"98", "sp98"), (r"e10|95 ?-?e10", "e10"), (r"e85|ethanol", "e85"), (r"95", "sp95"), (r"gazole|gasoil|gas-oil|diesel", "gazole"), (r"gpl", "gplc")):
        if re.search(rx, t):
            return k
    return "sp98"          # la moto et le coupé roulent au sans-plomb


def _ici(ville):
    import proactive
    from toolbox import plain
    if not ville.strip() or plain(ville) == plain(proactive.CITY):
        return proactive.LAT, proactive.LON, proactive.CITY
    r = proactive._WEB.get("https://geocoding-api.open-meteo.com/v1/search", timeout=10, params={"name": ville.strip(), "count": 1, "language": "fr"}).json().get("results")
    return (r[0]["latitude"], r[0]["longitude"], r[0]["name"]) if r and r[0].get("country_code", "FR") == "FR" else None


def fuel_prices(carburant_voulu: str = "sp98", ville: str = ""):
    k = carburant(carburant_voulu)
    try:
        ici = _ici(ville)
        if not ici:
            return f"Je ne connais que les stations françaises, monsieur. Ville introuvable : {ville}."
        la, lo, nom = ici
        hier = datetime.date.today() - datetime.timedelta(days=10)      # un prix plus vieux n'est plus fiable
        d = _get(API, limit=5, select=f"adresse,ville,{k}_prix,{k}_maj,horaires_automate_24_24", order_by=f"{k}_prix",
                 where=f"within_distance(geom, geom'POINT({lo} {la})', 10km) and {k}_prix is not null and {k}_maj >= date'{hier}'").json()["results"]
    except Exception as e:
        return f"Prix des carburants indisponibles ({type(e).__name__}). Voir https://www.prix-carburants.gouv.fr"
    if not d:
        return f"Aucun prix récent de {CARB[k]} à moins de 10 km de {nom}, monsieur."
    jm = lambda s: f"{s[8:10]}/{s[5:7]}"
    ls = [f"- {x[k + '_prix']:.3f} €".replace(".", ",") + f" : {' '.join(x['adresse'].split()).title()}, {x['ville']} (relevé du {jm(x[k + '_maj'])}" + (", 24 h/24)" if x.get("horaires_automate_24_24") == "Oui" else ")") for x in d]
    return f"{CARB[k]} le moins cher à moins de 10 km de {nom} :\n" + "\n".join(ls) + "\nSource : prix-carburants.gouv.fr"


# ---------- Cinéma ----------
def lire_allocine(page, jour):
    """{film: [(heure, version)]} pour ce jour seulement : la page mêle les séances des jours suivants."""
    out = {}
    for b in page.split("movie-card-theater")[1:]:
        t = re.search(r'class="meta-title-link"[^>]*>(.*?)</a>', b, re.S)
        if not t:
            continue
        for v in b.split('class="showtimes-version"')[1:]:
            vo = "VOST" if re.search(r"En VO", v[:400]) else "VF"
            for h in re.findall(rf'data-showtime-time="{jour}T(\d\d:\d\d)', v):
                out.setdefault(html.unescape(t.group(1)).strip(), set()).add((h, vo))
    return out


def lire_studio(page, jour):
    d = re.search(r"séances du jour\s*<span>\s*\S+ (\d{1,2}) ", page, re.I)
    if not d or int(d.group(1)) != jour.day:
        return {}
    out = {}
    for h, t in re.findall(r'horaire valign-wrapper">\s*(\d\d:\d\d)\s*</div>.*?<h3><a[^>]*>(.*?)</a>', page, re.S):
        out.setdefault(html.unescape(t).strip(), set()).add((h, ""))
    return out


def cinema_today(soir: bool = False):
    """Séances restantes du jour, lues sur les pages des deux cinémas du centre."""
    now = datetime.datetime.now()
    des = max(f"{now:%H:%M}", "18:00" if soir else "00:00")
    out = []
    for nom, url, lire in (("CGR Tours Centre", CGR, lambda p: lire_allocine(p, now.date().isoformat())), ("Studio", STUDIO, lambda p: lire_studio(p, now.date()))):
        try:
            films = lire(_get(url).text)
        except Exception as e:
            out.append(f"{nom} : page illisible ({type(e).__name__}). {url}")
            continue
        ls = []
        for f, s in films.items():
            r = sorted(x for x in s if x[0] >= des)
            if r:
                ls.append((r[0][0], f"- {f} : " + ", ".join(h.replace(":", " h ") + (f" {v}" if v == "VOST" else "") for h, v in r)))
        out.append(f"{nom} :\n" + "\n".join(x for _, x in sorted(ls)) if ls else f"{nom} : aucune séance trouvée. {url}")
    return ("Ce soir" if soir else "Séances restantes aujourd'hui") + " à Tours.\n" + "\n".join(out)


# ---------- Dates ----------
def paques(a):
    g, c = a % 19, a // 100
    h = (c - c // 4 - (8 * c + 13) // 25 + 19 * g + 15) % 30
    i = h - h // 28 * (1 - 29 // (h + 1) * ((21 - g) // 11))
    j = (a + a // 4 + i + 2 - c + c // 4) % 7
    m = 3 + (i - j + 40) // 44
    return datetime.date(a, m, i - j + 28 - 31 * (m // 4))


def feries(a):
    p, j = paques(a), datetime.timedelta
    return sorted([(datetime.date(a, m, d), n) for m, d, n in ((1, 1, "Jour de l'an"), (5, 1, "Fête du Travail"), (5, 8, "Victoire de 1945"), (7, 14, "Fête nationale"), (8, 15, "Assomption"),
                                                               (11, 1, "Toussaint"), (11, 11, "Armistice"), (12, 25, "Noël"))]
                  + [(p + j(days=1), "Lundi de Pâques"), (p + j(days=39), "Ascension"), (p + j(days=50), "Lundi de Pentecôte")])


def jours_feries(n=4):
    t = datetime.date.today()
    tous = feries(t.year) + feries(t.year + 1)
    auj = next((f"Aujourd'hui est férié ({x}). " for d, x in tous if d == t), "")
    dit = lambda d: f"{JOURS[d.weekday()]} {'1er' if d.day == 1 else d.day} {MOIS[d.month - 1]} {d.year}"
    ls = [f"{x}, {dit(d)}" for d, x in tous if d > t][:n]
    return auj + (f"Prochain jour férié en France : {ls[0]}, monsieur." if n == 1 else "Prochains jours fériés en France :\n" + "\n".join("- " + x for x in ls))


def compte_a_rebours(texte):
    """« 29 decembre », « noel », « le jour de l'an » → jours restants ; None si pas compris."""
    from toolbox import plain
    t, x = datetime.date.today(), plain(texte)
    fixe = {"noel": (25, 12), "jour de l'an": (1, 1), "nouvel an": (1, 1), "an": (1, 1), "saint-valentin": (14, 2), "saint valentin": (14, 2), "halloween": (31, 10)}
    m = re.fullmatch(r"(\d{1,2})(?:er)? ([a-z]+)(?: (20\d\d))?", x)
    mois = [plain(y) for y in MOIS]
    if x in fixe:
        j, mo, an = *fixe[x], None
    elif m and m.group(2) in mois:
        j, mo, an = int(m.group(1)), mois.index(m.group(2)) + 1, m.group(3)
    else:
        return None
    try:
        d = datetime.date(int(an or t.year), mo, j)
        if d < t and not an:
            d = datetime.date(t.year + 1, mo, j)
    except ValueError:
        return None
    n = (d - t).days
    if n < 0:
        return None
    if n == 0:
        return "C'est aujourd'hui, monsieur."
    return f"{n} jour{'s' if n > 1 else ''} avant le {JOURS[d.weekday()]} {'1er' if d.day == 1 else d.day} {MOIS[d.month - 1]}{f' {d.year}' if d.year != t.year else ''}, monsieur."


S = {"type": "string"}
SPECS = [("fuel_prices", "Prix des carburants autour d'une ville française (données officielles du jour) : sp98, e10, sp95, gazole, e85, gpl.", {"type": "object", "properties": {"carburant_voulu": S, "ville": S}}),
         ("cinema_today", "Films et horaires du jour dans les cinémas de Tours (CGR Centre et Studio). soir=true : à partir de 18 h.", {"type": "object", "properties": {"soir": {"type": "boolean"}}})]
FUNCS = {"fuel_prices": fuel_prices, "cinema_today": cinema_today}
DANGEROUS = set()
