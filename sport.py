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


LIGUES = (("Ligue 1", "fra.1"), ("Coupe de France", "fra.coupe_de_france"), ("Ligue des champions", "uefa.champions"), ("Ligue Europa", "uefa.europa"), ("Premier League", "eng.1"),
          ("Liga", "esp.1"), ("Serie A", "ita.1"), ("Bundesliga", "ger.1"), ("Super League suisse", "sui.1"), ("Ligue 2", "fra.2"))


def matchs_du_jour(jour: str = "aujourd'hui"):
    """Matchs de football du jour ou du lendemain, grands championnats."""
    from concurrent.futures import ThreadPoolExecutor
    j = datetime.date.today() + datetime.timedelta(days=1 if "demain" in (jour or "") else 0)
    soir = "soir" in (jour or "")

    def lire(x):
        try:
            return x[0], _get(f"{BASE}/soccer/{x[1]}/scoreboard", dates=f"{j:%Y%m%d}").get("events", [])
        except Exception:
            return x[0], None
    with ThreadPoolExecutor(5) as ex:
        res = list(ex.map(lire, LIGUES))
    if all(e is None for _, e in res):
        return "Matchs du jour indisponibles pour l'instant."
    out = []
    for nom, evs in res:
        ls = []
        for e in evs or []:
            c = e["competitions"][0]
            if c["status"]["type"].get("name") in PAS_JOUE:
                continue
            d = datetime.datetime.fromisoformat(e["date"].replace("Z", "+00:00")).astimezone()
            if d.date() != j or soir and d.hour < 17:
                continue
            dom, ext = sorted(c["competitors"], key=lambda k: k["homeAway"] != "home")
            etat = c["status"]["type"].get("state")
            sc = "" if etat == "pre" else f" : {dom.get('score', '?')}-{ext.get('score', '?')}" + (" (en cours)" if etat == "in" else " (terminé)")
            ls.append((d, f"{d:%H:%M} {dom['team']['displayName']} – {ext['team']['displayName']}{sc}"))
        if ls:
            out.append(f"{nom} :\n" + "\n".join("- " + x for _, x in sorted(ls)[:10]))
    quand = "demain" if "demain" in (jour or "") else "ce soir" if soir else "aujourd'hui"
    manque = [n for n, e in res if e is None]
    fin = f"\nNon vérifié : {', '.join(manque)}." if manque else ""
    if not out:
        return f"Aucun match {quand} dans les grands championnats européens, monsieur.{fin}"
    return f"Matchs de foot {quand} :\n" + "\n".join(out[:6]) + fin


S = {"type": "string"}
SPECS = [("team_matches", "Derniers résultats et prochains matchs d'une équipe de football (clubs, sélections) ou de NBA. quoi = dernier | prochain | tout.",
          {"type": "object", "properties": {"equipe": S, "quoi": S}, "required": ["equipe"]})]
SPECS.append(("matchs_du_jour", "Matchs de football d'aujourd'hui, ce soir ou demain, toutes équipes des grands championnats.", {"type": "object", "properties": {"jour": S}, "required": []}))
FUNCS = {"team_matches": team_matches, "matchs_du_jour": matchs_du_jour}
DANGEROUS = set()
