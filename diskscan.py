"""Qu'est-ce qui prend de la place ? Lecture seule : rien n'est jamais supprimé ici.

Parcourt le disque système en arrière-plan (doucement : PC à 2 cœurs), garde les plus gros dossiers et fichiers dans data/disque.json.
Fichiers iCloud / OneDrive non téléchargés : comptés à zéro, ils n'occupent pas le disque. Liens et jonctions ignorés.
"""
import datetime, json, os, pathlib, shutil, stat, threading, time

BASE = pathlib.Path(__file__).parent
FILE = BASE / "data" / "disque.json"
CLOUD = 0x1000 | 0x40000 | 0x400000            # hors ligne, rappel à l'ouverture, rappel à la lecture
STATE = {"running": False, "error": ""}
_lock = threading.Lock()
# dossiers trop généraux : on descend d'un cran pour dire ce qui pèse vraiment
OPEN = {"users", "appdata", "local", "roaming", "locallow", "packages", "program files", "program files (x86)", "programdata", "documents", "downloads"}


def root():
    return pathlib.Path(os.getenv("SystemDrive", "C:") + "\\") if os.name == "nt" else pathlib.Path.home()


def go(n):
    return f"{n / 2**30:.1f} Go".replace(".", ",") if n >= 2**30 / 10 else f"{n / 2**20:.0f} Mo"


def _skip(st):
    return bool(getattr(st, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)) and stat.S_ISDIR(st.st_mode)


def walk(top, big, pause=0.004):
    """Taille réelle d'un dossier ; les fichiers de plus de 300 Mo sont ajoutés à big."""
    total, todo, n = 0, [str(top)], 0
    while todo:
        try:
            with os.scandir(todo.pop()) as it:
                for e in it:
                    n += 1
                    if n % 400 == 0:
                        time.sleep(pause)          # laisse la main au reste de Jarvis
                    try:
                        if e.is_symlink():
                            continue
                        st = e.stat(follow_symlinks=False)
                        if e.is_dir(follow_symlinks=False):
                            if not _skip(st):
                                todo.append(e.path)
                        elif not getattr(st, "st_file_attributes", 0) & CLOUD:
                            total += st.st_size
                            if st.st_size > 300 * 2**20:
                                big.append((st.st_size, e.path))
                    except OSError:
                        continue
        except OSError:
            continue
    return total


def _groups(top, home):
    """Dossiers à mesurer : ceux du disque, en ouvrant les dossiers trop généraux."""
    out, todo = [], [pathlib.Path(top)]
    while todo:
        d = todo.pop()
        try:
            subs = [e for e in os.scandir(d) if e.is_dir(follow_symlinks=False) and not e.is_symlink() and not _skip(e.stat(follow_symlinks=False))]
        except OSError:
            continue
        for e in subs:
            p = pathlib.Path(e.path)
            (todo if p.name.lower() in OPEN or p == home else out).append(p)
    return out


def scan(top=None, home=None):
    top, home = pathlib.Path(top or root()), pathlib.Path(home or pathlib.Path.home())
    big, sizes, t0 = [], [], time.time()
    for g in _groups(top, home):
        s = walk(g, big)
        if s > 50 * 2**20:
            sizes.append((s, str(g)))
    # fichiers posés directement dans les dossiers ouverts (Téléchargements, racine : pagefile, hiberfil…)
    for d in {top, home, home / "Downloads", home / "Documents", home / "Desktop"}:
        try:
            for e in os.scandir(d):
                if e.is_file(follow_symlinks=False):
                    st = e.stat(follow_symlinks=False)
                    if st.st_size > 300 * 2**20 and not getattr(st, "st_file_attributes", 0) & CLOUD:
                        big.append((st.st_size, e.path))
        except OSError:
            continue
    u = shutil.disk_usage(top)
    r = {"date": datetime.datetime.now().isoformat(timespec="minutes"), "total": u.total, "libre": u.free, "duree_s": round(time.time() - t0),
         "dossiers": [{"taille": s, "chemin": p} for s, p in sorted(sizes, reverse=True)[:40]],
         "fichiers": [{"taille": s, "chemin": p} for s, p in sorted(set(big), reverse=True)[:25]]}
    return r


def refresh():
    """Analyse en arrière-plan ; une seule à la fois."""
    with _lock:
        if STATE["running"]:
            return False
        STATE.update(running=True, error="")

    def work():
        try:
            r = scan()
            FILE.parent.mkdir(exist_ok=True)
            FILE.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"[disque] analyse finie en {r['duree_s']} s", flush=True)
        except Exception as e:
            STATE["error"] = f"{type(e).__name__} : {e}"[:200]
        finally:
            STATE["running"] = False
    threading.Thread(target=work, daemon=True).start()
    return True


def read():
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def plus_gros_fichiers(n=5):
    r = read()
    if not r or not r.get("fichiers"):
        return disk_report()
    return f"Les plus gros fichiers, analyse du {r['date'][8:10]}/{r['date'][5:7]} :\n" + "\n".join(f"- {go(x['taille'])} : {x['chemin']}" for x in r["fichiers"][:n]) + "\npagefile.sys et hiberfil.sys appartiennent à Windows : ne pas les supprimer."


def disk_report(refaire: bool = False):
    """Place occupée sur le disque : plus gros dossiers et fichiers. Lecture seule."""
    r = read()
    vieux = not r or datetime.datetime.now() - datetime.datetime.fromisoformat(r["date"]) > datetime.timedelta(days=1)
    if refaire or vieux:
        refresh()
    if not r:
        u = shutil.disk_usage(root())
        return f"Il reste {go(u.free)} libres sur {go(u.total)}. J'analyse le disque : redemandez-moi dans quelques minutes, monsieur."
    libre = shutil.disk_usage(root()).free
    return (f"Il reste {go(libre)} libres sur {go(r['total'])}. Les plus gros dossiers :\n"
            + "\n".join(f"- {go(x['taille'])} : {x['chemin']}" for x in r["dossiers"][:8])
            + ("\nLes plus gros fichiers :\n" + "\n".join(f"- {go(x['taille'])} : {x['chemin']}" for x in r["fichiers"][:5]) if r["fichiers"] else "")
            + ("\nAnalyse en cours de mise à jour." if STATE["running"] else ""))


SPECS = [("disk_report", "Ce qui prend de la place sur le disque du PC : plus gros dossiers et fichiers (lecture seule, ne supprime rien).",
          {"type": "object", "properties": {"refaire": {"type": "boolean"}}, "required": []})]
FUNCS = {"disk_report": disk_report}
