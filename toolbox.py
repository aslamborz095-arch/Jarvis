"""Choix des outils envoyés à l'IA : peu, mais les bons (requêtes légères = rapides, moins de quota, cerveau local utilisable).

1. noyau toujours présent ; 2. groupes cités dans la demande (mots-clés de brain.GROUPS, en début de mot) ;
3. recherche dans les descriptions de tous les outils (y compris compétences apprises et connecteurs MCP).
« plus_d_outils(besoin) » fait la même recherche à la demande de l'IA au lieu d'envoyer les 150 outils d'un coup.
"""
import json, math, re, unicodedata

ALWAYS = {"news_headlines", "weather_forecast", "open_target", "web_search", "fetch_url", "remember", "recall", "system_status", "delegate"}
LOCAL_CORE = {"open_target", "remember", "recall", "web_search"}
MAX_CLOUD, MAX_LOCAL = 32, 14
STOP = set("les des une dans pour avec sur par que qui quoi est sont mon mes ton tes son ses moi toi lui nous vous tout tous toute "
           "fait faire fais peux peut veux veut plus moins bien comme cette ces aux pas ne me te se il elle on jarvis monsieur stp "
           "utilisateur donne dis quel quelle quels quelles comment ex defaut selon sans puis ou et de du la le un en".split())


def plain(s):
    s = (s or "").replace("€", " euros ").replace("œ", "oe").replace("’", "'")
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


def _stems(s):
    """Racines grossières (6 lettres) : « imprimer » et « imprimante » se rejoignent."""
    return [w[:6] for w in re.findall(r"[a-z0-9]+", plain(s).replace("_", " ")) if len(w) > 2 and w not in STOP]


_IDX = {"key": None}


def _index(specs):
    key = (len(specs), hash(tuple((n, len(d)) for n, d, _ in specs)))
    if _IDX["key"] != key:
        docs = {n: (set(_stems(n)), set(_stems(d))) for n, d, _ in specs}
        df = {}
        for a, b in docs.values():
            for w in a | b:
                df[w] = df.get(w, 0) + 1
        _IDX.update(key=key, docs=docs, idf={w: math.log(1 + len(docs) / c) for w, c in df.items()})
    return _IDX


def search(query, specs, n=12, floor=2.5):
    """Noms des outils les plus proches du besoin, meilleurs d'abord."""
    ix, q = _index(specs), set(_stems(query))
    out = []
    for name, (a, b) in ix["docs"].items():
        s = sum(ix["idf"].get(w, 0) * (1.5 if w in a else 1.0) for w in q & (a | b))
        if s >= floor:
            out.append((s, name))
    return [name for _, name in sorted(out, key=lambda x: (-x[0], x[1]))[:n]]


_RX = {}


def _hit(keywords, text):
    """Mot-clé trouvé en DÉBUT de mot (« range » ne se déclenche plus sur « orange ») ; espace final = mot entier."""
    if keywords not in _RX:
        parts = []
        for k in keywords:
            k = plain(k)
            if k.strip():
                parts.append(re.escape(k.strip()) + (r"(?![a-z0-9])" if k.endswith(" ") or len(k.strip()) <= 3 else ""))
        _RX[keywords] = re.compile(r"(?<![a-z0-9])(?:" + "|".join(parts) + ")")
    return bool(_RX[keywords].search(text))


def _clean(m):
    """Demande seule, sans les blocs [date], [Leçons…], [Déjà fait…] ajoutés par Jarvis."""
    return re.sub(r"^(\s*\[[^\]]*\]\s*)+", "", m)


TEXTE = re.compile(r"(?:(?:donne|propose|trouve|fais)(?:-moi| moi)? (?:une|la) recette|recette d|corrige|reformule|traduis|raconte(?:-moi| moi)? (?:une|un) |ameliore (?:cette|ma|ce)|synonymes?|conjugue)\b")
RARES = {"performance_report", "selftest_run", "team_task"}      # hors groupe : seulement si la demande en parle


