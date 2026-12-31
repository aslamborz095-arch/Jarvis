"""Gmail + Google Agenda (OAuth, stocké sur le PC uniquement)."""
import html as _html, os, re, json, time, base64, pathlib, datetime, urllib.parse
from email.mime.text import MIMEText

import httpx

BASE = pathlib.Path(__file__).parent
CLIENT = BASE / "data" / "google_client.json"
TOKEN = BASE / "data" / "google_token.json"
REDIRECT = "http://127.0.0.1:8765/api/google/callback"
SCOPES = "https://www.googleapis.com/auth/gmail.modify https://www.googleapis.com/auth/calendar.events https://www.googleapis.com/auth/drive.file"
TZ = "Europe/Paris"


def _client():
    d = json.loads(CLIENT.read_text())
    return d.get("installed") or d.get("web") or d


def save_client(raw):
    d = json.loads(raw)
    c = d.get("installed") or d.get("web") or d
    if "client_id" not in c or "client_secret" not in c:
        raise ValueError("Fichier JSON invalide : client_id / client_secret manquants.")
    CLIENT.parent.mkdir(exist_ok=True)
    CLIENT.write_text(json.dumps(d))


ETAT = {"ok": None, "why": "", "t": 0.0}   # dernier contrôle réel du jeton


class Expired(RuntimeError):
    """Google refuse le jeton : seul l'utilisateur peut reconnecter."""


def check():
    """Demande vraiment un jeton à Google : True (marche), False (à reconnecter), None (pas connecté, ou internet coupé)."""
    if not TOKEN.exists():
        ETAT.update(ok=None, why="", t=time.time())
        return None
    try:
        _token(force=True)
        ETAT.update(ok=True, why="", t=time.time())
    except Expired as e:
        ETAT.update(ok=False, why=str(e), t=time.time())
    except Exception as e:
        ETAT.update(ok=None, why=f"contrôle impossible : {type(e).__name__}", t=time.time())
    return ETAT["ok"]


def status():
    if TOKEN.exists() and time.time() - ETAT["t"] > 600:
        check()
    import agenda_lien
    return {"client": CLIENT.exists(), "connected": TOKEN.exists(), "ok": ETAT["ok"], "why": ETAT["why"], "agenda_lien": agenda_lien.pret(), "jours": _jours()}


def _jours():
    """Jours depuis la dernière connexion faite par l'utilisateur ; None si on ne sait pas."""
    try:
        c = json.loads(TOKEN.read_text()).get("consent")
        return int((time.time() - c) // 86400) if c else None
    except Exception:
        return None


def watch():
    """Contrôle toutes les 6 h ; prévient une fois quand Google coupe l'accès (mails, agenda, colis, emploi… s'arrêtaient sans rien dire)."""
    told = veille = False
    time.sleep(90)
    while True:
        r = check()
        print(f"[google] {'connexion valide' if r else ETAT['why'] or 'non connecté'}", flush=True)
        if r is False and not told:
            import wake
            wake.push("notice", text="La connexion Google a expiré : mails et agenda à l'arrêt. Sur le PC : ⚙ puis Connecter Google.")
        told = r is False or (told and r is None)
        # Google coupe après sept jours tant que le projet est « en test » (24/12 puis 31/12) : prévenir la veille
        if r and _jours() == 6 and not veille:
            import wake
            wake.push("notice", text="La connexion Google s'arrêtera sans doute demain. Un clic la renouvelle : Réglages, Google, Connecter Google.")
        veille = bool(r) and _jours() == 6
        time.sleep(6 * 3600 if r is not None else 1800)


def auth_url():
    c = _client()
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": c["client_id"], "redirect_uri": REDIRECT, "response_type": "code",
        "scope": SCOPES, "access_type": "offline", "prompt": "consent"})


def callback(code):
    c = _client()
    r = httpx.post("https://oauth2.googleapis.com/token", data={
        "code": code, "client_id": c["client_id"], "client_secret": c["client_secret"],
        "redirect_uri": REDIRECT, "grant_type": "authorization_code"}, timeout=20)
    r.raise_for_status()
    t = r.json(); t["expires_at"] = time.time() + t.get("expires_in", 3600) - 60
    t["scopes"], t["consent"] = t.get("scope", ""), time.time()
    TOKEN.write_text(json.dumps(t))
    ETAT.update(ok=True, why="", t=time.time())


