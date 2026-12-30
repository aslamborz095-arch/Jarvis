"""Vie pratique sans IA ni clé : prix des carburants (données officielles), cinéma du jour en ville, jours fériés, compte à rebours."""
import datetime, html, re

import perso

API = "https://data.economie.gouv.fr/api/explore/v2.1/catalog/datasets/prix-des-carburants-en-france-flux-instantane-v2/records"
CARB = {"sp98": "SP98", "e10": "SP95-E10", "sp95": "SP95", "gazole": "gazole", "e85": "E85", "gplc": "GPL"}
CINEMAS = perso.get("cinemas", [])      # [nom, adresse, "allocine" ou "accueil"]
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


VEHICULES = perso.get("vehicules", [])      # rx, nom, reservoir (l), conso (l/100)


def vehicule(q):
    v = next((x for x in VEHICULES if re.search(x["rx"], q)), None)
    return v and (v["nom"], v["reservoir"], v["conso"])


def plein(q):
    """Réservoir × prix relevé le jour même autour de chez lui ; l'IA mettait 17 s et prenait un prix national."""
    k = vehicule(q)
    if not k:
        return None
    nom, l, conso = k
    r = fuel_prices("e10")
    p = [float(x.replace(",", ".")) for x in re.findall(r"- (\d,\d{3}) €", r)]
    if not p:
        return None
    f = lambda x: f"{x:.0f}"
    return (f"Plein de votre {nom} : {f(l * p[0])}{" à " + f(l * p[-1]) if f(l * p[0]) != f(l * p[-1]) else ""} €, pour {l} litres environ.\nPrix du SP95-E10 relevé autour de vous : {p[0]:.3f} à {p[-1]:.3f} € le litre.".replace(".", ",", 0).replace(f"{p[0]:.3f}", f"{p[0]:.3f}".replace(".", ",")).replace(f"{p[-1]:.3f}", f"{p[-1]:.3f}".replace(".", ","))
            + f"\nAutonomie : autour de {round(l / conso * 100, -1):.0f} km en usage mixte.\nStation la moins chère : {r.splitlines()[1].split(' : ', 1)[1].split(' (')[0]}.")


def cout_trajet(q):
    """« Combien coûte un aller-retour Paris Lausanne avec ma voiture ? » : distance réelle × consommation × prix du jour (l'IA citait la SNCF, 29/12)."""
    import proactive, routes
    from toolbox import plain as _plain
    k = vehicule(q)
    m = re.search(r"\b(?:trajet|aller[ -]retour|aller|route|voyage|deplacement)\b[ :]*(?:(?:en|avec) [a-z0-9 ]{2,20}? )?(?:de |d'|entre |depuis )?(?:(?P<a>[a-z][a-z'-]{2,}(?:[ -](?:sur|en|le|la|les|saint|de)[ -][a-z-]+)?)(?: a | et |[ -]+|, ?))??(?:a |au |pour |vers |jusqu'a )?(?P<b>[a-z][a-z'-]{2,}(?:[ -](?:sur|en|les)[ -][a-z-]+)?)(?=,| avec| en |[ -]aller| a moto|$)", re.sub(r"\s*[?!.]+$", "", q))
    if not k or not m or m["b"] in ("retour", "coupe", "moto", "voiture", *perso.get("mots_auto", "").split("|")):
        return None
    r = routes.route_plan((m["a"] or proactive.CITY).title(), m["b"].title(), "voiture")
    d = re.search(r"^(.+?) → (.+?) en .*?: (\d+) km, environ ([^(\n]+)", r)
    p = [float(x.replace(",", ".")) for x in re.findall(r"- (\d,\d{3}) €", fuel_prices("e10"))]
    if not d or not p:
        return None
    nom, res, conso = k
    ar = bool(re.search(r"aller[ -]retour|\ba/?r\b", q))
    km = int(d[3]) * (2 if ar else 1)
    l = km * conso / 100
    suisse = re.search(r"\b(?:lausanne|geneve|sion|montreux|vevey|yverdon|fribourg|neuchatel|berne|bern|zurich|bale|basel|nyon|martigny|suisse)\b", _plain(d[2]) + " " + m["b"])
    v = lambda x, n=0: f"{x:.{n}f}".replace(".", ",")
    return (f"{d[1]} → {d[2]}{', aller-retour' if ar else ''} avec votre {nom} : environ {v(l * p[0])} € d'essence.\nCalcul : {km} km × {v(conso, 1)} l aux 100 = {v(l)} litres, à {v(p[0], 3)} € le litre (SP95-E10 relevé autour de vous). {-(-int(l) // res)} plein{'s' if l > res else ''} environ."
            f"\nDurée : {d[4].strip()}{' par trajet' if ar else ''}, hors trafic et pauses.\nEn plus : les péages français, non comptés ici."
            + ("\nSuisse : vignette autoroutière obligatoire, 40 francs, valable pour l'année ; aucune vignette d'une journée. Sans autoroute suisse, pas de vignette." if suisse else ""))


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
    """Séances restantes du jour, lues sur les pages des cinémas enregistrés."""
    now = datetime.datetime.now()
    if not CINEMAS:
        return "Aucun cinéma enregistré. Séances près de vous : https://www.allocine.fr/salle/"
    des = max(f"{now:%H:%M}", "18:00" if soir else "00:00")
    out = []
    for nom, url, genre in CINEMAS:
        lire = (lambda p: lire_studio(p, now.date())) if genre == "accueil" else (lambda p: lire_allocine(p, now.date().isoformat()))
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
    return ("Ce soir" if soir else "Séances restantes aujourd'hui") + f" à {perso.VILLE}.\n" + "\n".join(out)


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


def jours_entre(a, b=None):
    """a, b : (jour, mois sans accent, année ou '')."""
    from toolbox import plain
    noms = [plain(x) for x in MOIS]
    t = datetime.date.today()
    def d(x, passe):
        y = datetime.date(int(x[2] or t.year), noms.index(x[1]) + 1, int(x[0]))
        return y.replace(year=y.year - 1) if passe and not x[2] and y > t else y
    try:
        p, q = d(a, b is None), d(b, False) if b else t
    except ValueError:
        return None
    n = abs((q - p).days)
    f = lambda x: "aujourd'hui" if x == t else f"le {'1er' if x.day == 1 else x.day} {MOIS[x.month - 1]} {x.year}"
    return f"{n} jours entre {f(p)} et {f(q)}, soit {n // 7} semaines" + (f" et {n % 7} jour{'s' if n % 7 > 1 else ''}" if n % 7 else "") + ", monsieur."


# Relu le 26/12/2026 : sante.gouv.fr (signes de l'AVC), HAS (infarctus du myocarde)
SIGNES = {"avc": "Signes d'AVC, apparus brutalement : bouche déformée, faiblesse d'un côté (bras ou jambe), parole troublée ; parfois perte de vue d'un œil ou vision double. Un seul signe suffit : appelez le 15 tout de suite, "
                 "même si les signes disparaissent. Notez l'heure de début. Rien à boire ni à manger, aucun médicament sans avis du 15.",
          "coeur": "Signes d'infarctus : douleur qui serre la poitrine, parfois vers le bras, le dos ou la mâchoire, avec sueurs, nausées ou essoufflement. La douleur peut manquer, surtout chez les femmes, les personnes âgées ou diabétiques. "
                   "Appelez le 15 tout de suite et ne conduisez pas. Si la personne ne réagit plus et ne respire plus normalement : 15, massage cardiaque, défibrillateur."}


# Réponses relues le 26/12/2026 : l'IA donnait des dimensions de moto tout-terrain, « aucun enregistrement » pour un drone à caméra, et « dormir juste avant le poste »
def habitants(ville):
    """Population d'une commune française (geo.api.gouv.fr) ; rien si le nom n'est pas exact : la recherche prend le relais."""
    from toolbox import plain
    net = lambda x: re.sub(r"[^a-z0-9]+", " ", plain(x)).strip()
    v = net(ville)
    try:
        rs = _get("https://geo.api.gouv.fr/communes", nom=v, fields="nom,population,departement", boost="population", limit=10).json()
    except Exception:
        return None
    rs = sorted((r for r in rs if net(r.get("nom", "")) == v and r.get("population")), key=lambda r: -r["population"])
    if not rs:
        return None
    r = rs[0]
    return (f"{r['nom']} ({r['departement']['nom']}) : {r['population']:,} habitants, commune seule, sans l'agglomération.".replace(",", " ", 1) if r["population"] < 1e6 else
            f"{r['nom']} : {r['population'] / 1e6:.2f} millions d'habitants, commune seule, sans l'agglomération.".replace(".", ",", 1)) + "\nSource : https://geo.api.gouv.fr"


def sorties_cine(page):
    """[(titre, genre)] de la page « sorties de la semaine » d'AlloCiné."""
    out = []
    for b in re.split(r'class="card entity-card', page)[1:]:
        t = re.search(r'class="meta-title-link"[^>]*>(.*?)</a>', b, re.S)
        if not t:
            continue
        i = re.search(r'meta-body-info">(.*?)</div>', b, re.S)
        g = [x for x in (html.unescape(re.sub(r"<[^>]+>|\s+", " ", x)).strip() for x in re.findall(r">([^<>]{3,30})</(?:span|a)>", i.group(1) if i else "")) if x and not re.search(r"\d|cin[ée]ma|\|", x)]
        n = html.unescape(re.sub(r"<[^>]+>", "", t.group(1))).strip()
        if n and n not in [x[0] for x in out]:
            out.append((n, ", ".join(dict.fromkeys(g))[:40]))
    return out


def cinema_semaine():
    try:
        f = sorties_cine(_get("https://www.allocine.fr/film/sorties-semaine/").text)
    except Exception:
        f = []
    if not f:
        return None
    j = datetime.date.today()
    m = j - datetime.timedelta((j.weekday() - 2) % 7)
    return f"Sorties au cinéma depuis le mercredi {m.day} {MOIS[m.month - 1]} :\n" + "\n".join(f"- {n}" + (f" ({g})" if g else "") for n, g in f[:12]) + "\nSource : https://www.allocine.fr/film/sorties-semaine/"


