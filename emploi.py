"""Emploi : lit les mails d'offres d'emploi (Adecco, QAPA, Indeed, France Travail, HelloWork, Welcome to the Jungle, jobs.ch, jobup.ch, LinkedIn, agences d'intérim) via Gmail (même mécanique que admin_mail.py).

- Ne garde QUE les offres du profil : agent de sûreté/sécurité, SSIAP, APS, surveillance, sûreté hospitalière, aéroportuaire, et tout ce qui est en Suisse. Le reste est ignoré en silence (compteur « X offres hors profil ignorées »).
- Section « Emploi » sur /tableau, annonce vocale pour chaque nouvelle offre qui correspond. État dans data/emploi.json.
- Vérification toutes les 20 min. Gmail non connecté : module inactif.
"""
import re, json, time, pathlib, datetime, threading, unicodedata

BASE = pathlib.Path(__file__).parent
FILE = BASE / "data" / "emploi.json"
EVERY = 20 * 60
_lock = threading.Lock()

# Expéditeurs d'offres d'emploi : nom affiché -> fragments de domaine (modifiable)
SOURCES = {
    "Adecco": ("adecco",), "QAPA": ("qapa",), "Indeed": ("indeed",), "France Travail": ("francetravail", "pole-emploi"),
    "HelloWork": ("hellowork", "regionsjob", "meteojob"), "Welcome to the Jungle": ("welcometothejungle",),
    "jobs.ch": ("jobs.ch",), "jobup.ch": ("jobup.ch",), "LinkedIn": ("linkedin",),
    "Intérim": ("randstad", "manpower", "synergie", "crit-job", "crit-interim", "proman", "start-people", "partnaire", "temporis", "supplay", "interim", "gigroup", "samsic", "triangle"),
}
SUISSE_SOURCES = ("jobs.ch", "jobup.ch")   # tout mail de ces sites est considéré « Suisse » (mettre () pour ne s'y fier qu'aux mots-clés)

# Mots-clés du profil, sur texte sans accents ni majuscules (expressions régulières). À éditer librement.
PROFIL = [
    r"agents? de (surete|securite)", r"agents? (de )?(surete|securite)", r"\bssiap\b", r"\baps\b", r"surveillance", r"surveillant",
    r"surete hospitaliere", r"securite hospitaliere", r"aeroportuaire", r"surete aeroportuaire", r"securite incendie", r"agents? cynophile",
    r"securite privee", r"gardiennage", r"controle d.acces", r"rondier", r"vigile", r"protection (des )?(biens|personnes)",
]
SUISSE = [r"\bsuisse\b", r"switzerland", r"schweiz", r"\bgeneve\b", r"geneva", r"lausanne", r"\bvaud\b", r"fribourg", r"neuchatel", r"\bvalais\b", r"\bsion\b", r"martigny", r"\bzurich\b", r"\bbale\b", r"\bberne?\b", r"\bjura\b", r"lugano", r"\bcanton de\b"]
RX_PROFIL = re.compile("|".join(PROFIL))
RX_SUISSE = re.compile("|".join(SUISSE))
# Mails de compte / publicité : jamais des offres
IGNORE = re.compile(r"\d+ conseils|entretien annuel|coach d.entretien|vos posts?|impressions|bienvenue|welcome|activez? votre compte|confirmez? (votre )?(adresse|e-?mail)|mot de passe|newsletter|d[ée]sinscri|conseils? (cv|carri[èe]re)|salaire moyen|webinaire|"
                    r"(consult|vu|regard)\w* votre profil|actualit[ée]s? des entreprises|formation continue|vous (suit|a envoyé)\b|profil populaire|jeux? de r[ée]flexion|jouent? [àa]|[àa] vous de jouer|invitation [àa] (rejoindre|se connecter|vous connecter)|"
                    r"nouveaux? messages?|anniversaire|candidature (a [ée]t[ée]|envoy|re[çc]ue|vue)", re.I)
