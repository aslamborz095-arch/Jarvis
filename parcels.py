"""Suivi des colis : lit les mails de transporteurs/boutiques via l'accès Gmail de google_apps.

- Extrait transporteur, numéro de suivi, statut (expédié / en route / en livraison / point relais / livré) et date.
- État local dans data/parcels.json ; les changements de statut sont détectés à chaque vérification.
- Annonce vocale quand un colis passe « en livraison » ou « livré » (même canal que les rappels).
- Vérification toutes les 30 min. Gmail non connecté : le module reste inactif, sans erreur.
"""
import re, json, time, base64, pathlib, datetime, threading, html, hashlib

BASE = pathlib.Path(__file__).parent
FILE = BASE / "data" / "parcels.json"
EVERY = 30 * 60
_lock = threading.Lock()

# transporteur / boutique -> fragments reconnus dans l'expéditeur ou le texte
CARRIERS = [
    ("AliExpress", ("aliexpress", "cainiao")),
    ("Amazon", ("amazon.",)),
    ("DPD", ("dpd.", "dpdgroup", "predict")),
    ("Colissimo", ("colissimo", "laposte.fr", "la poste", "lapostegroupe")),
    ("Chronopost", ("chronopost",)),
    ("UPS", ("ups.com", "united parcel")),
    ("GLS", ("gls-", "gls.", "gls-group")),
    ("Mondial Relay", ("mondialrelay", "mondial relay", "inpost")),
    ("Vinted", ("vinted",)),
    ("Leboncoin", ("leboncoin",)),
    ("FedEx", ("fedex",)),
    ("DHL", ("dhl.", "dhl express")),
    ("Cdiscount", ("cdiscount",)),
    ("Temu", ("temu",)),
    ("Shein", ("shein",)),
    ("Relais Colis", ("relais colis", "relaiscolis")),
]
SENDERS = ("aliexpress OR cainiao OR amazon OR dpd OR colissimo OR laposte OR chronopost OR ups OR gls-group OR mondialrelay OR inpost "
           "OR vinted OR leboncoin OR fedex OR dhl OR cdiscount OR temu OR shein OR relaiscolis")

# statuts, du plus avancé au moins avancé : le premier qui correspond gagne
STATUSES = [
    ("livré", r"a été livré|est livré|vient d'être livré|livraison effectuée|colis livré|déposé dans|remis (à|au)|delivered|a été distribué|your package was delivered|retiré"),
    ("point relais", r"point relais|point de retrait|prêt à être retiré|à retirer|disponible (en|au|dans)|pick-?up point|locker|consigne|available for pickup|ready for collection"),
    ("en livraison", r"en cours de livraison|en livraison|livré aujourd'hui|sera livré aujourd|livreur|out for delivery|tournée de livraison|arrive aujourd|prévu(e)? aujourd|aujourd'hui entre"),
    ("en route", r"en transit|en route|acheminement|in transit|en cours d'acheminement|pris en charge|arrivé (au|à) (centre|hub|dépôt)|départ du|on its way|plateforme|centre de tri|traité par"),
    ("expédié", r"expédi|shipped|dispatch|a quitté l'entrepôt|préparation terminée|shipment|envoyé"),
]
RANK = {"expédié": 1, "en route": 2, "en livraison": 3, "point relais": 3, "livré": 4}
ACTIVE = ("expédié", "en route", "en livraison", "point relais")

KW = r"(?:suivi|tracking|track|colis|parcel|numéro|n°|no\.?|référence|lettre de voiture|waybill)[^0-9A-Za-z]{0,40}"
PATTERNS = [   # numéros à forme reconnaissable, sans contexte nécessaire
    re.compile(r"\b([A-Z]{2}\d{9}[A-Z]{2})\b"),                 # S10 : LV080035669FR, CN…, RR…
    re.compile(r"\b(1Z[0-9A-Z]{16})\b"),                         # UPS
    re.compile(r"\b([0-9][A-Z]\d{11})\b"),                       # Colissimo 6A12345678901
    re.compile(r"\b(\d{3}-\d{7}-\d{7})\b"),                      # commande Amazon
]
CTX_NUM = re.compile(KW + r"([0-9]{8,20})\b", re.I)               # numérique seulement après un mot-clé
CTX_ALNUM = re.compile(KW + r"([A-Z0-9]{10,24})\b")


def _read():
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"parcels": {}, "seen": [], "init": False}


