"""Horaires de train (SNCF, CFF… horaires publics) par Transitous : gratuit, sans clé. Ni prix ni places : SNCF Connect."""
import datetime, re

API = "https://api.transitous.org/api"
UA = {"User-Agent": "Jarvis-assistant-personnel/1.0 (github.com/aslamborz095-arch/Jarvis)"}
RAIL = {"HIGHSPEED_RAIL", "LONG_DISTANCE", "REGIONAL_RAIL", "REGIONAL_FAST_RAIL", "NIGHT_RAIL", "RAIL"}
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOMENT = {"matin": (5, 12), "midi": (11, 14), "apres-midi": (12, 18), "apres midi": (12, 18), "soir": (17, 24)}


def _get(path, **p):
    import httpx
    r = httpx.get(API + path, params=p, headers=UA, timeout=25)
    r.raise_for_status()
    return r.json()


def _gare(ville):
    """Gare principale de la ville (les correspondances en métro sont trouvées par le serveur)."""
    from toolbox import plain
    v = plain(ville).replace("-", " ").strip()
    ok = [x for x in _get("/v1/geocode", text=ville, language="fr", type="STOP")
          if x.get("country") in ("FR", "CH", "BE", "DE", "ES", "IT", "LU", "GB", "NL") and RAIL & set(x.get("modes") or [])
          and plain(x["name"]).replace("-", " ").startswith(v)]
    if ok:
        g = max(ok, key=lambda x: x.get("importance") or 0)
        return f"{g['lat']},{g['lon']}", g["name"]
    import routes
    la, lo, nom = routes._geo(ville)
    return f"{la},{lo}", nom


def fenetre(quand, now=None):
    """« demain matin », « samedi après 14h » → (début, fin) ; None si pas compris."""
    import proactive
    from toolbox import plain
    now = now or datetime.datetime.now()
    q = plain(quand)
    h = re.search(r"(\d{1,2}) ?h(?:eures?)? ?(\d{2})?", q)
    j = re.sub(r"\d{1,2} ?h(?:eures?)? ?(?:\d{2})?|\b(?:apres[- ]midi|matin|midi|soir|vers|a partir de|a|des|ce|cet|cette)\b", " ", q)
    if h:
        j = re.sub(r"\bapres\b(?! demain)", " ", j)
    days = proactive._jours(" ".join(j.split()))
    if not days:
        return None
    d = datetime.datetime.combine(now.date() + datetime.timedelta(days=days[0]), datetime.time())
    a, b = next((v for k, v in MOMENT.items() if re.search(rf"\b{k}\b", q)), (0, 24) if not days[0] else (5, 24))
    deb, fin = d + datetime.timedelta(hours=a), d + datetime.timedelta(hours=b)
    if h and int(h.group(1)) < 24:
        deb, fin = d.replace(hour=int(h.group(1)), minute=min(59, int(h.group(2) or 0))), d + datetime.timedelta(days=1)
    return max(deb, now) if deb.date() == now.date() else deb, fin


def _joli(ville, gare):
    """« Geneve » dit sans accent → « Genève » si la gare porte ce nom."""
    from toolbox import plain
    n = len(ville)
    return gare[:n] if plain(gare[:n]) == plain(ville) and gare[:n] != gare[:n].upper() else ville


def _t(s):
    return datetime.datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone()


def train_search(depart: str, arrivee: str, quand: str = ""):
    r = _cherche_trains(depart, arrivee, quand)
    if r.startswith("Aucun train") and (quand or "").strip():      # créneau déjà passé ou trop étroit choisi par l'IA : les 24 h à venir
        s = _cherche_trains(depart, arrivee, "")
        if not s.startswith(("Aucun", "Horaires de train indisponibles")):
            return f"Rien pour « {quand.strip()} ». Prochains trains :\n{s}"
    return r


def _cherche_trains(depart, arrivee, quand=""):
    from toolbox import plain
    libre = not (quand or "").strip() or bool(re.search(r"prochain|maintenant|tout de suite|n'importe|des que", plain(quand)))
    f = fenetre("" if libre else quand)
    if not f:                       # 25/12 : l'IA avait inventé un train après « Jour non compris »
        if re.search(r"\d|lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche|semaine|mois", plain(quand)):
            return "Jour non compris : aujourd'hui, demain matin, samedi après 14h, AAAA-MM-JJ (14 jours au plus)."
        libre, f = True, fenetre("")
    deb, fin = f
    if libre:
        fin = deb + datetime.timedelta(hours=24)      # le soir, le prochain train est souvent demain matin
    fini = "Prix et places : https://www.sncf-connect.com"
    try:
        (a, na), (b, nb) = _gare(depart), _gare(arrivee)
        its = _get("/v5/plan", fromPlace=a, toPlace=b, time=deb.astimezone().isoformat(timespec="seconds"), numItineraries=6, transitModes="RAIL").get("itineraries") or []
    except Exception as e:
        return f"Horaires de train indisponibles pour l'instant ({type(e).__name__}). {fini}"
    lignes, vus, durees = [], set(), []
    for i in its:
        legs = [l for l in i["legs"] if l["mode"] in RAIL]
        if not legs or any(l.get("cancelled") for l in legs):
            continue
        d, z = _t(legs[0]["startTime"]), _t(legs[-1]["endTime"])
        if d.replace(tzinfo=None) >= fin or (d, z) in vus:
            continue
        vus.add((d, z))
        mn = int((z - d).total_seconds() // 60)
        ch = len(legs) - 1
        jour = f"{JOURS[d.weekday()]} " if d.date() != deb.date() else ""
        durees.append((mn, ch))
        lignes.append((d, f"- {jour}{d:%H:%M} {legs[0]['from']['name']} → {z:%H:%M} {legs[-1]['to']['name']}, {mn // 60} h {mn % 60:02d}, "
                       + ("direct" if not ch else f"{ch} changement{'s' if ch > 1 else ''} ({', '.join(l['to']['name'] for l in legs[:-1])})")
                       + f", {' puis '.join(str(l.get('displayName') or 'train') for l in legs)}"))
    if not lignes:
        return f"Aucun train trouvé {na} → {nb} sur ce créneau. {fini}"
    mn, ch = min(durees)
    vite = f"Le plus rapide : {mn // 60} h {mn % 60:02d}, " + ("direct" if not ch else f"{ch} changement{'s' if ch > 1 else ''}") + ("." if any(not c for _, c in durees) else ", aucun train direct.") + "\n"
    return (vite + f"Trains {_joli(depart, na)} → {_joli(arrivee, nb)}, {JOURS[deb.weekday()]} {deb:%d/%m} :\n" + "\n".join(x for _, x in sorted(lignes)[:6])
            + f"\nHoraires prévus, sans les retards. {fini}")


S = {"type": "string"}
SPECS = [("train_search", "Horaires de train entre deux villes (France, Suisse, voisins). quand = jour et moment dits par l'utilisateur, avec ses mots.",
          {"type": "object", "properties": {"depart": S, "arrivee": S, "quand": S}, "required": ["depart", "arrivee"]})]
FUNCS = {"train_search": train_search}
DANGEROUS = set()
