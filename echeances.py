"""Abonnements & échéances : mails annonçant une date limite qui coûte de l'argent ou fait perdre quelque chose, via l'accès Gmail de google_apps (même mécanique que fuites.py).

- Types : paiement refusé, service suspendu, fin d'essai, nom de domaine / hébergement qui expire, renouvellement ou prélèvement à venir.
  Publicités écartées (catégorie Promotions de Gmail, « offre », « promo », « -50% »…), ainsi que les mails signalés par phishing.py.
- Date limite lue dans le texte (français ou anglais), à défaut la date du mail. Tri par jours restants.
- Annonce vocale unique par nouveauté, puis rappels à J-3 et J-1. Les projets Supabase en pause sont gérés par supa.py (simple renvoi).
- État local dans data/echeances.json (dédoublonné par id de mail). Vérification toutes les 20 min. Gmail non connecté : module inactif.
"""
import re, json, time, pathlib, datetime, threading

from fuites import WEBMAILS, _entreprise

BASE = pathlib.Path(__file__).parent
FILE = BASE / "data" / "echeances.json"
EVERY = 20 * 60
PROCHE = 7     # jours : une échéance proche s'affiche en rouge
PERIME = 30    # jours après la date limite : l'entrée n'est plus affichée
_lock = threading.Lock()

NOMS = {"ovh": "OVH", "ovhcloud": "OVH", "ionos": "IONOS", "godaddy": "GoDaddy", "squarespace": "Squarespace", "hostinger": "Hostinger"}
KINDS = {"paiement": "paiement refusé", "suspendu": "service suspendu", "essai": "fin d'essai",
         "domaine": "domaine / hébergement", "renouvellement": "renouvellement"}

PAIEMENT = (r"[ée]chec (du|de votre|de) (paiement|pr[ée]l[èe]vement)|(paiement|pr[ée]l[èe]vement) (a )?([ée]t[ée] )?([ée]chou[ée]|refus[ée]|rejet[ée])"
            r"|payment (has |was )?(failed|declined|unsuccessful)|failed payment|(card|payment method) (has been |was |is )?declined|carte (bancaire )?(a [ée]t[ée] )?refus[ée]e")
ESSAI = (r"fin de (votre |ton )?(p[ée]riode d'|l'|d')?essai|(essai|p[ée]riode d'essai)[^.!?]{0,40}(se termine|prend fin|expire|s'ach[èe]ve|touche [àa] sa fin|bient[ôo]t termin)"
         r"|trial[^.!?]{0,40}\b(ends?|ending|expires?|expiring|expired|is over|will end)\b|(end|expiration) of (your )?[^.!?]{0,30}trial")
# ordre : le premier qui correspond gagne (sur le sujet)
SUJETS = [(k, re.compile(p, re.I)) for k, p in (
    ("paiement", PAIEMENT),
    ("suspendu", r"(has been|have been|was|is|will be|going to be) (paused|suspended|disabled|deactivated)|(a [ée]t[ée]|est|sera|va [êe]tre) (suspendue?|d[ée]sactiv[ée]e?|mise? en pause)|(compte|service|projet|abonnement) (suspendu|d[ée]sactiv[ée])"),
    ("essai", ESSAI),
    ("domaine", r"(domain|domaine|hosting|h[ée]bergement)[^!?]{0,80}(expir|renew|renouvel)|(expir|renew|renouvel)[^!?]{0,80}(domain|domaine|hosting|h[ée]bergement)"),
    ("renouvellement", r"renouvellement|renouvele[zr]|renouvel[ée]|renewal|\brenews?\b|pr[ée]l[èe]vement (à venir|prochain|pr[ée]vu)|prochain pr[ée]l[èe]vement|upcoming (payment|charge|renewal|invoice)"
                       r"|(abonnement|subscription|forfait|licence|license|membership)[^.!?]{0,60}(expire|expiring|se termine|prend fin|ends?\b|ending)"),
)]
# le corps ne compte que pour un sujet qui parle d'argent ou d'abonnement
CONTEXTE = re.compile(r"abonnement|subscription|essai|trial|paiement|payment|pr[ée]l[èe]vement|billing|facturation", re.I)
CORPS = [("paiement", re.compile(PAIEMENT, re.I)), ("essai", re.compile(ESSAI, re.I))]
PUB = re.compile(r"\boffres?\b|\boffrez\b|promo|[-−]\s?\d{1,2}\s?%|\d{1,2}\s?% (de |off)|soldes|r[ée]duction|\bremise\b|black friday|cyber monday|newsletter|lettre d'information|webinaire|\bdeals?\b", re.I)

