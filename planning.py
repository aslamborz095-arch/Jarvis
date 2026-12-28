"""Planning de la semaine : grille horaire lisible, nuits d'un seul tenant ; aperçu, image PNG et PDF. Mise en page calculée ici."""
import html, json, re

from graphique import CLAIR, SOMBRE
from mentale import _coupe

JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
TYPES = {"travail": 0, "sport": 1, "repos": 2, "famille": 4, "perso": 3}
MH, LJ, LH = 27, 138, 54      # hauteur d'une heure, largeur d'un jour, colonne des heures


def heure(x):
    m = re.match(r"\s*(\d{1,2})\s*(?:h|:|heures?)?\s*(\d{2})?\s*$", str(x if x is not None else ""), re.I)
    return int(m[1]) + int(m[2] or 0) / 60 if m and int(m[1]) <= 24 and int(m[2] or 0) < 60 else None


def dit(h):
    h %= 24
    return f"{int(h)} h" + (f" {round(h % 1 * 60):02d}" if round(h % 1 * 60) else "")


def controle(items):
    if isinstance(items, str):
        try:
            items = json.loads(items)
        except ValueError:
            return "Créneaux illisibles : liste d'objets jour, debut, fin, activite, type."
    out = []
    for e in items or []:
        if not isinstance(e, dict):
            return "Chaque créneau a un jour, un début, une fin et une activité."
        j, a, b = str(e.get("jour") or "").strip().lower(), heure(e.get("debut")), heure(e.get("fin"))
        act = re.sub(r"\s+", " ", str(e.get("activite") or "")).strip()[:60]
        if j not in JOURS or a is None or b is None or not act or a == b:
            return f"Créneau illisible : {json.dumps(e, ensure_ascii=False)[:120]}. Jour en toutes lettres, heures comme « 19:00 »."
        ty = str(e.get("type") or "").strip().lower()
        out.append((JOURS.index(j) * 24 + a, JOURS.index(j) * 24 + (b if b > a else b + 24), act[:1].upper() + act[1:], ty if ty in TYPES else "perso"))
    if not 1 <= len(out) <= 60:
        return "Il faut 1 à 60 créneaux."
    out.sort()
    for x, y in zip(out, out[1:]):
        if y[0] < x[1] - 0.01:
            return f"Deux créneaux se chevauchent {JOURS[int(y[0] // 24) % 7]} : « {x[2]} » finit à {dit(x[1])}, « {y[2]} » commence à {dit(y[0])}. Corrige."
    return out


