"""Fichiers en double : même contenu, noms ou dossiers différents. Lecture seule : ici rien n'est jamais supprimé (31/12)."""
import datetime, hashlib, html, json, os, pathlib, re, threading, time

import diskscan

BASE = pathlib.Path(__file__).parent
FILE = BASE / "data" / "doublons.json"
MIN = 2**20      # sous 1 Mo, le gain ne vaut pas le temps
LIEUX = ("Downloads", "Documents", "Desktop", "Pictures", "Videos", "Music", "OneDrive")
EVITE = {"appdata", "node_modules", ".git", ".venv", "venv", "__pycache__", "apple", "apple computer", "mobilesync", "icloud", "iclouddrive", "icloud drive", "icloudphotos", "icloud photos", "itunes", "sauvegardes"}      # jamais les fichiers Apple
STATE = {"running": False}
_lock = threading.Lock()


def _fichiers(racines):
    vus, n, todo = set(), 0, [str(r) for r in racines if pathlib.Path(r).is_dir()]
    while todo:
        try:
            with os.scandir(todo.pop()) as it:
                for e in it:
                    n += 1
                    if n % 300 == 0:
                        time.sleep(.004)
                    try:
                        if e.is_symlink():
                            continue
                        st = e.stat(follow_symlinks=False)
                        if e.is_dir(follow_symlinks=False):
                            if e.name.lower() not in EVITE and not diskscan._skip(st) and not os.path.exists(os.path.join(e.path, "updater.py")):
                                todo.append(e.path)
                        elif st.st_size >= MIN and not getattr(st, "st_file_attributes", 0) & diskscan.CLOUD and e.path not in vus:
                            vus.add(e.path); yield st.st_size, st.st_mtime, e.path
                    except OSError:
                        continue
        except OSError:
            continue


def _empreinte(p, tout=False):
    h = hashlib.blake2b(digest_size=20)
    try:
        with open(p, "rb") as f:
            if not tout:
                h.update(f.read(65536)); f.seek(-65536, 2); h.update(f.read(65536))
            else:
                while b := f.read(2**20):
                    h.update(b); time.sleep(.002)      # le PC a deux cœurs
    except OSError:
        return None
    return h.hexdigest()


def cherche(racines=None):
    h = pathlib.Path.home()
    par = lambda L, cle: {k: v for k, v in _range(L, cle).items() if k and len(v) > 1}
    t0, out = time.time(), []
    for g in par(_fichiers(racines or [h / x for x in LIEUX]), lambda x: x[0]).values():
        for g2 in par(g, lambda x: _empreinte(x[2])).values():
            for g3 in par(g2, lambda x: _empreinte(x[2], True)).values():
                g3.sort(key=lambda x: x[1])
                out.append({"taille": g3[0][0], "chemins": [x[2] for x in g3]})
    out.sort(key=lambda x: -x["taille"] * (len(x["chemins"]) - 1))
    return {"date": datetime.datetime.now().isoformat(timespec="minutes"), "duree_s": round(time.time() - t0), "groupes": out[:300], "gain": sum(x["taille"] * (len(x["chemins"]) - 1) for x in out), "nombre": len(out)}


def _range(L, cle):
    d = {}
    for x in L:
        d.setdefault(cle(x), []).append(x)
    return d


def page(r):
    import studio
    e = html.escape
    G = "".join(f'<section><h2>{e(pathlib.PureWindowsPath(g["chemins"][0]).name if chr(92) in g["chemins"][0] else pathlib.Path(g["chemins"][0]).name)}</h2><p class="g">{len(g["chemins"])} fois {diskscan.go(g["taille"])}, {diskscan.go(g["taille"] * (len(g["chemins"]) - 1))} en trop</p><ul>'
                + "".join(f"<li>{'<b>Le plus ancien</b> ' if not i else ''}{e(c)}</li>" for i, c in enumerate(g["chemins"])) + "</ul></section>" for g in r["groupes"][:120])
    H = f"""<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Fichiers en double</title><style>
body{{padding:20px 20px 60px}}main{{max-width:860px}}h1{{font-size:clamp(22px,4vw,28px);margin-bottom:6px}}.dit{{color:var(--doux);max-width:66ch;line-height:1.5;margin-bottom:22px}}section{{padding:14px 0;border-top:1px solid color-mix(in srgb,var(--doux) 28%,transparent)}}h2{{font-size:17px;font-weight:600;overflow-wrap:anywhere}}
.g{{color:var(--doux);margin:2px 0 8px;font-variant-numeric:tabular-nums}}ul{{list-style:none;padding:0;margin:0}}li{{font-size:14px;line-height:1.5;overflow-wrap:anywhere;padding:3px 0}}b{{font-weight:600;color:var(--vert);margin-right:6px}}
</style></head><body data-theme="nuit"><main><h1>{diskscan.go(r["gain"])} à récupérer</h1><p class="dit">{r["nombre"]} fichier{"s" if r["nombre"] > 1 else ""} en plusieurs exemplaires au contenu identique. Rien n'a été supprimé : gardez un exemplaire de chaque, mettez les autres à la corbeille vous-même.</p>{G}</main></body></html>"""
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / "Fichiers en double.html"
    p.write_text(studio.avec_kit(H), encoding="utf-8")
    return p


