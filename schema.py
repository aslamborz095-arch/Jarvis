"""Schémas de procédure : étapes et questions oui / non reliées par des flèches. Mise en page calculée ici, sans code écrit par l'IA."""
import html, json, re

from graphique import CLAIR, SOMBRE
from mentale import _coupe

G, D, T = 380, 250, 96      # colonne principale, colonne des cas à part, flèche entre les deux


def controle(ets):
    if isinstance(ets, str):
        try:
            ets = json.loads(ets)
        except ValueError:
            return "Étapes illisibles : liste d'objets texte, si_oui, si_non."
    out = []
    propre = lambda v, n: (lambda s: s[:1].upper() + s[1:])(re.sub(r"\s+", " ", str(v or "")).strip()[:n])
    for e in ets or []:
        if not isinstance(e, dict) or not propre(e.get("texte"), 9):
            return "Chaque étape a un texte."
        t, oui, non = propre(e["texte"], 150), propre(e.get("si_oui"), 170), propre(e.get("si_non"), 170)
        suite = lambda v: not v or re.match(r"(?i)(?:la )?(?:suite|suivante?|étape suivante|continuer?)\W*$", v)
        if suite(oui) and suite(non) and (oui or non or t.endswith("?")):
            return f"La question « {t} » n'a qu'une issue : si_oui et si_non, l'un vaut « suite » (étape suivante), l'autre dit ce qu'on fait à la place."
        if not suite(oui) and not suite(non):
            return f"La question « {t} » : une des deux réponses doit valoir « suite » et mener à l'étape suivante de la liste. Garde l'autre sur le côté."
        a, vers = (non, "oui") if suite(oui) else (oui, "non")      # deux issues nommées : l'IA inversait « continue_si » (28/12, « signes d'agression : oui → accueil normal »)
        if a and not t.endswith("?"):
            t += " ?"
        out.append((t, vers if a else "", a, bool(a) and e.get("reprend") in (True, "true", "oui")))
    if not 3 <= len(out) <= 16:
        return "Il faut 3 à 16 étapes."
    if out[-1][1]:
        return "Le schéma finit sur une question : ajoute l'étape finale, ce qu'on fait ensuite."
    return out


