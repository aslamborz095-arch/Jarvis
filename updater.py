"""Mise à jour automatique de Jarvis depuis GitHub (sans git)."""
import io, os, sys, json, shutil, hashlib, zipfile, threading, subprocess, time, pathlib

import httpx

BASE = pathlib.Path(__file__).parent
REPO = os.getenv("JARVIS_REPO", "aslamborz095-arch/jarvis")
BRANCH = os.getenv("JARVIS_BRANCH", "main")
VERSION_FILE = BASE / "data" / "version.txt"
KEEP = {".env", "data", ".venv", "jarvis.log", "install.log", "CODE-ACCES.txt", "jarvis-hidden.vbs"}
STATE = {"version": None, "last_check": None, "status": "jamais vérifié"}


def entetes():
    """Dépôt privé : jeton GitHub en lecture seule, collé dans Réglages, gardé dans .env sur ce PC. Jamais affiché ni journalisé."""
    j = os.getenv("JARVIS_GITHUB_JETON", "").strip()
    return {"Accept": "application/vnd.github+json", **({"Authorization": f"Bearer {j}"} if j else {})}


def essaie_jeton(j):
    """Ce jeton lit-il le dépôt et ses essais ? → '' si oui, sinon la raison."""
    h = {"Accept": "application/vnd.github+json", "Authorization": f"Bearer {j}"}
    try:
        a = httpx.get(f"https://api.github.com/repos/{REPO}/contents/updater.py", timeout=15, headers=h).status_code
        if a == 401:
            return "Jeton refusé par GitHub : mal copié ou expiré."
        if a != 200:
            return "Ce jeton ne voit pas le dépôt : choisissez le dépôt Jarvis et « Contents : Read-only »."
        b = httpx.get(f"https://api.github.com/repos/{REPO}/actions/workflows/windows.yml/runs", timeout=15, params={"per_page": 1}, headers=h).status_code
        return "" if b == 200 else "Il manque la permission « Actions : Read-only »."
    except Exception as e:
        return f"GitHub injoignable ({type(e).__name__}), réessayez."


def current():
    try:
        return VERSION_FILE.read_text().strip()
    except Exception:
        return None


def _req_hash():
    p = BASE / "requirements.txt"
    return hashlib.sha1(p.read_bytes()).hexdigest() if p.exists() else ""


def _pip_install():
    # pythonw.exe n'a pas de console : pip doit passer par python.exe
    exe = sys.executable.replace("pythonw.exe", "python.exe")
    r = subprocess.run([exe, "-m", "pip", "install", "-q", "-r", str(BASE / "requirements.txt")],
                       capture_output=True, encoding="utf-8", errors="replace", creationflags=0x08000000 if os.name == "nt" else 0)
    (BASE / "data").mkdir(exist_ok=True)
    (BASE / "data" / "pip.log").write_text((r.stdout or "") + (r.stderr or ""), encoding="utf-8")


def tested(sha, age_h):
    """Essai Windows de cette version sur GitHub → (installable, raison). Voir .github/workflows/windows.yml."""
    if os.getenv("JARVIS_SANS_ESSAI") == "1":
        return True, ""
    try:
        r = httpx.get(f"https://api.github.com/repos/{REPO}/actions/workflows/windows.yml/runs", timeout=15,
                      params={"head_sha": sha, "per_page": 5}, headers=entetes())
        runs = r.json().get("workflow_runs", []) if r.status_code == 200 else []
    except Exception:
        runs = []
    if any(x.get("conclusion") == "success" for x in runs):
        return True, ""
    done = [x for x in runs if x.get("status") == "completed" and x.get("conclusion") in ("failure", "timed_out", "startup_failure")]
    if done and len(done) == len(runs):
        return False, "essai Windows échoué, version ignorée"
    if age_h > 24:   # essais indisponibles (GitHub en panne, service coupé) : on ne reste pas bloqué
        return True, ""
    return False, "essai Windows en cours"


def busy():
    """Travail qu'un redémarrage couperait : la mise à jour automatique attend."""
    m = sys.modules   # seulement les modules déjà chargés
    try:
        if "audiobook" in m and any(j["state"] == "en cours" for j in m["audiobook"].JOBS.values()):
            return "livre audio"
        if "camwatch" in m and m["camwatch"].STATE["on"]:
            return "surveillance caméra"
        if "habits" in m and m["habits"].FOCUS["on"]:
            return "séance de concentration"
        if "autopilot" in m and m["autopilot"].STATE["running"]:
            return "pilotage de l'écran"
        if "wake" in m and m["wake"].STATE["busy"]:
            return "conversation"
        if "hands_native" in m and m["hands_native"].STATE["running"]:
            return "contrôle par les mains"
    except Exception:
        pass
    return ""


_lock = threading.Lock()


def check_and_apply(restart=True, auto=False):
    if not _lock.acquire(blocking=False):
        STATE["status"] = "mise à jour déjà en cours"
        return False
    try:
        return _check(restart, auto)
    finally:
        _lock.release()


