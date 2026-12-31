"""Jarvis proactif : briefing du jour et rappels à heure fixe."""
import json, os, re, time, threading, pathlib, datetime, unicodedata
import perso

import httpx

BASE = pathlib.Path(__file__).parent
REM = BASE / "data" / "reminders.json"
LAT, LON, CITY = float(perso.get("lat", 48.8566)), float(perso.get("lon", 2.3522)), perso.VILLE or "Paris"
try:   # autre ville : JARVIS_VILLE=48.86,2.35,Paris dans .env
    _v = os.getenv("JARVIS_VILLE", "").split(",")
    LAT, LON, CITY = float(_v[0]), float(_v[1]), _v[2].strip()
except (ValueError, IndexError):
    pass
WMO = {0: "ciel dégagé", 1: "plutôt dégagé", 2: "partiellement nuageux", 3: "couvert", 45: "brouillard", 48: "brouillard givrant",
       51: "bruine", 53: "bruine", 55: "forte bruine", 61: "pluie faible", 63: "pluie", 65: "forte pluie", 71: "neige faible",
       73: "neige", 75: "forte neige", 80: "averses", 81: "averses", 82: "fortes averses", 95: "orage", 96: "orage avec grêle"}


_WEB = httpx.Client(timeout=10)      # connexion réutilisée


def _rafales(x, seuil=60):
    """Rafales fortes seulement : « , rafales jusqu'à 95 km/h »."""
    try:
        return f", rafales jusqu'à {round(x / 5) * 5} km/h" if x and x >= seuil else ""
    except TypeError:
        return ""


def weather():
    try:
        d = _WEB.get("https://api.open-meteo.com/v1/forecast", timeout=10, params={
            "latitude": LAT, "longitude": LON, "current": "temperature_2m,weather_code",
            "daily": "temperature_2m_min,temperature_2m_max,precipitation_probability_max,wind_gusts_10m_max", "timezone": "Europe/Paris", "forecast_days": 1}).json()
        c, dl = d["current"], d["daily"]
        return (f"{CITY} : {round(c['temperature_2m'])} °C, {WMO.get(c['weather_code'], 'temps variable')}, "
                f"entre {round(dl['temperature_2m_min'][0])} et {round(dl['temperature_2m_max'][0])} °C, "
                f"{dl['precipitation_probability_max'][0]} % de risque de pluie" + _rafales((dl.get("wind_gusts_10m_max") or [0])[0]))
    except Exception:
        return ""


JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


def _jours(quand):
    """« demain », « samedi », « week-end », « semaine » → numéros de jours à partir d'aujourd'hui ; [] si pas compris."""
    q = unicodedata.normalize("NFKD", quand or "").encode("ascii", "ignore").decode().lower().replace("-", " ").strip()
    w = datetime.date.today().weekday()
    d = _date_dite(q)
    if d:
        n = (d - datetime.date.today()).days
        return [n] if 0 <= n <= 14 else []
    if q in ("", "aujourd'hui", "ce jour", "maintenant"):
        return [0]
    if "apres demain" in q:
        return [2]
    if "demain" in q:
        return [1]
    if "week" in q:
        return [0] if w == 6 else [d for d in (5 - w, 6 - w) if d >= 0]
    if "semaine" in q or "prochains jours" in q:
        return list(range(7))
    for i, j in enumerate(JOURS):
        if j in q:
            return [(i - w) % 7 or 7]
    return []


def _date_dite(q):
    """« 31 decembre », « 31/12 », « 2026 12 31 », « nouvel an », « reveillon » → date à venir, sinon None."""
    import re
    t = datetime.date.today()
    MO = "janvier fevrier mars avril mai juin juillet aout septembre octobre novembre decembre".split()
    try:
        m = re.search(r"\b(20\d\d) (\d{1,2}) (\d{1,2})\b", q)
        if m:
            return datetime.date(*map(int, m.groups()))
        m = re.search(r"\b(\d{1,2})(?:er)? (" + "|".join(MO) + r")\b(?: (20\d\d))?", q)
        if m:
            j, mo, a = int(m.group(1)), MO.index(m.group(2)) + 1, m.group(3)
        elif re.search(r"\b\d{1,2}/\d{1,2}\b", q):
            m = re.search(r"\b(\d{1,2})/(\d{1,2})(?:/(20\d\d))?\b", q)
            j, mo, a = int(m.group(1)), int(m.group(2)), m.group(3)
        elif re.search(r"reveillon du nouvel an|saint sylvestre", q):
            j, mo, a = 31, 12, None
        elif re.search(r"nouvel an|jour de l'an", q):
            j, mo, a = 1, 1, None
        else:
            return None
        d = datetime.date(int(a or t.year), mo, j)
        return d if a or d >= t else datetime.date(t.year + 1, mo, j)
    except ValueError:
        return None


