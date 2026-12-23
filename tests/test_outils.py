"""Tests de non-régression, sans IA ni internet : python tests/test_outils.py (rien n'est écrit dans data/)."""
import datetime, json, pathlib, sys, tempfile, types
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
sys.stdout.reconfigure(encoding="utf-8")
TMP = pathlib.Path(tempfile.mkdtemp(prefix="jarvis-tests-"))
today = datetime.date.today()


def test_livre_audio_complet():
    import audiobook, voice, videomaker, shutil, subprocess
    texte = " ".join(f"Phrase numéro {i} du roman, assez longue pour compter." for i in range(400)) + " " + "mot " * 1200
    ch = audiobook._chunks(texte)
    assert max(map(len, ch)) <= 1500 and "".join("".join(ch).split()) == "".join(texte.split())
    lus, vrai, dors = [], voice.tts, audiobook.time.sleep
    n = [0]
    def faux(t, v=None):
        n[0] += 1
        if n[0] == 2:
            return None                      # coupure réseau : doit réessayer
        lus.append(t); f = TMP / f"{n[0]}.mp3"
        subprocess.run([videomaker._ffmpeg(), "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", "0.2", str(f)], capture_output=True)
        return f
    voice.tts, audiobook.time.sleep, audiobook.ROOT = faux, lambda s: None, TMP
    try:
        job = {"name": "Essai", "dir": TMP, "done": 0}
        audiobook._work(job, audiobook._chapters("Intro.\n\nChapitre 1\n" + texte), None)
    finally:
        voice.tts, audiobook.time.sleep = vrai, dors
    assert len(job["files"]) == 2 and not job.get("lost") and "Phrase numéro 399" in " ".join(lus)


def test_voix_longue():
    import voice
    t = "Une phrase normale. " * 90 + "x" * 1500
    p = voice.split_speech(t)
    assert max(map(len, p)) <= 601 and "".join("".join(p).split()) == "".join(t.split()) and voice.split_speech("Oui.") == ["Oui."]


def test_contacts():
    import calls
    calls._load = lambda: {"pauline": "+331", "paul martin": "+332", "maman": "+333", "léa": "+334", "paul durand": "+335"}
    assert calls._resolve("Maman")[0] == "+333" and calls._resolve("Lea")[0] == "+334" and calls._resolve("Paul Martin")[0] == "+332"
    assert calls._resolve("Paul")[0] is None and "plusieurs" in calls._resolve("Paul")[1] and calls._resolve("Pau")[0] is None
    assert calls._resolve("06 12 34 56 78")[0] == "+33612345678"


def test_comparateur_sites():
    import shopping, evolve
    vus = []
    shopping._search = lambda q: vus.append(q) or []
    shopping.price_compare("casque", sites="aliexpress, Back market")
    assert sorted(q.split("site:")[1] for q in vus if "site:" in q) == ["aliexpress.com", "backmarket.fr"]


def test_habitudes_dates():
    import habits, money
    habits.FILE = TMP / "habits.json"; money.FILE = TMP / "budget.json"
    habits.FILE.write_text('{"sport": ["hier"]}', encoding="utf-8")      # ancien fichier abîmé
    assert "Série : 2" in habits.habit_check("sport", "hier") + habits.habit_check("sport")
    assert "non comprise" in habits.habit_check("sport", "bientôt") and "sport" in habits.habits_report()
    money.expense_add(12, "essence", date="hier")
    assert json.loads(money.FILE.read_text(encoding="utf-8"))["items"][0]["date"] == (today - datetime.timedelta(days=1)).isoformat()


def test_routines():
    from routines import parse
    for q, r in {"tous les jours 8h": (list(range(7)), "08:00"), "tous les matins à 7h30": (list(range(7)), "07:30"), "tous les soirs à 8h": (list(range(7)), "20:00"),
                 "une fois par semaine le lundi 9h": ([0], "09:00"), "du lundi au vendredi 18h": ([0, 1, 2, 3, 4], "18:00"), "du samedi au lundi 10h": ([0, 5, 6], "10:00"),
                 "en semaine 07:45": ([0, 1, 2, 3, 4], "07:45"), "week-end 10h": ([5, 6], "10:00"), "lundi,jeudi 18h30": ([0, 3], "18:30"), "tous les jours à midi": (list(range(7)), "12:00"),
                 "à 8h": None, "chaque jour": None}.items():
        assert parse(q) == r, (q, parse(q))


def test_video_longue():
    import mediasum, evolve
    mediasum.ROOT = TMP
    mediasum._youtube = lambda v: ("début " + "mot " * 20000 + " FIN-DE-VIDEO", "fr")
    vus = []
    evolve_llm, evolve._llm = evolve._llm, lambda p, *a, **k: vus.append(p) or "note"
    try:
        r = mediasum.media_summarize("https://youtu.be/dQw4w9WgXcQ")
        assert max(map(len, vus)) < 14000 and any("FIN-DE-VIDEO" in v for v in vus) and r.startswith("note")
        evolve._llm = lambda *a, **k: ""
        assert "impossible" in mediasum.media_summarize("https://youtu.be/dQw4w9WgXcQ")
    finally:
        evolve._llm = evolve_llm


def test_interprete_stop():
    import translate
    assert all(translate.STOP.search(x) for x in ("Stop", "Arrête.", "Stop, merci", "Fin du mode interprète", "Arrête le mode interprète", "Jarvis, stop"))
    assert not any(translate.STOP.search(x) for x in ("Où est le bus stop ?", "Arrête de rire", "C'est terminé pour aujourd'hui", "La fin du film"))


