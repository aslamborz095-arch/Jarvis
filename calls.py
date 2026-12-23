"""Appels téléphoniques depuis le PC via « Lien avec Windows » (Phone Link) relié au téléphone principal en Bluetooth.

call_phone : appelle un numéro ou un contact enregistré (ouvre tel: → Lien avec Windows compose avec le Xiaomi ; le son passe par le PC).
contact_save / contacts_list : petit carnet local (data/contacts.json).
Repli : Redmi par ADB si l'appli Lien avec Windows n'est pas configurée (le Redmi n'a pas de carte SIM : appels WhatsApp seulement).
"""
import json, os, pathlib, re

FILE = pathlib.Path(__file__).parent / "data" / "contacts.json"


def _load():
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _norm_num(n):
    n = re.sub(r"[^\d+]", "", n or "")
    if n.startswith("00"):
        n = "+" + n[2:]
    if re.fullmatch(r"0[1-9]\d{8}", n):   # numéro français
        n = "+33" + n[1:]
    return n


def contact_save(name: str, number: str):
    num = _norm_num(number)
    if len(num) < 6:
        return "Numéro invalide."
    c = _load()
    c[name.strip().lower()] = num
    FILE.parent.mkdir(exist_ok=True)
    FILE.write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")
    return f"Contact enregistré : {name} → {num}"


def contacts_list():
    c = _load()
    return "\n".join(f"- {k} : {v}" for k, v in sorted(c.items())) or "Carnet vide (contact_save)."


def _resolve(target):
    num = _norm_num(target)
    if len(num) >= 6 and not re.search(r"[a-zA-Z]", target):
        return num, target
    c = _load()
    import toolbox
    words = lambda s: set(re.findall(r"[a-z0-9]+", toolbox.plain(s))) - {"mon", "ma", "le", "la", "l", "a", "de"}
    t = words(target)
    exact = [k for k in c if words(k) == t]
    near = exact or [k for k in c if t and (t <= words(k) or words(k) <= t)]   # mots entiers : « Paul » n'appelle pas « Pauline »
    if len(near) == 1:
        return c[near[0]], near[0]
    return None, (f"{target} (plusieurs : {', '.join(near)})" if near else target)


def call_phone(target: str, app: str = "telephone"):
    num, who = _resolve(target)
    if not num:
        return f"« {target} » inconnu. Donne le numéro ou enregistre-le (contact_save). Carnet :\n{contacts_list()}"
    if (app or "").lower().startswith("whats"):
        uri = f"whatsapp://send?phone={num.lstrip('+')}"
        how = "WhatsApp ouvert sur la conversation : appuie sur l'icône d'appel"
    else:
        uri = f"tel:{num}"
        how = "Lien avec Windows compose l'appel via ton téléphone (son sur le PC)"
    if os.name == "nt":
        try:
            os.startfile(uri)
        except OSError:
            return ("Aucune appli d'appel sur le PC. Installe/ouvre « Lien avec Windows » (Phone Link), relie le Xiaomi "
                    "et active « Appels » (Bluetooth). Ensuite je pourrai appeler.")
    return f"Appel vers {who} ({num}) lancé. {how}."


S = {"type": "string"}
SPECS = [
    ("call_phone", "Passe un appel téléphonique depuis le PC (Lien avec Windows + téléphone en Bluetooth) vers un numéro ou un contact "
     "enregistré ; app=whatsapp pour WhatsApp.", {"type": "object", "properties": {"target": S, "app": S}, "required": ["target"]}),
    ("contact_save", "Enregistre un contact (nom → numéro) dans le carnet de Jarvis.",
     {"type": "object", "properties": {"name": S, "number": S}, "required": ["name", "number"]}),
    ("contacts_list", "Liste le carnet de contacts de Jarvis.", {"type": "object", "properties": {}}),
]
FUNCS = {"call_phone": call_phone, "contact_save": contact_save, "contacts_list": contacts_list}
DANGEROUS = {"call_phone"}   # appeler quelqu'un : confirmation à l'écran