def page(titre, ets, t, papier=False):
    e, c, h, corps = html.escape, t["c"][0], 0, []
    larg = G + T + D + 72 if any(x[2] for x in ets) else G + 72
    for i, (tx, si, a, rep) in enumerate(ets):
        hb = max(23 * len(_coupe(tx, G - 56, 16, True)) + 30, 21 * len(_coupe(a, D - 40, 15)) + (52 if rep else 26) if a else 0)
        h += hb + 42
        cote = f"<div class=f><b>{'Non' if si == 'oui' else 'Oui'}</b></div><div class=a>{e(a)}{'<small>puis reprendre ci-dessous</small>' if rep else ''}</div>" if a else ""
        cl = "q" if si else "fin" if i == len(ets) - 1 else ""
        corps.append(f"<li><div class='e {cl}'>{e(tx)}</div>{cote}" + (f"<div class=v><b>{si.capitalize()}</b></div>" if si else "<div class=v></div>" if i < len(ets) - 1 else "") + "</li>")
    haut = h + 38 * len(_coupe(titre, larg - 72, 27, True)) + 74
    return larg, haut, f"""<!DOCTYPE html><html lang=fr><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>{e(titre)}</title><style>
@page{{size:A4;margin:12mm}}*{{box-sizing:border-box;margin:0;padding:0}}html{{scrollbar-width:thin;scrollbar-color:#3a5563 {t['fond']}}}body{{background:{t['fond']};color:{t['encre']};font:16px/23px "Segoe UI",system-ui,sans-serif;padding:34px 36px 26px;max-width:{larg}px;margin:auto;-webkit-print-color-adjust:exact;print-color-adjust:exact}}
h1{{font-size:27px;line-height:38px;font-weight:650;margin-bottom:22px;text-wrap:balance}}ol{{list-style:none}}li{{display:grid;grid-template-columns:{G}px {T}px {D}px;align-items:center;break-inside:avoid}}
.e{{border:1.5px solid {t['axe']};border-radius:8px;padding:12px 22px;font-weight:600;text-align:center;text-wrap:balance}}.e{{align-self:stretch;display:flex;align-items:center;justify-content:center}}.q{{border-color:{c};border-width:2px;border-radius:28px}}.fin{{background:{c};border-color:{c};color:{t['fond']}}}
.a{{border-left:3px solid {c};padding:4px 0 4px 14px;font-size:15px;line-height:21px}}small{{display:block;font-size:13px;color:{t['doux']};margin-top:4px}}
.f,.v{{position:relative;font-size:14px}}.f b,.v b{{font-weight:600;color:{t['doux']}}}.f{{height:2px;background:{t['axe']};margin-right:14px}}.f b{{position:absolute;left:0;right:8px;text-align:center;bottom:3px}}.f::after{{content:"";position:absolute;right:0;top:-3px;width:8px;height:8px;border:solid {t['axe']};border-width:2px 2px 0 0;transform:rotate(45deg)}}
.v{{grid-column:1;height:42px}}.v::before{{content:"";position:absolute;left:50%;top:0;bottom:3px;width:2px;margin-left:-1px;background:{t['axe']}}}.v::after{{content:"";position:absolute;left:50%;bottom:4px;width:8px;height:8px;margin-left:-5px;border:solid {t['axe']};border-width:0 2px 2px 0;transform:rotate(45deg)}}.v b{{position:absolute;left:calc(50% + 14px);top:8px}}
@media screen and (max-width:640px){{body{{padding:20px 16px}}h1{{font-size:22px;line-height:30px}}li{{display:block}}.f{{height:auto;background:none;margin:10px 0 0 24px}}.f b{{position:static}}.f::after{{display:none}}.a{{margin:2px 0 0 24px}}}}
</style></head><body><h1>{e(titre)}</h1><ol>{"".join(corps)}</ol></body></html>"""


def create_flowchart(title: str, steps: list):
    import mentale
    ets = controle(steps)
    if isinstance(ets, str):
        return ets
    if (faute := mentale.accents(title + str(ets))):
        return faute
    titre = title.strip()[:90] or "Procédure"
    w, h, claire = page(titre, ets, CLAIR, True)
    p = mentale.enregistre("Schema " + titre, titre, claire, page(titre, ets, SOMBRE)[2], w, h)
    return p if isinstance(p, str) else f"Schéma créé : {p}"


S = {"type": "string"}
SPECS = [("create_flowchart", "Dessine un schéma de procédure (logigramme, arbre de décision, organigramme d'étapes) : étapes de haut en bas, questions oui / non avec le cas à part sur le côté. Affiché tout de suite, avec image et PDF à imprimer. 4 à 12 étapes de 3 à 14 mots, concrètes ; au moins une question quand la procédure dépend d'une situation. Pour chaque question, une seule des deux réponses vaut « suite » : vérifie le sens (« Est-il armé ? » si_oui = « reculer, appeler le 17 », si_non = « suite »). Commence par la première action, pas par une évidence. La dernière étape n'est pas une question. N'invente ni numéro interne, ni nom, ni règle propre à son employeur.",
          {"type": "object", "properties": {"title": S, "steps": {"type": "array", "items": {"type": "object", "properties": {
              "texte": {"type": "string", "description": "L'étape, ou une question fermée finissant par « ? »"},
              "si_oui": {"type": "string", "description": "Question seulement : « suite » si OUI mène à l'étape suivante de la liste, sinon ce qu'on fait quand la réponse est oui"},
              "si_non": {"type": "string", "description": "Question seulement : « suite » si NON mène à l'étape suivante de la liste, sinon ce qu'on fait quand la réponse est non"},
              "reprend": {"type": "boolean", "description": "Vrai si, après le cas à part, on reprend la suite"}}, "required": ["texte"]}}}, "required": ["title", "steps"]})]
FUNCS = {"create_flowchart": create_flowchart}
DANGEROUS = set()
