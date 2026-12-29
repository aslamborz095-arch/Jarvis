"""Ce qui concerne la personne (nom, ville, véhicules, cinémas, réponses à elle) : lu dans data/perso.json, sur le PC seulement.
Rien de personnel dans le code : sans ce fichier, Jarvis reste neutre. Lu une fois au démarrage."""
import json, os, pathlib, re, unicodedata

FILE = pathlib.Path(os.getenv("JARVIS_PERSO") or pathlib.Path(__file__).parent / "data" / "perso.json")
try:
    D = json.loads(FILE.read_text(encoding="utf-8"))
    D = D if isinstance(D, dict) else {}
except Exception:
    D = {}


def get(k, defaut=None):
    v = D.get(k)
    return defaut if v in (None, "") else v


def plain(s):
    return "".join(c for c in unicodedata.normalize("NFD", str(s).lower()) if unicodedata.category(c) != "Mn")


PRENOM, NOM, VILLE = str(get("prenom", "")).strip(), str(get("nom", "")).strip(), str(get("ville", "")).strip()
COMPLET = f"{PRENOM} {NOM}".strip() or "[Prénom et nom]"
QUI = PRENOM or "l'utilisateur"
DE = ("d'" if plain(QUI)[:1] in "aeiouyh" else "de ") + QUI if PRENOM else "de l'utilisateur"
RIEN = "aucun-mot-enregistre"      # une branche de motif qui ne correspond à rien


def rx(motif):
    """§T : mots de son téléphone, §M : de sa moto, §A : de ses voitures, §V : sa ville. Vides, ils ne correspondent à rien."""
    return motif.replace("§M", get("mots_moto", RIEN)).replace("§A", get("mots_auto", RIEN)).replace("§T", get("mots_telephone", RIEN)).replace("§V", re.escape(plain(VILLE)) if VILLE else RIEN)
