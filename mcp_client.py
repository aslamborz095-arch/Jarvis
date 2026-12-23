"""Connecteurs MCP : Jarvis se branche sur les mêmes connecteurs que Claude, ChatGPT ou Gemini (Notion, GitHub, Home Assistant, n8n…).

Deux types : adresse web (Streamable HTTP) ou programme local (stdio, ex. « npx -y @modelcontextprotocol/server-filesystem C:\\dossier »).
Chaque outil distant devient mcp_<connecteur>_<outil>. Sécurité : ajouter un connecteur demande validation ; tout outil distant aussi,
sauf ceux que l'utilisateur a marqués « lecture libre » (trust=lecture) ET que le serveur annonce en lecture seule.
Config : data/mcp.json. Connexion en arrière-plan au démarrage : une panne de connecteur ne bloque jamais Jarvis.
"""
import json, os, pathlib, queue, re, shlex, shutil, subprocess, threading, time

BASE = pathlib.Path(__file__).parent
FILE = BASE / "data" / "mcp.json"
NOWIN = 0x08000000 if os.name == "nt" else 0
PROTO = "2025-06-18"
CONNS, ERR = {}, {}
_lock = threading.RLock()


def _load():
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save(d):
    FILE.parent.mkdir(exist_ok=True)
    FILE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def _slug(s):
    import toolbox
    return re.sub(r"[^a-z0-9]+", "_", toolbox.plain(s)).strip("_")[:20] or "connecteur"


class Stdio:
    def __init__(self, cfg):
        cmd = cfg["command"]
        args = shlex.split(cmd, posix=os.name != "nt")
        args = [a.strip('"') for a in args]
        args[0] = shutil.which(args[0]) or args[0]   # npx → npx.cmd sous Windows
        self.p = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  text=True, encoding="utf-8", errors="replace", bufsize=1, creationflags=NOWIN,
                                  env={**os.environ, **(cfg.get("env") or {})})
        self.wait, self.wl = {}, threading.Lock()
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        for line in self.p.stdout:
            try:
                m = json.loads(line)
            except Exception:
                continue
            if not isinstance(m, dict):
                continue
            if "method" in m and "id" in m:   # demande du serveur vers nous : non prise en charge, sauf ping
                self._write({"jsonrpc": "2.0", "id": m["id"], **({"result": {}} if m["method"] == "ping" else
                             {"error": {"code": -32601, "message": "non pris en charge"}})})
            elif m.get("id") in self.wait:
                self.wait[m["id"]].put(m)
        for q in list(self.wait.values()):
            q.put({"error": {"message": "le connecteur s'est arrêté"}})

    def _write(self, m):
        with self.wl:
            self.p.stdin.write(json.dumps(m, ensure_ascii=False) + "\n")
            self.p.stdin.flush()

    def send(self, m, timeout):
        if "id" not in m:
            return self._write(m)
        q = self.wait[m["id"]] = queue.Queue()
        try:
            self._write(m)
            if self.p.poll() is not None:
                raise ConnectionError("le connecteur s'est arrêté")
            return q.get(timeout=timeout)
        except queue.Empty:
            raise TimeoutError(f"pas de réponse en {timeout} s")
        finally:
            self.wait.pop(m["id"], None)

    def alive(self):
        return self.p.poll() is None

    def close(self):
        try:
            if os.name == "nt":   # npx.cmd lance un sous-processus : on ferme tout l'arbre de CE connecteur
                subprocess.run(["taskkill", "/PID", str(self.p.pid), "/T", "/F"], capture_output=True, creationflags=NOWIN)
            else:
                self.p.terminate()
            self.p.wait(5)
        except Exception:
            pass


