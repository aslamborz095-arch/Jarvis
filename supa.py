"""Anti-pause Supabase : garde les projets du plan gratuit éveillés (pause auto après 7 jours sans activité).

- Ping toutes les 12 h de chaque projet : /auth/v1/health + /rest/v1/ avec la clé anon (vraie requête API = activité).
- Projets connus par :
    * SUPABASE_ACCESS_TOKEN (jeton personnel, supabase.com/dashboard/account/tokens) : liste des projets, état,
      clés anon récupérées seules, et RESTAURATION AUTO d'un projet en pause ;
    * et/ou SUPABASE_PROJECTS="https://xxx.supabase.co|cle_anon;https://yyy.supabase.co|cle_anon" (ou SUPABASE_URL + SUPABASE_ANON_KEY) ;
    * et/ou l'outil supabase_add (gardé dans data/supabase.json).
- Lit aussi les mails supabase.com « has been paused » / « will be paused » : alerte rouge sur /tableau + annonce vocale unique.
"""
import os, re, json, time, pathlib, datetime, threading
import httpx

BASE = pathlib.Path(__file__).parent
FILE = BASE / "data" / "supabase.json"
EVERY = 12 * 3600
MAPI = "https://api.supabase.com/v1"
_lock = threading.Lock()


def _read():
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"projects": {}, "alerts": [], "seen": [], "last_ping": {}}


def _write(d):
    FILE.parent.mkdir(exist_ok=True)
    FILE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def _token():
    return os.getenv("SUPABASE_ACCESS_TOKEN", "").strip()


def _ref(url):
    m = re.search(r"https?://([a-z0-9]{8,40})\.supabase\.(co|in)", url or "")
    return m.group(1) if m else ""


def _env_projects():
    out = {}
    raw = os.getenv("SUPABASE_PROJECTS", "")
    if os.getenv("SUPABASE_URL") and os.getenv("SUPABASE_ANON_KEY"):
        raw += ";" + os.getenv("SUPABASE_URL") + "|" + os.getenv("SUPABASE_ANON_KEY")
    for part in raw.split(";"):
        if "|" in part:
            url, key = (x.strip() for x in part.split("|", 1))
            if _ref(url):
                out[_ref(url)] = {"ref": _ref(url), "url": url.rstrip("/"), "key": key, "name": _ref(url)}
    return out


def _mapi(method, path, **kw):
    r = httpx.request(method, MAPI + path, headers={"Authorization": f"Bearer {_token()}"}, timeout=20, **kw)
    r.raise_for_status()
    return r.json() if r.text else {}


def _api_projects():
    """Via le jeton personnel : {ref: {ref, name, url, key, status}}."""
    if not _token():
        return {}
    out = {}
    for p in _mapi("GET", "/projects"):
        ref = p.get("id") or p.get("ref")
        if not ref:
            continue
        d = {"ref": ref, "name": p.get("name") or ref, "url": f"https://{ref}.supabase.co", "status": p.get("status", "")}
        try:
            keys = _mapi("GET", f"/projects/{ref}/api-keys")
            d["key"] = next((k.get("api_key") for k in keys if k.get("name") in ("anon", "publishable") and k.get("api_key")), "")
        except Exception:
            d["key"] = ""
        out[ref] = d
    return out


def projects():
    st = _read()
    allp = dict(st.get("projects", {}))
    allp.update(_env_projects())
    try:
        for ref, d in _api_projects().items():
            allp[ref] = {**allp.get(ref, {}), **{k: v for k, v in d.items() if v}}
    except Exception:
        pass
    return allp


def restore(ref):
    """Restaure un projet en pause (jeton personnel requis)."""
    if not _token():
        return False
    try:
        _mapi("POST", f"/projects/{ref}/restore")
        return True
    except Exception:
        return False


