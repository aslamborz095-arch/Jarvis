"""Bouclier anti-arnaque : repère les mails de phishing (contexte : fuite de données Xpollens / Bitstack, 13-14/12/2026) via Gmail (même mécanique que admin_mail.py / parcels.py).

- Un mail est noté : marque connue dans le nom d'expéditeur mais domaine non officiel, liens trompeurs ou sur un domaine « sosie » (homoglyphes, mots ajoutés, punycode), mots d'urgence / de vol d'identifiants, pièces jointes dangereuses, SPF/DKIM/DMARC en échec.
- Note >= SEUIL : « ARNAQUE PROBABLE » (section rouge « Bouclier anti-arnaque » tout en haut de /tableau + annonce vocale unique). Les mails officiels (domaine de la marque) ne sont jamais signalés sur la seule base de leur contenu.
- Ne supprime ni ne déplace jamais aucun mail. Dédoublonné par id de mail, état dans data/phishing.json. Vérification toutes les 10 min. Gmail non connecté : surveillance inactive, mais phishing_check marche sur un texte/lien collé.
"""
import re, json, time, pathlib, datetime, threading, unicodedata, html as _html_mod
from urllib.parse import urlparse

BASE = pathlib.Path(__file__).parent
FILE = BASE / "data" / "phishing.json"
EVERY = 10 * 60
SEUIL = 5
_lock = threading.Lock()

# Marque -> (noms cités dans l'expéditeur/sujet, domaines officiels). Un sous-domaine d'un domaine officiel est officiel.
_BANQUES = {
    "Boursorama": (("boursorama", "boursobank"), ("boursorama.com", "boursorama.fr", "boursobank.com", "boursobank.fr")),
    "BNP Paribas": (("bnp paribas", "bnpparibas", "hello bank"), ("bnpparibas.com", "bnpparibas.fr", "bnpparibas.net", "hellobank.fr")),
    "Crédit Agricole": (("credit agricole",), ("credit-agricole.fr", "credit-agricole.com", "ca-sa.com", "ca-cib.com")),
    "Société Générale": (("societe generale", "societegenerale"), ("societegenerale.fr", "societegenerale.com", "socgen.com")),
    "LCL": (("lcl",), ("lcl.fr", "lcl.com")),
    "Crédit Mutuel": (("credit mutuel", "cic"), ("creditmutuel.fr", "cmb.fr", "cic.fr", "credit-mutuel.fr")),
    "Caisse d'Épargne": (("caisse d'epargne", "caisse d epargne"), ("caisse-epargne.fr", "caisse-epargne.com")),
    "Banque Populaire": (("banque populaire",), ("banquepopulaire.fr", "banquepopulaire.com")),
    "Qonto": (("qonto",), ("qonto.com", "qonto.eu")),
    "N26": (("n26",), ("n26.com",)),
    "Fortuneo": (("fortuneo",), ("fortuneo.fr",)),
}
BRANDS = {
    "Bitstack": (("bitstack",), ("bitstack-app.com", "bitstack.com", "bitstack.fr", "xpollens.com")),
    "Xpollens": (("xpollens",), ("xpollens.com", "bitstack-app.com")),
    "Revolut": (("revolut",), ("revolut.com", "revolut.me")),
    "Ameli": (("ameli", "assurance maladie", "cpam"), ("ameli.fr", "assurance-maladie.fr", "e-ameli.fr")),
    "Impôts": (("impots", "dgfip", "direction generale des finances", "finances publiques"), ("impots.gouv.fr", "dgfip.finances.gouv.fr", "dgfip.gouv.fr", "finances.gouv.fr")),
    "ANTS": (("ants", "agence nationale des titres"), ("ants.gouv.fr", "interieur.gouv.fr")),
    "La Poste / Colissimo": (("la poste", "laposte", "colissimo", "chronopost"), ("laposte.fr", "laposte.net", "colissimo.fr", "chronopost.fr", "lapostegroupe.com", "particulier.laposte.fr")),
    "CAF": (("caf", "allocations familiales"), ("caf.fr", "mon-compte.caf.fr")),
    "URSSAF": (("urssaf",), ("urssaf.fr", "autoentrepreneur.urssaf.fr")),
    "France Travail": (("france travail", "pole emploi", "francetravail"), ("francetravail.fr", "pole-emploi.fr", "pole-emploi.net", "francetravail.net")),
    "Amazon": (("amazon",), ("amazon.fr", "amazon.com", "amazon.de", "amazon.co.uk", "amazonses.com", "amazonpay.com")),
    "leboncoin": (("leboncoin", "le bon coin"), ("leboncoin.fr", "leboncoin.com")),
    "PayPal": (("paypal",), ("paypal.com", "paypal.fr")),
}
BRANDS.update(_BANQUES)
OFFICIEL_RE = {"Crédit Agricole": re.compile(r"(^|\.)ca-[a-z0-9-]+\.fr$")}   # caisses régionales