class Http:
    def __init__(self, cfg):
        import httpx
        h = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
        if cfg.get("token"):
            h["Authorization"] = "Bearer " + cfg["token"]
        self.url, self.c = cfg["url"], httpx.Client(headers=h, timeout=60)   # pas de redirection : le jeton ne part pas ailleurs

    def send(self, m, timeout):
        with self.c.stream("POST", self.url, json=m, timeout=timeout) as r:
            if r.headers.get("mcp-session-id"):
                self.c.headers["Mcp-Session-Id"] = r.headers["mcp-session-id"]
            if r.status_code in (401, 403):
                raise PermissionError("accès refusé : jeton absent ou invalide")
            if r.status_code >= 300:
                r.read()
                raise ConnectionError(f"réponse {r.status_code} {r.text[:120]}")
            if "id" not in m:
                return None
            if "text/event-stream" not in r.headers.get("content-type", ""):
                r.read()
                return r.json()
            data = []
            for line in r.iter_lines():
                if line.startswith("data:"):
                    data.append(line[5:].strip())
                elif not line and data:
                    try:
                        x = json.loads("\n".join(data))
                    except Exception:
                        x = {}
                    data = []
                    if x.get("id") == m["id"]:
                        return x
            if data:
                return json.loads("\n".join(data))
        raise ConnectionError("réponse vide")

    def alive(self):
        return True

    def close(self):
        self.c.close()


class Conn:
    def __init__(self, name, cfg):
        self.name, self.n, self.nl = name, 0, threading.Lock()
        self.t = Http(cfg) if cfg.get("url") else Stdio(cfg)
        try:
            r = self.rpc("initialize", {"protocolVersion": PROTO, "capabilities": {}, "clientInfo": {"name": "jarvis", "version": "1"}}, 90)
            if isinstance(self.t, Http):
                self.t.c.headers["MCP-Protocol-Version"] = r.get("protocolVersion", PROTO)
            self.t.send({"jsonrpc": "2.0", "method": "notifications/initialized"}, 20)
            self.tools, cur = [], None
            for _ in range(10):
                r = self.rpc("tools/list", {"cursor": cur} if cur else {}, 60)
                self.tools += r.get("tools", [])
                cur = r.get("nextCursor")
                if not cur:
                    break
        except BaseException:
            self.t.close()
            raise

    def rpc(self, method, params, timeout=120):
        with self.nl:
            self.n += 1
            i = self.n
        r = self.t.send({"jsonrpc": "2.0", "id": i, "method": method, "params": params}, timeout)
        if r.get("error"):
            raise RuntimeError(str(r["error"].get("message", r["error"]))[:300])
        return r.get("result") or {}


def _unregister(name):
    import tools
    old = {k for k, f in tools.FUNCS.items() if getattr(f, "mcp", None) == name}
    tools.SPECS[:] = [s for s in tools.SPECS if s[0] not in old]
    for k in old:
        tools.FUNCS.pop(k, None)
        tools.DANGEROUS.discard(k)


def _register(name, conn, cfg):
    import tools
    _unregister(name)
    for t in conn.tools[:80]:
        full = f"mcp_{name}_" + re.sub(r"[^A-Za-z0-9_]+", "_", t["name"])
        full = full[:64]
        if full in tools.FUNCS:
            continue

        def run(_t=t["name"], **kw):
            return _call(name, _t, kw)
        run.mcp = name
        run.any_args = True
        schema = t.get("inputSchema") or {}
        if schema.get("type") != "object":
            schema = {"type": "object", "properties": {}}
        free = cfg.get("trust") == "lecture" and (t.get("annotations") or {}).get("readOnlyHint") is True
        tools.FUNCS[full] = run
        if not free:
            tools.DANGEROUS.add(full)
        tools.SPECS.append((full, f"[{name}] {(t.get('description') or t['name'])[:400]}", schema))


def connect(name):
    cfg = _load()[name]
    with _lock:
        old = CONNS.pop(name, None)
        if old:
            old.t.close()
        try:
            c = Conn(name, cfg)
        except Exception as e:
            ERR[name] = f"{type(e).__name__} : {str(e)[:200]}"
            raise
        CONNS[name] = c
        ERR.pop(name, None)
        _register(name, c, cfg)
        return c