# « IT Manager chez Sigma Suisse » : un métier précis, en Suisse, mais pas le sien
AUTRE_METIER = re.compile(r"\bchez\b|\bat\b", re.I)
INFORMATIQUE = re.compile(r"netsecops|devsecops|product security|application security|poste de à distance|chatgpt|\bSAP\b|cyber|information security|security (?:operations|engineer|architect|analyst|consultant|officer \(ciso)|\bCISO\b|\bSOC\b|\bIT\b|cloud|network|technology|authorizations|d[ée]velopp|technicien", re.I)      # « Security » d'ordinateur, ou maintenance d'appareils
VAGUE = re.compile(r"suggestions? d.offres|nouvelles offres (?:pour vous|d.emploi)$|offres? (?:du jour|de la semaine)", re.I)
SECURITE = re.compile(r"s[ée]curit|security|s[ûu]ret|guard|surveill|ssiap|vigile", re.I)


def autre_metier(raison, subject):
    if INFORMATIQUE.search(subject) and not re.search(r"agents?\b|ssiap", subject, re.I):
        return True
    return raison == "Suisse" and bool(AUTRE_METIER.search(subject)) and not SECURITE.search(subject)


QUERY_WORDS = sorted({f for fr in SOURCES.values() for f in fr})
QUERY = "(" + " OR ".join(f"from:{w}" for w in QUERY_WORDS) + ")"


def _norm(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def classify(sender, subject, body=""):
    """→ dict {source, raison, hors_profil} ou None si ce n'est pas un mail d'offre d'emploi.
    hors_profil=True : offre reconnue mais qui ne correspond pas au profil (à compter sans l'afficher)."""
    snd = sender.lower()
    src = next((nom for nom, fr in SOURCES.items() if any(f in snd for f in fr)), "")
    if not src or IGNORE.search(subject):
        return None
    txt = _norm(subject + " " + body[:2000])
    m = RX_PROFIL.search(txt)
    if m:
        return {"source": src, "raison": "profil : " + m.group(0).strip(), "hors_profil": False}
    if any(d in snd for d in SUISSE_SOURCES) or RX_SUISSE.search(txt):
        return {"source": src, "raison": "Suisse", "hors_profil": autre_metier("Suisse", subject)}
    return {"source": src, "raison": "", "hors_profil": True}


def _read():
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"offres": [], "seen": [], "hors_profil": 0, "init": False}


def _write(d):
    FILE.parent.mkdir(exist_ok=True)
    FILE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def enabled():
    import parcels
    return parcels.enabled()


def _announce(e):
    txt = f"Monsieur, nouvelle offre d'emploi pour votre profil, via {e['source']} : {e['subject']}."
    try:
        import wake
        wake.push("emploi", text=txt)
        threading.Thread(target=wake.speak, args=(txt,), daemon=True).start()
    except Exception:
        pass


def check(announce=True, days=None):
    """Lit les nouveaux mails d'emploi, garde les offres du profil, compte les autres, renvoie les nouvelles offres."""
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
            if c["hors_profil"]:
                st["hors_profil"] = st.get("hors_profil", 0) + 1
                continue
            e = {"id": mid, "source": c["source"], "raison": c["raison"], "subject": re.sub(r"\s+", " ", subject).strip()[:140],
                 "date": dt.isoformat(timespec="minutes"), "done": False}
            st["offres"].append(e)
            new.append(e)
        st["seen"] = st["seen"][-600:]
        st["offres"] = st["offres"][-200:]
        first = not st.get("init")
        st["init"] = True
        _write(st)
    if first:
        return []   # première lecture : historique, pas d'annonce en rafale
    now = datetime.datetime.now()
    for e in new:
        if announce and not VAGUE.search(e["subject"]) and now - datetime.datetime.fromisoformat(e["date"]) < datetime.timedelta(days=2):
            _announce(e)
    return new


def listing(limit=15):
    """Offres du profil à voir, vues récentes, et nombre d'offres hors profil ignorées (pour /tableau)."""
    st = _read()
    ms = sorted((e for e in st["offres"] if not IGNORE.search(e["subject"]) and not autre_metier(e.get("raison"), e["subject"])), key=lambda e: e["date"], reverse=True)   # anciens mails mal classés
    vus = set(); ms = [e for e in ms if e.get("done") or not ((k := _norm(e["subject"])[:60]) in vus or vus.add(k)) or VAGUE.search(e["subject"])]      # même annonce reçue deux fois
    vagues, ms = [e for e in ms if VAGUE.search(e["subject"]) and not e.get("done")], [e for e in ms if not VAGUE.search(e["subject"])]
    for s in dict.fromkeys(e["source"] for e in vagues):      # cinq fois « Suggestions d'offres d'emploi » : une seule ligne
        x = [e for e in vagues if e["source"] == s]
        ms.append({**x[0], "raison": "Suggestions", "subject": f"{len(x)} mail{'s' if len(x) > 1 else ''} de suggestions {s} à parcourir"})
    return {"total": sum(not e.get("done") for e in ms), "offres": [e for e in ms if not e.get("done")][:limit], "vues": [e for e in ms if e.get("done")][:5],
            "hors_profil": st.get("hors_profil", 0), "active": enabled()}


