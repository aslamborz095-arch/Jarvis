"""Cascade de cerveaux en ligne : Jarvis essaie chaque IA dans l'ordre et passe à la suivante
quand une n'a plus de crédit / de quota, puis termine sur le cerveau local."""
import os, json, time, pathlib

BASE = pathlib.Path(__file__).parent
FILE = BASE / "data" / "providers.json"
COOL = {}   # id -> (jusqu'à quand, raison)

# Fournisseurs connus (API compatible OpenAI). "free" = offre gratuite sans carte bancaire.
PRESETS = {}   # rempli par presets.py
try:
    from presets import PRESETS  # noqa
except Exception:
    pass


class ProviderError(Exception):
    def __init__(self, pid, status, msg, retry_after=None):
        super().__init__(f"{pid} {status} : {msg if len(msg) < 420 else msg[:120] + ' … ' + msg[-290:]}")
        self.pid, self.status, self.retry_after = pid, status, retry_after


def delay(header, text):
    """Secondes à attendre d'après l'en-tête Retry-After ou le texte (« try again in 1m4.2s ») ; None si inconnu."""
    try:
        return max(1.0, float(header))
    except (TypeError, ValueError):
        pass
    m = re.search(r"(?:try again|retry) in (?:(\d+)h)?(?:(\d+)m(?!s))?(?:([\d.]+)(ms|s))?", text or "", re.I)
    if not m or not any(m.groups()[:3]):
        return None
    sec = float((m[3] or "0").rstrip(".") or 0) / (1000 if m[4] == "ms" else 1)
    return max(1.0, int(m[1] or 0) * 3600 + int(m[2] or 0) * 60 + sec)


def soon(limit=45):
    """IA en ligne dont la pause de quota finit dans moins de `limit` s : (id, secondes) ; None sinon."""
    now, out = time.time(), []
    for p in load():
        until, why = COOL.get(p["id"], (0, ""))
        if until - now <= limit and (until <= now or why == "quota atteint"):
            out.append((max(0.0, until - now), p["id"]))
    return (min(out)[1], min(out)[0]) if out else None


def load():
    try:
        items = json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        items = []
    # migration : ancienne clé Groq unique
    if os.getenv("GROQ_API_KEY") and not any(p["id"] == "groq" for p in items):
        items.append({"id": "groq", **{k: v for k, v in PRESETS.get("groq", {}).items() if k in ("name", "base", "model")},
                      "key": os.getenv("GROQ_API_KEY")})
        save(items)
    return items


def save(items):
    FILE.parent.mkdir(exist_ok=True)
    FILE.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")


def add(pid, key, model=""):
    p = PRESETS.get(pid)
    if not p:
        raise ValueError("Fournisseur inconnu")
    items = [x for x in load() if x["id"] != pid]
    items.append({"id": pid, "name": p["name"], "base": p["base"], "model": model or p["model"], "key": key.strip()})
    # ordre : du plus puissant au plus modeste
    items.sort(key=lambda x: PRESETS.get(x["id"], {}).get("rank", 50))
    save(items)
    COOL.pop(pid, None)


def remove(pid):
    save([x for x in load() if x["id"] != pid])
    COOL.pop(pid, None)


def available():
    now = time.time()
    return [p for p in load() if COOL.get(p["id"], (0,))[0] < now]


def cool(err):
    """Met un fournisseur en pause selon l'erreur reçue."""
    s = err.status
    if s == 429:
        dur = min(float(err.retry_after or 0) or 600, 6 * 3600)      # quota/minute ou /jour
        why = "quota atteint"
    elif s in (401, 402, 403):
        dur, why = 6 * 3600, "crédit épuisé ou clé refusée"
    elif s in (400, 404, 413, 422):
        dur, why = 120, "requête refusée"
    else:
        dur, why = 60 if err.pid == "gemini" else 300, "indisponible"      # Gemini surchargé revient vite ; 5 min sans lui = 5 min de réponses faibles
    COOL[err.pid] = (time.time() + dur, why)


def state():
    now = time.time()
    out = []
    for p in load():
        until, why = COOL.get(p["id"], (0, ""))
        out.append({"id": p["id"], "name": p["name"], "model": ACTIVE.get(p["id"], p["model"]),
                    "status": "ok" if until < now else f"en pause ({why}, {int((until - now) / 60) + 1} min)"})
    return out