MOIS = {"janvier": 1, "février": 2, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7, "août": 8, "aout": 8,
        "septembre": 9, "octobre": 10, "novembre": 11, "décembre": 12, "decembre": 12,
        "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6, "july": 7, "august": 8, "september": 9,
        "october": 10, "november": 11, "december": 12,
        "jan": 1, "feb": 2, "mar": 3, "apr": 4, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12}
_M = "|".join(sorted(MOIS, key=len, reverse=True))
DATES = [(k, re.compile(p, re.I)) for k, p in (
    ("iso", r"\b(20\d\d)-(\d\d)-(\d\d)\b"),
    ("num", r"\b(\d{1,2})[/.](\d{1,2})[/.](20\d\d)\b"),
    ("jm", rf"\b(\d{{1,2}})(?:er|st|nd|rd|th)?\s+({_M})\b\.?(?:,?\s+(20\d\d))?"),
    ("mj", rf"\b({_M})\b\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?\b(?:,?\s+(20\d\d))?"),
)]
RELATIF = re.compile(r"\b(?:dans|in|within|d'ici)\s+(\d{1,3})\s+(?:jours?|days?)\b", re.I)
LIMITE = re.compile(r"expir|se termine|prend fin|fin de|essai|trial|\bends?\b|ending|renouvel|renew|pr[ée]l[èe]v|charged|suspend|paus|avant|before|jusqu|until|[ée]ch[ée]ance|\bdue\b|limite", re.I)
DOMAINE = re.compile(r"(?:domain|domaine)\b[^\n]{0,40}?\b((?:[a-z0-9-]+\.)+(?:com|fr|net|org|io|shop|store|online|site|xyz|co|app|dev|ai|eu))\b", re.I)
PROJET = re.compile(r"project\s+(.+?)\s+(?:has been|will be|is going to be)\s+paused", re.I)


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


def echeance(txt, ref):
    """→ date limite trouvée dans le texte (datetime.date), ou None. ref = date du mail."""
    found = []   # (prioritaire, position, date)
    for kind, rx in DATES:
        for m in rx.finditer(txt):
            a, b, c = m.groups()
            try:
                if kind == "iso":
                    d = datetime.date(int(a), int(b), int(c))
                elif kind == "num":
                    j, mo = int(a), int(b)
                    if mo > 12:   # format américain mm/jj/aaaa
                        j, mo = mo, j
                    d = datetime.date(int(c), mo, j)
                else:
                    j, mo = (int(a), MOIS[b.lower()]) if kind == "jm" else (int(b), MOIS[a.lower()])
                    d = datetime.date(int(c or ref.year), mo, j)
                    if not c and d < ref - datetime.timedelta(days=30):
                        d = d.replace(year=ref.year + 1)
            except ValueError:
                continue
            if ref - datetime.timedelta(days=1) <= d <= ref + datetime.timedelta(days=400):
                found.append((0 if LIMITE.search(txt[max(0, m.start() - 90):m.start()]) else 1, m.start(), d))
    m = RELATIF.search(txt)
    if m:
        found.append((0, m.start(), ref + datetime.timedelta(days=int(m.group(1)))))
    return min(found)[2] if found else None


