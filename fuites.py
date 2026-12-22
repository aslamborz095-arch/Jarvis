"""Fuites & comptes : mails de fuite de données et applications reliées au compte Google, via l'accès Gmail de google_apps (même mécanique que vinted.py).

- Fuite : mail d'une entreprise (domaine non gratuit, non signalé par phishing.py) parlant d'une fuite / violation de données, d'un acte malveillant…
  Une entrée par entreprise (les rappels dans les 45 jours sont regroupés). Annonce vocale unique pour chaque nouvelle fuite.
- Connexion : mails Google « Vous avez partagé certaines données de votre compte Google avec X » / « Se connecter avec Google ».
- État local dans data/fuites.json (dédoublonné par id de mail). Vérification toutes les 20 min. Gmail non connecté : module inactif.
"""
import re, json, time, pathlib, datetime, threading

BASE = pathlib.Path(__file__).parent
FILE = BASE / "data" / "fuites.json"
EVERY = 20 * 60
RECENT = 30   # jours : une fuite récente s'affiche en rouge
_lock = threading.Lock()

# messageries gratuites : un particulier n'est pas une entreprise qui annonce une fuite
WEBMAILS = {"gmail.com", "googlemail.com", "outlook.com", "outlook.fr", "hotmail.com", "hotmail.fr", "live.com", "live.fr", "msn.com",
            "yahoo.com", "yahoo.fr", "icloud.com", "me.com", "aol.com", "gmx.com", "gmx.fr", "proton.me", "protonmail.com",
            "orange.fr", "wanadoo.fr", "free.fr", "sfr.fr", "neuf.fr", "bbox.fr", "laposte.net", "yandex.com", "mail.com"}
FAI = {"orange.fr", "free.fr", "sfr.fr", "bbox.fr"}   # aussi des entreprises : acceptés seulement pour une adresse « noreply »
NOMS = {"darty": "Darty", "fnac": "Fnac", "free": "Free", "free-mobile": "Free", "freemobile": "Free", "sfr": "SFR", "orange": "Orange",
        "bouyguestelecom": "Bouygues Telecom", "bouygues": "Bouygues", "laposte": "La Poste", "francetravail": "France Travail",
        "pole-emploi": "France Travail", "xpollens": "Xpollens", "bitstack-app": "Bitstack", "boulanger": "Boulanger", "ldlc": "LDLC"}

# formules sans ambiguïté (sujet ou corps)
FORT = re.compile(r"fuite de (vos )?donn[ée]es|violation de (vos )?donn[ée]es|data breach|acte (de )?malveillan(t|ce)|incident de (cyber)?s[ée]curit[ée]|cyber[- ]?attaque"
                  r"|acc[èe]s (non autoris[ée]|frauduleux|ill[ée]gitime)[^.]{0,80}(donn[ée]es|informations)"
                  r"|(donn[ée]es|informations|coordonn[ée]es|mots? de passe)[^.]{0,100}(compromis(es?)?|d[ée]rob[ée]e?s?|vol[ée]e?s?|expos[ée]e?s?|exfiltr[ée]e?s?|consult[ée]e?s? (par|de mani[èe]re))\b", re.I)
# sujets qui ne comptent que si le corps évoque bien un incident
SUJET = re.compile(r"s[ée]curit[ée] de vos (donn[ée]es|informations)|concernant vos donn[ée]es|(compte|donn[ée]es|mot de passe)[^.]{0,40}compromis", re.I)
INCIDENT = re.compile(r"incident|malveillan|compromis|fuite|violation|non autoris|frauduleu|cyber|d[ée]rob|expos[ée]|breach", re.I)
PERSO = re.compile(r"vos (donn[ée]es|informations|coordonn[ée]es)|votre (compte|mot de passe)|vous concern|your (data|account|personal)", re.I)
NEGATIF = re.compile(r"newsletter|lettre d'information|politique de confidentialit|webinaire|promo\b|soldes", re.I)

