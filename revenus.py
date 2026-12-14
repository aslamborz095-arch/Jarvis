"""Revenus : lit les mails de vente/paiement (Shopify, Amazon KDP, Systeme.io, Stripe, PayPal, Etsy) via Gmail (même mécanique que parcels.py / leboncoin.py).

- Extrait date, source, montant en €, référence. Dédoublonné par id de mail, état dans data/revenus.json.
- Totaux jour / 7 jours glissants / mois civil / depuis le début, et par source.
- Les versements Shopify Payments sont listés mais exclus des totaux (ils reprennent des commandes déjà comptées).
- Annonce vocale d'une nouvelle vente. Vérification toutes les 20 min. Gmail non connecté : module inactif.
"""
import re, json, time, pathlib, datetime, threading

BASE = pathlib.Path(__file__).parent
FILE = BASE / "data" / "revenus.json"
EVERY = 20 * 60
_lock = threading.Lock()

# source : (motif de l'expéditeur, motif sujet/corps qui indique une vente ou un paiement)
SOURCES = {
    "Shopify": (r"shopify\.com|myshopify\.com",
                r"nouvelle commande|new order|\[[^\]]+\]\s*commande\s*(n°|#|no)|commande\s*(n°|#)\s*\d+|versement|payout|shopify payments"),
    "Amazon KDP": (r"kdp|amazon\.(com|fr|de|co)",
                   r"redevance|royalt|paiement|payment|virement|vous avez (reçu|re[cç]u) un paiement"),
    "Systeme.io": (r"systeme\.io",
                   r"nouvelle vente|new sale|paiement re[cç]u|payment received|vente"),
    "Stripe": (r"stripe\.com",
               r"paiement re[cç]u|payment (received|from)|vous avez re[cç]u un paiement|successful payment"),
    "PayPal": (r"paypal\.",
               r"paiement re[cç]u|payment received|vous avez re[cç]u|you(’|')?ve (got|received) (a )?payment|received a payment"),
    "Etsy": (r"etsy\.com",
             r"vente|vous avez (r[ée]alis[ée]|fait) une vente|you made a sale|nouvelle commande|order"),
}
PAYOUT = re.compile(r"versement|payout|virement vers votre compte bancaire|shopify payments")
# écarte les remboursements / litiges / factures à payer
NEGATIVE = re.compile(r"rembours|refund|litige|dispute|chargeback|contestation|facture (shopify|stripe)|votre facture|abonnement")

NUM = r"(\d{1,3}(?:,\d{3})+\.\d{1,2}|\d{1,3}(?:[ \u00a0\u202f.]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?)"
AMOUNT = re.compile(rf"(?:€|eur|euros?)\s*{NUM}(?!\d)|(?<![\d.,]){NUM}\s*(?:€|eur\b|euros?\b)", re.I)
KEYWORD = re.compile(r"total|montant|redevance|royalt|paiement|payment|versement|payout|vous avez re[cç]u|net|gagn", re.I)
REF = re.compile(r"(?<![a-zà-ÿ])(?:commande|order|n°|no\.|#|r[ée]f(?:[ée]rence)?|transaction|id)\s*[:#]?\s*(?:n°\s*)?#?\s*([A-Z0-9][A-Z0-9\-]{3,24})", re.I)
SHOPREF = re.compile(r"#\s?(\d{3,10})")


def _num(s):
    s = re.sub(r"[   ]", "", s)
    if "," in s and "." in s:   # 1.234,56 ou 1,234.56 : le dernier séparateur est la décimale
        dec = "," if s.rfind(",") > s.rfind(".") else "."
        s = s.replace("." if dec == "," else ",", "").replace(dec, ".")
    elif "," in s:
        s = s.replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", s):   # 1.234 = 1234
        s = s.replace(".", "")
    return round(float(s), 2)


def amounts(text):
    """→ liste de (montant, position) pour chaque montant en € du texte."""
    out = []
    for m in AMOUNT.finditer(text):
        g = m.group(1) or m.group(2)
        try:
            v = _num(g)
        except ValueError:
            continue
        if 0 < v < 1_000_000:
            out.append((v, m.start()))
    return out


def best_amount(subject, body):
    """Montant d'un mail : celui du sujet, sinon celui placé près d'un mot-clé (total, redevance…), sinon le premier du corps."""
    a = amounts(subject)
    if a:
        return a[0][0]
    body = body[:3000]
    a = amounts(body)
    if not a:
        return None
    for v, pos in a:
        if KEYWORD.search(re.sub(r"sous[- ]?total|subtotal", "", body[max(0, pos - 40):pos], flags=re.I)):
            return v
    return a[0][0]


