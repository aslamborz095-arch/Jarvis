"""Finances : relevés, échéances de crédit, virements, alertes de compte et placements, lus dans Gmail (même mécanique que admin_mail.py).

- Organismes : crédits (Sofinco, Cetelem, Cofidis, Floa, Oney, Younited), banques (Revolut, Boursorama, Crédit Agricole, BNP, SG, LCL, Crédit Mutuel,
  Caisse d'Épargne, Banque Populaire, N26, Qonto, Fortuneo, Hello bank, Shine), paiement (PayPal, Klarna, Alma).
- Types : alerte (découvert, solde bas, rejet, impayé) en rouge, échéance / prélèvement en jaune, relevé, virement reçu, placement.
  Publicités écartées (catégorie Promotions, « offre », « promo »…) et faux expéditeurs laissés à phishing.py.
- Montant lu dans le texte quand il y en a un. Section « Finances » de /tableau : dernier événement par organisme + alertes à traiter.
- Annonce vocale seulement pour une nouvelle alerte. État local dans data/finances.json. Vérification toutes les 30 min. Gmail non connecté : inactif.
"""
import re, json, time, pathlib, datetime, threading

BASE = pathlib.Path(__file__).parent
FILE = BASE / "data" / "finances.json"
EVERY = 30 * 60
_lock = threading.Lock()

ORGANISMES = {
    "Sofinco": ("sofinco", "notification-ca-cf.fr", "ca-cf.fr"), "Cetelem": ("cetelem",), "Cofidis": ("cofidis",), "Floa": ("floa",),
    "Oney": ("oney",), "Younited": ("younited",), "Revolut": ("revolut",), "Boursorama": ("boursorama", "boursobank"),
    "Crédit Agricole": ("credit-agricole",), "BNP Paribas": ("bnpparibas",), "Société Générale": ("societegenerale",), "LCL": ("lcl.fr",),
    "Crédit Mutuel": ("creditmutuel",), "Caisse d'Épargne": ("caisse-epargne",), "Banque Populaire": ("banquepopulaire",), "N26": ("n26",),
    "Qonto": ("qonto",), "Fortuneo": ("fortuneo",), "Hello bank": ("hellobank",), "Shine": ("shine.fr",),
    "PayPal": ("paypal",), "Klarna": ("klarna",), "Alma": ("getalma", "alma.eu"),
}
# ordre : le premier qui correspond gagne
TYPES = [(k, re.compile(p, re.I)) for k, p in (
    ("alerte", r"d[ée]couvert|solde (bas|faible|n[ée]gatif|d[ée]biteur)|compte (d[ée]biteur|bloqu)|impay[ée]|rejet[ée]?|incident de paiement|provision insuffisante"
               r"|insufficient funds|low balance|overdra|paiement (refus|[ée]chou)|pr[ée]l[èe]vement (refus|rejet|impay)"),
    ("echeance", r"[ée]ch[ée]ance|mensualit[ée]|pr[ée]l[èe]vement|remboursement (de votre|du) cr[ée]dit|upcoming payment|payment due|prochain paiement"),
    ("releve", r"\be-?relev[ée]|relev[ée] (de compte|mensuel|disponible|de votre)|votre relev[ée]|\bstatement\b"),
    ("virement", r"virement (re[çc]u|entrant|instantan[ée] re[çc]u)|vous avez re[çc]u|paiement re[çc]u|money (received|in)|you('ve| have) received|fonds re[çc]us"),
    ("placement", r"robo.?advisor|portefeuille|r[ée][ée]quilibr|dividende|int[ée]r[êe]ts (vers|cr[ée]dit)|placement|[ée]pargne|investissement"),
)]
LIBELLES = {"alerte": "Alerte", "echeance": "Échéance", "releve": "Relevé", "virement": "Virement reçu", "placement": "Placement"}
PUB = re.compile(r"\boffres?\b|\boffrez\b|promo|[-−]\s?\d{1,2}\s?%|parrain|gagnez|cashback|\bpremium\b.{0,40}(offert|gratuit|[àa] nos frais)|[àa] nos frais|newsletter|webinaire|jeu concours|black friday", re.I)
MONTANT = re.compile(r"(?<![\d,.])(\d{1,3}(?:[ \u00a0\u202f.]\d{3})*(?:,\d{2})|\d+(?:[.,]\d{2}))\s?(?:€|EUR\b)|€\s?(\d{1,3}(?:[ \u00a0\u202f,]\d{3})*(?:[.,]\d{2})?)")
QUERY = ("-category:promotions -category:social {" + " ".join(f"from:{d}" for ds in ORGANISMES.values() for d in ds) + "}")