def sun(quand="", ville=""):
    """Lever et coucher du soleil (Open-Meteo)."""
    days = _jours(quand)
    if not days:
        return ""
    lat, lon, nom = LAT, LON, CITY
    try:
        if ville and ville.strip().lower() != CITY.lower():
            r = _WEB.get("https://geocoding-api.open-meteo.com/v1/search", timeout=10, params={"name": ville.strip(), "count": 1, "language": "fr"}).json().get("results")
            if not r:
                return f"Ville introuvable : {ville}."
            lat, lon, nom = r[0]["latitude"], r[0]["longitude"], r[0]["name"]
        d = _WEB.get("https://api.open-meteo.com/v1/forecast", timeout=10, params={"latitude": lat, "longitude": lon, "timezone": "auto",
                                                                                 "forecast_days": days[0] + 1, "daily": "sunrise,sunset"}).json()["daily"]
        j = datetime.date.fromisoformat(d["time"][days[0]])
        return f"{nom}, {JOURS[j.weekday()]} {j:%d/%m} : lever du soleil à {d['sunrise'][days[0]][11:16]}, coucher à {d['sunset'][days[0]][11:16]}."
    except Exception as e:
        return f"Horaires du soleil indisponibles ({type(e).__name__})."


MOMENTS = (("nuit", 22, 30), ("matin", 6, 12), ("apres midi", 12, 18), ("soir", 18, 24))


def _moment(quand, ville):
    """« ce soir », « demain matin », « cette nuit » : prévisions heure par heure. None si ce n'est pas un moment de la journée."""
    q = unicodedata.normalize("NFKD", quand or "").encode("ascii", "ignore").decode().lower().replace("-", " ").strip()
    mo = next((m for m in MOMENTS if re.search(rf"\b{m[0]}\b", q.replace("apres demain", "")))   , None)
    if not mo:
        return None
    reste = re.sub(r"\b(?:ce|cet|cette|nuit|matin|midi|soir|dans la|en)\b|apres(?! demain)", " ", q).strip()
    days = _jours(reste)
    if len(days) != 1:
        return None
    lat, lon, nom = LAT, LON, CITY
    if ville and ville.strip().lower() != CITY.lower():
        r = _WEB.get("https://geocoding-api.open-meteo.com/v1/search", timeout=10, params={"name": ville.strip(), "count": 1, "language": "fr"}).json().get("results")
        if not r:
            return f"Ville introuvable : {ville}."
        lat, lon, nom = r[0]["latitude"], r[0]["longitude"], r[0]["name"]
    d = _WEB.get("https://api.open-meteo.com/v1/forecast", timeout=10, params={"latitude": lat, "longitude": lon, "timezone": "auto", "forecast_days": days[0] + 2,
                                                                             "hourly": "temperature_2m,precipitation_probability,weather_code,wind_gusts_10m"})
    d.raise_for_status()
    h, base = d.json()["hourly"], days[0] * 24
    a, b = base + mo[1], base + mo[2]
    if days[0] == 0:
        a = max(a, datetime.datetime.now().hour)
    if a >= b:
        return f"C'est déjà passé, monsieur : {q}."
    t, p, c = (h[k][a:b] for k in ("temperature_2m", "precipitation_probability", "weather_code"))
    pm = max((x for x in p if x is not None), default=0)
    pire = max(c)
    pluie = [a % 24 + i for i, x in enumerate(p) if (x or 0) >= 50]
    dit = "pluie probable" if pm >= 60 else "pluie possible" if pm >= 30 else "pas de pluie attendue"
    ciel = WMO.get(pire if pire < 51 or pm >= 30 else 3, "temps variable")
    return (f"{nom}, {quand.strip()} : {dit} ({pm} % de risque" + (f", surtout vers {pluie[0] % 24} h" if pluie and len(pluie) < len(p) else "") + f"), {ciel}, entre {round(min(t))} et {round(max(t))} °C" + _rafales(max((x or 0 for x in h.get("wind_gusts_10m", [0])[a:b]), default=0)))