def extract(sender, subject, body, html="", auth="", reply_to="", date=None, labels=()):
    """→ {"type", "service", "objet", "echeance" (AAAA-MM-JJ), "datee"} ou None."""
    import phishing
    _, addr, dom = phishing.parse_sender(sender)
    subj = re.sub(r"\s+", " ", subject).replace("’", "'").strip()
    plat = re.sub(r"\s+", " ", body[:6000].replace("’", "'").replace("\xa0", " "))
    if "CATEGORY_PROMOTIONS" in labels or PUB.search(subj) or not dom or dom in WEBMAILS:
        return None
    kind = next((k for k, rx in SUJETS if rx.search(subj)), "")
    if not kind and CONTEXTE.search(subj):
        kind = next((k for k, rx in CORPS if rx.search(plat[:800])), "")
    if not kind:
        return None
    # faux mail « votre domaine expire » : laissé au bouclier anti-arnaque
    if re.search(r"dmarc=fail|spf=fail|dkim=fail", (auth or "").lower()) or dom.rsplit(".", 1)[-1] in phishing.TLD_RISQUE:
        return None
    if phishing.lookalike(dom) or phishing.analyse(sender, subject, body, html, (), auth, reply_to)["arnaque"]:
        return None
    lab = phishing._reg(dom).split(".")[0]
    om = PROJET.search(subj) or DOMAINE.search(subj) or (DOMAINE.search(plat) if kind == "domaine" else None)
    ref = (date or datetime.datetime.now()).date()
    d = echeance(subj + " . " + plat, ref)
    return {"type": kind, "service": NOMS.get(lab) or _entreprise(dom), "objet": om.group(1).strip(" .\"'«»") if om else "",
            "echeance": (d or ref).isoformat(), "datee": bool(d)}


def jours(a, today=None):
    return (datetime.date.fromisoformat(a["echeance"]) - (today or datetime.date.today())).days


def _quand(a):
    if not a["datee"]:
        return "date non précisée"
    n = jours(a)
    return "aujourd'hui" if n == 0 else "demain" if n == 1 else f"dans {n} jours" if n > 1 else f"dépassée depuis {-n} jour{'s' if n < -1 else ''}"


def _nom(a):
    return a["service"] + (f" ({a['objet']})" if a.get("objet") else "")


def _say(txt):
    try:
        import wake
        wake.push("echeances", text=txt)
        threading.Thread(target=wake.speak, args=(txt,), daemon=True).start()
    except Exception:
        pass


def _announce(a):
    quand = f", échéance {_quand(a)}" if a["datee"] else ""
    _say(f"Monsieur, {KINDS[a['type']]} chez {_nom(a)}{quand}.")


def _ajouter(st, e, mid, date, subject):
    """Range le mail dans l'état ; renvoie l'entrée si c'est une nouveauté."""
    key = f"{e['service']}|{e['type']}|{e['objet']}".lower()
    old = st["items"].get(key)
    if old:
        if date <= old["date"]:
            return None
        ecart = (datetime.date.fromisoformat(e["echeance"]) - datetime.date.fromisoformat(old["echeance"])).days
        if ecart <= 20:   # relance de la même échéance : on garde « traité » et les rappels
            old.update(id=mid, date=date, subject=re.sub(r"\s+", " ", subject).strip()[:140])
            if e["datee"]:
                old.update(echeance=e["echeance"], datee=True)
            return None
    st["items"][key] = dict(e, id=mid, date=date, subject=re.sub(r"\s+", " ", subject).strip()[:140], done=False, rappels=[])
    return st["items"][key]


def _rappels(st, today=None):
    """Rappels à J-3 et J-1 pas encore faits : renvoie les phrases et les note dans l'état."""
    out = []
    for a in st["items"].values():
        n = jours(a, today)
        if a.get("done") or not a["datee"] or a["service"] == "Supabase" or not 0 <= n <= 3:
            continue
        cle = "j1" if n <= 1 else "j3"
        if cle in a["rappels"]:
            continue
        a["rappels"] += [cle] if cle == "j3" else ["j3", "j1"]
        quand = "aujourd'hui" if n == 0 else "demain" if n == 1 else f"dans {n} jours"
        out.append(f"Rappel, monsieur : {KINDS[a['type']]} chez {_nom(a)}, échéance {quand}.")
    return out


