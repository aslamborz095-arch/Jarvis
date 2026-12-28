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
        if not suite(oui) and not suite(non) and e is ets[-1]:      # dernière question, deux vraies issues : la première devient l'étape finale
            if oui.lower() == non.lower():      # même issue des deux côtés : la question ne sert à rien
                out.append((oui, "", "", False))
                continue
            out += [(t if t.endswith("?") else t + " ?", "oui", non, False), (oui, "", "", False)]
            continue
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
    e = lambda x: re.sub(r"[^\s<>]+-[^\s<>]+", r"<span style='white-space:nowrap'>\g<0></span>", html.escape(x))      # « est-il » jamais coupé en deux
    c, h, corps = t["c"][0], 0, []
    larg = G + T + D + 72 if any(x[2] for x in ets) else G + 72
    for i, (tx, si, a, rep) in enumerate(ets):
        hb = max(23 * len(_coupe(tx, G - 56, 16, True)) + 30, 21 * len(_coupe(a, D - 40, 15)) + (52 if rep else 26) if a else 0)
        h += hb + 42
        cote = f"<div class=f><b>{'Non' if si == 'oui' else 'Oui'}</b></div><div class=a>{e(a)}{'<small>puis reprendre ci-dessous</small>' if rep else ''}</div>" if a else ""
        cl = "q" if si else "fin" if i == len(ets) - 1 else ""
        corps.append(f"<li><div class='e {cl}'><p>{e(tx)}</p></div>{cote}" + (f"<div class=v><b>{si.capitalize()}</b></div>" if si else "<div class=v></div>" if i < len(ets) - 1 else "") + "</li>")
    haut = h + 38 * len(_coupe(titre, larg - 72, 27, True)) + 74
    return larg, haut, f"""<!DOCTYPE html><html lang=fr><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>{html.escape(titre)}</title><style>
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


_q = lambda t, oui, non, reprend=False: {"texte": t, "si_oui": oui, "si_non": non, "reprend": reprend}
_e = lambda t: {"texte": t}
RELUS = {      # sécurité des personnes : étapes relues, jamais laissées à l'IA (28/12 : « Non suspect → ne pas toucher »)
    "colis": (r"\b(?:colis|sac|bagage|objet|paquet|valise)\b.{0,25}\b(?:suspecte?|abandonnee?|oublie)", "Conduite à tenir face à un colis suspect", [
        _e("Ne pas toucher, ne pas déplacer, ne pas ouvrir"), _q("Son propriétaire est-il retrouvé tout de suite ?", "Lever le doute avec lui, puis noter l'incident", "suite"),
        _e("Éloigner tout le monde, sans téléphone ni radio près de l'objet"), _e("Prévenir le PC sécurité depuis un endroit éloigné"), _q("Le 17 est-il déjà prévenu ?", "suite", "Appeler le 17 ou le 112 selon la consigne du site", True),
        _e("Baliser un périmètre, garder l'accès des secours libre"), _e("Accueillir la police : lieu exact, heure, description de l'objet"), _e("Rédiger le rapport, propos et heures exacts")]),
    "agressif": (r"\b(?:agressi\w+|violente?s?|menacante?|enervee?|altercation)\b", "Conduite à tenir face à une personne agressive", [
        _e("Garder deux mètres de distance et une sortie derrière soi"), _q("La personne a-t-elle une arme ?", "Reculer, mettre les autres à l'abri, appeler le 17", "suite"),
        _e("Appeler un collègue en renfort, éloigner le public"), _e("Un seul interlocuteur : voix basse, phrases courtes, mains visibles"), _q("La personne se calme-t-elle ?", "suite", "Rappeler la règle une fois, puis appeler le 17", True),
        _e("L'accompagner au calme et prévenir le soignant ou le responsable"), _e("Noter les faits, l'heure et les témoins")]),
    "feu": (r"\b(?:depart de feu|incendie|debut de feu|feu)\b", "Conduite à tenir face à un départ de feu", [
        _e("Donner l'alarme et faire prévenir le PC sécurité"), _q("Y a-t-il des personnes en danger immédiat ?", "Les éloigner d'abord, sans se mettre en danger", "suite", True),
        _q("Le feu est-il petit, avec une sortie derrière soi ?", "suite", "Fermer la porte, évacuer la zone, appeler le 18 ou le 112"), _e("Attaquer la base des flammes avec l'extincteur adapté"),
        _q("Le feu est-il éteint ?", "suite", "Sortir, fermer la porte, évacuer, appeler le 18"), _e("Surveiller la reprise et accueillir les secours"), _e("Rédiger le rapport")]),
    "voiture": (r"(?=.*\b(?:reparer|garder|reparation)\b)(?=.*\bvendre\b)(?=.*\b(?:voiture|auto|vehicule|polo|coupe)\b)", "Réparer ou vendre ma voiture", [
        _e("Faire chiffrer les réparations par deux garages"), _q("Le devis dépasse-t-il la moitié de la valeur de la voiture ?", "suite", "La réparer et la garder"),
        _q("Roule-t-elle encore en sécurité ?", "suite", "La vendre en l'état à un professionnel, sans la conduire"), _q("D'autres grosses dépenses arrivent-elles (distribution, embrayage, pneus) ?", "suite", "Réparer, puis la garder un ou deux ans"),
        _e("Passer le contrôle technique, puis publier l'annonce"), _e("Vendre : carte grise barrée, certificat de cession, non-gage")]),
    "inconscient": (r"\b(?:inconscient\w*|malaise|arret cardiaque|ne respire (?:pas|plus)|evanoui\w*)", "Conduite à tenir face à une personne qui ne bouge plus", [
        _e("Écarter le danger autour d'elle"), _q("Répond-elle quand on lui parle et qu'on serre sa main ?", "La rassurer, demander ce qui s'est passé, appeler le 15", "suite"),
        _e("Appeler à l'aide, basculer la tête en arrière, écouter 10 secondes"), _q("Respire-t-elle normalement ?", "La mettre sur le côté, appeler le 15, surveiller sa respiration", "suite"),
        _e("Faire appeler le 15 et chercher un défibrillateur"), _e("30 compressions au centre de la poitrine, puis 2 insufflations"), _e("Poser le défibrillateur dès son arrivée, continuer jusqu'aux secours")]),
}


def relu(m):
    """« Fais un schéma de la conduite à tenir face à un colis suspect » : dessiné tout de suite, sans IA."""
    import brain
    for k, (motif, titre, ets) in RELUS.items():
        if re.search(motif, m.string):
            r = create_flowchart(titre, ets)
            brain._cartes("create_flowchart", r)
            f = brain.fichier_cree(r)
            return (f + ("" if k == "voiture" else " Étapes générales : les consignes de votre établissement passent avant.")) if f else r
    return None


S = {"type": "string"}
SPECS = [("create_flowchart", "Dessine un schéma de procédure (logigramme, arbre de décision, organigramme d'étapes) : étapes de haut en bas, questions oui / non avec le cas à part sur le côté. Affiché tout de suite, avec image et PDF à imprimer. 4 à 12 étapes de 3 à 14 mots, concrètes ; au moins une question quand la procédure dépend d'une situation. Pour chaque question, une seule des deux réponses vaut « suite » : vérifie le sens (« Est-il armé ? » si_oui = « reculer, appeler le 17 », si_non = « suite »). Commence par la première action, pas par une évidence. La dernière étape n'est pas une question. N'invente ni numéro interne, ni nom, ni règle propre à son employeur.",
          {"type": "object", "properties": {"title": S, "steps": {"type": "array", "items": {"type": "object", "properties": {
              "texte": {"type": "string", "description": "L'étape, ou une question fermée finissant par « ? »"},
              "si_oui": {"type": "string", "description": "Question seulement : « suite » si OUI mène à l'étape suivante de la liste, sinon ce qu'on fait quand la réponse est oui"},
              "si_non": {"type": "string", "description": "Question seulement : « suite » si NON mène à l'étape suivante de la liste, sinon ce qu'on fait quand la réponse est non"},
              "reprend": {"type": "boolean", "description": "Vrai si, après le cas à part, on reprend la suite"}}, "required": ["texte"]}}}, "required": ["title", "steps"]})]
FUNCS = {"create_flowchart": create_flowchart}
DANGEROUS = set()