RELU = {
    "passerelle": "Passer du permis A2 au permis A en France :\n- Condition : 2 ans de permis A2.\n- Formation de 7 heures en moto-école, sur une journée : théorie, plateau, circulation.\n- Aucun examen, pas de code à repasser.\n"
                  "- Prix courant : 250 à 400 €, jusqu'à 500 € à Paris.\n- Ensuite : demande en ligne du nouveau permis (ANTS), avec l'attestation.\n- La formation peut se faire dans les 3 mois avant la date des 2 ans.\nSource : https://www.service-public.gouv.fr/particuliers/vosdroits/F31119",
    "froid": "Moto à injection qui ne démarre pas par temps froid :\n1. Point mort, coupe-circuit sur marche, béquille relevée. Contact mis : attendez 3 secondes la pompe à essence.\n"
             "2. Écoutez le démarreur. Lent ou claquement : batterie faible, cause la plus fréquente. Rechargez-la avec un chargeur moto.\n3. Démarreur vif, moteur muet : essence, fusible ou voyant moteur allumé.\n"
             "4. Essais de 5 secondes au plus, 30 secondes de repos entre deux. Ne touchez pas à l'accélérateur.\n5. Toujours rien après cinq essais : arrêtez, sinon la batterie se vide. Atelier, surtout si la moto est sous garantie.\n"
             "N'essayez pas de démarrer moteur ou batterie chauffés à la flamme ou au décapeur.",
    "prise": "Renforcer la prise (grip) pour la lutte, 2 à 3 fois par semaine, en fin de séance :\n- Suspension à la barre : 4 × 30 à 45 s, repos 60 s.\n- Tractions avec une serviette ou un kimono sur la barre : 4 × 5 à 8, repos 90 s.\n"
             "- Marche du fermier, haltères lourds : 4 × 30 m, repos 90 s.\n- Pincement de disques, bouts des doigts : 3 × 20 s par main.\n- Combat de mains avec partenaire (poignet, nuque) : 4 × 1 min.\n"
             "- Extension des doigts avec un élastique : 2 × 20, pour protéger les coudes.\nDouleur au coude ou au poignet : réduisez de moitié. Laissez 48 h entre deux séances lourdes.",
    "arme": "Patient avec un couteau :\n1. Reculez. Mettez de la distance et un obstacle entre vous : lit, chariot, porte.\n2. Gardez une sortie derrière vous. Ne le coincez jamais.\n3. Alertez : bouton d'alarme ou collègue, puis police au 17 (112, ou 114 par SMS). Dites où, combien, quelle arme.\n"
            "4. Éloignez patients, visiteurs et soignants. Fermez les portes.\n5. Parlez peu, calmement, mains visibles. Une seule personne parle.\n6. N'essayez pas de le désarmer. Se défendre reste le dernier recours, si vous ne pouvez plus fuir ni protéger quelqu'un.\n"
            "Blessé : appuyez fort sur la plaie, appelez les soignants.\nAprès : compte rendu écrit, certificat médical, déclaration d'accident, plainte. Votre établissement déclare les faits à l'ONVS.\nLa consigne écrite de votre service passe avant cette liste.",
    "heures": "Prouver des heures de nuit non payées :\n1. Notez chaque nuit : date, prise de poste, fin, pauses. Un tableau précis fait à la main compte.\n2. Rassemblez : plannings, pointages, mains courantes signées, badge, messages de votre chef, bulletins de paie.\n"
              "3. Comparez heures faites et heures payées, mois par mois.\n4. Réclamez par écrit aux ressources humaines, tableau joint, avec une date de réponse.\n5. Sans réponse : syndicat ou inspection du travail, puis le juge.\n"
              "- Salarié du privé : conseil de prud'hommes, 3 ans pour réclamer. Vous apportez des éléments précis, l'employeur doit répondre avec les siens (article L3171-4 du code du travail).\n- Agent d'un hôpital public : tribunal administratif, 4 ans en général.\n"
              "Ne copiez aucun document sur des patients.",
    "lausanne": "S'installer à Lausanne quand on est français :\n1. Contrôle des habitants : annonce dans les 14 jours, en ligne ou par courrier.\n2. Dossier : bulletin d'arrivée, copie couleur de la carte d'identité ou du passeport, bail à votre nom, photo d'identité, contrat de travail.\n"
                "3. Permis : B pour un contrat d'un an ou plus, L pour moins d'un an. Demandé avec l'annonce d'arrivée.\n4. Assurance maladie de base : 3 mois.\n5. Permis de conduire et plaques : 12 mois.\n6. Électricité (SiL), assurance incendie, impôts du canton.\n"
                "En France : prévenez impôts, Assurance maladie, banque et employeur.\nSource : https://www.lausanne.ch/vie-pratique/integration/vivre-a-lausanne/s-installer-a-lausanne",
    "proteines": "Protéines pour un lutteur de 80 kg : 110 à 160 g par jour, soit 1,4 à 2 g par kilo.\n- Entraînement normal : vers 130 g.\n- Perte de poids ou grosse semaine : plutôt 160 g.\n- Répartissez : 25 à 35 g par repas, quatre fois par jour.\n"
                 "Repères : 100 g de poulet cuit = 30 g, 3 œufs = 19 g, 200 g de fromage blanc = 15 g, 100 g de lentilles cuites = 9 g.\nMaladie des reins : demandez d'abord à un médecin.\nRepère : Société internationale de nutrition sportive (ISSN, 2017).",
    "main_courante": "Remplir la main courante de sûreté :\n1. À chaque événement, tout de suite : date, heure exacte, lieu précis, votre nom.\n2. Les faits seulement : ce que vous avez vu, entendu, fait. Paroles entre guillemets. Ni avis, ni diagnostic, ni insulte.\n"
                     "3. Personnes : description utile, service, témoins. Pas d'information médicale sur un patient.\n4. Qui a été prévenu, à quelle heure, et la réponse reçue.\n5. La suite : police appelée, heure d'arrivée, rapport d'incident joint.\n"
                     "6. Écriture lisible, aucune ligne vide. Une erreur se raye d'un trait et se signe : jamais de blanc ni de page arrachée.\n"
                     "Exemple : « 02 h 14, accueil des urgences. Homme, veste rouge, crie et frappe la vitre. Cadre de nuit prévenu à 02 h 15. Calme revenu à 02 h 25, sans contact physique. »\nPour une main courante au commissariat, dites « main courante police ».",
    "releve": "Collègue absent à la relève :\n1. Ne quittez pas le poste. Partir sans relève peut être une faute, et laisse les urgences sans protection.\n2. Appelez le collègue, puis votre responsable ou l'astreinte. Notez les heures d'appel.\n3. Demandez une consigne claire, par SMS ou mail si possible : qui vient, à quelle heure.\n"
              "4. Inscrivez dans la main courante : heure prévue, absence, appels, consigne reçue, heure réelle de départ.\n5. Comptez ces heures : elles sont dues. Durée maximale atteinte ou fatigue dangereuse : dites-le par écrit au responsable, qui doit trouver un remplaçant.\n"
              "6. À l'arrivée du remplaçant : consignes, clés, radio, incidents en cours.",
    "seance_enfants": "Séance de lutte, 1 h 30, enfants de 6 à 10 ans :\n1. Accueil et règles, 5 min : on salue, on arrête au signal, on ne fait jamais mal. Ongles courts, bijoux enlevés.\n2. Échauffement en jeux, 15 min : déplacements d'animaux (ours, crabe, grenouille), chat perché, roulades avant et arrière.\n"
                      "3. Apprendre à tomber, 10 min : chute arrière depuis assis, puis accroupi. Menton rentré, bras qui frappent le tapis.\n4. Jeux d'opposition, 20 min : sortir l'autre du cercle, voler le foulard dans le dos, retourner la tortue. Manches de 30 secondes, on change souvent de partenaire.\n"
                      "5. Pause eau, 5 min.\n6. Technique, 15 min : une seule prise. Position de base et tirade de bras pour passer dans le dos.\n7. Petits combats au sol, départ à genoux, 12 min : 1 minute chacun, par poids et niveau proches.\n8. Retour au calme, 8 min : respiration, étirements doux, chacun dit ce qu'il a réussi.\n"
                      "À éviter à cet âge : ponts sur la tête, prises de cou, projections hautes, régime ou perte de poids.\nUn adulte pour 10 à 12 enfants. Autorisation des parents et certificat ou questionnaire de santé vérifiés.",
    "geneve_lausanne": "Agent de sécurité, Genève ou Lausanne :\n- Salaire : même convention collective dans toute la Suisse. Première année à temps plein : environ 53 000 francs brut par an (barème 2023, un peu plus depuis).\n"
                       "- Salaire minimum : 24,73 francs de l'heure à Genève en 2027. Vaud : principe voté en juin 2026, mais aucun montant en vigueur.\n- Logement : plus cher et très rare à Genève, 0,31 % de logements vides en juin 2026. Lausanne : studio vers 900 à 1 150 francs hors charges.\n"
                       "- Impôt si vous habitez en France : retenu à la source à Genève, payé en France pour Vaud.\n- Autorisation d'agent : demandée par l'employeur dans les deux cantons, reconnue en Suisse romande.\n"
                       "Mon avis : Lausanne pour s'installer, Genève pour travailler en habitant côté français.\nSources : https://www.vd.ch/actualites/communiques-de-presse-de-letat-de-vaud/detail/communique/le-conseil-detat-prend-acte-de-lacceptation-du-principe-dun-salaire-minimum-cantonal et https://statistique.ge.ch",
    "porter": "Déplacer une personne inconsciente :\n1. Seulement si un danger immédiat existe : feu, fumée, route, agression. Sinon ne la bougez pas, appelez le 15 et vérifiez sa respiration.\n"
              "2. Seul, au sol : tirez-la, ne la portez pas. Saisissez les chevilles ou les poignets, bras tendus, reculez en poussant sur vos jambes.\n3. Sur un drap ou une couverture : glissez-la dessous, tirez côté tête. C'est le plus facile à l'hôpital.\n"
              "4. Votre dos : pieds écartés, genoux pliés, dos droit, charge près de vous. Jamais de torsion.\n5. À plusieurs : un seul commande, tête, cou et tronc restent alignés.\n6. Chute ou choc violent : cou peut-être touché. Ne déplacez que si sa vie est en jeu.\n"
              "Ensuite : elle respire, mettez-la sur le côté ; elle ne respire pas, 15 et massage cardiaque.\nÀ l'hôpital, sans danger immédiat : soignants, brancard, planche de transfert.",
    "vol_moto": "Protéger votre moto du vol :\n1. Attachez-la toujours à un point fixe, avec un U ou une chaîne classés SRA. Passez l'antivol dans le cadre ou le bras oscillant, pas seulement dans la roue avant.\n"
                "2. Ajoutez un bloque-disque avec alarme : utile en arrêt court, insuffisant seul.\n3. Bloquez la direction à chaque arrêt, même cinq minutes.\n4. La nuit : garage fermé avec ancrage au sol ou au mur, housse sans marque.\n"
                "5. Cachez un traceur GPS dans la moto. En cas de vol, donnez la position à la police, n'y allez pas seul.\n6. Faites graver la moto, gardez photos, numéro de série et factures des antivols.\n\n"
                "Avant tout : lisez votre contrat. Beaucoup d'assureurs refusent de payer sans antivol SRA, parfois sans point fixe.\nEn cas de vol : plainte tout de suite, assurance prévenue sous 2 jours ouvrés.\nSource : https://www.matmut.fr/assurance/moto/conseils/protection-contre-vol",
    "papiers": "Combien de temps garder vos papiers :\n- Fiches de paie, contrats et certificats de travail : jusqu'à la retraite, une fois vos droits calculés.\n- Impôt sur le revenu : 3 ans après l'année d'imposition.\n- Relevés bancaires : 5 ans.\n- Loyers et bail : toute la location, puis 3 ans.\n"
               "- Assurance auto et habitation : 2 ans après la fin du contrat.\n- Factures d'énergie : 5 ans.\n- Diplômes, état civil, dossier médical important : toute la vie.\n\nPour les fiches de paie, gardez aussi une copie numérique, et vérifiez votre relevé de carrière sur info-retraite.fr.\nSource : https://www.service-public.gouv.fr/particuliers/vosdroits/F19134",
    "video_moto": "Moins de secousses sur une vidéo à moto :\n1. Fixez la caméra au casque, sur la mentonnière : votre corps absorbe les vibrations. Sur le guidon, elles passent toutes.\n2. Sur la moto : fixation courte et rigide sur le cadre ou le réservoir, jamais un long bras.\n"
                  "3. Activez la stabilisation de la caméra, champ large.\n4. Filmez en 4K 60 images par seconde si possible : vous recadrez sans perdre en netteté.\n5. Le jour, vitesse d'obturation rapide (1/240 s ou plus) : les vibrations se voient moins. La nuit, laissez en automatique.\n"
                  "6. Au montage : stabilisation dans CapCut ou DaVinci Resolve (gratuits), réglée faible.\n\nÉvitez de fixer le téléphone au guidon sans amortisseur : les vibrations abîment la stabilisation de son appareil photo.\nSur le casque, une fixation collée peut compter en cas de choc : préférez un support qui se détache.",
    "echauffement": "Échauffement pour 1 h de lutte, 15 minutes :\n1. 3 min : course légère, pas chassés, montées de genoux, talons-fesses.\n2. 3 min : mobilité, chevilles, hanches, épaules, poignets, cou en douceur (oui, non, oreilles vers les épaules).\n"
                    "3. 3 min : au sol, sorties de hanche, roulades avant et arrière, relevés techniques, 2 longueurs de chaque.\n4. 3 min : déplacements en garde, pénétrations à vide, sprawls, 20 s d'effort, 10 s de repos.\n5. 3 min : à deux, prise de mains et contrôle, à 50 % de l'intensité.\n\n"
                    "Pont de lutteur : seulement à la fin, cou chaud, 2 fois 20 secondes, sans à-coup.\nRestent 45 minutes : 20 de technique, 15 de combats courts, 5 de renforcement, 5 de retour au calme.",
    "casque": "Nettoyer un casque de moto :\n1. Démontez l'écran et les mousses. Photographiez avant, pour le remontage.\n2. Insectes : posez un chiffon mouillé d'eau tiède 10 minutes, puis essuyez sans frotter à sec.\n"
              "3. Coque : eau tiède et savon doux, microfibre. Jamais d'essence, d'alcool, de solvant ni de produit à vitres : ils fragilisent la coque et l'écran.\n4. Écran : eau et savon doux, séchage à la microfibre propre. Côté intérieur et lentille antibuée : eau seule.\n"
              "5. Mousses démontables : lavage à la main ou 30 °C délicat selon l'étiquette, séchage à l'air libre, loin d'un radiateur.\n6. Aérations : brosse à dents souple.\n\nMousses toutes les 4 à 6 semaines si vous roulez souvent. Casque à remplacer après un choc, même sans trace visible.",
    "visiteur_filme": "Un visiteur filme dans les urgences :\n1. Approchez calmement, à deux si possible : « Bonjour, il est interdit de filmer ici, par respect pour les patients. Merci d'arrêter. »\n"
                      "2. Placez-vous entre la caméra et les patients, ou faites fermer un rideau.\n3. Demandez-lui de supprimer la vidéo lui-même. Il peut refuser : vous ne pouvez ni prendre, ni fouiller son téléphone.\n"
                      "4. S'il continue : prévenez le cadre ou le responsable, puis raccompagnez-le vers la sortie si l'établissement le décide. Un patient garde toujours son droit aux soins.\n"
                      "5. Refus, menace ou diffusion en direct : appelez le 17.\n6. Rapport : heure, lieu, propos exacts, patients visibles, témoins.\n\n"
                      "Base : règlement intérieur de l'hôpital, vie privée (article 226-1 du Code pénal). S'il vous filme, vous, restez correct : seul votre comportement restera sur la vidéo.",
    "filmer": "Filmer un patient agressif avec votre téléphone : non.\n- Dans une chambre, un box ou une salle de soins, lieu privé : filmer sans accord est un délit (article 226-1 du Code pénal, jusqu'à 1 an de prison et 45 000 € d'amende). Diffuser aussi.\n"
              "- Dans un hall ou une salle d'attente ouverte au public, ce délit est moins évident, mais le droit à l'image, le secret sur la présence du patient et le règlement de l'hôpital restent en jeu : risque de sanction.\n\nPour garder une preuve :\n"
              "1. Notez l'heure, le lieu exact et les témoins.\n2. Prévenez tout de suite votre responsable : la vidéosurveillance s'efface après quelques jours ou semaines, un mois au plus en général. Demandez par écrit la conservation des images.\n"
              "3. Rédigez votre rapport avant la fin du poste, propos exacts entre guillemets.\n4. En cas de coups : certificat médical, déclaration d'accident du travail, plainte.\nSource : https://affairesjuridiques.aphp.fr/textes/le-droit-a-limage-a-lap-hp/",
    "tarif_coaching": "Fixer votre tarif de coaching à domicile :\n1. Partez du revenu voulu par heure réelle, pas par séance. Une séance d'1 h prend souvent 2 h avec le trajet et la préparation.\n"
                      "2. Exemple : 15 € nets par heure réelle × 2 h = 30 €. Avec environ 26 % de cotisations et 4 € de carburant : (30 + 4) ÷ 0,74 = 46 € la séance.\n3. Comparez avec 5 coachs diplômés autour de chez vous, puis placez-vous selon votre force : la lutte, rare à domicile.\n"
                      "4. Trois prix suffisent : séance seule, carnet de 10 (environ 10 % de moins), séance à deux (environ 1,5 fois le prix, partagé).\n5. Zone incluse jusqu'à 10 km, supplément fixe au-delà.\n6. Annulation moins de 24 h avant : séance due. À écrire dès le départ.\n\n"
                      "Atout à étudier : la déclaration « services à la personne » (gratuite, sur NOVA). Vos clients récupèrent 50 % en crédit d'impôt : une séance à 46 € leur revient à 23 €. Conditions sur la part de vos autres activités.\nÀ avoir avant de facturer : diplôme reconnu, carte professionnelle d'éducateur sportif, assurance.\n\n"
                      "Donnez-moi votre temps de trajet moyen et le revenu voulu : je calcule votre prix.\nSource : https://www.servicesalapersonne.gouv.fr",
    "buee_phare": "Buée dans un phare :\n- Voile léger qui part après 20 à 30 minutes feux allumés : normal, le phare respire. Ne rien faire.\n- Gouttes ou eau au fond : fuite, à traiter.\n\nSécher :\n1. Contact coupé, phare froid. Retirez le cache arrière. Ne touchez pas le verre des ampoules halogènes.\n"
                  "2. Laissez ouvert quelques heures dans un endroit sec, ou sèche-cheveux à air tiède, à 20 cm, sans insister : le plastique se déforme.\n3. Glissez un sachet de gel de silice une nuit, puis retirez-le avant d'allumer.\n\nTrouver la cause :\n4. Joint du cache arrière mal remis ou craquelé : le plus courant, à remplacer.\n"
                  "5. Petits tuyaux d'aération bouchés : nettoyez-les, ne les bouchez jamais.\n6. Fissure ou collage de la vitre décollé : séchez d'abord, puis mastic pour optique. Trop abîmé : phare d'occasion.\n\nAu contrôle technique, un phare avec de l'eau ou un faisceau faible peut être refusé.",
    "mail_augmentation": "Objet : Demande d'entretien sur ma rémunération\n\nBonjour [Madame / Monsieur, nom],\n\n[Votre poste] depuis [date d'embauche], je souhaite faire le point avec vous sur ma rémunération.\n\n"
              "Depuis mon arrivée :\n- [une responsabilité ajoutée, avec la date]\n- [un résultat précis : incident évité, collègue formé]\n- [un diplôme utile au poste : SSIAP 1, PSC1]\n\n"
              "Je demande [montant ou échelon visé]. Pourrions-nous en parler lors d'un entretien, [deux dates possibles] ?\n\nJe vous remercie de votre attention.\n\nBien cordialement,\n[Prénom et nom]\n\n"
              "À compléter : les passages entre crochets, avec des faits réels.\nConseil : à l'hôpital public, le cadre transmet mais ne décide pas. Mettez la direction des ressources humaines en copie. Société de sécurité privée : demandez votre coefficient.",
    "cou": "Renforcer le cou pour la lutte, 2 à 3 fois par semaine, échauffement d'abord (rotations lentes, 2 min) :\n1. Isométrie : main contre le front, puis l'arrière, puis chaque côté. 3 × 15 s par direction, sans bouger la tête.\n2. Élastique autour de la tête : 3 × 15 vers l'avant, l'arrière et les côtés.\n"
           "3. Pont avant, mains au sol pour doser l'appui : 3 × 20 s.\n4. Pont arrière, seulement si le pont avant ne gêne pas : 3 × 15 s.\n5. Haussements d'épaules avec haltères : 3 × 12. Les trapèzes protègent le cou.\n"
           "Montez lentement en charge, sans à-coup. Fourmillements dans un bras, vertiges ou douleur vive : arrêtez et consultez.",
    "intercom": "Intercom moto à moins de 100 € :\n- Mon choix : Cardo Spirit. Étanche, simple, bonne marque. Parfait pour GPS, musique et appels, ou un passager.\n- Plus d'autonomie et de radio pour le même prix : Lexin B4FM.\n- Pour rouler à plusieurs : Lexin G2P ou Fodsports, selon les promotions.\n"
                "Avant d'acheter : place pour les haut-parleurs dans votre casque, étanchéité IP65 au moins, retour possible.\nÉcouteurs dans les oreilles : interdits en roulant, 135 € et 3 points. L'intercom intégré au casque est autorisé.\n"
                "Dites « prix Cardo Spirit » pour les offres du jour.",
    "ivre": "Personne ivre et agressive aux urgences :\n1. Placez-vous de côté, à plus de deux longueurs de bras, sortie libre pour vous et pour elle.\n2. Une seule personne parle. Voix basse, phrases courtes, son nom si vous le connaissez.\n"
            "3. Reconnaissez l'émotion, pas l'insulte : « Je vois que l'attente vous énerve. »\n4. Donnez une limite claire et deux choix : « Vous vous asseyez ici, ou nous parlons dehors. »\n5. Écartez le public et tout objet qui peut servir d'arme. Appelez un collègue avant que ça monte.\n"
            "6. Ni leçon de morale, ni menace, ni contact sans raison.\nPrévenez toujours un soignant : confusion, chute, somnolence ou malaise peuvent cacher un traumatisme crânien ou une hypoglycémie. Ne la laissez pas partir seule sans avis médical.\n"
            "Coups ou arme : renfort, puis 17. Ensuite, compte rendu écrit.",
    "double_jambe": "Double jambe (double leg), étape par étape :\n1. Préparation : gagnez les mains ou faites réagir. N'attaquez jamais de loin.\n2. Changement de niveau : pliez les genoux, dos droit, tête haute.\n3. Pénétration : grand pas entre ses pieds, le genou avant touche le tapis et glisse.\n"
                    "4. Contact : épaule contre son ventre, tête collée à son flanc, regard vers l'avant. Mains derrière ses genoux, coudes serrés.\n5. Remontez vite le pied arrière et poussez en continu.\n6. Finition : tournez côté tête en fauchant ses jambes, ou soulevez et déposez. Suivez au sol pour contrôler.\n"
                    "Erreurs : tête basse (danger pour le cou, guillotine), dos rond, arrêt après le contact.\nExercice : 5 × 10 pénétrations à vide, puis 5 × 5 avec un partenaire qui résiste peu.",
    "ssiap_heures": "Heures d'agent de sûreté et recyclage SSIAP : non, pas automatiquement.\n- Il faut 1 607 heures en 36 mois dans la fonction SSIAP : service de sécurité incendie d'un établissement (ERP ou IGH).\n"
                    "- Un poste de sûreté compte seulement si vous y tenez vraiment la fonction incendie : rondes incendie, poste central, SSI, et si l'employeur l'écrit.\n- Demandez une attestation précise : fonction, dates, nombre d'heures en sécurité incendie.\n"
                    "- Heures insuffisantes ou date dépassée : remise à niveau de 21 heures, au lieu du recyclage de 14 heures.\n\nAppelez un centre agréé avec l'attestation avant de payer. Votre échéance : trois ans après la date de votre diplôme.\nSource : https://www.cnpp.com/print/pdf/commerce_product/940",
    "livret_av": "| | Livret A | Assurance vie (fonds en euros) |\n|---|---|---|\n| Rendement | 1,7 % net depuis le 1er août 2026 | Variable selon le contrat, avant prélèvements |\n| Impôt | Aucun | Prélèvements sociaux, impôt allégé après 8 ans |\n| Plafond | 22 950 € | Aucun |\n| Retrait | Immédiat | Quelques jours à deux mois, sans pénalité légale |\n"
                 "| Risque | Aucun | Très faible en euros, réel en unités de compte |\n| Frais | Aucun | Versement et gestion, à comparer |\nLivret A pour l'épargne de secours. Assurance vie pour un projet à plusieurs années ou une transmission. Revenus modestes : regardez d'abord le LEP, 2,5 % net.\nTaux du Livret A revu le 1er février 2027.\nSource : https://www.service-public.gouv.fr/particuliers/actualites/A15818",
    "ronde": "Ronde de nuit efficace :\n1. Avant : lisez la main courante, testez radio et lampe, prenez clés et badge. Dites au poste votre départ et votre parcours.\n2. Changez l'heure et le sens à chaque ronde. Une ronde prévisible ne sert à rien.\n"
             "3. Priorités : issues de secours libres et fermées de l'extérieur, locaux techniques, pharmacie, parkings, zones fermées au public.\n4. Arrêtez-vous et écoutez dix secondes à chaque étage. Odeur, bruit, lumière anormale : on cherche la cause.\n"
             "5. Incendie : extincteurs en place, portes coupe-feu non bloquées, rien devant les colonnes et les issues.\n6. Porte forcée ou personne suspecte : n'entrez pas seul, rendez compte, attendez le renfort.\n7. Après : heure de début et de fin, anomalies, suites données.\n\nLe nombre et le parcours des rondes suivent les consignes de votre site.",
    "moto_trajet": "Moto, contrôle avant un long trajet :\n1. Pneus froids : pression du manuel, usure, clou ou coupure.\n2. Chaîne : tension au jeu du manuel, propre, graissée la veille.\n3. Huile : moto droite, au hublot. Liquide de refroidissement entre mini et maxi, moteur froid.\n"
                   "4. Freins : plaquettes, niveau de liquide, levier ferme.\n5. Feux, clignotants, stop aux deux commandes, klaxon.\n6. Direction sans point dur, aucune fuite sous la fourche ni sous le moteur.\n7. Bagages bas et serrés, rien près de l'échappement ni de la roue. Avec du poids : pression et réglage du manuel.\n\n"
                   "À emporter : papiers, kit de réparation de pneu, gants de rechange, gilet jaune, chargeur, numéro d'assistance. Pause toutes les deux heures, ou avant selon la fatigue et le froid.",
    "langue": "Parler à un patient qui ne comprend pas le français :\n1. Ouvrez un traducteur vocal sur le téléphone, mode conversation. Avec moi : « mode interprète ».\n2. Montrez une carte du monde ou une liste de langues : il pointe la sienne.\n"
              "3. Phrases de cinq mots, une idée à la fois. Parlez lentement, sans crier.\n4. Montrez : votre badge, la chaise, l'horloge pour l'attente, une échelle de douleur.\n5. Faites répéter ou montrer pour vérifier qu'il a compris.\n"
              "6. Prévenez l'infirmier d'accueil : l'hôpital peut appeler un interprète. Pour un soin, n'utilisez pas un proche, encore moins un enfant.\n\nPhrases utiles à traduire d'avance : « Je suis agent de sûreté. » « Asseyez-vous ici, on vous appellera. » « Avez-vous mal ? Montrez-moi. »",
    "plainte": "Porter plainte après une agression au travail :\n1. Soins d'abord : faites constater les blessures, même légères, et le choc. Demandez un certificat médical descriptif. L'incapacité totale de travail (ITT) est fixée par un médecin.\n"
               "2. Plainte dans n'importe quel commissariat ou gendarmerie : ils ne peuvent pas la refuser. Une main courante ne lance pas d'enquête. Délai légal : six ans pour un délit, un an pour une contravention.\n"
               "3. Le récit, dans l'ordre : date, heure, lieu exact, qui, gestes, paroles entre guillemets, conséquences, témoins. Des faits, aucune supposition.\n4. Précisez votre fonction : agresser un agent chargé de la sécurité ou un professionnel de santé peut aggraver la peine.\n"
               "5. Apportez : pièce d'identité, certificat, photos, rapport interne, noms des témoins. Demandez à l'employeur de conserver la vidéo tout de suite.\n6. Relisez avant de signer, demandez le récépissé et la copie.\n\n"
               "En parallèle : accident du travail déclaré sous 24 heures, soutien de l'employeur. Adresse professionnelle possible à la place de la vôtre : demandez-le. Aide gratuite aux victimes : 116 006.\nSource : https://www.service-public.gouv.fr/particuliers/vosdroits/F1435",
    "permis_g": "Permis G, travailler en Suisse en habitant en France :\nAvantages :\n- Salaire suisse, logement et vie en France.\n- Pas de déménagement, famille sur place.\n- Choix de l'assurance maladie : suisse (LAMal) ou française (CMU frontalier), dans les trois mois. Choix en principe définitif.\n"
                "- Permis valable 5 ans si le contrat dure au moins un an, sinon la durée du contrat.\nLimites :\n- Retour au domicile au moins une fois par semaine.\n- Trajets quotidiens, vignette, risque de change.\n- Impôts selon le canton : à la source en Suisse ou en France.\n- Chômage versé par la France.\n"
                "- Pas de droit d'établissement, contrairement au permis B.\nDe loin, seulement si vous vous rapprochez de la frontière.\nSource : https://www.sem.admin.ch/fr/faq-libre-circulation-des-personnes",
    "moto_tombee": "Moto tombée à l'arrêt :\n1. Coupe-circuit, contact coupé. Éloignez-vous de la circulation, vérifiez que personne n'est blessé.\n2. Première vitesse enclenchée si possible, sinon frein avant serré : elle ne roulera pas.\n3. Tombée à droite : dépliez la béquille avant de relever.\n"
                   "4. Dos contre la selle, fesses au bord. Une main sur la poignée basse, guidon tourné vers le sol, l'autre sur une partie solide du cadre. Dos droit, poussez avec les jambes, à petits pas en arrière.\n5. À deux si vous pouvez. Trop lourde : attendez de l'aide.\n"
                   "6. Avant de repartir : fuite d'essence ou d'huile, leviers, sélecteur, guidon droit, commandes, feux. Attendez cinq minutes, puis démarrez. Fumée brève possible.\n7. Levier cassé ou guidon tordu : ne roulez pas.\n\nPhotos avant de relever si quelqu'un l'a fait tomber : utile pour l'assurance.",
    "vie_sion": "Sion, une personne seule, par mois (repères 2026) :\n- Loyer d'un 2,5 pièces, charges comprises : 1 100 à 1 550 CHF.\n- Assurance maladie obligatoire : environ 450 CHF.\n- Impôts : 330 à 550 CHF, selon le salaire.\n- Courses : 370 à 500 CHF.\n"
                "- Électricité, internet, assurance ménage : environ 220 CHF.\n- Transports publics : 80 à 150 CHF.\n\nTotal : 2 550 à 3 420 CHF, avant sorties, vêtements, dentiste et vacances.\nPour vivre à l'aise : visez au moins 4 000 CHF net.\n"
                "Au départ, prévoyez aussi la garantie de loyer, jusqu'à trois mois.\n\nSources : annonces immobilier.ch et homegate.ch, Budget-conseil Suisse.",
    "patient_reste": "Patient sorti qui refuse de partir :\n1. Prévenez l'infirmier d'accueil et le cadre : la sortie est une décision médicale, pas la vôtre.\n2. Restez à deux, calmes, à bonne distance, sans bloquer la sortie.\n3. Demandez pourquoi : « Qu'est-ce qui vous empêche de partir ? » Souvent : pas de transport, pas de logement, peur, douleur.\n"
                     "4. Douleur ou malaise : rappelez un soignant tout de suite.\n5. Pas de solution pour dormir ou rentrer : le cadre appelle l'assistante sociale, le 115 ou un taxi.\n6. Refus qui dure : le cadre prévient l'administrateur de garde. C'est lui qui décide de l'éviction.\n7. Menaces ou violences : reculez, alertez, police au 17.\n\n"
                     "Ne le poussez pas, ne le portez pas dehors. Notez l'heure, les paroles exactes et les personnes prévenues.",
    "lutte_styles": "Lutte libre ou gréco-romaine :\n- Prises : tout le corps en libre. En gréco, au-dessus de la ceinture seulement ; aucune attaque ni défense avec les jambes.\n- Techniques phares : passages aux jambes en libre ; ceintures, bras à la volée et arrachés en gréco.\n"
                    "- Écart qui arrête le combat : 10 points en libre, 8 en gréco.\n- Aux Jeux : hommes dans les deux styles, femmes en libre.\n\nCommun aux deux : deux périodes de 3 minutes, victoire immédiate par tombé. À l'entraînement, la gréco développe le corps à corps, la libre les changements de niveau.",
    "reprise_course": "Reprise de la course, 4 semaines, 3 séances par semaine, jamais deux jours de suite. Avant chaque séance : 5 minutes de marche rapide.\n\n- Semaine 1 : 8 fois 1 min de course, 2 min de marche (24 min).\n- Semaine 2 : 7 fois 2 min de course, 2 min de marche (28 min).\n- Semaine 3 : 5 fois 4 min de course, 2 min de marche (30 min).\n- Semaine 4 : 3 fois 8 min de course, 2 min de marche (30 min).\n\n"
                      "Allure : vous devez pouvoir parler. Trop dur : refaites la même semaine. Douleur au tibia, au genou ou au tendon : deux jours de repos.\nAprès une nuit de travail : dormez d'abord, courez ensuite.",
    "etsy_seo": "Référencement d'un planner sur Etsy :\n1. Titre court, moins de 15 mots, le produit en premier : « Planner travail de nuit, PDF imprimable A4 ».\n2. Les 13 tags, tous remplis, 20 caractères au plus, plusieurs mots chacun, sans répétition.\n3. Catégorie et attributs complets : ils comptent comme des mots-clés.\n4. Première photo : le planner en situation, lisible sur téléphone.\n5. Première phrase de la description : pour qui, quel format, ce qui est livré.\n\n"
                "Exemples de tags : planner nuit, travail de nuit, planning infirmière, planning 3x8, agenda imprimable, planner hebdomadaire, suivi du sommeil, cadeau infirmière, équipe de nuit, planning soignant, organiseur PDF, planner français, routine de nuit.\n\nEnsuite : attendez 30 jours, gardez ce qui amène des visites (Statistiques de la boutique), changez le reste.\nSource : guide du vendeur Etsy.",
    "dormir_bruit": "Dormir le jour malgré le bruit :\n1. Bouchons en mousse bien enfoncés : jusqu'à 30 dB en moins environ. En silicone moulé si la mousse gêne.\n2. Bruit de fond régulier par-dessus : ventilateur ou bruit blanc, volume bas. Il masque les bruits soudains, ceux qui réveillent.\n3. Chambre la plus éloignée de la rue, fenêtre fermée, boudin sous la porte, rideau épais.\n4. Noir complet : rideaux occultants ou masque.\n"
                    "5. Téléphone en silencieux, sauf deux contacts d'urgence. Un mot aux voisins : « Je travaille de nuit, je dors de 8 h à 15 h. »\n6. Couchez-vous dès le retour, avant le pic de bruit de la matinée. Il manque des heures : sieste d'1 h 30 avant de reprendre.\n\nGardez une alarme audible malgré les bouchons, et le détecteur de fumée.",
    "a2_a_tableau": "| | Permis A2 | Permis A |\n|---|---|---|\n| Âge | 18 ans | 20 ans au plus tôt |\n| Motos | 35 kW au plus (47,5 ch) | Toutes, sans limite |\n| Rapport poids | 0,2 kW par kg au plus | Aucun |\n| Moto bridée | Oui, si elle fait 70 kW au plus d'origine | Sans objet |\n| Comment l'obtenir | Code moto, plateau, circulation | 2 ans de permis A2, puis 7 h de formation |\n| Examen | Oui | Aucun |\n\nEn France, le permis A ne s'obtient plus directement : l'A2 est obligatoire avant.",
    "camera_pieton": "Agent de sécurité privée en France : pas encore autorisé en pratique.\n- La loi du 18 août 2026 (article 53) crée une expérimentation de trois ans. Elle attend un décret : aucun trouvé au 28/12/2026.\n- D'ici là, ne portez pas de caméra, même achetée par vous.\n\nCe que la loi prévoit ensuite :\n- Caméra visible, avec un voyant pendant l'enregistrement.\n- Seulement en cas d'incident ou de risque d'incident, jamais en continu.\n- Seulement dans les lieux dont vous avez la garde.\n- Personnes filmées informées.\n- Vous n'accédez pas à vos propres images ; effacement après un mois, sauf procédure.\n\n"
                     "À l'hôpital, le secret médical s'ajoute : demandez la règle à votre direction.\nSource : loi n° 2026-798 du 18 août 2026.",
    "claquement": "Claquement au démarrage à froid :\n- Il disparaît en 2 à 5 secondes : le plus souvent les poussoirs hydrauliques, le temps que l'huile monte. Pas urgent.\n- Il dure une minute ou plus, puis baisse à chaud : huile trop basse ou trop vieille, poussoir usé, ou petite fuite d'échappement au collecteur.\n- Il reste à chaud, ou il suit l'accélération : garage rapidement.\n- Voyant d'huile rouge ou bruit sourd et fort : coupez le moteur, ne roulez plus.\n\n"
                  "À faire aujourd'hui : moteur froid, voiture à plat, vérifiez le niveau d'huile. Complétez avec l'huile du carnet. Filmez le bruit au démarrage : le mécanicien en aura besoin.",
    "restes": "Trois jours au plus, dans une boîte fermée, à 4 °C (repère de l'Anses pour les plats faits maison).\n- Mettez au frigo dans les deux heures après la cuisson.\n- Œuf cru, viande hachée, poisson ou crème : plutôt le lendemain.\n- Réchauffez bien chaud, une seule fois.\n- Au-delà : congelez dès le premier jour, en portions.",
    "zone_medecin": "Quelqu'un se dit médecin et veut entrer :\n1. Restez poli et devant la porte : « Bonsoir docteur, je vérifie et je vous ouvre tout de suite. »\n2. Demandez le badge de l'établissement ou la carte professionnelle, le nom et le service.\n3. Pas de badge : appelez l'infirmier d'accueil, le service ou le standard. C'est le service qui confirme, pas la personne.\n"
                    "4. Confirmé : faites accompagner, notez le nom et l'heure.\n5. Non confirmé : refus calme, proposez la salle d'attente. Il insiste ou force : renfort, cadre, puis 17.\n6. Urgence vitale annoncée : appelez le soignant en même temps que vous vérifiez, sans quitter la porte.\n\nNe gardez jamais sa carte et ne le retenez pas. Une blouse n'est pas une preuve.",
    "assurance_auto": "| | Tiers | Tiers étendu | Tous risques |\n|---|---|---|---|\n| Dégâts causés aux autres | Oui | Oui | Oui |\n| Vol, incendie, bris de glace | Non | Oui | Oui |\n| Votre voiture, accident responsable | Non | Non | Oui |\n| Vos blessures | Option « conducteur » | Option « conducteur » | Souvent incluse |\n| Pour qui | Voiture de faible valeur | Voiture moyenne, garée dehors | Voiture récente ou à crédit |\n\n"
                      "Repère : si la prime annuelle de plus dépasse 10 % de la valeur de la voiture, le tous risques vaut rarement le coup. Voiture de plus de 15 ans : tiers ou tiers étendu, avec une bonne garantie du conducteur.\nComparez toujours les franchises et le plafond « conducteur ».",
    "cession": "Je ne le crée pas moi-même : seul le formulaire officiel est accepté, Cerfa 15776*02, gratuit, à remplir en ligne.\nhttps://www.service-public.gouv.fr/particuliers/vosdroits/R20300\n\nDans l'ordre :\n1. Carte grise à votre nom, en votre possession. Sans elle, pas de vente : refaites-la d'abord.\n2. Contrôle technique de moins de 6 mois (voiture de plus de 4 ans).\n3. Certificat de situation administrative, gratuit.\n"
               "4. Certificat de cession en deux exemplaires, signés par vous et l'acheteur, avec l'heure.\n5. Carte grise barrée, « Vendu le … à … h », signée.\n6. Sous 15 jours : déclaration en ligne sur France Titres. Donnez le code de cession à l'acheteur.\n\nPaiement : virement vérifié sur votre compte, ou chèque de banque appelé à la banque avant de donner les clés. Prévenez votre assureur le jour même.",
    "suisse_reste": "Pour partir en Suisse, dans l'ordre :\n1. CV complet : téléphone, e-mail, nationalité, date d'embauche à l'hôpital.\n2. Cinq candidatures par semaine : sociétés de sécurité, hôpitaux, sites industriels. Dites « cherche des offres de sécurité en Valais ».\n3. Contrat signé : il ouvre le permis de séjour. L'employeur demande aussi l'autorisation cantonale d'agent ; votre SSIAP et votre carte française ne la remplacent pas.\n"
                    "4. Démission : vérifiez votre préavis avant d'écrire la date.\n5. Logement : deux à trois mois de loyer en garantie. Dites « cherche un studio à Sion ».\n6. Dans les 14 jours après l'arrivée : annonce à la commune.\n7. Dans les 3 mois : assurance maladie obligatoire.\n8. Côté France : impôts, CPAM, banque, assurances, résiliation du logement.\n9. Voiture et moto : à déclarer à la douane suisse comme effets de déménagement.\n\n"
                    "À faire cette semaine : points 1 et 2. Dites « checklist Suisse » pour la liste à cocher.",
    "patient_fume": "Un patient fume aux urgences :\n1. Risque immédiat : oxygène, gel hydroalcoolique, poubelle. Approchez-vous sans courir, porte ouverte.\n2. « Bonjour, il y a de l'oxygène ici, ça peut prendre feu. Éteignez-la sous l'eau, s'il vous plaît. » Donnez la raison avant l'interdiction.\n3. Vérifiez que tout est éteint : poubelle, papier, cuvette. Aérez.\n"
                    "4. Prévenez l'infirmier : manque de tabac, agitation ou confusion se soignent. Il peut proposer un substitut, ou dire s'il peut sortir fumer.\n5. Refus : ne lui arrachez rien. Éloignez les autres, appelez un collègue et le cadre.\n6. Alarme déclenchée : appliquez la consigne incendie, levez le doute sur place.\n\nNotez l'heure, le lieu et la réaction. Interdit partout dans l'hôpital, cigarette électronique comprise.",
    "menu_nuit": "Une journée type, poste de 19 h à 7 h :\n- 15 h, réveil : 80 g de flocons d'avoine, 250 g de skyr, une banane, une poignée de noix.\n- 18 h, avant le poste : 150 g de poulet, 100 g de riz pesé cru, légumes, huile d'olive.\n- 23 h 30, vrai repas : 3 œufs ou une boîte de thon, 250 g de pommes de terre, légumes.\n- 4 h, léger : fromage blanc et un fruit. Rien de gras ni de sucré, c'est l'heure du coup de barre.\n- 7 h 30, avant de dormir : un yaourt et deux tartines, si vous avez faim.\n\n"
                 "Total : environ 150 g de protéines. Repère : 1,6 à 2 g par kilo de poids et par jour.\nEau toute la nuit, dernier café avant 1 h. Pesez-vous une fois par semaine : 250 à 500 g de plus par mois suffisent. Rien ne bouge en deux semaines : ajoutez 50 g de riz.",
    "visio_suisse": "Entretien en visio avec une société suisse :\n\nAvant\n- Testez le lien, le son et la caméra la veille. Téléphone chargé en secours, numéro du recruteur noté.\n- Caméra à hauteur des yeux, lumière en face, fond neutre. Tenue comme en vrai.\n- Lisez leur site : clients, villes, type de sites gardés.\n- Sous la main : CV, diplômes, dates exactes, préavis, date d'arrivée possible.\n\nPendant\n- Connecté 5 minutes avant. Regardez la caméra quand vous parlez.\n- Présentation en une minute : métier actuel, un incident bien géré, pourquoi la Suisse.\n"
                    "- Salaire : donnez un montant brut par an en francs, pas un net en euros.\n- Attendus : ponctualité, réponses concrètes, jamais de critique de l'employeur actuel.\n\nQuestions à poser\n1. L'entreprise demande-t-elle l'autorisation cantonale pour moi ?\n2. Horaires, nuits, taux et secteur ?\n3. Formation interne et suite du recrutement ?\n\nAprès : un mail de remerciement le jour même. Dites « prépare ma présentation pour l'entretien » pour vous entraîner.",
    "moto_arret": "Moto arrêtée trois semaines :\n1. Batterie : le démarreur peine ou le tableau faiblit ? Chargeur, pas de démarrages répétés.\n2. Pneus à froid : la pression exacte est dans le manuel. Ils perdent un peu chaque semaine.\n3. Freins : pressez les leviers, faites rouler et freinez à 10 km/h. Un voile de rouille sur les disques part en quelques freinages.\n4. Chaîne : graissée, sans rouille, 25 à 35 mm de jeu environ (la valeur exacte est dans le manuel).\n5. Niveau d'huile, traces sous la moto, liquide de frein.\n6. Feux, clignotants, klaxon.\n\n"
                  "Premiers kilomètres doux : pneus froids et disques à nettoyer. Levier mou, fuite ou témoin allumé : ne partez pas. Arrêts fréquents l'hiver : chargeur d'entretien et réservoir plein.",
    "triangle_feu": "Le triangle du feu : trois éléments, il en manque un, pas de feu.\n- Combustible : ce qui brûle (bois, essence, gaz).\n- Comburant : l'oxygène de l'air.\n- Énergie d'activation : la chaleur, une étincelle, une flamme.\n\nÉteindre, c'est retirer un côté :\n- Refroidir (eau) : on enlève la chaleur.\n- Étouffer (couverture, CO2, couvercle) : on enlève l'oxygène.\n- Isoler ou couper (vanne de gaz, déblayer) : on enlève le combustible.\n\n"
                    "Classes de feu : A solides, B liquides, C gaz, D métaux, F huiles de cuisson.\nÀ retenir : jamais d'eau sur une huile en feu ; CO2 près d'un appareil électrique ; feu de gaz, fermez la vanne avant tout.\nPiège d'examen : on parle aussi de tétraèdre du feu, avec la réaction en chaîne (radicaux libres) comme quatrième élément.\n\nDites « fiches de révision SSIAP » pour vous tester.",
    "vacances_clients": "À copier :\n\n« Bonjour, petite info : je suis en congés la semaine prochaine, du [date] au [date]. Pas de séance ces jours-là. Je reprends le [date] : dites-moi quel créneau vous va, je vous le réserve. D'ici là, gardez deux séances légères et beaucoup de marche. À très vite ! »\n\nEnvoyez-le aujourd'hui, puis un rappel la veille du départ. Forfait en cours : ajoutez « Votre forfait est prolongé d'une semaine. »",
    "rapport_methode": "Rapport d'incident, visiteur qui filme et insulte :\n1. En-tête : date, heure exacte, lieu précis, votre nom et votre fonction.\n2. Faits dans l'ordre, une ligne par heure : « 22 h 10 : j'ai vu un homme filmer l'infirmière avec son téléphone. »\n3. Paroles exactes, entre guillemets, même grossières. Jamais « il a été insultant » seul.\n4. Vos mots et vos gestes : demande d'arrêter, rappel du droit à l'image, renfort appelé.\n"
                       "5. Personnes : description, tenue, identité si connue. Soignante : fonction et initiales.\n6. Témoins, numéro de caméra et créneau à conserver.\n7. Suites : cadre prévenu, police, plainte de l'infirmière (l'hôpital peut l'accompagner).\n\nPas d'avis ni de diagnostic : « il titubait et sentait l'alcool », pas « il était ivre ». Écrivez avant la fin du poste.\n\nRacontez-moi ce qui s'est passé avec les heures : je rédige le rapport en Word.",
    "arnaque_emploi": "Offre d'emploi suisse, vérifiez dans l'ordre :\n1. Entreprise : registre officiel zefix.ch. Nom, adresse et activité doivent correspondre.\n2. Adresse mail : domaine de l'entreprise, pas Gmail ni un nom presque identique.\n3. Argent : frais de dossier, de permis, de logement ou de formation à avancer = arnaque.\n4. Documents : ni passeport, ni coordonnées bancaires avant un vrai entretien et un contrat.\n5. Salaire trop beau, embauche sans entretien, échanges seulement sur WhatsApp : arrêtez.\n6. Appelez le numéro du site officiel, pas celui de l'annonce.\n\n"
                      "Sécurité : l'employeur doit être une entreprise autorisée dans le canton, demandez-lui le numéro d'autorisation.\nDéjà payé ou envoyé vos papiers : banque tout de suite, plainte, et 17Cyber.",
    "permis_suisse": "En Suisse, c'est le plus souvent un seul document : le permis de séjour indique aussi le droit de travailler.\n\nCitoyen de l'Union européenne :\n- Contrat en main, vous vous annoncez à la commune dans les 14 jours après l'arrivée, avant le premier jour de travail.\n- Permis L : contrat de moins d'un an. Permis B : un an ou plus.\n- Permis G : vous travaillez en Suisse et habitez en France.\n\nAutre nationalité :\n- L'employeur demande l'autorisation avant votre arrivée, avec des quotas et une priorité au marché local.\n\n"
                     "Agent de sécurité : il faut en plus l'autorisation cantonale d'exercer, demandée par l'employeur.\nSource : https://www.ch.ch/fr/etrangers-en-suisse/travailler-en-suisse/",
    "kdp_moment": "Aucun jour ni horaire magique prouvé sur Amazon. Ce qui compte : les ventes groupées des premiers jours.\n\nPlan simple :\n1. Six semaines avant : précommande Kindle, couverture et description définitives.\n2. Quatre semaines avant : 15 à 30 lectrices reçoivent le livre pour un avis honnête.\n3. Jour J : un jour où vous êtes libre, pas après une nuit. Annonce sur TikTok et Instagram, lien direct.\n4. Jours 1 à 7 : une vidéo par jour, prix de lancement bas, puis prix normal.\n5. Un mois après : promotion avec Kindle Select.\n\n"
                  "Dark romance : bonnes périodes, janvier, avant l'été, octobre. Évitez la semaine de Noël sans publicité : beaucoup de bruit.\nKDP met jusqu'à 72 heures à valider : ne publiez pas la veille.",
    "crampe": "Crampe au mollet pendant un combat.\nAvant :\n- Mollets entraînés : 3 fois 15 montées sur pointes, deux fois par semaine, jambe tendue puis pliée.\n- Pas de perte de poids brutale la veille : c'est le piège le plus courant en lutte.\n- Boire régulièrement, repas normalement salé, 3 heures avant.\n- Échauffement de 15 minutes, chaussures pas trop serrées.\n\nSur le tapis :\n- Tirez les orteils vers le tibia, genou tendu, 20 à 30 secondes. Arbitre prévenu si besoin.\n- Puis massage et quelques pas.\n\n"
              "La cause principale est la fatigue du muscle, plus que le manque de magnésium. Crampes la nuit, à répétition, ou mollet chaud et gonflé : médecin.",
    "rayure": "Test : passez l'ongle sur la rayure.\n- Il n'accroche pas : le vernis seul est touché, ça part.\n- Il accroche : retouche de peinture ou carrossier, polir ne suffira pas.\n\nRayure légère :\n1. Lavez, séchez, à l'ombre, tôle froide.\n2. Ruban de masquage sur les joints et plastiques.\n3. Noisette de polish sur un tampon mousse ou microfibre propre, zone de 20 cm sur 20.\n4. Passes croisées, pression légère, 2 à 3 minutes. Essuyez, regardez à la lampe, recommencez une fois au plus.\n5. Cire de protection.\n\n"
              "Essayez d'abord sur un coin caché. Un chiffon sale fait plus de rayures qu'il n'en enlève.",
    "proche_attente": "Un proche s'énerve à cause de l'attente :\n1. Mettez-vous de côté, pas en face, voix basse, mains visibles.\n2. Laissez-le finir. Puis : « Je comprends, attendre sans nouvelles, c'est dur. »\n3. Expliquez une seule fois : « Ici on passe par gravité, pas par ordre d'arrivée. Ceux qui passent avant sont plus en danger. »\n4. Donnez du concret : « Je demande à l'infirmière où ça en est et je reviens vous voir dans dix minutes. » Et revenez, même sans nouvelle.\n"
                      "5. Son proche va moins bien ? Appelez le soignant tout de suite.\n6. Il crie encore : une limite claire. « Je vous aide, mais sans cris. Sinon je devrai vous faire sortir. »\n\nÀ éviter : « calmez-vous », « ce n'est pas moi », promettre un délai. Seul face à lui et ça monte : renfort avant, pas après.",
    "double_nelson": "Double nelson, règles internationales de lutte :\n- Autorisé seulement de côté, sans utiliser les jambes sur le corps de l'adversaire. De face ou de derrière avec les jambes : prise interdite.\n- Interdit en lutte féminine, debout comme au sol.\n- Interdit en U15 et U17, de face comme de côté.\n\nPour rester dans la règle, au sol : placez-vous perpendiculaire à l'adversaire, passez les bras sous ses aisselles, mains sur l'arrière de la tête, coudes serrés. Tournez-le en marchant vers sa tête, poitrine lourde. Pression lente et vers l'épaule, jamais vers le bas dans l'axe du cou.\n\n"
                     "Arrêtez au premier signal ou si le menton touche la poitrine : risque réel pour les cervicales. En cours avec un débutant, préférez le nelson simple.\nSource : règlement de lutte UWW, prises interdites.",
    "quotient_caf": "Quotient familial de la CAF : un chiffre qui mesure les ressources de votre foyer par mois. Il fixe le tarif de la cantine, de la crèche ou des loisirs.\n\nCalcul : (revenus imposables de l'année ÷ 12 + prestations du mois) ÷ nombre de parts.\n- Couple ou personne seule : 2 parts.\n- 1er et 2e enfant : une demi-part chacun. 3e : une part. Suivants : une demi-part.\n- Enfant handicapé : une demi-part de plus.\n\nExemple : 24 000 € par an, personne seule, sans prestation : 2 000 ÷ 2 = 1 000.\n\n"
                    "Le trouver : caf.fr, Mon Compte, Mes attestations. Pas allocataire : la mairie le calcule avec l'avis d'imposition. Ce n'est pas le quotient familial des impôts, qui compte autrement.\nSource : https://www.caf.fr",
    "sans_abri": "Une personne sans abri dort dans le hall :\n1. Regardez d'abord si elle va bien : elle respire, elle répond ? Pas de réponse ou froid extrême : soignant tout de suite.\n2. Seule, calme, elle ne gêne pas : dites bonjour, demandez si elle a besoin de soins. Un hôpital ne refuse pas quelqu'un qui en demande.\n3. Prévenez l'infirmier d'accueil et suivez la consigne de votre établissement pour la nuit.\n4. Hébergement : 115, gratuit, jour et nuit. Appelez avec elle. La permanence d'accès aux soins (PASS) prend le relais le matin.\n"
                 "5. Il faut libérer le passage : proposez une place précise, pas « dehors ». Laissez-lui le temps de rassembler ses affaires.\n6. Refus agressif, fumée, alcool : renfort, puis le cadre décide.\n\nNe touchez pas à ses affaires sans elle. Grand froid : ne faites sortir personne sans l'accord du cadre. Notez l'heure et ce qui a été proposé.",
    "rester_apres": "On vous demande de rester après votre nuit :\n- Demandez qui le demande, pour combien de temps et par écrit (mail ou SMS du cadre).\n- L'employeur peut imposer des heures supplémentaires pour une vraie nécessité de service, dans les limites du temps de travail.\n- Repos : 12 heures d'affilée entre deux postes à l'hôpital public, 11 heures dans le privé. Votre prochaine prise de poste doit être décalée.\n- Amplitude : au-delà de 12 heures de poste, la demande n'est plus normale.\n- Ces heures sont récupérées ou payées. Notez-les vous-même.\n\n"
                    "Trop fatigué pour travailler ou conduire : dites-le clairement et par écrit, « je ne suis plus en état d'assurer la sécurité ». Ne quittez pas le poste sans relève ni sans prévenir : c'est ce qui pourrait vous être reproché.\nÇa se répète : syndicat, représentant du personnel ou inspection du travail.\nÀ vérifier dans votre contrat ou auprès des ressources humaines.",
    "carte_avalee": "Carte avalée par un distributeur :\n1. Restez devant une minute ou deux : elle ressort parfois. N'acceptez l'aide de personne et ne retapez pas votre code.\n2. Regardez la fente : pièce qui bouge, fil, plastique collé ? C'est un piège : n'y touchez pas, opposition et police.\n3. Agence ouverte : entrez, avec une pièce d'identité.\n4. Agence fermée : bloquez la carte dans l'application de votre banque. Impossible : opposition au 0 892 705 705, jour et nuit (appel payant).\n5. Notez l'adresse, l'heure et le numéro de l'appareil. Vérifiez vos comptes pendant deux semaines.\n\n"
                    "Un numéro collé sur le distributeur peut être faux : prenez celui de l'application ou du dos d'un relevé. Votre banque ne vous demandera jamais votre code.",
    "sms_anniv": "À copier :\n\n« Joyeux anniversaire ! Merci pour tout ce que tu fais, je ne le dis pas assez. J'espère que cette année t'apportera du repos, de la santé et plein de bons moments ensemble. Je t'embrasse très fort. »\n\nPlus court : « Joyeux anniversaire ! Je pense fort à toi, je t'aime. À très vite. »\n\nAjoutez un souvenir précis à vous deux : c'est ce qu'on relit. Pour une image à envoyer avec, dites « fais une carte d'anniversaire pour ma mère ».",
    "chaton": "Un chaton arrive à la maison :\nAvant\n- Une pièce calme : litière d'un côté, eau et nourriture de l'autre, cachette, griffoir.\n- La même nourriture et la même litière que chez l'éleveur, au moins deux semaines.\n- Fenêtres fermées, fils, élastiques et plantes hors de portée. Le lys est mortel pour les chats.\n\nPremier jour\n1. Posez la caisse ouverte dans la pièce, laissez-le sortir seul.\n2. Montrez la litière. Asseyez-vous par terre, il viendra.\n3. Une ou deux personnes à la fois, pas de bruit fort.\n4. Première nuit : laissez un tissu qui sent l'éleveur.\n\n"
              "Autre chat à la maison : pièces séparées une semaine, échange de couvertures, puis rencontres courtes.\nGrande race : grande litière et arbre à chat solide, il pèsera 5 à 9 kilos ou plus.\nPapiers : 12 semaines au moins pour un chat de race LOOF, puce, vaccins, certificat vétérinaire. Rendez-vous chez le vétérinaire dans la semaine.\nIl ne mange pas pendant 24 heures : appelez-le.",
    "sac_abandonne": "Sac abandonné, dans l'ordre :\n1. N'y touchez pas, ne le déplacez pas, ne l'ouvrez pas.\n2. Demandez à voix haute à qui il est. Regardez autour et, si possible, la vidéo : qui l'a posé, quand ?\n3. Propriétaire introuvable en quelques minutes, ou signe inquiétant (fils, odeur, bruit, dépôt volontaire) : reculez et faites reculer tout le monde.\n4. Appelez le 17 à distance du sac, puis votre responsable. Dites le lieu exact, la taille, la couleur, l'heure de découverte.\n5. Périmètre : personne ne passe, personne ne se place derrière une vitre.\n"
                     "6. Entrée des ambulances : prévenez aussitôt la régulation et l'accueil, pour dévier les véhicules vers un autre accès.\n7. Gardez les témoins. Guidez la police. Levée du périmètre sur son ordre seulement.\n\nÉvacuer ou non : c'est la direction ou la police qui décide, selon votre procédure. Notez les heures.\nDites « schéma colis suspect » pour la version à afficher.",
    "defense_jambes": "On vous prend toujours en double jambe : trois causes, dans l'ordre.\n1. Trop haut. Pliez les genoux, hanches en arrière, tête plus haute que la sienne. Vos coudes restent devant les côtes.\n2. Trop loin des mains. Contrôlez un poignet ou la nuque : il ne peut pas entrer sans passer vos mains.\n3. Réaction en retard. Regardez ses hanches, pas ses épaules : elles baissent avant l'attaque.\n\nQuand il entre, trois barrières :\n- Mains sur sa tête et ses épaules, poussez vers le bas.\n- Avant-bras contre ses clavicules.\n- Sprawl : jambes jetées loin derrière, hanches lourdes sur son dos, un côté plus que l'autre.\n"
                      "Puis tournez vers son côté et passez derrière : deux points pour vous.\n\nIl tient déjà les jambes : écartez les pieds, une main sur la tête, l'autre passe sous son aisselle, tournez les hanches.\n\nTravail : 5 fois 1 minute de sprawls au signal, puis 5 rounds de 2 minutes où il n'attaque qu'en double jambe. Deux fois par semaine, un mois.",
    "resilier_auto": "Résilier une assurance auto ou moto :\n\nContrat de plus d'un an : à tout moment, sans motif ni frais.\n1. Choisissez le nouveau contrat, sans rien annuler vous-même.\n2. Demandez votre relevé d'information (bonus, sinistres) à l'assureur actuel.\n3. Signez : le nouvel assureur résilie l'ancien à votre place. Fin un mois après la demande, sans jour non couvert.\n4. Le trop-payé est remboursé sous 30 jours.\n\nMoins d'un an : à l'échéance (préavis de 2 mois), ou en cas de vente, de déménagement ou de changement de situation.\n"
                     "Vente : prévenez l'assureur, le contrat s'arrête le lendemain à minuit ; vous résiliez ensuite.\n\nNe restez jamais sans assurance, même pour un véhicule garé. Un service payant de résiliation ne sert à rien.\nSource : loi Hamon, article L113-15-2 du Code des assurances.",
    "patient_ivre_part": "Patient alcoolisé qui veut partir : c'est le médecin qui décide, pas vous.\n1. Prévenez tout de suite l'infirmier d'accueil et le médecin. Dites ce que vous voyez : il titube, il répond ou non, il a des clés de voiture.\n2. Gagnez du temps, sans le toucher : restez sur le côté, voix calme, « Le médecin arrive, asseyez-vous deux minutes. » Proposez d'appeler un proche.\n"
                         "3. Le médecin juge s'il est lucide.\n- Lucide : il peut sortir. Le soignant l'informe des risques et lui fait signer le refus ; s'il ne signe pas, deux membres du personnel l'attestent.\n- Pas lucide, ou danger pour lui ou pour les autres : l'équipe médicale peut le retenir, le temps nécessaire. Vous aidez sur sa demande, de façon proportionnée.\n"
                         "4. Danger immédiat avant l'arrivée du médecin (il va vers la route, il frappe) : protégez, appelez du renfort, puis la police au 17.\n5. Il prend le volant : 17 aussitôt, avec la plaque et la direction.\n6. Il est parti sans rien dire : signalez-le au soignant et au cadre de garde, avec l'heure, la tenue, la direction.\n\nNotez les heures et le nom de celui qui a décidé.\nSource : ministère de la Santé, fiche 14 de l'Observatoire des violences.",
    "famille_nombreuse": "Grande famille à l'entrée des urgences : gagnez un interlocuteur, pas un bras de fer.\n1. Placez-vous de côté, pas en barrage, mains visibles. Prévenez un collègue dès maintenant, discrètement.\n2. Cherchez la personne la plus calme ou la plus écoutée. « Bonsoir, je comprends votre inquiétude. Je vais vous aider. Qui parle pour la famille ? »\n"
                         "3. Demandez à l'infirmier d'accueil : le patient est-il là, peut-il recevoir quelqu'un, combien de personnes ? C'est le service qui décide. En général, un accompagnateur.\n4. Annoncez la règle avec une solution : « Une personne entre maintenant. Vous pouvez vous relayer. Les autres attendent ici, je reviens vers vous à [heure]. »\n5. Tenez cette heure, même sans nouvelle. Le silence fait monter la colère.\n6. Libérez l'entrée des ambulances et la porte : déplacez le groupe vers un lieu plus calme.\n\n"
                         "Ne dites jamais rien sur l'état du patient, même « ça va aller » : seul un soignant informe.\nDécès ou état grave : demandez au cadre un local à part et un médecin pour la famille.\nMenaces ou passage en force : reculez, renfort, alarme, puis le 17. Ne retenez pas quinze personnes seul.\nNotez l'heure, le nombre de personnes et ce qui a été dit.",
    "collegue_retard": "Collègue toujours en retard à la relève : parlez-lui avant de monter plus haut.\n1. Notez d'abord trois faits : dates, heure prévue, heure réelle. Rien d'autre.\n2. Voyez-le seul, hors de la relève, sans public.\n3. Dites : « Mardi, jeudi et samedi, j'ai été relevé 20 minutes après l'heure. Je finis fatigué et ces minutes ne sont pas payées. Qu'est-ce qui coince ? »\n4. Laissez-le répondre. Puis demandez un accord précis : « Tu m'appelles avant l'heure si tu as du retard, et on échange le temps rendu. »\n"
                       "5. Pas de reproche sur sa personne, ni « toujours », ni « jamais ».\n\nÇa continue après deux semaines : responsable, par écrit, avec les heures seulement.\nEn attendant, ne quittez pas le poste avant la relève. Inscrivez l'heure réelle de départ dans la main courante : ce temps est du travail.",
    "etsy_sans_pub": "Première vente Etsy sans publicité :\n1. Une cible très étroite : « planner infirmière de nuit », pas « planner 2027 ».\n2. Tapez ces mots dans la recherche Etsy. Gardez les phrases proposées : ce sont de vraies recherches.\n3. Titre : la phrase principale au début, lisible par un humain. 13 étiquettes de 20 caractères au plus, toutes différentes.\n4. Première photo : le planner rempli, sur un bureau, lisible en petit. Ensuite : chaque page, les formats, comment l'imprimer.\n"
                     "5. Cinq à dix annonces proches plutôt qu'une seule : une par métier ou par format.\n6. Prix d'appel simple, puis un lot de trois. Etsy retient des frais de mise en ligne et de vente : vérifiez ce qui reste.\n7. Trafic gratuit : Pinterest, trois épingles par annonce et par semaine. TikTok : le planner qu'on remplit, sans parler.\n8. Premier acheteur : message court, demande d'avis honnête. Jamais d'avis d'un proche : interdit.\n\n"
                     "Au bout de 30 jours : beaucoup de vues sans vente, changez photo et prix. Peu de vues, changez titre et étiquettes.",
    "seance_debutant": "Séance de lutte, débutants, 1 heure :\n1. 0 à 10 min, échauffement : course légère, pas chassés, roulades avant et arrière, mobilité épaules et hanches. Pas de pont sur la tête : le cou n'est pas prêt.\n2. 10 à 15 min, chutes : tomber sur le côté, menton rentré, bras qui ne se tend jamais derrière.\n3. 15 à 25 min, garde et déplacements : pieds jamais croisés, dos droit. Jeu : toucher le genou de l'autre sans se faire toucher. 4 fois 1 min.\n"
                       "4. 25 à 40 min, une seule technique : la simple jambe. À vide 5 fois, partenaire immobile 10 fois, partenaire qui recule 10 fois. Changez de rôle.\n5. 40 à 52 min, jeux d'opposition : sortir l'autre du cercle, puis départ à genoux, le mettre sur le dos. 6 fois 1 min, 1 min de repos.\n6. 52 à 60 min, retour au calme : respiration, étirements doux, une chose apprise par personne.\n\n"
                       "Partenaires de poids proche, à 10 % près. Signal d'arrêt immédiat : deux tapes. Ongles courts, bijoux enlevés, tapis obligatoire.\nLes débutants se fatiguent vite : s'ils perdent la posture, arrêtez l'exercice.",
    "cdd_cdi_suisse": "Contrat fixe ou indéterminé en Suisse, pour un agent :\n\nDurée indéterminée (CDI) :\n- Chacun peut partir sans motif particulier, avec un préavis : 7 jours pendant l'essai, 1 mois la première année, 2 mois de la 2e à la 9e, 3 mois ensuite.\n- Essai : 1 mois, 3 mois au plus si c'est écrit.\n\nDurée déterminée (CDD) :\n- Il s'arrête seul à la date prévue. Avant, pas de démission ni de renvoi ordinaire, sauf si le contrat le permet.\n- Pas de prime de fin de contrat, contrairement à la France.\n- S'il continue après la date, il devient un CDI.\n\n"
                      "Ce qui change pour vous :\n- Permis : contrat d'un an ou plus, en principe permis B ; moins d'un an, permis L.\n- Logement : un CDI rassure les régies.\n- Un CDI suisse protège moins qu'un CDI français.\n\nÀ lire avant de signer : heures garanties par mois, taux, nuits, convention collective de la sécurité (ses délais peuvent différer).\nSource : Code des obligations, articles 334 à 335c.",
    "journaliste": "Journaliste devant les urgences :\nSur le trottoir, la voie publique : il peut filmer. Vous ne pouvez ni l'arrêter, ni prendre sa caméra, ni faire effacer.\nDans l'enceinte ou les locaux : autorisation de la direction obligatoire.\n\n1. « Bonsoir, sûreté de l'hôpital. Pour quel média travaillez-vous ? Avez-vous l'accord de la direction ? »\n2. Pas d'accord écrit : prévenez l'administrateur de garde et le service communication. Eux seuls autorisent.\n3. En attendant, invitez-le à rester hors de l'enceinte, entrée des ambulances libre.\n"
                   "4. Protégez les patients : écran, autre entrée, brancard tourné. Un patient reconnaissable filmé sans accord, c'est sa vie privée. Notez l'heure et le média.\n5. Il insiste à l'intérieur : responsable, puis police. Aucun geste sur lui ni sur son matériel.\n\nMicro tendu : « Je ne suis pas habilité à répondre, voyez la direction. » Rien d'autre, même hors caméra.\nVotre règlement intérieur fait foi.",
    "client_annule": "Client qui annule une heure avant. Message prêt :\n« Bonjour [prénom], bien noté, j'espère que tout va bien. Je peux te proposer [jour] à [heure] ou [jour] à [heure]. Pour rappel, une séance annulée moins de 24 h avant est due ; pour cette fois, je te l'offre. À bientôt ! »\n\nPremière fois : offrez, mais rappelez la règle.\nDeuxième fois : « Comme convenu, la séance d'aujourd'hui est due. On cale la suivante ? »\nMaladie ou urgence : ne facturez pas.\n\n"
                     "Attention : sans règle acceptée avant, vous ne pouvez rien réclamer. Mettez-la dans le contrat, et faites payer la séance ou le forfait à l'avance.\nDites « fais un contrat de coaching » : je le prépare.",
    "questions_bailleur": "Avant de louer un studio en Suisse, demandez :\nArgent :\n1. Loyer net, charges, et ce qu'elles couvrent (chauffage, eau chaude) ? Décompte en fin d'année ou forfait ?\n2. Garantie : combien de mois ? Trois au maximum, sur un compte bloqué à votre nom.\n3. Loyer du locataire précédent ? Il doit vous être donné si vous le demandez.\nLogement :\n4. Buanderie : quels jours ? Utile quand on travaille de nuit.\n5. Bruit de jour, stores, cave, place de parc ?\n6. Ce qui sera réparé avant l'entrée, par écrit.\n"
                          "Contrat :\n7. Durée minimale, préavis, dates de départ possibles ?\n8. Sous-location permise ?\nDossier :\n9. Quelles pièces ? Souvent : contrat de travail, trois fiches de salaire, pièce d'identité ou permis, extrait des poursuites. Vous arrivez de France : demandez ce qui remplace cet extrait.\n\nNe payez jamais avant la visite et la signature. Loyer très bas, propriétaire « à l'étranger » : arnaque.\nLoyer conseillé : un tiers du revenu au plus.",
    "contractions": "Femme enceinte avec des contractions dans la salle d'attente :\n1. Un fauteuil roulant ou un brancard tout de suite, et un soignant. Elle ne marche pas jusqu'à la maternité.\n2. Trois questions, à répéter au téléphone : combien de semaines, tous les combien les contractions, a-t-elle perdu les eaux ? Couleur du liquide s'il y en a.\n"
                   "3. Appelez la maternité : elle dit où aller. Notez l'heure de chaque contraction.\n4. Installez-la sur le côté gauche ou assise, comme elle préfère. Un endroit à l'écart, une personne de confiance avec elle.\n5. Rien à manger. Elle souffle lentement pendant la contraction.\n"
                   "6. Tout de suite, sans attendre : saignement, avant 37 semaines, malaise, forte douleur sans pause, choc ou chute, bébé qui bouge moins.\n7. Elle dit « ça pousse » ou « il arrive » : ne la déplacez plus. Soignants sur place, gants, linges propres, ascenseur bloqué pour l'équipe. Ne retenez jamais le bébé.\n\nHors de l'hôpital : le 15.",
    "crise_suicidaire": "Quelqu'un parle de mourir : prenez-le toujours au sérieux.\n1. Un soignant prévenu tout de suite, discrètement, par un collègue. Vous, vous restez.\n2. Ne le laissez pas seul, pas une minute. Un endroit calme, assis à côté, pas en face.\n3. Posez la question simplement : « Est-ce que vous pensez à vous tuer ? » Elle ne donne pas l'idée, elle soulage souvent.\n"
                        "4. Écoutez plus que vous ne parlez : « Je suis content que vous me le disiez. Je reste avec vous. »\n5. Demandez s'il a quelque chose sur lui ou un projet pour maintenant. Oui : éloignez ce qui est dangereux, avec son accord si possible, et dites-le au soignant dans la minute.\n"
                        "6. À éviter : « Pensez à vos enfants », « ça va passer », promettre le secret, discuter qui a raison.\n7. Passez le relais en mots simples, devant lui : « Voici l'infirmière, je lui ai dit ce que vous m'avez confié. »\n\nIl part : suivez-le du regard, ne le perdez pas, soignant et cadre prévenus, police au 17 si danger immédiat.\n"
                        "Le 3114 répond jour et nuit, gratuitement, aussi aux professionnels et aux proches. Hors de l'hôpital, danger immédiat : 15.\nEt après : parlez-en à quelqu'un. Ce sont des moments lourds, même quand tout s'est bien passé. Si la question vous touche de près, vous pouvez aussi m'en parler ou appeler le 3114.",
    "titre_etsy": "Un bon titre Etsy, en 2026 : court et clair. Etsy conseille moins de 15 mots.\n1. D'abord l'objet, avec le mot tapé par l'acheteur : « Night Shift Planner ».\n2. Puis ce qui le distingue : format, public, année ou sans date.\n3. Rien d'autre : pas de « magnifique », de « cadeau idéal », de prix ni de promotion.\n4. Les synonymes vont dans les 13 tags, les attributs et la première phrase de la description.\n\n"
                  "Exemples :\n- « Night Shift Planner, Undated Printable PDF for Nurses, A4 and Letter »\n- « Planner travail de nuit à imprimer, PDF sans date, A4 »\n- « Security Officer Shift Log, Printable PDF »\n\nUne annonce qui se vend déjà : n'y touchez pas. Changez d'abord celles qui ne se vendent pas, une à la fois, et comparez les vues après trois semaines.",
    "lutte_debout": "Progresser en lutte debout, dans cet ordre :\n1. Position : pieds décalés, genoux fléchis, tête haute au-dessus des hanches, coudes près du corps. Tenez-la quand vous êtes fatigué : c'est là que tout se joue.\n2. Déplacement : petits pas, jamais les pieds croisés. Cinq minutes d'ombre par séance.\n"
                    "3. Contrôle avant l'attaque : main au poignet ou derrière la nuque, vous faites bouger sa tête, puis ses pieds.\n4. Deux attaques seulement, mais des deux côtés : un ramassement de jambe et un passage dans le dos. Trente répétitions par séance, dont dix à pleine vitesse.\n"
                    "5. Enchaînez : feinte, attaque, deuxième attaque. La première ouvre, la seconde marque.\n6. Défense : hanches en arrière, poids sur sa nuque, tourner autour. Vingt par séance.\n7. Combats à thème : une minute pour marquer, ou une minute sans céder. Changez de partenaire, dont un plus lourd et un plus rapide.\n\n"
                    "Une séance type, 45 minutes : 10 d'ombre et mains, 15 d'attaque, 10 d'enchaînement, 10 de combats à thème.\nFilmez trois combats par mois. Comptez une seule chose : vos attaques. Moins de quatre par période, c'est le premier point à changer.\nGréco : tout au-dessus de la ceinture, remplacez les jambes par le bras à la volée et la ceinture arrière.",
    "salaire_bas": "Salaire proposé trop bas : répondez en chiffre, une seule fois, sans vous excuser.\n\nÀ dire ou à écrire :\n« Merci pour votre proposition, le poste m'intéresse vraiment. Avec mon expérience et mes qualifications en sécurité, je visais [montant] francs brut par an, treizième compris. Pouvez-vous vous en rapprocher ? »\nPuis silence. Celui qui parle le premier baisse.\n\n"
                   "Il dit non au salaire, demandez dans l'ordre :\n1. Une hausse écrite après la période d'essai, avec le montant.\n2. Les suppléments de nuit et de dimanche : le taux exact, dans le contrat.\n3. La formation payée, l'uniforme, les frais de déplacement ou un logement le premier mois.\n\n"
                   "Avant de répondre :\n- Votre plancher, écrit : loyer, assurance maladie, courses. En dessous, c'est non.\n- Le salaire usuel du poste : calculateur Salarium, gratuit. Et la convention collective de la sécurité : elle fixe un minimum.\n- Parlez toujours en brut annuel.\n\nRefuser proprement : « À ce niveau, je ne peux pas m'installer en Suisse. Si votre budget change, je reste intéressé. » Beaucoup rappellent.",
    "oeufs_riz": "Avec des œufs et du riz, du plus rapide au plus long :\n1. Riz sauté, 10 minutes : riz froid de la veille, poêle très chaude, huile. Poussez-le sur le côté, brouillez deux œufs, mélangez, sauce soja, oignon vert.\n2. Bol du matin de nuit, 5 minutes : riz chaud, œuf au plat coulant, sauce soja, graines.\n"
                 "3. Omelette au riz, 10 minutes : riz sauté à la tomate, roulé dans une omelette fine.\n4. Galettes, 15 minutes : deux verres de riz cuit, deux œufs, fromage, herbes. Trois minutes par face.\n5. Soupe, 10 minutes : bouillon, riz, un œuf battu versé en filet, poivre.\n6. Gratin, 30 minutes : riz, œufs, lait, fromage, thon ou épinards, four à 200 °C.\n\n"
                 "Pour un repas complet : trois œufs, un légume, un bol de riz cuit.\nRiz cuit : au frigo dans l'heure, mangé sous deux jours, réchauffé une seule fois et bien brûlant. Laissé une nuit sur la table, il se jette.",
    "maitriser": "Maîtriser quelqu'un : dernier recours, jamais seul si vous pouvez l'éviter.\nLe droit : seulement pour arrêter un danger réel et immédiat, avec une force proportionnée, et vous relâchez dès que le danger cesse. Sur un patient, c'est le soignant qui décide et qui dirige.\n\nAvant\n1. Parole, distance, sortie laissée libre. Renfort appelé tout de suite.\n2. Un seul chef, un membre chacun, un mot pour commencer.\n\n"
                 "Pendant\n3. Tenez au-dessus des articulations : coude et poignet, genou et cheville. Pas de torsion, pas de clé forcée.\n4. Jamais sur le ventre plus que quelques secondes. Rien sur le cou, le dos ou la poitrine : c'est ainsi qu'on meurt pendant une maîtrise.\n5. Quelqu'un surveille visage et respiration, et lui parle. « Je n'arrive pas à respirer » : vous relâchez la pression, toujours.\n"
                 "6. Assis ou sur le côté dès que possible.\n\nAprès\n7. Un soignant l'examine, même s'il dit que ça va.\n8. Rapport : ce qui a déclenché, l'heure de début et de fin, qui tenait quoi, blessures. Certificat pour vous si besoin.\n\n"
                 "Votre lutte aide pour l'équilibre et le calme. Mais projection, étranglement et clé n'ont pas leur place ici. Demandez la formation de votre établissement à la gestion de la violence.",
    "description_etsy": "Une description Etsy qui vend, dans l'ordre :\n1. Première phrase : ce que c'est, pour qui, avec les mots tapés par l'acheteur. « Planner de nuit à imprimer pour infirmière et agent de sécurité, PDF A4 et US Letter. » C'est la seule que beaucoup liront.\n2. Le problème réglé, en deux lignes : « Vos semaines ne commencent pas le lundi matin. Ce planner non plus. »\n"
                        "3. Ce qu'il reçoit, en liste : nombre de pages, formats, langue, modifiable ou non.\n4. Comment ça marche : paiement, téléchargement, impression, combien de fois.\n5. « Fichier numérique, rien n'est envoyé par la poste. » En toutes lettres : c'est la première cause de mauvais avis.\n6. Usage personnel, pas de revente.\n7. Une question ouverte : « Un format vous manque ? Écrivez-moi. »\n\n"
                        "Forme : paragraphes de deux lignes, une ligne vide entre chaque. Un mur de texte ne se lit pas sur un téléphone.\nMots-clés : dans la première phrase, puis naturellement. Le titre, les 13 tags et la première photo comptent davantage.\n"
                        "Une boutique en anglais : écrivez-la en anglais vous-même, la traduction automatique abîme les mots-clés.\nDites « écris une annonce Etsy pour… » : je prépare titre, tags et texte.",
    "dossier_logement_suisse": "Logement en Suisse avant d'avoir le permis : c'est possible, avec un contrat de travail signé.\nLe dossier, en un seul PDF :\n1. Lettre courte : qui vous êtes, votre poste, date d'entrée, durée.\n2. Contrat de travail signé, avec le salaire. C'est la pièce qui décide. Loyer visé : un tiers du brut au plus.\n"
                               "3. Pièce d'identité, et preuve de la demande de permis ou promesse de l'employeur. Écrivez « permis B en cours ».\n4. Extrait du registre des poursuites : vous n'en avez pas encore, dites-le. À la place : trois quittances de loyer et une attestation de votre bailleur.\n5. Trois dernières fiches de paie, assurance responsabilité civile ou promesse d'en prendre une.\n"
                               "6. Références : ancien bailleur, employeur, avec téléphone.\n\nPour passer devant\n- Visitez en personne, dossier déposé le jour même.\n- Demandez à l'employeur un mot de soutien ou un logement de service.\n- Garantie : trois mois de loyer au maximum, sur un compte bloqué à votre nom.\n- En attendant : chambre meublée ou colocation un à trois mois. Vous cherchez ensuite sur place, avec une adresse.\n\n"
                               "Jamais d'argent avant la visite et le bail signé : « propriétaire à l'étranger, clés par la poste » est une arnaque.\nDites « cherche un studio à Sion » : je lis les annonces du moment.",
    "delire": "Personne qui délire ou entend des voix, côté sûreté :\n1. Prévenez le soignant d'abord : c'est peut-être un manque de sucre, une fièvre, une drogue ou un choc à la tête.\n2. Une seule personne parle. Nom, voix basse, phrases de cinq mots. Deux mètres, de côté, sortie libre pour lui et pour vous.\n"
              "3. Ni « c'est faux », ni « je les entends aussi ». Dites : « Je ne les entends pas. Mais je vois que ça vous fait peur. »\n4. Demandez ce qui aiderait : « Moins de bruit ? Vous asseoir là ? » Baissez la radio, éloignez les curieux.\n5. Demandez sans détour : « Les voix vous disent de faire du mal ? » Oui, à lui ou aux autres : le soignant le sait dans la minute.\n"
              "6. Pas de geste brusque, pas de contact sans prévenir, pas de blague, pas de téléphone filmé.\n7. Danger immédiat : distance, renfort, porte dégagée. Le maintien se fait sur demande du soignant, à plusieurs, chacun sa place.\n\n"
              "Il veut partir : ne le bloquez pas de vous-même. Le médecin décide. Suivez-le du regard, tenue et direction notées.\nEnsuite : heures et paroles exactes dans la main courante, sans le mot « fou » ni diagnostic.",
    "negocier_occasion": "Négocier une moto ou une voiture d'occasion :\nAvant\n1. Relevez cinq annonces : même modèle, même année, mêmes kilomètres. Votre prix de référence est au milieu.\n2. Fixez votre maximum, écrit. Au-dessus, vous partez.\n3. Rapport HistoVec demandé au vendeur : gratuit, officiel. Gage, vol, propriétaires, contrôles.\n\n"
                         "Sur place\n4. Moteur froid à l'arrivée. Tout ce que vous trouvez se chiffre : pneus, kit chaîne, plaquettes, batterie, révision.\n5. Ne critiquez pas, additionnez : « Pneus 250 €, kit chaîne 200 €. Je propose 3 400 €. »\n6. Première offre 10 à 15 % sous le prix, avec une raison. Puis taisez-vous.\n"
                         "7. Il refuse : « Je comprends. Mon offre tient jusqu'à dimanche. » Laissez votre numéro.\n8. Autre levier : l'antivol, le casque, le contrôle technique refait.\n\nPartez sans discuter si : papiers au nom d'un autre, essai refusé, numéro de série abîmé, virement demandé avant la visite.\n"
                         "Paiement : virement immédiat vérifié ensemble, ou chèque de banque appelé à la banque.\nDites « je vais voir une moto à 3 800 euros » : la page de visite compte les frais pour vous.",
    "premiere_page": "La première page d'un roman a un seul travail : faire tourner la page.\n1. Ouvrez sur un déséquilibre, pas sur un réveil ni la météo. Quelqu'un attend, ment, cherche, arrive trop tard.\n2. Un personnage qui veut une chose précise, tout de suite. Même un verre d'eau.\n3. Une question sans réponse avant le troisième paragraphe.\n"
                     "4. Un détail que lui seul remarquerait : il dit son métier et sa peur, sans les expliquer.\n5. Passé, famille, description physique : pas ici. Au chapitre deux, si c'est encore utile.\n6. La voix du livre dès la première phrase. Sombre si le livre est sombre.\n7. Dernière ligne de la page : une porte qui s'ouvre, pas qui se ferme.\n\n"
                     "Exemple : « Il restait onze minutes avant la relève, et l'homme du box 3 connaissait mon prénom. »\n\nMéthode : écrivez le chapitre, puis supprimez le premier paragraphe. Souvent, le livre commence au deuxième. Réécrivez cette page en dernier, quand vous connaissez la fin.\n"
                     "Test : lisez-la à quelqu'un, arrêtez-vous. S'il ne demande pas la suite, recommencez.",
    "avis_etsy": "À copier dans Etsy :\n\n« Bonjour [prénom], merci pour votre achat ! J'espère que votre planner vous rend service. Un souci pour l'ouvrir ou l'imprimer ? Répondez-moi, je règle ça. S'il vous plaît, un avis sur la boutique m'aide beaucoup : deux lignes suffisent. Bonnes nuits de travail, [signature] »\n\n"
                 "En anglais :\n« Hi [first name], thank you for your order! I hope the planner makes your nights easier. Any trouble opening or printing it? Just reply and I'll fix it. If you like it, a short review really helps my small shop. Take care, [name] »\n\n"
                 "À savoir :\n- Une à deux semaines après l'achat, une seule fois.\n- Jamais de cadeau ni de réduction contre un avis, ni « cinq étoiles s'il vous plaît » : Etsy l'interdit.\n- Le même mot, plus court, dans le PDF ou le message automatique de livraison : c'est là qu'il marche le mieux.\n- Répondez à chaque avis, même en trois mots.",
    "animal_suisse": "Emmener un chat ou un chien de France en Suisse :\n1. Puce électronique, posée avant le vaccin.\n2. Vaccin contre la rage, dès 12 semaines, puis 21 jours d'attente avant d'entrer.\n3. Passeport européen, rempli par le vétérinaire.\nCes trois-là en règle : pas de quarantaine. Cinq animaux au plus.\nChien : enregistrez-vous comme détenteur auprès de votre commune avant de l'importer. Oreilles ou queue coupées : interdit, sauf déménagement.\n\n"
                     "Calendrier\n- Deux mois avant : vétérinaire, puce, rage, passeport, copie du dossier médical.\n- Un mois avant : la caisse reste ouverte dans le salon, avec sa couverture. Repas dedans.\n- Avant de signer le bail : accord écrit du bailleur pour l'animal.\n- Le jour même : léger repas quatre heures avant, caisse attachée, papiers à portée pour la douane.\n\n"
                     "À l'arrivée, pour un chat : une seule pièce au début, litière et odeurs connues. Pas de sortie pendant trois à quatre semaines. Changez l'adresse de la puce.\nPour un très jeune chaton, des règles à part existent : demandez au vétérinaire.\nSource : https://www.blv.admin.ch/fr/voyager-avec-chiens-chats-ou-furets",
    "arme_feu": "Arme à feu aux urgences : votre rôle est de sauver du monde, pas de l'arrêter.\n1. S'échapper, si la voie est libre : emmenez ceux qui peuvent courir, laissez les affaires, prévenez en passant.\n2. Sinon, se cacher : porte fermée, meubles devant, lumière éteinte, téléphones en silencieux. Au sol, derrière du solide, loin de la porte et des vitres.\n"
                "3. Alerter dès que vous êtes à l'abri : 17 ou 112, ou 114 par SMS si parler est dangereux. Où, combien d'hommes, quelle arme, direction, blessés. Puis le PC sécurité.\n4. Résister : seulement si vous ne pouvez ni fuir ni vous cacher et que votre vie est en jeu. À plusieurs, avec un objet.\n"
                "5. Bloquez les entrées depuis un endroit sûr : personne ne doit arriver dans la zone.\n6. Police sur place : mains vides et visibles, pas de geste brusque, vous obéissez.\n\n"
                "Il montre l'arme sans tirer : distance, mains visibles, voix basse, aucune provocation. Laissez-lui une sortie. Ne tentez pas de le désarmer.\nPatient armé mais calme : ne touchez pas à l'arme, éloignez les gens, police.\n\n"
                "Le plan de sécurité de votre établissement passe avant. Repérez ce soir deux pièces qui ferment à clé.\nSource : https://www.info.gouv.fr/reagir-attaque-terroriste",
    "animal_poison": "Animal qui a avalé quelque chose de toxique :\n1. Appelez tout de suite un vétérinaire, de garde la nuit. Ou le centre antipoison vétérinaire : 04 78 87 10 40 (Lyon, tous les jours de 8 h 30 à minuit), 02 40 68 77 40 (Nantes).\n2. Préparez : poids de l'animal, produit et emballage, quantité, heure.\n3. Retirez ce qui reste. Isolez-le au calme.\n"
                     "4. Ne le faites pas vomir, ni sel ni eau oxygénée. Pas de lait, pas de médicament humain.\n5. Tremblements, convulsions, respiration rapide, il ne tient plus debout : partez à la clinique en appelant.\n\n"
                     "Chocolat : le noir est le plus dangereux, surtout pour un petit animal. Les signes peuvent venir plusieurs heures après.\nChat, urgence même sans signe : paracétamol, lys (pollen compris), antigel, produit antipuces pour chien.",
    "rester_eveille": "Tenir une nuit de garde :\nAvant\n- Sieste de 1 h 30 l'après-midi, ou de 20 minutes juste avant de partir.\n\nPendant\n1. Café par petites doses, une tasse toutes les deux ou trois heures. Le dernier six heures avant votre coucher.\n2. Lumière vive jusque vers 3 heures, si le poste le permet.\n3. Repas principal avant minuit. Ensuite, petites choses : yaourt, fruit, noix. Eau à portée.\n"
                      "4. Le creux arrive entre 3 et 5 heures : gardez pour ce moment la ronde, les escaliers, une tâche debout.\n5. Sieste de 15 à 20 minutes sur votre pause, si le service l'accepte. Prévoyez dix minutes pour être bien réveillé.\n6. Parlez à quelqu'un : la conversation réveille mieux que l'écran.\n\n"
                      "Après\n- Lunettes de soleil, douche tiède, chambre noire.\n- Paupières lourdes : ne prenez pas la route. Vingt minutes de sommeil avant.\n\nSomnolence tous les postes malgré sept heures de sommeil : parlez-en au médecin du travail.",
    "entre_seances": "Récupérer entre deux séances de lutte :\n- Séance dure, combats ou musculation lourde des mêmes muscles : 48 heures.\n- Technique légère, mobilité, footing facile : le lendemain, sans souci.\n- Deux séances intenses de suite : possible de temps en temps, puis un vrai jour de repos.\n\n"
                     "Une semaine qui tient : dure, légère, dure, repos, dure, légère, repos.\n\nVous êtes prêt quand : jambes légères, prise en main normale, envie d'y aller, pouls au réveil habituel. Deux signes sur quatre manquent ? Séance légère.\n\n"
                     "Ce qui accélère vraiment : dormir, manger assez, boire. Après une nuit de travail, dormez d'abord : une séance dure sans sommeil blesse plus qu'elle ne fait progresser.\nRepères de terrain, à ajuster à votre âge et à votre fatigue.",
    "faire_releve": "Une bonne relève, cinq minutes, debout devant le registre :\n1. Ce qui est en cours : personne agitée, visiteur refoulé qui peut revenir, porte en panne. Où, depuis quand, qui est prévenu.\n2. Ce qui reste à faire, avec un nom : « rappeler la technique à 8 heures ».\n3. Consignes nouvelles, accès modifiés.\n"
                    "4. Matériel remis en main propre : clés comptées, radio testée, badge.\n5. Le collègue répète les deux points importants. Une chose mal comprise s'entend tout de suite.\n6. Heure et signatures dans la main courante.\n\n"
                    "À éviter : « rien à signaler » quand il s'est passé quelque chose, les avis sur les gens, un diagnostic entendu. Dites « patient box 4 », pas son nom devant le public.\n\n"
                    "Pendant le poste, dites « note pour la relève : porte B bloquée ». Je garde l'heure, puis « ma relève » vous relit tout.",
    "papiers_entretien": "Pour un entretien en Suisse, une pochette avec :\n1. Carte d'identité ou passeport, valable.\n2. Deux CV imprimés, l'annonce, votre lettre.\n3. Certificats de travail : en Suisse, l'employeur les attend pour chaque poste. En France, le certificat ne donne que les dates : demandez à vos responsables une lettre de recommandation.\n"
                         "4. Diplômes et attestations en copie, originaux à montrer. SSIAP, secourisme : cartes et dates de recyclage.\n5. Deux références : nom, fonction, téléphone. Prévenez-les avant.\n6. Permis de conduire.\n7. Extrait de casier judiciaire de moins de trois mois : souvent demandé en sécurité. Gratuit sur casier-judiciaire.justice.gouv.fr.\n"
                         "8. Une feuille : vos questions, votre salaire souhaité en brut annuel, votre préavis.\n\nLes mêmes papiers en un seul PDF sur le téléphone : on vous demandera souvent un « dossier complet » par mail.\nPermis de séjour : inutile avant le contrat. Contrat de plus de trois mois : la demande se fait ensuite, à la commune ou au canton.",
    "leviers_moto": "Régler les commandes, moto droite sur béquille d'atelier ou tenue par quelqu'un :\n1. Asseyez-vous en position de conduite, bras souples, doigts posés sur les leviers. Avant-bras, poignet et main doivent former une ligne.\n2. Poignet cassé vers le haut : baissez le levier. Desserrez à peine le collier, tournez de quelques millimètres, resserrez.\n"
                    "3. Écartement : la molette du levier, s'il y en a une. La première phalange doit l'attraper sans tendre la main.\n4. Embrayage à câble : 2 à 3 mm de jeu au bout du levier, à vérifier dans votre manuel.\n5. Demi-guidons d'une sportive : ils ne se règlent presque pas. N'y touchez pas, réglez seulement les leviers.\n"
                    "6. Guidon haut : repères d'origine, puis serrage au couple du manuel.\n\nAvant de rouler, moteur coupé : guidon de butée à butée. Rien ne tire, rien ne touche, l'accélérateur revient seul. Frein ferme, feu stop allumé.\nPremier essai à faible allure. Mains qui fourmillent après une heure : levier encore trop haut, ou vous serrez trop.",
    "insulte": "Un visiteur vous insulte :\n1. Laissez passer la première vague. Souvent, il vise la situation, pas vous. Souffle lent, mains visibles, deux mètres.\n2. Une phrase sur le fond : « Je vois que vous êtes en colère. Dites-moi ce qui se passe, je peux chercher une réponse. »\n"
               "3. Une limite, une seule fois, voix basse : « Je veux bien vous aider, mais pas avec des insultes. »\n4. Un choix : « Vous vous asseyez et je me renseigne, ou nous sortons en parler dehors. »\n5. Il continue : collègue, puis demande de quitter les lieux selon la consigne. Menace, approche ou crachat : distance, renfort, police au 17.\n\n"
               "À éviter : répondre sur le même ton, sourire, le toucher, le couper devant un public.\nPatient désorienté, ivre ou en douleur : prévenez le soignant, ce n'est peut-être pas de la colère.\n\n"
               "Après : paroles exactes entre guillemets, heure, témoins. Insulter un agent d'un hôpital public pendant son service peut être un outrage : plainte possible, avec l'aide de l'employeur. Et parlez-en à un collègue : les insultes répétées usent.",
    "resilier_bail": "Résilier son bail en France, côté locataire :\n1. Préavis :\n- Logement meublé : 1 mois.\n- Logement vide : 3 mois, réduits à 1 mois en zone tendue, ou en cas de mutation, perte d'emploi, nouvel emploi après une perte d'emploi, raison de santé attestée, RSA ou AAH, violences conjugales, logement social attribué.\n"
                     "2. La lettre : recommandée avec accusé de réception, remise en main propre contre signature, ou commissaire de justice. Un mail ne suffit pas.\n3. Préavis d'un mois : écrivez le motif et joignez le justificatif dès cette lettre. Sinon, c'est trois mois.\n4. Le délai part le jour où le bailleur reçoit la lettre, pas le jour de l'envoi.\n"
                     "5. Loyer dû jusqu'à la fin, sauf si un nouveau locataire arrive avant, avec l'accord du bailleur.\n6. État des lieux à deux, photos, relevés des compteurs, toutes les clés rendues.\n7. Dépôt de garantie : rendu sous 1 mois si l'état des lieux est conforme, 2 mois sinon.\n\n"
                     "Prévenez aussi : électricité, internet, assurance (après la remise des clés), courrier, CAF, impôts.\nDépart en Suisse : ne donnez congé qu'une fois le contrat de travail signé. Partir à l'étranger ne réduit pas le préavis à lui seul.",
    "plaquettes_moto": "Plaquettes de frein de moto :\nContrôle, tous les 1 000 km ou une fois par mois :\n- Lampe dans l'étrier : au moins 2 mm de garniture. À 1,5 mm, on change. Regardez les deux, l'usure est parfois inégale.\n- Grincement métallique, disque rayé, levier qui descend : arrêt immédiat.\n- Liquide bas dans le bocal : souvent des plaquettes usées. Ne complétez pas avant d'avoir regardé.\n\n"
                       "Entretien :\n- Nettoyant frein sur l'étrier à chaque changement de pneu. Jamais d'huile ni de dégrippant à côté du disque.\n- Disque : épaisseur minimale gravée dessus.\n- Liquide de frein : tous les deux ans environ.\n\nAprès des plaquettes neuves : pompez le levier avant de rouler, puis 200 km sans freinage brutal.\n"
                       "Prix : 25 à 50 € la paire, montage 30 à 60 €. Le frein n'est pas l'endroit où apprendre seul : première fois, avec quelqu'un qui sait. Les intervalles exacts sont dans votre manuel.",
    "proteger_pdf": "Protéger ses planners PDF, sans gêner les clients :\nCe qui sert vraiment :\n1. Une page de licence : « usage personnel, un seul acheteur, revente et partage interdits ». Courte, au début du fichier.\n2. Votre nom et l'adresse de la boutique en petit, en bas de chaque page.\n3. Aperçus en ligne en basse définition, avec filigrane. Jamais le fichier complet en photo.\n"
                    "4. Polices et images avec licence commerciale : sinon, c'est vous qui êtes en faute.\n5. Vos fichiers de création datés et gardés : ils prouvent que l'œuvre est à vous.\n\nCe qui sert peu : le mot de passe et le blocage de l'impression. Ils sautent en une minute et font fuir l'acheteur, qui doit imprimer.\n\n"
                    "Copie trouvée :\n1. Captures avec date et adresse.\n2. Signalement de propriété intellectuelle sur la plateforme : Etsy a un formulaire dédié.\n3. Message poli au vendeur, puis mise en demeure.\nLe droit d'auteur existe sans dépôt en France. Une enveloppe e-Soleau à l'INPI, une quinzaine d'euros, date la création.\n\n"
                    "Le meilleur rempart : une nouvelle version chaque année, et un vrai service client. Un copieur n'a ni l'un ni l'autre.",
    "premier_client": "Première rencontre avec un client de coaching, une heure :\n1. Deux minutes sur vous : prénom, diplôme, ce que vous faites pour des gens comme lui. Pas votre palmarès.\n2. Vingt minutes sur lui :\n- « Qu'est-ce qui vous a décidé maintenant ? »\n- « À quoi verrez-vous, dans trois mois, que ça a marché ? »\n- « Qu'est-ce qui a fait échouer les essais d'avant ? »\n"
                      "- Horaires, sommeil, matériel, ce qu'il déteste.\n3. Santé, toujours : douleurs, opérations, traitement, essoufflement, douleur à la poitrine, malaise. Un doute : avis médical avant l'effort.\n4. Vingt minutes de mouvement facile : squat, pompes au mur, gainage, marche. Vous observez, il réussit.\n"
                      "5. Dix minutes de plan : deux objectifs, deux séances par semaine, premier point dans un mois.\n6. Le cadre : prix, paiement, annulation 24 heures avant. Écrit, signé.\n\nPhrase de fin : « On commence mardi à 18 heures ? » Pas : « Vous me direz. »\nLe soir : message de trois lignes avec la date et un exercice.\n"
                      "Promettez un travail, jamais un nombre de kilos. Assurance et carte professionnelle à jour.",
    "coupure_courant": "Coupure de courant à l'hôpital, côté sûreté :\nLes groupes électrogènes démarrent en quelques secondes, les appareils vitaux ont leurs batteries. Votre rôle : personnes, accès, information.\n1. Lampe. Notez l'heure. PC sécurité : zone touchée, groupe démarré ou non.\n2. Ascenseurs : quelqu'un dedans ? Parlez-lui, dépanneur et PC prévenus. N'ouvrez pas les portes.\n"
                       "3. Le groupe ne part pas, ou un service reste noir : alerte immédiate au PC et au cadre. Demandez au soignant s'il a besoin de bras : brancardage, éclairage, ventilation à la main par eux.\n4. Portes : beaucoup se déverrouillent sans courant. Tenez les accès sensibles, pharmacie, psychiatrie, pédiatrie, maternité, locaux techniques.\n"
                       "5. Portes automatiques et badges : une issue de secours doit toujours s'ouvrir.\n6. Public : « Le secours électrique a pris le relais, restez assis, nous vous tenons au courant. »\n7. Ronde ensuite : odeur de chaud, alarmes, frigos médicaux signalés au service.\n\n"
                       "Au retour du courant : ascenseurs, système incendie, caméras, badges, tout est contrôlé. Main courante avec les heures.\nLe plan de votre établissement passe avant cette liste.",
    "eco_conduite": "Consommer moins d'essence, du plus au moins rentable :\n1. Rouler moins vite : 110 au lieu de 130 sur autoroute, environ 15 à 20 % de moins.\n2. Anticiper : lever le pied loin du feu. Pied levé, rapport engagé, l'injection se coupe : zéro essence. Au point mort, non.\n3. Changer de rapport tôt : vers 2 500 tours en essence, 2 000 en diesel.\n"
                    "4. Pneus gonflés, à froid, une fois par mois : 2 à 3 %.\n5. Coffre de toit et barres retirés : jusqu'à 10 à 15 % sur autoroute. Coffre vidé.\n6. Pas de chauffe à l'arrêt : partez doucement. Un petit trajet à froid consomme presque le double.\n7. Climatisation : coupée en ville, vitres fermées sur route.\n8. Filtre à air et bougies à jour.\n\n"
                    "Mesurez : litres au plein, divisés par les kilomètres, multipliés par 100. Trois pleins de suite, avant de juger.\nDites « où est l'essence la moins chère » pour les prix du jour autour de vous.",
    "inspiration_roman": "Plus d'idées pour votre roman : partez d'une tension, pas d'un thème.\n1. Dans votre dernier chapitre, trouvez ce qu'un personnage cache. Qui l'apprend, au pire moment ?\n2. Posez la question : « Que peut-il lui arriver de pire, sans mourir ? » Écrivez dix réponses. Les cinq premières sont banales, gardez la huitième.\n"
                         "3. Retournez une scène prévue : c'est l'autre qui avoue, le lieu est public, l'arme est vide.\n4. Piochez dans votre travail : une salle d'attente à 4 heures, une phrase entendue, un objet oublié. Changez noms, âge et circonstances : le secret professionnel reste.\n"
                         "5. Écrivez la scène que vous attendez, même si c'est la fin. Le reste viendra la rejoindre.\n\nBloqué devant la page :\n- Minuteur de 15 minutes, interdiction d'effacer.\n- Commencez par un dialogue, sans décor.\n- Arrêtez-vous au milieu d'une phrase : demain, vous saurez reprendre.\n\n"
                         "Souvent, le blocage vient du chapitre d'avant : un personnage a fait quelque chose qu'il n'aurait pas fait. Relisez-le.\nDites « propose le plan d'un chapitre » avec vos personnages, je vous donne cinq scènes.",
    "extincteur": "Quel extincteur, selon ce qui brûle :\n\n| Feu | À prendre | Jamais |\n| --- | --- | --- |\n| A, papier, bois, tissu | Eau avec additif, poudre ABC | CO2 : les braises repartent |\n| B, essence, solvant | Mousse ou eau avec additif, poudre, CO2 | Eau en jet plein |\n| C, gaz | Fermer la vanne | Souffler la flamme sans fermer |\n"
                  "| F, huile de cuisson | Classe F, couverture | Eau |\n| Électrique | CO2, courant coupé si possible | Eau en jet plein |\n| Batterie au lithium | Évacuer, beaucoup d'eau, pompiers | Rester dans la fumée |\n\n"
                  "Le geste : dégoupillez, essai au sol, approchez accroupi, visez la base, balayez. Portée : CO2 de 1 à 2 mètres, eau environ 3. Durée : une dizaine de secondes pour CO2 et poudre, une trentaine pour l'eau.\n"
                  "Feu naissant seulement, sortie dans le dos, alerte déjà donnée.\nPour vous exercer, dites « lance l'exercice incendie ».",
    "fouille_sac": "Contrôle d'un sac à l'entrée :\nLa règle : vous pouvez regarder dans un sac ouvert. Y mettre la main, c'est fouiller : il faut l'accord du propriétaire (article L613-2 du code de la sécurité intérieure).\n\nLe geste :\n1. « Bonjour madame, contrôle des sacs. Pouvez-vous l'ouvrir, s'il vous plaît ? »\n2. Elle ouvre elle-même, sur la table, à la vue de tous.\n"
                   "3. Regardez avec une lampe, un compartiment après l'autre. Demandez-lui de déplacer ce qui gêne.\n4. Même contrôle pour tout le monde : pas de choix selon l'apparence.\n5. Médicaments, papiers, objets intimes : aucun commentaire.\n6. « Merci, bonne journée. »\n\n"
                   "Elle refuse : pas de force, pas de sac retenu. Selon la consigne du site, vous refusez l'entrée. Quelqu'un qui vient se faire soigner n'est jamais renvoyé : appelez l'infirmier d'accueil et votre responsable.\n"
                   "Arme ou objet dangereux : ne le touchez pas, éloignez les gens, alerte, police au 17.\nPalpation : bien plus encadrée, seulement si votre service vous l'a confiée. Refus et incidents en main courante.",
    "moto_pluie": "Rouler à moto sous la pluie :\n1. Les dix premières minutes sont les pires : l'eau soulève gras et poussière. Attendez si vous pouvez.\n2. Doublez la distance. Freinez plus tôt, plus long, avec les deux freins, moto droite.\n3. Tout en douceur : gaz, frein, embrayage. Rapport plus haut, régime plus bas.\n"
                  "4. Glissant : bandes blanches, plaques d'égout, rails, pavés, feuilles, joints de pont. Passez-les droit, sans freiner ni accélérer.\n5. Restez dans la trace des voitures : elle est plus sèche. Pas au milieu de la voie.\n6. Flaque : vous ne voyez pas le trou. Évitez, sinon gaz constants.\n7. Vent de côté et camions : corps souple, place de chaque côté.\n\n"
                  "Avant : pneus à plus de 2 mm et à la bonne pression, antibuée, gants secs de rechange, tenue visible. L'ABS aide au freinage en ligne, il ne rattrape pas un virage.\nMains gelées ou visière opaque : arrêtez-vous. Après : graissez la chaîne.",
    "enfant_perdu": "Enfant perdu à l'hôpital.\n\nVous trouvez un enfant seul :\n1. À sa hauteur, voix calme : « Je travaille ici, je t'aide. Comment tu t'appelles ? » Prénom, âge, avec qui il est venu.\n2. Restez sur place avec lui, visible de tous, jamais seul dans un bureau fermé. Un collègue ou une soignante avec vous.\n"
                    "3. Accueil et urgences prévenus : il a peut-être un parent en soins.\n4. Un adulte arrive : faites-lui dire le nom et l'âge de l'enfant, regardez la réaction, demandez une pièce d'identité.\n\nUn parent a perdu son enfant :\n1. Description en une minute : âge, vêtements, coiffure, dernier endroit, photo sur le téléphone. Maladie, handicap ou peur particulière ?\n"
                    "2. Diffusez à la radio et tenez les sorties tout de suite : avant de chercher.\n3. Un agent aux caméras, les autres par zones. D'abord les dangers : parkings, escaliers, ascenseurs, eau, toit, locaux techniques. Puis toilettes, cafétéria, jeux.\n4. Le parent reste au dernier endroit connu, avec quelqu'un.\n"
                    "5. Pas retrouvé en une dizaine de minutes, doute sur un enlèvement ou enfant fragile : police au 17, sans attendre.\n\nMain courante : heures, qui l'a remis, à qui.",
    "cr_ronde": "Compte rendu de ronde, court et utilisable :\n1. En-tête : date, nom, heure de départ et de retour, parcours.\n2. Rien à signaler : écrivez-le par secteur, pas pour toute la ronde d'un coup.\n3. Anomalie : heure, lieu exact, ce que vous avez vu, ce que vous avez fait, qui a été prévenu, à quelle heure.\n4. Ce qui reste à faire, et pour qui.\n\n"
                "Modèle :\n« Ronde n° 2, 01 h 10 à 01 h 55, bâtiment A, niveaux 0 à 4.\nNiveaux 0, 1 et 4 : rien à signaler.\n01 h 25, niveau 2, porte coupe-feu du couloir est bloquée ouverte par une chaise. Chaise retirée, porte refermée, fermeture vérifiée. Service prévenu à 01 h 28.\n"
                "01 h 40, niveau 3, bloc de secours éteint devant la chambre 312. Signalé à la maintenance, demande à suivre par l'équipe du matin. »\n\nLes règles : écrivez pendant la ronde, des faits, pas d'avis. Jamais « tout est normal » si vous n'êtes pas passé. Nom d'un patient : seulement si c'est indispensable. Une erreur se raye, elle ne s'efface pas.",
    "cardio_lutte": "Cardio pour la lutte : tenir deux périodes de trois minutes, avec des explosions.\nTrois séances par semaine, en plus du tapis :\n1. Base, 35 à 45 minutes : footing, vélo ou corde, vous pouvez parler. Elle fait récupérer entre deux actions.\n"
                    "2. Fractionné, une fois : 8 fois 30 secondes à fond, 30 secondes lentes, sur vélo, rameur ou côte. Trois minutes de pause, puis une deuxième série.\n3. Spécifique, une fois sur le tapis : 6 fois 3 minutes, 30 secondes de pause. Dans chaque période, une action forte toutes les 20 secondes : entrée de jambes, sprawl, relevé.\n\n"
                    "Progression : ajoutez une répétition par semaine, puis une semaine légère sur quatre.\nRespiration : soufflez à chaque effort, ne la bloquez pas. Au repos : deux grandes expirations.\nRepère : pouls une minute après l'effort. S'il descend de plus de 30 battements, vous progressez.\n\n"
                    "Avec le travail de nuit : la séance dure tombe un jour de repos. Douleur à la poitrine, malaise ou essoufflement anormal : arrêt et médecin.",
    "coloc_suisse": "Choisir une colocation en Suisse :\n1. Où chercher : wgzimmer.ch, flatfox.ch, groupes locaux, tableaux d'affichage des écoles.\n2. Votre statut, la vraie question :\n- Colocataire sur le bail : droits complets, mais vous répondez aussi des dettes des autres.\n- Sous-locataire : contrat avec le locataire. Le bailleur doit avoir donné son accord. Demandez-le par écrit.\n"
                    "3. Le loyer : charges, internet, buanderie et place de parc compris ? Le sous-loueur ne doit pas gagner d'argent sur vous.\n4. La garantie : trois mois au plus, sur un compte bancaire bloqué à votre nom. Jamais en liquide.\n5. La visite : bruit en journée si vous dormez après les nuits, rangement, ménage, invités, qui part quand.\n"
                    "6. L'annonce à la commune : pouvez-vous mettre votre nom et y déclarer votre adresse ? Un non est un signal d'alarme.\n7. Le départ : préavis écrit, souvent un à trois mois.\n\nArnaque classique : propriétaire à l'étranger, clés par la poste, virement avant la visite. Ne payez rien sans avoir vu la chambre et signé.\nÉtat des lieux et photos le premier jour.",
    "mutuelle": "Choisir une mutuelle :\n1. D'abord votre employeur. Privé : la mutuelle d'entreprise est obligatoire, payée au moins à moitié par lui. Hôpital public : demandez la participation en cours et le contrat proposé.\n2. Listez vos vraies dépenses : lunettes, dents, spécialistes, sport, hospitalisation. Le reste, vous le payez pour rien.\n"
                "3. Lisez les pourcentages : « 100 % » veut dire le tarif de base de la Sécurité sociale, pas toute la facture. Pour des dépassements, il faut 150 à 200 %.\n4. Regardez : chambre seule, forfait hospitalier sans limite de jours, délai de carence, kiné et ostéopathe.\n5. Le « 100 % santé » couvre déjà lunettes, dentaire et audition de base avec un contrat responsable.\n"
                "6. Comparez la cotisation sur l'année, et son augmentation passée.\n7. Revenus modestes : la complémentaire santé solidaire peut être gratuite ou à moins de 1 € par jour. Vérifiez sur ameli.fr.\n\nRésiliation : à tout moment après un an. Ne coupez pas l'ancienne avant l'accord de la nouvelle.\nDépart en Suisse prévu : évitez un contrat qui vous engage longtemps.",
    "photo_vente": "Photos pour vendre un véhicule :\n1. Lavé, séché, habitacle vidé et aspiré. Pneus et plastiques propres.\n2. Fin d'après-midi ou ciel couvert, dos au soleil. Fond simple : mur uni, parking vide. Pas devant chez vous.\n3. Téléphone à l'horizontale, à hauteur des phares, trois pas de recul, zoom 2 : la forme est plus juste.\n"
                   "4. Dans l'ordre : trois quarts avant, trois quarts arrière, deux profils, face, arrière, tableau de bord allumé avec kilométrage, sièges, coffre, moteur, jantes et pneus.\n5. Les défauts en gros plan : rayure, choc, siège usé. Vous évitez les visites inutiles et la négociation surprise.\n6. Factures et contrôle technique : photographiés, noms et adresses cachés.\n"
                   "7. Plaque et reflets : masquez la plaque, vérifiez qu'on ne vous voit pas dans la carrosserie.\n\nQuinze à vingt photos, la plus belle en premier : trois quarts avant. Aucun filtre, aucune retouche de la carrosserie.\nDites « écris l'annonce » pour le texte.",
    "paie_suisse": "Lire une fiche de paie suisse, de haut en bas :\n1. Salaire brut : base, plus heures de nuit et du dimanche, part du treizième mois s'il est versé chaque mois.\n2. Retenues obligatoires :\n- AVS/AI/APG, retraite et invalidité : 5,3 %.\n- AC, chômage : 1,1 %.\n- LPP, deuxième pilier : selon l'âge et la caisse. C'est votre argent, il vous suit.\n"
                   "- AANP, accidents hors travail : autour de 1 à 2 %.\n- IJM, perte de gain maladie : parfois.\n3. Impôt à la source : seulement avec certains permis, selon canton et situation.\n4. Net versé.\n\nCe qui surprend un Français : l'assurance maladie n'y est pas. Vous la payez vous-même, chaque mois.\n"
                   "À vérifier : taux d'activité, heures de nuit, treizième au prorata, solde de vacances, code de l'impôt à la source.\nPour voir ce qu'il reste à la fin du mois, dites « simule mon salaire de 5 000 francs en Valais ».",
    "banque_suisse": "Ouvrir un compte en Suisse :\n1. Quand : dès que vous avez un contrat de travail et une adresse, ou un permis en cours. Avant, beaucoup de banques refusent ou font payer plus cher.\n2. Où : banque cantonale (BCVs en Valais, BCV dans le canton de Vaud, BCGE à Genève), PostFinance, Raiffeisen, ou banque en ligne.\n"
                     "3. Papiers : pièce d'identité, contrat de travail, attestation de domicile ou bail, permis ou preuve de la demande, numéro fiscal français.\n4. Comparez : frais mensuels, carte, retraits en euros, virements vers la France.\n5. Loyer : la garantie va sur un compte bloqué à votre nom, ouvert avec le bailleur.\n\n"
                     "Résident fiscal français, frontalier compris : chaque compte étranger se déclare aux impôts tous les ans, formulaire 3916, même vide.\nDonnez votre IBAN suisse à l'employeur avant le 15 du mois pour être payé à temps. Gardez votre compte français pour les derniers prélèvements.",
    "morsure": "Mordu par un patient :\n1. Alerte et mise à distance. Un collègue prend le relais.\n2. Regardez la peau. Pas de plaie : lavage, et on le note.\n3. Peau percée : ne faites pas saigner. Eau et savon tout de suite, rincez, puis Dakin au moins 5 minutes, à défaut Bétadine dermique ou alcool à 70°.\n"
               "4. Avis médical dans l'heure : c'est un accident d'exposition au sang. Un traitement préventif, s'il est utile, se donne au mieux dans les 4 heures. Vous êtes aux urgences : demandez-le aussitôt, ne finissez pas la garde d'abord.\n5. Dites si vous êtes à jour du tétanos et de l'hépatite B.\n"
               "6. Plaie à la main, gonflement, rougeur ou fièvre les jours suivants : retour immédiat. Une morsure humaine s'infecte vite.\n7. Déclaration d'accident du travail sous 24 heures, certificat médical, main courante, médecin du travail.\n\nCrachat dans l'œil ou la bouche : rinçage 5 minutes à l'eau ou au sérum physiologique, même démarche. Plainte possible.",
    "telephone_eau": "Téléphone tombé dans l'eau :\n1. Sortez-le et éteignez-le tout de suite. S'il est branché, coupez d'abord le courant.\n2. Retirez coque et carte SIM. Essuyez, prise vers le bas, en tapotant doucement.\n3. Eau salée, sucrée ou chlorée : passez vite un chiffon à peine humide d'eau douce sur l'extérieur.\n"
                     "4. Air libre, devant un ventilateur, 24 à 48 heures. Pas de sèche-cheveux, pas de radiateur, pas de riz : il laisse poussière et amidon dans la prise.\n5. Ne chargez pas avant qu'il soit bien sec. Message d'humidité dans la prise : attendez encore. La recharge sans fil dépanne, téléphone sec.\n"
                     "6. Écran taché, son étouffé, batterie qui gonfle ou chauffe : arrêtez-le, réparateur.\n\nMême un modèle étanche perd son joint avec le temps, et la garantie couvre rarement l'eau. Dès qu'il se rallume : sauvegardez.",
    "surentrainement": "Surentraînement, les signes à surveiller sur deux semaines :\n- Performance qui baisse malgré l'entraînement.\n- Pouls du matin plus haut que d'habitude, de 5 à 10 battements.\n- Sommeil mauvais, réveils, fatigue dès le lever.\n- Irritable, plus envie d'y aller.\n- Rhumes à répétition, petites blessures, courbatures qui durent.\n- Appétit ou poids qui chute.\n\n"
                       "Un seul signe, trois jours : fatigue normale, allégez. Trois signes, deux semaines : coupez.\nQue faire :\n1. Trois à sept jours sans intensité : marche, mobilité.\n2. Sommeil d'abord, surtout après les nuits de travail.\n3. Mangez assez, féculents compris.\n4. Reprise à la moitié du volume, puis 10 % de plus par semaine.\n"
                       "5. Une semaine légère toutes les quatre.\n\nPas mieux après deux semaines de repos, palpitations, essoufflement ou malaise : médecin. Anémie, thyroïde ou infection donnent les mêmes signes.",
    "moto_remorque": "Moto sur remorque : des sangles à cliquet, pas de nœuds.\n1. Rail ou bloque-roue avant, roue bien au fond. Remorque attelée et freinée avant de monter la moto. Montez-la à deux.\n2. Quatre sangles, chacune prévue pour au moins 250 kg.\n3. Avant : boucles souples autour du té de fourche ou du bas du guidon. Tirez vers l'avant et l'extérieur, les deux côtés ensemble.\n"
                     "4. Fourche comprimée d'un tiers environ, pas à fond : les joints souffrent.\n5. Arrière : cadre ou repose-pieds passager, vers l'arrière et l'extérieur. Jamais l'échappement, le carénage, ni les durites.\n6. Béquille repliée, première enclenchée, clé retirée, chiffon entre sangle et peinture.\n7. Secouez la moto : elle bouge avec la remorque, pas seule.\n\n"
                     "Resserrez après 10 km, puis à chaque pause. Bouts de sangle attachés.\nPapiers : carte grise de la remorque au-dessus de 500 kg, et poids total compatible avec le permis B. Au nœud, en dépannage seulement : nœud de camionneur, doublé.",
    "eau_nuit": "Travail de nuit : environ 1,5 litre d'eau sur l'ensemble de la journée, un peu plus si vous marchez beaucoup ou s'il fait chaud.\n- Avant le poste : un ou deux verres.\n- Pendant : quelques gorgées toutes les heures, une gourde d'un litre suffit souvent.\n- Deux dernières heures : ralentissez, sinon vous vous réveillerez pour uriner.\n- Au retour : un verre, pas plus.\n\n"
                "Le bon repère : urine jaune clair. Foncée, bouche sèche ou mal de tête : buvez. Café et thé comptent un peu, mais plus de café dans les six heures avant le coucher.\nEntraînement dans la journée : un demi-litre de plus environ. Problème de cœur ou de reins : c'est votre médecin qui fixe la quantité.",
    "nuit_sport": "Travail de nuit et sport, une organisation qui tient :\nJour de travail (poste de 19 h à 7 h) :\n- 8 h 30 à 15 h : sommeil, chambre noire et fraîche.\n- 15 h 30 : repas, lumière du jour.\n- 16 h 30 : séance courte, 40 minutes, technique ou renforcement. Pas d'intensité.\n- 18 h : repas léger, puis départ.\n"
                  "Lendemain de nuit :\n- Sieste de 3 à 4 heures le matin, coucher normal le soir. Pas de grosse séance.\nJours de repos :\n- Les séances dures ici : lutte, force, fractionné. Deux par semaine suffisent pour progresser.\n\nLes règles :\n1. Le sommeil passe avant la séance. Moins de 5 heures dormies : marche ou étirements.\n"
                  "2. Jamais de séance dure après une nuit, avant de conduire.\n3. Même heure de coucher après chaque nuit.\n4. Une semaine légère toutes les quatre.\n\nDites « fais un planning de ma semaine » avec vos nuits, je le dessine.",
    "helicoptere": "Arrivée d'un hélicoptère à l'hôpital, côté agent de sûreté :\nAvant :\n1. Heure d'arrivée et consignes auprès de la régulation ou du responsable de l'hélistation. Leur procédure passe avant tout.\n2. Rien qui vole : sacs, draps, cônes, barrières légères, poubelles, matelas de brancard. Regardez aussi le chantier d'à côté.\n"
                   "3. Accès fermés, public et véhicules écartés, couloir du brancard libre. Cherchez drone, grue, fumeurs.\nPendant :\n4. Gilet, lunettes et protections d'oreilles. Hors de l'aire, dos au souffle, casquette et téléphone rangés.\n5. N'éclairez jamais l'appareil la nuit : le pilote est ébloui. Pas de flash.\n"
                   "6. Personne n'approche tant que l'équipage n'a pas fait signe, même pour aider.\n7. Si on vous appelle : par l'avant, dans la vue du pilote, baissé, sans courir. Jamais par l'arrière, le rotor de queue ne se voit pas. Objets longs à l'horizontale.\nAprès :\n8. Gardez la zone fermée jusqu'au départ : le décollage souffle autant que l'arrivée.\n"
                   "Un danger sur l'aire ? Prévenez la régulation par radio : c'est elle qui parle au pilote. Puis main courante.",
    "crevaison_moto": "Crevaison à moto :\n1. Guidon tenu, gaz coupés en douceur, peu de frein. Arrêtez-vous loin de la chaussée, gilet sur vous.\n2. Pneu sans chambre (tubeless) : réparable sur place avec un kit à mèches. Pneu à chambre, jantes à rayons le plus souvent : dépannage.\n3. Trou sur le flanc, entaille ou plus de 6 mm : on ne répare pas, on appelle l'assistance.\n\n"
                      "Avec le kit à mèches :\n1. Retirez le clou en notant son angle.\n2. Passez la râpe plusieurs fois dans le trou, même angle.\n3. Mèche au milieu de l'aiguille, un peu de colle si le kit en fournit. Enfoncez en laissant dépasser 1 à 2 cm.\n4. Retirez l'outil d'un coup sec, sans tourner. Coupez à ras, pas trop court.\n"
                      "5. Gonflez par cartouche ou compresseur. Salive ou eau sur la mèche : aucune bulle.\n\nEnsuite : 80 km/h au plus, sans passager, directement chez un professionnel. Une mèche est une réparation provisoire. Contrôlez la pression après 5 km.\nBombe anti-crevaison : dernier recours, elle salit le pneu ; prévenez le monteur.",
    "roue_voiture": "Changer une roue de voiture :\n1. Endroit plat et dur, loin de la circulation. Feux de détresse, gilet, triangle à 30 mètres. Sur autoroute : ne changez rien, derrière la glissière, borne ou 112.\n2. Passagers dehors. Frein à main, première vitesse. Calez la roue opposée.\n3. Débloquez les vis d'un quart de tour, roue encore au sol. Antivol : la douille est souvent dans la boîte à gants.\n"
                    "4. Cric sous le point prévu du bas de caisse, voir le manuel. Levez jusqu'à ce que la roue tourne librement. Jamais une main ou un pied dessous. Glissez la roue crevée sous la caisse par sécurité.\n5. Retirez les vis, changez la roue, revissez à la main, en croix.\n6. Redescendez, puis serrez fort, en croix.\n"
                    "7. Contrôlez la pression de la roue de secours, puis le serrage après 50 km, à la clé dynamométrique.\n\nGalette étroite : 80 km/h au plus, et le garage au plus vite. Vis bloquée : montez sur la clé avec le pied, bien à plat, sans sauter.",
    "brut_net": "Trois montants à ne pas confondre, en France :\n- Brut : ce qui est écrit dans le contrat.\n- Net avant impôt : brut moins vos cotisations (retraite, CSG, chômage). C'est environ 77 à 78 % du brut pour un salarié non cadre du privé, environ 80 à 85 % pour un fonctionnaire titulaire.\n"
                "- Net versé : net avant impôt moins l'impôt prélevé à la source. C'est ce qui arrive sur votre compte.\n\nExemple dans le privé : 2 200 € brut, environ 1 710 € net avant impôt. Taux d'impôt de 3 % : environ 1 660 € versés.\n"
                "Le « net imposable » est un peu plus haut que le net : une partie de la CSG reste imposable.\n\nPour négocier : parlez en brut annuel, et demandez si les primes et le treizième mois sont dedans. Votre fiche de paie donne vos vrais chiffres.",
    "entretien_tel": "Entretien téléphonique :\nAvant :\n- Offre, CV et trois exemples chiffrés sous les yeux. Une feuille, pas dix.\n- Endroit calme, téléphone chargé, bonne réception. Verre d'eau. Autres notifications coupées.\n- Préparez : présentation en une minute, pourquoi ce poste, prétentions en brut, date de disponibilité.\nPendant :\n"
                     "- Décrochez avec prénom et nom. Tenez-vous debout : la voix porte mieux. Souriez, cela s'entend.\n- Réponses d'une minute au plus, puis silence. Le recruteur prend des notes.\n- Question mal entendue : faites répéter, ne devinez pas.\n- Notez son nom et sa fonction.\nÀ la fin :\n- Deux questions : l'équipe, la suite du recrutement et sa date.\n"
                     "- Message de remerciement le jour même, trois lignes.\n\nAppel surprise au mauvais moment : « Merci de votre appel. Je suis au travail, puis-je vous rappeler à 14 heures ? »\nPour vous exercer, dites « entraîne-moi à un entretien d'embauche ».",
    "hanche_lutte": "Projection de hanche, tapis et partenaire prévenus :\n1. Contrôle d'abord : une main tient son bras au-dessus du coude, l'autre passe dans son dos ou autour de la tête avec le bras. La tête seule, sans le bras, est interdite.\n2. Déséquilibre : tirez vers l'avant et en rond. S'il pousse, c'est le bon moment.\n3. Pivot : un pied devant les siens, l'autre rejoint, dos contre lui, genoux fléchis.\n"
                    "4. Vos hanches passent plus bas que les siennes, et dépassent un peu de son côté.\n5. Tendez les jambes, tirez le bras vers votre poche, tournez la tête vers l'extérieur. Il roule sur la hanche.\n6. Suivez au sol, poitrine sur poitrine, sans lâcher le bras.\n\n"
                    "Progression : 10 pivots sans adversaire, 10 entrées sans lever, 5 levées contrôlées, puis la chute.\nErreurs : hanches trop hautes, bras qui tirent sans pivot, tomber dessus de tout son poids.\nLibre et gréco-romaine : autorisée dans les deux. En gréco, aucune action avec les jambes sur les siennes.",
    "etsy_plus": "Vendre plus de planners sur Etsy, dans l'ordre :\n1. Regardez où ça bloque, dans les statistiques : peu de vues, travaillez titre et tags. Des vues sans vente, travaillez photos, prix et avis.\n2. Première image lisible en petit : un planner rempli, l'usage écrit en quatre mots. Testez deux versions, deux semaines chacune.\n"
                 "3. Un public par annonce : infirmière de nuit, agent, usine. Un titre fourre-tout ne ressort nulle part.\n4. Des lots : planner seul, puis pack de trois avec sommeil et budget. Le panier monte sans nouveau client.\n5. Dix à vingt annonces proches valent mieux qu'une seule parfaite.\n"
                 "6. Un extrait gratuit d'une page, sur Pinterest, avec le lien.\n7. Message après l'achat : le fichier s'ouvre-t-il bien ? Puis demandez un avis. Jamais d'avis acheté ou échangé.\n\nÀ savoir : une annonce dure quatre mois, puis se renouvelle avec 0,20 $ de frais. La renouveler plus tôt apporte peu.\n"
                 "Notez vues, favoris et ventes chaque dimanche : une seule modification à la fois, sinon vous ne saurez pas ce qui marche.",
    "essai_suisse": "Période d'essai en Suisse :\nLa règle (code des obligations, article 335b) :\n- Un mois si le contrat ne dit rien, trois mois au plus.\n- Chacun peut partir avec sept jours de préavis, sans donner de raison.\n- Maladie ou accident : la période s'allonge d'autant.\n- Pendant l'essai, la maladie ne protège pas du licenciement.\n- Votre convention collective ou votre contrat peut prévoir autre chose : lisez-les.\n\n"
                    "Pour la réussir :\n1. Première semaine : demandez ce qui est attendu à un mois, puis à trois. Notez-le.\n2. Dix minutes d'avance. En Suisse, à l'heure veut dire déjà prêt.\n3. Consignes écrites, procédures, rapports propres : reformulez au lieu de supposer.\n4. Demandez un point à mi-parcours, sans attendre qu'on vous convoque.\n5. Erreur : dites-la tout de suite, avec la correction.\n\n"
                    "Prudence : gardez de quoi vivre deux mois, et un logement résiliable, tant que l'essai n'est pas fini.",
    "cles_moto": "Clés de moto perdues :\n1. Refaites le trajet du plus récent au plus ancien : poches, casque, sac, serrure, dernier plein. Appelez les objets trouvés.\n2. Double disponible : utilisez-le, et faites-en refaire un autre cette semaine.\n3. Mettez la moto à l'abri ou ajoutez un antivol : quelqu'un a peut-être la clé.\n"
                 "4. Pas de double : concessionnaire de la marque, avec carte grise et pièce d'identité. Étiquette ou numéro de clé remis à l'achat : tout va plus vite. Sans numéro, il peut falloir changer le jeu de serrures.\n5. Clé à puce : elle doit être programmée. Un simple double taillé ouvre, mais ne démarre pas. Demandez si la vôtre en a une.\n"
                 "6. Assurance : certains contrats couvrent perte ou vol de clés, souvent avec délai et dépôt de plainte. Clés volées : plainte tout de suite.\n\nNe forcez pas la direction, ne percez pas le contacteur : la réparation coûte plus que la clé. Demandez le devis avant d'accepter.",
    "fuite_gaz": "Odeur ou fuite de gaz :\n1. Aucune étincelle : ni interrupteur, ni sonnette, ni ascenseur, ni cigarette, ni téléphone sur place. Ne rallumez et n'éteignez rien.\n2. Aérez si c'est sur votre passage : portes et fenêtres.\n3. Fermez le robinet de gaz s'il est accessible sans danger.\n4. Faites sortir tout le monde, par les escaliers, porte refermée derrière vous.\n"
                 "5. Appelez depuis l'extérieur : 18 ou 112, ou Urgence Sécurité Gaz, 0 800 47 33 33, gratuit, jour et nuit.\n6. Personne ne rentre avant l'accord des secours.\n\nÀ l'hôpital :\n- PC sécurité incendie d'abord, depuis une zone sûre : bâtiment, étage, odeur ou sifflement, malades sur place.\n- Interdisez l'accès, éloignez les curieux, guidez les secours.\n"
                 "- L'évacuation des patients se décide avec les soignants et le responsable sécurité.\n- Oxygène ou gaz médical : pas d'odeur, un sifflement. Aucune flamme, aucun corps gras, prévenez le service et la maintenance. Ne coupez jamais une vanne d'oxygène seul : des patients en dépendent.",
    "controle_moto": "Contrôle de police à moto :\n1. Clignotant, arrêt à l'endroit indiqué, moteur coupé, béquille. Mains visibles.\n2. « Bonjour. » Casque retiré quand on vous le demande, ou en le disant.\n3. Dites avant de fouiller : « Mes papiers sont dans ma veste. »\n4. À présenter : permis et carte grise. L'assurance se vérifie dans le fichier : plus de vignette depuis avril 2024.\n"
                     "5. Ce qu'ils regardent : casque attaché, gants homologués portés, gilet jaune dans la moto ou sur vous, plaque lisible et aux dimensions, pneus, éclairage, échappement.\n6. Alcool et stupéfiants : le dépistage peut être demandé sans infraction. Refuser est un délit.\n7. Désaccord : restez poli, ne discutez pas sur place. Vous pouvez ne pas reconnaître l'infraction, puis contester par écrit dans les délais indiqués.\n\n"
                     "Papier oublié : amende, puis cinq jours pour le présenter. Ne repartez que lorsqu'on vous le dit.",
    "recup_competition": "Récupérer après une compétition :\n- Dans l'heure : marche dix minutes, eau par petites gorgées, repas salé avec féculents et protéines. Après une pesée difficile, réhydratez-vous sur toute la soirée.\n- La nuit : dormez plus que d'habitude. C'est ce qui récupère le mieux.\n- Lendemain : repos, ou vingt minutes de marche ou de vélo doux.\n"
                         "- Deuxième jour : technique légère, sans opposition, si les courbatures baissent.\n- Troisième ou quatrième jour : entraînement normal. Tournoi à cinq combats ou grosse perte de poids : comptez une semaine.\n\nRepères pour reprendre : pouls du matin habituel, sommeil correct, envie d'y aller, aucune douleur en pivot.\n"
                         "Mal de tête, vertige ou trou de mémoire après un choc : aucun sport, avis médical. Plaie ou bouton suspect : pas de tapis avant d'avoir montré la peau à un médecin.",
    "ascenseur_bloque": "Personne bloquée dans un ascenseur :\n1. Bouton d'alarme de la cabine : il appelle le dépanneur. Donnez l'adresse, le bâtiment, le numéro de l'appareil.\n2. N'ouvrez jamais les portes de force et ne faites sortir personne entre deux étages : la cabine peut repartir. Seuls l'ascensoriste, les pompiers ou une personne formée et désignée dégagent quelqu'un.\n"
                        "3. Parlez-lui à travers la porte : combien sont-ils, un malade, un enfant ? La cabine n'est pas étanche, l'air ne manque pas.\n4. Malaise dedans, ou patient transporté : appelez le 18 ou le 15 tout de suite, sans attendre le dépanneur. À l'hôpital, prévenez aussi le PC sécurité et le service du patient.\n"
                        "5. Faites suivre les gestes par la voix :\n- Il répond : assis ou allongé, vêtements desserrés.\n- Il ne répond pas et respire : sur le côté.\n- Il ne respire pas : massage cardiaque, 100 à 120 appuis par minute.\n6. Restez là jusqu'au bout. Appareil condamné à tous les étages, puis main courante : heures d'arrêt, d'appel, d'arrivée, de sortie.",
    "constat": "Constat amiable, sans se faire piéger :\n1. Sécurité d'abord. Un blessé, même léger : 15 ou 112, et notez-le case 3.\n2. Un seul constat pour deux véhicules, rempli sur place. Notez vous-même la plaque et l'assurance de l'autre, d'après ses papiers.\n3. Cases du milieu : cochez seulement ce qui vous concerne, puis écrivez le nombre de cases cochées. C'est cette partie qui décide des responsabilités.\n"
               "4. Croquis : voies, flèches, panneaux, marquage au sol, position au moment du choc.\n5. Désaccord : écrivez-le dans « Mes observations », avant de signer. Relisez le côté de l'autre.\n6. Signature des deux conducteurs : ensuite, le recto ne se change plus. Le verso se remplit chez soi.\n7. Photos : plaques, dégâts, rue entière, traces. Témoins : nom et téléphone.\n\n"
               "Il refuse de signer ou s'en va : notez la plaque, remplissez quand même, écrivez « refus de signer ».\nEnvoi à l'assureur : cinq jours ouvrés. Sans blessé et en France, l'appli officielle « e-constat auto » fait la même chose. Ne signez rien sous la pression.",
    "client_impaye": "Client particulier qui ne paie pas :\n1. Jour 1 : message simple. Séance, date, montant, comment payer. Un oubli est fréquent.\n2. Jour 7 : appel. Proposez deux fois si c'est un souci d'argent, avec des dates écrites.\n3. Séances suspendues tant que le compte n'est pas à jour. Dites-le calmement.\n"
                     "4. Jour 15 : lettre recommandée de mise en demeure, avec montant, délai de huit jours et copie des preuves.\n5. Ensuite : conciliateur de justice, gratuit, puis injonction de payer au tribunal, sans avocat.\n\nPreuves à garder : devis ou contrat signé, messages de rendez-vous, facture. Délai pour agir contre un particulier : deux ans.\n"
                     "Pas de frais inventés, pas de menace, pas de message public.\n\nPour la suite : paiement avant la séance, ou carnet de cinq séances payé d'avance. Dites « écris une relance pour un client » et je la prépare.",
    "collegue_agresse": "Un collègue se fait agresser devant vous :\n1. Alerte en premier, à voix forte et à la radio : lieu, nombre d'agresseurs, arme ou non. Police : 17. Une alerte donnée vaut plus qu'un héros seul.\n2. Arme visible : distance, tout le monde dehors ou enfermé, attendez la police.\n3. Sans arme : approchez à deux, de côté. Donnez une sortie à l'agresseur, une seule voix parle : « Reculez, c'est fini. »\n"
                        "4. Il continue de frapper : vous pouvez défendre votre collègue. Le geste doit être nécessaire, immédiat et proportionné (légitime défense, article 122-5 du code pénal). Dès qu'il cesse, vous cessez.\n5. Au sol : jamais de poids sur le dos, le cou ou la poitrine. Sur le côté dès que possible, surveillez sa respiration.\n"
                        "6. Écartez votre collègue, faites-le examiner même s'il dit que ça va. Il ne reste pas seul.\n7. Vidéos conservées, témoins notés, main courante. Chacun écrit ce qu'il a vu, séparément. Déclaration d'accident du travail et plainte : proposez de l'accompagner.\n\nUn agent en danger ? Les consignes de votre service et vos gestes appris en formation priment.",
    "garde_lutte": "Garde de lutte, la position debout :\nLes repères :\n- Pieds un peu plus larges que les épaules, un pied devant. Poids sur l'avant du pied, talons légers.\n- Genoux fléchis, hanches basses, dos plat, tête haute : le front ne descend jamais sous les hanches.\n- Coudes près du corps, mains devant, à hauteur de poitrine.\n- En gréco-romaine : plus redressé, pour lutter au corps à corps.\n"
                   "Les exercices, trois fois par semaine :\n1. Déplacements en garde, sans croiser les pieds : 4 fois 1 minute.\n2. Changement de niveau, bassin qui descend, dos droit : 4 fois 10.\n3. Sprawl au signal : 4 fois 8, retour en garde en une seconde.\n4. Lutte de mains à deux : 4 fois 1 minute, but : garder l'intérieur.\n5. Pousser et tirer front contre front : 3 fois 40 secondes, sans se redresser.\n"
                   "L'erreur courante : se relever quand on fatigue. Faites-vous filmer en fin de séance, pas au début.",
    "fatigue_volant": "Fatigue au volant : une seule chose marche, s'arrêter et dormir.\n1. Premiers signes : bâillements, yeux qui piquent, nuque raide, kilomètres oubliés, écarts de trajectoire. Arrêtez-vous à la première aire ou au premier parking.\n2. Sieste de 15 à 20 minutes, portes fermées, moteur coupé, alarme réglée. Jamais sur la bande d'arrêt d'urgence.\n"
                      "3. Un café juste avant la sieste agit au réveil. Puis marchez dix minutes avant de repartir.\n4. Vitre ouverte, musique forte, chewing-gum : ils ne protègent pas de l'endormissement.\n5. Pause toutes les deux heures, plus souvent entre 2 h et 5 h.\n\n"
                      "Après une nuit de travail : sieste avant de prendre la route, ou transport, covoiturage. Dix-sept heures sans dormir se comparent à 0,5 g d'alcool. À moto, même règle : l'arrêt, pas le froid.",
    "crise_angoisse": "Calmer une crise d'angoisse :\n1. Asseyez-vous, dos calé, pieds au sol. Dites-vous : « C'est une crise, elle va passer. » Le pic dure souvent une dizaine de minutes.\n2. Soufflez plus longtemps que vous n'inspirez : 4 secondes par le nez, 6 par la bouche, pendant cinq minutes. Ni inspirations forcées, ni sac en papier.\n"
                      "3. Nommez cinq choses que vous voyez, quatre que vous touchez, trois que vous entendez.\n4. Restez où vous êtes si l'endroit est sûr : partir en courant entretient la peur. Au volant : arrêtez-vous.\n\nPour quelqu'un d'autre : voix calme, phrases courtes, à sa hauteur, sans le toucher sans accord. Respirez lentement avec lui.\n\n"
                      "Appelez le 15 : douleur qui serre la poitrine ou va dans le bras ou la mâchoire, malaise, vrai manque d'air, faiblesse d'un côté, ou première crise dont vous n'êtes pas sûr. Une crise peut ressembler à un problème cardiaque.\nElles reviennent ? Parlez-en à un médecin : cela se soigne bien. Idées noires : 3114, jour et nuit.",
    "echauffement_course": "Échauffement avant un footing, 10 minutes :\n1. 3 minutes : marche rapide, puis trot très lent.\n2. 2 minutes : chevilles, 10 cercles par pied ; balancers de jambe, 10 devant et 10 de côté.\n3. 2 minutes : montées de genoux, talons-fesses, pas chassés, 20 mètres chacun.\n4. 1 minute : 10 fentes marchées, 10 montées sur pointes.\n"
                           "5. 2 minutes : trois accélérations de 60 mètres, sans sprinter, retour en marchant.\n\nFooting tranquille : le point 1 suffit, les dix premières minutes servent d'échauffement. Fractionné : faites tout, avec 10 minutes de trot. Étirements longs : après, pas avant. Froid : gardez une couche pendant l'échauffement.",
    "panne_essence_moto": "Panne d'essence à moto :\n1. Sortez de la chaussée sur l'élan, clignotant, puis feux de détresse. Gilet jaune sur vous. Le triangle n'est pas exigé à moto : n'allez pas le poser au milieu des voitures.\n2. Robinet de réserve : seulement sur les motos anciennes. Une moto à injection n'en a pas ; ne relancez pas le démarreur, la pompe chauffe à sec.\n"
                          "3. Sur autoroute ou voie rapide : derrière la glissière, puis borne orange ou 112. Ne poussez pas la moto, n'appelez pas votre assurance d'abord.\n4. Ailleurs : station à moins d'un kilomètre, poussez moteur coupé, loin des voitures. Sinon, un proche ou l'assistance de votre assurance. Vérifiez qu'elle couvre la panne de carburant.\n"
                          "5. Bidon : homologué pour l'essence, bien fermé. Versez moteur froid, sans cigarette. Deux litres suffisent pour rejoindre une station.\nAu redémarrage : contact mis quelques secondes, deux ou trois fois, puis démarreur.\n\nPour l'éviter : compteur partiel remis à zéro à chaque plein.",
    "vol_materiel": "Quelqu'un vole du matériel, vous êtes de service :\n1. Alertez d'abord : radio ou téléphone, lieu, description, direction. Demandez un collègue. N'y allez pas seul s'il est agité ou armé.\n2. Abordez-le calmement, à distance, sans l'accuser : « Bonjour monsieur, sécurité. Ce matériel appartient au service, pouvez-vous le reposer ? » Beaucoup le rendent.\n"
                    "3. Il refuse, et vous avez vu le vol : l'article 73 du code de procédure pénale permet à toute personne de retenir l'auteur d'un délit flagrant puni de prison. Force strictement nécessaire, et police prévenue tout de suite (17). Un simple soupçon ne suffit pas.\n4. Ne fouillez ni ses poches ni son sac : demandez-lui de les ouvrir. Il refuse : attendez la police.\n"
                    "5. Il s'enfuit : laissez-le partir plutôt que risquer un blessé. Notez signalement, plaque, direction.\n6. Patient confus ou en détresse : c'est d'abord une affaire de soin, appelez l'infirmier.\n7. Faites garder les images de vidéosurveillance, puis écrivez la main courante : heures, faits vus, paroles exactes, témoins.\n\nLes consignes de votre service priment.",
    "loyer_suisse": "Loyer suisse : on négocie peu avant, on peut contester après.\nAvant de signer :\n- Marché tendu (Genève, Lausanne) : demander une baisse fait souvent passer le dossier suivant. Visez plutôt une place de parc, une remise en peinture ou la date d'entrée.\n- Annonce en ligne depuis des semaines, ou région détendue : proposez un montant précis, avec deux annonces comparables.\n"
                    "- Demandez le loyer de l'ancien locataire. Certains cantons imposent un formulaire officiel qui l'indique, dont Genève, Vaud et Fribourg.\nAprès la remise des clés :\n- Vous avez 30 jours pour contester le loyer initial auprès de l'autorité de conciliation (article 270 du code des obligations). Passé ce délai, c'est trop tard.\n"
                    "- Il faut un motif : pénurie de logements, signature par nécessité, ou forte hausse par rapport à l'ancien loyer.\n- L'ASLOCA, association des locataires, regarde votre bail et vos chances avant de lancer la démarche.\n\nGardez l'enveloppe du bail et le procès-verbal d'entrée daté : ils prouvent le délai.",
    "dormir_chaleur": "Dormir le jour quand il fait chaud :\n1. Aérez à fond la nuit et tôt le matin. Avant de vous coucher : fenêtres et volets fermés, côté soleil d'abord.\n2. Pièce la plus fraîche, même si ce n'est pas la chambre : rez-de-chaussée, côté nord.\n3. Douche tiède, pas glacée, juste avant.\n4. Ventilateur : utile, pas dirigé vers le visage. Au-delà de 35 °C dans la pièce, mouillez-vous aussi la peau, sinon il ne rafraîchit plus.\n"
                      "5. Drap de coton seul, rien d'autre. Bouillotte d'eau froide aux pieds si besoin.\n6. Un verre d'eau au coucher, une bouteille près du lit. Café : plus rien dans les six heures avant.\n7. Sommeil coupé en deux si la chaleur vous réveille : quatre heures le matin, une à deux heures avant le poste.\n\nMal de tête, nausées, confusion, peau brûlante : coup de chaleur, appelez le 15.",
    "chien_voiture": "Chien enfermé dans une voiture sur le parking :\n1. Regardez son état. Il halète fort, bave, titube ou ne bouge plus : urgence.\n2. Relevez la plaque, l'heure, la place. Prenez une photo.\n3. Faites appeler le propriétaire par l'accueil : « véhicule immatriculé… ». Il est peut-être aux urgences avec un patient : demandez à l'infirmier d'accueil.\n4. Pas de réponse en deux minutes, ou chien mal en point : 17, ou 18. Donnez plaque, lieu exact, état du chien.\n5. Restez à côté, faites de l'ombre, prévenez votre responsable.\n\n"
                      "Casser la vitre : dernier recours, chien en danger de mort et secours trop loin. Appelez d'abord, avec un témoin et une vidéo. Le juge apprécie ensuite.\nSorti : à l'ombre, eau fraîche à boire et sur les pattes, jamais glacée. Vétérinaire.\nPar temps frais et chien calme : trouvez le propriétaire, sans rien forcer.\nNotez tout dans la main courante.",
    "planning_veille": "Planning changé la veille.\n\nHôpital public :\n- Le tableau de service est connu 15 jours avant.\n- Un changement se signale au moins 48 heures avant, sauf besoin impératif du service.\n- Votre repos entre deux postes : 12 heures, 11 si un accord local le permet.\n\nSociété privée : votre convention et votre contrat fixent le délai. En sécurité privée, sept jours en général, moins avec votre accord ou en urgence.\n\nQue faire :\n1. Demandez le motif et le nouvel horaire par écrit, SMS compris.\n"
                       "2. Vérifiez vos 12 heures de repos et vos 48 heures sur sept jours. Dépassé : dites-le tout de suite, par écrit.\n3. Vous pouvez ? Acceptez contre une récupération notée noir sur blanc.\n4. Vous ne pouvez pas ? Répondez avec votre raison, proposez une autre date. Ne vous absentez pas sans réponse : risque de faute.\n5. Ça se répète : cadre, puis ressources humaines ou syndicat, avec la liste des dates.\n\nSource : décret du 4 janvier 2002, articles 6 et 13.",
    "personne_perdue": "Dame âgée perdue qui cherche son mari :\n1. Mettez-vous à sa hauteur, parlez lentement : « Je vais vous aider. Asseyons-nous. » Proposez un siège, de l'eau.\n2. Demandez son nom à elle, puis le nom et la date de naissance de son mari. Regardez s'il y a un papier, une carte, un bracelet, avec son accord.\n3. Appelez l'accueil ou les admissions : eux seuls cherchent dans le fichier. Un patient peut avoir demandé que sa présence reste secrète : laissez-les répondre.\n4. Accompagnez-la jusqu'au service, ou confiez-la à quelqu'un par son nom. Ne montrez pas seulement le couloir.\n\n"
                       "Elle semble confuse (date, lieu, répète la même question), essoufflée, tombée, trop peu couverte : elle est peut-être patiente elle-même. Prévenez l'infirmier d'accueil, ne la laissez pas sortir seule.\nMari introuvable : peut-être un autre hôpital, ou un souvenir ancien. Ne la contredisez pas, appelez un proche.\nNotez l'heure et à qui vous l'avez confiée.",
    "lutte_boxe": "Passer de la lutte à la boxe :\nCe que vous avez déjà : cardio, équilibre, hanches, goût du contact.\nCe qu'il faut corriger :\n1. Garde trop basse : mains aux pommettes, coudes serrés, menton rentré.\n2. Buste trop penché : redressez-vous, sinon vous prenez l'uppercut.\n3. Appuis trop larges : pieds à largeur d'épaules, arrière sur la pointe.\n4. Corps crispé : relâchez, serrez le poing seulement à l'impact.\n5. Envie d'accrocher : faites un pas de côté.\n\n"
                  "Plan de 8 semaines, 3 séances par semaine :\n- Semaines 1 et 2 : jab et déplacements, 6 rounds de 2 minutes devant un miroir.\n- Semaines 3 et 4 : jab, direct, retour en garde. Sac, 6 rounds.\n- Semaines 5 et 6 : parades et esquives avec partenaire, sans puissance.\n- Semaines 7 et 8 : assauts légers à thème, jab seulement, puis libre.\n\nPas d'opposition dure avant deux ou trois mois. Protège-dents, casque, gants de 16 onces. Coup à la tête avec vertige ou nausée : arrêt et médecin.\nObjectif MMA : gardez une séance de lutte, puis reliez les deux, jab qui prépare l'entrée aux jambes.",
    "gants_mouilles": "Gants de moto mouillés :\n1. Essorez en pressant, sans tordre.\n2. Papier journal ou essuie-tout dans chaque doigt, changé toutes les deux heures.\n3. À plat ou doigts vers le haut, air libre, pièce chauffée. Un ventilateur aide beaucoup.\n4. Comptez une nuit pour du textile, 24 à 48 heures pour du cuir ou une membrane.\n\nJamais sur un radiateur, au sèche-cheveux chaud ni au sèche-linge : le cuir durcit, la membrane se décolle.\nCuir sec : baume ou graisse pour cuir, en couche fine.\nPour demain : sous-gants fins, et une deuxième paire si vous roulez tous les jours. Gants encore humides : mains froides, freinage moins précis.",
    "bagarre": "Bagarre en salle d'attente, les coups partent :\n1. Alerte d'abord : bouton d'alarme ou radio, renfort, puis police au 17. N'intervenez pas seul contre deux.\n2. Faites sortir le public et les patients. Dégagez chaises, pieds à perfusion, objets.\n3. Voix forte, une consigne : « Arrêtez ! Reculez ! La police arrive. » Répétez la même phrase.\n4. À deux au moins : chacun s'occupe d'un homme, par le côté, jamais entre les deux. Séparez, écartez, puis bloquez la vue entre eux.\n5. Une arme, même possible : pas de contact, distance, portes fermées.\n6. Séparés : deux pièces différentes, un agent avec chacun, un soignant pour les blessures.\n\n"
                "La force : seulement pour faire cesser le danger, et rien de plus. Pas de prise au cou, pas de poids sur le dos ou la poitrine.\nÀ l'arrivée de la police : qui a fait quoi, témoins, caméra à conserver.\nRapport à chaud, certificat médical si vous êtes touché.",
    "voisin_message": "Message à votre voisin, à dire ou à glisser sous la porte :\n« Bonjour, je suis votre voisin du [étage]. Je travaille de nuit et je dors de 8 h à 15 h. J'entends beaucoup [la musique, les travaux] le matin. Est-ce que vous pourriez baisser, ou le faire plutôt après 15 h ? Dites-moi si je fais du bruit de mon côté en partant le soir. Merci beaucoup, [prénom], [téléphone]. »\n\nLe bon moment : en fin d'après-midi, reposé, pas juste réveillé.\nTravaux : demandez les jours et les heures, pas l'arrêt.\n\nRien ne change après deux demandes :\n1. Notez dates, heures, type de bruit pendant deux semaines.\n2. Prévenez le propriétaire ou le syndic par écrit.\n3. Conciliateur de justice : gratuit.\nLe jour aussi, un bruit répété, long ou très fort peut être sanctionné. Une vie normale, non.\nEn attendant : bouchons et bruit de fond. Dites « dormir malgré le bruit ».",
    "accouchement": "Accouchement devant les urgences :\n1. Criez à l'aide et faites venir l'équipe : infirmier d'accueil, médecin, brancard, kit d'accouchement. Un collègue y va en courant. Équipe injoignable : 15.\n2. Contact coupé, voiture calée, portes ouvertes côté mère. Éloignez les curieux, tendez un drap.\n3. Allongez-la sur le côté gauche ou demi-assise, au chaud. Restez avec elle, parlez calmement.\n4. La tête n'est pas visible : transfert immédiat avec les soignants. Elle ne marche pas.\n5. La tête sort : on ne bouge plus. Mains propres, gants. Soutenez la tête, sans tirer ni appuyer sur le ventre.\n"
                    "6. Le bébé est né : posez-le sur le ventre de sa mère, séchez-le, couvrez-le, surtout la tête. Notez l'heure.\n7. Ne tirez jamais sur le cordon. Ne le coupez pas : les soignants le font.\n\nCordon autour du cou : passez-le doucement par-dessus la tête, s'il glisse.\nCordon ou pied qui sort en premier : ne touchez à rien, elle ne pousse plus, urgence absolue, dites-le mot pour mot.\nLe bébé ne crie pas : séchez-le en frottant le dos. Il ne respire pas : dites-le au 15, suivez ses consignes.\nLa mère saigne beaucoup ou devient pâle : allongée, au chaud, signalez-le aussitôt.\nLes consignes des soignants et du 15 passent avant cette liste.",
    "vente_sans_ct": "Vendre une voiture sans contrôle technique :\nÀ un particulier : non, si elle a plus de 4 ans. Contrôle de moins de 6 mois obligatoire. S'il demande une contre-visite, vous pouvez vendre pendant les 2 mois prévus : l'acheteur la passera.\nÀ un professionnel de l'automobile : oui, le contrôle n'est pas exigé.\nPour la casse : oui, dans un centre VHU agréé, gratuitement si la voiture est complète.\n\nPapiers dans tous les cas : carte grise à votre nom, barrée et signée, certificat de cession (cerfa 15776), certificat de non-gage de moins de 15 jours, puis déclaration en ligne sous 15 jours.\n\n"
                     "« Vendue en l'état » ne vous protège pas : un défaut caché que vous connaissiez se retourne contre vous.\nSouvent rentable : passer le contrôle avant (60 à 90 euros environ). Même avec des défauts, il rassure et justifie le prix.\nCarte grise pas à votre nom : à régler d'abord.",
    "proteger_roman": "Protéger un roman contre le plagiat :\nVous êtes protégé dès l'écriture, sans formalité. Le seul problème : prouver la date.\n1. Gratuit : gardez toutes les versions, brouillons, courriels et sauvegardes datées.\n2. Preuve solide et peu chère : e-Soleau, en ligne à l'INPI, une quinzaine d'euros pour cinq ans.\n3. Autres voies : dépôt à la Société des gens de lettres, huissier, notaire.\n4. Publié sur Amazon : la date de mise en ligne aide. Pensez au dépôt légal à la BnF.\n5. Page de garde : © votre nom, année, tous droits réservés. Utile, pas obligatoire.\n\n"
                      "S'envoyer un recommandé à soi-même : preuve fragile, évitez de ne compter que là-dessus.\nUne idée ne se protège pas. Le texte, les personnages précis et l'intrigue détaillée, oui.\n\nCopie repérée : captures d'écran datées, puis signalement à la plateforme (Amazon a un formulaire dédié), puis courrier. Une alerte Google sur deux phrases rares de votre texte aide à surveiller.",
    "refus_echange": "Dire non à un collègue qui veut toujours échanger :\n« Non, je garde ma nuit cette fois. » Puis silence. Pas d'excuse longue : elle se discute.\n\nIl insiste : « Je t'ai dépanné trois fois ce mois-ci. Je ne peux pas à chaque fois. »\nIl culpabilise : « Je comprends, vois avec le cadre. Pour moi c'est non. »\nPar message : « Salut, je ne peux pas échanger le [date]. Demande dans le groupe, bon courage. »\n\nPour que ça s'arrête, fixez une règle :\n1. Un échange par mois au plus.\n2. Demandé une semaine avant.\n3. Rendu à une date précise, écrite tout de suite.\n4. Validé par le cadre : un échange oral vous laisse responsable du poste.\n\n"
                     "Vérifiez toujours votre repos de 12 heures avant de dire oui.\nRéponse sur le moment difficile ? « Je regarde mon planning, je te dis demain. »",
    "epilepsie": "Crise d'épilepsie dans le hall :\n1. Regardez l'heure tout de suite. Faites prévenir l'infirmier d'accueil par quelqu'un.\n2. Écartez chaises, lunettes, objets durs. Glissez une veste pliée sous sa tête, desserrez le col.\n3. Ne la tenez pas, ne mettez rien dans sa bouche. Elle ne peut pas avaler sa langue.\n4. Éloignez les curieux, personne ne filme.\n5. Les secousses s'arrêtent : mettez-la sur le côté, bouche vers le sol. Vérifiez qu'elle respire.\n6. Elle se réveille confuse : restez, parlez doucement. Rien à boire ni à manger.\n\n"
                 "Urgence, soignants immédiatement ou 15 (144 en Suisse) si :\n- la crise dure plus de 5 minutes, ou une autre suit ;\n- elle ne reprend pas connaissance ;\n- c'est une première crise, elle est enceinte, diabétique, blessée ou sortie de l'eau ;\n- elle respire mal après la crise. Elle ne respire plus : massage cardiaque, défibrillateur.\n\nÀ dire au soignant : heure de début, durée, ce qui bougeait, choc à la tête ou non.\nSource : Épilepsie-France.",
    "genou": "Mal au genou après la lutte. Je ne peux pas dire ce que c'est : un médecin doit examiner.\n\nUrgences ou médecin aujourd'hui si :\n- vous ne pouvez pas faire quatre pas ;\n- genou bloqué, impossible à plier ou à tendre ;\n- craquement, puis gonflement en quelques heures ;\n- il se dérobe, ou il est déformé ;\n- chaud, rouge, avec de la fièvre ;\n- mollet gonflé et douloureux.\n\nAucun de ces signes, les deux ou trois premiers jours :\n1. Arrêt de la lutte, des sauts et des pivots.\n2. Froid dans un linge, 15 minutes, plusieurs fois par jour.\n3. Jambe surélevée, bande peu serrée.\n"
             "4. Bougez doucement sans douleur, plutôt que d'immobiliser.\nAnti-inflammatoires : demandez au pharmacien avant.\n\nPas mieux après 48 à 72 heures, ou douleur qui revient à chaque séance : médecin du sport ou kiné.\nReprise : marcher, puis s'accroupir, puis courir, puis pivoter, sans douleur ni gonflement le lendemain. Lutte en dernier.",
    "pneus_moto": "Pneus de moto, quand les changer :\n1. Usure : au témoin, soit 1 mm de gomme dans les rainures. En pratique, changez vers 1,5 à 2 mm : sous la pluie, ça compte.\n2. Kilomètres : pneu sport arrière, souvent 5 000 à 8 000 km ; avant, un peu plus. Pneu route, jusqu'au double. Tout dépend de la conduite et de la pression.\n3. Âge : contrôle chaque année après 5 ans, remplacement à 10 ans au plus, même peu usé. La date est sur le flanc : « 2324 » veut dire semaine 23 de 2024.\n4. Tout de suite : craquelures, bosse, corde visible, entaille, profil carré qui fait tomber la moto d'un coup en virage.\n\n"
                  "Changez les deux ensemble, ou même modèle avant et arrière.\nNeufs : 100 à 200 km en douceur, sans angle ni gros freinage.\nPression à froid toutes les deux semaines : c'est ce qui les fait durer.",
    "conges_reste": "Je n'ai pas votre solde de congés. Où le trouver :\n1. Fiche de paie, en bas : « acquis », « pris », « solde ». À l'hôpital public, il est plutôt dans le logiciel de planning.\n2. Sinon, demandez au cadre ou aux ressources humaines un relevé écrit.\n\nCalcul rapide :\n- Hôpital public, temps plein : 25 jours ouvrés par an, moins les jours pris. Arrivé en cours d'année : au prorata.\n- Privé : 2,5 jours ouvrables par mois travaillé, moins les jours pris.\nÀ part : récupérations, repos de nuit, RTT. Ils ont leur propre compteur.\n\nFin d'année : demandez par écrit le report des jours non pris avant le 31 décembre.\nDites-moi vos jours acquis et pris : je fais le compte.",
    "fc_max": "Fréquence cardiaque maximale :\n- Estimation la plus fiable : 208 − (0,7 × âge). À 26 ans : 190 battements par minute environ.\n- Ancienne formule, 220 − âge : 194 au même âge. L'écart réel peut dépasser 10 battements dans les deux sens.\n\n"
              "La mesurer, en bonne santé, bien reposé, jamais seul :\n1. 15 minutes d'échauffement.\n2. Trois montées de 2 minutes, de plus en plus vite, retour en trottinant.\n3. La dernière à fond. La valeur la plus haute de la ceinture cardiaque est votre maximum.\n\n"
              "Zones utiles : endurance 65 à 75 %, seuil 85 à 90 %, rounds de lutte 90 % et plus.\nDouleur dans la poitrine, malaise ou problème cardiaque connu : pas de test, voyez un médecin.",
    "enfant_pleure": "Un enfant pleure pendant le cours :\n1. Arrêtez son combat, pas le cours. Un autre jeu simple pour le groupe.\n2. Mettez-vous à sa hauteur, au bord du tapis, à la vue de tous.\n3. Une seule question : « Tu as mal, ou tu es fâché ? » Il montre du doigt s'il ne parle pas.\n"
                    "4. Il a mal : regardez la zone sans la bouger. Choc à la tête, déformation, douleur qui dure : arrêt, parents, médecin ou 15.\n5. Il est triste ou vexé : « C'est dur de perdre. Respire avec moi trois fois. » Ni moquerie, ni « ce n'est rien ».\n"
                    "6. Laissez-lui le choix : reprendre avec un partenaire calme, ou vous aider à arbitrer cinq minutes.\n7. À la fin : un mot aux parents, avec un point réussi.\n\nIl pleure à chaque séance : parlez-en avec ses parents, sans lui faire reproche.",
    "accident_route": "Accident de la route avec un blessé :\n1. Protéger : arrêtez-vous après l'accident, feux de détresse, gilet. Coupez les moteurs, personne ne fume. Triangle à 30 m, seulement si vous ne risquez rien.\n"
                      "2. Alerter : 15, 18 ou 112. Route, sens, point de repère, nombre de blessés, état de chacun. Ne raccrochez pas le premier.\n3. Ne le déplacez pas, sauf danger immédiat : feu, circulation, noyade.\n4. Motard : laissez le casque. Desserrez la jugulaire, ouvrez la visière, tenez la tête dans l'axe s'il est conscient.\n"
                      "5. Il saigne beaucoup : appuyez fort sur la plaie, sans lâcher.\n6. Il ne répond plus : le 15 vous guide au téléphone, haut-parleur allumé. Ne respire pas : massage cardiaque, 100 à 120 par minute.\n7. Couvrez-le, parlez-lui, ne donnez rien à boire.\n\nSuisse : 144. Autoroute : passez d'abord derrière la glissière.",
    "detenu": "Détenu ou gardé à vue amené aux urgences :\n1. La garde reste à l'escorte, du début à la fin : police, gendarmerie ou pénitentiaire. Ne la remplacez jamais, même deux minutes.\n2. Avant l'arrivée : entrée discrète, box fermé si possible, loin de la salle d'attente. Prévenez l'infirmier d'accueil et le cadre.\n"
              "3. Regardez le box : rien à portée qui coupe, pique ou se lance. Une deuxième issue ? Dites-le à l'escorte.\n4. Éloignez curieux et téléphones. Ni nom, ni motif, à personne, famille comprise.\n5. Menottes, présence pendant l'examen : le soignant et l'escorte en décident, pas vous.\n"
              "6. Incident : vous protégez les patients et les soignants, l'escorte maîtrise. Vous l'aidez si elle le demande.\n7. Main courante : arrivée, départ, service de l'escorte, faits. Rien de médical.\n\nLa consigne écrite de votre établissement passe avant cette liste.",
    "mail_banque": "Mail ou SMS de la banque, vrai ou faux :\n1. Il vous presse, menace de bloquer le compte ou promet un remboursement : arnaque, presque toujours.\n2. Il demande un code, un mot de passe, un numéro de carte, ou de valider une opération « pour l'annuler » : arnaque, toujours.\n"
                   "3. Regardez l'adresse complète de l'expéditeur, pas le nom affiché. Mais une bonne adresse ne prouve rien : elle s'imite.\n4. Ne cliquez pas. Ouvrez l'appli de la banque vous-même : si c'est vrai, le message y est.\n5. Un doute : appelez le numéro au dos de votre carte, jamais celui du message.\n\n"
                   "Déjà cliqué ou donné un code : faites opposition tout de suite, changez le mot de passe, prévenez la banque. SMS suspect : transférez-le au 33700.\nDites « ai-je des mails suspects ? » et je contrôle votre boîte.",
    "steak": "Steak à point, 2 cm d'épaisseur :\n1. Sortez-le 20 minutes avant. Séchez-le bien : c'est ce qui le fait dorer.\n2. Poêle très chaude, un peu d'huile. Salez juste avant.\n3. 3 minutes d'un côté, 3 minutes de l'autre, sans le piquer ni l'écraser.\n4. Dernière minute : une noix de beurre, arrosez.\n5. Repos 4 minutes sous une feuille d'aluminium. Poivrez.\n\n"
             "Saignant : 2 minutes par côté. Bien cuit : 4 à 5. Avec un thermomètre : 50 °C saignant, 57 °C à point.\nPlus épais que 3 cm : dorez-le, puis finissez au four à 120 °C.",
    "ct_moto": "Contrôle technique moto :\n- Quand : dans les 6 mois avant ses 5 ans, puis tous les 3 ans. Personne ne vous prévient.\n- Prix : 60 à 85 € selon le centre.\n- 80 points vérifiés. Apportez la carte grise.\n\nLa veille, 20 minutes :\n"
               "1. Tous les feux, clignotants, stop aux deux freins, klaxon.\n2. Pneus : témoins d'usure, coupures, pression.\n3. Freins : épaisseur des plaquettes, niveau et couleur du liquide, aucune fuite.\n4. Direction : tourne sans point dur ni jeu.\n5. Fourche : ni huile ni piqûre.\n6. Chaîne tendue et graissée.\n"
               "7. Rétroviseurs, béquille, plaque lisible et bien fixée.\n8. Échappement homologué, chicane en place : c'est regardé de près.\n\nRefusé : deux mois pour réparer et repasser.\nSource : https://www.service-public.gouv.fr/particuliers/vosdroits/F37538",
    "portefeuille": "Portefeuille perdu ou volé, dans l'ordre :\n1. Tout de suite : opposition dans l'appli de la banque, ou au 0 892 705 705, jour et nuit.\n2. Volé : plainte au commissariat ou à la gendarmerie, avant de refaire les papiers. Perdu : pas de police, la déclaration se fait à la mairie avec la nouvelle demande.\n"
                    "3. Carte d'identité ou passeport d'abord : on vous la demande pour tout le reste. Pré-demande sur France Titres (ants.gouv.fr), puis rendez-vous dans n'importe quelle mairie équipée.\n4. Permis et carte grise : en ligne, sur France Titres.\n5. Carte Vitale : sur votre compte ameli.\n"
                    "6. Badge ou carte professionnelle : prévenez votre employeur le jour même.\n7. Regardez vos comptes pendant un mois.\n\nPensez aux objets trouvés de la mairie et des transports.\nSource : https://www.justice.fr/fiche/faire-cas-perte-papiers-identite-temps",
    "allemand_suisse": "Avant tout : à Genève, Lausanne, Neuchâtel, Sion ou Fribourg, on travaille en français. L'allemand n'est utile que pour Zurich, Berne, Bâle, ou une région bilingue.\n\nPour l'apprendre vite, 30 minutes par jour :\n1. Mois 1 : les 500 mots les plus courants en cartes espacées, plus se présenter, demander, refuser.\n"
                       "2. Mois 2 : les phrases de votre métier. En sécurité : « Kann ich Ihnen helfen? », « Bitte warten Sie hier », « Sie dürfen hier nicht rein ».\n3. Dès la troisième semaine : deux conversations par semaine avec quelqu'un, même courtes.\n4. Mois 3 à 6 : viser le niveau A2, puis B1 pour un poste au contact du public.\n\n"
                       "Apprenez l'allemand standard : il s'écrit partout. Le suisse allemand se parle seulement, vous le comprendrez sur place.\nDites « fais-moi des fiches d'allemand pour la sécurité » pour commencer.",
    "drone_hopital": "Drone au-dessus de l'hôpital :\n1. Un hélicoptère attendu ? Prévenez tout de suite le SAMU ou la régulation : un drone près de l'hélistation peut le faire tomber.\n2. Notez l'heure, la direction, la hauteur, la couleur. Filmez-le depuis votre poste.\n"
                    "3. Cherchez le pilote : il est souvent à moins de 200 mètres, à découvert, les yeux en l'air.\n4. « Bonjour, le vol est interdit ici, un hélicoptère peut arriver. Posez-le, s'il vous plaît. »\n5. Il refuse ou reste introuvable : le 17. Prévenez votre responsable.\n"
                    "6. N'essayez pas de l'abattre ni de le prendre, et ne fouillez personne.\n7. Main courante : horaires, description, images gardées.\n\nLa règle : pas de vol de loisir au-dessus de l'espace public en ville, ni la nuit. Jusqu'à 6 mois de prison et 75 000 € d'amende.\nSource : https://www.service-public.gouv.fr/particuliers/vosdroits/F35675",
    "rouille_reservoir": "Rouille dans un réservoir de moto. Danger d'abord : les vapeurs d'essence explosent, même réservoir vide. Dehors, sans flamme, sans cigarette, sans sèche-cheveux ni perceuse à côté.\n1. Réservoir déposé, vidé, robinet et jauge retirés. Trous bouchés.\n"
                         "2. Lavez deux fois à l'eau chaude et au liquide vaisselle, puis laissez aérer 24 heures.\n3. Remplissez de vinaigre blanc, 12 à 24 heures. Secouez avec une poignée d'écrous, comptés avant et après.\n4. Videz, rincez avec de l'eau et du bicarbonate, puis à l'eau claire.\n"
                         "5. Séchez vite, à l'air froid d'un compresseur ou au soleil. Un peu d'alcool à brûler chasse l'eau, toujours dehors.\n6. Il rouille en quelques heures : huile légère, essence, ou résine pour réservoir le jour même.\n7. Filtre à essence neuf.\n\n"
                         "Trou ou tôle molle : changez-le, ne soudez jamais vous-même. Rouille dehors seulement : ponçage fin, convertisseur, apprêt, peinture. Moto sous garantie : le concessionnaire d'abord.",
    "sac_competition": "Sac pour une compétition de lutte :\nPapiers : licence, pièce d'identité, convocation, autorisation parentale pour un mineur.\nTapis :\n- Maillot rouge et maillot bleu. Un seul maillot réversible suffit s'il est accepté.\n- Chaussures, lacets attachés avec du ruban.\n- Mouchoir en tissu, protège-dents, genouillères.\n"
                       "Pesée : claquettes, short léger, votre balance si vous êtes juste.\nEntre les combats : survêtement, couverture, deux tee-shirts secs, serviette, corde à sauter.\nManger : eau, bananes, riz ou pâtes, compotes, barres simples. Rien de nouveau ce jour-là.\nSoins : bande, pansements, coton pour le nez, ciseaux. Ongles coupés la veille.\n\n"
                       "Le plus oublié : les claquettes. Pieds nus hors du tapis, puis dessus, c'est interdit et sale.",
    "panne_autoroute": "En panne sur l'autoroute :\n1. Feux de détresse. Garez-vous sur la bande d'arrêt d'urgence, le plus à droite possible.\n2. Gilet enfilé avant de sortir. Tout le monde sort par la droite.\n3. Derrière la glissière, tout de suite, loin des voitures. N'attendez jamais dedans.\n"
                       "4. Pas de triangle : le poser vous expose à la circulation.\n5. Appelez depuis une borne orange, il y en a une tous les 2 km : elle vous localise. Marchez derrière la glissière. Borne trop loin : le 112.\n6. Ne réparez rien, même une roue. Seul un dépanneur agréé intervient.\n\n"
                       "Arrêté sur une voie de circulation : sortez vite, passez la glissière, appelez le 112.\nSource : https://www.autoroutes.sanef.com/fr/assistance/depannage-sur-autoroute",
    "echauffement_moto": "Avant une sortie à moto par temps froid, 5 minutes, à l'intérieur :\n1. Mains et poignets : ouvrir et fermer 20 fois, puis 10 cercles dans chaque sens.\n2. Nuque : regarder à gauche, à droite, 10 fois, sans forcer.\n3. Épaules : 15 grands cercles en arrière.\n4. Hanches : 10 levers de genou par jambe, puis 10 squats lents.\n5. Chevilles : 10 cercles chacune.\n\n"
                         "Équipez-vous au chaud, juste avant de partir. En route : pause toutes les 45 minutes environ, et dès que les doigts s'engourdissent, car vous freinez moins bien. Premiers kilomètres doux, les pneus sont froids aussi.",
    "retard_train": "Train en retard, compté à l'arrivée. TGV INOUI et Intercités : quelle que soit la cause.\n\n| Retard | TGV INOUI, Intercités | Ouigo |\n| --- | --- | --- |\n| 30 min à 1 h | 25 % du billet | rien |\n| 1 à 2 h | 25 % | 25 % |\n| 2 à 3 h | 50 % | 50 % |\n| plus de 3 h | 75 % | 50 % |\n\n"
                    "- TER : chaque région a sa règle.\n- Dès une heure d'attente : boissons et repas selon l'horaire, si possible.\n- Demande en ligne, sur le site de la SNCF, avec le numéro du dossier. Demandez un virement plutôt qu'un bon d'achat.\n"
                    "- Train supprimé, ou plus d'une heure de retard annoncée : vous pouvez aussi renoncer et vous faire rembourser.\nSource : https://www.sncf-voyageurs.com/fr/contactez-nous/en-cas-de-retard/tgv-inoui-intercites/",
    "aiguille": "Piqûre d'aiguille au travail :\n1. Ne faites pas saigner. Eau et savon tout de suite, puis rincez.\n2. Désinfectez au moins 5 minutes : Dakin, sinon alcool à 70°.\n"
                "3. Avis médical dans l'heure, aux urgences : dites « accident d'exposition au sang ». Si un traitement est utile, il se commence au mieux dans les quatre heures.\n"
                "4. Notez l'heure, le lieu, l'objet et le patient concerné, pour le médecin.\n5. Prévenez le responsable. Déclaration d'accident du travail sous 24 heures, puis médecin du travail pour le suivi.\n\n"
                "L'aiguille : ne la remettez jamais dans son capuchon. Collecteur jaune, avec une pince si possible.\nSource : https://inrs.fr/dam/inrs/CatalogueAffiche/TI-A-775.pdf",
    "menace_sauter": "Personne qui menace de sauter, en attendant les soignants :\n1. Faites donner l'alerte par un collègue : infirmier, médecin, cadre, renfort. Pompiers au 18 si elle est déjà au bord. Lieu et étage exacts.\n"
                     "2. Une seule personne parle. Restez visible, à distance, sans geste brusque.\n3. « Je suis là, je reste avec vous. Dites-moi ce qui se passe. » Écoutez, laissez les silences.\n"
                     "4. Ni reproche, ni défi, ni mensonge, ni promesse intenable.\n5. Collègues : éloignez le public, dégagez aussi la zone en dessous.\n6. Ne vous jetez pas sur elle et ne vous penchez pas : vous pourriez tomber tous les deux.\n"
                     "7. Elle s'éloigne du bord : remerciez-la, fermez l'accès, ne la laissez jamais seule avant le relais du soignant.\n\nAprès : compte rendu, et parlez-en avec l'équipe. Le 3114 répond 24 h/24, aux professionnels et aux proches aussi.",
    "conduire_suisse": "Conduire en Suisse avec un permis français :\n- De passage ou frontalier : votre permis français suffit.\n- Installé en Suisse : échangez-le dans les 12 mois après l'arrivée. Passé ce délai, vous n'avez plus le droit de conduire.\n"
                       "- Échange : service des automobiles du canton, avec permis original, titre de séjour, photo et test de la vue. Pas d'examen en principe pour un permis français.\n"
                       "- Vitesse : 50 en ville, 80 hors localité, 120 sur autoroute.\n- Feux de jour allumés, vignette sur autoroute (40 francs), alcool : 0,5 pour mille.\n\nLes excès de vitesse coûtent bien plus cher qu'en France.\n"
                       "Source : https://www.vd.ch/mobilite/automobile-et-navigation/permis/echanger-un-permis-etranger",
    "crachat": "On vous a craché dessus au travail :\n1. Éloignez-vous, faites prendre le relais par un collègue.\n2. Peau : eau et savon, tout de suite. Yeux ou bouche : rincez à l'eau ou au sérum physiologique, au moins cinq minutes. Rien d'autre dans les yeux.\n"
               "3. Yeux, bouche ou plaie touchés : voyez un médecin des urgences dans les quatre heures. Vous y êtes déjà, dites « accident d'exposition ». Il évalue le risque. Sur une peau saine, il est très faible.\n4. Prévenez votre responsable et faites déclarer l'accident du travail : sous 24 heures.\n"
               "5. Rapport : heure, lieu, propos exacts, témoins, vidéosurveillance à conserver.\n6. Plainte : cracher sur quelqu'un est une violence, même sans blessure. Demandez à l'employeur de vous accompagner.\n\nC'est humiliant, et c'est une agression. Parlez-en à la médecine du travail ou à un collègue.",
    "avis_negatif": "Réponse à un avis négatif, à adapter :\n\nBonjour [Prénom],\n\nMerci d'avoir pris le temps d'écrire. Je comprends votre déception concernant [le point précis].\n[Ce qui s'est passé, en une phrase, sans vous justifier.]\n"
                    "Je vous propose [une séance reprise / un échange téléphonique]. Écrivez-moi à [contact], je vous réponds sous 48 heures.\n\n[Votre prénom]\n\nÀ savoir :\n- Répondez sous deux jours, une seule fois, au calme. Les futurs clients lisent surtout votre réponse.\n"
                    "- Jamais de détail sur la santé ou la vie du client.\n- Avis faux ou insultant : signalez-le à la plateforme, puis répondez en une phrase.\n\nCollez-moi l'avis : j'écris la réponse exacte.",
    "plateau_3d": "Nettoyer le plateau de l'imprimante 3D :\n1. Laissez-le refroidir, puis décollez les restes en pliant la plaque magnétique. Pas de lame métallique sur le revêtement.\n2. Entre deux impressions : alcool isopropylique à 90 % ou plus et chiffon propre, plateau froid.\n"
                  "3. Toutes les 5 à 10 impressions, ou si ça n'accroche plus : eau chaude, liquide vaisselle, éponge douce. Rincez, séchez au papier.\n4. Ne touchez plus la surface avec les doigts : le gras est la première cause de décollement.\n5. Jamais d'acétone sur un plateau PEI texturé.\n\nColle en bâton restante : eau tiède, elle part toute seule.",
    "cadre_planning": "Demander un changement de planning à votre cadre :\n1. Le plus tôt possible, avec une solution déjà prête : c'est ce qui fait dire oui.\n2. Trouvez d'abord un collègue d'accord pour échanger, de même qualification, repos légal respecté pour les deux.\n"
                      "3. À l'oral, hors du moment chaud : « Bonjour, j'aurais besoin d'être en repos le [date]. [Collègue] est d'accord pour prendre ma nuit, je prends la sienne le [date]. Est-ce que ça vous convient ? »\n"
                      "4. Confirmez par écrit le jour même : dates, noms, accord. Sans trace, l'échange n'existe pas.\n5. Refus : demandez quelle autre date est possible.\n\nMotif personnel : vous n'êtes pas obligé de le détailler.",
    "dispute": "Deux personnes se disputent en salle d'attente :\n1. Appelez un collègue, puis approchez calmement, mains visibles, sans vous placer entre les deux.\n2. Séparez les regards : « Monsieur, venez avec moi, je vous écoute. » Votre collègue prend l'autre.\n"
               "3. Une personne à la fois : « Expliquez-moi ce qui s'est passé. » Ne cherchez pas qui a raison.\n4. Rappelez la règle, une seule fois : « Ici, personne ne crie. Je veux que vous soyez soigné dans le calme. »\n5. Installez-les loin l'un de l'autre, hors de vue. Prévenez l'infirmier d'accueil : douleur ou attente peuvent expliquer la colère.\n"
               "6. Menaces, coups ou arme : éloignez le public, renfort, appelez le 17.\n7. Notez l'heure, les faits, les propos exacts et les témoins.",
    "creatine": "Créatine : le moment compte peu, la régularité compte.\n- Dose courante : 3 à 5 g par jour, tous les jours, même au repos.\n- Avec un repas : mieux toléré par l'estomac.\n- Phase de charge : inutile. Sans elle, les muscles sont pleins en trois à quatre semaines.\n- Un à deux kilos d'eau en plus possibles : à prévoir si vous avez une pesée en lutte.\n"
                "- Forme : monohydrate simple. En compétition, produit contrôlé antidopage (norme NF EN 17444).\nMaladie des reins ou traitement régulier : demandez d'abord à un médecin.",
    "auto_suisse": "Emmener sa voiture en déménageant en Suisse :\n1. Utilisée par vous depuis au moins 6 mois à l'étranger, et gardée ensuite : elle entre sans taxe, comme effet de déménagement.\n2. Au premier passage : formulaire 18.44 rempli, à un bureau de douane ouvert aux marchandises, du lundi au vendredi. Annoncez la voiture même si elle arrive plus tard.\n"
                   "3. Papiers : carte grise, pièce d'identité, contrat de travail ou bail suisse, autorisation de séjour si vous l'avez déjà.\n4. Moins de 6 mois d'usage : TVA de 8,1 % et impôt automobile de 4 %.\n5. Ensuite : contrôle technique cantonal, assurance suisse, plaques du canton. Un an au plus pour immatriculer, dans le canton de Vaud notamment.\n\n"
                   "Voiture ancienne ou modifiée : demandez l'avis du service des automobiles avant de partir. Une réparation pour le contrôle peut coûter plus que la voiture.\nSource : https://www.bazg.admin.ch/fr/demenagement-importation-procedure-a-suivre",
    "petg_plateau": "Faire tenir le PETG sur le plateau :\n1. Lavez le plateau à l'eau chaude et au liquide vaisselle, séchez, ne touchez plus la surface.\n2. Plateau PEI texturé à 70 °C, 75 à 80 °C pour une grande pièce. Première couche lente, ventilateur coupé.\n"
                    "3. Séchez la bobine : 65 °C pendant 6 à 8 heures.\n4. Pièce haute ou étroite : bordure de 5 à 8 mm dans le logiciel.\n5. Coins qui se lèvent : pas de courant d'air, ventilateur réduit à 30 ou 40 %.\n6. Plateau lisse : une fine couche de colle en bâton. Elle évite surtout que le PETG arrache la surface.\n\n"
                    "Décollez seulement une fois le plateau froid.",
    "tiktok_quand": "Quand publier sur TikTok :\nAucun jour n'est meilleur pour tous les comptes. Les classements en ligne se contredisent.\n1. Regardez vos statistiques : Outils pour les créateurs, Abonnés, activité par heure. Il faut environ 100 abonnés.\n"
                    "2. En attendant, testez trois créneaux : 7 h (avant la séance), 12 h (pause), 18 à 20 h (après le travail).\n3. Deux semaines, 4 vidéos par semaine, un créneau différent à chaque fois.\n4. Comparez la durée de visionnage, pas les « j'aime ». Gardez le meilleur créneau.\n"
                    "5. Les deux premières secondes comptent plus que l'heure.",
    "trop_cher": "Un client trouve vos séances trop chères :\n1. Ne baissez pas tout de suite. Demandez : « Trop cher par rapport à quoi ? » Budget, comparaison ou doute : la réponse change tout.\n"
                 "2. Budget : « On peut faire une séance tous les quinze jours, avec un programme à suivre entre les deux. »\n3. Comparaison : « Le prix comprend le déplacement, le matériel et un suivi à votre niveau, chez vous. »\n4. Doute : « Faisons une première séance. Vous décidez ensuite. »\n"
                 "5. Séance à deux : chacun paie moins, vous gagnez plus.\n6. Il refuse toujours : « Je comprends. Mon tarif reste le même, ma porte aussi. » Une remise accordée une fois devient le prix.",
    "permis_lb_tableau": "Permis de séjour suisses, citoyens de l'Union européenne :\n| | Permis L | Permis B |\n|---|---|---|\n| Contrat | Plus de 3 mois, moins d'un an | Un an ou plus, ou sans limite de durée |\n| Durée | Celle du contrat | 5 ans |\n| Renouvellement | Possible | Possible |\n"
                          "| Logement | En Suisse | En Suisse |\n| Demande | À la commune, avant de commencer | À la commune, avant de commencer |\nLe contrat de travail décide du permis.\nSource : https://www.sem.admin.ch/fr/faq-libre-circulation-des-personnes",
    "permis_lb": "Suisse, permis des citoyens de l'Union européenne :\n- L (courte durée) : contrat de plus de 3 mois et de moins d'un an. Valable le temps du contrat.\n- B (séjour) : contrat d'un an ou plus, ou sans limite de durée. Valable 5 ans, renouvelable.\n"
                 "- G (frontalier) : vous habitez en France et rentrez au moins une fois par semaine.\n- Moins de 3 mois de travail : pas de permis, l'employeur annonce en ligne.\nLe contrat de travail décide du permis. Demande à la commune, avant de commencer.\n"
                 "Source : https://www.sem.admin.ch/fr/faq-libre-circulation-des-personnes",
    "poids": "Perdre du poids avant une compétition de lutte, sans se mettre en danger :\n- Commencez plusieurs semaines avant, progressivement. C'est la meilleure stratégie pour la santé et la performance, selon l'INSEP.\n"
             "- Réduisez un peu les quantités, gardez les protéines à chaque repas et les légumes. Gardez assez de glucides autour des entraînements.\n- Buvez normalement jusqu'au bout. Ni sauna, ni combinaison de sudation, ni diurétique, ni privation d'eau.\n"
             "- Une perte rapide fait surtout perdre de l'eau et du muscle, donc de la force. Des lutteurs en sont morts.\n- Trop loin du poids à une semaine de la pesée : combattez dans la catégorie au-dessus.\n"
             "Arrêtez et consultez en cas de vertiges, crampes, palpitations ou confusion. Un médecin du sport ou un diététicien fixe l'objectif.\nSource : https://books.openedition.org/insep/1232",
    "vente_auto": "Vendre une voiture à un particulier, papiers à remettre :\n1. Carte grise à votre nom, barrée, avec « vendu le », date, heure et signature.\n2. Contrôle technique de moins de 6 mois, si la voiture a plus de 4 ans.\n"
             "3. Certificat de situation administrative (non-gage) de moins de 15 jours, gratuit.\n4. Certificat de cession, cerfa 15776, signé à deux.\n"
             "Ensuite : déclarez la vente en ligne sous 15 jours, puis donnez le code de cession à l'acheteur. Il est valable 15 jours. Prévenez votre assurance.\n"
             "Carte grise perdue ou pas à votre nom : à régler avant la vente.\nVirement ou chèque de banque vérifié avant de donner les clés.\nSource : https://www.service-public.gouv.fr/particuliers/vosdroits/F1707",
    "tva": "TVA en micro-entreprise, seuils 2026 de chiffre d'affaires annuel :\n- Services (coaching, logiciels, automatisation) : 37 500 €, seuil majoré 41 250 €.\n- Vente de marchandises : 85 000 €, seuil majoré 93 500 €.\n"
             "Entre les deux seuils : TVA à facturer à partir du 1er janvier suivant.\nAu-dessus du seuil majoré : TVA dès le jour du dépassement.\nEn dessous : pas de TVA. Écrivez sur vos factures « TVA non applicable, art. L. 223 et s. du CIBS » (l'ancienne mention, art. 293 B du CGI, reste tolérée jusqu'au 31/12/2027).\n"
             "Seuils à revérifier chaque année.\nSource : https://www.economie.gouv.fr/entreprises/gerer-sa-micro-entreprise/micro-entreprise-que-se-passe-t-il-quand-le-seuil-de-chiffre-daffaires-est-depasse",
    "studio_lausanne": "Loyer d'un studio à Lausanne : comptez 900 à 1 150 francs par mois, plus 80 à 120 francs de charges.\n- Annonces vues en 2026 : de 750 à 1 510 francs hors charges.\n- Moyenne du canton de Vaud pour un logement d'une pièce déjà occupé : 896 francs en 2024. Une nouvelle location coûte plus cher.\n"
             "- Garantie de loyer : 3 mois au plus.\n- Le dossier demande en général un contrat de travail, des fiches de salaire et un extrait des poursuites.\nSources : https://www.vd.ch/fileadmin/user_upload/organisation/dfin/statvd/Publications/Numerus/Numerus-08-2026_Loyers.pdf et annonces immobilier.ch",
    "lamal": "Assurance maladie de base en Suisse, 2027, adulte :\n- Moyenne suisse : 487,60 francs par mois.\n- Canton de Vaud : environ 545 francs (calculé d'après la hausse annoncée de 16,90 francs, soit 3,2 %).\n- 19 à 25 ans : 338,80 francs en moyenne.\n"
             "Le prix change selon l'assureur, la commune et la franchise (300 à 2 500 francs) : franchise haute, prime plus basse.\n- Après votre installation : 3 mois pour vous affilier.\n- Frontalier habitant en France : autres tarifs.\n"
             "Comparateur officiel : https://www.priminfo.admin.ch\nSource : https://www.bag.admin.ch/fr/newnsb/BfuGvedj0OOX",
    "nuit": "Travail de nuit, durées maximales en France :\n- Hôpital public, travail continu : 10 heures par nuit. Jusqu'à 12 heures d'amplitude, pauses comprises, si l'établissement l'a décidé pour la continuité du service. 48 heures par semaine au plus.\n"
            "- Repos à l'hôpital public : 12 heures entre deux services en principe, 36 heures de suite par semaine, 4 jours pour 2 semaines.\n"
            "- Secteur privé : 8 heures par nuit, 40 heures par semaine en moyenne sur 12 semaines. Un accord collectif peut prévoir plus.\n"
            "Source : https://www.service-public.gouv.fr/particuliers/vosdroits/F573\nSource : https://www.service-public.gouv.fr/particuliers/vosdroits/F2212",
    "primenuit": "Hôpital public : 25 % de votre rémunération horaire, pour chaque heure faite entre 21 h et 6 h.\n- Calcul : (traitement brut annuel + indemnité de résidence) ÷ 1 820 × 25 %.\n"
                 "- Exemple, 22 000 € bruts par an : environ 3 € de plus par heure, soit 27 € pour une nuit complète (9 heures comptées).\n- Titulaires et contractuels de l'hôpital. Salarié d'une société de sécurité : voir sa convention collective.\n"
                 "Source : décret 2023-1238 du 22 décembre 2023",
    "fouille": "Agent de sécurité privée en France :\n- Regarder dans un sac ouvert : autorisé.\n- Fouiller le sac : seulement avec l'accord de son propriétaire.\n"
               "- Palper une personne : accord exprès, agent du même sexe, et seulement si un arrêté du préfet le permet (menace grave ou périmètre de protection). Règle à part pour les stades et salles de plus de 300 spectateurs.\n"
               "- Inspecter un véhicule et son coffre : possible depuis la loi du 18 août 2026, avec l'accord exprès du conducteur.\n- Refus : ne forcez jamais. Accès refusé selon les consignes du site, ou appel à la police.\n"
               "- Crime ou délit flagrant puni de prison : vous pouvez retenir l'auteur et appeler aussitôt la police (article 73).\n"
               "Aux urgences, un refus ne prive personne de soins : prévenez l'équipe soignante.\nSource : code de la sécurité intérieure, article L613-2 (relu le 27/12/2026)",
    "contester": "Délais pour contester une amende en France :\n- Amende forfaitaire : 45 jours après l'envoi de l'avis.\n- Amende majorée : 30 jours après son envoi ; 3 mois si c'est une infraction routière et que l'avis est venu en recommandé.\n"
                 "- Ne payez pas avant : payer vaut reconnaissance. Une consignation est demandée dans certains cas (radar, par exemple).\nEn ligne : https://www.antai.gouv.fr",
    "eau": "Eau dans le réservoir de votre moto :\n1. Ne démarrez pas, ne mettez pas le contact.\n2. Dehors, moteur froid, sans flamme ni cigarette, gants et bidon homologué.\n"
           "3. Siphonnez tout avec une pompe manuelle (jamais à la bouche). L'eau reste au fond : aspirez au point le plus bas.\n4. Séchez, remettez de l'essence fraîche. Un additif absorbeur d'eau suffit seulement pour quelques gouttes.\n"
           "5. Le moteur tousse encore : réservoir, pompe et injecteur à nettoyer en atelier.\nL'essence usagée va en déchetterie, jamais à l'égout. Vérifiez le joint du bouchon : cause fréquente.",
    "graisse": "Estimation de la masse grasse, adulte (formule de Deurenberg) :\n- IMC = poids en kg ÷ taille en m, deux fois.\n- Homme : 1,2 × IMC + 0,23 × âge − 16,2.\n- Femme : 1,2 × IMC + 0,23 × âge − 5,4.\n"
               "Le résultat est en %. Il est trop élevé chez les sportifs musclés : pour un lutteur, préférez la pince à plis ou une balance à impédance, toujours dans les mêmes conditions.",
    "drone": "Drone de moins de 250 g, loisir, en France :\n- Avec caméra : enregistrement gratuit obligatoire sur AlphaTango, numéro d'exploitant collé sur le drone (750 € d'amende sinon).\n"
             "- Formation : pas obligatoire, conseillée. Âge : 14 ans, ou accompagné.\n- 120 m de haut au plus, moins près des aérodromes. Toujours à vue. Jamais la nuit.\n"
             "- Pas au-dessus de l'espace public en ville, ni d'un rassemblement.\n- Vérifiez la carte Géoportail avant chaque vol, et ne filmez personne sans accord.\n"
             "Source : https://www.service-public.gouv.fr/particuliers/vosdroits/F35675",
    "sommeil": "Après une nuit de travail :\n- Fin de poste et trajet : le moins de lumière possible.\n- Couchez-vous en rentrant : noir total, silence, téléphone coupé.\n"
               "- Café : trois tasses au plus, en début de poste ; rien dans les 6 heures avant le coucher.\n- Sieste au travail, si c'est permis : moins de 20 minutes. Sieste longue, 1 h 30 : plutôt en repos.\n"
               "- Lumière forte avant ou au début du poste.\n- Trois repas réguliers, collation légère la nuit.\nSomnolent au volant : ne conduisez pas. Si le sommeil reste mauvais, parlez-en au médecin du travail.\n"
               "Source : https://www.inrs.fr/risques/travail-horaires-atypiques/demarche-de-prevention.html",
    "revenus": "Coach sportif en micro-entreprise, en France :\n- Urssaf : déclarez vos recettes chaque mois ou chaque trimestre sur autoentrepreneur.urssaf.fr, même à 0 €.\n"
               "- Impôts : une fois par an, au printemps, déclaration 2042 et son annexe 2042-C-PRO, même avec le versement libératoire.\n"
               "- Coaching payé : carte professionnelle d'éducateur sportif obligatoire (declaration-educateur.sports.gouv.fr), à renouveler tous les 5 ans.\n"
               "Pour une activité en Suisse, les règles sont différentes : dites-le-moi.\nSource : https://www.impots.gouv.fr/professionnel/questions/je-suis-micro-entrepreneur-dois-je-deposer-une-declaration-de-resultats-la\nSource : https://www.sports.gouv.fr/educateurs-sportifs",
    "negocier": "Négocier en Suisse :\n- Parlez en brut annuel, 13e salaire compris, jamais en net.\n- Avant : relevez le salaire usuel du poste avec Salarium (Office fédéral de la statistique, gratuit). Fixez votre demande et votre minimum.\n"
                "- Pendant : une fourchette appuyée sur des chiffres et vos résultats, puis laissez parler.\n- Regardez aussi : majorations de nuit, 2e pilier, vacances, horaires.\n- Demandez l'offre écrite avant d'accepter.\n"
                "Donnez-moi un brut mensuel et le canton : je calcule le net.\nSource : https://www.orientation.ch/fr/negocier-son-salaire",
    "assurance": "Seule obligatoire pour une moto : la responsabilité civile, « au tiers ». Elle paie les dégâts faits aux autres, pas vos blessures ni votre moto ; la garantie du conducteur est facultative, mais importante à moto.\n"
                 "Depuis avril 2024 : plus de vignette ni de carte verte pour un véhicule immatriculé, la police consulte un fichier. Une moto qui ne roule pas doit rester assurée.\nSource : https://www.economie.gouv.fr/actualites/assurance-automobile-suppression-carte-verte-avril-2024",
    "cartegrise": "Carte grise à votre nom, voiture d'occasion, sur ants.gouv.fr :\n- Ancienne carte grise barrée, datée, signée par le vendeur.\n- Certificat de cession signé par les deux.\n- Contrôle technique de moins de 6 mois.\n"
                  "- Pièce d'identité, justificatif de domicile de moins de 6 mois, permis, assurance.\n"
                  "Code de cession perdu ou expiré (15 jours) : demande possible sans lui, avec le numéro de formule et la date de l'ancienne carte grise. Le vendeur doit avoir déclaré la vente.\n"
                  "Délai normal : un mois ; après, amende possible.\nSource : https://www.plus.transformation.gouv.fr/experiences/4035077_perte-du-code-de-cession-dun-vehicule-ants",
    "preavis": "Hôpital public, préavis de démission :\n- Contractuel (CDD ou CDI) : 8 jours avant 6 mois d'ancienneté, 1 mois de 6 mois à 2 ans, 2 mois à partir de 2 ans.\n"
               "- Titulaire : pas de préavis fixe ; l'hôpital a 1 mois pour répondre et fixe la date de départ. Une fois acceptée, la démission est irrévocable.\n"
               "Envoyez une lettre recommandée avec avis de réception. Démission : en général pas de chômage. Employé par une société de sécurité privée ? Ce sont les règles du privé : regardez votre contrat.\n"
               "Source : https://www.justice.fr/fiche/demission-fonctionnaire-agent-contractuel",
    "bruit": "Le bruit gênant est interdit de jour comme de nuit : répété, intense ou durable, il suffit. Dormir le jour ne vous retire aucun droit.\n1. Parlez-lui : beaucoup ignorent qu'on travaille de nuit.\n"
             "2. Courrier simple, puis recommandé. Notez dates et heures, gardez des témoignages.\n3. Syndic ou bailleur, si c'est un immeuble. Mairie pour les arrêtés locaux.\n"
             "4. Pendant le bruit : police ou gendarmerie, qui peuvent mettre une amende.\n5. Conciliateur de justice, gratuit, à passer avant le tribunal.\nSource : https://www.service-public.gouv.fr/particuliers/vosdroits/F612",
    "batterie": "Batterie de moto en hiver :\n- Le mieux : un chargeur de maintien pour moto, laissé branché, dans un endroit sec et aéré. Jamais un chargeur de voiture : trop puissant.\n"
                "- Intensité : un dixième de la capacité, soit environ 1 A pour 8 à 10 Ah.\n- Démontage : borne moins d'abord, puis plus. Au remontage : plus d'abord, puis moins.\n"
                "- Batterie sans entretien : ne l'ouvrez pas, aucun niveau à faire. Batterie au lithium : chargeur compatible lithium seulement. Le type est écrit dessus.",
    "tiktok": "Compte Entreprise TikTok :\n1. Créez un compte normal, ou ouvrez le vôtre.\n2. Profil, menu en haut à droite, « Paramètres et confidentialité ».\n3. « Compte » (ou « Gérer le compte »), puis « Passer en compte Entreprise ».\n4. Choisissez la catégorie.\n"
              "Attention : un compte Entreprise n'a que la musique commerciale, pas les sons à la mode. Pour percer avec des vidéos, restez d'abord en compte personnel ; changez quand vous vendez.\n"
              "Source : https://ads.tiktok.com/business/fr/solutions/business-account",
    "dos": "Mal de dos après le travail :\n- Restez mobile : marchez un peu, l'alitement complet aggrave souvent.\n- Chaleur 15 à 20 minutes sur la zone.\n- Pour dormir : sur le côté, coussin entre les genoux. Évitez le ventre.\n"
           "- Pas de charge lourde ni de lutte tant que ça tire.\n- En poste : changez souvent de position, posez un pied sur un support si vous restez debout.\n"
           "Urgence, appelez le 15 : jambe faible ou engourdie, engourdissement entre les cuisses, difficulté à uriner, fièvre avec malaise, choc violent.\n"
           "Médecin si ça dure plus de quelques jours ou revient. Douleur apparue sur un geste précis au travail : prévenez l'employeur sous 24 h, ça peut être un accident du travail.\nSource : https://www.sante.fr/mal-de-dos-lombalgie",
    "capacites": "Voici ce que je fais, monsieur :\n- Mails, agenda, rappels, tâches, briefing.\n- Recherche avec sources, météo, trains, carburants, cinéma, télé, actualité, appartements et emplois en Suisse.\n"
                 "- Documents Word, Excel, PDF, lettres, pages web, images, vidéos, objets 3D.\n- Vos fichiers, vos photos, votre manuscrit.\n- Le PC : applications, volume, réglages, rangement.\n- Budget, dépenses, habitudes, projets.\n"
                 "- Traduction en direct, premiers secours, calculs.\nJe demande votre accord avant toute action sensible. Je ne vois pas les horaires d'avion, et je peux me tromper : les sources sont là pour vérifier.",
    "securite_ge": "Agent de sécurité privée à Genève, et en Suisse romande (Fribourg, Vaud, Valais, Neuchâtel, Genève, Jura) :\n"
                   "- Autorisation obligatoire, demandée par l'employeur, pas par vous. L'agent reçoit une carte de légitimation de la police cantonale.\n"
                   "- Nationalité : suisse, Union européenne ou AELE. Sinon : permis d'établissement, ou permis de séjour depuis deux ans au moins.\n- Antécédents et comportement sans reproche, exercice des droits civils.\n"
                   "- L'examen de législation vise les responsables d'entreprise et chefs de succursale.\nEn plus : le permis de travail (L, B ou G). La carte professionnelle française et le SSIAP ne remplacent pas cette autorisation, mais aident au recrutement. "
                   "Demandez un extrait de casier judiciaire récent dès maintenant.\nSource : https://silgeneve.ch/legis/data/rsg_I2_14.htm",
    "permis_oubli": "Permis oublié lors d'un contrôle :\n- Amende de 11 €, due même si vous le montrez ensuite.\n- L'agent peut vous donner 5 jours pour le présenter dans un commissariat ou une gendarmerie. Sinon : 135 € en plus.\n- Aucun point retiré.\n"
                    "Solution : enregistrez-le dans l'application France Identité, même valeur que la carte en France. Pas de batterie, pas de permis : même amende. À l'étranger, gardez la carte.\n"
                    "Source : https://selectra.info/telecom/actualites/marche/permis-conduire-smartphone-telephone-decharge",
    "ssiap": "SSIAP 1 : agent de sécurité incendie, 67 heures de formation au moins. SSIAP 2 : chef d'équipe, 70 heures au moins ; il dirige les agents et gère le poste de sécurité. "
             "Pour passer le SSIAP 2 : avoir le SSIAP 1, 1 607 heures d'activité comme agent sur les 24 derniers mois, un secourisme à jour et un certificat médical. "
             "Recyclage tous les 3 ans dans les deux cas.\nSource : https://www.val-doise.gouv.fr/contenu/telechargement/22755/143763/file/Arrete_du_2_mai_2005_consolide.pdf"}
