"""Papiers du quotidien : rapport d'incident (Word, à compléter) et reçu de paiement (PDF)."""
import datetime, html, re, time

MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()


def _jour(d=None):
    d = d or datetime.date.today()
    return f"{'1er' if d.day == 1 else d.day} {MOIS[d.month - 1]} {d.year}"


def _heures(txt):
    """Une heure que l'utilisateur n'a pas dite n'entre pas dans un rapport."""
    import creator
    dem = getattr(creator.CONNU, "t", "")
    if not dem:
        return txt
    cle = lambda h, m: (int(h), int(m or 0))
    dites = {cle(*x) for x in re.findall(r"\b(\d{1,2}) ?[hH:] ?(\d\d)?", dem)}
    return re.sub(r"\b(\d{1,2}) ?[hH:] ?(\d\d)?\b", lambda m: m.group(0) if cle(m[1], m[2]) in dites else "[heure]", txt)


def _prouve(txt):
    """Morceaux de phrase que rien dans le récit ne soutient : retirés (« et de quitter les lieux », jamais dit, 28/12)."""
    import creator
    from toolbox import _stems
    dem = set(_stems(getattr(creator.CONNU, "t", "")))
    if not dem:
        return txt
    vague = {"indivi", "visite", "person", "patien", "homme", "femme", "demand", "alors", "ensuit", "heure"}
    bons = []
    for m in re.split(r"(\s+et\s+(?=d[e']|j'|l'|a |il |elle |lui )|,\s+)", txt):
        mots = set(_stems(m)) - vague
        if re.fullmatch(r"\s+et\s+|,\s+", m):
            bons.append(m)
        elif not mots or len(mots & dem) >= .5 * len(mots):
            bons.append(m)
        elif bons and re.fullmatch(r"\s+et\s+|,\s+", bons[-1]):
            bons.pop()
    r = re.sub(r"^(?:\s+et\s+|,\s+)", "", "".join(bons)).strip()
    return r[:1].upper() + r[1:]