GOOGLE = ("noreply-accounts@google.com", "no-reply@accounts.google.com")
APP = [re.compile(p, re.I) for p in (
    r"(?:donn[ée]es|informations)(?: de votre compte Google)? avec\s+(.{2,80}?)\s*$",
    r"(?:Google Account data|data from your Google Account) with\s+(.{2,80}?)\s*$",
    r"(?:donn[ée]es|informations) de votre compte Google avec\s+(.{2,80}?)(?=[.!,](?:\s|$)|\n|$)",
    r"Se connecter avec Google\s*[»\"]?\s*(?:pour (?:vous connecter|acc[ée]der) [àa]|sur|[àa])\s+(.{2,80}?)(?=[.!,](?:\s|$)|\n|$)",
)]


def _read():
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"fuites": {}, "apps": {}, "seen": [], "init": False}


def _write(d):
    FILE.parent.mkdir(exist_ok=True)
    FILE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def enabled():
    import parcels
    return parcels.enabled()


def _entreprise(dom):
    import phishing
    lab = phishing._reg(dom).split(".")[0]
    return NOMS.get(lab) or lab.replace("-", " ").title()


def extract(sender, subject, body, html="", auth="", reply_to=""):
    """→ {"type": "fuite"|"connexion", "nom": …} ou None."""
    import phishing
    _, addr, dom = phishing.parse_sender(sender)
    subj = re.sub(r"\s+", " ", subject).replace("’", "'").strip()
    txt = body[:6000].replace("’", "'").replace("\xa0", " ")
    if addr in GOOGLE:
        for i, rx in enumerate(APP):
            m = rx.search(subj) if i < 2 else (rx.search(subj) or rx.search(re.sub(r"[ \t]+", " ", txt)))
            if m:
                nom = m.group(1).strip(" .«»\"")
                return {"type": "connexion", "nom": nom} if nom else None
        return None
    if not dom or NEGATIF.search(subj):
        return None
    if dom in WEBMAILS and not (dom in FAI and re.match(r"(no-?reply|ne-?pas-?repondre)", addr)):
        return None
    plat = re.sub(r"\s+", " ", txt)
    if not (FORT.search(subj) or (SUJET.search(subj) and (not plat.strip() or INCIDENT.search(plat)))
            or (FORT.search(plat) and PERSO.search(plat))):
        return None
    # faux mail « fuite de données » : laissé au bouclier anti-arnaque
    if re.search(r"dmarc=fail|spf=fail|dkim=fail", (auth or "").lower()) or dom.rsplit(".", 1)[-1] in phishing.TLD_RISQUE:
        return None
    if phishing.lookalike(dom) or phishing.analyse(sender, subject, body, html, (), auth, reply_to)["arnaque"]:
        return None
    return {"type": "fuite", "nom": _entreprise(dom)}


def conseil(nom):
    return (f"Changez le mot de passe chez {nom} et sur tout site qui utilise le même, activez la double authentification, "
            f"et méfiez-vous des mails, SMS et appels au nom de {nom}.")


CONSEIL_APPS = "Vérifiez sur https://myaccount.google.com/connections et retirez les applications que vous n'utilisez plus."


def _announce(e):
    txt = f"Monsieur, {e['nom']} signale une fuite de données. Changez votre mot de passe et méfiez-vous des messages à son nom."
    try:
        import wake
        wake.push("fuites", text=txt)
        threading.Thread(target=wake.speak, args=(txt,), daemon=True).start()
    except Exception:
        pass


def _ajouter(st, e, mid, date, subject):
    """Range le mail dans l'état ; renvoie l'entrée si c'est une nouveauté."""
    box = st["fuites" if e["type"] == "fuite" else "apps"]
    key = e["nom"].lower()
    old = box.get(key)
    if old:
        d, o = datetime.datetime.fromisoformat(date), datetime.datetime.fromisoformat(old["date"])
        if d <= o:
            return None
        if e["type"] == "fuite" and d - o < datetime.timedelta(days=45):   # rappel de la même fuite
            old["date"] = date
            return None
    box[key] = {"id": mid, "nom": e["nom"], "date": date, "subject": re.sub(r"\s+", " ", subject).strip()[:140], "done": False}
    return box[key]