RELU.update(perso.get("relu", {}))      # réponses propres à la personne et à ses véhicules, gardées sur son PC


# Gestes de premiers secours, relus le 26/12/2026 (mémento PSC1, fiches brûlures 2021-2024). L'IA conseillait 5 minutes d'eau sur une brûlure et le massage « après la PLS ».
SOS = {
    "cardiaque": "Douleur qui serre la poitrine, plus de quelques minutes : traitez-la comme un infarctus.\n1. Appelez le 15 tout de suite. À l'hôpital : un soignant, en courant, avec brancard et défibrillateur.\n2. Il parle : asseyez-le ou allongez-le comme il respire le mieux. Plus un pas, même pour aller aux urgences. Col et ceinture desserrés.\n"
                 "3. Notez l'heure du début, ses médicaments, ses allergies. Rien à boire ni à manger. Aucun médicament sans avis du 15.\n4. Ne le quittez pas : l'arrêt peut survenir d'un coup.\n5. Il ne répond plus et ne respire pas normalement : massage cardiaque immédiat, 100 à 120 par minute, et défibrillateur dès qu'il arrive.\n"
                 "6. Un collègue écarte les curieux, tient l'ascenseur et guide l'équipe.\nDites « massage cardiaque » : j'ouvre le métronome.",
    "doigt": "Doigt coincé, écrasé ou coupé :\n1. Libérez le doigt en ouvrant la porte, sans tirer. Impossible : 18 ou 15, ne forcez pas.\n2. Retirez les bagues tout de suite, avant que ça gonfle.\n3. Ça saigne : appuyez fort avec un linge propre, main levée, sans relâcher.\n"
             "4. Écrasé sans plaie : eau froide ou glace dans un linge, 10 à 15 minutes. Jamais la glace sur la peau.\n5. Un morceau est coupé : appelez le 15. Enveloppez-le dans une compresse ou un linge propre, dans un sac fermé, et posez ce sac sur de la glace. Jamais de contact direct avec la glace ou l'eau. Donnez-le aux secours.\n"
             "6. Aux urgences si : doigt déformé, plaie profonde, os visible, ongle arraché, bout blanc ou insensible, il ne peut plus le plier. Pour un petit enfant, faites-le voir même au moindre doute.\n7. À jeun jusqu'à l'avis du médecin : une anesthésie est possible.\nDéjà à l'hôpital : infirmière d'accueil tout de suite, main levée, gants pour vous.",
    "overdose": "Overdose, ou soupçon : il ne répond plus, respire mal ou ronfle, lèvres bleues, pupilles très petites ou très grandes.\n1. À l'hôpital : criez à l'aide, un soignant tout de suite. Ailleurs : 15 ou 112, haut-parleur. N'attendez pas de voir s'il se réveille.\n"
                "2. Parlez-lui fort, serrez-lui les mains. Regardez sa poitrine dix secondes : respire-t-il ?\n3. Il ne respire pas, ou seulement quelques inspirations bruyantes et espacées : massage cardiaque immédiat, défibrillateur.\n"
                "4. Il respire sans répondre : sur le côté, bouche vers le sol. Surveillez la respiration sans le quitter.\n5. Naloxone à portée et opiacés possibles (héroïne, morphine, fentanyl, méthadone) : le spray nasal peut être donné par un témoin. Il peut replonger ensuite : les secours restent nécessaires.\n"
                "6. Conscient : assis ou sur le côté, au calme, jamais seul. Ne le faites pas vomir, ni café ni douche froide.\n7. Gardez boîtes, sachets, heure de prise pour les soignants, avec des gants. Attention aux aiguilles.",
    "chaleur": "Coup de chaleur, le plus souvent pendant un effort : il délire, titube, ne répond plus bien, peau brûlante. C'est une urgence vitale.\n1. Arrêtez l'effort, à l'ombre. Appelez le 15 ou le 112 tout de suite : n'attendez pas de voir si ça passe.\n"
               "2. Refroidissez en même temps, sans attendre les secours : retirez les vêtements en trop, arrosez longuement d'eau froide tout le corps, tête et nuque comprises, et ventilez.\n3. Bain d'eau froide : le plus efficace, seulement si vous êtes plusieurs à le tenir et qu'il est conscient. Jamais seul, tête hors de l'eau.\n"
               "4. Glace dans un linge : cou, aisselles, aine.\n5. À boire par petites gorgées seulement s'il est bien conscient.\n6. Il perd connaissance et respire : sur le côté, continuez à l'arroser. Il ne respire plus : massage cardiaque.\n"
               "Simple coup de chaud, tête claire, crampes ou vertige : ombre, eau, repos. Pas d'amélioration en quelques minutes, ou il devient confus : 15.",
    "allergie": "Allergie grave : gonflement du visage ou de la gorge, mal à respirer, malaise, plaques avec vomissements.\n1. Il a un stylo d'adrénaline : utilisez-le tout de suite, à l'extérieur de la cuisse, même à travers le vêtement.\n2. Appelez le 15 ou le 112 et dites « choc anaphylactique ». Pas de stylo : appelez d'abord.\n"
                "3. Allongez-le, jambes surélevées. Il respire mal : laissez-le assis. Il vomit ou perd connaissance mais respire : sur le côté.\n4. Ne le faites ni lever ni marcher, même s'il va mieux. Écartez la cause si possible.\n"
                "5. Il ne respire plus : massage cardiaque et défibrillateur.\nÀ l'hôpital : faites venir un médecin ou un infirmier en même temps. Même soulagé, il doit être vu : les signes peuvent revenir.",
    "malaise": "Il parle ? Allongez-le ou asseyez-le comme il se sent mieux, desserrez ses vêtements, demandez ce qu'il ressent. Douleur dans la poitrine, bouche déformée, faiblesse d'un côté, mal à respirer, sueurs ou pâleur : appelez le 15.\n"
               "Il ne répond pas ? Basculez doucement la tête en arrière et regardez s'il respire, 10 secondes au plus.\n- Il respire : sur le côté, appelez le 15, surveillez sa respiration.\n"
               "- Il ne respire pas, ou mal : appelez le 15, massage cardiaque tout de suite, 100 à 120 appuis par minute, défibrillateur.",
    "arret": "Il ne répond pas et ne respire pas normalement :\n1. Appelez le 15 (haut-parleur), faites chercher un défibrillateur.\n2. Mains au milieu de la poitrine, bras tendus : appuyez fort, 100 à 120 fois par minute, en laissant remonter.\n"
             "3. Formé : 30 appuis, 2 insufflations. Sinon, massage sans arrêt.\n4. Allumez le défibrillateur, suivez sa voix. Continuez jusqu'aux secours.",
    "brulure": "Refroidissez tout de suite : eau tempérée du robinet (15 à 25 °C), 10 minutes au moins, 20 si possible. Retirez bijoux et vêtements, sauf s'ils collent.\n"
               "Appelez le 15 si elle est étendue, noire ou blanche, avec de grosses cloques, au visage, aux mains, près d'une articulation, électrique ou chimique, ou chez un enfant.\n"
               "Pas de glace, pas de beurre, ne percez pas les cloques. Couvrez d'un pansement propre.",
    "etouffement": "Il tousse ou parle ? Ne tapez pas : faites-le tousser, appelez le 15.\nIl ne peut plus parler, tousser ni respirer ?\n1. Penché en avant, jusqu'à 5 claques fortes entre les omoplates.\n"
                   "2. Sinon, jusqu'à 5 poussées au creux de l'estomac, vers vous et vers le haut. Femme enceinte ou personne très corpulente : au milieu de la poitrine.\n3. Alternez. Faites appeler le 15.\nS'il perd connaissance : 15 et massage cardiaque. "
                   "Bébé de moins d'un an : jamais au ventre, claques dans le dos puis appuis à deux doigts sur la poitrine.",
    "commotion": "Commotion : arrêt du sport tout de suite, même sans perte de connaissance.\n- Signes : mal de tête, vertiges, nausées, vision floue, confusion, trou de mémoire, gêne à la lumière ou au bruit. Ils peuvent apparaître jusqu'à 48 heures après.\n"
                 "- Appelez le 15 : perte de connaissance, vomissements répétés, mal de tête qui empire, somnolence anormale, confusion, convulsions, faiblesse d'un membre, forte douleur au cou.\n"
                 "- Pendant 48 heures : repos, jamais seul, ni alcool, ni conduite, ni sport.\n- Reprise par étapes, après avis médical. Un second choc avant guérison peut être mortel.",
    "saignement": "1. Appuyez fort sur la plaie, sans relâcher, avec un tissu propre ; main protégée si possible.\n2. Allongez la personne, appelez le 15.\n3. Pansement serré pour garder la pression.\n"
                  "Ça coule encore, sur un bras ou une jambe : garrot au-dessus de la plaie, notez l'heure, ne le desserrez plus. Ne retirez jamais un objet planté."}


