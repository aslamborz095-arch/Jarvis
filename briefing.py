"""Briefing vocal du matin et du soir : agenda (du jour le matin, du lendemain le soir), mails importants non lus, 3 priorités au plus.

- Mails : non lus de la boîte de réception, sans les catégories Promotions / Réseaux sociaux / Forums de Gmail,
  sans les lettres d'information (en-tête de désabonnement, sauf si Gmail les juge importants) ni les réseaux sociaux.
- Priorités classées par urgence, d'après l'état local des autres modules (arnaques, échéances, courrier administratif,
  colis) et les tâches, rendez-vous et mails importants. Trois au plus.
- Lu à voix haute avec la voix de Jarvis (wake.speak : voix britannique par défaut, réglable dans ⚙), affiché à l'écran
  et en carte sur /tableau. Texte construit sans IA : rien d'inventé.
- Heures par défaut 08:00 et 21:00 ; réglables à la voix (briefing_heures) ou dans .env (JARVIS_BRIEFING_MATIN,
  JARVIS_BRIEFING_SOIR ; « off » coupe). Un PC allumé dans l'heure et demie qui suit lit encore le briefing, une seule fois.
- À la demande : « briefing », « fais-moi le point », « briefing du soir ».
- Source absente (pas de jeton Google, réseau coupé) : le briefing dit ce qu'il a, sans planter.
- Dernier briefing et heures dans data/briefing.json.
"""
import os, re, json, time, pathlib, datetime, threading

BASE = pathlib.Path(__file__).parent
FILE = BASE / "data" / "briefing.json"
DEFAUT = {"matin": "08:00", "soir": "21:00"}
FENETRE = 90   # minutes après l'heure prévue pendant lesquelles le briefing est encore lu (PC allumé en retard)
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
RESEAUX = re.compile(r"facebook|facebookmail|instagram|linkedin|twitter|\bx\.com|tiktok|snapchat|pinterest|youtube|reddit|discord|threads\.net|tumblr|quora|meetup", re.I)
PUB = re.compile(r"\boffres?\b|\boffrez\b|promo|[-−]\s?\d{1,2}\s?%|soldes|r[ée]duction|black friday|cyber monday|newsletter|lettre d'information|webinaire|\bdeals?\b|jusqu'[àa] -", re.I)
_lock = threading.Lock()


def _read():
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write(d):
    FILE.parent.mkdir(exist_ok=True)
    FILE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def _hhmm(v):
    """« 8h », « 08:30 », « 21 h 15 » → « 08:00 »… ; « off », « non », « aucun » → « off » ; sinon None."""
    v = (v or "").strip().lower()
    if v in ("off", "non", "aucun", "jamais", "coupe", "coupé", "desactive", "désactivé"):
        return "off"
    m = re.fullmatch(r"(\d{1,2})\s*(?:h|:|heures?)?\s*(\d{2})?", v)
    if not m or int(m.group(1)) > 23 or int(m.group(2) or 0) > 59:
        return None
    return f"{int(m.group(1)):02d}:{int(m.group(2) or 0):02d}"


def heures():
    """Heures du briefing : réglage enregistré, sinon .env, sinon 08:00 / 21:00."""
    st = _read().get("heures", {})
    return {k: st.get(k) or _hhmm(os.getenv(f"JARVIS_BRIEFING_{k.upper()}", "")) or d for k, d in DEFAUT.items()}


def _moment(kind, now):
    if kind in ("matin", "soir"):
        return kind
    return "matin" if now.hour < 15 else "soir"


def _date_dite(d):
    return f"{JOURS[d.weekday()]} {d.day}{'er' if d.day == 1 else ''} {MOIS[d.month - 1]}"


def _google():
    try:
        import google_apps
        return google_apps if google_apps.TOKEN.exists() and google_apps.CLIENT.exists() else None
    except Exception:
        return None