def montant(txt):
    """Premier montant en euros du texte → float, ou None."""
    m = MONTANT.search(txt or "")
    if not m:
        return None
    s = (m.group(1) or m.group(2)).replace("\u00a0", " ").replace("\u202f", " ")
    if m.group(1):
        s = s.replace(" ", "").replace(".", "").replace(",", ".") if "," in s else s.replace(" ", "")
    else:
        s = s.replace(" ", "")
        s = s.replace(",", "") if re.search(r"\.\d{2}$", s) else s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def classify(sender, subject, body=""):
    """→ dict {organisme, type, urgent, montant} ou None."""
    snd = sender.lower()
    org = next((o for o, ds in ORGANISMES.items() if any(d in snd for d in ds)), None)
    if not org or PUB.search(subject):
        return None
    try:   # faux domaine : laissé au bouclier anti-arnaque
        import phishing
        if phishing.analyse(sender=sender, subject=subject, body=body)["arnaque"]:
            return None
    except Exception:
        pass
    txt = subject + " " + (body or "")[:600]
    kind = next((k for k, rx in TYPES if rx.search(subject)), None) or next((k for k, rx in TYPES if rx.search(txt)), None)
    if not kind:
        return None
    return {"organisme": org, "type": kind, "urgent": kind == "alerte", "montant": montant(txt) if kind != "releve" else None}


def _read():
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"items": [], "seen": [], "init": False}


def _write(d):
    FILE.parent.mkdir(exist_ok=True)
    FILE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def enabled():
    import parcels
    return parcels.enabled()


def _eur(v):
    return f"{v:,.2f} €".replace(",", " ").replace(".", ",") if v is not None else ""


def _announce(e):
    txt = f"Monsieur, alerte {e['organisme']} : {e['subject']}."
    try:
        import wake
        wake.push("finances", text=txt)
        threading.Thread(target=wake.speak, args=(txt,), daemon=True).start()
    except Exception:
        pass


def check(announce=True, days=None):
    """Lit les nouveaux mails financiers, met à jour l'état, renvoie les nouveaux."""
    if not enabled():
        return []
    import google_apps, parcels
    with _lock:
        st = _read()
        days = days or (14 if st.get("init") else 60)
        ids = [m["id"] for m in google_apps._api("GET", f"{google_apps.G}/messages", params={"q": f"{QUERY} newer_than:{int(days)}d", "maxResults": 100}).get("messages", [])]
        mails = []
        for i in [i for i in ids if i not in st["seen"]][:60]:
            try:
                mails.append((i,) + parcels._fetch(i))
            except Exception:
                continue
        new = []
        for mid, sender, subject, body, dt in sorted(mails, key=lambda m: m[4]):
            st["seen"].append(mid)
            c = classify(sender, subject, body)
            if not c:
                continue
            e = dict(c, id=mid, subject=re.sub(r"\s+", " ", subject).strip()[:140], date=dt.isoformat(timespec="minutes"), done=not c["urgent"])
            st["items"].append(e)
            new.append(e)
        st["seen"] = st["seen"][-800:]
        st["items"] = st["items"][-300:]
        first = not st.get("init")
        st["init"] = True
        _write(st)
    if first:
        return []
    now = datetime.datetime.now()
    for e in new:
        if announce and e["urgent"] and now - datetime.datetime.fromisoformat(e["date"]) < datetime.timedelta(days=2):
            _announce(e)
    return new


