"""Résultats et prochains matchs d'une équipe (football, NBA), sans clé ni IA. Source : données publiques d'ESPN."""
import datetime

SEARCH = "https://site.web.api.espn.com/apis/common/v3/search"
BASE = "https://site.api.espn.com/apis/site/v2/sports"
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
NOMS = {"om": "Marseille", "ol": "Lyon", "asse": "Saint-Etienne", "losc": "Lille", "l'om": "Marseille", "l'ol": "Lyon", "barca": "Barcelona", "barcelone": "Barcelona",
        "real": "Real Madrid", "bayern": "Bayern Munich", "equipe de france": "France", "les bleus": "France", "bleus": "France", "suisse": "Switzerland", "servette": "Servette"}
PAS_JOUE = ("STATUS_POSTPONED", "STATUS_CANCELED", "STATUS_ABANDONED")


def _get(url, **p):
    import httpx
    r = httpx.get(url, params=p, timeout=12, headers={"User-Agent": "Jarvis-assistant-personnel/1.0"})
    r.raise_for_status()
    return r.json()


def _ligne(e, tid):
    c = e["competitions"][0]
    d = datetime.datetime.fromisoformat(e["date"].replace("Z", "+00:00")).astimezone()
    dom, ext = sorted(c["competitors"], key=lambda k: k["homeAway"] != "home")
    quand = f"{JOURS[d.weekday()]} {d:%d/%m}" + ("" if e.get("timeValid") is False else f" à {d:%H:%M}")
    ligue = (e.get("league") or {}).get("name") or (e.get("season") or {}).get("displayName", "")
    t = c["status"]["type"]
    n = lambda k: k["team"]["displayName"]
    if t.get("state") == "pre":
        return d, f"{n(dom)} – {n(ext)}, {quand}" + (f" ({ligue})" if ligue else "")
    s = lambda k: (k.get("score") or {}).get("displayValue", "?") if isinstance(k.get("score"), dict) else str(k.get("score", "?"))
    moi = dom if str(dom["team"]["id"]) == str(tid) else ext
    autre = ext if moi is dom else dom
    issue = "en cours" if t.get("state") == "in" else "victoire" if moi.get("winner") else "défaite" if autre.get("winner") else "match nul"
    tab = f", tirs au but {dom['shootoutScore']}-{ext['shootoutScore']}" if dom.get("shootoutScore") is not None and ext.get("shootoutScore") is not None else ""
    return d, f"{n(dom)} {s(dom)} – {s(ext)} {n(ext)}{tab}, {quand}" + (f" ({ligue})" if ligue else "") + f" : {issue}"


def team_matches(equipe: str, quoi: str = "tout"):
    from toolbox import plain
    q = plain(equipe).strip()
    q = NOMS.get(q, equipe.strip())
    try:
        it = [x for x in _get(SEARCH, query=q, limit=10, type="team").get("items", []) if x.get("sport") in ("soccer", "basketball")]
        if not it:
            return f"Équipe introuvable : {equipe}. Football et NBA seulement."
        t = next((x for x in it if plain(x["displayName"]) == plain(q)), it[0])
        ligue = "all" if t["sport"] == "soccer" else t.get("league") or "nba"
        url = f"{BASE}/{t['sport']}/{ligue}/teams/{t['id']}/schedule"
        evs = _get(url).get("events", [])
        if t["sport"] == "soccer" and quoi != "dernier":
            evs = evs + _get(url, fixture="true").get("events", [])
    except Exception as e:
        return f"Résultats sportifs indisponibles pour l'instant ({type(e).__name__})."
    evs = {e["id"]: e for e in evs if e["competitions"][0]["status"]["type"].get("name") not in PAS_JOUE}.values()
    etat = lambda e: e["competitions"][0]["status"]["type"].get("state")
    passes = sorted((_ligne(e, t["id"]) for e in evs if etat(e) in ("post", "in")), reverse=True)
    futurs = sorted(_ligne(e, t["id"]) for e in evs if etat(e) == "pre")
    if quoi == "dernier":
        return "Dernier match : " + passes[0][1] + "." if passes else f"Aucun résultat récent pour {t['displayName']}."
    if quoi == "prochain":
        return "Prochain match : " + futurs[0][1] + "." if futurs else f"Aucun match annoncé pour {t['displayName']}."
    return "\n".join([t["displayName"]] + (["Derniers :"] + ["- " + x for _, x in passes[:5]] if passes else []) + (["À venir :"] + ["- " + x for _, x in futurs[:3]] if futurs else []))


S = {"type": "string"}
SPECS = [("team_matches", "Derniers résultats et prochains matchs d'une équipe de football (clubs, sélections) ou de NBA. quoi = dernier | prochain | tout.",
          {"type": "object", "properties": {"equipe": S, "quoi": S}, "required": ["equipe"]})]
FUNCS = {"team_matches": team_matches}
DANGEROUS = set()