def check(announce=True, days=None):
    """Lit les nouveaux mails, met à jour l'état, renvoie les nouvelles échéances."""
    if not enabled():
        return []
    import google_apps, phishing
    with _lock:
        st = _read()
        days = int(days or (30 if st.get("init") else 90))
        q = ('-from:me -category:promotions {subject:expire subject:expiring subject:expiration subject:renouvellement subject:renouveler '
             'subject:renewal subject:renew subject:essai subject:trial subject:paused subject:suspended subject:suspendu subject:désactivé '
             '"payment failed" "échec de paiement" "card declined" "paiement refusé" "prélèvement à venir"} ' f"newer_than:{days}d")
        r = google_apps._api("GET", f"{google_apps.G}/messages", params={"q": q, "maxResults": 100})
        mails = []
        for i in [m["id"] for m in r.get("messages", []) if m["id"] not in st["seen"]]:
            try:
                mails.append((i, phishing._fetch(i)))
            except Exception:
                continue
        new = []
        for mid, m in sorted(mails, key=lambda x: x[1]["dt"]):
            st["seen"].append(mid)
            e = extract(m["sender"], m["subject"], m["body"], m["html"], m["auth"], m["reply_to"], m["dt"])
            if not e:
                continue
            a = _ajouter(st, e, mid, m["dt"].isoformat(timespec="minutes"), m["subject"])
            if a:
                new.append(a)
        st["seen"] = st["seen"][-800:]
        first = not st.get("init")
        st["init"] = True
        dire = []
        if announce:
            now = datetime.datetime.now()
            if not first:   # première lecture : pas d'annonce en rafale (les rappels J-3 / J-1 restent)
                for a in new:
                    # Supabase est déjà annoncé par supa.py
                    if a["service"] != "Supabase" and now - datetime.datetime.fromisoformat(a["date"]) < datetime.timedelta(days=2):
                        dire.append(a)
                        if a["datee"] and 0 <= jours(a) <= 3:
                            a["rappels"] = ["j3", "j1"] if jours(a) <= 1 else ["j3"]
            rappels = _rappels(st)
        _write(st)
    if announce:
        for a in dire:
            _announce(a)
        for txt in rappels:
            _say(txt)
    return [] if first else new


def listing():
    """Échéances à traiter (la plus proche d'abord), entrées traitées récemment."""
    items = [a for a in _read()["items"].values() if jours(a) >= -PERIME]
    items.sort(key=jours)
    vue = lambda a: dict(a, jours=jours(a), quand=_quand(a), libelle=KINDS[a["type"]], nom=_nom(a),
                         rouge=a["type"] == "paiement" or jours(a) <= PROCHE,
                         note="Voir la section Supabase." if a["service"] == "Supabase" else "")
    return {"echeances": [vue(a) for a in items if not a.get("done")],
            "traites": [vue(a) for a in items if a.get("done")][:3], "active": enabled()}


def summary():
    """Phrase(s) parlée(s) pour « mes échéances ? » (état local, sans réseau)."""
    if not enabled():
        return "Gmail n'est pas connecté, monsieur : je ne peux pas surveiller vos échéances."
    l = listing()["echeances"]
    if not l:
        return "Aucune échéance à traiter, monsieur."
    n = len(l)
    return (f"Monsieur, {n} échéance{'s' if n > 1 else ''} : "
            + " ; ".join(f"{a['nom']}, {a['libelle']}, {a['quand']}" for a in l[:6]) + ".")


def echeances_status(refresh: bool = True):
    """Outil : relit les mails (si demandé) puis résume les échéances."""
    if refresh and enabled():
        try:
            check(announce=False)
        except Exception:
            pass
    return summary()


def echeances_done(name: str = ""):
    """Outil : marque une échéance comme traitée (service, domaine ou projet) ; sans nom : toutes."""
    q = name.strip().lower()
    with _lock:
        st = _read()
        done = [a for a in st["items"].values() if not a.get("done") and q in _nom(a).lower()]
        for a in done:
            a["done"] = True
        _write(st)
    if not done:
        return f"Rien à traiter pour « {name} », monsieur." if q else "Aucune échéance à traiter, monsieur."
    return f"Marqué comme traité, monsieur : {', '.join(_nom(a) for a in done)}."