def listing():
    """Alertes à traiter, dernier événement par organisme, derniers mouvements (pour /tableau)."""
    items = sorted(_read()["items"], key=lambda e: e["date"], reverse=True)
    vue = lambda e: dict(e, libelle=LIBELLES[e["type"]], somme=_eur(e.get("montant")))
    par_org = {}
    for e in items:
        par_org.setdefault(e["organisme"], e)
    return {"alertes": [vue(e) for e in items if e["urgent"] and not e.get("done")],
            "comptes": [vue(e) for e in par_org.values()],
            "derniers": [vue(e) for e in items[:15]], "active": enabled()}


def summary():
    """Phrase parlée pour « mes finances ? » (état local, sans réseau)."""
    if not enabled():
        return "Gmail n'est pas connecté, monsieur : je ne peux pas suivre vos comptes."
    l = listing()
    if not l["comptes"]:
        return "Rien de neuf sur vos comptes, monsieur."
    out = []
    if l["alertes"]:
        out.append(f"{len(l['alertes'])} alerte{'s' if len(l['alertes']) > 1 else ''} : " + " ; ".join(f"{e['organisme']}, {e['subject']}" for e in l["alertes"][:3]) + ".")
    out.append("Derniers mouvements : " + " ; ".join(f"{e['organisme']}, {e['libelle'].lower()}" + (f" {e['somme']}" if e["somme"] else "") for e in l["comptes"][:5]) + ".")
    return "Monsieur, " + " ".join(out)


def finances_status(refresh: bool = True):
    """Outil : relit les mails (si demandé) puis résume les finances."""
    if refresh and enabled():
        try:
            check(announce=False)
        except Exception:
            pass
    return summary()


def finances_done(name: str = ""):
    """Outil : marque les alertes financières (d'un organisme, ou toutes) comme traitées."""
    q = name.strip().lower()
    with _lock:
        st = _read()
        done = [e for e in st["items"] if e["urgent"] and not e.get("done") and q in e["organisme"].lower()]
        for e in done:
            e["done"] = True
        _write(st)
    if not done:
        return "Aucune alerte financière à traiter, monsieur."
    return f"{len(done)} alerte{'s' if len(done) > 1 else ''} marquée{'s' if len(done) > 1 else ''} comme traitée{'s' if len(done) > 1 else ''}, monsieur."


def start():
    def loop():
        time.sleep(240)
        while True:
            try:
                check()
            except Exception:
                pass
            time.sleep(EVERY)
    threading.Thread(target=loop, daemon=True).start()


SPECS = [
    ("finances_status", "Comptes et crédits d'après les mails (Sofinco, Revolut, banques, PayPal, Klarna) : relevés, échéances, virements reçus, alertes de découvert, placements. « mes finances », « mes comptes », « mon crédit Sofinco ». refresh=true relit Gmail.",
     {"type": "object", "properties": {"refresh": {"type": "boolean"}}, "required": []}),
    ("finances_done", "Marque les alertes financières comme traitées (name = organisme, vide = toutes).",
     {"type": "object", "properties": {"name": {"type": "string"}}, "required": []}),
]
FUNCS = {"finances_status": finances_status, "finances_done": finances_done}
DANGEROUS = set()


if __name__ == "__main__":   # auto-test : python finances.py
    cas = [
        ("releve.sofinco@notification-ca-cf.fr", "Sofinco : votre e-relevé disponible sur votre app", "Sofinco", "releve"),
        ("Revolut <no-reply@revolut.com>", "Nouvelles concernant votre portefeuille Robo-Advisor", "Revolut", "placement"),
        ("Boursorama <alerte@boursorama.fr>", "Alerte : votre compte est à découvert", "Boursorama", "alerte"),
        ("Cofidis <info@cofidis.fr>", "Votre prochaine mensualité de 120,50 €", "Cofidis", "echeance"),
        ("PayPal <service@paypal.fr>", "Vous avez reçu 35,00 € EUR", "PayPal", "virement"),
    ]
    for s, sub, org, k in cas:
        r = classify(s, sub)
        assert r and (r["organisme"], r["type"]) == (org, k), (sub, r)
    assert classify("Revolut <no-reply@revolut.com>", "Un grand merci : 2 mois de Premium à nos frais") is None
    assert classify("ami@gmail.com", "Votre relevé") is None
    assert montant("mensualité de 1 234,56 €") == 1234.56 and montant("received €35.00") == 35.0 and montant("rien") is None
    print("finances : auto-test OK")
