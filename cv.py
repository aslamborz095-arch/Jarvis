"""CV d'une page, net et sobre : mise en page fixe, PDF et aperçu. Ce que l'utilisateur n'a jamais dit reste un repère à compléter."""
import html, json, re, time


def _connu():
    import creator
    return creator.connu()


def _date(x, connu, sujet):
    """Une année n'est gardée que si l'utilisateur l'a dite dans la même phrase que ce poste ou ce diplôme (« Depuis 2020 » mis sur le mauvais emploi, 28/12)."""
    from toolbox import _stems, plain
    x = str(x or "").strip()[:40]
    cle = set(_stems(sujet)) - {"agent", "depuis"}
    phrases = [p for p in re.split(r"[\n;!?]|\.\s", plain(connu)) if cle and len(cle & set(_stems(p))) >= .6 * len(cle)]
    if not re.search(r"\d{4}", x) and plain(x) not in plain(connu):      # « En cours » inventé
        return ""
    return x if all(any(a in p for p in phrases) for a in re.findall(r"\b(?:19|20)\d\d\b", x)) else ""


def _nom(n, connu):
    """Le nom complet doit avoir été dit ; sinon celui des signatures, jamais le nom du compte Windows."""
    from toolbox import plain
    import verif
    import getpass
    session = {plain(getpass.getuser()), plain(__import__("pathlib").Path.home().name)}
    connu = re.sub(r"[A-Za-z]:\\\S+", " ", connu)      # « C:\\Users\\… » n'est pas une identité
    if len(n.split()) > 1 and not session & set(plain(n).split()) and all(m in plain(connu) for m in plain(n).split()):
        return n
    m = re.search(r"Signature : (\w+ \w+)", " ".join(x[1] for x in verif.MEMOS if isinstance(x[1], str)))
    return m.group(1) if m and plain(n).split()[0] == plain(m.group(1)).split()[0] else "[Prénom et nom]"


def controle(d):
    """Données propres, ou phrase d'erreur. Nationalité, permis, langues et contacts non dits : repères."""
    from toolbox import plain
    con = _connu(); bas = plain(con)
    t = lambda v, n=200: re.sub(r"\s+", " ", re.sub(r"\*\*", "", str(v or ""))).strip()[:n]
    for k in ("experiences", "formations", "competences", "langues"):
        if isinstance(d.get(k), str):
            try:
                d[k] = json.loads(d[k])
            except ValueError:
                d[k] = [x.strip() for x in re.split(r"[;\n]", d[k]) if x.strip()] if k in ("competences", "langues") else []
    if not t(d.get("nom")) or not t(d.get("poste")):
        return "Il faut un nom et le poste visé."
    ex = [{"p": _date(e.get("periode"), con, e.get("poste")) or "[dates]", "t": t(e.get("poste"), 90), "e": t(e.get("employeur"), 90), "l": [t(x, 170) for x in e.get("points") or [] if t(x)][:4]} for e in d.get("experiences") or [] if isinstance(e, dict) and t(e.get("poste"))][:6]
    if not ex:
        return "Il faut au moins une expérience. Demande-la à l'utilisateur."
    if not re.search(r"(?i)coach|entra[îi]n", t(d["poste"]) + " ".join(x["t"] for x in ex)) and re.search(r"(?i)\bcoach (?:sportif|de lutte)\b", con):      # l'IA l'oubliait une fois sur deux
        an = re.search(r"(?i)devenu coach[^.\n]{0,20}\b((?:19|20)\d\d)\b", con)
        ex.append({"p": f"Depuis {an[1]}" if an else "[dates]", "t": "Coach sportif" + (" et de lutte" if re.search(r"(?i)\blutte\b", con) else ""), "e": "à domicile" if re.search(r"(?i)à domicile", con) else "",
                   "l": ["Séances individuelles, adaptées au niveau de chacun"]})
    sp = []
    if re.search(r"(?i)plusieurs fois champion de france", con):
        sp.append("Plusieurs fois champion de France de lutte")
    if (m := re.search(r"P[ôo]le France[^.\n]{0,12}\b((?:19|20)\d\d)\b", con)):
        sp.append(f"Pôle France de lutte ({m[1]})")
    if re.search(r"(?i)arbitre national", con):
        sp.append("Arbitre national de lutte")
    fo = [{"p": _date(e.get("annee"), con, e.get("titre")), "t": t(e.get("titre"), 110), "e": t(e.get("detail"), 110)} for e in d.get("formations") or [] if isinstance(e, dict) and t(e.get("titre")) and not re.search(r"(?i)p[ôo]le france|champion|arbitre", t(e.get("titre")))][:7]
    tel = t(d.get("telephone"), 24); mail = t(d.get("email"), 60)
    dit = lambda v: bool(v) and plain(v) in bas
    lg = [t(x, 50) for x in d.get("langues") or [] if t(x)]
    lg = [x if re.match(r"(?i)fran[çc]ais", x) or plain(re.split(r"[ :(,-]", x)[0]) in bas else "" for x in lg]
    return {"nom": _nom(t(d["nom"], 60), con), "poste": t(d["poste"], 80), "ville": t(d.get("ville"), 50) if dit(t(d.get("ville"), 50)) else "[Ville]",
            "tel": tel if re.sub(r"\D", "", tel)[-9:] and re.sub(r"\D", "", tel)[-9:] in re.sub(r"\D", "", con) else "[Téléphone]", "mail": mail if mail and mail.lower() in con.lower() else "[E-mail]",
            "etat": t(d.get("nationalite"), 60) if dit(t(d.get("nationalite"), 60)) else "[Nationalité, permis de séjour]" if re.search(r"(?i)suisse|gen[èe]ve|vaud|valais|lausanne|sion", con[-1500:] + t(d["poste"])) else "",
            "sp": sp, "profil": re.sub(r"(?i) (?:très )?(?:expérimentée?|qualifiée?|motivée?|dynamique|rigoureu(?:x|se))\b(?! et\b)", "", t(d.get("profil"), 420)), "ex": ex, "fo": fo, "co": [t(x, 70) for x in d.get("competences") or [] if t(x) and not any(plain(t(x)) in plain(f["t"]) for f in fo)][:9], "lg": [x for x in lg if x] or ["Français"]}


