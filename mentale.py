"""Cartes mentales : un sujet, des branches, des idées. Placement calculé ici (rien ne se chevauche), aperçu dans l'interface, image PNG et PDF A4 à imprimer.

create_mindmap : l'IA donne le sujet et les branches ; sur téléphone, la même carte s'affiche en liste.
"""
import html, json, re, time

from graphique import CLAIR, SOMBRE

LIGNE, ECART_IDEE, ECART_BRANCHE, COL = 19, 9, 26, 26


def _larg(t, p=15, gras=False):
    """Largeur approchée d'un texte, un peu large exprès."""
    f = sum(.3 if c in "iljtf.,;:'!|()[] " else .92 if c in "mwMWÀÂÉÈ@%" else .68 if c.isupper() else .56 for c in t)
    return f * p * (1.07 if gras else 1.0) * 1.04


def _coupe(t, maxi, p=15, gras=False):
    out = [""]
    for m in t.split():
        if out[-1] and _larg(out[-1] + " " + m, p, gras) > maxi:
            out.append(m)
        else:
            out[-1] = (out[-1] + " " + m).strip()
    return out[:3] if len(out) <= 3 else out[:2] + [out[2] + "…"]


def controle(branches):
    if isinstance(branches, str):
        try:
            branches = json.loads(branches)
        except ValueError:
            return "Branches illisibles : liste d'objets titre, idees."
    out = []
    for b in branches or []:
        if not isinstance(b, dict) or not str(b.get("titre") or "").strip():
            return "Chaque branche a un titre et une liste d'idées."
        idees = b.get("idees") or []
        idees = [idees] if isinstance(idees, str) else idees
        out.append((str(b["titre"]).strip()[:60], [re.sub(r"\s+", " ", str(x)).strip()[:110] for x in idees if str(x).strip()][:7]))
    if not 2 <= len(out) <= 9:
        return "Il faut 2 à 9 branches, avec 2 à 6 idées courtes chacune."
    return out


def svg(sujet, bs, t, colonne=False):
    e = html.escape
    haut = lambda b: max(len(_coupe(b[0], 190, 17, True)) * 22 + 18, sum(len(_coupe(x, 250)) * LIGNE + ECART_IDEE for x in b[1]) - ECART_IDEE)
    # partage gauche / droite le plus équilibré, dans l'ordre de lecture
    hs = [haut(b) for b in bs]
    k = min(range(1, len(bs)), key=lambda i: abs(sum(hs[:i]) + i * ECART_BRANCHE - sum(hs[i:]) - (len(bs) - i) * ECART_BRANCHE))
    cotes = ((1, list(range(len(bs)))),) if colonne else ((1, list(range(k))), (-1, list(range(k, len(bs)))))      # colonne : tout à droite, pour une fenêtre étroite
    H = max(sum(hs[i] for i in ids) + ECART_BRANCHE * (len(ids) - 1) for _, ids in cotes) + 60
    ls = _coupe(sujet, 130 if colonne else 200, 21, True)
    rw, rh = max(_larg(l, 21, True) for l in ls) + 48, len(ls) * 27 + 30
    bw = {i: max(_larg(l, 17, True) for l in _coupe(bs[i][0], 190, 17, True)) + 30 for i in range(len(bs))}
    iw = {i: max([_larg(l) for x in bs[i][1] for l in _coupe(x, 250)] or [0]) for i in range(len(bs))}
    demi = lambda ids: rw / 2 + 60 + max(bw[i] for i in ids) + 34 + max(iw[i] for i in ids) + 24
    g, d = rw / 2 + 20 if colonne else demi(cotes[1][1]), demi(cotes[0][1])
    W, H = g + d, max(H, rh + 60)
    cx, cy, o, dess = g, H / 2, [], []
    for sens, ids in cotes:
        y = (H - sum(hs[i] for i in ids) - ECART_BRANCHE * (len(ids) - 1)) / 2
        bx = rw / 2 + 60
        large = max(bw[i] for i in ids)
        for i in ids:
            c, m = t["c"][i % len(t["c"])], y + hs[i] / 2
            x0, x1 = cx + sens * rw / 2 * .9, cx + sens * bx
            o.append(f"<path d='M{x0:.0f} {cy:.0f}C{(x0 + x1) / 2:.0f} {cy:.0f} {(x0 + x1) / 2:.0f} {m:.0f} {x1:.0f} {m:.0f}' stroke='{c}' stroke-width='3' fill='none'/>")
            lt = _coupe(bs[i][0], 190, 17, True)
            h = len(lt) * 22 + 14
            dess.append(f"<rect x='{x1 if sens > 0 else x1 - bw[i]:.1f}' y='{m - h / 2:.1f}' width='{bw[i]:.1f}' height='{h}' rx='11' fill='{c}'/>")
            for j, l in enumerate(lt):
                dess.append(f"<text x='{x1 + sens * bw[i] / 2:.1f}' y='{m - h / 2 + 23 + j * 22:.1f}' text-anchor='middle' font-size='17' font-weight='600' fill='#0b1014'>{e(l)}</text>")
            tot = sum(len(_coupe(x, 250)) * LIGNE + ECART_IDEE for x in bs[i][1]) - ECART_IDEE
            yy, xi = m - tot / 2, cx + sens * (bx + large + 34)
            for x in bs[i][1]:
                li = _coupe(x, 250)
                mi, xb = yy + len(li) * LIGNE / 2, x1 + sens * bw[i]
                o.append(f"<path d='M{xb:.0f} {m:.0f}C{(xb + xi) / 2:.0f} {m:.0f} {(xb + xi) / 2:.0f} {mi:.0f} {xi - sens * 7:.0f} {mi:.0f}' stroke='{c}' stroke-width='1.6' fill='none' opacity='.75'/>")
                for j, l in enumerate(li):
                    dess.append(f"<text x='{xi:.1f}' y='{yy + 14.5 + j * LIGNE:.1f}' text-anchor='{'start' if sens > 0 else 'end'}' font-size='15' fill='{t['encre']}'>{e(l)}</text>")
                yy += len(li) * LIGNE + ECART_IDEE
            y += hs[i] + ECART_BRANCHE
    dess.append(f"<rect x='{cx - rw / 2:.1f}' y='{cy - rh / 2:.1f}' width='{rw:.1f}' height='{rh}' rx='{min(24, rh / 2):.0f}' fill='{t['encre']}'/>")
    for j, l in enumerate(ls):
        dess.append(f"<text x='{cx:.1f}' y='{cy - rh / 2 + 37 + j * 27:.1f}' text-anchor='middle' font-size='21' font-weight='650' fill='{t['fond']}'>{e(l)}</text>")
    return W, H, "".join(o + dess)