def _token(force=False):
    if not TOKEN.exists():
        raise RuntimeError("Google n'est pas connecté : bouton ⚙ de Jarvis → Connecter Google.")
    t = json.loads(TOKEN.read_text())
    if force or time.time() > t.get("expires_at", 0):
        c = _client()
        r = httpx.post("https://oauth2.googleapis.com/token", data={
            "client_id": c["client_id"], "client_secret": c["client_secret"],
            "refresh_token": t["refresh_token"], "grant_type": "refresh_token"}, timeout=20)
        if r.status_code in (400, 401):
            code = re.sub(r"[^a-z_]", "", str((r.json() if "json" in r.headers.get("content-type", "") else {}).get("error", "")))[:40]
            ETAT.update(ok=False, why=f"Connexion Google expirée ({code or r.status_code}) : reconnecte Google dans ⚙.", t=time.time())
            raise Expired(ETAT["why"])
        if r.status_code != 200:      # panne passagère chez Google : inutile de reconnecter
            raise RuntimeError(f"Google indisponible pour le moment ({r.status_code}).")
        n = r.json(); t["access_token"] = n["access_token"]; t["expires_at"] = time.time() + n.get("expires_in", 3600) - 60
        TOKEN.write_text(json.dumps(t))
    return t["access_token"]


_HTTP = httpx.Client(timeout=30, limits=httpx.Limits(max_keepalive_connections=8))   # connexion réutilisée : ~1 s de gagnée par appel


def _api(method, url, **kw):
    r = _HTTP.request(method, url, headers={"Authorization": f"Bearer {_token()}"}, timeout=30, **kw)
    if r.status_code >= 400:
        raise RuntimeError(f"Google {r.status_code} : {r.text[:200]}")
    return r.json() if r.text else {}


G = "https://gmail.googleapis.com/gmail/v1/users/me"
C = "https://www.googleapis.com/calendar/v3/calendars/primary/events"


# ---------- Gmail ----------
def gmail_search(query: str = "is:unread", max_results: int = 8):
    """Cherche des mails (syntaxe Gmail : is:unread, from:x, subject:y, newer_than:2d…)."""
    r = _api("GET", f"{G}/messages", params={"q": query, "maxResults": 500})      # tous les identifiants : sinon l'IA prend le plafond pour le total
    found = r.get("messages", [])
    if not found:
        return "Aucun mail."
    ids = found[:max(1, min(int(max_results or 8), 20))]
    total = f"Plus de {len(found)}" if r.get("nextPageToken") else str(len(found))
    out = [f"TOTAL à annoncer : {total} mail(s). Ci-dessous seulement les {len(ids)} plus récents."]
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(6) as ex:                          # 20 mails l'un après l'autre : 21 s mesurées le 24/12
        details = list(ex.map(lambda m: _api("GET", f"{G}/messages/{m['id']}", params={"format": "metadata", "metadataHeaders": ["From", "Subject", "Date"]}), ids))
    for m, d in zip(ids, details):
        h = {x["name"]: x["value"] for x in d.get("payload", {}).get("headers", [])}
        out.append(f"[{m['id']}] {h.get('Date', '')[:22]} — {h.get('From', '')} — {h.get('Subject', '(sans objet)')}\n   {d.get('snippet', '')[:160]}")
    return "\n".join(out)


def _body(p):
    if p.get("mimeType") == "text/plain" and p.get("body", {}).get("data"):
        return base64.urlsafe_b64decode(p["body"]["data"]).decode("utf-8", "replace")
    for sub in p.get("parts", []) or []:
        t = _body(sub)
        if t:
            return t
    return ""


def gmail_read(message_id: str):
    d = _api("GET", f"{G}/messages/{message_id}", params={"format": "full"})
    h = {x["name"]: x["value"] for x in d["payload"].get("headers", [])}
    return f"De : {h.get('From')}\nObjet : {h.get('Subject')}\nDate : {h.get('Date')}\n\n{(_body(d['payload']) or d.get('snippet', ''))[:5000]}"


def last_mail_say(n=700):
    """Dernier mail reçu : expéditeur, objet, début du texte. Sans IA, donc rien d'inventé."""
    ids = _api("GET", f"{G}/messages", params={"q": "in:inbox", "maxResults": 1}).get("messages", [])
    if not ids:
        return "Votre boîte de réception est vide, monsieur."
    d = _api("GET", f"{G}/messages/{ids[0]['id']}", params={"format": "full"})
    h = {x["name"].lower(): x["value"] for x in d["payload"].get("headers", [])}
    t = _html.unescape(_body(d["payload"]) or d.get("snippet", ""))
    t = re.sub(r"https?://\S+|[\u200b-\u200f\u034f\ufeff\xad]|[-_=*]{4,}|\[image[^\]]*\]", " ", t)
    t = " ".join(t.split())
    pied = re.search(r"cet e-?mail (?:est|a [ée]t[ée]) (?:destin|envoy)|vous recevez (?:cet|ce|des) |se d[ée]sabonner|d[ée]sinscri|unsubscribe|you(?:'re| are) receiving|©", t, re.I)
    if pied and pied.start() > 20:
        t = t[:pied.start()].strip()
    qui = re.sub(r'\s*<[^>]*>|"', "", h.get("from", "")).strip() or h.get("from", "inconnu")
    return f"Dernier mail, de {qui} : « {h.get('subject') or '(sans objet)'} ». " + (t[:n].rsplit(" ", 1)[0] + "…" if len(t) > n else t)


