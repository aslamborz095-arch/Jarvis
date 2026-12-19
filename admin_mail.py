"""Courrier administratif : détecte les mails officiels (Ameli, impôts, URSSAF, guichet unique/INPI, CAF, France Travail, ANTS, préfecture, alertes bancaires) via Gmail (même mécanique que parcels.py / leboncoin.py).

- Priorité maximale : section « Courrier administratif » tout en haut de /tableau (en rouge).
- Dédoublonné par id de mail, état dans data/admin_mail.json. Un mail est « à traiter » jusqu'à ce qu'on le marque lu (admin_mail_done).
- Annonce vocale une seule fois par nouveau mail. Vérification toutes les 15 min. Gmail non connecté : module inactif.
"""
import re, json, time, pathlib, datetime, threading

BASE = pathlib.Path(__file__).parent
FILE = BASE / "data" / "admin_mail.json"
EVERY = 15 * 60
_lock = threading.Lock()

# Liste unique : organisme -> (domaines d'expéditeur, mots-clés de sujet qui confirment l'importance ; vide = tout mail de ce domaine compte)
ORGANISMES = {
    "Ameli": (("ameli.fr", "assurance-maladie.fr", "e-ameli.fr"), ()),
    "Impôts": (("impots.gouv.fr", "dgfip.finances.gouv.fr", "dgfip.gouv.fr", "finances.gouv.fr"), ()),
    "URSSAF": (("urssaf.fr", "autoentrepreneur.urssaf.fr"), ()),
    "Guichet unique / INPI": (("formalites.entreprises.gouv.fr", "inpi.fr", "guichet-entreprises.fr", "infogreffe.fr"), ()),
    "CAF": (("caf.fr", "mon-compte.caf.fr"), ()),
    "France Travail": (("francetravail.fr", "pole-emploi.fr", "pole-emploi.net", "francetravail.net"), ()),
    "ANTS": (("ants.gouv.fr", "interieur.gouv.fr"), ()),
    "Préfecture": (("prefecture", "demarches-simplifiees.fr", "demarches.gouv.fr", "service-public.fr"), ()),
    "Banque": (("boursorama", "bnpparibas", "credit-agricole", "societegenerale", "lcl.fr", "creditmutuel", "caisse-epargne", "banquepopulaire", "qonto", "revolut", "n26", "shine.fr", "fortuneo", "hellobank", "lepotcommun"),
               ("alerte", "sécurité", "securite", "connexion", "suspect", "fraude", "opération inhabituelle", "operation inhabituelle", "bloqu", "validez", "authentification")),
}
SUJET = re.compile(r"urgent|mise en demeure|relance|rappel|avis|d[ée]claration|imp[ôo]t|taxe|cotisation|remboursement|droits?|dossier|convocation|rendez-vous|justificatif|pi[èe]ce|action requise|[àa] r[ée]gulariser|document|attestation|courrier|notification|paiement|pr[ée]l[èe]vement|pénalit|penalit|retard|siret|immatriculation|formalit", re.I)
URGENT = re.compile(r"mise en demeure|urgent|dernier rappel|relance|retard|p[ée]nalit|convocation|action requise|[àa] r[ée]gulariser|suspect|fraude|bloqu", re.I)
NEGATIVE = re.compile(r"newsletter|lettre d'information|enqu[êe]te de satisfaction|d[ée]sinscri|offre commerciale|promotion|promo\b", re.I)
QUERY_DOMAINS = ("ameli.fr", "assurance-maladie.fr", "impots.gouv.fr", "dgfip.finances.gouv.fr", "finances.gouv.fr", "urssaf.fr", "formalites.entreprises.gouv.fr",
                 "inpi.fr", "infogreffe.fr", "caf.fr", "francetravail.fr", "pole-emploi.fr", "ants.gouv.fr", "interieur.gouv.fr", "demarches-simplifiees.fr", "demarches.gouv.fr", "service-public.fr")
QUERY = "(" + " OR ".join(f"from:{d}" for d in QUERY_DOMAINS) + " OR from:prefecture OR from:boursorama OR from:bnpparibas OR from:credit-agricole OR from:societegenerale OR from:qonto OR from:revolut)"


def classify(sender, subject, body=""):
    """→ dict {organisme, urgent} ou None si ce n'est pas du courrier administratif."""
    snd = sender.lower()
    subj = subject.lower()
    for org, (doms, kws) in ORGANISMES.items():
        if not any(d in snd for d in doms):
            continue
        try:   # faux domaine (ex. revolut-secure.com) : laissé au bouclier anti-arnaque, jamais classé « officiel »
            import phishing
            if phishing.analyse(sender=sender, subject=subject, body=body)["arnaque"]:
                return None
        except Exception:
            pass
        if NEGATIVE.search(subj):
            return None
        if kws and not any(k in (subj + " " + body[:400].lower()) for k in kws):
            return None
        if not kws and not SUJET.search(subject + " " + body[:400]) and org in ("Préfecture",):
            return None   # service-public / démarches : seulement si le sujet est d'ordre administratif
        return {"organisme": org, "urgent": bool(URGENT.search(subject))}
    return None


def _read():
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"mails": [], "seen": [], "init": False}


def _write(d):
    FILE.parent.mkdir(exist_ok=True)
    FILE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def enabled():
    import parcels
    return parcels.enabled()


def _announce(e):
    txt = f"Monsieur, nouveau courrier administratif de {e['organisme']} : {e['subject']}."
    try:
        import wake
        wake.push("admin_mail", text=txt)
        threading.Thread(target=wake.speak, args=(txt,), daemon=True).start()
    except Exception:
        pass