def page(v, sombre=False):
    e = lambda x: re.sub(r"(\[[^\]]{2,40}\])", r"<mark>\1</mark>", html.escape(x))
    fond, encre, doux, trait, ac = ("#0a1218", "#eef4f7", "#9fb0b8", "#22323c", "#5cc8f2") if sombre else ("#fff", "#191d20", "#5a666d", "#d5dadd", "#1f5f8b")
    ligne = lambda p, t, s, l=(): f"<div class=l><time>{e(p)}</time><div><h3>{e(t)}{f'<span>, {e(s)}</span>' if s else ''}</h3>{'<ul>' + ''.join(f'<li>{e(x)}</li>' for x in l) + '</ul>' if l else ''}</div></div>"
    contact = " · ".join(e(x) for x in (v["ville"], v["tel"], v["mail"], v["etat"]) if x)
    return f"""<!DOCTYPE html><html lang=fr><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>CV {html.escape(v['nom'])}</title><style{' id=sombre' if sombre else ''}>
@page{{size:A4;margin:16mm 17mm}}*{{box-sizing:border-box;margin:0;padding:0}}html{{scrollbar-width:thin;scrollbar-color:#3a5563 {fond}}}body{{background:{fond};color:{encre};font:10.6pt/1.45 "Segoe UI",system-ui,sans-serif;-webkit-print-color-adjust:exact;print-color-adjust:exact}}
h1{{font-size:25pt;line-height:1.1;font-weight:650;letter-spacing:-.01em}}.p{{font-size:14pt;color:{ac};font-weight:600;margin:3pt 0 7pt}}.c{{color:{doux};padding-bottom:11pt;border-bottom:1.5pt solid {encre}}}.r{{margin:12pt 0 2pt;max-width:78ch}}
h2{{font-size:12pt;font-weight:650;color:{ac};margin:15pt 0 7pt;break-after:avoid}}.l{{display:grid;grid-template-columns:30mm 1fr;gap:0 6mm;margin-bottom:9pt;break-inside:avoid}}time{{color:{doux};font-variant-numeric:tabular-nums}}h3{{font-size:11pt;font-weight:650}}h3 span{{font-weight:400}}
ul{{padding-left:12pt;margin-top:2pt}}li{{margin-bottom:1.5pt}}.k{{columns:2;column-gap:10mm;list-style:none;padding:0}}.k li{{break-inside:avoid;padding:1.5pt 0}}mark{{background:{'#4a3b10' if sombre else '#fff0b8'};color:inherit;padding:0 2pt;border-radius:2pt}}
@media screen{{body{{padding:30px 34px;max-width:820px;margin:auto;font-size:15px}}h1{{font-size:32px}}.p{{font-size:19px}}h2{{font-size:17px}}h3{{font-size:15.5px}}}}@media screen and (max-width:560px){{body{{padding:20px 16px}}.l{{grid-template-columns:1fr}}.k{{columns:1}}}}
</style></head><body><h1>{e(v['nom'])}</h1><p class=p>{e(v['poste'])}</p><p class=c>{contact}</p>{f"<p class=r>{e(v['profil'])}</p>" if v['profil'] else ''}
<h2>Expérience</h2>{''.join(ligne(x['p'], x['t'], x['e'], x['l']) for x in v['ex'])}{'<h2>Formation et diplômes</h2>' + ''.join(ligne(x['p'], x['t'], x['e']) for x in v['fo']) if v['fo'] else ''}
{'<h2>Compétences</h2><ul class=k>' + ''.join(f'<li>{e(x)}</li>' for x in v['co']) + '</ul>' if v['co'] else ''}{'<h2>Sport de haut niveau</h2><ul class=k>' + ''.join(f'<li>{e(x)}</li>' for x in v['sp']) + '</ul>' if v['sp'] else ''}<h2>Langues</h2><p>{e(', '.join(v['lg']))}</p></body></html>"""