# ---------- sources (None = indisponible, [] = rien) ----------
def agenda(jour):
    """Rendez-vous du jour donné : [{"heure", "titre", "lieu"}], ou None si l'agenda n'est pas joignable."""
    g = _google()
    if not g:
        return None
    try:
        deb = datetime.datetime.combine(jour, datetime.time()).astimezone()
        fin = deb + datetime.timedelta(days=1)
        it = g._api("GET", g.C, params={"timeMin": deb.isoformat(), "timeMax": fin.isoformat(), "singleEvents": "true",
                                        "orderBy": "startTime", "maxResults": 30}).get("items", [])
    except Exception as e:
        print(f"[briefing] agenda : {type(e).__name__}", flush=True)
        return None
    out = []
    for e in it:
        s = e.get("start", {}).get("dateTime") or e.get("start", {}).get("date") or ""
        out.append({"heure": s[11:16] if "T" in s else "", "titre": (e.get("summary") or "(sans titre)").strip()[:120],
                    "lieu": (e.get("location") or "").strip()[:80]})
    return out


def _nom(sender):
    n = re.sub(r'\s*<[^>]*>|"', "", sender or "").strip()
    return n or re.sub(r"[<>]", "", sender or "").strip() or "inconnu"


def garder(sender, subject, labels=(), desabonnement=False):
    """Mail important ? Écarte pubs, réseaux sociaux et lettres d'information."""
    labels = set(labels or ())
    if re.search(r"notifications@github\.com|noreply@github\.com", sender or "", re.I) and re.search(r"\brun (?:failed|cancelled|succeeded)\b|PR run", subject or "", re.I):      # essais automatiques de Jarvis
        return False
    if labels & {"CATEGORY_PROMOTIONS", "CATEGORY_SOCIAL", "CATEGORY_FORUMS", "SPAM"}:
        return False
    if RESEAUX.search(sender or "") or PUB.search(subject or ""):
        return False
    if desabonnement and "IMPORTANT" not in labels:
        return False
    return True


def mails():
    """Mails importants non lus des 3 derniers jours : [{"de", "objet", "important", "date"}], ou None si Gmail n'est pas joignable."""
    g = _google()
    if not g:
        return None
    try:
        q = "is:unread in:inbox -category:promotions -category:social -category:forums newer_than:3d"
        ids = g._api("GET", f"{g.G}/messages", params={"q": q, "maxResults": 25}).get("messages", [])
        from concurrent.futures import ThreadPoolExecutor
        def meta(m):
            try:
                return g._api("GET", f"{g.G}/messages/{m['id']}", params={"format": "metadata", "metadataHeaders": ["From", "Subject", "List-Unsubscribe"]})
            except Exception:
                return None
        with ThreadPoolExecutor(6) as ex:
            ds = [d for d in ex.map(meta, ids) if d]
    except Exception as e:
        print(f"[briefing] mails : {type(e).__name__}", flush=True)
        return None
    out = []
    for d in ds:
        h = {x["name"].lower(): x["value"] for x in d.get("payload", {}).get("headers", [])}
        if not garder(h.get("from", ""), h.get("subject", ""), d.get("labelIds", []), bool(h.get("list-unsubscribe"))):
            continue
        dt = datetime.datetime.fromtimestamp(int(d.get("internalDate") or 0) / 1000)
        out.append({"de": _nom(h.get("from", ""))[:60], "objet": re.sub(r"\s+", " ", h.get("subject") or "(sans objet)").strip()[:120],
                    "important": "IMPORTANT" in d.get("labelIds", []), "date": dt.isoformat(timespec="minutes")})
    out.sort(key=lambda m: m["date"], reverse=True)
    out.sort(key=lambda m: not m["important"])   # tri stable : importants d'abord, puis plus récents
    return out


def _taches():
    try:
        import proactive
        return [x for x in proactive._tl() if not x.get("done")]
    except Exception:
        return []


