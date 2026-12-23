"""Atelier de code de Jarvis (comme l'outil d'analyse de Claude) : exécute du Python pour calculer, analyser
des données, faire des graphiques — dans un bac à sable.

Sécurité (pas de validation demandée car rien ne sort du bac à sable) :
- imports limités à une liste blanche (calcul, données, graphiques, lecture/écriture de documents) ;
- aucun accès réseau, système, processus, suppression ; open() seulement sur des chemins relatifs sans « .. » ;
- processus séparé `python -I`, dossier de travail data/codebox/<id>, 60 s maximum, sortie tronquée à 6 000 caractères.
Les fichiers créés (graphique .png, tableau .xlsx, .csv…) sont copiés dans Documents\\Jarvis et leur chemin est rendu.
"""
import ast, re, os, sys, time, uuid, shutil, pathlib, subprocess

BASE = pathlib.Path(__file__).parent
WORK = BASE / "data" / "codebox"
ALLOWED = {"math", "cmath", "statistics", "random", "datetime", "time", "calendar", "json", "csv", "re", "string",
           "collections", "itertools", "functools", "operator", "decimal", "fractions", "textwrap", "unicodedata",
           "dataclasses", "typing", "heapq", "bisect", "pprint", "io", "base64", "hashlib", "uuid", "copy", "enum",
           "numpy", "pandas", "matplotlib", "openpyxl", "docx", "pptx", "pypdf", "PIL", "fpdf", "zoneinfo"}
BANNED_NAMES = {"eval", "exec", "compile", "__import__", "globals", "locals", "vars", "getattr", "setattr", "delattr",
                "breakpoint", "input", "exit", "quit"}
BANNED_ATTRS = {"system", "popen", "remove", "unlink", "rmdir", "rmtree", "rename", "replace", "chmod", "kill",
                "spawn", "fork", "startfile", "__subclasses__", "__globals__", "__builtins__", "__code__", "read_sql",
                "to_sql", "read_html", "urlopen"}


def docs_dir():
    d = pathlib.Path.home() / "Documents" / "Jarvis"
    d.mkdir(parents=True, exist_ok=True)
    return d


def check(code):
    """Refuse tout ce qui pourrait sortir du bac à sable. Renvoie None si le code est sûr, sinon la raison."""
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return f"erreur de syntaxe ligne {e.lineno} : {e.msg}"
    for n in ast.walk(tree):
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            mods = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ""]
            for m in mods:
                if m.split(".")[0] not in ALLOWED:
                    return f"module « {m} » non autorisé dans l'atelier"
        elif isinstance(n, ast.Name) and n.id in BANNED_NAMES:
            return f"« {n.id} » non autorisé"
        elif isinstance(n, ast.Attribute) and (n.attr in BANNED_ATTRS or n.attr.startswith("__")):
            return f"« .{n.attr} » non autorisé"
        elif isinstance(n, ast.Constant) and isinstance(n.value, str):
            v = n.value.strip().replace("\\", "/")
            if re.match(r"^[a-zA-Z]:/|^/|^//|^~", v) or "../" in v or v == ".." or re.match(r"^(https?|ftp|file)://", v, re.I):
                return "chemins absolus, « .. » et liens internet interdits : seulement des fichiers du dossier de travail"
        elif isinstance(n, ast.Call) and getattr(n.func, "id", "") == "open" and n.args:
            a = n.args[0]
            if not (isinstance(a, ast.Constant) and isinstance(a.value, str)):
                return "open() seulement avec un nom de fichier écrit en clair"
            p = a.value.replace("\\", "/")
            if p.startswith("/") or ":" in p or ".." in p:
                return "open() seulement sur des fichiers du dossier de travail"
    return None


HEADER = ("import matplotlib\nmatplotlib.use('Agg')\n" "import warnings\nwarnings.filterwarnings('ignore')\n")


def python_run(code: str, inputs: str = ""):
    """Exécute du Python dans le bac à sable. inputs = chemins de fichiers (séparés par ;) à copier dans le dossier de travail."""
    why = check(code)
    if why:
        return f"Refusé : {why}. Utilise seulement le calcul, les données et les graphiques, avec des fichiers du dossier de travail."
    job = WORK / (time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4])
    job.mkdir(parents=True, exist_ok=True)
    for p in [x.strip() for x in inputs.split(";") if x.strip()]:
        try:
            import tools
            src = pathlib.Path(tools._path(p)) if hasattr(tools, "_path") else pathlib.Path(p)
            shutil.copy2(src, job / src.name)
        except Exception as e:
            return f"Fichier d'entrée introuvable : {p} ({e})"
    uses_plt = "matplotlib" in code or "plt." in code
    (job / "main.py").write_text((HEADER if uses_plt else "") + code, encoding="utf-8")
    before = set(os.listdir(job))
    env = {k: v for k, v in os.environ.items() if k.upper() in ("PATH", "SYSTEMROOT", "TEMP", "TMP", "USERPROFILE", "HOME", "LOCALAPPDATA", "APPDATA")}
    env["MPLBACKEND"] = "Agg"
    env["PYTHONIOENCODING"] = "utf-8"
    try:
        r = subprocess.run([sys.executable, "-I", "-X", "utf8", "main.py"], cwd=str(job), capture_output=True, timeout=60, env=env,
                           creationflags=0x08000000 if os.name == "nt" else 0)
        out = (r.stdout.decode("utf-8", "replace") + ("\n" + r.stderr.decode("utf-8", "replace")[-1500:] if r.returncode else "")).strip()
    except subprocess.TimeoutExpired:
        out = "Arrêté : plus de 60 secondes."
    made = [f for f in os.listdir(job) if f not in before and f != "main.py"]
    saved = []
    for f in made:
        dst = docs_dir() / f
        if dst.exists():
            dst = docs_dir() / f"{dst.stem}-{uuid.uuid4().hex[:4]}{dst.suffix}"
        shutil.copy2(job / f, dst)
        saved.append(str(dst))
    if len(out) > 6000:
        out = out[:3000] + "\n…\n" + out[-2500:]
    res = out or "(aucune sortie : utilise print() pour afficher les résultats)"
    if saved:
        res += "\nFichiers créés : " + " ; ".join(saved)
    return res


S = {"type": "string"}
SPECS = [("python_run", "Exécute du code Python (bac à sable) pour calculer, analyser des données (pandas, numpy), faire des graphiques "
          "(matplotlib → plt.savefig('graphique.png')) ou des tableaux. print() pour afficher. inputs = fichiers à analyser (séparés par ;). "
          "Les fichiers créés sont rangés dans Documents\\Jarvis.",
          {"type": "object", "properties": {"code": S, "inputs": S}, "required": ["code"]})]
FUNCS = {"python_run": python_run}
DANGEROUS = set()