def _write(d):
    FILE.parent.mkdir(exist_ok=True)
    FILE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def enabled():
    try:
        import google_apps
        return google_apps.TOKEN.exists() and google_apps.CLIENT.exists()
    except Exception:
        return False


# ---------- extraction ----------
def _strip_html(h):
    h = re.sub(r"(?is)<(script|style).*?</\1>", " ", h)
    return html.unescape(re.sub(r"<[^>]+>", " ", h))


def extract(sender, subject, body, date=""):
    """→ dict {carrier, tracking, status, date, title} ou None si le mail n'est pas un suivi de colis."""
    text = f"{subject}\n{body}"[:6000]
    low = (sender + " " + subject + " " + text).lower()
    carrier = next((n for n, fr in CARRIERS if any(f in sender.lower() for f in fr)), "") \
        or next((n for n, fr in CARRIERS if any(f in low for f in fr)), "")
    status = next((s for s, rx in STATUSES if re.search(rx, (subject + "\n" + body[:2500]).lower())), "")
    tracking = ""
    for rx in PATTERNS:
        m = rx.search(text)
        if m:
            tracking = m.group(1)
            break
    if not tracking:
        m = CTX_NUM.search(text) or CTX_ALNUM.search(text)
        if m and re.search(r"\d", m.group(1)):
            tracking = m.group(1)
    if not status or not (carrier or tracking):
        return None
    if not tracking and not re.search(r"colis|commande|livraison|parcel|order|package|envoi", low):
        return None
    if not carrier:
        carrier = ("Colissimo" if re.fullmatch(r"[0-9][A-Z]\d{11}", tracking) else "UPS" if tracking.startswith("1Z")
                   else "La Poste" if re.fullmatch(r"[A-Z]{2}\d{9}FR", tracking) else "Colis")
    return {"carrier": carrier, "tracking": tracking, "status": status, "date": date, "title": subject.strip()[:100]}


def _key(p):
    return p["tracking"] or hashlib.md5((p["carrier"] + p["title"]).lower().encode()).hexdigest()[:10]


# ---------- Gmail ----------
def _fetch(mid):
    import google_apps
    d = google_apps._api("GET", f"{google_apps.G}/messages/{mid}", params={"format": "full"})
    h = {x["name"].lower(): x["value"] for x in d["payload"].get("headers", [])}
    body = google_apps._body(d["payload"])
    if not body:
        body = _strip_html(_html(d["payload"])) or d.get("snippet", "")
    dt = datetime.datetime.fromtimestamp(int(d.get("internalDate", "0")) / 1000)
    return h.get("from", ""), h.get("subject", ""), body, dt


def _html(p):
    if p.get("mimeType") == "text/html" and p.get("body", {}).get("data"):
        return base64.urlsafe_b64decode(p["body"]["data"]).decode("utf-8", "replace")
    for sub in p.get("parts", []) or []:
        t = _html(sub)
        if t:
            return t
    return ""


def _announce(p, old):
    who = p["carrier"] if p["carrier"] != "Colis" else "Un colis"
    if p["status"] == "en livraison":
        txt = f"Monsieur, votre colis {who} est en cours de livraison."
    elif p["status"] == "livré":
        txt = f"Monsieur, votre colis {who} vient d'être livré."
    else:
        return
    try:
        import wake
        wake.push("parcel", text=txt)
        threading.Thread(target=wake.speak, args=(txt,), daemon=True).start()
    except Exception:
        pass


def check(announce=True, days=30):
    """Lit les nouveaux mails de suivi, met à jour l'état, renvoie la liste des changements."""
    if not enabled():
        return []
    with _lock:
        st = _read()
        import google_apps
        q = f"(from:({SENDERS}) OR label:Colis OR subject:(colis OR livraison OR suivi OR tracking OR livré OR expédié)) newer_than:{int(days)}d"
        ids = [m["id"] for m in google_apps._api("GET", f"{google_apps.G}/messages", params={"q": q, "maxResults": 50}).get("messages", [])]
        new = [i for i in ids if i not in st["seen"]][:40]
        mails = []
        for i in new:
            try:
                mails.append((i,) + _fetch(i))
            except Exception:
                continue
        changes = []
        for mid, sender, subject, body, dt in sorted(mails, key=lambda m: m[4]):
            st["seen"].append(mid)
            p = extract(sender, subject, body, dt.isoformat(timespec="minutes"))
            if not p:
                continue
            k = _key(p)
            old = st["parcels"].get(k)
            if old and old["date"] > p["date"]:
                continue   # mail plus ancien que l'état connu
            if old and old["status"] == p["status"]:
                old["date"] = p["date"]
                continue
            if old and RANK[p["status"]] < RANK[old["status"]] and old["status"] == "livré":
                continue
            st["parcels"][k] = p
            changes.append((p, old["status"] if old else ""))
        st["seen"] = st["seen"][-400:]
        first = not st.get("init")
        st["init"] = True
        _write(st)
    if first:
        return []   # première lecture : état de départ, pas d'annonce en rafale
    now = datetime.datetime.now()
    for p, old in changes:
        recent = now - datetime.datetime.fromisoformat(p["date"]) < datetime.timedelta(days=2)
        if announce and recent and p["status"] in ("en livraison", "livré"):
            _announce(p, old)
    return [{"parcel": p, "old": o} for p, o in changes]