def manque(message, items):
    """« trois nuits et deux entraînements » : le planning doit en contenir autant."""
    from instant import digits
    from toolbox import plain
    x, q = controle(items), digits(plain(re.sub(r"^\[[^\]]*\]", "", message or "")))
    if isinstance(x, str):
        return ""
    mots = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7}
    for motif, nom, n in ((r"nuits?", "nuit(s) de travail", sum(t == "travail" and b % 168 // 24 != a % 168 // 24 and b % 24 > 0 for a, b, _, t in x)),
                          (r"(?:entrainements?|seances?)", "entraînement(s)", sum(t == "sport" for *_, t in x))):
        m = re.search(r"\b(\d|" + "|".join(mots) + r") (?:\w+ )?" + motif + r"\b(?! de repos)", q)
        v = m and (mots.get(m[1]) or int(m[1]))
        if v and v != n:
            return f"Refusé : l'utilisateur veut {v} {nom}, ce planning en a {n}. Corrige les créneaux et rappelle l'outil."
    return ""


def blocs(x):
    """(jour affiché, début, fin, texte, type, suite) ; la journée commence le matin quand une nuit est travaillée : la nuit reste d'un bloc."""
    nuit = any(a // 24 != (b - .01) // 24 for a, b, *_ in x)
    h0 = int(min([7] + [a % 24 for a, *_ in x if a % 24 >= (4 if nuit else 0)])) if nuit else int(min(min(a % 24 for a, *_ in x), 9))
    h1 = h0 + 24 if nuit else int(max(-(-(b - a // 24 * 24) // 1) for a, b, *_ in x))
    h1, out = max(h1, h0 + 8), []
    for a, b, t, ty in x:
        d, suite = a, False
        while d < b - .01:
            j = int((d - h0) // 24)
            f = min(b, j * 24 + h0 + 24)
            out.append((j % 7, d - j * 24, f - j * 24, t, ty, suite, a, b)); d, suite = f, True
    return h0, h1, out


def page(titre, x, t, papier=False):
    e = html.escape
    h0, h1, bs = blocs(x)
    larg, corps = LH + 7 * LJ, []
    for j, d, f, tx, ty, suite, a, b in bs:
        hb = (f - d) * MH - 3
        petit = hb < 48
        n = max(1, int((hb - 4) // 16 if petit else (hb - 8) // 18))
        ls = _coupe(tx + (" (suite)" if suite else ""), LJ - 24, 13 if petit else 14, True)
        if len(ls) > n:      # créneau court : une ligne, coupée proprement au bord
            ls = [" ".join(ls)] if n == 1 else ls[:n - 1] + [" ".join(ls[n - 1:])]
        hor = f"{dit(a)} – {dit(b)}"
        corps.append(f"<div class='b t{TYPES[ty]}{" p" if petit else ""}' title='{e(tx, True)}, {hor}' style='left:{LH + j * LJ + 3}px;width:{LJ - 6}px;top:{(d - h0) * MH + 1:.1f}px;height:{hb:.1f}px'><b>{'</b><b>'.join(e(l) for l in ls)}</b>{f'<span>{hor}</span>' if n > len(ls) and not suite else ''}</div>")
    grille = "".join(f"<i style='top:{(h - h0) * MH}px'></i><u style='top:{(h - h0) * MH}px'>{h % 24} h</u>" for h in range(h0, h1 + 1, 2))
    cols = "".join(f"<s style='left:{LH + j * LJ}px'></s>" for j in range(8))
    listes = "".join(f"<section><h2>{J.capitalize()}</h2>" + ("".join(f"<p class='t{TYPES[ty]}'><b>{e(tx)}</b><span>{dit(a)} – {dit(b)}</span></p>" for a, b, tx, ty in x if a // 24 == j) or "<p class='vide'>Libre</p>") + "</section>" for j, J in enumerate(JOURS))
    haut = (h1 - h0) * MH + 38 * len(_coupe(titre, larg, 26, True)) + 122
    teintes = "".join(f".t{k}{{--k:{c}}}" for k, c in enumerate(t["c"]))
    return larg + 72, haut, f"""<!DOCTYPE html><html lang=fr><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>{e(titre)}</title><style>
@page{{size:A4 landscape;margin:8mm}}*{{box-sizing:border-box;margin:0;padding:0}}html{{scrollbar-width:thin;scrollbar-color:#3a5563 {t['fond']}}}body{{background:{t['fond']};color:{t['encre']};font:14px/18px "Segoe UI",system-ui,sans-serif;padding:30px 36px 26px;max-width:{larg + 72}px;margin:auto;-webkit-print-color-adjust:exact;print-color-adjust:exact}}
h1{{font-size:26px;line-height:38px;font-weight:650;margin-bottom:14px}}{teintes}.jours{{display:grid;grid-template-columns:{LH}px repeat(7,{LJ}px);font-weight:600;font-size:15px;padding-bottom:8px}}.jours span{{text-align:center}}
.g{{position:relative;height:{(h1 - h0) * MH + 1}px;width:{larg}px}}.g i{{position:absolute;left:{LH}px;right:0;height:1px;background:{t['grille']}}}.g u{{position:absolute;left:0;width:{LH - 10}px;text-align:right;text-decoration:none;font-size:13px;line-height:16px;margin-top:-8px;color:{t['doux']};font-variant-numeric:tabular-nums}}.g s{{position:absolute;top:0;bottom:0;width:1px;background:{t['grille']}}}
.b{{position:absolute;border-radius:6px;padding:4px 8px;overflow:hidden;background:color-mix(in srgb,var(--k) 20%,{t['fond']});border:1px solid color-mix(in srgb,var(--k) 55%,{t['fond']})}}.b b{{display:block;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}.p{{padding:1px 7px;font-size:13px;line-height:16px}}.b span{{display:block;font-size:13px;color:color-mix(in srgb,{t['encre']} 78%,{t['fond']})}}
.m{{display:none}}@media print{{body{{zoom:.92;padding:0}}}}@media screen and (max-width:820px){{.jours,.g{{display:none}}body{{padding:18px 16px}}h1{{font-size:22px;line-height:29px}}.m{{display:block}}.m section{{margin-bottom:18px}}.m h2{{font-size:16px;margin-bottom:6px}}.m p{{display:flex;justify-content:space-between;gap:14px;padding:9px 12px;border-radius:6px;margin-bottom:5px;background:color-mix(in srgb,var(--k,{t['axe']}) 18%,{t['fond']});font-size:15px;line-height:21px}}.m span{{white-space:nowrap}}.m .vide{{background:none;padding:2px 0;color:{t['doux']}}}}}
</style></head><body><h1>{e(titre)}</h1><div class=jours><span></span>{"".join(f"<span>{J.capitalize()}</span>" for J in JOURS)}</div><div class=g>{grille}{cols}{"".join(corps)}</div><div class=m>{listes}</div></body></html>"""


def create_week_plan(title: str, items: list):
    import mentale
    x = controle(items)
    if isinstance(x, str):
        return x
    if (faute := mentale.accents(title + str(x))):
        return faute
    titre = title.strip()[:80] or "Planning de la semaine"
    w, h, claire = page(titre, x, CLAIR, True)
    p = mentale.enregistre("Planning " + re.sub(r"(?i)^planning (?:de la |de )?", "", titre), titre, claire, page(titre, x, SOMBRE)[2], w, h)
    return p if isinstance(p, str) else f"Planning créé : {p}"


S = {"type": "string"}
SPECS = [("create_week_plan", "Dessine le planning d'une semaine (emploi du temps, grille horaire du lundi au dimanche), affiché tout de suite, avec image et PDF à imprimer. Respecte exactement le nombre de nuits, de séances et les heures demandés. Après chaque nuit de travail : un créneau de sommeil le matin (type repos), jamais de sport avant la fin de l'après-midi. Nuit : jour où elle commence, fin le lendemain matin. Aucun rendez-vous inventé.",
          {"type": "object", "properties": {"title": S, "items": {"type": "array", "items": {"type": "object", "properties": {
              "jour": {"type": "string", "enum": JOURS}, "debut": {"type": "string", "description": "HH:MM"}, "fin": {"type": "string", "description": "HH:MM, le lendemain si plus petit que le début"},
              "activite": {"type": "string", "description": "2 à 5 mots"}, "type": {"type": "string", "enum": list(TYPES)}}, "required": ["jour", "debut", "fin", "activite", "type"]}}}, "required": ["title", "items"]})]
FUNCS = {"create_week_plan": create_week_plan}
DANGEROUS = set()