# Modèles de secours chez le même fournisseur : chaque modèle a son propre quota gratuit
ALTS = {"groq": ["qwen/qwen3.8-27b", "openai/gpt-oss-20b"],
        "gemini": ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"],
        "openrouter": ["meta-llama/llama-3.3-70b-instruct:free", "deepseek/deepseek-chat-v3.1:free"]}
# Gemini gratuit : quota par modèle et par jour (20 pour 3.5-flash). Les forts pour les questions difficiles, les légers pour le reste.
# 25/12 : essai réel sur le PC, Helium juste en 2 s (réflexion courte) ; gpt-oss-120b et qwen3.8 se trompaient sur la même question.
GEMINI_FORT = ["gemini-helium", "gemini-4-helium", "gemini-3.5-flash"]
MODEL_COOL = {}   # (fournisseur, modèle) -> jusqu'à quand
import re
SMALL = re.compile(r"toolcall|(?<![\d.])(?:[0-7](?:\.\d+)?)b\b", re.I)   # modèles de moins de 8 milliards : réponses confuses
DISCOVERED = {}   # fournisseur -> (date, [modèles actifs trouvés via /models])
SKIP_MODEL = ("whisper", "tts", "embed", "guard", "vision", "image", "audio", "orpheus", "playai", "compound", "moderation")


ACTIVE = {}       # fournisseur -> dernier modèle qui a vraiment répondu
DEAD = BASE / "data" / "modeles_retires.json"   # modèles disparus, retenus 7 jours : plus réessayés à chaque démarrage


def dead(pid, model=None):
    """Sans modèle : ceux du fournisseur connus comme retirés. Avec : en ajoute un."""
    try:
        d = {k: t for k, t in json.loads(DEAD.read_text(encoding="utf-8")).items() if t > time.time()}
    except (OSError, ValueError, AttributeError):
        d = {}
    if model:
        d[f"{pid}|{model}"] = time.time() + 7 * 86400
        DEAD.parent.mkdir(exist_ok=True)
        DEAD.write_text(json.dumps(d), encoding="utf-8")
    return {k.split("|", 1)[1] for k in d if k.startswith(pid + "|")}


def _power(m):
    """Taille annoncée dans le nom (« 120b ») ; inconnue = moyenne."""
    n = [float(x) for x in re.findall(r"(?<![\d.])(\d+(?:\.\d+)?)b\b", m.lower())]
    return max(n) if n else 60


def discover(p):
    """Modèles texte actifs du fournisseur (GET /models), 1 fois par 24 h : remplace seul les modèles retirés."""
    now = time.time()
    t, ms = DISCOVERED.get(p["id"], (0, []))
    if now - t < 24 * 3600:
        return ms
    ms = []
    try:
        import httpx
        r = httpx.get(p["base"].rstrip("/") + "/models", timeout=15, headers={"Authorization": f"Bearer {p['key']}"})
        data = r.json().get("data", []) if r.status_code == 200 else []
        ids = [m.get("id", "") for m in data if "tools" in (m.get("supported_parameters") or ["tools"])     # sans outils, Jarvis ne peut rien faire
               and (m.get("context_length") or 99999) >= 16000]
        ms = [i for i in ids if i and not any(k in i.lower() for k in SKIP_MODEL)
              and (p["id"] != "openrouter" or i.endswith(":free"))
              and not SMALL.search(i)]
        ms = sorted(ms, key=_power, reverse=True)[:6]
        print(f"[providers] {p['id']} modèles découverts : {', '.join(ms) or 'aucun'}", flush=True)
    except Exception as e:
        print(f"[providers] {p['id']} découverte impossible : {e}", flush=True)
    DISCOVERED[p["id"]] = (now, ms)
    return ms


def _loosen(tools_spec):
    """Copie des outils où chaque paramètre facultatif accepte aussi null."""
    out = json.loads(json.dumps(tools_spec))
    for t in out:
        sch = t.get("function", {}).get("parameters") or {}
        req = set(sch.get("required") or [])
        for k, v in (sch.get("properties") or {}).items():
            if k not in req and isinstance(v.get("type"), str):
                v["type"] = [v["type"], "null"]
    return out


def _slim(tools_spec):
    """Outils allégés (descriptions courtes, sans descriptions de paramètres) pour les modèles à petit quota."""
    out = json.loads(json.dumps(tools_spec))
    for t in out:
        f = t.get("function", t)
        d = f.get("description", "")
        f["description"] = (d.split(". ")[0])[:110]
        sch = f.get("parameters") or {}
        for v in (sch.get("properties") or {}).values():
            v.pop("description", None)
    return out


