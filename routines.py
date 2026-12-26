"""Routines : missions qui se relancent seules selon un horaire (« tous les jours 08:00 », « lundi,jeudi 18:30 »).

- routine_add(goal, when) / routine_list() / routine_remove(id)
- Vérifiées chaque minute ; une routine due lance mission_start(goal) (outils sûrs uniquement).
- Une exécution manquée (PC éteint) est rattrapée au démarrage si elle date de moins de 6 h.
Stockage : data/routines.json.
"""
import json, re, time, uuid, threading, pathlib, datetime, unicodedata

FILE = pathlib.Path(__file__).parent / "data" / "routines.json"
DAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
_lock = threading.Lock()


def _plain(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


def _read():
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def _write(r):
    FILE.parent.mkdir(exist_ok=True)
    FILE.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")


def parse(when):
    """→ (jours 0-6, "HH:MM") ou None. Accepte : tous les jours / chaque jour / semaine / week-end / noms de jours + heure (8h, 08:30, 18h30)."""
    w = _plain(when)
    if re.search(r"\bmidi\b", w) and not re.search(r"\d\s*(?:h|:)", w):
        w += " 12h"
    m = re.search(r"(\d{1,2})\s*(?:h|:)\s*(\d{2})?", w)
    if not m:
        return None
    hh, mm = int(m.group(1)), int(m.group(2) or 0)
    if hh > 23 or mm > 59:
        return None
    if hh < 12 and re.search(r"\bsoirs?\b|apres-midi", w):   # « tous les soirs à 8h » = 20 h
        hh += 12
    named = [i for i, d in enumerate(DAYS) if d in w]
    span = re.search(r"(?:du |de )?(" + "|".join(DAYS) + r") (?:au|a) (" + "|".join(DAYS) + ")", w)
    if span:
        a, b = DAYS.index(span.group(1)), DAYS.index(span.group(2))
        days = sorted((a + k) % 7 for k in range((b - a) % 7 + 1))
    elif named:   # avant « semaine » : « une fois par semaine, le lundi » n'est pas du lundi au vendredi
        days = named
    elif re.search(r"tous les jours|chaque jour|quotidien|daily|(?:tous les|chaque) (?:matin|midi|soir|apres-midi)", w):
        days = list(range(7))
    elif "week-end" in w or "weekend" in w:
        days = [5, 6]
    elif re.search(r"jours ouvr|en semaine", w):
        days = list(range(5))
    else:
        days = []
    return (days, f"{hh:02d}:{mm:02d}") if days else None


def bad_goal(goal):
    """But vide, phrase inventée ou simple horaire → raison, sinon « »."""
    import stt
    g = (goal or "").strip()
    if not re.search(r"[a-zà-ÿ]{4,}", g.lower()) or not stt.clean(g + "."):
        return "but absent ou incompréhensible"
    if re.fullmatch(r"(?:(?:" + "|".join(DAYS) + r"|tous les jours|et|a)[\s,;]*)+(?:\d{1,2}\s*(?:h|:)\s*\d{0,2})?", _plain(g)):
        return "le but est un horaire"
    return ""


def clean_once():
    """Nettoyage unique (23/12) : routines nées de phrases inventées ou de l'exemple « lundi,jeudi 18h30 » recopié par l'IA. Copie gardée."""
    flag = FILE.parent / "routines_v1.json"
    if flag.exists():
        return 0
    with _lock:
        r = _read()
        out = [x for x in r if bad_goal(x["goal"]) or (x["days"] == [0, 3] and x["time"] == "18:30") or re.search(r"\d{1,2}/\d{1,2}/\d{4}", x.get("when", ""))]
        keep = [x for x in r if x not in out]
        twins = {(x["time"], tuple(x["days"])) for x in out if re.search(r"\d{1,2}/\d{1,2}/\d{4}", x.get("when", ""))}   # copies d'un rendez-vous unique déjà passé
        out += [x for x in keep if (x["time"], tuple(x["days"])) in twins]
        keep = [x for x in keep if x not in out]
        flag.write_text(json.dumps({"ecartees": out}, ensure_ascii=False, indent=1), encoding="utf-8")
        if out:
            _write(keep)
    return len(out)


def routine_add(goal: str, when: str):
    why = bad_goal(goal)
    if why:
        return f"Erreur : {why}. Demande à l'utilisateur ce qu'il faut faire."
    if re.search(r"\d{1,2}/\d{1,2}(?:/\d{2,4})?|\bdemain\b", when):
        return "Erreur : date unique, pas une routine. Utilise remind."
    p = parse(when)
    if not p:
        return "Horaire non compris. Exemples : « tous les jours 8h », « lundi,jeudi 18h30 », « en semaine 07:45 »."
    rid = uuid.uuid4().hex[:5]
    with _lock:
        r = _read()
        twin = next((x for x in r if x["time"] == p[1] and x["days"] == p[0] and _plain(x["goal"]).strip(" .") == _plain(goal).strip(" .")), None)
        if twin:
            return f"Cette routine existe déjà ({twin['id']})."
        x = {"id": rid, "goal": goal.strip()[:400], "days": p[0], "time": p[1], "when": when, "last": "", "on": True}
        d = _due(x, datetime.datetime.now())   # pas de déclenchement immédiat pour une heure déjà passée aujourd'hui
        x["last"] = d.isoformat(timespec="minutes") if d else ""
        r.append(x)
        _write(r)
    jours = "tous les jours" if len(p[0]) == 7 else ", ".join(DAYS[d] for d in p[0])
    return f"Routine {rid} créée : {jours} à {p[1]} — {goal[:80]}"


def routine_list():
    r = _read()
    if not r:
        return "Aucune routine."
    return "\n".join(f"{x['id']} : {x['when']} → {x['goal'][:90]}" + ("" if x.get("on", True) else " (en pause)") for x in r)


def routine_remove(id: str):
    with _lock:
        r = _read()
        if not any(x["id"] == id for x in r):      # par ses mots : « la routine des poubelles »
            m = [w.rstrip("s") for w in re.findall(r"[a-z0-9]{4,}", _plain(id)) if w not in ("routine", "rappel", "supprime")]
            c = [x for x in r if m and all(w in _plain(x["goal"]) for w in m)]
            if len(c) == 1:
                _write([x for x in r if x is not c[0]])
                return f"Routine supprimée : {c[0]['goal']} ({c[0]['when']})."
            return "Routine introuvable." if not c else "Plusieurs routines correspondent : " + " ; ".join(x["goal"][:60] for x in c)
        n = len(r)
        r = [x for x in r if x["id"] != id]
        _write(r)
    return "Routine supprimée." if len(r) < n else "Routine introuvable."


def _due(x, now):
    """Dernière échéance passée de la routine (datetime) dans les 6 dernières heures, sinon None."""
    hh, mm = map(int, x["time"].split(":"))
    for back in (0, 1):
        d = (now - datetime.timedelta(days=back)).replace(hour=hh, minute=mm, second=0, microsecond=0)
        if d.weekday() in x["days"] and d <= now and now - d < datetime.timedelta(hours=6):
            return d
    return None


def dedupe():
    """Routines strictement identiques (même but, mêmes jours, même heure) : une seule gardée."""
    with _lock:
        r, seen, out = _read(), set(), []
        for x in r:
            k = (_plain(x["goal"]).strip(" ."), tuple(x["days"]), x["time"])
            if k not in seen:
                seen.add(k); out.append(x)
        if len(out) < len(r):
            _write(out)
        return len(r) - len(out)


def direct(goal):
    """But simple (« ouvre le bloc-notes », « fais le briefing », un réglage) → fait tout de suite, sans IA ni mission. None sinon."""
    import instant
    g = instant._norm(goal)
    if re.fullmatch(r"(?:(?:fais|donne|lance|dis|lis)(?:-moi| moi)? )?(?:le |mon )?briefing(?: du (?:matin|jour))?", g):
        import proactive
        return proactive.spoken_briefing()
    m = re.fullmatch(r"(?:ouvre|ouvrir|lance|lancer) (?:l'application |le |la |l')?(bloc-notes|calculatrice|spotify|youtube|gmail)(?: \(\w+\))?", g)
    if m:
        import tools
        return tools.execute("open_target", {"target": {"bloc-notes": "notepad", "calculatrice": "calc", "spotify": "spotify:", "youtube": "https://www.youtube.com",
                                                        "gmail": "https://mail.google.com"}[m.group(1)]})
    return instant.answer(goal)


def tick():
    now = datetime.datetime.now()
    with _lock:
        r = _read()
        fire = []
        for x in r:
            d = _due(x, now) if x.get("on", True) else None
            if d and x.get("last", "") < d.isoformat(timespec="minutes"):
                x["last"] = d.isoformat(timespec="minutes")
                fire.append(x)
        if fire:
            _write(r)
    for x in fire:
        try:
            import missions, wake
            if x["goal"].startswith("rappel : "):      # simple rappel qui se répète : on le dit, aucune mission
                import voice
                wake.push("reminder", text=x["goal"][9:])
                voice.speak_local(f"Monsieur, je vous rappelle : {x['goal'][9:]}")
                continue
            done = direct(x["goal"])
            if done:
                wake.push("reply", res={"reply": done, "log": [f"routine {x['id']}"], "backend": "routine"})
                import voice
                voice.speak_local(done)
                continue
            missions.mission_start(f"[Routine {x['id']}] {x['goal']}")
            wake.push("mission", id=x["id"], text=f"Routine lancée : {x['goal'][:80]}")
        except Exception:
            pass


def start():
    def loop():
        time.sleep(60)
        n = clean_once() + dedupe()
        if n:
            print(f"[routines] {n} routine(s) inutile(s) retirée(s)", flush=True)
        while True:
            try:
                tick()
            except Exception:
                pass
            time.sleep(60)
    threading.Thread(target=loop, daemon=True).start()


S = {"type": "string"}
SPECS = [
    ("routine_add", "Programme une action récurrente, seulement si l'utilisateur l'a demandée. goal = ce qu'il faut faire ; pour un simple rappel à voix haute, commence goal par « rappel : ». when = jours + heure EXACTS donnés par lui "
     "(« tous les jours HHhMM », « en semaine HHhMM », jours séparés par des virgules + heure) ; s'il n'a pas donné l'heure, demande-la.",
     {"type": "object", "properties": {"goal": S, "when": S}, "required": ["goal", "when"]}),
    ("routine_list", "Liste les routines programmées.", {"type": "object", "properties": {}, "required": []}),
    ("routine_remove", "Supprime une routine (id, ou mots de son but).", {"type": "object", "properties": {"id": S}, "required": ["id"]}),
]
FUNCS = {"routine_add": routine_add, "routine_list": routine_list, "routine_remove": routine_remove}
DANGEROUS = set()
