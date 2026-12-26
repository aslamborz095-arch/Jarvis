"""Itinéraires et lieux, gratuits et sans clé (OpenStreetMap).

route_plan : distance, durée, grandes étapes entre deux adresses (voiture, moto, vélo, à pied), lien Google Maps / Waze à ouvrir.
place_search : lieux autour d'une adresse (station-service, garage moto, pharmacie, restaurant…) avec distance.
"""
import math, re, urllib.parse

UA = {"User-Agent": "Jarvis-assistant-personnel/1.0"}
PROFILE = {"voiture": "driving", "moto": "driving", "velo": "cycling", "vélo": "cycling", "pied": "foot", "marche": "foot"}
OSRM = {"driving": "https://router.project-osrm.org/route/v1/driving/",
        "cycling": "https://routing.openstreetmap.de/routed-bike/route/v1/driving/",
        "foot": "https://routing.openstreetmap.de/routed-foot/route/v1/driving/"}


def _geo(q):
    import httpx
    r = httpx.get("https://nominatim.openstreetmap.org/search", params={"q": q, "format": "json", "limit": 1, "countrycodes": "fr,ch,be,de,es,it"},
                  headers=UA, timeout=15).json()
    if not r:
        r = httpx.get("https://nominatim.openstreetmap.org/search", params={"q": q, "format": "json", "limit": 1}, headers=UA, timeout=15).json()
    if not r:
        raise ValueError(f"adresse introuvable : {q}")
    return float(r[0]["lat"]), float(r[0]["lon"]), r[0]["display_name"].split(",")[0]


def _dur(s):
    h, m = int(s // 3600), int(s % 3600 // 60)
    return f"{h} h {m:02d}" if h else f"{m} min"


def route_plan(origin: str, destination: str, mode: str = "voiture", avoid_highways: bool = False):
    import httpx
    if (origin or "").strip().lower() in ("", "france", "ici", "chez moi", "ma position", "domicile", "maison", "actuelle", "position actuelle"):      # 26/12 : trajet calculé depuis le centre de la France
        import proactive
        origin = proactive.CITY
    try:
        a, b = _geo(origin), _geo(destination)
    except Exception as e:
        return f"Itinéraire impossible : {e}"
    prof = PROFILE.get((mode or "voiture").lower(), "driving")
    url = OSRM[prof] + f"{a[1]},{a[0]};{b[1]},{b[0]}"
    params = {"overview": "false", "steps": "true", "alternatives": "false"}
    if avoid_highways and prof == "driving":
        params["exclude"] = "motorway"
    try:
        r = httpx.get(url, params=params, headers=UA, timeout=20).json()
        if "routes" not in r and params.pop("exclude", None):   # serveur sans option « sans autoroute »
            r = httpx.get(url, params=params, headers=UA, timeout=20).json()
        rt = r["routes"][0]
    except Exception as e:
        return f"Calcul d'itinéraire indisponible ({type(e).__name__})."
    roads = []
    for leg in rt["legs"]:
        for st in leg["steps"]:
            n = st.get("ref") or st.get("name")
            if n and st["distance"] > 3000 and n not in roads:
                roads.append(n)
    tm = {"driving": "driving", "cycling": "bicycling", "foot": "walking"}[prof]
    g = "https://www.google.com/maps/dir/?api=1&" + urllib.parse.urlencode({"origin": origin, "destination": destination, "travelmode": tm})
    w = f"https://waze.com/ul?ll={b[0]},{b[1]}&navigate=yes"
    note = " (sans autoroute)" if params.get("exclude") else " (ATTENTION : autoroutes possibles, le serveur ne sait pas les éviter ; active l'option dans Waze)" \
        if avoid_highways and prof == "driving" else ""
    return (f"{a[2]} → {b[2]} en {mode}{note} : {rt['distance'] / 1000:.0f} km, environ {_dur(rt['duration'])} (hors trafic).\n"
            f"Par : {', '.join(roads[:8]) or 'routes locales'}.\nGoogle Maps : {g}\nWaze : {w}")


def place_search(what: str, near: str, radius_km: float = 5):
    import httpx
    if re.search(r"pharmac.*garde", what or "", re.I):       # aucune carte ne connaît les tours de garde
        return ("Pharmacie de garde : appelez le 3237 (24 h/24, appel payant) ou regardez https://www.3237.fr. "
                "Urgence médicale : le 15.")
    try:
        lat, lon, label = _geo(near)
    except Exception as e:
        return f"Recherche impossible : {e}"
    d = radius_km / 111
    r = httpx.get("https://nominatim.openstreetmap.org/search", headers=UA, timeout=15,
                  params={"q": what, "format": "json", "limit": 12, "bounded": 1,
                          "viewbox": f"{lon - d * 1.5},{lat + d},{lon + d * 1.5},{lat - d}"}).json()
    if not r:
        return f"Aucun « {what} » trouvé à moins de {radius_km} km de {label}."
    out = []
    for x in r:
        dist = 6371 * 2 * math.asin(math.sqrt(math.sin(math.radians(float(x["lat"]) - lat) / 2) ** 2 + math.cos(math.radians(lat))
                                              * math.cos(math.radians(float(x["lat"]))) * math.sin(math.radians(float(x["lon"]) - lon) / 2) ** 2))
        out.append((dist, x["display_name"][:110]))
    return f"Autour de {label} :\n" + "\n".join(f"- {n} ({d:.1f} km)" for d, n in sorted(out)[:8])


S = {"type": "string"}
SPECS = [
    ("route_plan", "Itinéraire entre deux adresses : distance, durée, routes principales, liens Google Maps et Waze. "
     "mode = voiture | moto | velo | pied ; avoid_highways = sans autoroute (balade moto).",
     {"type": "object", "properties": {"origin": S, "destination": S, "mode": S, "avoid_highways": {"type": "boolean"}},
      "required": ["origin", "destination"]}),
    ("place_search", "Trouve des lieux autour d'une adresse (station-service, garage, pharmacie, restaurant, salle de sport…) avec la distance.",
     {"type": "object", "properties": {"what": S, "near": S, "radius_km": {"type": "number"}}, "required": ["what", "near"]}),
]
FUNCS = {"route_plan": route_plan, "place_search": place_search}
DANGEROUS = set()