_HTTP = [None]


def _httpx():
    import httpx
    return httpx


def httpx_t(s):
    import httpx
    return httpx.Timeout(s, connect=10)


def _client():
    """Client réutilisé (connexions gardées ouvertes : moins de processeur et ~100 ms gagnées par appel)."""
    import httpx
    if _HTTP[0] is None:
        _HTTP[0] = httpx.Client(timeout=httpx.Timeout(120, connect=10))
    return _HTTP[0]


def signed(pid, messages):
    """Gemini exige sa « thought_signature » sur les appels d'outils. Appel venu d'une autre IA (relais après une panne) :
    valeur prévue par Google pour s'en passer. Autres fournisseurs : champ retiré, ils le refuseraient."""
    out = []
    for m in messages:
        if m.get("tool_calls"):
            calls = [dict(c) for c in m["tool_calls"]]
            if pid == "gemini":
                if not ((calls[0].get("extra_content") or {}).get("google") or {}).get("thought_signature"):
                    calls[0]["extra_content"] = {"google": {"thought_signature": "skip_thought_signature_validator"}}
            else:
                for c in calls:
                    c.pop("extra_content", None)
            m = {**m, "tool_calls": calls}
        out.append(m)
    return out


PATIENCE = 25       # s sans le moindre signe, quand une autre IA peut répondre


LONG = __import__("threading").local()      # LONG.on : création d'une page entière, on laisse le meilleur modèle réfléchir et écrire


MUETTE = 40         # s : réflexion invisible tolérée quand une autre IA est libre


def patience(p):
    """Délai de silence accepté : court s'il reste une autre IA en ligne, long sinon. En flux, il court entre deux morceaux."""
    now = time.time()
    autre = any(x["id"] != p["id"] and COOL.get(x["id"], (0,))[0] < now for x in load())
    return PATIENCE if autre else 120


def _send(p, model, messages, tools_spec, max_tokens, on_delta=None):
    """Envoie la requête. Avec on_delta : réponse en flux (SSE), le texte part vers on_delta au fur et à mesure.
    Renvoie (statut, texte_erreur, en-têtes, message)."""
    body = {k: v for k, v in {"model": model, "messages": signed(p["id"], messages), "tools": tools_spec,
                              "max_tokens": max_tokens}.items() if v is not None}
    if p["id"] == "gemini" and "helium" in model:
        body["reasoning_effort"] = "low"     # 2 s au lieu de 5 à 30 ; même pour une page entière : « medium » restait muet 110 s (27/12)
    if p["id"] == "gemini" and 600 <= (max_tokens or 0) < 4000:
        body["max_tokens"] = 4000          # sa réflexion compte dans la limite : phrases coupées en plein milieu
    hdr = {"Authorization": f"Bearer {p['key']}", "HTTP-Referer": "http://127.0.0.1:8765", "X-Title": "Jarvis"}
    url = p["base"].rstrip("/") + "/chat/completions"
    if not on_delta:
        r = _client().post(url, timeout=httpx_t(max(45, patience(p))), headers=hdr, json=body)
        if r.status_code != 200:
            return r.status_code, r.text, r.headers, None
        data = r.json()
        if "choices" not in data or not data["choices"]:
            return 502, json.dumps(data)[:200], r.headers, None
        return 200, "", r.headers, data["choices"][0]["message"]
    long_ = getattr(LONG, "on", False)
    court = not long_ and p["id"] == "gemini" and patience(p) == PATIENCE and MODEL_COOL.get(("gemini", model), 0) < time.time()
    muette = 10 if court and model in GEMINI_FORT else 14 if court else 50 if long_ else 18 if p["id"] == "openrouter" else MUETTE        # Gemini surchargé : 100 s perdues le 25/12 ; un autre modèle ou Groq prend le relais
    with _client().stream("POST", url, timeout=httpx_t(14 if court else 100 if long_ else patience(p)), headers=hdr, json={**body, "stream": True}) as r:
        if r.status_code != 200:
            r.read()
            return r.status_code, r.text, r.headers, None
        content, calls, vu, limite = [], {}, time.time(), 100 if long_ else patience(p)
        debut = vu
        for line in r.iter_lines():
            if not content and not calls and time.time() - debut > muette and patience(p) == PATIENCE:      # elle « réfléchit » sans rien écrire (145 s le 25/12)
                raise _httpx().ReadTimeout(f"rien d'écrit en {muette} s")
            if not line.startswith("data:"):      # OpenRouter envoie « : PROCESSING » en boucle : ce n'est pas une réponse (169 s le 25/12)
                if time.time() - vu > limite:
                    raise _httpx().ReadTimeout(f"aucune réponse en {limite} s")
                continue
            vu = time.time()
            line = line[5:].strip()
            if line == "[DONE]":
                break
            try:
                ch = (json.loads(line).get("choices") or [{}])[0]
            except Exception:
                continue
            d = ch.get("delta") or ch.get("message") or {}
            if d.get("content"):
                content.append(d["content"])
                if not calls:   # texte d'un tour avec outils : pas affiché
                    try:
                        on_delta(d["content"])
                    except Exception:
                        pass
            for tc in d.get("tool_calls") or []:
                x = calls.setdefault(tc.get("index", len(calls)), {"id": "", "type": "function", "function": {"name": "", "arguments": ""}})
                x["id"] = tc.get("id") or x["id"]
                if tc.get("extra_content"):          # signature de Gemini : à renvoyer telle quelle, sinon 400 au tour suivant
                    x["extra_content"] = tc["extra_content"]
                f = tc.get("function") or {}
                x["function"]["name"] += f.get("name") or ""
                x["function"]["arguments"] += f.get("arguments") or ""
    msg = {"role": "assistant", "content": "".join(content)}
    if calls:
        msg["tool_calls"] = [calls[k] for k in sorted(calls)]
        for i, c in enumerate(msg["tool_calls"]):
            c["id"] = c["id"] or f"call_{i}"
    if not content and not calls:
        return 502, "flux vide", {}, None
    return 200, "", {}, msg