def check(announce=True, days=None):
    """Lit les nouveaux mails, met à jour l'état, renvoie les nouvelles fuites."""
    if not enabled():
        return []
    import google_apps, phishing
    with _lock:
        st = _read()
        days = int(days or (30 if st.get("init") else 365))
        ids = []
        for q in ('-from:me {"fuite de données" "violation de données" "data breach" "acte malveillant" "incident de sécurité" cyberattaque '
                  'compromis compromises "sécurité de vos données" "concernant vos données"}',
                  "{from:noreply-accounts@google.com from:no-reply@accounts.google.com} "
                  '{"données de votre compte Google" "Se connecter avec Google" "Google Account data"}'):
            r = google_apps._api("GET", f"{google_apps.G}/messages", params={"q": f"{q} newer_than:{days}d", "maxResults": 100})
            ids += [m["id"] for m in r.get("messages", [])]
        mails = []
        for i in [i for i in dict.fromkeys(ids) if i not in st["seen"]]:
            try:
                mails.append((i, phishing._fetch(i)))
            except Exception:
                continue
        new = []
        for mid, m in sorted(mails, key=lambda x: x[1]["dt"]):
            st["seen"].append(mid)
            e = extract(m["sender"], m["subject"], m["body"], m["html"], m["auth"], m["reply_to"])
            if not e:
                continue
            a = _ajouter(st, e, mid, m["dt"].isoformat(timespec="minutes"), m["subject"])
            if a and e["type"] == "fuite":
                new.append(a)
        st["seen"] = st["seen"][-800:]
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


def listing():
    """Fuites à traiter, applications reliées à Google, entrées traitées récemment."""
    st = _read()
    cut = (datetime.datetime.now() - datetime.timedelta(days=RECENT)).isoformat(timespec="minutes")
    par_date = lambda box: sorted(box.values(), key=lambda a: a["date"], reverse=True)
    fuites, apps = par_date(st["fuites"]), par_date(st["apps"])
    return {"fuites": [dict(a, recent=a["date"] >= cut, conseil=conseil(a["nom"])) for a in fuites if not a.get("done")],
            "connexions": [a for a in apps if not a.get("done")],
            "traites": [a for a in fuites if a.get("done")][:3],
            "conseil_apps": CONSEIL_APPS, "active": enabled()}


def summary():
    """Phrase(s) parlée(s) pour « mes comptes sont-ils en sécurité ? » (état local, sans réseau)."""
    if not enabled():
        return "Gmail n'est pas connecté, monsieur : je ne peux pas surveiller les fuites de données."
    l = listing()
    jour = lambda a: datetime.datetime.fromisoformat(a["date"]).strftime("%d/%m/%Y")
    if l["fuites"]:
        n = len(l["fuites"])
        out = (f"Monsieur, {n} fuite{'s' if n > 1 else ''} de données à traiter : "
               + ", ".join(f"{a['nom']} (le {jour(a)})" for a in l["fuites"][:5])
               + ". Changez ces mots de passe, ainsi que sur les sites qui utilisent les mêmes, activez la double authentification "
                 "et méfiez-vous des messages au nom de ces marques.")
    else:
        out = "Aucune fuite de données à traiter, monsieur."
    if l["connexions"]:
        n = len(l["connexions"])
        out += (f" {n} application{'s' if n > 1 else ''} reliée{'s' if n > 1 else ''} à votre compte Google : "
                + ", ".join(a["nom"] for a in l["connexions"][:6]) + ". Retirez celles que vous n'utilisez plus sur myaccount.google.com/connections.")
    return out