def test_tags_etsy():
    import commerce
    g, b = commerce.etsy_tags("Titre\n**TAGS:** planner nuit, planner nuit, #infirmiere, un tag vraiment beaucoup trop long, cadeau")
    assert g == ["planner nuit", "infirmiere", "cadeau"] and len(b) == 1


def test_controle_du_code():
    from evolve import audit, test_skill
    run = "def run():\n    return 'ok'\n"
    assert audit(run) == "" and audit("import pathlib\ndef run():\n    return open('a').read()") == ""
    for bad in ("open('a','w')", "open('a', mode='w')", "pathlib.Path('a').open('w')", "open('a', **{'mode': 'w'})", "getattr(os, 'remove')('a')",
                "os.startfile('a')", "__builtins__", "os.spawnv(0,'a',[])", "importlib.import_module('subprocess')"):
        assert audit(f"import os, pathlib\ndef run():\n    return {bad}"), bad
    ok, r = test_skill("import pyautogui\ndef run():\n    pyautogui.click()", {})
    assert ok and "non testée" in r


def test_mission_sans_quota():
    import missions, brain, metrics, phone, projects
    phone.notify_async = projects.attach_mission = lambda *a, **k: None   # ni notification ni note de projet
    missions.FILE = TMP / "missions.json"
    n = [0]
    def deleg(task, level, **k):
        n[0] += 1
        return "Aucune IA disponible pour le sous-agent." if n[0] < 3 else "[sous-agent x] résultat"
    msgs, garde = [], (brain.delegate, missions.time.sleep, missions._plan, missions._push, metrics.record_role)
    brain.delegate, missions._plan = deleg, lambda g: [{"do": "a", "level": "simple", "check": "", "done": False, "result": ""}]
    missions.time = types.SimpleNamespace(sleep=lambda s: None, time=garde[1].__self__.time if hasattr(garde[1], "__self__") else __import__("time").time)
    missions._push, metrics.record_role = lambda **d: msgs.append(d["text"]), lambda *a: None
    missions._write([{"id": "m1", "goal": "g", "status": "planning", "start": "", "steps": []}])
    try:
        missions._worker()
        m = missions._read()[0]
        assert m["status"] == "done" and m["steps"][0]["result"].endswith("résultat") and any("en attente" in x for x in msgs)
        n[0] = -999
        missions._write([{"id": "m2", "goal": "g", "status": "planning", "start": "", "steps": []}])
        missions._worker()
        assert missions._read()[0]["status"] == "failed"
    finally:
        brain.delegate, _, missions._plan, missions._push, metrics.record_role = garde


def test_mise_a_jour():
    """Installe seulement une version essayée ; jamais pendant un travail en cours."""
    import io, os, updater, zipfile, habits
    os.environ.pop("JARVIS_SANS_ESSAI", None)
    base = TMP / "maj"; (base / "data").mkdir(parents=True); (base / "a.py").write_text("ancien")
    updater.BASE, updater.VERSION_FILE = base, base / "data" / "version.txt"
    now = datetime.datetime.now(datetime.timezone.utc)
    cas = {"runs": [], "h": 0}
    class R:
        status_code, headers = 200, {}
        def __init__(s, j=None, c=b""): s.j, s.content = j, c
        def json(s): return s.j
        def raise_for_status(s): pass
    def get(url, **k):
        if "/commits/" in url:
            return R({"sha": "b" * 40, "commit": {"committer": {"date": (now - datetime.timedelta(hours=cas["h"])).strftime("%Y-%m-%dT%H:%M:%SZ")}}})
        if "/actions/" in url:
            assert k["params"]["head_sha"] == "b" * 40
            return R({"workflow_runs": cas["runs"]})
        assert url.endswith("/zip/" + "b" * 40)
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            z.writestr("jarvis-b/a.py", "nouveau")
        return R(c=b.getvalue())
    vrai, updater.httpx = updater.httpx, types.SimpleNamespace(get=get)
    try:
        run = lambda s, c=None: {"status": s, "conclusion": c}
        for runs, h, attendu in (([], 0, "en cours"), ([run("in_progress")], 1, "en cours"), ([run("completed", "failure")], 48, "échoué"), ([run("completed", "cancelled")], 1, "en cours")):
            cas.update(runs=runs, h=h)
            assert not updater.check_and_apply(False) and attendu in updater.STATE["status"], (runs, updater.STATE)
            assert (base / "a.py").read_text() == "ancien"
        cas.update(runs=[run("completed", "success")], h=1)
        habits.FOCUS["on"] = True
        assert not updater.check_and_apply(False, auto=True) and "attend la fin" in updater.STATE["status"]
        habits.FOCUS["on"] = False
        assert updater.check_and_apply(False, auto=True) and (base / "a.py").read_text() == "nouveau" and updater.current() == "b" * 40
        assert (base / "data" / "update_backup" / ("b" * 40) / "a.py").read_text() == "ancien"
        assert updater.tested("b" * 40, 0)[0]
        cas.update(runs=[]); assert updater.tested("b" * 40, 30)[0]
    finally:
        updater.httpx, habits.FOCUS["on"] = vrai, False


if __name__ == "__main__":
    import shutil, traceback
    ko = 0
    for nom, f in [x for x in globals().items() if x[0].startswith("test_")]:
        try:
            f(); print("✓", nom)
        except Exception:
            ko += 1; print("✗", nom); traceback.print_exc()
    shutil.rmtree(TMP, ignore_errors=True)
    print("tout est bon" if not ko else f"{ko} échec(s)")
    sys.exit(bool(ko))