def _post(p, model, messages, tools_spec, max_tokens, _retry=False, on_delta=None):
    import httpx
    try:
        status, text, headers, msg = _send(p, model, messages, tools_spec, max_tokens, on_delta)
    except httpx.HTTPError as e:
        raise ProviderError(p["id"], 503, str(e))
    if on_delta and status in (400, 422) and "stream" in text.lower():   # fournisseur sans flux : requête classique
        return _post(p, model, messages, tools_spec, max_tokens, _retry)
    if status == 400 and tools_spec and "validation failed" in text.lower() and not _retry:
        # Le modèle a mal rempli un outil (souvent null pour un paramètre facultatif) : 2e essai avec schéma assoupli
        note = {"role": "system", "content": "Pour chaque outil, respecte exactement son schéma ; omets les paramètres facultatifs au lieu de mettre null."}
        i = 1 if messages and messages[0].get("role") == "system" else 0
        return _post(p, model, messages[:i] + [note] + messages[i:], _loosen(tools_spec), max_tokens, True, on_delta)
    if status == 413 and tools_spec and _retry != "slim":
        # requête trop grosse pour le quota du modèle : outils allégés + historique raccourci
        sys_m = [m for m in messages[:1] if m.get("role") == "system"]
        rest = messages[len(sys_m):][-6:]
        while rest and rest[0].get("role") == "tool":
            rest = rest[1:]
        return _post(p, model, sys_m + rest, _slim(tools_spec), max_tokens, "slim", on_delta)
    if status != 200:
        raise ProviderError(p["id"], status, text, delay(headers.get("retry-after"), text))
    return msg


PREMIER_MOT = 11      # s : au-delà, un grand modèle qui n'a rien écrit est abandonné, quoi que fasse la connexion


def _presse(p, m, messages, tools_spec, max_tokens, on_delta):
    """Grand modèle sous chronomètre. 28/12 : 43 s d'attente toutes les 10 min malgré les délais de lecture. Le texte passe par une file : tout est affiché depuis le fil d'origine."""
    import queue, threading
    f, mort = queue.Queue(), [False]

    def go():
        try:
            r = _post(p, m, messages, tools_spec, max_tokens, on_delta=lambda x: mort[0] or f.put(("mot", x)))
            f.put(("fin", r))
        except BaseException as e:
            f.put(("raté", e))
    threading.Thread(target=go, daemon=True).start()
    fin, ecrit = time.time() + PREMIER_MOT, False
    while True:
        try:
            k, x = f.get(timeout=None if ecrit else max(0.01, fin - time.time()))
        except queue.Empty:
            mort[0] = True
            raise ProviderError(p["id"], 503, f"{m} : rien d'écrit en {PREMIER_MOT} s")
        if k == "mot":
            ecrit = True
            if on_delta:
                on_delta(x)
        elif k == "fin":
            return x
        else:
            raise x


