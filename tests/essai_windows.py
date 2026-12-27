"""Essai réel des outils sur Windows (serveur GitHub) : seules les réponses des IA sont remplacées.
Ne pas lancer sur le PC d'Aslambek : écrit dans Documents\\Jarvis et change le presse-papiers."""
import json, os, pathlib, subprocess, sys, time, traceback, urllib.request
if not os.getenv("GITHUB_ACTIONS"):
    sys.exit("Réservé au serveur d'essai GitHub.")
BASE = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(BASE)); os.chdir(BASE)
sys.stdout.reconfigure(encoding="utf-8")
OUT = BASE / "data" / "essais"; OUT.mkdir(parents=True, exist_ok=True)
import tools, evolve, creator, videomaker


def llm(rep):
    evolve._llm = lambda *a, **k: rep


def video():
    from PIL import Image
    n = [0]
    def img(desc, fmt):
        n[0] += 1; f = OUT / f"scène {n[0]}.jpg"
        Image.new("RGB", (720, 1280), ("navy", "maroon", "darkgreen")[n[0] % 3]).save(f)
        return f"Image créée : {f}\n"
    vrai, creator.generate_image = creator.generate_image, img
    llm(json.dumps({"titre": "L'été à Tours", "scenes": [{"texte": f"Scène {i} : l'été, ça commence déjà !", "image": "x"} for i in range(1, 4)]}))
    try:
        r = tools.execute("create_video", {"subject": "été", "seconds": 15, "style": "images"})
        g = tools.execute("create_video", {"subject": "été", "seconds": 15}); assert "3 scènes" in g and "sautée" not in g, g
    finally:
        creator.generate_image = vrai
    f = pathlib.Path(r.split(" : ", 1)[1].split(" (")[0]); assert f.exists() and "3 scènes" in r and "sautée" not in r, r
    subprocess.run([videomaker._ffmpeg(), "-y", "-ss", "1", "-i", str(f), "-frames:v", "1", str(OUT / "video.jpg")], capture_output=True)
    return r.split("\n")[0]


def livre_audio():
    import audiobook
    src = OUT / "Mon roman.txt"
    src.write_text("Prologue\nIl faisait nuit sur la Loire. " + "Elle marchait sans bruit, le cœur serré. " * 60 + "\n\nChapitre 1\nL'aube se levait enfin.\n", encoding="utf-8")
    r = tools.execute("audiobook_create", {"path": str(src)}); assert "lancé" in r, r
    j = list(audiobook.JOBS.values())[0]
    for _ in range(120):
        if j["state"] == "terminé":
            break
        time.sleep(2)
    assert j["state"] == "terminé" and j["files"] and not j.get("lost"), j
    return f"{j['files']} " + " ".join(f"{videomaker._duration(videomaker._ffmpeg(), j['dir'] / f):.0f} s" for f in j["files"])


def modele_3d():
    llm("```python\nfrom manifold3d import Manifold\nresult = Manifold.cube([40, 20, 5]) + Manifold.cube([40, 4, 30])\n```")
    r = tools.execute("create_3d_model", {"description": "équerre 40 mm"}); assert "créé" in r, r
    return r.split("\n")[1]


def documents():
    out = []
    for f in ("docx", "pdf", "xlsx", "pptx"):
        r = tools.execute("create_document", {"title": f"Été à Genève {f}", "content": "# Séance\n- Échauffement\n\n| Jour | Durée |\n|---|---|\n| Lundi | 45 min |", "format": f})
        p = pathlib.Path(r.split(" : ", 1)[1]); assert p.exists(), r
        assert "chauffement" in tools.execute("read_file", {"path": str(p)}) or f == "xlsx", f
        out.append(f)
    return " ".join(out)


def commandes():
    r = tools.execute("run_command", {"command": "Write-Output 'été à Genève'"}); assert "été à Genève" in r, r
    tools.execute("clipboard", {"action": "ecrire", "text": "clé « été »"})
    r = tools.execute("clipboard", {"action": "lire"}); assert "clé « été »" in r, r
    tools.execute("keyboard", {"text": "déjà à l'hôpital"})
    r = tools.execute("clipboard", {"action": "lire"}); assert "déjà à l'hôpital" in r, r
    return tools.execute("pc_settings", {"action": "volume", "value": "40"})


