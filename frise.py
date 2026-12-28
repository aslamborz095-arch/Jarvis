"""Frises chronologiques : dates, titres, détails ; aperçu dans l'interface, image PNG et PDF. Mise en page calculée ici, sans code écrit par l'IA."""
import html, json, re

from graphique import CLAIR, SOMBRE
from mentale import _coupe

L = 760


def controle(evs):
    if isinstance(evs, str):
        try:
            evs = json.loads(evs)
        except ValueError:
            return "Étapes illisibles : liste d'objets date, titre, detail."
    out = []
    for e in evs or []:
        if not isinstance(e, dict) or not str(e.get("date") or "").strip() or not str(e.get("titre") or "").strip():
            return "Chaque étape a une date et un titre. Demande ce qui manque à l'utilisateur."
        out.append((str(e["date"]).strip()[:24], str(e["titre"]).strip()[:90], re.sub(r"\s+", " ", str(e.get("detail") or "")).strip()[:220]))
    rac = lambda x: {w[:5] for w in re.findall(r"[a-zà-ÿ]{4,}", x.lower()) if w not in ("dans", "pour", "avec")}
    out = [(d, t, "" if x and len(rac(x) - rac(t)) <= 1 else x) for d, t, x in out]      # « Pôle France : Entrée au Pôle France » n'apprend rien
    if not 2 <= len(out) <= 30:
        return "Il faut 2 à 30 étapes."
    an = [re.search(r"\b(1[0-9]\d\d|20\d\d)\b", d) for d, _, _ in out]
    if all(an) and [int(a[1]) for a in an] != sorted(int(a[1]) for a in an):      # ordre des années respecté, même si l'IA les mélange
        out = [e for _, e in sorted(zip([int(a[1]) for a in an], out), key=lambda x: x[0])]
    return out


def page(titre, evs, t, papier=False):
    e, h, corps = html.escape, 0, []
    gauche = min(190, max(70, max(len(d) for d, _, _ in evs) * 12.5 + 8))
    for i, (d, ti, de) in enumerate(evs):
        c = t["c"][0]
        lt, ld = _coupe(ti, L - gauche - 130, 19, True), _coupe(de, L - gauche - 130, 15.5) if de else []
        h += 27 * len(lt) + 23 * len(ld) + 30
        corps.append(f"<li><time>{e(d)}</time><i style='border-color:{c}'></i><div><h2>{e(ti)}</h2>{f'<p>{e(de)}</p>' if de else ''}</div></li>")
    haut = h + 40 * len(_coupe(titre, L - 80, 28, True)) + 100
    return haut, f"""<!DOCTYPE html><html lang=fr><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>{e(titre)}</title><style>
@page{{size:A4;margin:14mm}}*{{box-sizing:border-box;margin:0;padding:0}}html{{scrollbar-width:thin;scrollbar-color:#3a5563 {t['fond']}}}body{{background:{t['fond']};color:{t['encre']};font:15.5px/1.48 "Segoe UI",system-ui,sans-serif;padding:34px 36px 30px;max-width:{L}px;margin:auto;-webkit-print-color-adjust:exact;print-color-adjust:exact}}
h1{{font-size:28px;line-height:1.3;font-weight:650;margin-bottom:26px;text-wrap:balance}}ol{{list-style:none}}li{{display:grid;grid-template-columns:{gauche:.0f}px 18px 1fr;gap:0 18px;padding-bottom:30px;position:relative;break-inside:avoid}}
li:not(:last-child)::before{{content:"";position:absolute;left:{gauche + 18 + 8:.0f}px;top:20px;bottom:-8px;width:2px;background:{t['axe']}}}time{{font-size:21px;line-height:27px;font-weight:600;text-align:right;font-variant-numeric:tabular-nums}}
i{{width:18px;height:18px;border-radius:50%;border:4px solid;background:{t['fond']};margin-top:5px;position:relative}}h2{{font-size:19px;line-height:27px;font-weight:600}}p{{color:{t['doux']}}}
@media screen and (max-width:540px){{body{{padding:20px 16px}}h1{{font-size:23px;margin-bottom:18px}}li{{grid-template-columns:18px 1fr;gap:0 14px;padding-bottom:24px}}time{{grid-column:2;grid-row:1;text-align:left;font-size:16px;line-height:26px;color:{t['c'][0]}}}i{{grid-column:1;grid-row:1}}li div{{grid-column:2}}li:not(:last-child)::before{{left:8px}}}}
</style></head><body><h1>{e(titre)}</h1><ol>{"".join(corps)}</ol></body></html>"""


def create_timeline(title: str, events: list):
    import mentale
    evs = controle(events)
    if isinstance(evs, str):
        return evs
    if (faute := mentale.accents(title + str(evs))):
        return faute
    titre = title.strip()[:90] or "Frise"
    h, claire = page(titre, evs, CLAIR, True)
    p = mentale.enregistre("Frise " + titre, titre, claire, page(titre, evs, SOMBRE)[1], L, h)
    return p if isinstance(p, str) else f"Frise créée : {p}"


S = {"type": "string"}
SPECS = [("create_timeline", "Dessine une frise chronologique nette (parcours, histoire, étapes d'un projet), affichée tout de suite, avec image et PDF. Seulement les dates et faits donnés par l'utilisateur ou lus dans une source : n'ajoute aucune étape ni détail de ton invention.",
          {"type": "object", "properties": {"title": S, "events": {"type": "array", "items": {"type": "object", "properties": {"date": S, "titre": S, "detail": S}, "required": ["date", "titre"]}}}, "required": ["title", "events"]})]
FUNCS = {"create_timeline": create_timeline}
DANGEROUS = set()