def check(announce=True, days=None):
    """Lit les nouveaux mails administratifs, met à jour l'état, renvoie les nouveaux."""
    if not enabled():
        return []
    import google_apps, parcels
    with _lock:
        st = _read()
        days = days or (30 if not st.get("init") else 14)
        q = f"{QUERY} newer_than:{int(days)}d"
        ids = [m["id"] for m in google_apps._api("GET", f"{google_apps.G}/messages", params={"q": q, "maxResults": 100}).get("messages", [])]
        mails = []
        for i in [i for i in ids if i not in st["seen"]][:50]:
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
            e = {"id": mid, "organisme": c["organisme"], "urgent": c["urgent"], "subject": re.sub(r"\s+", " ", subject).strip()[:140],
                 "date": dt.isoformat(timespec="minutes"), "done": False}
            st["mails"].append(e)
            new.append(e)
        st["seen"] = st["seen"][-600:]
        st["mails"] = st["mails"][-200:]
        first = not st.get("init")
        st["init"] = True
        _write(st)
    if first:
        return []   # première lecture : historique, pas d'annonce en rafale
    now = datetime.datetime.now()
    for e in new:
        if announce and now - datetime.datetime.fromisoformat(e["date"]) < datetime.timedelta(days=2):
            _announce(e)
    return new


def listing(limit=15):
    """Mails à traiter (urgents d'abord) et traités récents pour /tableau."""
    st = _read()
    ms = sorted(st["mails"], key=lambda e: e["date"], reverse=True)
    todo = sorted([e for e in ms if not e.get("done")], key=lambda e: (not e.get("urgent"), ))
    return {"a_traiter": todo[:limit], "traites": [e for e in ms if e.get("done")][:5], "active": enabled()}


def summary():
    """Phrase(s) parlée(s) pour « j'ai du courrier administratif ? » (état local, sans réseau)."""
    if not enabled():
        return "Gmail n'est pas connecté, monsieur : je ne peux pas surveiller votre courrier administratif."
    todo = listing()["a_traiter"]
    if not todo:
        return "Aucun courrier administratif en attente, monsieur."
    items = "; ".join(f"{e['organisme']} : {e['subject']}" + (" (urgent)" if e.get("urgent") else "") for e in todo[:6])
    n = len(todo)
    return f"Vous avez {n} courrier{'s' if n > 1 else ''} administratif{'s' if n > 1 else ''} en attente, monsieur. {items}."


def admin_mail_status(refresh: bool = True):
    """Outil : relit les mails (si demandé) puis liste le courrier administratif."""
    if refresh and enabled():
        try:
            check(announce=False)
        except Exception:
            pass
    return summary()


def admin_mail_done(all: bool = True):
    """Outil : marque le courrier administratif comme traité."""
    with _lock:
        st = _read()
        n = 0
        for e in st["mails"]:
            if not e.get("done"):
                e["done"] = True
                n += 1
        _write(st)
    return f"{n} courrier{'s' if n > 1 else ''} administratif{'s' if n > 1 else ''} marqué{'s' if n > 1 else ''} comme traité{'s' if n > 1 else ''}, monsieur."


def start():
    def loop():
        time.sleep(120)
        while True:
            try:
                check()
            except Exception:
                pass
            time.sleep(EVERY)
    threading.Thread(target=loop, daemon=True).start()


SPECS = [
    ("admin_mail_status", "Courrier administratif d'après les mails officiels (Ameli, impôts, URSSAF, guichet unique/INPI, CAF, France Travail, ANTS, préfecture, alertes bancaires) : « j'ai du courrier administratif ? », « mes mails officiels ». refresh=true relit Gmail.",
     {"type": "object", "properties": {"refresh": {"type": "boolean"}}, "required": []}),
    ("admin_mail_done", "Marque tout le courrier administratif en attente comme traité (« j'ai traité mon courrier administratif »).",
     {"type": "object", "properties": {}, "required": []}),
]
FUNCS = {"admin_mail_status": admin_mail_status, "admin_mail_done": admin_mail_done}
DANGEROUS = set()


if __name__ == "__main__":   # auto-test : python admin_mail.py
    ok = [
        ("Ameli <ne-pas-repondre@ameli.fr>", "Votre remboursement est disponible", "Ameli", False),
        ("DGFiP <ne_pas_repondre@dgfip.finances.gouv.fr>", "Avis d'impôt 2026 disponible", "Impôts", False),
        ("URSSAF <noreply@autoentrepreneur.urssaf.fr>", "Rappel : déclaration de chiffre d'affaires", "URSSAF", False),
        ("INPI <no-reply@formalites.entreprises.gouv.fr>", "Votre formalité a été validée", "Guichet unique / INPI", False),
        ("CAF <noreply@caf.fr>", "Mise en demeure : pièce manquante", "CAF", True),
        ("France Travail <noreply@francetravail.fr>", "Convocation à un rendez-vous", "France Travail", True),
        ("ANTS <noreply@ants.gouv.fr>", "Votre dossier est en cours", "ANTS", False),
        ("Boursorama <alerte@boursorama.fr>", "Alerte sécurité : connexion suspecte", "Banque", True),
    ]
    for s, sub, org, urg in ok:
        r = classify(s, sub)
        assert r and (r["organisme"], r["urgent"]) == (org, urg), (sub, r)
    assert classify("Ameli <x@ameli.fr>", "Newsletter de novembre") is None
    assert classify("promo@autre.fr", "Avis d'impôt") is None
    assert classify("Boursorama <news@boursorama.fr>", "Nos offres de la semaine") is None
    print("admin_mail : auto-test OK")