def fuites_status(refresh: bool = True):
    """Outil : relit les mails (si demandé) puis résume les fuites et les applications reliées."""
    if refresh and enabled():
        try:
            check(announce=False)
        except Exception:
            pass
    return summary()


def fuites_done(name: str = ""):
    """Outil : marque une entrée (entreprise ou application) comme traitée ; sans nom : toutes les fuites."""
    q = name.strip().lower()
    with _lock:
        st = _read()
        entries = list(st["fuites"].values()) + (list(st["apps"].values()) if q else [])
        done = [a for a in entries if not a.get("done") and q in a["nom"].lower()]
        for a in done:
            a["done"] = True
        _write(st)
    if not done:
        return f"Rien à traiter pour « {name} », monsieur." if q else "Aucune fuite à traiter, monsieur."
    return f"Marqué comme traité, monsieur : {', '.join(a['nom'] for a in done)}."


def start():
    def loop():
        time.sleep(180)
        while True:
            try:
                check()
            except Exception:
                pass
            time.sleep(EVERY)
    threading.Thread(target=loop, daemon=True).start()


SPECS = [
    ("fuites_status", "Fuites & comptes : fuites de données signalées par mail et applications reliées au compte Google : « mes comptes sont-ils en sécurité ? », « des fuites de données ? ». refresh=true relit Gmail.",
     {"type": "object", "properties": {"refresh": {"type": "boolean"}}, "required": []}),
    ("fuites_done", "Marque une fuite de données ou une application reliée comme traitée (« j'ai changé mon mot de passe Darty »). name = entreprise ou application ; vide = toutes les fuites.",
     {"type": "object", "properties": {"name": {"type": "string"}}, "required": []}),
]
FUNCS = {"fuites_status": fuites_status, "fuites_done": fuites_done}
DANGEROUS = set()


if __name__ == "__main__":   # auto-test : python fuites.py
    D = "Darty <noreply@info.darty.com>"
    G = "Google <noreply-accounts@google.com>"
    for s, sub, body, nom in [
        (D, "Sécurité de vos données personnelles", "Nous avons été victimes d'un acte malveillant visant vos données.", "Darty"),
        ("Free <ne-pas-repondre@free-mobile.fr>", "Information importante", "Une cyberattaque a touché votre compte : vos données ont été consultées de manière illégitime.", "Free"),
        ("Xpollens <noreply@mail.xpollens.com>", "Violation de données", "", "Xpollens"),
        ("France Travail <info@francetravail.fr>", "Information sur vos données", "Vos informations personnelles ont pu être dérobées.", "France Travail"),
    ]:
        r = extract(s, sub, body)
        assert r and r == {"type": "fuite", "nom": nom}, (sub, r)
    for s, sub, body in [
        ("Ami <ami@gmail.com>", "Fuite de données chez Darty", "Regarde, tes données sont exposées."),
        ("Darty <securite@darty-compte.xyz>", "Fuite de données", "Vos données."),
        ("Bitstack <support@bitstack-securite.com>", "Fuite de données", "Vérifiez votre compte, confirmez votre mot de passe sous 24h."),
        ("Notaire <etude@notaire.fr>", "Signature du compromis de vente", "Votre rendez-vous."),
        (D, "Vos offres de Noël", "Nous protégeons la sécurité de vos données personnelles."),
    ]:
        assert extract(s, sub, body) is None, (s, sub)
    for sub, body, nom in [
        ("Vous avez partagé certaines données de votre compte Google avec Alibaba.com", "", "Alibaba.com"),
        ("Alerte", "Vous avez utilisé Se connecter avec Google pour vous connecter à EasyPark.\n", "EasyPark"),
    ]:
        assert extract(G, sub, body) == {"type": "connexion", "nom": nom}, (sub, extract(G, sub, body))
    assert extract(G, "Alerte de sécurité", "Nouvelle connexion.") is None
    print("fuites : auto-test OK")
