"""Logement : détecte les mails de logement (CDC Habitat, bailleurs sociaux, demande-logement-social.gouv.fr, alertes location leboncoin/SeLoger/PAP/Bien'ici) via Gmail (même mécanique que admin_mail.py).

- Urgent : offre/proposition de logement, visite, commission d'attribution. Important : dossier/demande à compléter, renouvellement. Alertes de location : « info ». Bienvenue/activation/newsletters : ignorés.
- Section « Logement » sur /tableau (urgent en premier). Annonce vocale unique par nouveau mail urgent. État dans data/logement.json.
- Vérification toutes les 15 min. Gmail non connecté : module inactif.
"""
import re, json, time, pathlib, datetime, threading

BASE = pathlib.Path(__file__).parent
FILE = BASE / "data" / "logement.json"
EVERY = 15 * 60
_lock = threading.Lock()

# Expéditeurs de logement : nom affiché -> fragments de domaine / d'adresse (modifiable)
BAILLEURS = {
    "CDC Habitat": ("cdc-habitat.fr", "cdc-habitat"),
    "Tours Habitat": ("tours-habitat", "tourshabitat"),
    "Val Touraine Habitat": ("valtouraine-habitat", "val-touraine-habitat", "valtourainehabitat"),
    "Action Logement": ("actionlogement.fr", "action-logement", "loca-pass"),
    "Demande de logement social": ("demande-logement-social.gouv.fr", "logement-social.gouv.fr"),
    "Atlantic Aménagement": ("atlantic-amenagement", "immobiliere-atlantic", "atlantic-amenagement.fr"),
    "3F": ("groupe3f.fr", "immobiliere3f", "3f.fr"),
    "ICF Habitat": ("icfhabitat", "icf-habitat"),
    "Vilogia": ("vilogia",),
    "Bailleur social": ("habitat", "logement", "hlm", "office-public", "batigere", "paris-habitat", "emmaus-habitat", "domofrance", "podeliha", "la-sablaise", "logirem", "erilia", "immobiliere"),
}
ALERTES = {   # portails d'annonces : alerte de location
    "leboncoin": ("leboncoin.fr",), "SeLoger": ("seloger.com",), "PAP": ("pap.fr",), "Bien'ici": ("bienici.com",),
}
URGENT = re.compile(r"offre de logement|proposition de logement|logement (vous est )?propos[ée]|proposition d.attribution|attribution (d.un )?logement|votre (futur )?logement|visite|commission d.attribution|\bcal\b|commission|pass[ée]e? en commission|bail ([àa] signer|pr[êe]t)|signature (du )?bail|[ée]tat des lieux|\bcl[ée]s?\b|r[ée]ponse (sous|avant)|dispon(ible|ibilit[ée]) (imm[ée]diate|d[èe]s)", re.I)
IMPORTANT = re.compile(r"dossier|demande (de logement )?[àa] compl[ée]ter|compl[ée]ter|pi[èe]ces? (manquantes?|justificatives?)|justificatif|renouvellement|renouveler|actualis|expir|enregistrement|num[ée]ro unique|attestation|ressources|avis d.imposition|relance", re.I)
IGNORE = re.compile(r"bienvenue|welcome|activez? votre compte|activation|confirmez? (votre )?(adresse|inscription|e-?mail)|cr[ée]ation de (votre )?compte|newsletter|lettre d.information|actualit[ée]s?|enqu[êe]te|d[ée]sinscri|webinaire|promo\b|conseils?\b|bon plan", re.I)
ALERTE_SUJET = re.compile(r"location|louer|[àa] louer|appartement|maison|studio|\bT[1-5]\b|alerte|nouvelles? annonces?|annonces? (pour|[àa])|nouveau(x)? bien", re.I)
VENTE_LBC = re.compile(r"vente|vendre|achat|acheter|offre re[çc]ue|message|paiement|votre annonce", re.I)   # ex. sujets leboncoin hors recherche de logement
QUERY_DOMAINS = ("cdc-habitat.fr", "demande-logement-social.gouv.fr", "actionlogement.fr", "vilogia.fr", "groupe3f.fr", "icfhabitat.fr", "seloger.com", "pap.fr", "bienici.com", "leboncoin.fr")
QUERY_WORDS = ("tours-habitat", "val-touraine-habitat", "valtouraine-habitat", "atlantic-amenagement", "habitat", "logement")
QUERY = "(" + " OR ".join([f"from:{d}" for d in QUERY_DOMAINS] + [f"from:{w}" for w in QUERY_WORDS]) + ")"
LABEL = {"urgent": "URGENT", "important": "important", "info": "alerte location"}


def classify(sender, subject, body=""):
    """→ dict {source, niveau} ('urgent' | 'important' | 'info') ou None si mail ignoré / hors logement."""
    snd = sender.lower()
    subj = subject.strip()
    txt = subj + " " + body[:500]
    # 1. alertes de location des portails
    for nom, doms in ALERTES.items():
        if any(d in snd for d in doms):
            if nom == "leboncoin" and (VENTE_LBC.search(subj) and not re.search(r"location|louer", subj, re.I)):
                return None
            if IGNORE.search(subj) or not ALERTE_SUJET.search(txt):
                return None
            return {"source": nom, "niveau": "info"}
    # 2. bailleurs / organismes
    src = next((nom for nom, fr in BAILLEURS.items() if any(f.lower() in snd for f in fr)), "")
    if not src:
        return None
    if IGNORE.search(subj):
        return None
    if URGENT.search(subj) or URGENT.search(body[:300]):
        return {"source": src, "niveau": "urgent"}
    if IMPORTANT.search(txt):
        return {"source": src, "niveau": "important"}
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
    txt = f"Monsieur, courrier de logement urgent de {e['source']} : {e['subject']}."
    try:
        import wake
        wake.push("logement", text=txt)
        threading.Thread(target=wake.speak, args=(txt,), daemon=True).start()
    except Exception:
        pass


