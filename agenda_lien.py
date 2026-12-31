"""Agenda Google par son adresse secrète iCal : lecture seule, ne s'arrête pas tous les sept jours comme la connexion complète (31/12).
L'adresse vaut un mot de passe : gardée sur ce PC (data/agenda_lien.json), jamais affichée, jamais transmise à une IA."""
import datetime, json, pathlib, re, time

FILE = pathlib.Path(__file__).parent / "data" / "agenda_lien.json"
BON = re.compile(r"https://calendar\.google\.com/calendar/ical/[^/\s]+/private-[0-9a-f]+/basic\.ics")
_VU = {"t": 0.0, "ics": ""}
D, DT = datetime.date, datetime.datetime


def pret():
    return FILE.is_file()


def _lit(url):
    import httpx
    r = httpx.get(url, timeout=20)      # pas de redirection suivie : l'adresse secrète ne part que chez Google
    if r.status_code != 200 or "BEGIN:VCALENDAR" not in r.text[:300]:
        raise RuntimeError("Google ne reconnaît pas cette adresse.")
    return r.text


def regle(url):
    """Enregistre l'adresse après un vrai essai ; vide = oublier."""
    url = (url or "").strip()
    if not url:
        FILE.unlink(missing_ok=True); _VU.update(t=0.0, ics="")
        return "Adresse effacée."
    if not BON.fullmatch(url):
        raise ValueError("Ce n'est pas l'adresse secrète au format iCal. Elle commence par https://calendar.google.com/calendar/ical/ et finit par /basic.ics, avec « private- » au milieu.")
    t = _lit(url)
    FILE.parent.mkdir(exist_ok=True); FILE.write_text(json.dumps({"url": url}), encoding="utf-8"); _VU.update(t=time.time(), ics=t)
    return f"Agenda relié : {t.count('BEGIN:VEVENT')} événements lus."


def _texte():
    if time.time() - _VU["t"] > 600 or not _VU["ics"]:
        try:
            _VU.update(ics=_lit(json.loads(FILE.read_text(encoding="utf-8"))["url"]), t=time.time())
        except Exception as e:
            if not _VU["ics"]:
                raise RuntimeError(f"Agenda illisible pour le moment ({type(e).__name__}).") from None
    return _VU["ics"]


def _quand(params, v):
    """→ date, ou heure locale de ce PC sans fuseau"""
    v = v.strip()
    if len(v) == 8:
        return DT.strptime(v, "%Y%m%d").date()
    d = DT.strptime(v.rstrip("Z"), "%Y%m%dT%H%M%S")
    z = datetime.timezone.utc if v.endswith("Z") else None
    if not z and (m := re.search(r"TZID=([^;:]+)", params)) and m[1] != "Europe/Paris":
        try:
            import zoneinfo
            z = zoneinfo.ZoneInfo(m[1])
        except Exception:
            z = None
    return d.replace(tzinfo=z).astimezone().replace(tzinfo=None) if z else d


def _net(v):
    return re.sub(r"\\([,;\\])", r"\1", v.replace("\\n", " ").replace("\\N", " ")).strip()


def lire(ics, deb, fin):
    """Événements entre deux instants locaux, répétitions comprises, dans la forme de l'API Google."""
    from dateutil.rrule import rrulestr
    E = []
    for bloc in re.sub(r"\r?\n[ \t]", "", ics).split("BEGIN:VEVENT")[1:]:
        p, hors = {}, []
        for l in bloc.split("END:VEVENT")[0].splitlines():
            m = re.match(r"([A-Z-]+)((?:;[^:]*)?):(.*)", l)
            if not m:
                continue
            if m[1] == "EXDATE":
                hors += [_quand(m[2], x) for x in m[3].split(",")]
            else:
                p.setdefault(m[1], (m[2], m[3]))
        if "DTSTART" in p:
            E.append((p, hors))
    # une répétition déplacée à la main remplace celle d'origine
    faits = {(p["UID"][1], _quand(*p["RECURRENCE-ID"])) for p, _ in E if "RECURRENCE-ID" in p and "UID" in p}
    minuit, R = lambda x: x if isinstance(x, DT) else DT.combine(x, datetime.time()), []
    for p, hors in E:
        s = _quand(*p["DTSTART"])
        e = _quand(*p["DTEND"]) if "DTEND" in p else s
        duree, L = minuit(e) - minuit(s), [s]
        if p.get("STATUS", ("", ""))[1] == "CANCELLED":
            continue
        if "RRULE" in p:
            r = p["RRULE"][1]
            r = re.sub(r"UNTIL=(\d{8})(T\d{6}Z?)?", lambda m: "UNTIL=" + (minuit(_quand("", m[1] + (m[2] or "")))).strftime("%Y%m%dT%H%M%S" if m[2] else "%Y%m%dT235959"), r)
            try:
                L = rrulestr(r, dtstart=minuit(s)).between(deb - duree - datetime.timedelta(seconds=1), fin, inc=True)[:400]
            except ValueError:
                pass
            L = [x if isinstance(s, DT) else x.date() for x in L]
            L = [x for x in L if x not in hors and (p.get("UID", ("", ""))[1], x) not in faits]
        for x in L:
            a = minuit(x)
            if a < fin and (a + duree > deb or a >= deb):
                R.append((a, isinstance(x, DT), {"id": "lien", "summary": _net(p.get("SUMMARY", ("", "(sans titre)"))[1]) or "(sans titre)", "location": _net(p.get("LOCATION", ("", ""))[1]),
                                                  "start": {"dateTime": x.isoformat()} if isinstance(x, DT) else {"date": x.isoformat()}}))
    return [x[2] for x in sorted(R, key=lambda x: (x[0], x[1]))]


def evenements(deb, fin):
    local = lambda x: x.astimezone().replace(tzinfo=None) if x.tzinfo else x
    return lire(_texte(), local(deb), local(fin))