def extract(sender, subject, body, date=""):
    """→ dict {source, kind, amount, ref, date, subject} ou None si ce n'est pas un mail de vente/paiement en €."""
    snd = sender.lower()
    head = (subject + "\n" + body[:1500]).lower()
    for source, (srx, trx) in SOURCES.items():
        if not re.search(srx, snd):
            continue
        if NEGATIVE.search(subject.lower()):
            return None
        if not (re.search(trx, subject.lower()) or re.search(trx, head)):
            return None
        amt = best_amount(subject, body)
        if amt is None:
            return None
        kind = "versement" if source == "Shopify" and PAYOUT.search(subject.lower() + " " + body[:300].lower()) else "vente"
        m = SHOPREF.search(subject) or REF.search(subject) or SHOPREF.search(body[:800]) or REF.search(body[:800])
        return {"source": source, "kind": kind, "amount": amt, "ref": (m.group(1) if m else ""), "date": date,
                "subject": subject.strip()[:120]}
    return None


def _read():
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"entries": [], "seen": [], "init": False}


def _write(d):
    FILE.parent.mkdir(exist_ok=True)
    FILE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def enabled():
    import parcels
    return parcels.enabled()


def fmt(v):
    return f"{v:.2f}".replace(".", ",") + " €"


def _announce(e):
    txt = f"Nouvelle vente {e['source']} : {fmt(e['amount'])}, monsieur."
    try:
        import wake
        wake.push("revenus", text=txt)
        threading.Thread(target=wake.speak, args=(txt,), daemon=True).start()
    except Exception:
        pass


QUERY = ("(from:shopify.com OR from:myshopify.com OR from:kdp.amazon.com OR from:amazon.com OR from:amazon.fr OR from:systeme.io "
         "OR from:stripe.com OR from:paypal.fr OR from:paypal.com OR from:etsy.com)")


def check(announce=True, days=None):
    """Lit les nouveaux mails de vente, met à jour l'état, renvoie les nouvelles entrées."""
    if not enabled():
        return []
    import google_apps, parcels
    with _lock:
        st = _read()
        days = days or (90 if not st.get("init") else 30)
        q = f"{QUERY} newer_than:{int(days)}d"
        ids = [m["id"] for m in google_apps._api("GET", f"{google_apps.G}/messages", params={"q": q, "maxResults": 100}).get("messages", [])]
        mails = []
        for i in [i for i in ids if i not in st["seen"]][:60]:
            try:
                mails.append((i,) + parcels._fetch(i))
            except Exception:
                continue
        new = []
        for mid, sender, subject, body, dt in sorted(mails, key=lambda m: m[4]):
            st["seen"].append(mid)
            e = extract(sender, subject, body, dt.isoformat(timespec="minutes"))
            if not e:
                continue
            # même commande vue dans deux mails (confirmation + notification) : une seule entrée
            if e["ref"] and any(x["source"] == e["source"] and x["ref"] == e["ref"] and x["kind"] == e["kind"] and x["amount"] == e["amount"] for x in st["entries"]):
                continue
            e["id"] = mid
            st["entries"].append(e)
            new.append(e)
        st["seen"] = st["seen"][-800:]
        first = not st.get("init")
        st["init"] = True
        _write(st)
    if first:
        return []   # première lecture : historique, pas d'annonce en rafale
    now = datetime.datetime.now()
    for e in new:
        if announce and e["kind"] == "vente" and now - datetime.datetime.fromisoformat(e["date"]) < datetime.timedelta(days=2):
            _announce(e)
    return new


def totals(entries=None, now=None):
    """Totaux des ventes : jour, 7 jours glissants, mois civil, depuis le début, et par source."""
    es = [e for e in (entries if entries is not None else _read()["entries"]) if e.get("kind") == "vente"]
    now = now or datetime.datetime.now()
    day = now.strftime("%Y-%m-%d")
    week = (now - datetime.timedelta(days=7)).isoformat(timespec="minutes")
    month = now.strftime("%Y-%m")
    t = {"jour": 0.0, "semaine": 0.0, "mois": 0.0, "total": 0.0, "par_source": {}, "n": len(es)}
    for e in es:
        a, d = e["amount"], e["date"]
        t["total"] += a
        t["jour"] += a if d.startswith(day) else 0
        t["semaine"] += a if d >= week else 0
        t["mois"] += a if d.startswith(month) else 0
        s = t["par_source"].setdefault(e["source"], {"jour": 0.0, "semaine": 0.0, "mois": 0.0, "total": 0.0, "n": 0})
        s["total"] += a
        s["n"] += 1
        s["jour"] += a if d.startswith(day) else 0
        s["semaine"] += a if d >= week else 0
        s["mois"] += a if d.startswith(month) else 0
    for k in ("jour", "semaine", "mois", "total"):
        t[k] = round(t[k], 2)
    for s in t["par_source"].values():
        for k in ("jour", "semaine", "mois", "total"):
            s[k] = round(s[k], 2)
    return t


def listing(limit=12):
    """Totaux et dernières entrées pour /tableau."""
    st = _read()
    last = sorted(st["entries"], key=lambda e: e["date"], reverse=True)[:limit]
    return {"totaux": totals(st["entries"]), "dernieres": last, "active": enabled()}