def select(messages, specs, groups, extra=(), local=False):
    users = [m["content"] for m in messages if m.get("role") == "user" and isinstance(m.get("content"), str)]
    last = _clean(users[-1]) if users else ""
    recent = plain(" ".join(_clean(u) for u in users[-3:]))[-1500:]
    if not local and not extra and TEXTE.match(plain(last).strip()) and not re.search(r"fichier|document|mail|sms|message|telephone|pdf", plain(last)):
        return []             # simple travail de texte : aucun outil à lire, quota gratuit économisé
    names = [s[0] for s in specs]
    wanted = [f for kw, f in groups.values() if _hit(kw, recent)]
    now = [f for kw, f in groups.values() if _hit(kw, plain(last))]
    grouped = {n for n in names if any(f(n) for _, f in groups.values())}
    found = search(last, specs, 5 if local else 8)
    # ordre de priorité : réclamés par l'IA, noyau, proches de la demande, groupes de la demande, groupes récents, hors groupe
    order = list(extra) + [n for n in names if n in (LOCAL_CORE if local else ALWAYS)] + found
    order += [n for n in names if any(f(n) for f in now)] + [n for n in names if any(f(n) for f in wanted)]
    if not local:
        order += [n for n in names if n not in grouped and n not in RARES and not n.startswith("mcp_")]
    keep, limit = [], (MAX_LOCAL if local else MAX_CLOUD) + len(extra)
    for n in order:
        if n not in keep:
            keep.append(n)
        if len(keep) >= limit:
            break
    if local:   # noyau toujours en tête et dans le même ordre : Ollama réutilise ce qu'il a déjà lu (28 s → 5 s sur le PC), outils ajoutés à la fin
        rang = {n: i for i, n in enumerate(sorted(LOCAL_CORE) + [n for n in keep if n not in extra] + list(extra))}
        core = {n: i for i, n in enumerate(sorted(LOCAL_CORE))}
        return sorted((s for s in specs if s[0] in keep), key=lambda s: core.get(s[0], rang[s[0]]))
    keep = set(keep)
    return [s for s in specs if s[0] in keep]


TALK = re.compile(r"(?:bonjour|bonsoir|salut|coucou|merci|ca va|comment (?:ca va|vas[- ]tu|tu vas)|(?:raconte|dis|fais)(?:[- ]moi)? une (?:autre )?(?:blague|histoire|devinette))\b")
ASK = re.compile(r"(?:qu'est[- ]ce qu|c'est quoi|quel(?:le)?s? (?:est|sont|etait)|qui (?:est|etait|a)\b|pourquoi|explique|definis|combien (?:font|y a|de)|comment (?:dit|ecrit|fonctionne|marche))")
SELF = re.compile(r"\b(?:mon|ma|mes|mien|moi|je|j'\w+|notre|nos|tu|ton|tes|aujourd'hui|demain|hier|heure|maintenant|pc|ordinateur|telephone|ecran|fichier|meteo|temps qu\w+|prix|cours d\w+|actu\w*|dernier\w*|en ce moment)\b")


def no_tools(text, groups, offline):
    """Petit modèle local : bavardage (toujours) ou question de culture générale (hors ligne) → aucun outil à lire, une seule passe."""
    t = plain(_clean(text)).strip()
    if any(_hit(kw, t) for g, (kw, _) in groups.items() if g not in ("recherche", "emploi")):   # ces deux-là exigent internet
        return False
    return bool(TALK.match(t)) and len(t.split()) <= 8 or bool(offline and ASK.match(t) and not SELF.search(t.replace("explique-moi", "").replace("explique moi", "")))


def slim(specs):
    """Descriptions courtes, sans descriptions de paramètres (cerveau local à petit contexte)."""
    out = []
    for n, d, p in specs:
        p = json.loads(json.dumps(p))
        for v in (p.get("properties") or {}).values():
            if isinstance(v, dict):
                v.pop("description", None)
        out.append((n, d.split(". ")[0][:140], p))
    return out


def more(besoin, specs, st):
    """Outil « plus_d_outils » : ajoute à la demande en cours les outils proches du besoin."""
    known = {s[0] for s in specs}
    asked = [w for w in re.findall(r"\w+", besoin or "") if w in known]   # l'IA peut citer un nom exact
    found = asked + [n for n in search(besoin or "", specs, 12, 1.5) if n not in asked]
    if not found:
        return ("Précise ton besoin (ex. « envoyer un mail », « volume du PC »), ou redemande avec un nom exact. Outils existants : "
                + ", ".join(sorted(known)))
    extra = st.setdefault("extra", [])
    extra += [n for n in found if n not in extra]
    del extra[:-24]
    d = {n: x for n, x, _ in specs}
    return "Outils ajoutés, utilise-les maintenant :\n" + "\n".join(f"{n} : {d[n][:90]}" for n in found)