def create_incident_report(type_incident: str = "", date: str = "", heure: str = "", lieu: str = "", faits: list = None, actions: list = None, personnes: list = None, temoins: str = "", consequences: str = "", suites: str = "", prevenus: str = ""):
    import contrat, docmaker, mentale
    t = lambda x, n=400: _heures(re.sub(r"\s+", " ", str(x or "")).strip())[:n]
    l = lambda x: [t(y) for y in ([x] if isinstance(x, str) else x or []) if t(y)][:12]
    type_incident = re.sub(r"(?i)\s*\b(?:agressi(?:f|ve)|violente?|ivre|alcoolisée?|dangereu(?:x|se)|menaçante?)\b", "", str(type_incident or "")).strip()      # un jugement n'est pas un fait
    import creator
    from toolbox import _stems, plain
    heure = re.sub(r"^(\d{1,2}):(\d\d)$", r"\1 h \2", str(heure or "").strip())
    import creator
    q = plain(getattr(creator.CONNU, "q", "") or getattr(creator.CONNU, "t", "")) if getattr(creator.CONNU, "t", "") else ""
    auj = datetime.date.today()
    if q:      # la date : seulement si le récit la donne (l'IA mettait celle du jour, fausse après minuit)
        j = re.search(r"\ble (\d{1,2})(?:er)? (" + "|".join(plain(x) for x in MOIS) + r")\b", q)
        date = (f"{j[1]} {next(x for x in MOIS if plain(x) == j[2])} {auj.year}" if j else _jour(auj - datetime.timedelta(1)) if re.search(r"\bhier\b", q) and not re.search(r"avant[- ]hier", q)
                else _jour() if re.search(r"aujourd'?hui|ce (?:matin|soir|midi)|cet apres[- ]midi", q) else "")
    faits, actions = ([x for x in l(y) if not re.search(r"\[\w+ \d\d/\d\d/\d{4}|^\W*(?:rédige|écris|fais)\b.{0,30}\brapport\b", x, re.I)] for y in (faits, actions))      # la demande elle-même n'est pas un fait
    brut = l(faits) + l(actions)
    f, a, p = [x for x in map(_prouve, l(faits)) if x], [x for x in map(_prouve, l(actions)) if x], l(personnes)
    perdu = [x for x in brut if len(_prouve(x)) < .7 * len(x)]
    recit = re.sub(r"^\s*[^:]{0,80}\brapport\b[^:]{0,60} : ", "", re.sub(r"\[[^\]]*\]", " ", getattr(creator.CONNU, "q", "") if getattr(creator.CONNU, "t", "") else ""))      # ni la date du message, ni « rédige un rapport : »
    racines = lambda x: {w[:4] for w in _stems(x)} - {"alor", "ensu", "puis", "apre", "vers", "cett", "nuit", "soir", "mati", "fait"}
    dit = racines(" ".join(map(str, f + a + p + [type_incident, lieu, suites, consequences, temoins, prevenus])))
    for x in re.split(r"[,.;]|\bpuis\b|\bensuite\b", recit):      # rien de raconté ne disparaît (« il m'a insulté » oublié, 29/12)
        x = x.strip()
        if racines(x) and not racines(x) & dit and not re.search(r"\b(?:fais|mets|redige|ecris|ajoute|merci|rapport|word|pdf|stp)\b", plain(x)):
            f.append(x[:1].upper() + x[1:])
    for h, mn in re.findall(r"\b(\d{1,2}) ?[hH:] ?(\d\d)?\b", recit):      # une heure racontée doit se retrouver dans le rapport (« parti à 23 h 30 », 29/12)
        vu = re.search(rf"\b0?{int(h)} ?[hH:] ?{mn or '(?!\\d)'}", " ".join(f + a + [str(heure), str(suites), str(consequences)]))
        if not vu:
            m = re.search(rf"[^,.;]*\b{h} ?[hH:] ?{mn}[^,.;]*", recit)
            if m:
                f.append(m[0].strip()[:1].upper() + m[0].strip()[1:])
    consequences, suites, prevenus = (_prouve(t(", ".join(map(str, x)) if isinstance(x, list) else re.sub(r"^\[['\"](.*)['\"]\]$", r"\1", str(x)))) if x else "" for x in (consequences, suites, prevenus))
    if (faute := mentale.accents(" ".join(f + a))):
        return faute
    puces = lambda x, vide: "\n".join(f"{i}. {y}" for i, y in enumerate(x or vide, 1))
    qui = contrat.signataire()
    texte = f"""| Élément | Information |
|---|---|
| Nature | {t(type_incident, 90) or '[agression verbale, vol, intrusion, dégradation…]'} |
| Date et heure | {t(date, 40) or '[date]'}, {t(heure, 20) or '[heure]'} |
| Lieu précis | {t(lieu, 90) or '[service, couloir, porte]'} |
| Rédacteur | {qui}, agent de sûreté, [matricule] |
| Rédigé le | {_jour()}, [heure] |

## Personnes concernées
{puces(p, ['[Personne en cause : tenue, taille, signes visibles, identité si connue]', '[Victime : fonction, initiales]'])}

## Faits, dans l'ordre
{puces(f, ["[À … h …, j'ai vu ou entendu…]", '[Paroles exactes entre guillemets]', '[Gestes, déplacements]'])}

## Mesures prises
{puces(a, ["[Ce que j'ai dit et fait, à quelle heure]", '[Renfort, mise à distance, zone sécurisée]'])}

## Personnes prévenues
{t(prevenus) or '[Cadre de santé, administrateur de garde, police : nom et heure]'}

## Conséquences
{t(consequences) or '[Blessure, arrêt des soins, dégât matériel ; ou « aucune »]'}

## Témoins et preuves
{t(temoins) or '[Noms et fonctions des témoins. Caméra : numéro et créneau à conserver]'}

## Suites
{t(suites) or '[Plainte, certificat médical, déclaration interne, consigne transmise à la relève]'}

Je certifie l'exactitude des faits rapportés ci-dessus, dont j'ai été témoin direct sauf mention contraire.

[signature]
{qui}
"""
    r = docmaker.create_document(f"Rapport d'incident {datetime.date.today():%d-%m-%Y}", texte, "docx")
    vides = [n for n, v in (("date", date), ("heure", heure), ("lieu", lieu), ("faits", f), ("mesures prises", a), ("personnes prévenues", prevenus), ("témoins", temoins)) if not v]
    r = re.sub(r"\.? ?À compléter : [^\n]*", "", r) + (f"\nÀ compléter : {', '.join(vides)}." if vides else "")
    if perdu:
        r += "\nRetiré, car absent de votre récit : " + " ; ".join(x[:90] for x in perdu[:3]) + "."
    return r + "\nPatients et visiteurs : initiales seulement, sauf besoin de la police. Relisez les heures avant de signer." if "créé" in r else r


