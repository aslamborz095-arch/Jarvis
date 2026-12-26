"""Habitudes et concentration.

habit_check : coche une habitude du jour (sport, lecture, eau, méditation, pas de sucre…) ; série en cours et record.
habits_report : tableau des 7 derniers jours et séries.
focus_start : séance de concentration type Pomodoro (25 min de travail / 5 min de pause, N cycles) annoncée à la voix.
focus_stop : arrête la séance.
Données locales : data/habits.json.
"""
import datetime, json, pathlib, threading, time

FILE = pathlib.Path(__file__).parent / "data" / "habits.json"
FOCUS = {"on": False, "end": 0, "phase": ""}


def _load():
    try:
        import re
        return {h: [x for x in v if re.fullmatch(r"\d{4}-\d\d-\d\d", str(x))] for h, v in json.loads(FILE.read_text(encoding="utf-8")).items()}
    except Exception:
        return {}


def _streak(days):
    s, d = 0, datetime.date.today()
    if d.isoformat() not in days:
        d -= datetime.timedelta(days=1)   # la série tient encore si aujourd'hui n'est pas encore coché
    while d.isoformat() in days:
        s += 1
        d -= datetime.timedelta(days=1)
    best, run, prev = 0, 0, None
    for x in sorted(days):
        cur = datetime.date.fromisoformat(x)
        run = run + 1 if prev and (cur - prev).days == 1 else 1
        best, prev = max(best, run), cur
    return s, best


def parse_day(s):
    """« hier », « avant-hier », « 21/12 », « 2026-12-21 » → AAAA-MM-JJ ; None si incompris ou futur."""
    import re
    t, s = datetime.date.today(), (s or "").strip().lower()
    if s in ("", "aujourd'hui", "aujourd’hui", "today"):
        return t.isoformat()
    if s in ("hier", "yesterday", "avant-hier", "avant hier"):
        return (t - datetime.timedelta(days=1 if "avant" not in s else 2)).isoformat()
    try:
        m = re.fullmatch(r"(\d{1,2})[/.-](\d{1,2})(?:[/.-](\d{2,4}))?", s)
        if m:
            y = int(m.group(3) or t.year)
            d = datetime.date(y + 2000 if y < 100 else y, int(m.group(2)), int(m.group(1)))
            if d > t and not m.group(3):
                d = d.replace(year=y - 1)
        else:
            d = datetime.date.fromisoformat(s[:10])
    except ValueError:
        return None
    return d.isoformat() if d <= t else None


def habit_add(habit: str):
    h = habit.strip().lower()
    d = _load()
    if h in d:
        return f"« {h} » est déjà suivie, monsieur."
    d[h] = []
    FILE.parent.mkdir(exist_ok=True)
    FILE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    return f"Habitude suivie : « {h} ». Dites « j'ai fait mes {h} » ou « coche {h} » chaque jour, monsieur."


def habit_check(habit: str, date: str = ""):
    h = habit.strip().lower()
    d = _load()
    day = parse_day(date)
    if not day:
        return f"Date non comprise : « {date} » (exemples : hier, 21/12)."
    days = sorted(set(d.get(h, []) + [day]))
    d[h] = days
    FILE.parent.mkdir(exist_ok=True)
    FILE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    s, best = _streak(days)
    return f"« {habit} » coché. Série : {s} jour(s) d'affilée (record {best})." + (" Nouveau record !" if s == best and s > 2 else "")


def habits_report():
    d = _load()
    if not d:
        return "Aucune habitude suivie (habit_check pour commencer)."
    week = [(datetime.date.today() - datetime.timedelta(days=i)).isoformat() for i in range(6, -1, -1)]
    lines = ["Habitude : " + " ".join("LMMJVSD"[datetime.date.fromisoformat(x).weekday()] for x in week)]
    for h, days in d.items():
        s, best = _streak(days)
        lines.append(f"{h} : " + " ".join("✓" if x in days else "·" for x in week) + f"  série {s}, record {best}")
    return "\n".join(lines)


def _say(t):
    try:
        import wake
        wake.push("notice", text=t)
        wake.speak(t)
    except Exception:
        pass


def focus_start(cycles: int = 4, work: int = 25, rest: int = 5, task: str = ""):
    if FOCUS["on"]:
        return "Une séance est déjà en cours (focus_stop pour l'arrêter)."
    cycles, work, rest = max(1, min(int(cycles or 4), 12)), max(5, min(int(work or 25), 120)), max(1, min(int(rest or 5), 30))
    FOCUS.update(on=True, end=time.time() + cycles * (work + rest) * 60)

    def run():
        for i in range(cycles):
            if not FOCUS["on"]:
                return
            FOCUS["phase"] = f"travail {i + 1}/{cycles}"
            if i:
                _say(f"Pause terminée. Cycle {i + 1} sur {cycles}, au travail" + (f" sur {task}." if task else "."))
            t = time.time() + work * 60
            while FOCUS["on"] and time.time() < t:
                time.sleep(5)
            if not FOCUS["on"]:
                return
            FOCUS["phase"] = "pause"
            _say("Séance terminée, bravo. Belle concentration." if i == cycles - 1 else f"Bien joué. {rest} minutes de pause : levez-vous, buvez un verre d'eau.")
            if i == cycles - 1:
                break
            t = time.time() + rest * 60
            while FOCUS["on"] and time.time() < t:
                time.sleep(5)
        FOCUS["on"] = False
    threading.Thread(target=run, daemon=True).start()
    return f"Séance de concentration lancée : {cycles} × {work} min de travail / {rest} min de pause" + (f" sur « {task} »" if task else "") + "."


def focus_stop():
    was = FOCUS["on"]
    FOCUS["on"] = False
    return "Séance arrêtée." if was else "Aucune séance en cours."


S = {"type": "string"}
I = {"type": "integer"}
SPECS = [
    ("habit_check", "Coche une habitude faite aujourd'hui (sport, lecture, eau, méditation…) et donne la série en cours.",
     {"type": "object", "properties": {"habit": S, "date": S}, "required": ["habit"]}),
    ("habits_report", "Tableau des habitudes sur 7 jours avec séries et records.", {"type": "object", "properties": {}}),
    ("focus_start", "Lance une séance de concentration Pomodoro annoncée à la voix (cycles, work minutes, rest minutes, task).",
     {"type": "object", "properties": {"cycles": I, "work": I, "rest": I, "task": S}}),
    ("focus_stop", "Arrête la séance de concentration.", {"type": "object", "properties": {}}),
]
FUNCS = {"habit_check": habit_check, "habits_report": habits_report, "focus_start": focus_start, "focus_stop": focus_stop}
DANGEROUS = set()