def create_cv(nom: str, poste: str, experiences: list, profil: str = "", ville: str = "", telephone: str = "", email: str = "", nationalite: str = "", formations: list = None, competences: list = None, langues: list = None):
    import creator, docmaker, mentale, studio
    v = controle({k: x for k, x in locals().items() if k not in ("creator", "docmaker", "mentale", "studio")})
    if isinstance(v, str):
        return v
    if (faute := mentale.accents(json.dumps(v, ensure_ascii=False))):
        return faute
    studio.ROOT.mkdir(parents=True, exist_ok=True)
    p = studio.ROOT / f"{creator._slug('CV ' + v['nom'] + ' ' + v['poste'])[:55]}-{time.strftime('%Y%m%d-%H%M%S')}.pdf"
    if not docmaker.imprime(page(v), p):
        return "CV impossible : ni Edge ni Chrome n'a pu créer le PDF."
    docmaker.montre(p, page(v, True))
    (studio.APERCUS / f"{p.stem}.titre").write_text(f"CV {v['nom']}, {v['poste']}"[:80], encoding="utf-8")
    vides = list(dict.fromkeys(re.findall(r"<mark>\[([^\]]{2,40})\]", page(v))))
    return f"CV créé : {p}" + (f"\nÀ compléter : {', '.join(x.lower() for x in vides[:8])}. Donnez-moi ces éléments, je le refais." if vides else "")


S = {"type": "string"}
SPECS = [("create_cv", "Crée un CV d'une page, mise en page professionnelle, PDF affiché tout de suite. Seulement des faits connus de l'utilisateur (demande et souvenirs) : aucune date, langue, nationalité, coordonnée ni qualité inventée ; laisse vide ce qui manque. "
          "Expériences de la plus récente à la plus ancienne, 2 à 4 points concrets chacune, verbes d'action. Le métier principal d'abord. Diplômes et titres recopiés mot pour mot depuis les souvenirs, jamais fusionnés, tous cités (diplômes de sport compris). Le coaching est une expérience à part. Profil : deux phrases, sans adjectifs vagues (rigoureux, motivé, expérimenté, dynamique). Suisse : style sobre, diplômes complets.",
          {"type": "object", "properties": {"nom": S, "poste": {"type": "string", "description": "Poste visé"}, "profil": S, "ville": S, "telephone": S, "email": S, "nationalite": S,
              "experiences": {"type": "array", "items": {"type": "object", "properties": {"periode": S, "poste": S, "employeur": S, "points": {"type": "array", "items": S}}, "required": ["poste", "points"]}},
              "formations": {"type": "array", "items": {"type": "object", "properties": {"annee": S, "titre": S, "detail": S}, "required": ["titre"]}}, "competences": {"type": "array", "items": S}, "langues": {"type": "array", "items": S}},
              "required": ["nom", "poste", "experiences"]})]
FUNCS = {"create_cv": create_cv}
DANGEROUS = set()