def ping(p):
    """→ (ok, détail). Une vraie requête API compte comme activité du projet."""
    h = {"apikey": p.get("key", ""), "Authorization": f"Bearer {p.get('key', '')}"} if p.get("key") else {}
    try:
        a = httpx.get(p["url"] + "/auth/v1/health", headers=h, timeout=20)
        b = httpx.get(p["url"] + "/rest/v1/", headers=h, timeout=20)
        if a.status_code in (540, 503) or b.status_code in (540, 503):
            return False, "en pause"
        return a.status_code < 500 and b.status_code < 500, f"auth {a.status_code} / rest {b.status_code}"
    except Exception as e:
        return False, f"injoignable ({type(e).__name__})"


def _announce(txt):
    try:
        import wake
        wake.push("supabase", text=txt)
        threading.Thread(target=wake.speak, args=(txt,), daemon=True).start()
    except Exception:
        pass


def _alert(st, key, text, announce=True):
    if any(a["key"] == key for a in st["alerts"]):
        return
    st["alerts"] = (st["alerts"] + [{"key": key, "text": text, "date": datetime.datetime.now().isoformat(timespec="minutes"), "done": False}])[-20:]
    if announce:
        _announce(text)


def check_mail(st, announce=True):
    """Mails supabase.com de mise en pause."""
    try:
        import parcels, google_apps
        if not parcels.enabled():
            return
        q = 'from:supabase.com newer_than:14d (paused OR "will be paused" OR pause)'
        ids = [m["id"] for m in google_apps._api("GET", f"{google_apps.G}/messages", params={"q": q, "maxResults": 20}).get("messages", [])]
        for i in [i for i in ids if i not in st["seen"]]:
            st["seen"].append(i)
            try:
                sender, subject, body, dt = parcels._fetch(i)
            except Exception:
                continue
            m = re.search(r"project\s+(.+?)\s+(has been|will be|is going to be)\s+paused", subject + " " + body[:500], re.I)
            if not m:
                continue
            name, soon = m.group(1).strip(" .\"'«»"), m.group(2).lower() != "has been"
            ref = next((r for r, p in projects().items() if p.get("name", "").lower() == name.lower()), "")
            if not soon and ref and restore(ref):
                _alert(st, f"mail:{i}", f"Projet Supabase {name} mis en pause : je l'ai restauré, monsieur.", announce)
            elif soon:
                _alert(st, f"mail:{i}", f"Projet Supabase {name} bientôt en pause : je le maintiens éveillé." if ref else
                       f"Projet Supabase {name} bientôt en pause : ajoutez son adresse et sa clé anon pour que je le garde éveillé.", announce)
            else:
                _alert(st, f"mail:{i}", f"Projet Supabase {name} en pause : restaurez-le sur supabase.com (projet {name} → Restore), "
                       "ou donnez-moi un jeton SUPABASE_ACCESS_TOKEN pour que je le fasse seul.", announce)
        st["seen"] = st["seen"][-200:]
    except Exception:
        pass


def check(announce=True, force=False):
    with _lock:
        st = _read()
        check_mail(st, announce)
        now = time.time()
        for ref, p in projects().items():
            if p.get("status", "").upper() in ("INACTIVE", "PAUSED"):
                if restore(ref):
                    _alert(st, f"restore:{ref}:{int(now // 86400)}", f"Projet Supabase {p.get('name', ref)} était en pause : restauration lancée.", announce)
                continue
            if not force and now - st["last_ping"].get(ref, {}).get("t", 0) < EVERY - 60:
                continue
            ok, det = ping(p)
            st["last_ping"][ref] = {"t": now, "ok": ok, "detail": det, "name": p.get("name", ref)}
            if not ok and det == "en pause":
                if restore(ref):
                    _alert(st, f"restore:{ref}:{int(now // 86400)}", f"Projet Supabase {p.get('name', ref)} était en pause : restauration lancée.", announce)
                else:
                    _alert(st, f"pause:{ref}:{int(now // 86400)}", f"Projet Supabase {p.get('name', ref)} en pause : restaurez-le sur supabase.com.", announce)
        _write(st)
        return st