# ---------- lecture de l'état ----------
def listing(delivered_days=7):
    """Colis en cours (plus récents d'abord) puis livrés récents."""
    st = _read()
    cut = (datetime.datetime.now() - datetime.timedelta(days=delivered_days)).isoformat(timespec="minutes")
    stale = (datetime.datetime.now() - datetime.timedelta(days=45)).isoformat(timespec="minutes")
    ps = list(st["parcels"].values())
    cur = [p for p in ps if p["status"] in ACTIVE and p["date"] >= stale]
    cur.sort(key=lambda p: p["date"], reverse=True)
    cur.sort(key=lambda p: -RANK[p["status"]])   # tri stable : plus avancé d'abord, puis plus récent
    done = sorted([p for p in ps if p["status"] == "livré" and p["date"] >= cut], key=lambda p: p["date"], reverse=True)
    # « en livraison » sans suite depuis 3 jours : le mail de livraison n'est jamais venu, ne plus l'annoncer comme en cours
    vieux = (datetime.datetime.now() - datetime.timedelta(days=3)).isoformat(timespec="minutes")
    muets = [p for p in cur if p["status"] == "en livraison" and p["date"] < vieux]
    return {"en_cours": [p for p in cur if p not in muets], "sans_suite": muets, "livres": done, "active": enabled()}


def _when(iso):
    d = datetime.datetime.fromisoformat(iso)
    return "aujourd'hui" if d.date() == datetime.date.today() else f"le {d:%d/%m}"


def summary():
    """Phrase(s) parlée(s) pour « où en sont mes colis ? » (état local, sans réseau)."""
    if not enabled():
        return "Gmail n'est pas connecté, monsieur : je ne peux pas suivre vos colis."
    l = listing()
    if not l["en_cours"] and not l["livres"] and not l["sans_suite"]:
        return "Aucun colis en cours, monsieur."
    out = []
    for p in l["en_cours"][:6]:
        out.append(f"{p['carrier']} : {p['status']} (mail {_when(p['date'])})")
    if len(l["en_cours"]) > 6:
        out.append(f"et {len(l['en_cours']) - 6} autre(s)")
    if l["sans_suite"]:
        out.append("sans nouvelles, sans doute livré : " + ", ".join(f"{p['carrier']} (en livraison {_when(p['date'])})" for p in l["sans_suite"][:4]))
    if l["livres"]:
        out.append(f"{len(l['livres'])} livré(s) récemment : " + ", ".join(p["carrier"] for p in l["livres"][:4]))
    n = len(l["en_cours"])
    return (f"{n} colis en cours. " if n else "Rien en cours. ") + " ; ".join(out) + "."


def parcels_status(refresh: bool = True):
    """Outil : relit les mails (si demandé) puis résume l'état des colis."""
    if refresh and enabled():
        try:
            check(announce=False)
        except Exception:
            pass
    return summary()


def start():
    def loop():
        time.sleep(90)
        while True:
            try:
                check()
            except Exception:
                pass
            time.sleep(EVERY)
    threading.Thread(target=loop, daemon=True).start()


SPECS = [
    ("parcels_status", "Suivi des colis (AliExpress, Amazon, DPD, Colissimo…) d'après les mails : « où en sont mes colis ? ». refresh=true relit Gmail.",
     {"type": "object", "properties": {"refresh": {"type": "boolean"}}, "required": []}),
]
FUNCS = {"parcels_status": parcels_status}
DANGEROUS = set()