TLD_RISQUE = {"xyz", "top", "click", "icu", "ru", "cn", "buzz", "live", "shop", "site", "online", "support", "cfd", "sbs", "vip", "rest", "monster", "lol", "work", "cam", "quest"}
RACCOURCIS = {"bit.ly", "tinyurl.com", "cutt.ly", "is.gd", "rb.gy", "shorturl.at", "t.ly", "ow.ly", "goo.gl", "tiny.cc", "s.id", "lnkd.in", "rebrand.ly"}
PJ_DANGER = (".html", ".htm", ".zip", ".exe", ".scr", ".js", ".vbs", ".iso", ".img", ".rar", ".7z", ".lnk", ".bat", ".cmd", ".msi", ".jar", ".docm", ".xlsm", ".hta", ".apk")

# (motif, points, libellé) ; total des mots plafonné à 4 : seuls, ils ne déclenchent jamais l'alerte
MOTS = [
    (re.compile(r"mot de passe|identifiants?|code (de (v[ée]rification|s[ée]curit[ée]|confirmation)|sms|secret|confidentiel|pin)|\bcvv\b|\biban\b|\bbic\b|num[ée]ro de carte|carte (bancaire|bleue|vitale)|cl[ée] de s[ée]curit[ée]|phrase de r[ée]cup[ée]ration|seed", re.I), 2, "demande de codes / identifiants / IBAN / carte"),
    (re.compile(r"v[ée]rifiez (votre|vos)|confirmez (votre|vos)|mettez? [àa] jour (votre|vos)|r[ée]activez|valid(ez|er) (votre|vos)|renseignez (votre|vos)|compl[ée]tez (votre|vos)", re.I), 2, "demande de vérifier / confirmer votre compte"),
    (re.compile(r"(compte|carte|acc[èe]s|colis|livraison)[^.]{0,40}(suspendu|bloqu[ée]|d[ée]sactiv[ée]|limit[ée]|restreint|en attente|expir)|(suspendu|bloqu[ée]|d[ée]sactiv[ée]|limit[ée]|restreint)[^.]{0,30}(compte|carte|acc[èe]s)|activit[ée] suspecte|connexion inhabituelle|tentative de connexion", re.I), 2, "compte soi-disant suspendu / bloqué / suspect"),
    (re.compile(r"sous (24|48|72) ?(h|heures)|dans les (24|48|72) ?(h|heures)|dernier (avertissement|rappel|avis)|imm[ée]diatement|sans d[ée]lai|action (imm[ée]diate )?requise|avant (le|la) [^.]{0,20}sinon|faute de quoi|poursuites", re.I), 1, "urgence / menace de délai"),
    (re.compile(r"remboursement (en attente|disponible|d[ée]bloqu[ée])|rembours[ée]e? de|trop[- ]per[çc]u|frais de (livraison|douane|port|r[ée]exp[ée]dition)|r[ée]gl(er|ez) (la somme|[0-9]+[,.][0-9]{2})|colis (en attente|bloqu[ée]|retenu)|vous avez gagn[ée]|f[ée]licitations|amende|ant[ -]?gouv|paiement refus[ée]", re.I), 2, "appât : remboursement / frais de livraison / gain / amende"),
    (re.compile(r"fuite de donn[ée]es|incident de s[ée]curit[ée]|donn[ée]es (personnelles )?(ont [ée]t[ée] )?(expos|compromis|vol[ée])|violation de donn[ée]es", re.I), 1, "prétexte de fuite de données (arnaque courante après Xpollens)"),
]
HOMO = str.maketrans({"0": "o", "1": "l", "3": "e", "5": "s", "4": "a", "7": "t", "8": "b", "i": "l", "$": "s"})