def check(announce=True, days=None):
    """Lit les nouveaux mails de logement, met à jour l'état, renvoie les nouveaux."""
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
            e = {"id": mid, "source": c["source"], "niveau": c["niveau"], "subject": re.sub(r"\s+", " ", subject).strip()[:140],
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
        if announce and e["niveau"] == "urgent" and now - datetime.datetime.fromisoformat(e["date"]) < datetime.timedelta(days=2):
            _announce(e)
    return new


def listing(limit=15):
    """Mails à traiter (urgent, important, alertes) et traités récents pour /tableau."""
    st = _read()
    ms = sorted(st["mails"], key=lambda e: e["date"], reverse=True)
    rang = {"urgent": 0, "important": 1, "info": 2}
    todo = sorted([e for e in ms if not e.get("done")], key=lambda e: rang.get(e["niveau"], 3))
    return {"a_traiter": todo[:limit], "traites": [e for e in ms if e.get("done")][:5], "active": enabled()}


def summary():
    """Phrase(s) parlée(s) pour « j'ai des offres de logement ? » (état local, sans réseau)."""
    if not enabled():
        return "Gmail n'est pas connecté, monsieur : je ne peux pas surveiller vos mails de logement."
    todo = listing()["a_traiter"]
    if not todo:
        return "Aucune offre ni courrier de logement en attente, monsieur."
    u = [e for e in todo if e["niveau"] == "urgent"]
    i = [e for e in todo if e["niveau"] == "important"]
    a = [e for e in todo if e["niveau"] == "info"]
    out = []
    if u:
        out.append(f"{len(u)} urgent{'s' if len(u) > 1 else ''} : " + "; ".join(f"{e['source']} : {e['subject']}" for e in u[:4]))
    if i:
        out.append(f"{len(i)} à compléter ou à suivre : " + "; ".join(f"{e['source']} : {e['subject']}" for e in i[:3]))
    if a:
        out.append(f"{len(a)} alerte{'s' if len(a) > 1 else ''} de location")
    return ("Logement, monsieur. " if u else "Pas d'offre de logement urgente, monsieur. ") + ". ".join(out) + "."


def logement_status(refresh: bool = True):
    """Outil : relit les mails (si demandé) puis résume le logement."""
    if refresh and enabled():
        try:
            check(announce=False)
        except Exception:
            pass
    return summary()


def logement_done(all: bool = True):
    """Outil : marque les mails de logement comme traités."""
    with _lock:
        st = _read()
        n = 0
        for e in st["mails"]:
            if not e.get("done"):
                e["done"] = True
                n += 1
        _write(st)
    return f"{n} mail{'s' if n > 1 else ''} de logement marqué{'s' if n > 1 else ''} comme traité{'s' if n > 1 else ''}, monsieur."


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
    ("logement_status", "Logement d'après les mails (CDC Habitat, bailleurs sociaux, demande de logement social, alertes location leboncoin/SeLoger/PAP/Bien'ici) : « j'ai des offres de logement ? », « où en est ma demande de logement ». refresh=true relit Gmail.",
     {"type": "object", "properties": {"refresh": {"type": "boolean"}}, "required": []}),
    ("logement_done", "Marque tous les mails de logement en attente comme traités (« j'ai traité mes mails de logement »).",
     {"type": "object", "properties": {}, "required": []}),
]
FUNCS = {"logement_status": logement_status, "logement_done": logement_done}
DANGEROUS = set()


if __name__ == "__main__":   # auto-test : python logement.py
    cases = [
        ("CDC Habitat <noreply@cdc-habitat.fr>", "Proposition de logement pour votre demande", "CDC Habitat", "urgent"),
        ("Tours Habitat <contact@tours-habitat.fr>", "Convocation à la commission d'attribution", "Tours Habitat", "urgent"),
        ("Val Touraine Habitat <info@valtouraine-habitat.fr>", "Visite de votre futur logement", "Val Touraine Habitat", "urgent"),
        ("Action Logement <no-reply@actionlogement.fr>", "Votre dossier : pièces manquantes à compléter", "Action Logement", "important"),
        ("Demande logement <noreply@demande-logement-social.gouv.fr>", "Renouvellement de votre demande de logement social", "Demande de logement social", "important"),
        ("Vilogia <contact@vilogia.fr>", "Offre de logement disponible", "Vilogia", "urgent"),
        ("SeLoger <alerte@seloger.com>", "Nouvelles annonces : appartement à louer à Tours", "SeLoger", "info"),
        ("leboncoin <no-reply@leboncoin.fr>", "Alerte location : 3 nouvelles annonces à Tours", "leboncoin", "info"),
    ]
    for s, sub, src, niv in cases:
        r = classify(s, sub)
        assert r and (r["source"], r["niveau"]) == (src, niv), (sub, r)
    assert classify("CDC Habitat <noreply@cdc-habitat.fr>", "Bienvenue : activez votre compte") is None
    assert classify("Tours Habitat <n@tours-habitat.fr>", "Newsletter de décembre : proposition de logement à venir") is None
    assert classify("leboncoin <no-reply@leboncoin.fr>", "Nouveau message pour votre annonce Apple Watch") is None
    assert classify("promo@autre.fr", "Proposition de logement") is None
    print("logement : auto-test OK")