def weather_hour(heure: int, quand: str = "", ville: str = ""):
    """« à minuit ce soir », « à 18 h demain » : le temps à cette heure-là. '' si le jour n'est pas compris."""
    q = unicodedata.normalize("NFKD", quand or "").encode("ascii", "ignore").decode().lower().replace("-", " ").strip()
    soir = bool(re.search(r"\b(?:soir|nuit)\b", q))
    days = _jours(re.sub(r"\b(?:ce|cet|cette|nuit|matin|midi|soir)\b|apres(?! demain)", " ", q).strip())
    if len(days) != 1 or not 0 <= heure <= 24:
        return ""
    now = datetime.datetime.now()
    i = days[0] * 24 + heure % 24
    if heure in (0, 24) or soir and heure < 6 or i < now.hour:      # minuit : celui qui vient, donc le jour d'après
        i += 24
    if i >= 14 * 24:
        return ""
    lat, lon, nom = LAT, LON, CITY
    try:
        if ville and ville.strip().lower() != CITY.lower():
            r = _WEB.get("https://geocoding-api.open-meteo.com/v1/search", timeout=10, params={"name": ville.strip(), "count": 1, "language": "fr"}).json().get("results")
            if not r:
                return f"Ville introuvable : {ville}."
            lat, lon, nom = r[0]["latitude"], r[0]["longitude"], r[0]["name"]
        d = _WEB.get("https://api.open-meteo.com/v1/forecast", timeout=10, params={"latitude": lat, "longitude": lon, "timezone": "auto", "forecast_days": i // 24 + 1,
                                                                                 "hourly": "temperature_2m,apparent_temperature,precipitation_probability,weather_code,wind_speed_10m,wind_gusts_10m"})
        d.raise_for_status()
        h = {k: v[i] for k, v in d.json()["hourly"].items()}
    except Exception as e:
        return f"Service météo injoignable ({type(e).__name__})."
    j = now.date() + datetime.timedelta(days=i // 24)
    p, c, t, a = h["precipitation_probability"] or 0, h["weather_code"], round(h["temperature_2m"]), round(h["apparent_temperature"])
    dit = "minuit" if i % 24 == 0 else "midi" if i % 24 == 12 else f"{i % 24} h"
    lequel = "la nuit de " + JOURS[(j - datetime.timedelta(days=1)).weekday()] + " à " + JOURS[j.weekday()] if i % 24 == 0 else JOURS[j.weekday()]
    return (f"{nom}, à {dit}, {lequel} : {t} °C" + (f", ressenti {a}" if abs(a - t) > 1 else "") + f", {WMO.get(c if c < 51 or p >= 30 else 3, 'temps variable')}, {p} % de risque de pluie, vent {round(h['wind_speed_10m'])} km/h{_rafales(h.get('wind_gusts_10m'))}.")


def weather_forecast(quand: str = "", ville: str = ""):
    """Prévisions Open-Meteo (sans clé), jusqu'à 14 jours, n'importe quelle ville."""
    try:
        r = _moment(quand, ville)
        if r:
            return r
    except Exception as e:
        return f"Service météo injoignable ({type(e).__name__})."
    days = _jours(quand)
    if not days:
        d = _date_dite(unicodedata.normalize("NFKD", quand or "").encode("ascii", "ignore").decode().lower().replace("-", " "))
        if d:
            return f"Pas encore de prévision pour le {d:%d/%m/%Y}, monsieur : 14 jours au plus."
        return "Jour non compris : aujourd'hui, demain, samedi, week-end, semaine ou AAAA-MM-JJ (14 jours au plus)."
    lat, lon, nom = LAT, LON, CITY
    try:
        if ville and ville.strip().lower() != CITY.lower():
            g = _WEB.get("https://geocoding-api.open-meteo.com/v1/search", timeout=10, params={"name": ville.strip(), "count": 1, "language": "fr"})
            g.raise_for_status()
            r = g.json().get("results")
            if not r:
                return f"Ville introuvable : {ville}."
            lat, lon, nom = r[0]["latitude"], r[0]["longitude"], r[0]["name"]
        d = _WEB.get("https://api.open-meteo.com/v1/forecast", timeout=10, params={
            "latitude": lat, "longitude": lon, "timezone": "auto", "forecast_days": max(days) + 1,
            "daily": "weather_code,temperature_2m_min,temperature_2m_max,precipitation_probability_max,wind_gusts_10m_max"})
        d.raise_for_status()
        dl = d.json()["daily"]
        out = []
        for i in days:
            j = datetime.date.fromisoformat(dl["time"][i])
            p = dl["precipitation_probability_max"][i]
            out.append(f"{JOURS[j.weekday()]} {j.day:02d}/{j.month:02d} : {WMO.get(dl['weather_code'][i], 'temps variable')}, "
                       f"entre {round(dl['temperature_2m_min'][i])} et {round(dl['temperature_2m_max'][i])} °C"
                       + (f", {p} % de risque de pluie" if p is not None and not (dl["weather_code"][i] >= 51 and p < 30) else "") + _rafales((dl.get("wind_gusts_10m_max") or [0] * 20)[i]))   # « pluie, 0 % de risque » : contradictoire
        return f"{nom}, " + (out[0] if len(out) == 1 else "\n".join([out[0], *out[1:]]))
    except Exception as e:
        return f"Service météo injoignable ({type(e).__name__})."


def briefing():
    """Point du jour : météo, agenda, mails non lus, état PC/téléphone."""
    parts = []
    w = weather()
    if w:
        parts.append("Météo — " + w)
    try:
        import google_apps
        if google_apps.TOKEN.exists():
            cal = google_apps.calendar_list(1)
            parts.append("Agenda — " + ("rien de prévu" if cal.startswith("Aucun") else cal.replace("\n", " ; ")))
            parts.append("Mails — " + google_apps.unread_summary("hier"))      # vrai total et objets, sans identifiants techniques
    except Exception:
        pass
    try:
        import tools, phone
        s = json.loads(tools.system_status())
        parts.append(f"PC — processeur {s['cpu_pct']} %, mémoire {s['ram_pct']} %, disque {s['disque_pct']} %")
        ps = phone.status_cached()      # téléphone absent : la recherche ADB coûtait ~8 s au briefing
        if ps.get("connected"):
            parts.append(f"Téléphone — batterie {ps.get('battery')} %")
    except Exception:
        pass
    for r in pending():
        parts.append(f"Rappel prévu — {r['when'][11:16]} : {r['text']}")
    return "\n".join(parts) or "Rien à signaler."


def spoken_briefing():
    """Version courte et parlée, rédigée par l'IA (sinon texte brut)."""
    raw = briefing()
    try:
        import learning
        txt = learning._llm("Tu es JARVIS. Fais un briefing parlé en français, 3 à 5 phrases, ton calme et britannique, "
                            "commence par saluer monsieur selon l'heure (" + datetime.datetime.now().strftime("%H:%M") +
                            "). Seulement l'essentiel, pas de liste, pas de markdown :\n" + raw, max_tokens=2500)
        return txt.strip() or raw
    except Exception:
        return raw


# ---------- rappels ----------
def _load():
    try:
        return json.loads(REM.read_text(encoding="utf-8"))
    except Exception:
        return []


def _save(r):
    REM.parent.mkdir(exist_ok=True)
    REM.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")


def pending():
    return [r for r in _load() if not r.get("done")]


def parse_when(w, now=None):
    """Heure de rappel tolérante : ISO, « +30m », « +1h30 », « +2j », « 15:00 », « 15h », « demain 9h », « 10/12 15:00 »,
    « 12-10 15:00 » (jour-mois), « 12-10-10 15:00 » (année courte). Une heure déjà passée aujourd'hui = demain."""
    import re
    now = now or datetime.datetime.now()
    w = (w or "").strip().lower().replace("à", " ").replace("  ", " ")
    m = re.fullmatch(r"\+\s*(\d+)\s*(j|d|h|m|min)?\s*(\d+)?\s*(m|min)?", w)
    if m:
        n, u, extra = int(m.group(1)), m.group(2) or "m", int(m.group(3) or 0)
        return now + {"j": datetime.timedelta(days=n), "d": datetime.timedelta(days=n), "h": datetime.timedelta(hours=n, minutes=extra)}.get(u, datetime.timedelta(minutes=n))
    try:
        return datetime.datetime.fromisoformat(w.replace(" ", "T", 1) if re.match(r"\d{4}-\d\d-\d\d \d", w) else w)
    except ValueError:
        pass
    day = now.date()
    if "apres-demain" in w or "après-demain" in w:
        day += datetime.timedelta(days=2)
    elif "demain" in w:
        day += datetime.timedelta(days=1)
    d = re.search(r"(\d{1,4})[/.-](\d{1,2})(?:[/.-](\d{2,4}))?", w)
    if d:
        a, b, c = d.groups()
        if len(a) == 4:                                 # 2026-12-10
            y, mo, dd = int(a), int(b), int(c or 1)
        else:                                           # jour/mois[/année] ; l'ordre est déduit plus bas si besoin
            dd, mo, y = int(a), int(b), int(c) if c else now.year
            y += 2000 if y < 100 else 0
        cands = []
        for yy, mm_, d_ in ((y, mo, dd), (y, dd, mo), (now.year, mo, dd), (now.year, dd, mo), (now.year + 1, mo, dd), (now.year + 1, dd, mo)):
            try:
                cands.append(datetime.date(yy, mm_, d_))
            except ValueError:
                pass
        # date telle qu'écrite si elle est à venir, sinon la plus proche à venir (le modèle mélange parfois jour/mois/année)
        fut = [x for x in cands if x >= now.date()]
        day = cands[0] if cands and cands[0] >= now.date() else (min(fut) if fut else day)
        w = w[:d.start()] + " " + w[d.end():]
    t = re.search(r"(\d{1,2})\s*(?:h|:)\s*(\d{2})?", w)
    if not t and not d:
        raise ValueError(f"heure non comprise : « {w} » (exemples : 15:00, demain 9h, +30m, 2026-12-20T18:00)")
    hh, mm = (int(t.group(1)), int(t.group(2) or 0)) if t else (9, 0)
    dt = datetime.datetime.combine(day, datetime.time(hh % 24, mm % 60))
    if dt <= now and not d and "demain" not in w:
        dt += datetime.timedelta(days=1)
    return dt


def remind(text: str, when: str):
    """when : AAAA-MM-JJTHH:MM (heure de Paris), « +30m », « 15:00 », « demain 9h »…"""
    try:
        dt = parse_when(when)
    except ValueError as e:
        return f"Erreur : {e}"
    r = _load(); r.append({"text": text, "when": dt.isoformat(timespec="minutes"), "done": False, "cree": datetime.datetime.now().isoformat(timespec="seconds")}); _save(r)
    return f"Rappel enregistré pour {dt:%d/%m à %H:%M} : {text}"


def reminders_list():
    p = pending()
    return "\n".join(f"{r['when'].replace('T', ' ')} — {r['text']}" for r in p) or "Aucun rappel."


def _dernier():
    """« ce rappel » : celui qu'on vient de créer ou de déplacer (30 min), ou le seul prévu."""
    r = pending()
    lim = (datetime.datetime.now() - datetime.timedelta(minutes=30)).isoformat(timespec="seconds")
    rec = sorted((x for x in r if (x.get("cree") or "") >= lim), key=lambda x: x["cree"])
    return rec[-1] if rec else r[0] if len(r) == 1 else None


def timer(secondes, texte):
    """Minuteur à la seconde près (vérifié toutes les 5 s)."""
    dt = datetime.datetime.now() + datetime.timedelta(seconds=secondes)
    r = _load(); r.append({"text": f"minuteur de {texte} terminé", "when": dt.isoformat(timespec="seconds"), "done": False, "cree": datetime.datetime.now().isoformat(timespec="seconds")}); _save(r)
    return f"Minuteur de {texte} lancé : fin à {dt:%H:%M:%S}."


def timers():
    """Minuteurs en cours : secondes restantes et durée totale, pour l'anneau autour de l'orbe."""
    now, L = datetime.datetime.now(), []
    for x in _load():
        if not x.get("done") and x["text"].startswith("minuteur de "):
            try:
                f, d = datetime.datetime.fromisoformat(x["when"]), datetime.datetime.fromisoformat(x["cree"])
            except (KeyError, ValueError):
                continue
            if f > now:
                L.append({"nom": x["text"][12:].removesuffix(" terminé"), "reste": round((f - now).total_seconds(), 1), "total": max(1, round((f - d).total_seconds()))})
    r = (datetime.datetime(now.year + 1, 1, 1) - now).total_seconds()
    if r < 600 and not L:      # les dix dernières minutes de l'année, sans sonnerie
        L.append({"nom": "nouvel an", "reste": round(r, 1), "total": 600})
    return sorted(L, key=lambda x: x["reste"])


def timer_stop():
    r = _load(); g = [x for x in r if not x.get("done") and x["text"].startswith("minuteur de ")]
    _save([x for x in r if x not in g])
    return "Aucun minuteur en cours." if not g else "Minuteur annulé." if len(g) == 1 else f"{len(g)} minuteurs annulés."


def reminder_move(when: str, match: str = ""):
    """Change l'heure ou le jour d'un rappel prévu ; une heure seule garde le jour, un jour seul garde l'heure."""
    import re
    import toolbox
    JO = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
    m = toolbox.plain(match or "").strip()
    c = [x for x in pending() if m and (m in toolbox.plain(x["text"]) or m in x["when"].replace("T", " "))]
    vise = _dernier() if not m else c[0] if len(c) == 1 else None
    if not vise:
        return "Je n'ai rien déplacé. Précisez lequel : " + reminders_list()
    old, w = datetime.datetime.fromisoformat(vise["when"]), toolbox.plain(when or "").strip()
    now = datetime.datetime.now()
    d = re.fullmatch(r"(?:(?:de |d'|\+ ?|moins )(?=\d+ ?[a-z])|(?=\d+ ?(?:min|j|sem)))(\d+) ?(min(?:utes?)?|h(?:eures?)?|j(?:ours?)?|semaines?)", w)
    h = re.search(r"(\d{1,2}) ?(?:h(?:eures?)?|:) ?(\d{2})?", w)
    jr = next((i for i, x in enumerate(JO) if re.search(rf"\b{x}\b", w)), None)
    try:
        if d:
            n = int(d.group(1)) * (-1 if w.startswith("moins") else 1); dt = old + datetime.timedelta(**{{"m": "minutes", "h": "hours", "j": "days", "s": "weeks"}[d.group(2)[0]]: n})
        elif jr is not None or "demain" in w:
            j = now.date() + datetime.timedelta(days=((jr - now.weekday()) % 7 or 7) if jr is not None else 2 if "apres" in w else 1)
            dt = datetime.datetime.combine(j, datetime.time(int(h.group(1)) % 24, int(h.group(2) or 0)) if h else old.time())
        elif h and re.fullmatch(r"(?:a |vers )?" + re.escape(h.group(0)).replace("\\ ", " ") + r"(?:eures?)?", w):
            dt = old.replace(hour=int(h.group(1)) % 24, minute=int(h.group(2) or 0))
        else:
            dt = parse_when(when)
    except (ValueError, KeyError) as e:
        return f"Je n'ai rien déplacé : {e}"
    if dt <= now:
        return f"Je n'ai rien déplacé : le {dt:%d/%m à %H:%M} est déjà passé."
    r = _load()
    for x in r:
        if not x.get("done") and x["text"] == vise["text"] and x["when"] == vise["when"]:
            x["when"], x["cree"] = dt.isoformat(timespec="minutes"), now.isoformat(timespec="seconds")
            break
    _save(r)
    return f"Rappel déplacé : « {vise['text']} », {JO[dt.weekday()]} {dt:%d/%m à %H:%M}."


def reminder_remove(match: str = "", text: str = "", all: bool = False):
    """Supprime les rappels à venir dont le texte ou l'heure contient `match` (all=true : tous)."""
    m = (match or text or "").strip().lower()
    if all or m in ("tous", "tout", "*"):
        r = _load(); n = len([x for x in r if not x.get("done")])
        _save([x for x in r if x.get("done")])
        return f"{n} rappel(s) supprimé(s)."
    if not m:
        return "Précise le rappel à supprimer. " + reminders_list()
    r = _load()
    gone = [x for x in r if not x.get("done") and (m in x["text"].lower() or m in x["when"].replace("T", " "))]
    if not gone:
        return "Aucun rappel ne correspond. " + reminders_list()
    _save([x for x in r if x not in gone])
    return f"{len(gone)} rappel(s) supprimé(s) : " + " ; ".join(x["text"] for x in gone)


def start():
    try:
        tasks_dedupe()
    except Exception as e:
        print(f"[taches] {type(e).__name__} : {e}", flush=True)
    def loop():
        while True:
            try:
                now = datetime.datetime.now().isoformat(timespec="seconds")
                r, changed = _load(), False
                for x in r:
                    if not x.get("done") and x["when"] <= now:
                        x["done"], changed = True, True
                        import wake
                        wake.push("reminder", text=x["text"])
                        threading.Thread(target=wake.speak, args=(f"Monsieur, je vous rappelle : {x['text']}",), daemon=True).start()
                if changed:
                    _save(r)
            except Exception:
                pass
            time.sleep(5)
    threading.Thread(target=loop, daemon=True).start()


# ---------- tâches ----------
TASKS = BASE / "data" / "tasks.json"


def _tl():
    try:
        return json.loads(TASKS.read_text(encoding="utf-8"))
    except Exception:
        return []


def _cle(x):
    import toolbox
    return " ".join(re.findall(r"[a-z0-9]+", toolbox.plain(x.get("text") or ""))), x.get("due") or ""


def tasks_dedupe():
    """Retire les doublons exacts (24/12 : 56 tâches dont 48 copies, ajoutées par l'IA). Copie de secours gardée."""
    t, vues, garde = _tl(), set(), []
    for x in t:
        if x.get("done") or _cle(x) not in vues:
            garde.append(x)
            if not x.get("done"):
                vues.add(_cle(x))
    n = len(t) - len(garde)
    if n:
        (TASKS.parent / f"tasks_avant_{datetime.datetime.now():%Y%m%d_%H%M%S}.json").write_text(json.dumps(t, ensure_ascii=False, indent=1), encoding="utf-8")
        TASKS.write_text(json.dumps(garde, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"[taches] {n} doublon(s) retiré(s), copie gardée", flush=True)
    return n


def task_add(text: str, due: str = ""):
    """Ajoute une tâche (due = AAAA-MM-JJ facultatif)."""
    t = _tl()
    if any(not x["done"] and _cle(x) == _cle({"text": text, "due": due}) for x in t):
        return f"Déjà dans la liste : {text}"
    t.append({"id": int(time.time() * 1000) % 10**9, "text": text, "due": due, "done": False})
    TASKS.parent.mkdir(exist_ok=True); TASKS.write_text(json.dumps(t, ensure_ascii=False, indent=1), encoding="utf-8")
    return f"Tâche ajoutée : {text}"


def task_done(text: str):
    """Coche la tâche qui contient ce texte."""
    t = _tl()
    for x in t:
        if not x["done"] and text.lower() in x["text"].lower():
            x["done"] = True
            TASKS.write_text(json.dumps(t, ensure_ascii=False, indent=1), encoding="utf-8")
            return f"Terminé : {x['text']}"
    return "Tâche introuvable."


def task_remove(text: str):
    """Supprime une tâche (texte partiel). Plusieurs possibles : demande laquelle, rien n'est supprimé."""
    q = _cle({"text": text})[0]
    t = _tl()
    if not q:
        return "Précise la tâche à supprimer."
    ouvertes = [x for x in t if not x["done"]]
    trouve = [x for x in ouvertes if _cle(x)[0] == q] or [x for x in ouvertes if f" {q} " in f" {_cle(x)[0]} "]
    if not trouve:
        return "Tâche introuvable."
    if len({_cle(x)[0] for x in trouve}) > 1:
        return "Plusieurs tâches correspondent, laquelle ? " + " ; ".join(x["text"] for x in trouve)
    TASKS.write_text(json.dumps([x for x in t if not any(x is y for y in trouve)], ensure_ascii=False, indent=1), encoding="utf-8")
    return f"Tâche supprimée : {trouve[0]['text']}"


def tasks_list():
    return "\n".join(f"- {x['text']}" + (f" (pour le {x['due']})" if x['due'] else "") for x in _tl() if not x["done"]) or "Aucune tâche."


def dashboard():
    """Mails, agenda, tâches et rappels classés par urgence (1 = urgent, 2 = important, 3 = plus tard)."""
    raw = {"mails": "", "agenda": "", "taches": tasks_list(), "rappels": reminders_list()}
    try:
        import google_apps
        if google_apps.TOKEN.exists():
            raw["mails"] = google_apps.gmail_search("is:unread newer_than:7d", 15)
            raw["agenda"] = google_apps.calendar_list(7)
    except Exception as e:
        raw["mails"] = f"(Google indisponible : {e})"
    items = []
    try:
        import learning, re as _re
        out = learning._llm("Classe chaque élément par urgence pour " + perso.QUI + " (aujourd'hui : " + datetime.datetime.now().strftime("%A %d/%m %H:%M") +
                            "). Ignore pubs et newsletters sauf si action requise. Réponds UNIQUEMENT en JSON : "
                            '[{"type":"mail|agenda|tache|rappel","titre":"…","detail":"… (court)","urgence":1|2|3,"pourquoi":"… (5 mots)"}]\n'
                            + json.dumps(raw, ensure_ascii=False)[:9000], max_tokens=3000)
        m = _re.search(r"\[.*\]", out, _re.S)
        items = json.loads(m.group(0)) if m else []
    except Exception:
        pass
    if not items:   # pas d'IA : liste brute
        for k, v in raw.items():
            for l in (v or "").splitlines():
                if l.strip() and not l.startswith(("Aucun", "(", "TOTAL", "   ")):
                    items.append({"type": k.rstrip("s"), "titre": l.strip()[:140], "detail": "", "urgence": 2, "pourquoi": ""})
    return {"items": sorted(items, key=lambda x: x.get("urgence", 3)), "at": datetime.datetime.now().strftime("%d/%m %H:%M")}


S = {"type": "string"}
SPECS = [
    ("briefing", "Point du jour : météo, agenda, mails non lus, état PC/téléphone, rappels.", {"type": "object", "properties": {}, "required": []}),
    ("weather_forecast", "Météo et prévisions : aujourd'hui, demain, un jour, le week-end, la semaine (quand), pour n'importe quelle ville (vide = la sienne). À utiliser au lieu d'une recherche web.",
     {"type": "object", "properties": {"quand": S, "ville": S}, "required": []}),
    ("remind", "Crée un rappel parlé ponctuel (pas pour les pauses écran : pause_set). when = AAAA-MM-JJTHH:MM (heure de Paris), +30m, +2h, 15:00 ou demain 9h.",
     {"type": "object", "properties": {"text": S, "when": S}, "required": ["text", "when"]}),
    ("reminders_list", "Liste les rappels à venir.", {"type": "object", "properties": {}, "required": []}),
    ("reminder_move", "Déplace un rappel déjà prévu : nouvelle heure, nouveau jour ou décalage. match vide = le dernier rappel créé.",
     {"type": "object", "properties": {"when": {"type": "string"}, "match": {"type": "string"}}, "required": ["when"]}),
    ("reminder_remove", "Supprime un ou des rappels à venir (texte partiel ou heure « AAAA-MM-JJ HH:MM »).",
     {"type": "object", "properties": {"match": S, "all": {"type": "boolean"}}}),
    ("task_add", "Ajoute une tâche à la liste (due = AAAA-MM-JJ facultatif).", {"type": "object", "properties": {"text": S, "due": S}, "required": ["text"]}),
    ("task_remove", "Supprime une tâche de la liste, sans la compter comme faite (texte partiel).", {"type": "object", "properties": {"text": S}, "required": ["text"]}),
    ("task_done", "Coche une tâche (texte partiel).", {"type": "object", "properties": {"text": S}, "required": ["text"]}),
    ("tasks_list", "Liste les tâches en cours.", {"type": "object", "properties": {}, "required": []}),
]
FUNCS = {"briefing": briefing, "weather_forecast": weather_forecast, "remind": remind, "reminder_move": reminder_move, "reminder_remove": reminder_remove, "reminders_list": reminders_list, "task_add": task_add, "task_done": task_done, "task_remove": task_remove, "tasks_list": tasks_list}