def page(sujet, bs, t, papier=False):
    W, H, d = svg(sujet, bs, t)
    e = html.escape
    liste = "".join(f"<h2><i style='background:{t['c'][i % len(t['c'])]}'></i>{e(a)}</h2><ul>" + "".join(f"<li>{e(x)}</li>" for x in l) + "</ul>" for i, (a, l) in enumerate(bs))
    if not papier:
        W2, H2, d2 = svg(sujet, bs, t, True)
    dessin = f'<svg class=large viewBox="0 0 {W:.0f} {H:.0f}" role="img" aria-label="Carte mentale : {e(sujet, quote=True)}">{d}</svg>' + ("" if papier else f'<svg class=moyen viewBox="0 0 {W2:.0f} {H2:.0f}" role="img" aria-label="Carte mentale : {e(sujet, quote=True)}">{d2}</svg>')
    return W, H, f"""<!DOCTYPE html><html lang=fr><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>{e(sujet)}</title><style>
@page{{size:A4 landscape;margin:12mm}}*{{box-sizing:border-box;margin:0}}html{{scrollbar-width:thin;scrollbar-color:#3a5563 {t['fond']}}}body{{background:{t['fond']};color:{t['encre']};font:16px/1.45 "Segoe UI",system-ui,sans-serif;-webkit-print-color-adjust:exact;print-color-adjust:exact}}svg{{display:block;font-family:inherit;{'width:100%;height:100vh' if papier else 'width:100%;padding:14px;max-height:max(100vh,520px)'}}}
.liste{{display:none;padding:18px 16px 26px}}h1{{font-size:22px;font-weight:600;line-height:1.25}}h2{{font-size:17px;font-weight:600;margin:20px 0 6px;display:flex;gap:10px;align-items:center}}h2 i{{width:14px;height:14px;border-radius:4px;flex:none}}ul{{padding-left:40px}}li{{margin:4px 0}}
{'' if papier else '.moyen{display:none;max-height:none!important}@media screen and (max-width:980px){.large{display:none}.moyen{display:block}}'}
@media screen and (max-width:540px){{{'' if papier else 'svg.moyen,svg.large{display:none}.liste{display:block}'}}}</style></head><body>{dessin}{'' if papier else f'<div class=liste><h1>{e(sujet)}</h1>{liste}</div>'}</body></html>"""