U = "zéro un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize".split()
D = {2: "vingt", 3: "trente", 4: "quarante", 5: "cinquante", 6: "soixante", 7: "soixante", 8: "quatre-vingt", 9: "quatre-vingt"}


def lettres(n):
    if n < 17:
        return U[n]
    if n < 20:
        return "dix-" + U[n - 10]
    if n < 100:
        d, u = divmod(n, 10)
        if d in (7, 9):
            u += 10
        if u == 0:
            return D[d] + ("s" if d == 8 else "")
        return D[d] + (" et " if u in (1, 11) and d < 8 else "-") + lettres(u)
    if n < 1000:
        c, r = divmod(n, 100)
        return ("" if c == 1 else U[c] + " ") + "cent" + ("s" if c > 1 and not r else "") + (" " + lettres(r) if r else "")
    m, r = divmod(n, 1000)
    return ("" if m == 1 else re.sub(r"(cent|vingt)s$", r"\1", lettres(m)) + " ") + "mille" + (" " + lettres(r) if r else "")


def create_receipt(montant: float, motif: str, client: str = "", mode: str = "", date: str = ""):
    import billing, contrat, creator, docmaker, studio
    x = billing.nombre(montant)
    if not x or x <= 0 or x >= 1_000_000:
        return "Montant du reçu illisible. Demande-le à l'utilisateur."
    e = lambda s: re.sub(r"(\[[^\]]{2,40}\])", r"<mark>\1</mark>", html.escape(str(s)))
    eu, ce = int(x), round((x - int(x)) * 100)
    mots = f"{lettres(eu)} euro{'s' if eu > 1 else ''}" + (f" et {lettres(ce)} centimes" if ce else "")
    moi = billing._lit("emetteur.json", {})
    qui = moi.get("name") or contrat.signataire()
    adr = moi.get("address") or "[adresse]"; sir = moi.get("siren")
    lig = [("Reçu de", client.strip()[:60] or "[nom du client]"), ("La somme de", mots[0].upper() + mots[1:]), ("Pour", re.sub(r"\s+", " ", motif).strip()[:140]), ("Payé", mode.strip()[:40] or "[espèces, virement, chèque]"), ("Le", date.strip()[:40] or _jour())]
    page = lambda sombre: f"""<!DOCTYPE html><html lang=fr><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Reçu</title><style{' id=sombre' if sombre else ''}>
@page{{size:A5 landscape;margin:13mm 15mm}}*{{box-sizing:border-box;margin:0}}html{{background:{'#0a1218' if sombre else '#fff'}}}body{{color:{'#eef4f7' if sombre else '#191d20'};font:11.5pt/1.5 "Segoe UI",system-ui,sans-serif;-webkit-print-color-adjust:exact;print-color-adjust:exact}}
header{{display:flex;justify-content:space-between;align-items:baseline;gap:20px;border-bottom:1.5pt solid currentColor;padding-bottom:9pt}}h1{{font-size:24pt;font-weight:650;line-height:1.1}}.m{{font-size:24pt;font-weight:650;font-variant-numeric:tabular-nums;white-space:nowrap;color:{'#5cc8f2' if sombre else '#1f5f8b'}}}
dl{{display:grid;grid-template-columns:32mm 1fr;gap:6pt 0;margin:14pt 0 16pt}}dt{{color:{'#9fb0b8' if sombre else '#5a666d'}}}dd{{margin:0;font-weight:500}}footer{{display:flex;justify-content:space-between;gap:20px}}footer p:last-child{{min-width:50mm;color:{'#9fb0b8' if sombre else '#5a666d'}}}
mark{{background:{'#4a3b10' if sombre else '#fff0b8'};color:inherit;padding:0 2pt;border-radius:2pt}}@media screen{{body{{padding:28px 32px;max-width:760px;margin:auto}}}}@media screen and (max-width:520px){{body{{padding:18px 16px}}dl{{grid-template-columns:1fr;gap:0}}dd{{margin-bottom:8pt}}footer{{flex-direction:column}}}}
</style></head><body><header><h1>Reçu de paiement</h1><span class=m>{billing.eur(x)}</span></header><dl>{''.join(f'<dt>{a}</dt><dd>{e(b)}</dd>' for a, b in lig)}</dl><footer><p>{e(qui)}<br>{e(adr)}{f'<br>SIREN {e(sir)}' if sir else ''}</p><p>Signature</p></footer></body></html>"""
    studio.ROOT.mkdir(parents=True, exist_ok=True)
    p = studio.ROOT / f"Recu-{creator._slug(client or 'client')[:25]}-{time.strftime('%Y%m%d-%H%M%S')}.pdf"
    if not docmaker.imprime(page(False), p):
        return "Reçu impossible : ni Edge ni Chrome n'a pu créer le PDF."
    docmaker.montre(p, page(True))
    (studio.APERCUS / f"{p.stem}.titre").write_text(f"Reçu de {billing.eur(x)}" + (f", {client.strip()[:40]}" if client.strip() else ""), encoding="utf-8")
    vides = [n for n, v in (("nom du client", client), ("moyen de paiement", mode)) if not v.strip()] + (["votre adresse"] if adr.startswith("[") else [])
    return f"Reçu créé : {p}" + (f"\nÀ compléter : {', '.join(vides)}." if vides else "") + "\nUn reçu ne remplace pas une facture : client professionnel, faites une facture."


