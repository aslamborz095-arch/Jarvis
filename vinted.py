"""Ventes Vinted : lit les mails vinted.fr via l'accès Gmail de google_apps (même mécanique que leboncoin.py).

- Détecte : offre reçue, message d'acheteur, article vendu (colis à envoyer), colis envoyé, transaction finalisée
  (argent disponible), article mis en favori, annonce en ligne / supprimée.
- État local dans data/vinted.json (dédoublonné par id de mail). Vérification toutes les 20 min.
- Annonce vocale pour offre, message et vente (à expédier). Gmail non connecté : module inactif.
"""
import re, json, time, pathlib, datetime, threading

BASE = pathlib.Path(__file__).parent
FILE = BASE / "data" / "vinted.json"
EVERY = 20 * 60
_lock = threading.Lock()

# le premier qui correspond gagne (sujet d'abord, puis sujet + début du corps, en minuscules)
EVENTS = [
    ("offre", r"nouvelle offre|fait une offre|t'a fait une offre|vous a fait une offre|offre pour|prix plus bas"),
    ("finalisée", r"transaction (est )?(finalisée|terminée|réussie)|argent (est )?disponible|porte-monnaie|a confirmé la réception|commande (est )?terminée|paiement (a été )?(transféré|versé)"),
    ("envoyé", r"colis (a été )?(envoyé|déposé|expédié|pris en charge)|^ton colis .*a été (envoyé|expédié|déposé)|^votre colis .*a été (envoyé|expédié|déposé)|bordereau utilisé|en cours d'acheminement"),
    ("vendu", r"a été vendu|tu as vendu|vous avez vendu|a acheté|nouvelle commande|envoie (ton|le) colis|envoyez (votre|le) colis|bordereau d'envoi|à envoyer|vente confirmée"),
    ("message", r"nouveau message|t'a envoyé un message|vous a envoyé un message|a répondu|t'a écrit|message de "),
    ("favori", r"favori|a aimé ton article|a ajouté .* à ses favoris"),
    ("supprimée", r"a été supprimé|a été masqué|n'est plus visible|retiré"),
    ("en ligne", r"est en ligne|a été publié|article publié|mis en ligne"),
]
LABEL = {"offre": "offre reçue", "message": "message d'acheteur", "vendu": "vendu, à expédier", "envoyé": "colis envoyé",
         "finalisée": "transaction finalisée", "favori": "mis en favori", "supprimée": "annonce supprimée", "en ligne": "en ligne"}
URGENT = ("offre", "message", "vendu")
CLOSED = ("finalisée", "supprimée")
QUOTED = re.compile(r"«\s*([^»]{3,160}?)\s*»|[\"“”]\s*([^\"“”]{3,160}?)\s*[\"“”]")
AFTER = re.compile(r"\b(?:pour|sur|concernant|de ton article|de votre article|ton article|votre article)\s*:?\s+(.{3,160}?)\s*(?:$|\.|!|\s—\s|\s-\s\d)", re.I)


def _read():
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"items": {}, "seen": [], "init": False}


def _write(d):
    FILE.parent.mkdir(exist_ok=True)
    FILE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def enabled():
    import parcels
    return parcels.enabled()


def _price(txt):
    m = re.search(r"(?:nouvelle offre|offre)\s*:?\s*(\d+(?:[.,]\d{1,2})?)\s*€", txt, re.I) or re.search(r"(\d+(?:[.,]\d{1,2})?)\s*€", txt)
    return m.group(1).replace(",", ".") + " €" if m else ""


def extract(sender, subject, body, date=""):
    """→ dict {title, event, price, date, subject} ou None si le mail n'est pas une notification Vinted."""
    if "vinted." not in sender.lower():
        return None
    head = body[:1500]
    low = (subject + "\n" + head).lower()
    event = next((e for e, rx in EVENTS if re.search(rx, subject.lower())), "") \
        or next((e for e, rx in EVENTS if re.search(rx, low)), "")
    if not event:
        return None
    m = QUOTED.search(subject) or AFTER.search(subject) or QUOTED.search(head)
    title = next((g for g in m.groups() if g), "").strip() if m else ""
    return {"title": title or "article", "event": event, "price": _price(head) if event == "offre" else "",
            "date": date, "subject": subject.strip()[:120]}


def _announce(e):
    what = {"offre": "Nouvelle offre Vinted", "message": "Nouveau message Vinted", "vendu": "Article vendu sur Vinted, colis à envoyer"}[e["event"]]
    extra = f" à {e['price'].replace('.', ',')}" if e.get("price") else ""
    txt = f"{what}{extra} pour {e['title']}." if e["title"] != "article" else f"{what}{extra}, monsieur."
    try:
        import wake
        wake.push("vinted", text=txt)
        threading.Thread(target=wake.speak, args=(txt,), daemon=True).start()
    except Exception:
        pass