def enregistre(nom, titre, claire, sombre, w, h):
    """Image PNG et PDF (version claire), aperçu dans l'interface (version sombre). Renvoie le chemin, ou une phrase d'échec."""
    import creator, docmaker, pathlib, shutil, studio, tempfile
    nav = studio.navigateur()
    if not nav:
        return "Dessin impossible : ni Edge ni Chrome sur cet ordinateur."
    d = studio.ROOT / "Visuels"
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{creator._slug(nom)[:60]}-{time.strftime('%Y%m%d-%H%M%S')}.png"
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="jarvis-carte-"))
    try:
        (tmp / "p.html").write_text(claire, encoding="utf-8")
        studio._ouvre(nav, tmp, f"--window-size={max(520, int(w))},{max(400, int(h))}", "--force-device-scale-factor=2", f"--screenshot={tmp / 'p.png'}", (tmp / "p.html").as_uri(), limite=45)
        if not (tmp / "p.png").is_file():
            return "Dessin impossible : le navigateur n'a pas répondu."
        shutil.copyfile(tmp / "p.png", p)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    docmaker.imprime(claire, p.with_suffix(".pdf"))
    studio.APERCUS.mkdir(parents=True, exist_ok=True)
    (studio.APERCUS / f"{p.name}.html").write_text(sombre, encoding="utf-8")
    (studio.APERCUS / f"{p.stem}.titre").write_text(titre, encoding="utf-8")
    return p


SANS = re.compile(r"(?i)\b(?:reseaux?|materiel|pedagog\w*|publicite|seances?|medias?|securite|sante|clientele|videos?|etapes?|prepar(?:er|ation)|strategie|qualite|bouche a|a domicile|evaluer|evaluation|evacuer|evacuation|eviter|eloigner|ecouter|ecarter|etablir|prevenir le personnel medical|medical\w*|"
                  r"immediate?(?:ment)?|necessaires?|reagir|agressivite|equipe de surete|surete|menace elevee|perimetre|telephone|securiser|deposer|declencher|declaration|verifier|reperer|repere|temoins?|decrire|delimiter|different\w*|numero|procedure|controler?|a l'acte|presence|general\w*|creer|creation|realiser|reussi\w*|budget prevu|annee|debut|depenses?|duree|periode|energie|proprietaire|demenage\w*|demarches?|adresse a|ecole|etudes?|idees?|modele|probleme|priorite|activites?|specialite|competences?|experience|benefices?|frequence|region|marche a suivre a)\b")


def accents(texte):
    """L'IA oublie parfois les accents : le dessin est refusé avec les mots en cause, elle recommence."""
    mots = list(dict.fromkeys(m.group(0).lower() for m in SANS.finditer(texte)))
    if len(mots) > 1 or mots and not re.search(r"[éèêàçùôîï]", texte):
        return f"Refusé : les accents manquent ({', '.join(mots[:8])}). Rappelle le même outil avec un français correct, accents compris, et une majuscule au début de chaque idée."


def create_mindmap(topic: str, branches: list):
    bs = controle(branches)
    if isinstance(bs, str):
        return bs
    sujet = topic.strip()[:80] or "Carte mentale"
    if (faute := accents(str(bs))):
        return faute
    bs = [(a[:1].upper() + a[1:], [x[:1].upper() + x[1:] for x in l]) for a, l in bs]
    W, H, claire = page(sujet, bs, CLAIR, True)
    p = enregistre("Carte " + sujet, sujet, claire, page(sujet, bs, SOMBRE)[2], W, H)
    return p if isinstance(p, str) else f"Carte mentale créée : {p}"


S = {"type": "string"}
SPECS = [("create_mindmap", "Dessine une carte mentale (mind map) nette, affichée tout de suite, avec image et PDF à imprimer. Pour organiser un projet, un cours, des idées. 4 à 7 branches, 2 à 5 idées par branche, 2 à 8 mots par idée, concrètes. Rien d'inventé sur l'utilisateur.",
          {"type": "object", "properties": {"topic": S, "branches": {"type": "array", "items": {"type": "object", "properties": {"titre": S, "idees": {"type": "array", "items": S}}, "required": ["titre", "idees"]}}}, "required": ["topic", "branches"]})]
FUNCS = {"create_mindmap": create_mindmap}
DANGEROUS = set()