def ecran():
    r = tools.execute("screen_record", {"seconds": 3})
    f = pathlib.Path(r.split("→ ", 1)[1].split("\n")[0]); time.sleep(12)
    assert f.exists() and f.stat().st_size > 1000, r
    return f"{f.stat().st_size // 1024} Ko"


def voix():
    import voice
    t = time.time(); voice.speak_local("Bonsoir monsieur."); return f"lecteur Windows appelé, {time.time() - t:.1f} s"


def python_run():
    r = tools.execute("python_run", {"code": "import pandas as pd\nprint('été', pd.Series([1,2,3]).mean())"}); assert "été 2.0" in r, r
    return "pandas + accents"


def mains():
    """Vraies mains : photo d'essai de MediaPipe passée comme webcam dans l'atelier."""
    from playwright.sync_api import sync_playwright
    import hands_native
    hands_native.fetch_model(); assert hands_native.MODEL.exists(), "modèle des mains non téléchargé"
    urllib.request.urlretrieve("https://storage.googleapis.com/mediapipe-tasks/hand_landmarker/woman_hands.jpg", OUT / "mains.jpg")
    y4m = OUT.parent / "mains.y4m"
    subprocess.run([videomaker._ffmpeg(), "-y", "-loop", "1", "-i", str(OUT / "mains.jpg"), "-t", "4", "-r", "15",
                    "-vf", "scale=640:480:force_original_aspect_ratio=decrease,pad=640:480:(ow-iw)/2:(oh-ih)/2,format=yuv420p", str(y4m)], check=True, capture_output=True)
    srv = subprocess.Popen([sys.executable, "server.py"], env={**os.environ, "PORT": "8765", "AUTO_UPDATE": "false", "WAKE_WORD": "false"},
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen("http://127.0.0.1:8765/api/ping", timeout=3); break
            except Exception:
                time.sleep(2)
        with sync_playwright() as p:
            b = p.chromium.launch(channel="chrome", args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream", f"--use-file-for-fake-video-capture={y4m}",
                                                          "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
            g = b.new_page(viewport={"width": 1280, "height": 760})
            g.goto("http://127.0.0.1:8765/atelier"); g.wait_for_function("window.atelier&&atelier.state().n>0", timeout=60000)
            g.click("#mains")
            try:
                g.wait_for_function("atelier.state().mains===2", timeout=90000)
            finally:
                print("   atelier :", g.inner_text("#msg"), "|", g.evaluate("atelier.state().mains"), "main(s) |", g.inner_text("#etat"))
                g.screenshot(path=str(OUT / "atelier.png"))
            b.close()
    finally:
        srv.kill(); srv.wait(); y4m.unlink()
        for _ in range(30):   # le port doit être libre pour l'étape suivante
            time.sleep(1)
    return "2 mains suivies en direct"


def mot_eveil():
    """Vrai Whisper tiny : « Jarvis » reconnu dans une voix, rien d'inventé sur du bruit ou une autre phrase."""
    import numpy as np, stt, voice, wake
    pcm = lambda t, v=None: (stt.load_audio(voice.tts(t, v)) * 20000).astype(np.int16)
    out, r = [], np.random.default_rng(1)
    stt.quick(np.zeros(16000, np.int16))
    for v in ("fr-FR-HenriNeural", "fr-FR-DeniseNeural", "en-GB-OllieMultilingualNeural"):
        a = pcm("Hey Jarvis", v)
        t = time.time(); x = stt.quick(np.clip(a + r.normal(0, 150, len(a)), -32768, 32767).astype(np.int16)); out.append(f"{x!r} {time.time() - t:.2f}s")
        assert wake.HINT.search(x), out
    for nom, a in (("bruit", r.normal(0, 1500, 32000)), ("ronflement", 4000 * np.sin(np.arange(32000) * 2 * np.pi * 110 / 16000)),
                   ("télé", pcm("Bonsoir à tous, voici les titres de l'actualité.")), ("discussion", pcm("Tu as pensé à prendre du pain ce matin ?"))):
        t = time.time(); x = stt.quick(np.asarray(a).astype(np.int16)); out.append(f"{nom}: {x!r} {time.time() - t:.2f}s")
        assert not wake.HINT.search(x), out
    os.environ["WHISPER_MODEL"] = "small"   # celui du PC ; le modèle reste chargé pour ecoute()
    x = stt._local(str(voice.tts("Quelle heure est-il à Genève ?"))); out.append(f"hors ligne: {x!r}")
    assert "heure" in x.lower(), out
    return " | ".join(out)


def ecoute():
    """Écoute complète en temps réel : faux micro, vrais détecteurs, vrai Whisper hors ligne ; l'IA est remplacée."""
    import threading, types
    import numpy as np, stt, voice, wake, brain
    os.environ["WHISPER_MODEL"] = "small"
    pcm = lambda t, v="fr-FR-HenriNeural": (stt.load_audio(voice.tts(t, v)) * 9000).astype(np.int16)
    r, sil = np.random.default_rng(2), lambda s: np.zeros(int(16000 * s), np.int16)
    file, lock = [], threading.Lock()
    class Mic:
        def __init__(s, callback=None, blocksize=1280, **k): s.cb, s.n, s.go = callback, blocksize, True
        def __enter__(s): threading.Thread(target=s.run, daemon=True).start(); return s
        def __exit__(s, *a): s.go = False
        def run(s):
            t = time.time()
            while s.go:
                with lock:
                    a = np.concatenate(file) if file else sil(0); file[:] = [a[s.n:]]
                a = np.concatenate([a[:s.n], sil(0.08)])[:s.n].astype(np.float32) + r.normal(0, 25, s.n)
                s.cb(np.clip(a, -32768, 32767).astype(np.int16)[:, None], s.n, None, None)
                t += s.n / 16000; time.sleep(max(0, t - time.time()))
    sys.modules["sounddevice"] = types.SimpleNamespace(InputStream=Mic, query_devices=lambda *a: {"name": "faux micro"})
    dits, sons, recu = [], [], []
    wake.pick_device, wake.fix_mic = lambda: 0, lambda: None
    wake.ack, wake.speak, wake.FOLLOW_WAIT = lambda: (sons.append(1), time.sleep(0.25)), lambda t: dits.append(t), 2
    stt._groq = lambda *a, **k: None
    brain.ask_stream = lambda t, cb=None: recu.append(t) or {"reply": "Bien.", "log": []}
    stt._local(str(voice.tts("essai"))); stt.quick(np.zeros(16000, np.int16))
    threading.Thread(target=wake._run, daemon=True).start()
    while not wake.STATE["enabled"]:
        time.sleep(0.5)
    def joue(nom, *sons_, attendre=14):
        a = np.concatenate(sons_)
        time.sleep(max(0, wake.STATE.get("quiet_until", 0) - time.time()))     # 2 s sans écoute après une réponse (anti-écho)
        with lock:
            file[:] = [a]
        dits.clear(); sons.clear(); recu.clear(); wake.TRACE.clear(); wake.STATE.update(muted=0, last_quick="")
        time.sleep(len(a) / 16000 + attendre)
        while wake.STATE["busy"]:
            time.sleep(0.5)
        print(f"   {nom} → reçu {recu}, carillons {len(sons)}, dit {dits}, {[(x['etape'], x['texte'], x.get('score')) for x in wake.TRACE]}, 2e détecteur {wake.STATE['last_quick']!r}, ignorés {wake.STATE['muted']}", flush=True)
        return " ".join(recu).lower()
    t = time.time()
    while stt.PARA["busy"] and time.time() - t < 400:
        time.sleep(1)
    assert stt.PARA["model"], stt.PARA
    print(f"   parakeet prêt en {time.time() - t:.0f} s de plus", flush=True)
    fautes = []
    def verifie(ok, nom):
        ok or fautes.append(nom)
    joue("chauffe", pcm("Bonjour tout le monde, il fait beau."), attendre=5)
    verifie("heure" in joue("d'un trait", sil(1), pcm("Hey Jarvis, quelle heure est-il à Genève ?")), "d'un trait")
    verifie("volume" in joue("petite pause", sil(1), pcm("Hey Jarvis."), sil(0.5), pcm("Mets le volume à quarante.")), "petite pause")
    verifie("youtube" in joue("après le carillon", sil(1), pcm("Hey Jarvis."), sil(4), pcm("Ouvre YouTube."), attendre=16).replace(" ", ""), "après le carillon")
    for v in ("fr-FR-DeniseNeural", "fr-FR-RemyMultilingualNeural", "fr-FR-VivienneMultilingualNeural"):   # autres voix, d'un trait
        # la voix de synthèse change d'un jour à l'autre : 2 essais ; deux échecs de suite restent un échec
        verifie(any("temps" in joue(f"voix {v[6:12]}, essai {n}", sil(1), pcm("Hey Jarvis, quel temps fait-il à Tours ?", v)) for n in (1, 2)), v)
    for nom, k in (("micro faible", 0.12), ("voix forte", 2.4)):   # après 70 s de silence : le gain automatique est au maximum
        a = np.clip(pcm("Hey Jarvis, quelle heure est-il à Genève ?").astype(np.float32) * k, -32768, 32767).astype(np.int16)
        verifie("heure" in joue(nom + ", après un long silence", sil(70), a), nom)
    x = joue("télé", sil(1), pcm("Bonsoir à tous. Voici les titres de l'actualité de ce mercredi."), sil(1), pcm("J'arrive tout de suite, tu as vu les nouvelles ?", "fr-FR-DeniseNeural"),
             sil(1), pcm("Le service de nuit commence à vingt heures."))
    verifie(not x and not sons and not dits, "télé")
    x = joue("Hey Jarvis puis bruit", sil(1), pcm("Hey Jarvis."), sil(3), r.normal(0, 2500, 16000 * 3).astype(np.int16), attendre=18)
    verifie(not x, "bruit")
    lourd = lambda a: np.clip(a + r.normal(0, 500, len(a)), -32768, 32767).astype(np.int16)
    joue("pièce bruyante (pour information)", lourd(np.concatenate([sil(6), pcm("Hey Jarvis, ajoute du lait à ma liste de courses."), sil(4)])))
    assert not fautes, fautes
    return "10 situations correctes"


def reparation_micro():
    import wake
    wake.fix_mic()                       # processus à part
    assert "accès micro autorisé" in wake.STATE["mic_fix"], wake.STATE["mic_fix"]
    return wake.STATE["mic_fix"]


def corbeille():
    import tools
    p = pathlib.Path.home() / "Documents" / "essai à jeter (é).txt"; p.parent.mkdir(exist_ok=True); p.write_text("x")
    assert tools.corbeille(p) and not p.exists()
    return "fichier mis à la corbeille"


def creations():
    import studio
    assert studio.navigateur(), "ni Edge ni Chrome"
    vue = pathlib.Path(os.environ.get("TEMP", ".")) / "vue-essai.png"; vue.unlink(missing_ok=True)
    bon = "<!DOCTYPE html><html><head><title>é</title></head><body><h1>Une page correcte, avec des accents éàç</h1><button onclick='this.textContent=1'>a</button><script>localStorage.setItem('x',1)</script></body></html>"
    r = studio.essai(bon, vue); assert r == [] and vue.stat().st_size > 3000, r
    r = studio.essai(bon.replace("this.textContent=1", "absent()").replace("<h1>", "<h1 style='width:900px'>"))
    assert len(r) == 2 and "absent" in r[0] and "déborde" in r[1], r
    import visuel
    v = pathlib.Path(os.environ.get("TEMP", ".")) / "visuel-essai.png"
    assert visuel.photo(visuel._cadre("<!DOCTYPE html><html><head></head><body style='background:#c6f04a'><h1 style='font:900 200px Impact'>Été</h1></body></html>", "carte"), "carte", v, v.with_suffix(".pdf")) and v.with_suffix(".pdf").stat().st_size > 1000
    from PIL import Image; assert Image.open(v).size == (1700, 1100), Image.open(v).size
    return "page ouverte, défauts trouvés, visuel HD et PDF"


ko = 0
for f in (corbeille, creations, reparation_micro, mot_eveil, commandes, python_run, documents, modele_3d, voix, video, livre_audio, ecran, mains, ecoute):
    t = time.time()
    try:
        print("✓", f.__name__, "—", str(f())[:700], f"({time.time() - t:.0f} s)", flush=True)
    except Exception:
        ko += 1; print("✗", f.__name__); traceback.print_exc(limit=3, file=sys.stdout)
sys.exit(bool(ko))
