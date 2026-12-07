"""Gardien de Jarvis : le relance s'il s'arrête, et revient à la version précédente si une mise à jour l'empêche de démarrer.

Lancement :
- par jarvis-hidden.vbs (au démarrage de la session) : `pythonw watchdog.py` → surveille en continu ;
- par la tâche planifiée Windows « JarvisGarde » toutes les 10 min : `pythonw watchdog.py --once` → relance si besoin.
Un seul gardien actif à la fois (verrou sur le port 8766).

Règles :
- serveur muet 3 fois de suite (≈ 90 s) → relance de server.py ;
- après une mise à jour, si le serveur ne répond toujours pas 2 min après 2 relances → restauration des fichiers
  sauvegardés par updater (data/update_backup/<version>), version marquée « mauvaise » (jamais réinstallée), relance ;
- tout est écrit dans data/watchdog.log.
"""
import os, sys, json, time, shutil, socket, pathlib, subprocess, urllib.request, datetime

BASE = pathlib.Path(__file__).parent
DATA = BASE / "data"
LOG = DATA / "watchdog.log"
URL = "http://127.0.0.1:8765/api/ping"
PY = pathlib.Path(sys.executable)
PYW = PY.with_name("pythonw.exe") if os.name == "nt" and PY.with_name("pythonw.exe").exists() else PY


def log(msg):
    DATA.mkdir(exist_ok=True)
    line = f"{datetime.datetime.now():%d/%m %H:%M:%S} {msg}\n"
    try:
        if LOG.exists() and LOG.stat().st_size > 2 * 2**20:
            LOG.write_text(LOG.read_text(encoding="utf-8", errors="replace")[-200_000:], encoding="utf-8")
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line)
    except Exception:
        pass


def alive(timeout=20):
    for path in ("/api/ping", "/"):
        try:
            with urllib.request.urlopen("http://127.0.0.1:8765" + path, timeout=timeout) as r:
                if r.status < 500:
                    return True
        except Exception:
            continue
    return False


def port_busy():
    s = socket.socket()
    s.settimeout(1)
    try:
        return s.connect_ex(("127.0.0.1", 8765)) == 0
    finally:
        s.close()


def kill_frozen():
    """Serveur VRAIMENT figé (port occupé, muet ET processeur à ~0 %) : on arrête uniquement server.py.
    Un serveur lent parce que le PC est chargé consomme du processeur : on ne le touche pas
    (sinon boucle arrêt → redémarrage gourmand → PC encore plus chargé, vu le 07/12)."""
    try:
        import psutil
        for c in psutil.net_connections(kind="tcp"):
            if c.laddr and c.laddr.port == 8765 and c.status == psutil.CONN_LISTEN and c.pid:
                pr = psutil.Process(c.pid)
                if not any("server.py" in a for a in pr.cmdline()):
                    continue
                busy = pr.cpu_percent(interval=5)
                if busy > 1:
                    log(f"serveur lent mais actif ({busy:.0f} % processeur) : on le laisse travailler")
                    return False
                pr.kill()
                log(f"serveur figé arrêté (pid {c.pid})")
                return True
    except Exception as e:
        log(f"arrêt du serveur figé impossible : {e}")


def launch():
    flags = 0x00000008 | 0x00000200 if os.name == "nt" else 0   # DETACHED | NEW_GROUP
    out = open(BASE / "jarvis.log", "a", encoding="utf-8")
    subprocess.Popen([str(PYW), "server.py"], cwd=str(BASE), stdout=out, stderr=out, creationflags=flags)
    log("serveur relancé")


def _read(p, d):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return d


def rollback():
    """Restaure les fichiers de la dernière mise à jour (sauvegardés par updater) et bannit cette version."""
    info = _read(DATA / "update_backup" / "last.json", None)
    if not info:
        log("pas de sauvegarde de mise à jour : restauration impossible")
        return False
    bdir = DATA / "update_backup" / info["to"]
    for rel in info.get("files", []):
        src = bdir / rel
        dst = BASE / rel
        try:
            if src.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
            elif dst.exists() and rel in info.get("new", []):
                dst.unlink()   # fichier apparu avec la mauvaise version
        except Exception as e:
            log(f"restauration {rel} : {e}")
    bad = _read(DATA / "bad_versions.json", [])
    if info["to"] not in bad:
        bad.append(info["to"])
    (DATA / "bad_versions.json").write_text(json.dumps(bad), encoding="utf-8")
    if info.get("from"):
        (DATA / "version.txt").write_text(info["from"])
    (DATA / "update_backup" / "last.json").unlink(missing_ok=True)
    log(f"mise à jour {info['to'][:7]} annulée → retour à {str(info.get('from'))[:7]}")
    return True