def recu_direct(m):
    """« Fais-moi un reçu de 40 euros pour une séance de coaching payée en espèces » : sans IA."""
    import brain, instant
    q = re.sub(r"\s+", " ", instant._RAW[0]).strip(" .!")
    x = re.search(r"(?i)\breçu\b.{0,40}?\b(\d+(?:[.,]\d\d?)?) ?(?:€|euros?)", q)
    pour = re.search(r"(?i)(?:€|euros?)\s+(?:pour|concernant) (.+)$", q)
    if not x or not pour:
        return None
    motif = pour[1]
    mo = re.search(r"(?i),? ?(?:payée?s? |réglée?s? )?(?:en |par )(espèces|liquide|virement|chèque|carte)\b", motif)
    motif = (motif[:mo.start()] + motif[mo.end():]).strip(" ,") if mo else motif
    cl = re.search(r"\b(?:à|de|pour) ((?:M\.|Mme|Monsieur|Madame) [A-ZÀ-Ý][\w'-]+|[A-ZÀ-Ý][a-zà-ÿ'-]+(?: [A-ZÀ-Ý][\w'-]+)+)$", motif)
    if cl:
        motif = motif[:cl.start()].strip(" ,")
    if len(motif) < 4:
        return None
    r = create_receipt(x[1], motif[0].upper() + motif[1:], cl[1] if cl else "", {"liquide": "En espèces", "espèces": "En espèces", "virement": "Par virement", "chèque": "Par chèque", "carte": "Par carte"}.get(mo[1].lower(), "") if mo else "")
    brain._cartes("create_receipt", r)
    return brain.fichier_cree(r) or r