def priorites(jour, rdv=None, courriers=None, today=None):
    """3 priorités au plus, classées par urgence (1 urgent, 2 important, 3 à faire) : [{"texte", "urgence", "source"}]."""
    today = today or datetime.date.today()
    c = []   # (urgence, ordre, texte, source)
    def ajoute(u, txt, src):
        c.append((u, len(c), txt, src))
    try:
        import phishing
        for e in phishing.listing()["a_traiter"][:1]:
            ajoute(1, f"mail d'arnaque probable « {e.get('subject', '')[:60]} » : ne cliquez sur aucun lien", "arnaque")
    except Exception:
        pass
    try:
        import echeances
        for a in echeances.listing()["echeances"]:
            if a.get("datee") and a["jours"] <= 3 or a.get("type") == "paiement":
                ajoute(1 if a["jours"] <= 1 or a.get("type") == "paiement" else 2, f"{a['libelle']} chez {a['nom']}, {a['quand']}", "echeance")
    except Exception:
        pass
    try:
        import admin_mail
        for e in admin_mail.listing()["a_traiter"][:2]:
            ajoute(1 if e.get("urgent") else 3, f"courrier {e.get('organisme', 'administratif')} : {e.get('subject', '')[:70]}", "administratif")
    except Exception:
        pass
    for t in _taches():
        due = t.get("due") or ""
        try:
            d = datetime.date.fromisoformat(due[:10]) if due else None
        except ValueError:
            d = None
        if d and d < today:
            ajoute(1, f"tâche en retard : {t['text']}", "tache")
        elif d and d <= jour:
            ajoute(2, f"tâche pour {'aujourd' + chr(39) + 'hui' if d == today else 'demain'} : {t['text']}", "tache")
    for e in (rdv or [])[:1]:
        quand = "aujourd'hui" if jour == today else "demain"
        ajoute(2, f"rendez-vous {quand}" + (f" à {e['heure'].replace(':', ' h ')}" if e["heure"] else "") + f" : {e['titre']}", "agenda")
    for m in [m for m in (courriers or []) if m.get("important")][:2]:
        ajoute(2, f"répondre à {m['de']} : « {m['objet'][:60]} »", "mail")
    try:
        import parcels
        for p in parcels.listing()["en_cours"]:
            if p["status"] in ("en livraison", "point relais"):
                ajoute(3, f"colis {p['carrier']} {'à retirer en point relais' if p['status'] == 'point relais' else 'en cours de livraison'}", "colis")
                break
    except Exception:
        pass
    for t in _taches():
        if not t.get("due"):
            ajoute(3, f"tâche : {t['text']}", "tache")
            break
    vus, out = set(), []
    for u, _, txt, src in sorted(c):
        if txt.lower() not in vus:
            vus.add(txt.lower())
            out.append({"texte": txt, "urgence": u, "source": src})
    return out[:3]


def _meteo():
    try:
        import proactive
        return proactive.weather()
    except Exception:
        return ""


# ---------- composition ----------
def _phrase_agenda(rdv, quand):
    if rdv is None:
        return "Je n'ai pas accès à votre agenda."
    if not rdv:
        return f"Rien à l'agenda {quand}."
    l = [(f"à {e['heure'].replace(':', ' h ')}" if e["heure"] else "toute la journée") + f", {e['titre']}" + (f", {e['lieu']}" if e["lieu"] else "") for e in rdv[:6]]
    n = len(rdv)
    return f"{quand.capitalize()}, {n} rendez-vous : " + " ; ".join(l) + (f", et {n - 6} autres" if n > 6 else "") + "."


def _phrase_mails(ms):
    if ms is None:
        return "Gmail n'est pas connecté : je ne peux pas lire vos mails."
    if not ms:
        return "Aucun mail important non lu."
    n = len(ms)
    l = [f"de {m['de']}, « {m['objet']} »" for m in ms[:3]]
    return f"{n} mail{'s' if n > 1 else ''} important{'s' if n > 1 else ''} non lu{'s' if n > 1 else ''} : " + " ; ".join(l) + (f", et {n - 3} autre{'s' if n > 4 else ''}" if n > 3 else "") + "."


def _phrase_priorites(ps):
    if not ps:
        return "Aucune priorité particulière."
    if len(ps) == 1:
        return f"Votre priorité : {ps[0]['texte']}."
    rangs = ["un", "deux", "trois"]
    return "Vos priorités : " + " ; ".join(f"{rangs[i]}, {p['texte']}" for i, p in enumerate(ps)) + "."


