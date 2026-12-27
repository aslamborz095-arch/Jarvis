"""Devis et factures de la micro-entreprise : PDF mis en page, numéros qui se suivent, total de l'année.

facture_create : devis ou facture ; sans SIREN ou adresse, simple BROUILLON sans numéro (un numéro de facture ne se perd jamais).
facture_profil : coordonnées de l'entreprise, données une fois. factures_list : tout, avec le total de l'année. facture_payee : règlement reçu.
Mentions relues le 27/12/2026 sur justice.fr (documents commerciaux de la micro-entreprise). TVA : nouvelle référence depuis le 01/09/2026, l'ancienne (293 B) tolérée jusqu'au 31/12/2027.
"""
import datetime, html, json, pathlib, re, threading

DATA = pathlib.Path(__file__).parent / "data"
_LOCK = threading.Lock()
TVA = "TVA non applicable, art. L. 223 et s. du code des impositions sur les biens et services (CIBS)"


def _lit(nom, vide):
    try:
        return json.loads((DATA / nom).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return vide


def _ecrit(nom, x):
    DATA.mkdir(exist_ok=True)
    (DATA / nom).write_text(json.dumps(x, ensure_ascii=False, indent=1), encoding="utf-8")


def eur(x):
    return f"{x:,.2f}".replace(",", " ").replace(".", ",") + " €"


def nombre(x):
    if isinstance(x, (int, float)):
        return float(x)
    t = re.sub(r"[^\d,.\-]", "", str(x or "")).replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


def lignes(brut):
    """[{designation, quantite, prix}] vérifié, ou un message d'erreur."""
    if isinstance(brut, str):
        try:
            brut = json.loads(brut)
        except ValueError:
            return "Lignes illisibles : donne une liste d'objets designation, quantite, prix."
    out = []
    for l in brut if isinstance(brut, list) else []:
        d, q, p = str((l or {}).get("designation") or "").strip(), nombre(l.get("quantite", 1)), nombre(l.get("prix"))
        if not d or p is None or q is None or q <= 0 or p < 0:
            return f"Ligne incomplète : « {d or '?'} ». Demande à l'utilisateur la quantité et le prix unitaire."
        out.append({"designation": d, "quantite": q, "prix": p})
    return out or "Aucune ligne : demande ce qui est vendu, la quantité et le prix unitaire."


def _html(doc, moi):
    h, fact = (lambda x: html.escape(str(x or ""))), doc["type"] == "facture"
    total = sum(l["quantite"] * l["prix"] for l in doc["lignes"])
    qte = lambda q: f"{q:g}".replace(".", ",")
    jour = lambda s: datetime.date.fromisoformat(s).strftime("%d/%m/%Y")
    titre = "Facture" if fact else "Devis"
    moi_l = [moi.get("nom") and moi["nom"] + " EI" or "[votre nom] EI", moi.get("adresse") or "[votre adresse]", "SIREN " + (moi.get("siren") or "[numéro SIREN]"), moi.get("telephone"), moi.get("email")]
    bas = [TVA]
    if fact:
        bas += ["Escompte pour paiement anticipé : néant.", "Retard de paiement : pénalités au taux d'intérêt légal multiplié par trois" + (", et indemnité forfaitaire de 40 € pour frais de recouvrement." if doc.get("pro") else ".")]
    else:
        bas += [f"Devis valable jusqu'au {jour(doc['echeance'])}."]
    infos = [("Date", jour(doc["date"]))] + ([("Prestation", h(doc["prestation"]))] if doc.get("prestation") else []) + ([("À régler avant le", jour(doc["echeance"]))] if fact else [])
    rows = "".join(f"<tr><td>{h(l['designation'])}</td><td class=n>{qte(l['quantite'])}</td><td class=n>{eur(l['prix'])}</td><td class=n>{eur(l['quantite'] * l['prix'])}</td></tr>" for l in doc["lignes"])
    accord = "" if fact else "<div class=accord><p>Bon pour accord</p><p class=doux>Date et signature du client</p></div>"
    return f"""<!DOCTYPE html><html lang=fr><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>{titre} {h(doc.get('numero'))}</title><style>
@page{{size:A4;margin:20mm 20mm 18mm}}*{{box-sizing:border-box}}html{{scrollbar-width:thin;scrollbar-color:#3a5563 #0a1218}}body{{margin:0;color:#1b2422;font:10.6pt/1.5 "Segoe UI",Calibri,system-ui,sans-serif;-webkit-print-color-adjust:exact;print-color-adjust:exact}}
@media screen{{body{{background:#0a1218;padding:18px}}main{{max-width:820px;margin:auto;background:#fff;padding:7% 8%;border-radius:8px}}}}
p{{margin:0}}.haut{{display:flex;flex-wrap:wrap;justify-content:space-between;gap:14pt 24pt;border-bottom:2.5pt solid #1F5F52;padding-bottom:16pt}}h1{{font-size:27pt;font-weight:650;line-height:1.1;margin:0;letter-spacing:-.01em}}.num{{font-size:12pt;color:#1F5F52;font-weight:600}}.doux{{color:#5d6a66}}
.brouillon{{display:inline-block;margin-top:6pt;padding:3pt 9pt;background:#f7e3c5;color:#6b4208;border-radius:4pt;font-weight:600}}.qui{{display:flex;flex-wrap:wrap;gap:18pt 60pt;margin:18pt 0 20pt}}.qui b{{display:block;margin-bottom:2pt}}
table{{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}}th{{background:#1F5F52;color:#fff;text-align:left;font-weight:600}}td,th{{padding:7pt 9pt;border-bottom:.6pt solid #d5dcd8;vertical-align:top}}tr{{break-inside:avoid}}.n{{text-align:right;white-space:nowrap}}
.tot{{display:flex;justify-content:flex-end;gap:26pt;align-items:baseline;margin:14pt 9pt 26pt 0;font-size:15pt;font-weight:650}}.tot span{{font-size:11pt;font-weight:400;color:#5d6a66}}.bas{{font-size:9.2pt;color:#5d6a66;border-top:.6pt solid #d5dcd8;padding-top:9pt;break-inside:avoid}}.accord{{margin:0 0 26pt auto;width:62mm;height:32mm;border:.8pt solid #b9c4bf;border-radius:4pt;padding:7pt 9pt;break-inside:avoid}}
</style></head><body><main><div class=haut><div><h1>{titre}</h1>{f'<p class=num>N° {h(doc["numero"])}</p>' if doc.get("numero") else '<p class=brouillon>Brouillon, sans numéro</p>'}</div><div>{''.join(f'<p><span class=doux>{a} :</span> {b}</p>' for a, b in infos)}</div></div>
<div class=qui><div>{''.join(f'<p>{"<b>" + h(x) + "</b>" if i == 0 else h(x)}</p>' for i, x in enumerate([y for z in moi_l if z for y in str(z).splitlines()]))}</div><div><p class=doux>Client</p><p><b>{h(doc['client'])}</b></p>{''.join(f'<p>{h(x)}</p>' for x in str(doc.get('client_adresse') or '[adresse du client]').splitlines())}</div></div>
<table><thead><tr><th>Désignation</th><th class=n>Quantité</th><th class=n>Prix unitaire</th><th class=n>Montant</th></tr></thead><tbody>{rows}</tbody></table>
<div class=tot><span>{'Total à payer' if fact else 'Total'}</span>{eur(total)}</div>{f'<p style="margin-bottom:20pt">{h(doc["note"])}</p>' if doc.get('note') else ''}{accord}<div class=bas>{''.join(f'<p>{x}</p>' for x in bas)}</div></main></body></html>"""


def facture_create(client: str = "", items=None, kind: str = "facture", client_address: str = "", service_date: str = "", due_days: int = 30, professional: bool = False, note: str = "", from_quote: str = ""):
    import docmaker, studio
    reg = _lit("factures.json", [])
    if from_quote:
        d = next((x for x in reversed(reg) if x["type"] == "devis" and x["numero"].lower() == from_quote.strip().lower()), None)
        if not d:
            return f"Devis {from_quote} introuvable. factures_list donne la liste."
        client, items, client_address, kind, professional = client or d["client"], items or d["lignes"], client_address or d.get("client_adresse", ""), "facture", professional or d.get("pro", False)
    if not str(client).strip():
        return "Client manquant : demande son nom à l'utilisateur."
    ls = lignes(items)
    if isinstance(ls, str):
        return ls
    fact = not re.match(r"(?i)devis|quote", kind or "")
    moi = _lit("emetteur.json", {})
    today = datetime.date.today()
    try:
        n = max(0, min(int(due_days or 30), 60))
    except (TypeError, ValueError):
        n = 30
    doc = {"type": "facture" if fact else "devis", "client": str(client).strip(), "client_adresse": str(client_address or "").strip(), "lignes": ls, "date": today.isoformat(), "prestation": str(service_date or "").strip(),
           "echeance": (today + datetime.timedelta(days=n)).isoformat(), "pro": bool(professional), "note": str(note or "").strip()}
    manque = [t for k, t in (("nom", "votre nom"), ("adresse", "votre adresse"), ("siren", "votre SIREN")) if not moi.get(k)] + ([] if doc["client_adresse"] or not fact else ["adresse du client"])
    d = studio.ROOT / "Factures"
    d.mkdir(parents=True, exist_ok=True)
    with _LOCK:
        reg = _lit("factures.json", [])
        if not manque:
            pre = f"{'F' if fact else 'D'}-{today.year}-"
            doc["numero"] = pre + f"{max([int(x['numero'].rsplit('-', 1)[1]) for x in reg if x['numero'].startswith(pre)] or [0]) + 1:03d}"
        qui = re.sub(r'[<>:"/\\|?*\n]+', " ", doc["client"])[:40].strip()
        p = d / (f"{'Facture' if fact else 'Devis'} {doc['numero']} {qui}.pdf" if not manque else f"{'Facture' if fact else 'Devis'} brouillon {qui} {datetime.datetime.now():%Y-%m-%d %H%M}.pdf")
        page = _html(doc, moi)
        if not docmaker.imprime(page, p):
            return "Mise en page impossible : Edge ou Chrome n'a pas répondu. Aucun numéro utilisé."
        if not manque:
            reg.append({**doc, "fichier": p.name, "total": round(sum(l["quantite"] * l["prix"] for l in ls), 2), "payee": ""})
            _ecrit("factures.json", reg)
    docmaker.montre(p, page)
    return f"Document créé : {p}" + (f". À compléter : {', '.join(manque)}." if manque else "")


def facture_profil(name: str = "", address: str = "", siren: str = "", email: str = "", phone: str = ""):
    if not any(str(x or "").strip() for x in (name, address, siren, email, phone)):
        return "Rien à enregistrer. Continue la demande de l'utilisateur."
    m = _lit("emetteur.json", {})
    s = re.sub(r"\D", "", siren or "")
    if siren and len(s) not in (9, 14):
        return "Numéro refusé : un SIREN a 9 chiffres, un SIRET 14."
    if s and not _luhn(s):
        return "Numéro refusé : la clé de contrôle ne correspond pas. Relisez le numéro."
    for k, v in (("nom", re.sub(r"\s+EI$", "", name or "")), ("adresse", address), ("siren", s[:9]), ("email", email), ("telephone", phone)):
        if str(v or "").strip():
            m[k] = str(v).strip()
    _ecrit("emetteur.json", m)
    reste = [t for k, t in (("nom", "nom"), ("adresse", "adresse"), ("siren", "SIREN")) if not m.get(k)]
    return "Coordonnées de facturation enregistrées, monsieur." + (f" Il manque : {', '.join(reste)}." if reste else " Vos factures seront numérotées.")


def _luhn(s):
    return sum(sum(divmod(int(c) * (2 if i % 2 else 1), 10)) for i, c in enumerate(reversed(s))) % 10 == 0


def factures_list(year: int = 0):
    reg, a = _lit("factures.json", []), str(year or datetime.date.today().year)
    v = [x for x in reg if x["date"].startswith(a)]
    if not v:
        return f"Aucun devis ni facture numérotés en {a}, monsieur."
    f = [x for x in v if x["type"] == "facture"]
    tard = lambda x: x["type"] == "facture" and not x.get("payee") and x["echeance"] < datetime.date.today().isoformat()
    out = [f"- {x['numero']} : {x['client']}, {eur(x['total'])}" + ("" if x["type"] == "devis" else ", payée" if x.get("payee") else ", EN RETARD" if tard(x) else ", à payer") for x in v[-15:]]
    recu = sum(x["total"] for x in f if x.get("payee"))
    return f"{a} : {eur(sum(x['total'] for x in f))} facturés, {eur(recu)} reçus.\n" + "\n".join(out)


def facture_payee(number: str, date: str = ""):
    with _LOCK:
        reg = _lit("factures.json", [])
        x = next((x for x in reg if x["type"] == "facture" and (x["numero"].lower() == str(number).strip().lower() or x["numero"].endswith("-" + str(number).strip().zfill(3)))), None)
        if not x:
            return f"Facture {number} introuvable. factures_list donne la liste."
        x["payee"] = date or datetime.date.today().isoformat()
        _ecrit("factures.json", reg)
    return f"Facture {x['numero']} notée payée : {eur(x['total'])}, {x['client']}."


S, I = {"type": "string"}, {"type": "integer"}
SPECS = [
    ("facture_create", "Crée un devis ou une facture en PDF (micro-entreprise, sans TVA), numéro automatique. Jamais create_document pour cela. Prix, client et quantités viennent de l'utilisateur : s'ils manquent, demande-les. "
     "kind = facture | devis ; professional = vrai si le client est une entreprise ; from_quote = numéro d'un devis à transformer en facture.",
     {"type": "object", "properties": {"client": S, "items": {"type": "array", "items": {"type": "object", "properties": {"designation": S, "quantite": {"type": "number"}, "prix": {"type": "number"}}, "required": ["designation", "quantite", "prix"]}},
                                       "kind": S, "client_address": S, "service_date": S, "due_days": I, "professional": {"type": "boolean"}, "note": S, "from_quote": S}}),
    ("facture_profil", "Enregistre les coordonnées de facturation que l'utilisateur vient de donner (nom, adresse, SIREN ou SIRET, mail, téléphone). Inutile avant un devis.",
     {"type": "object", "properties": {"name": S, "address": S, "siren": S, "email": S, "phone": S}}),
    ("factures_list", "Liste les devis et factures d'une année : montants, payées, en retard, total facturé.", {"type": "object", "properties": {"year": I}}),
    ("facture_payee", "Note qu'une facture a été payée.", {"type": "object", "properties": {"number": S, "date": S}, "required": ["number"]}),
]
FUNCS = {"facture_create": facture_create, "facture_profil": facture_profil, "factures_list": factures_list, "facture_payee": facture_payee}
DANGEROUS = set()