def moto_meteo(prevision):
    """Avis pour rouler à moto, calculé sur la prévision."""
    t = [int(x) for x in re.findall(r"entre (-?\d+) et (-?\d+)", prevision)[0]] if re.search(r"entre -?\d+ et -?\d+", prevision) else [int(x) for x in re.findall(r"(-?\d+)\s?°", prevision)]
    p = re.search(r"(\d+) % de risque", prevision)
    if not t:
        return ""
    b, pl = min(t), int(p.group(1)) if p else 0
    if b <= 3:
        return "Déconseillé, surtout tôt le matin et le soir : risque de verglas."
    if re.search(r"orage|neige|verglas|temp[êe]te", prevision, re.I):
        return "Déconseillé."
    if pl >= 60:
        return "Plutôt non : pluie probable, route glissante."
    if pl >= 30 or re.search(r"pluie|averse|bruine|brouillard", re.sub(r"\d+ % de risque de pluie", "", prevision), re.I):
        return "Possible, avec un équipement de pluie : route glissante par moments."
    return "Oui, bonnes conditions." if max(t) >= 12 else "Oui, mais couvrez-vous bien : il fera froid."


def dimanche(ville):
    import urllib.parse
    return ("Règle en France le dimanche : les commerces alimentaires peuvent ouvrir jusqu'à 13 h ; les autres sont en général fermés, sauf certains secteurs ou dimanches autorisés par le maire (12 par an au plus, souvent en décembre). "
            "Je n'ai pas vérifié les horaires de chaque magasin, monsieur : regardez le vôtre ici. https://www.google.com/maps/search/" + urllib.parse.quote_plus(f"magasins ouverts dimanche {ville}")
            + "\nSource : https://www.justice.fr/fiche/ouverture-commerce-dimanche-reglementation")