def compose(kind="", now=None):
    """Prépare le briefing (sans le lire) : dict avec le texte parlé et les éléments de la carte /tableau."""
    now = now or datetime.datetime.now()
    kind = _moment(kind, now)
    today = now.date()
    jour = today if kind == "matin" else today + datetime.timedelta(days=1)
    quand = "aujourd'hui" if kind == "matin" else "demain"
    rdv, ms = agenda(jour), mails()
    ps = priorites(jour, rdv, ms, today)
    meteo = _meteo() if kind == "matin" else ""
    salut = "Bonjour" if now.hour < 18 else "Bonsoir"
    tete = (f"{salut}, monsieur. Voici votre briefing du {_date_dite(today)}." if kind == "matin"
            else f"{salut}, monsieur. Voici le point pour demain, {_date_dite(jour)}.")
    morceaux = [tete] + ([f"Météo : {meteo}."] if meteo else []) + [_phrase_agenda(rdv, quand), _phrase_mails(ms), _phrase_priorites(ps),
                                                                   "Bonne journée, monsieur." if kind == "matin" else "Bonne soirée, monsieur."]
    manque = [n for n, v in (("agenda", rdv), ("mails", ms)) if v is None]
    return {"moment": kind, "jour": jour.isoformat(), "titre": f"Briefing du {'matin' if kind == 'matin' else 'soir'}",
            "at": now.isoformat(timespec="minutes"), "meteo": meteo, "agenda": rdv or [], "mails": ms or [], "priorites": ps,
            "manque": manque, "texte": " ".join(morceaux)}


def run(kind="", speak=True, now=None):
    """Compose, enregistre (carte /tableau), affiche et (si speak) lit le briefing. Renvoie le texte."""
    b = compose(kind, now)
    with _lock:
        st = _read()
        st["dernier"] = b
        st.setdefault("faits", {})[b["moment"]] = (now or datetime.datetime.now()).date().isoformat()
        _write(st)
    if speak:
        try:
            import wake
            wake.push("briefing", text=b["texte"])
            threading.Thread(target=wake.speak, args=(b["texte"],), daemon=True).start()
        except Exception:
            pass
    return b["texte"]


def du(now=None):
    """Créneau dont c'est l'heure et pas encore lu aujourd'hui (« matin » / « soir »), sinon None."""
    now = now or datetime.datetime.now()
    faits = _read().get("faits", {})
    for k, h in heures().items():
        if h == "off" or faits.get(k) == now.date().isoformat():
            continue
        t = datetime.datetime.combine(now.date(), datetime.time(*map(int, h.split(":"))))
        if t <= now < t + datetime.timedelta(minutes=FENETRE):
            return k
    return None


def carte():
    """Pour /tableau : dernier briefing, heures prévues."""
    st = _read()
    return {"dernier": st.get("dernier"), "heures": heures()}


# ---------- outils ----------
def briefing_vocal(moment: str = ""):
    """Outil : briefing tout de suite (moment = matin, soir ou vide selon l'heure). La réponse est lue par le canal habituel."""
    m = (moment or "").lower()
    return run("soir" if "soir" in m or "demain" in m else "matin" if "matin" in m or "jour" in m else "", speak=False)


def briefing_heures(matin: str = "", soir: str = ""):
    """Outil : change l'heure du briefing du matin et/ou du soir (« 7h30 », « off » pour couper)."""
    nv = {}
    for k, v in (("matin", matin), ("soir", soir)):
        if v:
            h = _hhmm(v)
            if not h:
                return f"Heure non comprise pour le briefing du {k} : « {v} » (exemples : 7h30, 21:00, off)."
            nv[k] = h
    with _lock:
        st = _read()
        st.setdefault("heures", {}).update(nv)
        _write(st)
    h = heures()
    dit = lambda k: "désactivé" if h[k] == "off" else f"à {h[k].replace(':', ' h ')}"
    return f"Briefing du matin {dit('matin')}, briefing du soir {dit('soir')}, monsieur."


def start():
    def loop():
        time.sleep(60)
        while True:
            try:
                k = du()
                if k:
                    run(k)
            except Exception as e:
                print(f"[briefing] {type(e).__name__} : {e}", flush=True)
            time.sleep(30)
    threading.Thread(target=loop, daemon=True).start()


S = {"type": "string"}
SPECS = [
    ("briefing_vocal", "Briefing vocal : rendez-vous du jour (matin) ou de demain (soir), mails importants non lus, 3 priorités : « fais-moi le point », « briefing du soir ». moment = matin | soir | vide (selon l'heure).",
     {"type": "object", "properties": {"moment": S}, "required": []}),
    ("briefing_heures", "Change l'heure du briefing vocal automatique (défaut 8h et 21h) : matin / soir = « 7h30 », « 21:00 » ou « off ».",
     {"type": "object", "properties": {"matin": S, "soir": S}, "required": []}),
]
FUNCS = {"briefing_vocal": briefing_vocal, "briefing_heures": briefing_heures}
DANGEROUS = set()
