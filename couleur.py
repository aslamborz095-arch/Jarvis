"""Couleur de l'interface, gardée sur le PC et commune à tous les appareils (30/12). Le dessin est dans static/couleur.js."""
import json, pathlib

FICHIER = pathlib.Path(__file__).resolve().parent / "data" / "couleur.json"
NOMS = {"bleu": "bleu", "or": "or", "dore": "or", "jaune": "or", "rouge": "rouge", "violet": "violet", "mauve": "violet", "vert": "vert", "rose": "rose", "blanc": "blanc", "blanche": "blanc", "bleue": "bleu", "verte": "vert", "violette": "violet", "doree": "or",
        "d'origine": "bleu", "normale": "bleu", "de base": "bleu", "par defaut": "bleu"}


def lire():
    try:
        n = json.loads(FICHIER.read_text(encoding="utf-8")).get("nom")
        return n if n in NOMS.values() else "bleu"
    except (OSError, ValueError, AttributeError):
        return "bleu"


def interface_color(color):
    """Change la couleur de l'interface."""
    import brain
    from toolbox import plain
    n = NOMS.get(plain(str(color or "")).strip())
    if not n:
        return "Couleurs possibles, monsieur : bleu, or, rouge, violet, vert, rose, blanc."
    if getattr(brain._TLS, "essai", None) is None:
        FICHIER.parent.mkdir(parents=True, exist_ok=True)
        FICHIER.write_text(json.dumps({"nom": n}), encoding="utf-8")
    return f"Interface en {n}, monsieur." + ("" if n == "bleu" else " « Remets la couleur d'origine » pour revenir au bleu.")


SPECS = [("interface_color", "Change la couleur de l'interface de Jarvis : bleu, or, rouge, violet, vert, rose, blanc.", {"type": "object", "properties": {"color": {"type": "string"}}, "required": ["color"]})]
FUNCS = {"interface_color": interface_color}
DANGEROUS = set()