def _check(restart, auto):
    STATE["last_check"] = time.strftime("%d/%m %H:%M")
    try:
        r = httpx.get(f"https://api.github.com/repos/{REPO}/commits/{BRANCH}", timeout=15, headers=entetes())
        if r.status_code != 200:
            STATE["status"] = "dépôt privé : jeton GitHub à coller dans Réglages, Mises à jour" if r.status_code in (401, 404) else f"dépôt injoignable ({r.status_code})"
            return False
        info = r.json()
        sha = info["sha"]
        STATE["version"] = sha[:7]
        if sha == current():
            STATE["status"] = "à jour"
            return False
        try:
            bad = json.loads((BASE / "data" / "bad_versions.json").read_text(encoding="utf-8"))
        except Exception:
            bad = []
        if sha in bad:
            STATE["status"] = f"version {sha[:7]} écartée (empêchait Jarvis de démarrer)"
            return False
        try:
            import datetime
            when = datetime.datetime.fromisoformat(info["commit"]["committer"]["date"].replace("Z", "+00:00"))
            age = (datetime.datetime.now(datetime.timezone.utc) - when).total_seconds() / 3600
        except Exception:
            age = 0
        ok, why = tested(sha, age)
        if not ok:
            STATE["status"] = f"{sha[:7]} : {why}"
            return False
        if auto and age < 72 and busy():
            STATE["status"] = f"{sha[:7]} prête, attend la fin : {busy()}"
            return False
        for essai in (1, 2, 3):      # connexion du PC coupée en plein téléchargement le 30/12 : la version attendait un nouvel appel
            try:
                prive = "Authorization" in entetes()      # exactement la version essayée ; httpx retire le jeton en suivant la redirection vers un autre site
                z = httpx.get(f"https://api.github.com/repos/{REPO}/zipball/{sha}" if prive else f"https://codeload.github.com/{REPO}/zip/{sha}", timeout=300, follow_redirects=True, headers=entetes() if prive else None)
                z.raise_for_status()
                break
            except httpx.HTTPError as e:
                if essai == 3:
                    raise
                print(f"[maj] téléchargement coupé, essai {essai + 1} : {type(e).__name__}", flush=True)
                time.sleep(5 * essai)
        before = _req_hash()
        bdir = BASE / "data" / "update_backup" / sha
        shutil.rmtree(BASE / "data" / "update_backup", ignore_errors=True)   # on ne garde que la dernière
        changed, new = [], []
        with zipfile.ZipFile(io.BytesIO(z.content)) as zf:
            root = zf.namelist()[0].split("/")[0] + "/"
            for name in zf.namelist():
                rel = name[len(root):]
                if not rel or rel.split("/")[0] in KEEP:
                    continue
                dest = BASE / rel
                if name.endswith("/"):
                    dest.mkdir(parents=True, exist_ok=True)
                else:
                    data = zf.read(name)
                    if dest.exists() and dest.read_bytes() == data:
                        continue
                    if dest.exists():   # sauvegarde pour un retour en arrière par le gardien
                        (bdir / rel).parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(dest, bdir / rel)
                    else:
                        new.append(rel)
                    changed.append(rel)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(data)
        bdir.mkdir(parents=True, exist_ok=True)
        (bdir.parent / "last.json").write_text(json.dumps({"from": current(), "to": sha, "t": time.time(),
                                                           "files": changed, "new": new}), encoding="utf-8")
        try:
            import repair
            repair.reapply()   # garde les auto-réparations locales encore valables
        except Exception:
            pass
        if _req_hash() != before:
            _pip_install()
        VERSION_FILE.parent.mkdir(exist_ok=True)
        VERSION_FILE.write_text(sha)
        STATE["status"] = f"mis à jour → {sha[:7]}"
        if restart:
            _restart()
        return True
    except Exception as e:
        STATE["status"] = f"échec : {e}"
        return False


def _restart():
    """Relance le serveur dans un nouveau processus puis quitte celui-ci."""
    exe = sys.executable
    code = ("import sys,time,subprocess;sys.path.insert(0,sys.argv[2]);time.sleep(4)\n"
            "try:\n import updater;updater._finish_off(int(sys.argv[3]),float(sys.argv[4]))\nexcept Exception:pass\n"
            "subprocess.Popen([sys.argv[1],'server.py'],cwd=sys.argv[2])")
    flags = 0x00000008 | 0x00000200 if os.name == "nt" else 0  # DETACHED | NEW_GROUP
    subprocess.Popen([exe, "-c", code, exe, str(BASE), str(os.getpid()), str(_born(os.getpid()))], cwd=str(BASE), creationflags=flags)
    _quit()


def _born(pid):
    try:
        import psutil
        return psutil.Process(pid).create_time()
    except Exception:
        return 0.0


def _finish_off(pid, born):
    """L'ancien Jarvis, et lui seul (même numéro ET même heure de naissance), s'il n'a pas réussi à s'arrêter."""
    if born and abs(_born(pid) - born) < 1:
        import psutil
        p = psutil.Process(pid)
        p.kill(); p.wait(10)
        return True
    return False


def _quit():
    """Arrêt immédiat. Sous Windows, os._exit attend les bibliothèques natives (micro, moteurs vocaux) et peut rester
    bloqué avec le port occupé (vu le 24/12 : ~10 min de coupure) ; TerminateProcess ne les attend pas."""
    if os.name == "nt":
        import ctypes
        k = ctypes.windll.kernel32
        k.GetCurrentProcess.restype = ctypes.c_void_p
        k.TerminateProcess.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        k.TerminateProcess(k.GetCurrentProcess(), 0)
    os._exit(0)


def start_background(interval_h=6):
    def loop():
        time.sleep(60)
        while True:
            check_and_apply(auto=True)
            wait = "en cours" in STATE["status"] or "attend la fin" in STATE["status"]
            time.sleep(900 if wait else interval_h * 3600)
    threading.Thread(target=loop, daemon=True).start()