def listing():
    st = _read()
    pings = [{"ref": r, **v, "date": datetime.datetime.fromtimestamp(v["t"]).isoformat(timespec="minutes")} for r, v in st["last_ping"].items()]
    return {"alerts": [a for a in st["alerts"] if not a.get("done")][-5:], "projects": pings,
            "configured": bool(_token() or _env_projects() or st.get("projects"))}


def supabase_status(refresh: bool = True):
    """Outil : état des projets Supabase surveillés."""
    st = check(announce=False, force=True) if refresh else _read()
    l = listing()
    out = [a["text"] for a in l["alerts"]]
    for p in l["projects"]:
        out.append(f"{p.get('name', p['ref'])} : {'éveillé' if p['ok'] else p['detail']}")
    if not l["configured"]:
        out.append("aucun projet configuré : donnez-moi l'adresse et la clé anon (supabase_add) ou un jeton SUPABASE_ACCESS_TOKEN")
    return ("Supabase : " + " ; ".join(out) + ".") if out else "Supabase : rien à signaler, monsieur."


def supabase_add(url: str, anon_key: str, name: str = ""):
    """Outil : ajoute un projet à garder éveillé."""
    ref = _ref(url)
    if not ref:
        return "Adresse invalide : attendu https://xxxx.supabase.co"
    with _lock:
        st = _read()
        st["projects"][ref] = {"ref": ref, "url": url.rstrip("/"), "key": anon_key.strip(), "name": name or ref}
        _write(st)
    ok, det = ping(st["projects"][ref])
    return f"Projet {name or ref} ajouté : {'éveillé' if ok else det}. Je le pinguerai toutes les 12 heures."


def supabase_done(key: str = ""):
    """Outil : marque les alertes Supabase comme traitées (toutes si key vide)."""
    with _lock:
        st = _read()
        for a in st["alerts"]:
            if not key or a["key"] == key:
                a["done"] = True
        _write(st)
    return "Alertes Supabase traitées."


def start():
    def loop():
        time.sleep(180)
        while True:
            try:
                check()
            except Exception:
                pass
            time.sleep(3600)   # vérif mails chaque heure, ping projets toutes les 12 h
    threading.Thread(target=loop, daemon=True).start()


SPECS = [
    ("supabase_status", "Anti-pause Supabase : état des projets (éveillé / en pause), alertes de mise en pause : « état de Supabase », « Tablo est en pause ? ».",
     {"type": "object", "properties": {"refresh": {"type": "boolean"}}, "required": []}),
    ("supabase_add", "Ajoute un projet Supabase à garder éveillé (adresse https://xxxx.supabase.co + clé anon).",
     {"type": "object", "properties": {"url": {"type": "string"}, "anon_key": {"type": "string"}, "name": {"type": "string"}}, "required": ["url", "anon_key"]}),
    ("supabase_done", "Marque les alertes Supabase comme traitées.",
     {"type": "object", "properties": {"key": {"type": "string"}}, "required": []}),
]
FUNCS = {"supabase_status": supabase_status, "supabase_add": supabase_add, "supabase_done": supabase_done}
DANGEROUS = set()


if __name__ == "__main__":   # auto-test : python supa.py
    assert _ref("https://abcdefghijklmnop.supabase.co/") == "abcdefghijklmnop"
    assert _ref("http://exemple.com") == ""
    os.environ["SUPABASE_PROJECTS"] = "https://abcdefghijklmnop.supabase.co|k1;mauvais|k2"
    assert list(_env_projects()) == ["abcdefghijklmnop"]
    m = re.search(r"project\s+(.+?)\s+(has been|will be|is going to be)\s+paused", "Your Supabase Project Tablo has been paused.", re.I)
    assert m and m.group(1) == "Tablo"
    print("supa : auto-test OK")
