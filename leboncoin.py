"""Ventes leboncoin : lit les mails leboncoin.fr via l'accès Gmail de google_apps (même mécanique que parcels.py).

- Détecte : message d'acheteur, offre reçue, vente/paiement confirmé, annonce en ligne / modifiée / expirée.
- État local dans data/leboncoin.json (dédoublonné par id de mail). Vérification toutes les 20 min.
- Annonce vocale quand un message d'acheteur ou une offre arrive. Gmail non connecté : module inactif.
"""
import re, json, time, pathlib, datetime, threading

BASE = pathlib.Path(__file__).parent
FILE = BASE / "data" / "leboncoin.json"
EVERY = 20 * 60
_lock = threading.Lock()

# type d'événement : le premier qui correspond gagne (sujet + début du corps, en minuscules)
EVENTS = [
    ("offre", r"offre|propose (un|de)|proposition de prix|nouvelle proposition"),
    ("vendu", r"paiement (reçu|confirmé|effectué)|vous avez vendu|vente (confirmée|conclue|finalisée)|votre vente|a été vendu|argent (reçu|versé)|virement"),
    ("message", r"nouveau message|vous avez reçu un message|a répondu|vous a écrit|message de "),
    ("expirée", r"expir|a été désactivée|a été supprimée|n'est plus en ligne|retirée"),
    ("modifiée", r"modification de votre annonce|annonce (a été )?modifiée|mise à jour de votre annonce"),
    ("en ligne", r"est en ligne|est en cours de diffusion|a été publiée|annonce publiée|annonce est maintenant en ligne"),
]
LABEL = {"message": "message d'acheteur", "offre": "offre reçue", "vendu": "vendu", "expirée": "annonce expirée",
         "modifiée": "annonce modifiée", "en ligne": "annonce en ligne"}
CLOSED = ("vendu", "expirée")
TITLE = re.compile(r"«\s*([^»]{3,160}?)\s*»|[\"“”]\s*([^\"“”]{3,160}?)\s*[\"“”]")


def _read():
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"ads": {}, "seen": [], "init": False}


def _write(d):
    FILE.parent.mkdir(exist_ok=True)
    FILE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def enabled():
    import parcels
    return parcels.enabled()


def extract(sender, subject, body, date=""):
    """→ dict {title, event, date, subject} ou None si le mail n'est pas une notification leboncoin."""
    if "leboncoin.fr" not in sender.lower():
        return None
    low = (subject + "\n" + body[:1500]).lower()
    event = next((e for e, rx in EVENTS if re.search(rx, subject.lower())), "") \
        or next((e for e, rx in EVENTS if re.search(rx, low)), "")
    if not event:
        return None
    m = TITLE.search(subject) or TITLE.search(body[:1500])
    title = next((g for g in m.groups() if g), "").strip() if m else ""
    return {"title": title or "annonce", "event": event, "date": date, "subject": subject.strip()[:120]}


def _announce(e):
    what = "Nouveau message leboncoin" if e["event"] == "message" else "Nouvelle offre leboncoin"
    txt = f"{what} pour {e['title']}." if e["title"] != "annonce" else f"{what}, monsieur."
    try:
        import wake
        wake.push("leboncoin", text=txt)
        threading.Thread(target=wake.speak, args=(txt,), daemon=True).start()
    except Exception:
        pass


def check(announce=True, days=30):
    """Lit les nouveaux mails leboncoin, met à jour l'état, renvoie les nouveaux événements."""
    if not enabled():
        return []
    import google_apps, parcels
    with _lock:
        st = _read()
        q = f"from:leboncoin.fr newer_than:{int(days)}d"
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
            a = st["ads"].setdefault(e["title"], {"title": e["title"], "events": []})
            a["events"] = (a["events"] + [{"event": e["event"], "date": e["date"], "id": mid}])[-10:]
            a["last"], a["date"], a["active"] = e["event"], e["date"], e["event"] not in CLOSED
            evs.append(e)
        st["seen"] = st["seen"][-400:]
        first = not st.get("init")
        st["init"] = True
        _write(st)
    if first:
        return []   # première lecture : état de départ, pas d'annonce en rafale
    now = datetime.datetime.now()
    for e in evs:
        if announce and e["event"] in ("message", "offre") and now - datetime.datetime.fromisoformat(e["date"]) < datetime.timedelta(days=2):
            _announce(e)
    return evs