def last_mails_say(k=3, non_lus=False):
    """Les k derniers mails reçus : expéditeur, objet, début. Sans IA."""
    ids = _api("GET", f"{G}/messages", params={"q": "in:inbox" + " is:unread" * non_lus, "maxResults": k}).get("messages", [])
    if not ids:
        return "Aucun mail non lu, monsieur." if non_lus else "Votre boîte de réception est vide, monsieur."
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(min(6, len(ids))) as ex:
        ds = list(ex.map(lambda x: _api("GET", f"{G}/messages/{x['id']}", params={"format": "metadata", "metadataHeaders": ["From", "Subject"]}), ids))
    out = []
    for d in ds:
        h = {x["name"].lower(): x["value"] for x in d["payload"].get("headers", [])}
        qui = re.sub(r'\s*<[^>]*>|"', "", h.get("from", "")).strip() or h.get("from", "inconnu")
        t = " ".join(re.sub(r"[\u200b-\u200f\u034f\ufeff\xad]", "", _html.unescape(d.get("snippet", ""))).split())
        out.append(f"- {qui} : « {h.get('subject') or '(sans objet)'} ». {t[:160]}{'…' if len(t) > 160 else ''}")
    return f"Vos {len(out)} derniers mails{' non lus' if non_lus else ''} :\n" + "\n".join(out)


def last_from_say(qui):
    """Dernier mail venant de quelqu'un (nom ou site). Sans IA."""
    r = _api("GET", f"{G}/messages", params={"q": f"from:({qui})", "maxResults": 1}).get("messages", [])
    if not r:
        return f"Aucun mail venant de « {qui} », monsieur."
    d = _api("GET", f"{G}/messages/{r[0]['id']}", params={"format": "metadata", "metadataHeaders": ["From", "Subject"]})
    h = {x["name"].lower(): x["value"] for x in d["payload"].get("headers", [])}
    nom = re.sub(r'\s*<[^>]*>|"', "", h.get("from", "")).strip() or h.get("from", "inconnu")
    t = datetime.datetime.fromtimestamp(int(d.get("internalDate") or 0) / 1000)
    s = " ".join(re.sub(r"[\u200b-\u200f\u034f\ufeff\xad]", "", _html.unescape(d.get("snippet", ""))).split())
    return f"Le plus récent, de {nom}, le {t:%d/%m à %H:%M} : « {h.get('subject') or '(sans objet)'} ». {s}"


def _raw(to, subject, body):
    m = MIMEText(body, "plain", "utf-8"); m["To"] = to; m["Subject"] = subject
    return base64.urlsafe_b64encode(m.as_bytes()).decode()


def gmail_draft(to: str, subject: str, body: str):
    _api("POST", f"{G}/drafts", json={"message": {"raw": _raw(to, subject, body)}})
    return f"Brouillon créé pour {to} (Gmail → Brouillons)."


def gmail_send(to: str, subject: str, body: str):
    _api("POST", f"{G}/messages/send", json={"raw": _raw(to, subject, body)})
    return f"Mail envoyé à {to}."


def unread_summary(depuis=""):
    """« Combien de mails non lus ? » sans IA : total exact et 3 derniers objets. depuis : aujourd'hui, hier ou vide (tous)."""
    q = "is:unread in:inbox"
    if depuis:
        q += f" after:{datetime.date.today() - datetime.timedelta(days=depuis == 'hier'):%Y/%m/%d}"
    r = _api("GET", f"{G}/messages", params={"q": q, "maxResults": 500})
    found = r.get("messages", [])
    quand = {"hier": " depuis hier", "aujourd'hui": " aujourd'hui"}.get(depuis, "")
    if not found:
        return f"Aucun mail non lu{quand}, monsieur."
    objets = []
    for m in found[:3]:
        d = _api("GET", f"{G}/messages/{m['id']}", params={"format": "metadata", "metadataHeaders": ["Subject"]})
        objets.append(next((h["value"] for h in d.get("payload", {}).get("headers", []) if h["name"].lower() == "subject"), "") or "(sans objet)")
    n = f"plus de {len(found)}" if r.get("nextPageToken") else len(found)
    s = "s" if len(found) > 1 else ""
    return f"{n} mail{s} non lu{s}{quand}. " + ("Les derniers : " if s else "Objet : ") + " ; ".join(f"« {o} »" for o in objets) + "."