def lettre_demission():
    """26/12 : l'IA avait inventé « Paris », une date de départ et « deux semaines prévues par mon contrat »."""
    import datetime, docmaker, proactive
    M = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
    j = datetime.date.today()
    poste = perso.get("poste", "")
    poste = ("d'" if poste[:1].lower() in "aeiouéh" else "de ") + poste if poste else "de [poste]"
    try:
        ville = proactive.CITY or "[ville]"
    except Exception:
        ville = "[ville]"
    r = docmaker.create_document("Lettre de démission", f"""{perso.COMPLET}
[adresse]
[téléphone]

[Nom de l'établissement]
À l'attention de la direction des ressources humaines
[adresse de l'établissement]

{ville}, le {'1er' if j.day == 1 else j.day} {M[j.month - 1]} {j.year}

Objet : démission
Lettre recommandée avec avis de réception

Madame, Monsieur,

Je vous informe de ma décision de démissionner de mon poste {poste}, que j'occupe depuis [date d'embauche].

Mon préavis étant de [durée du préavis], je quitterai mes fonctions le [date de départ].

Je vous remercie de me confirmer cette date et de me remettre, à mon départ, mon certificat de travail, mon solde de tout compte et l'attestation destinée à France Travail.

Je vous prie d'agréer, Madame, Monsieur, mes salutations distinguées.

[signature]
{perso.COMPLET}""", "docx")
    if "créé" not in r:
        return r
    return ("C'est fait, monsieur : « Lettre de démission.docx », dans « Fichiers de Jarvis ». À compléter : adresses, date d'embauche, préavis, date de départ. "
            "Contractuel de l'hôpital public : 8 jours, 1 mois ou 2 mois de préavis selon l'ancienneté. Ne l'envoyez qu'une fois votre nouveau contrat signé.")