def summary():
    """Phrase(s) parlée(s) pour « combien j'ai gagné ? » (état local, sans réseau)."""
    if not enabled():
        return "Gmail n'est pas connecté, monsieur : je ne peux pas suivre vos revenus."
    t = totals()
    if not t["n"]:
        return "Aucune vente détectée dans vos mails pour le moment, monsieur."
    src = ", ".join(f"{k} {fmt(v['mois'])}" for k, v in sorted(t["par_source"].items(), key=lambda kv: -kv[1]["mois"]) if v["mois"])
    return (f"Aujourd'hui {fmt(t['jour'])}, sur 7 jours {fmt(t['semaine'])}, ce mois-ci {fmt(t['mois'])}, "
            f"depuis le début {fmt(t['total'])} ({t['n']} ventes)." + (f" Ce mois par source : {src}." if src else ""))


def revenus_status(refresh: bool = True):
    """Outil : relit les mails (si demandé) puis résume les revenus."""
    if refresh and enabled():
        try:
            check(announce=False)
        except Exception:
            pass
    return summary()


def start():
    def loop():
        time.sleep(150)
        while True:
            try:
                check()
            except Exception:
                pass
            time.sleep(EVERY)
    threading.Thread(target=loop, daemon=True).start()


SPECS = [
    ("revenus_status", "Revenus d'après les mails de vente (Shopify, Amazon KDP, Systeme.io, Stripe, PayPal, Etsy) : « combien j'ai gagné ? », « mes revenus », « gains du mois ». Totaux jour / 7 jours / mois / depuis le début et par source. refresh=true relit Gmail.",
     {"type": "object", "properties": {"refresh": {"type": "boolean"}}, "required": []}),
]
FUNCS = {"revenus_status": revenus_status}
DANGEROUS = set()


if __name__ == "__main__":   # auto-test : python revenus.py
    for txt, v in [("19,00 €", 19.0), ("€19.00", 19.0), ("EUR 19", 19.0), ("19 EUR", 19.0), ("1 234,56 €", 1234.56),
                   ("1.234,56 €", 1234.56), ("€1,234.56", 1234.56), ("12,5€", 12.5), ("Total : 45 euros", 45.0)]:
        a = amounts(txt)
        assert a and a[0][0] == v, (txt, a)
    assert amounts("rien ici, 2026 et 12 articles") == []
    now = datetime.datetime(2026, 12, 14, 12, 0)
    cases = [
        ("Shopify <mailer@shopify.com>", "[Ma Boutique] Commande n° #1042 passée par Paul", "Total de la commande : 29,90 € EUR", "Shopify", "vente", 29.9, "1042"),
        ("Shopify <mailer@shopify.com>", "Nouvelle commande : #1043", "Sous-total 10,00 €\nTotal €34.50", "Shopify", "vente", 34.5, "1043"),
        ("Shopify Payments <payments@shopify.com>", "Votre versement Shopify Payments de 312,40 € est en route", "", "Shopify", "versement", 312.4, ""),
        ("Amazon KDP <kdp-noreply@amazon.com>", "Vos redevances KDP : paiement de EUR 87.15", "Royalty payment", "Amazon KDP", "vente", 87.15, ""),
        ("Systeme.io <no-reply@systeme.io>", "Nouvelle vente : Guide complet", "Montant : 47,00 €\nCommande : SY99812", "Systeme.io", "vente", 47.0, "SY99812"),
        ("Stripe <receipts@stripe.com>", "Paiement reçu de 19 EUR", "", "Stripe", "vente", 19.0, ""),
        ("service@paypal.fr", "Vous avez reçu un paiement de 1 250,00 €", "", "PayPal", "vente", 1250.0, ""),
        ("Etsy <transaction@etsy.com>", "Vous avez réalisé une vente !", "Total de la commande : €12.00\nCommande n° 3456789012", "Etsy", "vente", 12.0, "3456789012"),
    ]
    for s, sub, body, src, kind, amt, ref in cases:
        r = extract(s, sub, body, "2026-12-14T09:00")
        assert r and (r["source"], r["kind"], r["amount"], r["ref"]) == (src, kind, amt, ref), (sub, r)
    assert extract("Shopify <mailer@shopify.com>", "Remboursement de la commande #1042", "Total 29,90 €") is None
    assert extract("promo@autre.fr", "Paiement reçu 19 €", "") is None
    assert extract("Stripe <receipts@stripe.com>", "Paiement reçu", "pas de montant") is None
    es = [extract(s, sub, body, d) for (s, sub, body, *_), d in zip(cases[:3] + cases[3:5], ["2026-12-14T09:00", "2026-12-10T09:00", "2026-12-14T08:00", "2026-11-20T09:00", "2026-12-14T07:00"])]
    t = totals(es, now)
    assert (t["jour"], t["semaine"], t["total"], t["n"]) == (76.9, 111.4, 198.55, 4), t   # le versement est exclu
    assert t["mois"] == 111.4 and t["par_source"]["Shopify"]["total"] == 64.4, t
    print("revenus : auto-test OK")