def summary():
    """Phrase(s) parlée(s) pour « des offres d'emploi pour moi ? » (état local, sans réseau)."""
    if not enabled():
        return "Gmail n'est pas connecté, monsieur : je ne peux pas surveiller vos offres d'emploi."
    l = listing()
    ign = f" {l['hors_profil']} offre{'s' if l['hors_profil'] > 1 else ''} hors profil ignorée{'s' if l['hors_profil'] > 1 else ''}." if l["hors_profil"] else ""
    if not l["offres"]:
        return "Aucune offre d'emploi correspondant à votre profil pour l'instant, monsieur." + ign
    items = "; ".join(f"{e['source']} : {e['subject']}" for e in l["offres"][:5])
    n = l["total"]
    return f"{n} offre{'s' if n > 1 else ''} d'emploi pour votre profil, monsieur. {items}." + ign


def emploi_status(refresh: bool = True):
    """Outil : relit les mails (si demandé) puis résume les offres du profil."""
    if refresh and enabled():
        try:
            check(announce=False)
        except Exception:
            pass
    return summary()


def emploi_done(all: bool = True):
    """Outil : marque les offres d'emploi en attente comme vues."""
    with _lock:
        st = _read()
        n = 0
        for e in st["offres"]:
            if not e.get("done"):
                e["done"] = True
                n += 1
        _write(st)
    return f"{n} offre{'s' if n > 1 else ''} d'emploi marquée{'s' if n > 1 else ''} comme vue{'s' if n > 1 else ''}, monsieur."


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
    ("emploi_status", "Offres d'emploi correspondant au profil (agent de sûreté/sécurité, SSIAP, APS, surveillance, sûreté hospitalière/aéroportuaire, Suisse) d'après les mails Adecco, QAPA, Indeed, France Travail, HelloWork, jobs.ch… : « des offres d'emploi pour moi ? ». refresh=true relit Gmail.",
     {"type": "object", "properties": {"refresh": {"type": "boolean"}}, "required": []}),
    ("emploi_done", "Marque toutes les offres d'emploi en attente comme vues (« j'ai vu les offres d'emploi »).",
     {"type": "object", "properties": {}, "required": []}),
]
FUNCS = {"emploi_status": emploi_status, "emploi_done": emploi_done}
DANGEROUS = set()


if __name__ == "__main__":   # auto-test : python emploi.py
    ok = [
        ("Indeed <alert@indeed.com>", "Agent de sécurité SSIAP 1 - Tours", False),
        ("Adecco <noreply@adecco.fr>", "Agent de sûreté aéroportuaire H/F", False),
        ("QAPA <no-reply@qapa.fr>", "Offre : Agent de surveillance", False),
        ("HelloWork <alerte@hellowork.com>", "Opérateur logistique à Genève", False),
        ("jobup.ch <alert@jobup.ch>", "Nouvelles offres pour vous", False),
        ("France Travail <noreply@francetravail.fr>", "Agent APS en milieu hospitalier", False),
        ("Indeed <alert@indeed.com>", "Manutentionnaire - Chambray", True),
        ("Adecco <noreply@adecco.fr>", "Cariste CACES 3 H/F", True),
    ]
    for s, sub, hp in ok:
        r = classify(s, sub)
        assert r and r["hors_profil"] == hp, (sub, r)
    assert classify("Indeed <alert@indeed.com>", "Cariste", "")["hors_profil"] is True
    assert classify("Indeed <alert@indeed.com>", "Cariste", "Poste basé en Suisse")["hors_profil"] is False
    assert classify("Indeed <alert@indeed.com>", "Bienvenue sur Indeed") is None
    assert classify("promo@autre.fr", "Agent de sécurité") is None
    print("emploi : auto-test OK")