def recently_updated(minutes=30):
    info = _read(DATA / "update_backup" / "last.json", None)
    return bool(info) and time.time() - info.get("t", 0) < minutes * 60


def heal():
    """Relance ; si une mise à jour récente l'empêche de démarrer, revient en arrière."""
    for attempt in range(2):
        if port_busy() and alive(10):
            return True
        if port_busy():
            if not kill_frozen():
                return False          # occupé à travailler : ce n'est pas une panne
            time.sleep(3)
        if not port_busy():
            launch()
        for _ in range(24):            # jusqu'à 2 min pour démarrer (modèles vocaux lents)
            time.sleep(5)
            if alive():
                log("serveur de nouveau en ligne")
                return True
    if recently_updated() and rollback():
        launch()
        for _ in range(24):
            time.sleep(5)
            if alive():
                log("serveur en ligne après retour en arrière")
                return True
    log("serveur toujours muet : voir jarvis.log")
    return False


def lock():
    """Un seul gardien : il réserve le port 8766."""
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", 8766))
        s.listen(1)
        return s
    except OSError:
        return None


def main():
    once = "--once" in sys.argv
    lk = lock()
    if lk is None:
        return            # un gardien tourne déjà
    if once:
        if not alive():
            heal()
        return
    log("gardien démarré")
    me = pathlib.Path(__file__).stat().st_mtime
    time.sleep(240)            # démarrage de Jarvis (modèles vocaux, index) : on le laisse finir
    misses = 0
    while True:
        try:
            if pathlib.Path(__file__).stat().st_mtime != me:
                log("nouvelle version du gardien : relève")
                return     # la tâche JarvisGarde / le serveur relancent la nouvelle version
        except OSError:
            pass
        if alive():
            misses = 0
        elif not port_busy():
            misses += 3           # plus personne sur le port : vraie panne, on réagit vite
        else:
            misses += 1           # port occupé mais lent : on patiente
        if misses >= 10:          # ≈ 5 min de silence (ou ~1,5 min si le port est libre)
            log("serveur muet : vérification")
            heal()
            misses = 0
            time.sleep(240)
        time.sleep(30)


if __name__ == "__main__":
    main()


def install():
    """Appelé par server.py au démarrage : met en place le gardien (sans droits administrateur).
    - jarvis-hidden.vbs lance le serveur ET le gardien à l'ouverture de session ;
    - tâche planifiée « JarvisGarde » toutes les 10 min (relance même si le gardien a été tué) ;
    - lance le gardien maintenant s'il ne tourne pas."""
    if os.name != "nt":
        return "gardien : Windows seulement"
    msgs = []
    vbs = BASE / "jarvis-hidden.vbs"
    content = ('Set sh = CreateObject("WScript.Shell")\r\n'
               f'sh.CurrentDirectory = "{BASE}"\r\n'
               f'sh.Run """{PYW}"" server.py", 0, False\r\n'
               f'sh.Run """{PYW}"" watchdog.py", 0, False\r\n')
    try:
        if not vbs.exists() or "watchdog.py" not in vbs.read_text(encoding="ascii", errors="ignore"):
            vbs.write_text(content, encoding="ascii", errors="ignore")
            msgs.append("lanceur mis à jour")
    except Exception as e:
        msgs.append(f"lanceur : {e}")
    try:
        q = subprocess.run(["schtasks", "/Query", "/TN", "JarvisGarde"], capture_output=True, timeout=15,
                           creationflags=0x08000000)
        if q.returncode != 0:
            tr = f'"{PYW}" "{BASE / "watchdog.py"}" --once'
            r = subprocess.run(["schtasks", "/Create", "/F", "/SC", "MINUTE", "/MO", "10", "/TN", "JarvisGarde", "/TR", tr],
                               capture_output=True, timeout=20, creationflags=0x08000000)
            msgs.append("tâche JarvisGarde créée" if r.returncode == 0 else
                        "tâche JarvisGarde : " + r.stderr.decode("cp850", "replace")[:120])
    except Exception as e:
        msgs.append(f"tâche planifiée : {e}")
    s = socket.socket()
    if s.connect_ex(("127.0.0.1", 8766)) != 0:   # aucun gardien
        subprocess.Popen([str(PYW), str(BASE / "watchdog.py")], cwd=str(BASE), creationflags=0x00000008 | 0x00000200)
        msgs.append("gardien lancé")
    s.close()
    for m in msgs:
        log(m)
    return " ; ".join(msgs) or "gardien en place"
