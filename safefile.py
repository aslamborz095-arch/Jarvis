"""Données protégées contre les coupures de courant.

- install() : tout fichier de data/ (et .env) écrit par Path.write_text passe par un fichier temporaire puis un remplacement d'un coup ;
  l'ancienne version est gardée en .bak. Avant, une coupure pendant l'écriture laissait un fichier vide ou plein de zéros.
- repair() : au démarrage, avant le chargement des modules : fichier abîmé → remis depuis .bak, sinon depuis la sauvegarde du jour.
- backup() : data/sauvegardes/AAAA-MM-JJ.zip (réglages, mémoire, compétences), 10 jours gardés.
"""
import datetime, json, os, pathlib, shutil, threading, time, zipfile

BASE = pathlib.Path(__file__).parent
DATA, SAVES = BASE / "data", BASE / "data" / "sauvegardes"
STATE = {"repaired": [], "lost": []}
_orig = pathlib.Path.write_text
_lock = threading.RLock()


def ok(p):
    """Fichier lisible ? (vide, plein de zéros ou JSON cassé = abîmé)"""
    try:
        b = p.read_bytes()
        if not b.strip(b"\0 \r\n\t"):
            return False
        if p.name.removesuffix(".bak").endswith(".json"):
            json.loads(b.decode("utf-8"))
        return b"\0" not in b[:4096]
    except (OSError, ValueError):
        return False


def _mine(p):
    try:
        q = pathlib.Path(os.path.abspath(p))
        return q == BASE / ".env" or (DATA in q.parents and not {"update_backup", "essais", "sauvegardes"} & set(q.relative_to(DATA).parts))
    except (OSError, ValueError):
        return False


def _write_text(self, data, encoding=None, errors=None, newline=None):
    if not _mine(self):
        return _orig(self, data, encoding=encoding, errors=errors, newline=newline)
    with _lock:
        tmp = self.with_name(f"{self.name}.{os.getpid()}.tmp")
        with open(tmp, "w", encoding=encoding, errors=errors, newline=newline) as f:
            n = f.write(data)
            f.flush()
            os.fsync(f.fileno())
        bak = self.with_name(self.name + ".bak")
        try:
            if self.suffix != ".txt" and self.exists() and (not bak.exists() or time.time() - bak.stat().st_mtime > 600) and ok(self):
                shutil.copyfile(self, bak)
        except OSError:
            pass
        for i in range(12):   # Windows refuse de remplacer un fichier qu'un autre fil est en train de lire
            try:
                os.replace(tmp, self)
                return n
            except PermissionError:
                time.sleep(0.05 * (i + 1))
        tmp.unlink(missing_ok=True)
        return _orig(self, data, encoding=encoding, errors=errors, newline=newline)


def install():
    pathlib.Path.write_text = _write_text


def _files():
    out = [BASE / ".env"] if (BASE / ".env").exists() else []
    if DATA.exists():
        out += [*DATA.glob("*.json"), *DATA.glob("skills/*.py"), *DATA.glob("evolution/*.json")]
    return out


def repair():
    for p in _files():
        if ok(p):
            continue
        done = False
        bak = p.with_name(p.name + ".bak")
        if bak.exists() and ok(bak):
            shutil.copyfile(bak, p); done = True
        elif p.name != ".env" and SAVES.exists():
            for z in sorted(SAVES.glob("*.zip"), reverse=True):
                try:
                    b = zipfile.ZipFile(z).read(p.relative_to(DATA).as_posix())
                    p.write_bytes(b); done = ok(p)
                    if done:
                        break
                except (KeyError, OSError, zipfile.BadZipFile):
                    continue
        if not done and p.name != ".env":
            try:
                p.replace(p.with_name(p.name + ".abime"))   # mis de côté : le module repart de zéro au lieu de planter
            except OSError:
                pass
        STATE["repaired" if done else "lost"].append(p.name)
    if STATE["repaired"] or STATE["lost"]:
        print(f"[données] remis en état : {STATE['repaired']} ; perdus : {STATE['lost']}", flush=True)


def backup():
    SAVES.mkdir(parents=True, exist_ok=True)
    f = SAVES / f"{datetime.date.today().isoformat()}.zip"
    if f.exists():
        return str(f)
    tmp = f.with_suffix(".part")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for p in _files() + [DATA / "archive.jsonl"]:
            if p.name != ".env" and p.exists() and p.stat().st_size < 50 * 2**20 and ok(p):   # les clés ne sont pas copiées
                z.write(p, p.relative_to(DATA).as_posix())
    os.replace(tmp, f)
    for old in sorted(SAVES.glob("20*.zip"))[:-10]:
        old.unlink()
    return str(f)


def start():
    def loop():
        time.sleep(600)
        while True:
            try:
                backup()
            except Exception as e:
                print(f"[données] sauvegarde : {e}", flush=True)
            time.sleep(6 * 3600)
    threading.Thread(target=loop, daemon=True).start()