def lance():
    with _lock:
        if STATE["running"]:
            return
        STATE["running"] = True

    def work():
        try:
            r = cherche()
            FILE.parent.mkdir(exist_ok=True)
            FILE.write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
            import wake
            wake.push("notice", text=f"Recherche des doublons finie : {r['nombre']} fichiers en double, {diskscan.go(r['gain'])} à récupérer. Dites « mes doublons »." if r["nombre"] else "Recherche finie : aucun fichier en double de plus de 1 Mo.")
            print(f"[doublons] {r['nombre']} groupes en {r['duree_s']} s", flush=True)
        except Exception as x:
            print(f"[doublons] {type(x).__name__} : {x}", flush=True)
        finally:
            STATE["running"] = False
    threading.Thread(target=work, daemon=True).start()


def duplicates_report(refaire: bool = False):
    try:
        r = json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        r = None
    if refaire or not r or datetime.datetime.now() - datetime.datetime.fromisoformat(r["date"]) > datetime.timedelta(hours=12):
        lance()
        return "Je cherche les fichiers en double dans vos dossiers personnels, sans rien supprimer. Comptez quelques minutes : je vous préviens, monsieur."
    if not r["nombre"]:
        return "Aucun fichier de plus de 1 Mo en double dans vos dossiers personnels, monsieur."
    p = page(r)
    return (f"Page créée : {p}\n{r['nombre']} fichier{'s' if r['nombre'] > 1 else ''} en double, {diskscan.go(r['gain'])} à récupérer. Les plus lourds :\n"
            + "\n".join(f"- {pathlib.PureWindowsPath(g['chemins'][0]).name} : {len(g['chemins'])} fois {diskscan.go(g['taille'])}" for g in r["groupes"][:5]) + "\nRien n'a été supprimé. Dites « mets les doublons à la corbeille » : je vous demanderai votre accord.")


COPIE = re.compile(r"(?i)\(\d+\)|[ _-](?:copie|copy)\b")


def _en_trop(chemins):
    """Copies qu'on peut jeter sans risque : celles de Téléchargements ou du Bureau, ou nommées « (1) », « copie ». Une reste toujours."""
    h = pathlib.Path.home()
    passage = lambda c: any(str(c).startswith(str(h / d) + os.sep) for d in ("Downloads", "Desktop")) or bool(COPIE.search(pathlib.Path(c).stem))
    garde = min(range(len(chemins)), key=lambda i: (passage(chemins[i]), bool(COPIE.search(pathlib.Path(chemins[i]).stem)), i))
    return chemins[garde], [c for i, c in enumerate(chemins) if i != garde and passage(c)]


def duplicates_clean():
    """Après validation à l'écran : copies en trop à la corbeille (récupérables), contenu relu juste avant."""
    import tools
    try:
        r = json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "Je dois d'abord chercher : dites « trouve mes doublons »."
    n, gain, rate = 0, 0, 0
    for g in r["groupes"]:
        garde, trop = _en_trop(g["chemins"])
        e = _empreinte(garde, True) if trop else None
        for c in list(trop):
            if not e or _empreinte(c, True) != e:      # changé ou déplacé depuis la recherche
                continue
            if tools.corbeille(c):
                n += 1; gain += g["taille"]; g["chemins"].remove(c)
            else:
                rate += 1
    r["groupes"] = [g for g in r["groupes"] if len(g["chemins"]) > 1]
    r["nombre"], r["gain"] = len(r["groupes"]), sum(g["taille"] * (len(g["chemins"]) - 1) for g in r["groupes"])
    FILE.write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
    if not n:
        return "Aucune copie mise à la corbeille : celles qui restent sont dans des dossiers rangés, à vous de choisir." + (f" {rate} refusée(s) par Windows." if rate else "")
    return (f"{n} copie{'s' if n > 1 else ''} à la corbeille, soit {diskscan.go(gain)}. Un exemplaire de chaque fichier est gardé. La place se libère quand vous videz la corbeille."
            + (f" Restent {r['nombre']} doublons dans des dossiers rangés : à vous de choisir." if r["nombre"] else "") + (f" {rate} copie(s) refusée(s) par Windows." if rate else ""))


def dit(m=None):
    r = duplicates_report()
    if r.startswith("Page créée : "):
        import brain
        brain._cartes("duplicates_report", r)
        return r.split("\n", 1)[1]
    return r


SPECS = [("duplicates_report", "Fichiers en double (contenu identique) dans les dossiers personnels du PC, et place à récupérer. Lecture seule, ne supprime rien. refaire=true relance la recherche.", {"type": "object", "properties": {"refaire": {"type": "boolean"}}, "required": []}),
         ("duplicates_clean", "Met à la corbeille les copies en trop déjà trouvées par duplicates_report (Téléchargements, Bureau, noms « (1) » ou « copie »), en gardant un exemplaire. Seulement si l'utilisateur demande de nettoyer ses doublons.", {"type": "object", "properties": {}, "required": []})]
FUNCS = {"duplicates_report": duplicates_report, "duplicates_clean": duplicates_clean}
DANGEROUS = {"duplicates_clean"}