def listing(days=7):
    """Annonces actives (messages/offres d'abord) et événements récents."""
    st = _read()
    cut = (datetime.datetime.now() - datetime.timedelta(days=days)).isoformat(timespec="minutes")
    stale = (datetime.datetime.now() - datetime.timedelta(days=60)).isoformat(timespec="minutes")
    ads = list(st["ads"].values())
    urgent = sorted([a for a in ads if a.get("last") in ("message", "offre") and a["date"] >= cut], key=lambda a: a["date"], reverse=True)
    actives = sorted([a for a in ads if a.get("active") and a not in urgent and a["date"] >= stale], key=lambda a: a["date"], reverse=True)
    closed = sorted([a for a in ads if not a.get("active") and a["date"] >= cut], key=lambda a: a["date"], reverse=True)
    return {"urgent": urgent, "actives": actives, "terminees": closed, "active": enabled()}


def summary():
    """Phrase(s) parlée(s) pour « où en sont mes ventes ? » (état local, sans réseau)."""
    if not enabled():
        return "Gmail n'est pas connecté, monsieur : je ne peux pas suivre vos ventes leboncoin."
    l = listing()
    if not (l["urgent"] or l["actives"] or l["terminees"]):
        return "Aucune activité leboncoin récente, monsieur."
    out = [f"{a['title']} : {LABEL[a['last']]}" for a in l["urgent"][:4]]
    if l["actives"]:
        out.append(f"{len(l['actives'])} annonce(s) en ligne : " + ", ".join(a["title"][:40] for a in l["actives"][:4]))
    if l["terminees"]:
        out.append("terminé : " + ", ".join(f"{a['title'][:40]} ({LABEL[a['last']]})" for a in l["terminees"][:3]))
    n = len(l["urgent"])
    return (f"{n} à traiter. " if n else "Rien d'urgent. ") + " ; ".join(out) + "."


def leboncoin_status(refresh: bool = True):
    """Outil : relit les mails (si demandé) puis résume les ventes."""
    if refresh and enabled():
        try:
            check(announce=False)
        except Exception:
            pass
    return summary()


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
    ("leboncoin_status", "Ventes leboncoin d'après les mails : messages d'acheteurs, offres, ventes, annonces en ligne : « où en sont mes ventes ? », « mes annonces leboncoin ». refresh=true relit Gmail.",
     {"type": "object", "properties": {"refresh": {"type": "boolean"}}, "required": []}),
]
FUNCS = {"leboncoin_status": leboncoin_status}
DANGEROUS = set()


if __name__ == "__main__":   # auto-test : python leboncoin.py
    T = "Apple Watch SE 44 mm noire – GPS – avec boîte et chargeur"
    S = "no-reply@leboncoin.fr"
    cases = [
        (S, f'La modification de votre annonce "{T}" est en ligne', "modifiée"),
        (S, f"Vous avez reçu un message pour « {T} »", "message"),
        (S, f"Nouveau message de Paul à propos de « {T} »", "message"),
        (S, f"Paul vous a fait une offre sur «{T}»", "offre"),
        (S, f"Paiement reçu pour « {T} »", "vendu"),
        (S, f"Votre annonce « {T} » a expiré", "expirée"),
        (S, f"Votre annonce « {T} » est en ligne", "en ligne"),
    ]
    for s, sub, ev in cases:
        r = extract(s, sub, "")
        assert r and r["event"] == ev and r["title"] == T, (sub, r)
    assert extract("promo@autre.fr", "Nouveau message", "") is None
    assert extract(S, "Bienvenue sur leboncoin", "") is None
    print("leboncoin : auto-test OK")