def premiers_secours(k):
    return SOS[k] + "\nEn Suisse : 144. Ces gestes ne remplacent pas les consignes du 15."


def manteau(prevision):
    """Conseil calculé sur les températures annoncées, pas deviné (« manteau léger » conseillé pour 1 à 7° le 26/12)."""
    t = [int(x) for x in re.findall(r"(-?\d+)\s?°", prevision)] + [int(x) for x in re.findall(r"entre (-?\d+) et", prevision)]
    if not t:
        return ""
    b = min(t)
    c = "Manteau chaud, gants et bonnet" if b <= 3 else "Manteau" if b <= 10 else "Veste" if b <= 16 else "Rien de chaud, un haut léger suffit"
    p = re.search(r"(\d+) % de risque", prevision)
    if int(p.group(1)) >= 40 if p else re.search(r"averses?|bruine|orage|(?<!de )pluie (?!attendue)", prevision):
        c += ", et un parapluie"
    return c + "."


def heure_change(an=0):
    """Dernier dimanche de mars et d'octobre (règle européenne)."""
    t = datetime.date.today()
    d = lambda a, m: (lambda x: x - datetime.timedelta(days=(x.weekday() + 1) % 7))(datetime.date(a, m, 31))
    f = lambda x: f"dimanche {x.day} {MOIS[x.month - 1]} {x.year}"
    e, h = "on avance d'une heure (2 h devient 3 h)", "on recule d'une heure (3 h devient 2 h)"
    if an:
        return f"En {an} : {f(d(an, 3))}, {e} ; {f(d(an, 10))}, {h}."
    x, quoi = next((x, q) for a in (t.year, t.year + 1) for x, q in ((d(a, 3), e), (d(a, 10), h)) if x >= t)
    return f"Prochain changement d'heure : {f(x)}, {quoi}, monsieur."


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