# ---------- Agenda ----------
def _evenements(deb, fin, n):
    """API Google ; accès coupé ou absent : adresse secrète de l'agenda si elle est réglée."""
    import agenda_lien
    try:
        return _api("GET", C, params={"timeMin": deb.isoformat(), "timeMax": fin.isoformat(), "singleEvents": "true", "orderBy": "startTime", "maxResults": n}).get("items", [])
    except RuntimeError:
        if not agenda_lien.pret():
            raise
        return agenda_lien.evenements(deb, fin)


def agenda_say(d1, d2, quand):
    """Rendez-vous entre deux jours compris, en phrases, sans IA."""
    deb = datetime.datetime.combine(d1, datetime.time()).astimezone()
    fin = datetime.datetime.combine(d2 + datetime.timedelta(days=1), datetime.time()).astimezone()
    it = _evenements(deb, fin, 100)
    if not it:
        return f"Rien de prévu {quand}, monsieur."
    out = []
    for e in it:
        s = e["start"].get("dateTime") or e["start"]["date"]
        j = f"{s[8:10]}/{s[5:7]} " if d1 != d2 else ""
        out.append(f"{j}{'à ' + s[11:16] if 'T' in s else 'toute la journée'} : {e.get('summary', '(sans titre)')}" + (f", {e['location']}" if e.get("location") else ""))
    return f"{len(it)} rendez-vous {quand}. " + " ; ".join(out) + "."


def calendar_list(days: int = 7):
    now = datetime.datetime.now(datetime.timezone.utc)
    items = _evenements(now, now + datetime.timedelta(days=int(days)), 250)
    if not items:
        return "Aucun rendez-vous."
    return "\n".join(f"[{e['id']}] {(e['start'].get('dateTime') or e['start'].get('date'))[:16].replace('T', ' ')} — {e.get('summary', '(sans titre)')}"
                     + (f" @ {e['location']}" if e.get("location") else "") for e in items)


def calendar_add(title: str, start: str, end: str = "", description: str = "", location: str = ""):
    """start/end au format AAAA-MM-JJTHH:MM (heure de Paris). Fin par défaut : +1 h."""
    try:
        s = datetime.datetime.fromisoformat(start)
    except (TypeError, ValueError):
        return "Erreur : start doit être au format AAAA-MM-JJTHH:MM. Demande la date et l'heure à l'utilisateur si elles manquent."
    e = datetime.datetime.fromisoformat(end) if end else s + datetime.timedelta(hours=1)
    ev = _api("POST", C, json={"summary": title, "description": description, "location": location,
                               "start": {"dateTime": s.isoformat(timespec="minutes") + ":00", "timeZone": TZ},
                               "end": {"dateTime": e.isoformat(timespec="minutes") + ":00", "timeZone": TZ}})
    return f"Ajouté à l'agenda : {title}, {s:%d/%m %H:%M} ({ev.get('id')})."


def calendar_delete(event_id: str):
    _api("DELETE", f"{C}/{urllib.parse.quote(event_id, safe='')}")      # erreur Google = erreur dite, plus de faux « supprimé »
    return "Rendez-vous supprimé."


S, I = {"type": "string"}, {"type": "integer"}
def _p(props, req=None):
    return {"type": "object", "properties": props, "required": req if req is not None else list(props)}

SPECS = [
    ("gmail_search", "Cherche/liste des mails Gmail (query syntaxe Gmail, défaut : non lus). La première ligne donne le nombre total.", _p({"query": S, "max_results": I}, [])),
    ("gmail_read", "Lit un mail Gmail par son id.", _p({"message_id": S})),
    ("gmail_draft", "Crée un brouillon Gmail.", _p({"to": S, "subject": S, "body": S})),
    ("gmail_send", "Envoie un mail Gmail.", _p({"to": S, "subject": S, "body": S})),
    ("calendar_list", "Liste les rendez-vous Google Agenda des prochains jours.", _p({"days": I}, [])),
    ("calendar_add", "Ajoute un rendez-vous (start AAAA-MM-JJTHH:MM, heure de Paris).", _p({"title": S, "start": S, "end": S, "description": S, "location": S}, ["title", "start"])),
    ("calendar_delete", "Supprime un rendez-vous par son id.", _p({"event_id": S})),
]
FUNCS = {n: globals()[n] for n, _, _ in SPECS}
DANGEROUS = {"gmail_send", "calendar_delete"}