def start():
    def loop():
        time.sleep(210)
        while True:
            try:
                check()
            except Exception:
                pass
            time.sleep(EVERY)
    threading.Thread(target=loop, daemon=True).start()


SPECS = [
    ("echeances_status", "Abonnements & échéances d'après les mails : domaines qui expirent, fins d'essai, renouvellements, paiements refusés, services suspendus : « mes échéances ? », « qu'est-ce qui expire ? ». refresh=true relit Gmail.",
     {"type": "object", "properties": {"refresh": {"type": "boolean"}}, "required": []}),
    ("echeances_done", "Marque une échéance comme traitée (« j'ai renouvelé mon domaine Canva »). name = service, domaine ou projet ; vide = toutes.",
     {"type": "object", "properties": {"name": {"type": "string"}}, "required": []}),
]
FUNCS = {"echeances_status": echeances_status, "echeances_done": echeances_done}
DANGEROUS = set()


if __name__ == "__main__":   # auto-test : python echeances.py
    T = datetime.datetime(2026, 12, 20, 9, 0)
    C = "Canva <noreply@domains.canva.com>"
    r = extract(C, "Your domain is about to expire", "Your domain exemple.com will expire on January 3, 2027.", date=T)
    assert r == {"type": "domaine", "service": "Canva", "objet": "exemple.com", "echeance": "2027-01-03", "datee": True}, r
    r = extract(C, "Your domain is about to expire", "", date=T)
    assert r["type"] == "domaine" and not r["datee"] and r["echeance"] == "2026-12-20", r
    r = extract("Ant Wilson <ant.wilson@supabase.com>", "Your Supabase Project Tablo has been paused.", "", date=T)
    assert r and (r["type"], r["service"], r["objet"]) == ("suspendu", "Supabase", "Tablo"), r
    S = "Spotify <no-reply@spotify.com>"
    assert extract(S, "Dernière chance : offrez 3 mois de Premium à un proche pour 0€", "Votre période d'essai se termine.", date=T) is None
    assert extract(S, "Votre essai se termine bientôt", "", date=T, labels=["CATEGORY_PROMOTIONS"]) is None
    for s, sub, body, kind, d in [
        (S, "Votre essai gratuit se termine bientôt", "Il prend fin le 28 décembre.", "essai", "2026-12-28"),
        ("Shopify <email@shopify.com>", "Your trial ends in 3 days", "", "essai", "2026-12-23"),
        ("Netflix <info@account.netflix.com>", "Échec de paiement", "", "paiement", "2026-12-20"),
        ("Adobe <mail@mail.adobe.com>", "Renouvellement de votre abonnement", "Commande du 02/12/2026. Prélèvement prévu le 05/01/2027.", "renouvellement", "2027-01-05"),
        ("OVHcloud <support@ovh.com>", "Renouveler votre domaine", "Expiration : 2027-02-01", "domaine", "2027-02-01"),
    ]:
        r = extract(s, sub, body, date=T)
        assert r and (r["type"], r["echeance"]) == (kind, d), (sub, r)
    for s, sub in [("Ami <ami@gmail.com>", "Ton domaine expire"), (S, "Votre code expire dans 10 minutes"),
                   ("Canva <noreply@canva.com>", "-50% sur le renouvellement"), (C, "Bienvenue sur votre domaine")]:
        assert extract(s, sub, "", date=T) is None, (s, sub)
    st = {"items": {}}
    e = extract(S, "Votre essai gratuit se termine bientôt", "Il prend fin le 28 décembre.", date=T)
    assert _ajouter(st, e, "1", "2026-12-20T09:00", "a") and not _ajouter(st, e, "2", "2026-12-21T09:00", "b")
    assert not _rappels(st, datetime.date(2026, 12, 22))
    assert len(_rappels(st, datetime.date(2026, 12, 25))) == 1 and not _rappels(st, datetime.date(2026, 12, 26))
    assert len(_rappels(st, datetime.date(2026, 12, 27))) == 1 and not _rappels(st, datetime.date(2026, 12, 28))
    print("echeances : auto-test OK")
