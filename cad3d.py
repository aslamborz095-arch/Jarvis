"""Modèles 3D imprimables (STL / 3MF) décrits en français, pour l'imprimante 3D (Bambu Lab A1, Bambu Studio).

create_3d_model : l'IA écrit le modèle en Python avec la bibliothèque manifold3d (solides, unions, perçages, congés simples),
le code est vérifié (seuls math / numpy / manifold3d autorisés), exécuté dans un processus isolé avec délai,
corrigé une fois en cas d'erreur, puis exporté en STL étanche + aperçu PNG. Documents\\Jarvis\\3D.
"""
import ast, os, pathlib, re, subprocess, sys, tempfile, textwrap, time

ROOT = pathlib.Path.home() / "Documents" / "Jarvis" / "3D"
NOWIN = 0x08000000 if os.name == "nt" else 0
ALLOWED = {"math", "numpy", "manifold3d"}
BANNED = {"open", "exec", "eval", "compile", "__import__", "globals", "locals", "getattr", "setattr", "delattr", "input", "vars", "breakpoint"}

GUIDE = """Écris un script Python qui modélise cet objet pour impression 3D (unités : millimètres, Z vers le haut, pièce posée à plat sur Z=0) :
« {d} »
Règles strictes :
- uniquement : import math ; import numpy as np ; from manifold3d import Manifold, CrossSection
- API : Manifold.cube([x,y,z], center=False) ; Manifold.cylinder(height, radius_low, radius_high=-1, circular_segments=64, center=False) ;
  Manifold.sphere(radius, 64) ; .translate([x,y,z]) ; .rotate([rx,ry,rz]) (degrés) ; .scale([sx,sy,sz]) ; a + b (union) ; a - b (perçage) ;
  a ^ b (intersection) ; Manifold.hull(...) via Manifold.batch_hull([a,b]) ; CrossSection.square([x,y]) / CrossSection.circle(r, 64) /
  CrossSection([[ (x,y), ... ]]) polygone ; cs.extrude(hauteur) ; cs.revolve(64) ; cs + cs, cs - cs, cs.offset(d, CrossSection.JoinType.Round)
- épaisseurs de paroi ≥ 1,6 mm, trous de vis : M3 = Ø 3,4, M4 = Ø 4,5 ; jeu d'emboîtement 0,3 mm ; pas de porte-à-faux > 45° si possible
- la variable finale DOIT s'appeler result (un Manifold), sans rien afficher ni écrire de fichier
Réponds uniquement avec le code."""


def _check(code):
    tree = ast.parse(code)
    for n in ast.walk(tree):
        if isinstance(n, ast.Import) and any(a.name.split(".")[0] not in ALLOWED for a in n.names):
            raise ValueError("import interdit")
        if isinstance(n, ast.ImportFrom) and (n.module or "").split(".")[0] not in ALLOWED:
            raise ValueError("import interdit")
        if isinstance(n, ast.Name) and n.id in BANNED:
            raise ValueError(f"fonction interdite : {n.id}")
        if isinstance(n, ast.Attribute) and n.attr.startswith("__"):
            raise ValueError("attribut interdit")


RUNNER = textwrap.dedent('''
import sys, struct, numpy as np
src = open(sys.argv[1], encoding="utf-8").read()
ns = {}
exec(compile(src, "modele", "exec"), ns)
r = ns["result"]
m = r.to_mesh()
v, t = np.asarray(m.vert_properties)[:, :3], np.asarray(m.tri_verts)
if len(t) == 0:
    raise SystemExit("modèle vide")
v = v - [0, 0, v[:, 2].min()]                       # posé sur le plateau
tri = v[t]
n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); n /= (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)
with open(sys.argv[2], "wb") as f:
    f.write(b"Jarvis STL".ljust(80, b" ")); f.write(struct.pack("<I", len(t)))
    rec = np.zeros(len(t), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]); rec["n"] = n; rec["v"] = tri
    f.write(rec.tobytes())
lo, hi = v.min(0), v.max(0)
print(f"{hi[0]-lo[0]:.1f}x{hi[1]-lo[1]:.1f}x{hi[2]-lo[2]:.1f} mm|{abs(r.volume())/1000:.1f} cm3|{len(t)} triangles")
try:
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
    fig = plt.figure(figsize=(5, 5)); ax = fig.add_subplot(111, projection="3d")
    ax.add_collection3d(Poly3DCollection(tri[:: max(1, len(tri) // 6000)], facecolor="#4a90d9", edgecolor="#1f3b5c", linewidths=0.1))
    c, s = (lo + hi) / 2, (hi - lo).max() / 2
    ax.set_xlim(c[0]-s, c[0]+s); ax.set_ylim(c[1]-s, c[1]+s); ax.set_zlim(0, 2*s); ax.view_init(25, -60); ax.set_axis_off()
    plt.savefig(sys.argv[3], dpi=110, bbox_inches="tight", transparent=True)
except Exception:
    pass
''')


def _code(txt):
    m = re.search(r"```(?:python)?\s*(.*?)```", txt or "", re.S)
    return (m.group(1) if m else txt or "").strip()