def _plain(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


# ---------- domaines ----------
def parse_sender(sender):
    """→ (nom affiché, adresse, domaine)"""
    m = re.search(r"<([^<>]+)>", sender)
    addr = (m.group(1) if m else sender).strip().strip('"').lower()
    name = (sender[:m.start()] if m else "").strip().strip('"').strip()
    dom = addr.rsplit("@", 1)[-1] if "@" in addr else ""
    return name, addr, dom.strip(" >")


def _host(url):
    u = url.strip()
    if "://" not in u:
        u = "http://" + u
    try:
        h = (urlparse(u).hostname or "").lower().rstrip(".")
    except Exception:
        h = ""
    return h


def _under(host, dom):
    return host == dom or host.endswith("." + dom)


def official(host, brand):
    doms = BRANDS[brand][1]
    if any(_under(host, d) for d in doms):
        return True
    rx = OFFICIEL_RE.get(brand)
    return bool(rx and rx.search(host))


def official_any(host):
    return [b for b in BRANDS if official(host, b)]


def _reg(host):
    p = host.split(".")
    if len(p) >= 3 and ".".join(p[-2:]) in ("gouv.fr", "co.uk", "com.br", "asso.fr"):
        return ".".join(p[-3:])
    return ".".join(p[-2:])


def _lev(a, b):
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def _tokens():
    t = {}
    for b, (names, doms) in BRANDS.items():
        for d in doms:
            lab = d.split(".")[0]
            if lab in ("interieur", "finances", "mon-compte", "particulier", "autoentrepreneur", "dgfip") or lab.startswith("ca-"):
                continue
            t[lab.replace("-", "")] = b
        for n in names:
            t[n.replace(" ", "").replace("'", "")] = b
    t.update({"impots": "Impôts", "laposte": "La Poste / Colissimo", "urssaf": "URSSAF"})
    return t


TOKENS = _tokens()


def lookalike(host):
    """→ (marque, raison) si l'hôte imite une marque sans être officiel, sinon None."""
    if not host or official_any(host):
        return None
    if re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", host):
        return ("", "adresse IP au lieu d'un nom de domaine")
    if any(l.startswith("xn--") for l in host.split(".")):
        return ("", "domaine punycode (xn--) : caractères trompeurs")
    if any(ord(c) > 127 for c in host):
        return ("", "domaine avec caractères non latins")
    reg = _reg(host)
    pre = host[:-len(reg)].rstrip(".") if host.endswith(reg) else ""
    # marque officielle utilisée comme sous-domaine d'un autre site : ameli.fr.evil.com
    for b, (names, doms) in BRANDS.items():
        for d in doms:
            if d in (pre + "." + reg.split(".")[0]) or (pre and _under(pre + ".", d + ".")) or (d + ".") in host + ".":
                if not official(host, b):
                    return (b, f"imite le domaine officiel {d}")
    lab = reg.split(".")[0]
    parts = [p for p in re.split(r"[.-]", host.rsplit(".", 1)[0]) if p]
    joined = "".join(parts)
    for tok, b in TOKENS.items():
        if tok in parts or (len(tok) >= 5 and tok in host.rsplit(".", 1)[0].replace("-", "").replace(".", "")):
            return (b, f"domaine « {host} » qui contient « {tok} » sans être le site officiel")
    folded = [p.translate(HOMO) for p in parts] + [joined.translate(HOMO), lab.translate(HOMO).replace("-", "")]
    for tok, b in TOKENS.items():
        ft = tok.translate(HOMO)
        if len(tok) >= 5 and any(ft in f for f in folded):
            return (b, f"domaine « {host} » avec chiffres/lettres qui imitent « {tok} »")
        if len(ft) >= 5 and any(f for f in folded if 0 < _lev(f, ft) <= (1 if len(ft) < 8 else 2) and abs(len(f) - len(ft)) <= 2):
            return (b, f"domaine « {host} » proche de « {tok} »")
        if "rn" in host and tok.replace("m", "rn") in host.replace("-", ""):
            return (b, f"domaine « {host} » qui imite « {tok} » (rn pour m)")
    return None


# ---------- liens ----------
HREF = re.compile(r'<a\b[^>]*?href\s*=\s*["\']([^"\']+)["\'][^>]*>(.*?)</a>', re.I | re.S)
URLRX = re.compile(r"https?://[^\s<>\"')\]]+|\b(?:[a-z0-9-]+\.)+(?:com|fr|net|org|info|xyz|top|click|ru|cn|co|io|ch|me|app|support|online|site|shop)\b(?:/[^\s<>\"')\]]*)?", re.I)


def extract_links(html="", text=""):
    """→ liste de (href, texte affiché)"""
    out = [(_html_mod.unescape(h), re.sub(r"\s+", " ", _html_mod.unescape(re.sub(r"<[^>]+>", " ", t))).strip()) for h, t in HREF.findall(html or "")]
    seen = {h for h, _ in out}
    for u in URLRX.findall(text or ""):
        u = u.rstrip(".,;:!?")
        if u not in seen and ("://" in u or "/" in u or u.count(".") >= 1):
            out.append((u, ""))
            seen.add(u)
    return out[:80]


# ---------- notation ----------
def _brands_in(text):
    t = " " + _plain(text) + " "
    t = re.sub(r"[^a-z0-9' ]+", " ", t)
    return [b for b, (names, _) in BRANDS.items() if any(re.search(r"(?<![a-z0-9])" + re.escape(n) + r"(?![a-z0-9])", t) for n in names)]


def analyse(sender="", subject="", body="", html="", attachments=(), auth="", reply_to=""):
    """→ dict {score, reasons[], brand, arnaque}"""
    reasons, score = [], 0

    def add(pts, why):
        nonlocal score
        if why not in reasons:
            reasons.append(why)
            score += pts

    name, addr, dom = parse_sender(sender)
    claimed = _brands_in(name)
    claimed_subj = [b for b in _brands_in(subject) if b not in claimed]
    sender_ok = bool(dom) and bool(official_any(dom))
    brand = ""
    if claimed:
        brand = claimed[0]
        if not any(official(dom, b) for b in claimed):
            add(5, f"se présente comme {' / '.join(claimed)} mais l'adresse « {addr or dom} » n'est pas un domaine officiel")
    elif claimed_subj and not sender_ok:
        brand = claimed_subj[0]
        add(2, f"parle de {claimed_subj[0]} mais vient de « {dom} », domaine non officiel")
    la = lookalike(dom) if dom else None
    if la:
        add(4, "expéditeur : " + la[1])
        brand = brand or la[0]
    if re.search(r"dmarc=(fail|none)|spf=(fail|softfail)|dkim=fail", (auth or "").lower()) and (claimed or la or not sender_ok):
        add(3, "authentification de l'expéditeur échouée (SPF/DKIM/DMARC)")
    if reply_to:
        rdom = parse_sender(reply_to)[2]
        if rdom and dom and _reg(rdom) != _reg(dom) and (claimed or sender_ok):
            add(2, f"l'adresse de réponse (« {rdom} ») est différente de l'expéditeur")
    # liens
    for href, txt in extract_links(html, body):
        h = _host(href)
        if not h or href.lower().startswith(("mailto:", "tel:")):
            continue
        shown = _host(txt) if re.match(r"^(https?://)?([a-z0-9-]+\.)+[a-z]{2,}(/\S*)?$", txt or "", re.I) else ""
        suivi = bool(dom) and _reg(h) == _reg(dom) and re.search(r"dmarc=pass|dkim=pass", (auth or "").lower())      # lien de suivi du vrai expéditeur (t.info.darty.com)
        if shown and _reg(shown) != _reg(h) and not suivi:
            add(4, f"le lien affiche « {shown} » mais mène à « {h} »")
        l2 = lookalike(h)
        if l2:
            add(4, "lien : " + l2[1])
        elif h in RACCOURCIS or _reg(h) in RACCOURCIS:
            add(2, f"lien raccourci ({h}) qui cache la destination")
        elif not sender_ok and claimed_subj + claimed and not any(official(h, b) for b in claimed + claimed_subj):
            add(3, f"lien vers « {h} », qui n'est pas un site officiel de {(claimed + claimed_subj)[0]}")
        if h.rsplit(".", 1)[-1] in TLD_RISQUE and (claimed or claimed_subj or not sender_ok):
            add(1, f"lien en .{h.rsplit('.', 1)[-1]} (extension très utilisée par les arnaques)")
    # mots
    txt = f"{subject}\n{body[:6000]}"
    mots, why = 0, []
    for rx, pts, lib in MOTS:
        if rx.search(txt):
            mots += pts
            why.append(lib)
    if mots:
        score += min(mots, 4)
        reasons.append("mots d'alerte : " + " ; ".join(why))
    # pièces jointes
    for a in attachments:
        al = a.lower()
        if re.search(r"\.(pdf|docx?|xlsx?|jpe?g|png|txt)\.(exe|scr|js|vbs|bat|cmd|html?|zip|lnk)$", al):
            add(5, f"pièce jointe « {a} » : fausse extension (double extension)")
        elif al.endswith(PJ_DANGER):
            add(3, f"pièce jointe dangereuse « {a} »")
    return {"score": score, "reasons": reasons, "brand": brand, "arnaque": score >= SEUIL}


def verdict(r):
    if r["arnaque"]:
        return "ARNAQUE PROBABLE"
    return "à surveiller" if r["score"] >= 3 else "rien de suspect"


# ---------- état / Gmail ----------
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


def _files(p, out):
    if p.get("filename"):
        out.append(p["filename"])
    for s in p.get("parts", []) or []:
        _files(s, out)
    return out


def _fetch(mid):
    """Comme parcels._fetch mais garde aussi le HTML brut (liens), les pièces jointes et les en-têtes d'authentification."""
    import google_apps, parcels
    d = google_apps._api("GET", f"{google_apps.G}/messages/{mid}", params={"format": "full"})
    h = {x["name"].lower(): x["value"] for x in d["payload"].get("headers", [])}
    htm = parcels._html(d["payload"])
    body = google_apps._body(d["payload"]) or (parcels._strip_html(htm) if htm else "") or d.get("snippet", "")
    dt = datetime.datetime.fromtimestamp(int(d.get("internalDate", "0")) / 1000)
    return {"sender": h.get("from", ""), "subject": h.get("subject", ""), "body": body, "html": htm, "dt": dt,
            "files": _files(d["payload"], []), "auth": h.get("authentication-results", ""), "reply_to": h.get("reply-to", "")}


def _announce(e):
    txt = f"Attention monsieur, arnaque probable : un mail prétend venir de {e['brand'] or 'un organisme'}. Ne cliquez sur rien et ne donnez aucun code."
    try:
        import wake
        wake.push("phishing", text=txt)
        threading.Thread(target=wake.speak, args=(txt,), daemon=True).start()
    except Exception:
        pass


def check(announce=True, days=None):
    """Analyse les nouveaux mails de la boîte de réception, renvoie les nouvelles arnaques probables."""
    if not enabled():
        return []
    import google_apps
    with _lock:
        st = _read()
        days = days or (30 if not st.get("init") else 14)
        q = f"in:inbox -from:me newer_than:{int(days)}d"
        ids = [m["id"] for m in google_apps._api("GET", f"{google_apps.G}/messages", params={"q": q, "maxResults": 100}).get("messages", [])]
        mails = []
        for i in [i for i in ids if i not in st["seen"]][:60]:
            try:
                mails.append((i, _fetch(i)))
            except Exception:
                continue
        new = []
        for mid, m in sorted(mails, key=lambda x: x[1]["dt"]):
            st["seen"].append(mid)
            r = analyse(m["sender"], m["subject"], m["body"], m["html"], m["files"], m["auth"], m["reply_to"])
            if not r["arnaque"]:
                continue
            e = {"id": mid, "sender": re.sub(r"\s+", " ", m["sender"]).strip()[:120], "subject": re.sub(r"\s+", " ", m["subject"]).strip()[:140],
                 "score": r["score"], "reasons": r["reasons"][:6], "brand": r["brand"], "date": m["dt"].isoformat(timespec="minutes"), "done": False}
            st["mails"].append(e)
            new.append(e)
        st["seen"] = st["seen"][-800:]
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
    st = _read()
    ms = sorted(st["mails"], key=lambda e: e["date"], reverse=True)
    return {"a_traiter": [e for e in ms if not e.get("done")][:limit], "traites": [e for e in ms if e.get("done")][:3], "active": enabled()}


CONSEIL = ("Rappel fuite Xpollens : ne donnez jamais un code reçu par SMS ou mail, raccrochez si un appel prétend venir de la banque ou de Bitstack "
           "(rappelez vous-même le numéro officiel), et vérifiez vos prélèvements.")


def summary():
    """Phrase(s) parlée(s) pour « j'ai des mails suspects ? » (état local, sans réseau)."""
    if not enabled():
        return "Gmail n'est pas connecté, monsieur : je ne peux pas surveiller vos mails. " + CONSEIL
    todo = listing()["a_traiter"]
    if not todo:
        return "Aucun mail suspect détecté, monsieur. " + CONSEIL
    items = "; ".join(f"« {e['subject']} » de {parse_sender(e['sender'])[0] or parse_sender(e['sender'])[1]} ({e['reasons'][0]})" for e in todo[:4])
    n = len(todo)
    return f"Attention monsieur, {n} mail{'s' if n > 1 else ''} d'arnaque probable : {items}. Ne cliquez sur aucun lien. " + CONSEIL


def phishing_status(refresh: bool = True):
    """Outil : relit les mails (si demandé) puis liste les mails suspects."""
    if refresh and enabled():
        try:
            check(announce=False)
        except Exception:
            pass
    return summary()


def phishing_check(text: str = "", url: str = "", sender: str = ""):
    """Outil : vérifie un lien, un texte de mail/SMS collé (et éventuellement l'expéditeur). Sans argument : relit la boîte."""
    if not (text or url or sender):
        return phishing_status(True)
    body = f"{text}\n{url}"
    r = analyse(sender, text.split("\n")[0][:150], body)
    if url and not r["reasons"]:
        h = _host(url)
        if h and not official_any(h):
            r["reasons"].append(f"« {h} » n'est le site officiel d'aucune marque que je connais : vérifiez en tapant vous-même l'adresse")
    out = f"Verdict : {verdict(r)} (note {r['score']}/{SEUIL}). "
    out += ("Raisons : " + " ; ".join(r["reasons"]) + ". ") if r["reasons"] else "Aucun signal d'arnaque trouvé, mais restez prudent. "
    if r["arnaque"]:
        out += "Ne cliquez pas, ne donnez aucun code ni IBAN."
    return out


def phishing_done(all: bool = True):
    """Outil : marque les alertes comme vérifiées (jamais de suppression de mail)."""
    with _lock:
        st = _read()
        n = 0
        for e in st["mails"]:
            if not e.get("done"):
                e["done"] = True
                n += 1
        _write(st)
    return f"{n} alerte{'s' if n > 1 else ''} anti-arnaque marquée{'s' if n > 1 else ''} comme vérifiée{'s' if n > 1 else ''}, monsieur. Aucun mail n'a été supprimé."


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
    ("phishing_status", "Bouclier anti-arnaque : mails suspects / phishing dans la boîte (Bitstack, Revolut, banques, Ameli, impôts, colis…) : « est-ce une arnaque ? », « j'ai des mails suspects ? », « vérifie mes mails ». refresh=true relit Gmail.",
     {"type": "object", "properties": {"refresh": {"type": "boolean"}}, "required": []}),
    ("phishing_check", "Vérifie si un lien, un SMS ou un texte de mail collé est une arnaque (« vérifie ce mail », « ce lien est sûr ? »). Paramètres : text, url, sender (tous facultatifs).",
     {"type": "object", "properties": {"text": {"type": "string"}, "url": {"type": "string"}, "sender": {"type": "string"}}, "required": []}),
    ("phishing_done", "Marque les alertes anti-arnaque comme vérifiées (sans rien supprimer).",
     {"type": "object", "properties": {}, "required": []}),
]
FUNCS = {"phishing_status": phishing_status, "phishing_check": phishing_check, "phishing_done": phishing_done}
DANGEROUS = set()