def quel_jour(j, mois, an=""):
    from toolbox import plain
    noms = [plain(x) for x in MOIS]
    t = datetime.date.today()
    try:
        d = datetime.date(int(an or t.year), noms.index(mois) + 1, int(j))
        if d < t and not an:
            d = d.replace(year=t.year + 1)
    except ValueError:
        return None
    return f"Le {'1er' if d.day == 1 else d.day} {MOIS[d.month - 1]} {d.year} {'tombe' if d >= t else 'tombait'} un {JOURS[d.weekday()]}, monsieur."


# ---------- Unités ----------
UNITES = {"miles": ("miles", "km", 1.609344), "milles": ("miles", "km", 1.609344), "kilometres": ("km", "miles", 1 / 1.609344), "km": ("km", "miles", 1 / 1.609344),
          "pouces": ("pouces", "cm", 2.54), "pieds": ("pieds", "m", 0.3048), "cm": ("cm", "pouces", 1 / 2.54), "centimetres": ("cm", "pouces", 1 / 2.54),
          "livres": ("livres", "kg", 0.45359237), "lbs": ("livres", "kg", 0.45359237), "kg": ("kg", "livres", 1 / 0.45359237), "kilos": ("kg", "livres", 1 / 0.45359237),
          "psi": ("psi", "bar", 0.0689476), "bar": ("bar", "psi", 14.5038), "bars": ("bar", "psi", 14.5038), "mph": ("mph", "km/h", 1.609344)}