def create_3d_model(description: str, name: str = ""):
    import evolve, devices
    devices._need("manifold3d", "manifold3d")
    ROOT.mkdir(parents=True, exist_ok=True)
    import creator
    stem = creator._slug(name or description)[:40]
    out = ROOT / f"{stem}-{time.strftime('%H%M%S')}.stl"
    png = out.with_suffix(".png")
    work = pathlib.Path(tempfile.mkdtemp(prefix="jarvis-3d-"))
    runner = work / "run.py"
    runner.write_text(RUNNER, encoding="utf-8")
    prompt, err = GUIDE.format(d=description), ""
    for attempt in range(3):
        code = _code(evolve._llm(prompt if not err else prompt + f"\n\nTon code précédent a échoué :\n{code}\nErreur : {err}\nCorrige-le.",
                                 3000, fast=False))
        if not code:
            return "Modèle impossible : IA indisponible (quota ?)."
        try:
            _check(code)
        except Exception as e:
            err = f"refusé par la vérification de sécurité : {e}"
            continue
        (work / "modele.py").write_text(code, encoding="utf-8")
        exe = sys.executable.replace("pythonw.exe", "python.exe")
        r = subprocess.run([exe, "-I", "-X", "utf8", str(runner), str(work / "modele.py"), str(out), str(png)], capture_output=True, encoding="utf-8", errors="replace",
                           timeout=120, cwd=work, creationflags=NOWIN)
        if r.returncode == 0 and out.exists():
            (ROOT / f"{out.stem}.py").write_text(f"# {description}\n" + code, encoding="utf-8")   # source modifiable
            dims, vol, tris = (r.stdout.strip().splitlines() or ["?|?|?"])[-1].split("|")
            grams = float(vol.split()[0]) * 1.24 * 0.35 if vol[0].isdigit() else 0   # PLA, remplissage ~15 % + parois
            return (f"Modèle 3D créé : {out}\nTaille {dims}, volume {vol}, ~{grams:.0f} g de PLA estimés, {tris}.\n"
                    f"Aperçu : {png if png.exists() else '—'}\nOuvre le STL dans Bambu Studio pour le trancher. Source modifiable : {out.stem}.py"
                    f"\n(lien téléphone : /api/doc/3D/{out.name})")
        err = (r.stderr or r.stdout).strip().splitlines()[-1][:300] if (r.stderr or r.stdout) else "erreur inconnue"
    return f"Modèle 3D impossible après 3 essais ({err}). Décris l'objet plus simplement (formes, dimensions en mm)."


def models():
    """Modèles STL enregistrés, du plus récent au plus ancien."""
    try:
        return [p.name for p in sorted(ROOT.glob("*.stl"), key=lambda p: -p.stat().st_mtime)[:60]]
    except OSError:
        return []


def save_stl(name, data):
    """Enregistre un STL binaire venu de l'atelier (taille modifiée à la main)."""
    import struct
    import creator
    if len(data) < 134 or len(data) > 80 * 2**20 or 84 + 50 * struct.unpack_from("<I", data, 80)[0] != len(data):
        return "Export refusé : fichier STL invalide ou trop gros."
    ROOT.mkdir(parents=True, exist_ok=True)
    out = ROOT / f"{creator._slug(name)[:50]}-{time.strftime('%H%M%S')}.stl"
    out.write_bytes(data)
    return f"Enregistré : Documents\\Jarvis\\3D\\{out.name}"


def hologram_show(name: str = ""):
    """Ouvre l'atelier holographique sur le PC, sur le modèle demandé (sinon le plus récent)."""
    import urllib.parse, webbrowser
    import toolbox
    ms, words = models(), [w for w in re.findall(r"[a-z0-9]{3,}", toolbox.plain(name))]
    best = max(ms, key=lambda m: sum(w in toolbox.plain(m) for w in words), default="") if words else (ms[0] if ms else "")
    found = best and (not words or any(w in toolbox.plain(best) for w in words))
    webbrowser.open(f"http://127.0.0.1:{os.getenv('PORT', '8765')}/atelier" + ("?f=" + urllib.parse.quote(best) if found else ""))
    return f"Atelier holographique ouvert sur {best}." if found else "Atelier ouvert" + (f" ; aucun modèle « {name} » enregistré." if words else ".")


S = {"type": "string"}
SPECS = [
    ("hologram_show", "Affiche un objet 3D en hologramme sur le PC, à tourner et agrandir avec les mains (atelier holographique). name = modèle voulu.",
     {"type": "object", "properties": {"name": S}}),
    ("create_3d_model", "Crée un modèle 3D imprimable (STL + aperçu) à partir d'une description en français avec dimensions en mm : "
     "support de téléphone, boîte, crochet, pièce de rechange, porte-clés, organiseur… Pour l'imprimante 3D (Bambu Studio).",
     {"type": "object", "properties": {"description": S, "name": S}, "required": ["description"]}),
]
FUNCS = {"create_3d_model": create_3d_model, "hologram_show": hologram_show}
DANGEROUS = set()