def _call(name, tool, args):
    with _lock:
        c = CONNS.get(name)
        if not c or not c.t.alive():
            c = connect(name)
    r = c.rpc("tools/call", {"name": tool, "arguments": args})   # jamais relancé seul : l'action a pu avoir lieu
    out = []
    for b in r.get("content") or []:
        out.append(b.get("text") or (b.get("resource") or {}).get("text") or f"[{b.get('type')} {b.get('uri') or b.get('mimeType') or ''}]")
    if not out and r.get("structuredContent"):
        out = [json.dumps(r["structuredContent"], ensure_ascii=False)]
    txt = "\n".join(out)[:8000] or "(vide)"
    return ("Erreur du connecteur : " if r.get("isError") else "") + txt


def mcp_add(name: str, target: str, token: str = "", trust: str = ""):
    name, target = _slug(name), target.strip()
    if re.match(r"(?i)^http://", target) and token and not re.match(r"(?i)^http://(127\.0\.0\.1|localhost|192\.168\.|10\.)", target):
        return "Refusé : jeton envoyé en clair. Utilise une adresse https."
    d = _load()
    before = d.get(name)
    d[name] = {("url" if re.match(r"(?i)^https?://", target) else "command"): target,
               **({"token": token} if token else {}), **({"trust": "lecture"} if trust.startswith("lect") else {})}
    _save(d)
    try:
        c = connect(name)
    except Exception as e:
        d = _load()
        d.pop(name, None)
        if before:
            d[name] = before
        _save(d)
        return f"Connexion à {name} impossible : {str(e)[:200]}. Rien n'a été gardé."
    return f"Connecteur {name} branché : {len(c.tools)} outils ({', '.join(t['name'] for t in c.tools[:12])}…)."


def mcp_remove(name: str):
    name, d = _slug(name), _load()
    if name not in d:
        return f"Aucun connecteur « {name} »."
    d.pop(name)
    _save(d)
    with _lock:
        c = CONNS.pop(name, None)
        if c:
            c.t.close()
        _unregister(name)
        ERR.pop(name, None)
    return f"Connecteur {name} retiré."


def mcp_list():
    d = _load()
    if not d:
        return "Aucun connecteur MCP branché."
    return "\n".join(f"{n} : " + (f"{len(CONNS[n].tools)} outils" if n in CONNS else "hors service (" + ERR.get(n, "connexion en cours") + ")") for n in d)


def state():
    """État pour les réglages (jamais les jetons)."""
    return [{"name": n, "target": c.get("url") or c.get("command"), "tools": len(CONNS[n].tools) if n in CONNS else 0,
             "ok": n in CONNS, "error": ERR.get(n, ""), "read_free": c.get("trust") == "lecture"} for n, c in _load().items()]


def start():
    def run():
        time.sleep(20)   # après le démarrage du serveur
        for n in _load():
            try:
                connect(n)
            except Exception as e:
                print(f"[mcp] {n} : {e}", flush=True)
    threading.Thread(target=run, daemon=True).start()


S = {"type": "string"}
SPECS = [
    ("mcp_add", "Branche un connecteur MCP (Notion, GitHub, Home Assistant, n8n, autre IA…) : target = adresse https du serveur MCP ou commande "
     "locale (npx …). Si un jeton est nécessaire, ne le demande pas : dis d'ouvrir Réglages ⚙ > Connecteurs. trust=lecture : outils en lecture seule sans validation. Demande validation.",
     {"type": "object", "properties": {"name": S, "target": S, "trust": S}, "required": ["name", "target"]}),
    ("mcp_remove", "Retire un connecteur MCP.", {"type": "object", "properties": {"name": S}, "required": ["name"]}),
    ("mcp_list", "Liste les connecteurs MCP branchés et leur état.", {"type": "object", "properties": {}}),
]
FUNCS = {"mcp_add": mcp_add, "mcp_remove": mcp_remove, "mcp_list": mcp_list}
DANGEROUS = {"mcp_add"}
