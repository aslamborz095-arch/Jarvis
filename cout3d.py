"""Prix de revient d'une pièce imprimée en 3D : volume lu dans le fichier STL, filament, temps, électricité, prix de vente à viser. Estimation calculée, sans IA (30/12)."""
import re, struct

BOBINE, WATTS, KWH, DEBIT = 18.0, 100, 0.20, 18.0      # € le kilo, puissance moyenne, € le kWh, grammes par heure
MATIERES = {"pla": 1.24, "petg": 1.27, "tpu": 1.21, "abs": 1.04, "asa": 1.07}


def mesure(p):
    """STL binaire → (volume en cm³, surface en cm², dimensions en mm)."""
    import numpy as np
    d = p.read_bytes()
    n = struct.unpack_from("<I", d, 80)[0]
    if len(d) < 84 + 50 * n or not n:
        raise ValueError("STL illisible")
    t = np.frombuffer(d, dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]), count=n, offset=84)["v"].astype("f8")
    c = np.cross(t[:, 1], t[:, 2])
    v = abs(float((t[:, 0] * c).sum()) / 6)
    s = float(np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1).sum()) / 2
    q = t.reshape(-1, 3)
    return v / 1000, s / 100, [round(float(x)) for x in q.max(0) - q.min(0)]


def poids(vol, surf, matiere="pla", rempli=15):
    """Parois et dessus d'environ 0,9 mm, intérieur rempli à 15 %."""
    peau = min(vol, surf * .09)
    return (peau + (vol - peau) * rempli / 100) * MATIERES.get(matiere, 1.24)


def _d(h):
    m = max(1, round(h * 60))
    return f"{m} min" if m < 60 else f"{m // 60} h" + (f" {m % 60:02d}" if m % 60 else "")


def _e(x):
    return f"{x:.2f} €".replace(".", ",")


def print_cost(name="", grams=0, hours=0, spool_price=0, material="pla"):
    """Prix de revient et prix de vente à viser d'une pièce 3D : modèle enregistré (name) ou poids et durée connus."""
    import cad3d
    from toolbox import plain
    g, h, prix, mat = float(grams or 0), float(hours or 0), float(spool_price or 0) or BOBINE, plain(material or "pla")
    mat = mat if mat in MATIERES else "pla"
    tete = f"Pièce de {g:.0f} g" if g else ""
    if not g:
        ms, mots = cad3d.models(), [w for w in re.findall(r"[a-z0-9]{3,}", plain(name)) if w not in ("piece", "modele", "dernier", "derniere", "impression", "objet")]
        best = max(ms, key=lambda m: sum(w in plain(m) for w in mots), default="") if mots else (ms[0] if ms else "")
        if not best or mots and not any(w in plain(best) for w in mots):
            return ("Aucun modèle 3D enregistré" + (f" pour « {name} »" if name else "") + ". Donnez le poids et la durée lus dans Bambu Studio : « combien coûte une pièce de 80 g en 4 h ? »")
        try:
            v, s, dim = mesure(cad3d.ROOT / best)
        except (OSError, ValueError, struct.error):
            return f"Je n'arrive pas à lire {best}. Donnez le poids et la durée lus dans Bambu Studio."
        g = poids(v, s, mat)
        tete = f"{re.sub(r'-[0-9]{4,}$', '', best[:-4]).replace('-', ' ').replace('_', ' ').strip().capitalize()}, {' × '.join(map(str, dim))} mm, environ {g:.0f} g de {mat.upper()}"
    devine = not h
    h = h or .15 + g / DEBIT
    fil, elec, usure, rate = g / 1000 * prix, h * WATTS / 1000 * KWH, h * .10, 0
    rate = (fil + elec) * .08
    rev = fil + elec + usure + rate
    main = 15 / 60 * 15
    vente = max(3, round((rev + main) * 1.3 * 2) / 2)
    return (f"{tete}, {'environ ' if devine else ''}{_d(h)} d'impression.\n\n| Poste | Coût |\n| --- | --- |\n| Filament ({_e(prix)} le kilo) | {_e(fil)} |\n| Électricité | {_e(elec)} |\n| Usure de la machine | {_e(usure)} |\n| Pièces ratées, 8 % | {_e(rate)} |\n| Prix de revient | {_e(rev)} |\n\n"
            f"- Vendue : pas sous {_e(vente)}, hors port, frais du site et cotisations. Compté : un quart d'heure de votre temps à 15 € de l'heure.\n- Le vrai poids et la vraie durée sont dans Bambu Studio, après « Découper ». Redites-les-moi pour un calcul exact.\n"
            f"- Repères : {WATTS} watts, {_e(KWH)} le kWh, remplissage 15 %, sans supports.")


def direct(m):
    q = m.string
    n = lambda r: float(x[1].replace(",", ".")) if (x := re.search(r, q)) else 0
    g, h = n(r"(\d+(?:[.,]\d+)?) ?(?:g|grammes?)\b"), n(r"(\d+(?:[.,]\d+)?) ?(?:h|heures?)\b") + n(r"(\d+) ?(?:min|minutes?|mn)\b") / 60
    if (x := re.search(r"\b\d+ ?h ?(\d{2})\b", q)):
        h = float(re.search(r"(\d+) ?h", q)[1]) + int(x[1]) / 60
    b = n(r"(\d+(?:[.,]\d+)?) ?(?:€|euros?) (?:le kilo|la bobine|le kg)")
    mat = next((k for k in MATIERES if re.search(rf"\b{k}\b", q)), "pla")
    nom = re.search(r"(?:impression|imprimer|piece|modele) (?:3d )?(?:de |du |d'|des )?(?:mon |ma |mes |le |la |les |un |une )?([a-z][a-z' ]{2,40}?)(?: (?:en|de|a|avec) .*)?$", q)
    nom = nom[1] if nom and not g and not re.fullmatch(r"(?:3d|piece.*|en 3d.*|dernier.*|modele.*)", nom[1]) else ""
    return print_cost(nom, g, h, b, mat)


SPECS = [("print_cost", "Prix de revient et prix de vente à viser d'une pièce imprimée en 3D : modèle déjà enregistré (name) ou poids (grams) et durée (hours) donnés par l'utilisateur.",
          {"type": "object", "properties": {"name": {"type": "string"}, "grams": {"type": "number"}, "hours": {"type": "number"}, "spool_price": {"type": "number", "description": "Prix du kilo de filament, s'il est dit"}, "material": {"type": "string", "description": "pla, petg, tpu, abs"}}, "required": []})]
FUNCS = {"print_cost": print_cost}
DANGEROUS = set()