def check(announce=True, days=30):
    """Lit les nouveaux mails Vinted, met à jour l'état, renvoie les nouveaux événements."""
    if not enabled():
        return []
    import google_apps, parcels
    with _lock:
        st = _read()
        q = f"from:vinted.fr newer_than:{int(days)}d"
        ids = [m["id"] for m in google_apps._api("GET", f"{google_apps.G}/messages", params={"q": q, "maxResults": 50}).get("messages", [])]
        mails = []
        for i in [i for i in ids if i not in st["seen"]][:40]:
            try:
                mails.append((i,) + parcels._fetch(i))
            except Exception:
                continue
        evs = []
        for mid, sender, subject, body, dt in sorted(mails, key=lambda m: m[4]):
            st["seen"].append(mid)
            e = extract(sender, subject, body, dt.isoformat(timespec="minutes"))
            if not e:
                continue
            a = st["items"].setdefault(e["title"], {"title": e["title"], "events": []})
            a["events"] = (a["events"] + [{"event": e["event"], "date": e["date"], "price": e["price"], "id": mid}])[-10:]
            a["last"], a["date"], a["active"] = e["event"], e["date"], e["event"] not in CLOSED
            if e["price"]:
                a["price"] = e["price"]
            evs.append(e)
        st["seen"] = st["seen"][-400:]
        first = not st.get("init")
        st["init"] = True
        _write(st)
    if first:
        return []   # première lecture : état de départ, pas d'annonce en rafale
    now = datetime.datetime.now()
    for e in evs:
        if announce and e["event"] in URGENT and now - datetime.datetime.fromisoformat(e["date"]) < datetime.timedelta(days=2):
            _announce(e)
    return evs


def listing(days=7):
    """Articles à traiter (offres, messages, à expédier), en cours, terminés récemment."""
    st = _read()
    cut = (datetime.datetime.now() - datetime.timedelta(days=days)).isoformat(timespec="minutes")
    stale = (datetime.datetime.now() - datetime.timedelta(days=60)).isoformat(timespec="minutes")
    items = list(st["items"].values())
    urgent = sorted([a for a in items if a.get("last") in URGENT and a["date"] >= cut], key=lambda a: a["date"], reverse=True)
    actives = sorted([a for a in items if a.get("active") and a not in urgent and a["date"] >= stale], key=lambda a: a["date"], reverse=True)
    closed = sorted([a for a in items if not a.get("active") and a["date"] >= cut], key=lambda a: a["date"], reverse=True)
    return {"urgent": urgent, "actives": actives, "terminees": closed, "active": enabled()}


def summary():
    """Phrase(s) parlée(s) pour « où en sont mes ventes Vinted ? » (état local, sans réseau)."""
    if not enabled():
        return "Gmail n'est pas connecté, monsieur : je ne peux pas suivre vos ventes Vinted."
    l = listing()
    if not (l["urgent"] or l["actives"] or l["terminees"]):
        return "Aucune activité Vinted récente, monsieur."
    out = [f"{a['title']} : {LABEL[a['last']]}" + (f" ({a['price'].replace('.', ',')})" if a["last"] == "offre" and a.get("price") else "")
           for a in l["urgent"][:4]]
    if l["actives"]:
        out.append(f"{len(l['actives'])} article(s) en cours : " + ", ".join(f"{a['title'][:40]} ({LABEL[a['last']]})" for a in l["actives"][:4]))
    if l["terminees"]:
        out.append("terminé : " + ", ".join(f"{a['title'][:40]} ({LABEL[a['last']]})" for a in l["terminees"][:3]))
    n = len(l["urgent"])
    return (f"Vinted : {n} à traiter. " if n else "Vinted : rien d'urgent. ") + " ; ".join(out) + "."


def vinted_status(refresh: bool = True):
    """Outil : relit les mails (si demandé) puis résume les ventes Vinted."""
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
    ("vinted_status", "Ventes Vinted d'après les mails : offres, messages d'acheteurs, articles vendus à expédier, colis envoyés, transactions finalisées : « où en sont mes ventes Vinted ? », « des offres sur Vinted ? ». refresh=true relit Gmail.",
     {"type": "object", "properties": {"refresh": {"type": "boolean"}}, "required": []}),
]
FUNCS = {"vinted_status": vinted_status}
DANGEROUS = set()


if __name__ == "__main__":   # auto-test : python vinted.py
    T = "Xiaomi Smart Band 11 Active noir – état neuf, complet en boîte"
    S = "L'équipe Vinted <no-reply@vinted.fr>"
    cases = [
        (S, f"Nouvelle offre pour {T}", "fig38 vient de faire une offre pour acheter ton article. Nouvelle offre : 45,00 €", "offre"),
        (S, f"Tu as reçu un nouveau message concernant « {T} »", "", "message"),
        (S, f"Ton article « {T} » a été vendu", "Envoie ton colis avant 5 jours.", "vendu"),
        (S, f"Ton colis pour « {T} » a été envoyé", "", "envoyé"),
        (S, f"La transaction pour « {T} » est finalisée", "Ton argent est disponible dans ton porte-monnaie.", "finalisée"),
    ]
    for s, sub, body, ev in cases:
        r = extract(s, sub, body)
        assert r and r["event"] == ev and r["title"] == T, (sub, r)
    assert extract(S, f"Nouvelle offre pour {T}", cases[0][2])["price"] == "45.00 €"
    assert extract("promo@autre.fr", "Nouveau message", "") is None
    assert extract(S, "Les tendances de la semaine", "") is None
    print("vinted : auto-test OK")