VERS = {"kilometres": "km", "centimetres": "cm", "metres": "m", "kilos": "kg", "kilogrammes": "kg", "lbs": "livres", "bars": "bar", "milles": "miles"}


def convertir(n, de, vers=""):
    """None si la paire demandée n'est pas dans la table : l'IA calculera."""
    a = UNITES.get(de)
    if not a or (vers and VERS.get(vers, vers) != a[1]):
        return None
    x = float(n.replace(" ", "").replace(",", "."))
    f = lambda v: f"{v:,.2f}".replace(",", " ").replace(".", ",").removesuffix(",00")
    return f"{f(x)} {a[0]} font {f(x * a[2])} {a[1]}, monsieur."


# ---------- Numéros d'urgence ----------
# Relus le 25/12/2026 : service-public.gouv.fr, HAS (centres antipoison), Tox Info Suisse. Jamais de mémoire par une IA : elle avait donné un faux numéro antipoison.
ANTIPOISON = perso.get("antipoison", "Appelez le 15, 24 h/24 : il vous met en relation avec le centre antipoison de votre région. Numéros directs : https://centres-antipoison.net")
SECOURS = [(r"anti-?poison|intoxication|empoisonn", ANTIPOISON),
           (r"samu social", "Samu social : le 115."), (r"samu|urgences? medicale|ambulance", "Samu : le 15."), (r"pompier", "Pompiers : le 18."), (r"police|gendarmerie", "Police ou gendarmerie : le 17."),
           (r"violences?|femmes? battue", "Violences conjugales : le 3919. Danger immédiat : le 17, ou le 114 par SMS."), (r"enfance|enfants? en danger", "Enfance en danger : le 119."),
           (r"suicid", "Prévention du suicide : le 3114, 24 h/24. Danger immédiat : le 15."), (r"sourd|par sms", "Urgence par SMS : le 114.")]
SUISSE = [(r"anti-?poison|intoxication|empoisonn", "En Suisse, Tox Info : le 145, 24 h/24. Danger immédiat : le 144."), (r"samu|ambulance|medicale", "En Suisse, ambulance : le 144."), (r"pompier", "En Suisse, pompiers : le 118."),
          (r"police|gendarmerie", "En Suisse, police : le 117."), (r".", "En Suisse : ambulance 144, police 117, pompiers 118, intoxication 145, urgence européenne 112.")]


def secours(texte):
    from toolbox import plain
    t = plain(texte)
    ch = re.search(r"\b(?:suisse|geneve|lausanne|vaud|valais|sion)\b", t)
    for rx, r in SUISSE if ch else SECOURS:
        if re.search(rx, t):
            return r
    return "Urgences : Samu 15, police 17, pompiers 18, numéro européen 112, par SMS 114. " + ANTIPOISON


# ---------- Micro-entreprise ----------
MICRO = (("vente", "vente de marchandises", 12.3, 1.0), ("service", "prestations de services commerciales ou artisanales", 21.2, 1.7), ("liberal", "activité libérale", 25.6, 2.2))


def charges_micro(ca, activite=""):
    """Taux 2026 : entreprendre.service-public.gouv.fr (F37398), relus le 25/12/2026."""
    from toolbox import plain
    t = plain(activite)
    k = "vente" if re.search(r"vente|vendu|revente|marchandise|boutique|etsy", t) else "liberal" if re.search(r"liberal|coach|conseil|formation|cours", t) else "service" if re.search(r"service|prestation|artisan", t) else ""
    f = lambda v: f"{v:,.2f}".replace(",", " ").replace(".", ",").removesuffix(",00")
    ls = [f"- {nom} : {f(ca * x / 100)} € ({str(x).replace('.', ',')} %)" for c, nom, x, _ in MICRO if not k or c == k]
    vieux = " Ces taux datent de 2026 : à vérifier sur autoentrepreneur.urssaf.fr." if datetime.date.today().year > 2026 else ""
    return (f"Cotisations sociales pour {f(ca)} € encaissés, taux 2026 :\n" + "\n".join(ls) + "\nS'y ajoutent une petite contribution à la formation et l'impôt sur le revenu. "
            "Un fichier ou un ebook vendu en ligne peut relever d'une autre catégorie que la vente de marchandises : à confirmer avec l'Urssaf." + vieux)


# ---------- Salaire suisse ----------
def salaire_suisse(brut: float, age: int = 26, canton: str = ""):
    """Taux 2026 : OFAS (AVS/AI/APG 5,3 %, chômage 1,1 % jusqu'à 148 200 CHF/an), LPP minimum légal (déduction de coordination 26 460 CHF)."""
    from toolbox import plain
    b = float(brut)
    if b > 20000:
        b /= 12
    an = b * 12
    taux = 0 if age < 25 else 7 if age < 35 else 10 if age < 45 else 15 if age < 55 else 18
    coord = max(3780, min(an, 90720) - 26460) if an >= 22680 else 0
    l = [("AVS/AI/APG 5,3 %", b * .053), ("chômage 1,1 %", min(b, 12350) * .011), ("accidents non professionnels, environ 1,5 %", min(b, 12350) * .015), (f"2e pilier, minimum légal à {age} ans", coord * taux / 200 / 12)]
    net = b - sum(x for _, x in l)
    f = lambda v: f"{v:,.0f}".replace(",", " ")
    c = plain(canton)
    imp = ("Frontalier travaillant à Genève : impôt à la source en plus." if "geneve" in c else
           "Frontalier dans ce canton : impôt payé en France, pas à la source, si le statut fiscal est rempli." if re.search(r"vaud|valais|neuchatel|jura|berne|lausanne|sion|montreux|vevey|nyon|martigny", c) else
           "Impôt en plus : à la source ou en France, selon le canton.")
    return (f"{f(b)} CHF brut par mois font environ {f(net)} CHF net avant impôt et assurance maladie, monsieur. Retenues : " + ", ".join(f"{n} : {f(v)}" for n, v in l if v) +
            f". {imp} Avec un permis B, en habitant sur place : impôt à la source. L'assurance maladie se paie à part. Le 2e pilier et l'assurance accidents varient selon l'employeur.")


S = {"type": "string"}
SPECS = [("fuel_prices", "Prix des carburants autour d'une ville française (données officielles du jour) : sp98, e10, sp95, gazole, e85, gpl.", {"type": "object", "properties": {"carburant_voulu": S, "ville": S}}),
         ("numero_urgence", "Numéros de secours vérifiés (Samu, police, pompiers, antipoison, violences…), France ou Suisse. Toujours l'utiliser, ne jamais donner un tel numéro de mémoire.", {"type": "object", "properties": {"texte": S}, "required": ["texte"]}),
         ("salaire_suisse", "Salaire net suisse à partir du brut mensuel en francs (taux 2026).", {"type": "object", "properties": {"brut": {"type": "number"}, "age": {"type": "integer"}, "canton": S}, "required": ["brut"]}),
         ("cinema_today", "Films et horaires du jour dans les cinémas de sa ville. soir=true : à partir de 18 h.", {"type": "object", "properties": {"soir": {"type": "boolean"}}})]
FUNCS = {"salaire_suisse": salaire_suisse, "fuel_prices": fuel_prices, "numero_urgence": secours, "cinema_today": cinema_today}
DANGEROUS = set()


def placement(capital, taux, ans, mois=0.0):
    """Intérêts composés, une fois par an ; versements mensuels facultatifs."""
    fr = lambda x: f"{x:,.0f}".replace(",", " ")
    n = round(ans * 12)
    if capital and not mois:
        total = capital * (1 + taux / 100) ** ans
    else:
        m = (1 + taux / 100) ** (1 / 12) - 1
        total = capital * (1 + m) ** n + (mois * ((1 + m) ** n - 1) / m if m else mois * n)
    verse = capital + mois * n
    t = f"{taux:g}".replace(".", ",")
    a = f"{ans:g}".replace(".", ",") + (" an" if ans < 2 else " ans")
    quoi = " et ".join(([f"{fr(capital)} €"] if capital else []) + ([f"{fr(mois)} € par mois"] if mois else []))
    return (f"{quoi} à {t} % pendant {a} : {fr(total - verse)} € d'intérêts, monsieur. Vous auriez {fr(total)} € au total, pour {fr(verse)} € versés.\n"
            f"Intérêts gardés et replacés chaque année, avant impôts et frais. Hors livrets exonérés, comptez environ 30 % d'impôts sur les intérêts.")