def call(p, messages, tools_spec, max_tokens=1200, on_delta=None, fort=False):
    """Appelle le modèle principal ; s'il a atteint son quota (429), essaie les modèles de secours du même fournisseur."""
    now = time.time()
    models = [p["model"]] + [m for m in ALTS.get(p["id"], []) if m != p["model"]]
    if p["id"] == "gemini" and p["model"] in GEMINI_FORT + ALTS["gemini"]:
        models = (GEMINI_FORT if fort else []) + ALTS["gemini"]
    if fort and p["id"] == "groq" and any(x["id"] != "groq" and COOL.get(x["id"], (0,))[0] < now for x in load()):
        models = [m for m in models if m != "openai/gpt-oss-20b"]      # 28/12 : « harnais de frein » contre le vol ; un petit modèle ne donne pas de conseils si une autre IA est libre
    gone = dead(p["id"])
    models, seen404 = [m for m in models if m not in gone], any(m in gone for m in models)
    last, found, i = None, False, 0
    while True:
        if i >= len(models):
            if seen404 and not found:   # un modèle retiré : on lit la liste réelle des modèles actifs
                found = True
                models += [x for x in discover(p) if x not in models and x not in gone]
            if i >= len(models):
                break
        m = models[i]; i += 1
        if MODEL_COOL.get((p["id"], m), 0) > now:
            continue
        try:
            t = time.time()
            presse = p["id"] == "gemini" and m in GEMINI_FORT and not getattr(LONG, "on", False) and i < len(models)
            msg = (_presse(p, m, messages, tools_spec, max_tokens, on_delta) if presse else _post(p, m, messages, tools_spec, max_tokens, on_delta=on_delta))
            if time.time() - t > 8:
                print(f"[providers] {m} : {time.time() - t:.0f} s", flush=True)
            ACTIVE[p["id"]] = m
            return msg
        except ProviderError as e:
            last = e
            if e.status == 429:
                MODEL_COOL[(p["id"], m)] = now + min(float(e.retry_after or 0) or 600, 6 * 3600)
            elif e.status == 502 and "flux vide" in str(e):
                MODEL_COOL[(p["id"], m)] = now + 5     # réponse vide passagère : modèle suivant (avant : toute l'IA en pause 5 min)
            elif e.status == 503 and p["id"] == "gemini" and i < len(models):
                print(f"[providers] {m} abandonné après {time.time() - t:.0f} s", flush=True)
                MODEL_COOL[(p["id"], m)] = now + (900 if m in GEMINI_FORT else 180)     # modèle surchargé ou muet : le suivant, sans perdre Gemini
                if m in GEMINI_FORT:      # un grand modèle muet, les autres le sont presque toujours : 43 s perdues à les essayer tous (28/12)
                    while i < len(models) and models[i] in GEMINI_FORT:
                        i += 1
            elif e.status == 413:
                MODEL_COOL[(p["id"], m)] = now + 600   # trop gros pour ce modèle : le suivant
            elif e.status == 404 or (e.status in (400, 422) and m != p["model"]):
                if e.status == 404:
                    seen404 = True
                    dead(p["id"], m)
                MODEL_COOL[(p["id"], m)] = now + 24 * 3600   # modèle inexistant/retiré ou incompatible → suivant
                print(f"[providers] {p['id']} modèle {m} écarté 24 h ({e.status}) : {str(e)[:200]}", flush=True)
            else:
                raise
    # pause = le premier modèle à redevenir libre (avant : 10 minutes, même quand Groq demandait 4 secondes)
    waits = [MODEL_COOL[k] - time.time() for k in ((p["id"], m) for m in models) if MODEL_COOL.get(k, 0) > 0]
    if waits and min(waits) < 6 * 3600 and (last is None or last.status in (413, 429, 502)):
        raise ProviderError(p["id"], 429, str(last) if last else "tous les modèles de ce fournisseur sont en pause", max(1.0, min(waits)))
    raise last or ProviderError(p["id"], 429, "tous les modèles de ce fournisseur sont en pause")