def create_label(destinataire: str = "", adresse: str = "", expediteur: str = "", adresse_expediteur: str = "", mention: str = ""):
    """Étiquette de colis A6 paysage : destinataire très lisible, expéditeur discret."""
    import billing, contrat, creator, docmaker, studio
    if destinataire.strip() and all(m in contrat.signataire().lower() for m in destinataire.lower().split()) and not adresse.strip():
        destinataire = ""      # l'IA mettait l'utilisateur comme destinataire
    e = lambda x: re.sub(r"(\[[^\]]{2,40}\])", r"<mark>\1</mark>", "<br>".join(html.escape(y.strip()) for y in re.split(r"\n|(?<=[A-Za-zà-ÿ]),\s*(?=\d{4,5}\b)", str(x)) if y.strip()))
    moi = billing._lit("emetteur.json", {})
    dn, da = destinataire.strip()[:60] or "[Nom du destinataire]", adresse.strip()[:200] or "[Numéro et rue]\n[Code postal] [VILLE]\n[Pays, si étranger]"
    en, ea = expediteur.strip()[:60] or moi.get("name") or contrat.signataire(), adresse_expediteur.strip()[:200] or moi.get("address") or "[Votre adresse]"
    page = lambda sombre: f"""<!DOCTYPE html><html lang=fr><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Étiquette</title><style{' id=sombre' if sombre else ''}>@page{{size:148mm 105mm;margin:8mm}}*{{box-sizing:border-box;margin:0}}
html{{background:{'#0a1218' if sombre else '#fff'}}}body{{font:12pt/1.4 "Segoe UI",Arial,sans-serif;color:#000;-webkit-print-color-adjust:exact;print-color-adjust:exact}}main{{background:#fff;width:132mm;height:88mm;padding:5mm;border:1pt solid #000;display:flex;flex-direction:column;justify-content:space-between}}
.d{{margin-left:18mm;font-size:17pt;line-height:1.32}}.d b{{display:block;font-size:20pt}}.t{{font-size:10pt}}.x{{font-size:10.5pt;line-height:1.35}}.b{{display:flex;justify-content:space-between;align-items:flex-end;gap:8mm}}.f{{font-weight:700;font-size:15pt;border:1.5pt solid #000;padding:1mm 3mm}}mark{{background:#fff0b8;color:inherit}}@media screen{{body{{padding:24px}}}}
</style></head><body><main><p class=x><span class=t>Expéditeur</span><br>{e(en)}<br>{e(ea)}</p><div class=d><span class=t>Destinataire</span><b>{e(dn)}</b>{e(da)}</div><div class=b><span></span>{f'<span class=f>{html.escape(mention.strip()[:20].upper())}</span>' if mention.strip() else ''}</div></main></body></html>"""
    studio.ROOT.mkdir(parents=True, exist_ok=True)
    p = studio.ROOT / f"Etiquette-{creator._slug(destinataire or 'colis')[:25]}-{time.strftime('%Y%m%d-%H%M%S')}.pdf"
    if not docmaker.imprime(page(False), p):
        return "Étiquette impossible : ni Edge ni Chrome n'a pu créer le PDF."
    docmaker.montre(p, page(True))
    (studio.APERCUS / f"{p.stem}.titre").write_text("Étiquette de colis" + (f", {destinataire.strip()[:40]}" if destinataire.strip() else ""), encoding="utf-8")
    vides = [n for n, v in (("destinataire", destinataire), ("son adresse", adresse)) if not v.strip()] + (["votre adresse"] if ea.startswith("[") else [])
    return f"Étiquette créée : {p}" + (f"\nÀ compléter : {', '.join(vides)}. Donnez-les moi, je la refais." if vides else "")


def etiquette_vide(m):
    import brain
    r = create_label()
    brain._cartes("create_label", r)
    return brain.fichier_cree(r) or r


def rapport_vide(m):
    import brain, creator
    creator.CONNU.t = ""
    r = create_incident_report()
    brain._cartes("create_incident_report", r)
    return (brain.fichier_cree(r) + " Modèle à remplir. Ou racontez-moi ce qui s'est passé, avec les heures : je le rédige.") if brain.fichier_cree(r) else r


S = {"type": "string"}; A = {"type": "array", "items": S}
SPECS = [("create_incident_report", "Rédige un rapport d'incident de sûreté (Word) à partir du récit de l'utilisateur. Style neutre, première personne, passé composé, un fait par ligne avec son heure, paroles exactes entre guillemets. Uniquement ce qui est raconté : aucune heure, nom, geste ou conséquence ajoutés, aucun jugement (« agressif », « ivre ») : décris ce qui a été vu. Nature : terme neutre (« Agression verbale », « Captation d'images »). Chaque action commence par « J'ai ». Insulte rapportée : entre guillemets. Une personne présente (collègue) va dans temoins. Ce qui manque reste vide.",
          {"type": "object", "properties": {"type_incident": S, "date": S, "heure": S, "lieu": S, "faits": A, "actions": A, "personnes": A, "temoins": S, "consequences": S, "suites": S, "prevenus": S}, "required": ["type_incident", "faits"]}),
         ("create_receipt", "Crée un reçu de paiement en PDF (somme reçue d'un client ou d'un particulier). Montant, client et mode de paiement seulement s'ils sont donnés.",
          {"type": "object", "properties": {"montant": {"type": "number"}, "motif": S, "client": S, "mode": S, "date": S}, "required": ["montant", "motif"]})]
SPECS.append(("create_label", "Crée une étiquette d'adresse de colis (A6, PDF à imprimer). Adresses seulement si l'utilisateur les donne. mention = FRAGILE par exemple.",
              {"type": "object", "properties": {"destinataire": S, "adresse": {"type": "string", "description": "Rue, puis code postal et ville, sur des lignes séparées"}, "expediteur": S, "adresse_expediteur": S, "mention": S}, "required": ["destinataire", "adresse"]}))
FUNCS = {"create_label": create_label, "create_incident_report": create_incident_report, "create_receipt": create_receipt}
DANGEROUS = set()