def selftest():
    legit = [
        ("Xpollens <noreply@mail.xpollens.com>", "Information importante concernant vos données personnelles",
         "Nous vous informons d'une fuite de données concernant votre nom, IBAN, email. Ne communiquez jamais votre mot de passe ou code.", "", [], "spf=pass dkim=pass dmarc=pass"),
        ("Bitstack <hello@bitstack-app.com>", "Votre relevé mensuel", "Bonjour, retrouvez votre relevé.", '<a href="https://app.bitstack-app.com/releve">https://app.bitstack-app.com/releve</a>', [], ""),
        ("Ameli <ne-pas-repondre@ameli.fr>", "Votre remboursement est disponible", "Votre compte ameli : remboursement disponible.", "", [], ""),
        ("Revolut <no-reply@revolut.com>", "Votre code de vérification", "Votre code est 123456. Ne le partagez jamais.", "", [], ""),
        ("Amazon <order-update@amazon.fr>", "Votre colis est en livraison", "Livraison prévue demain.", '<a href="https://www.amazon.fr/gp/css/order">Suivre</a>', [], ""),
        ("Maman <maman@gmail.com>", "Dîner dimanche", "On mange à 12h, tu viens ?", "", [], ""),
        ("Crédit Agricole <info@ca-tourainepoitou.fr>", "Votre agence", "Rendez-vous confirmé.", "", [], ""),
    ]
    scam = [
        ("Bitstack Sécurité <support@bitstack-securite.com>", "Votre compte est suspendu", "Vérifiez votre compte sous 24h, confirmez votre IBAN et votre code.", "", [], ""),
        ("Revolut <alerte@revo1ut-secure.com>", "Activité suspecte", "Cliquez ici", '<a href="https://revo1ut-secure.com/login">revolut.com</a>', [], ""),
        ("Ameli <remboursement@ameli-assure.xyz>", "Remboursement en attente", "Un remboursement de 214,50 € est en attente. Saisissez votre carte bancaire.", "", [], ""),
        ("La Poste <colis@laposte-suivi.fr>", "Colis en attente : frais de livraison 1,99 EUR", "Réglez les frais de livraison.", "", [], ""),
        ("Service client <contact@xn--mazon-3ve.com>", "Votre compte Amazon", "Mettez à jour vos informations.", "", ["facture.html"], ""),
        ("Impots Gouv <info@gmail.com>", "Avis de remboursement", "Remboursement en attente.", '<a href="http://bit.ly/3xYz">https://www.impots.gouv.fr/remb</a>', [], ""),
        ("Banque <x@y.fr>", "Facture", "voir pièce jointe", "", ["facture.pdf.exe"], ""),
        ("Boursorama <noreply@boursorama.com>", "Alerte", "Vérifiez votre compte", '<a href="https://boursorama.com.secure-login.ru/a">https://boursorama.com/connexion</a>', [], ""),
    ]
    for s, sub, body, htm, pj, au in legit:
        r = analyse(s, sub, body, htm, pj, au)
        assert not r["arnaque"], ("FAUX POSITIF", s, r)
    for s, sub, body, htm, pj, au in scam:
        r = analyse(s, sub, body, htm, pj, au)
        assert r["arnaque"], ("ARNAQUE MANQUÉE", s, r)
    assert lookalike("mail.xpollens.com") is None and lookalike("impots.gouv.fr") is None
    assert lookalike("bitstack-securite.com") and lookalike("xn--abc.com") and lookalike("amazom.fr") and lookalike("paypa1.com")
    assert "ARNAQUE" in phishing_check(url="http://bitstack-verif.top/login", text="Votre compte Bitstack est bloqué, confirmez votre mot de passe sous 24h")
    assert lookalike("plants.com") is None and lookalike("cafe-paris.fr") is None
    return len(legit), len(scam)


if __name__ == "__main__":   # auto-test : python phishing.py
    a, b = selftest()
    print(f"phishing : auto-test OK ({a} légitimes non signalés, {b} arnaques détectées)")
