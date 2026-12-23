"""Surveillance de pages web : baisse de prix, retour en stock, nouveau contenu, mot qui apparaît.

watch_add : surveille une URL (AliExpress, Amazon, leboncoin, site d'un club, page d'annonces…) toutes les N heures.
  mode = prix (alerte si le prix baisse, ou passe sous `target`) | change (le texte de la page change) | mot (un mot apparaît, ex. « en stock »).
Alerte : voix sur le PC + notification téléphone + écran. data/watchers.json.
"""
import hashlib, json, pathlib, re, threading, time

FILE = pathlib.Path(__file__).parent / "data" / "watchers.json"
PRICE = re.compile(r"(\d{1,5}(?:[ .\u202f]\d{3})*(?:[,.]\d{1,2})?)\s?(?:€|EUR)", re.I)
_lock = threading.Lock()


def _load():
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def _save(w):
    FILE.parent.mkdir(exist_ok=True)
    FILE.write_text(json.dumps(w, ensure_ascii=False, indent=1), encoding="utf-8")


def _page(url):
    import httpx
    html = httpx.get(url, timeout=25, follow_redirects=True, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36",
        "Accept-Language": "fr-FR,fr;q=0.9"}).text
    meta = " ".join(re.findall(r'(?:price|prix)[^>]{0,80}?content="([\d.,]+)"', html, re.I)[:3])   # prix en métadonnées
    text = re.sub(r"(?s)<(script|style)[^>]*>.*?</\1>", " ", html)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text), meta


def _num(s):
    if re.fullmatch(r"\d{1,3}(\.\d{3})+", s):   # « 1.299 » = mille deux cent quatre-vingt-dix-neuf
        return float(s.replace(".", ""))
    return float(s.replace("\u202f", "").replace(" ", "").replace(".", "").replace(",", ".")) if "," in s else float(s.replace(" ", "").replace("\u202f", ""))


def _price(text, meta):
    vals = []
    for m in meta.split():
        try:
            vals.append(float(m.replace(",", ".")))
        except ValueError:
            pass
    if not vals:
        for p in PRICE.findall(text[:60000])[:8]:
            try:
                vals.append(_num(p))
            except ValueError:
                pass
    vals = [v for v in vals if v > 0.2]
    return vals[0] if vals else None


def _alert(txt):
    try:
        import wake, phone
        wake.push("notice", text=txt)
        threading.Thread(target=wake.speak, args=(txt,), daemon=True).start()
        phone.notify_async(txt, "Surveillance")
    except Exception:
        pass


def check_one(w):
    text, meta = _page(w["url"])
    w["checked"] = time.strftime("%d/%m %H:%M")
    if w["mode"] == "prix":
        p = _price(text, meta)
        if p is None:
            return None
        old = w.get("last")
        w["last"] = p
        w.setdefault("history", []).append([time.strftime("%d/%m"), p])
        w["history"] = w["history"][-30:]
        tgt = w.get("target")
        if old and p < old - 0.009 and (not tgt or p <= tgt):
            return f"Monsieur, le prix de {w['name']} a baissé : {p:.2f} € au lieu de {old:.2f} €."
        if tgt and p <= tgt and (old is None or old > tgt):
            return f"Monsieur, {w['name']} est passé sous votre prix cible : {p:.2f} €."
        return None
    if w["mode"] == "mot":
        hit = w["word"].lower() in text.lower()
        was = w.get("last")
        w["last"] = hit
        return f"Monsieur, « {w['word']} » apparaît maintenant sur la page {w['name']}." if hit and was is False else None
    h = hashlib.sha1(text[:200000].encode()).hexdigest()
    old, w["last"] = w.get("last"), h
    return f"Monsieur, la page {w['name']} a changé." if old and old != h else None


def watch_add(url: str, name: str = "", mode: str = "prix", target: float = 0, word: str = "", hours: float = 6):
    if not url.startswith("http"):
        return "Donne l'adresse complète (https://…)."
    m = {"price": "prix", "changement": "change", "stock": "mot"}.get(mode.lower(), mode.lower())
    if m not in ("prix", "change", "mot"):
        m = "prix"
    w = {"url": url, "name": name or re.sub(r"^https?://(www\.)?", "", url)[:40], "mode": m, "hours": max(1, float(hours or 6)),
         "target": float(target) if target else None, "word": word or ("en stock" if m == "mot" else ""), "next": 0}
    try:
        check_one(w)
    except Exception as e:
        return f"Page illisible pour l'instant ({type(e).__name__}) : surveillance non ajoutée."
    now = f", prix actuel {w['last']:.2f} €" if m == "prix" and w.get("last") else (", prix non détecté (je surveillerai les changements)" if m == "prix" else "")
    if m == "prix" and not w.get("last"):
        w["mode"], w["last"] = "change", None
        check_one(w)
    with _lock:
        ws = _load()
        ws.append(w)
        _save(ws)
    return f"Surveillance ajoutée : {w['name']} ({m}, toutes les {w['hours']:.0f} h{now})."


def watch_list():
    ws = _load()
    return "\n".join(f"{i + 1}. {w['name']} — {w['mode']}" + (f", {w['last']:.2f} €" if w["mode"] == "prix" and w.get("last") else "")
                     + (f", cible {w['target']} €" if w.get("target") else "") + f" (vu {w.get('checked', '?')})" for i, w in enumerate(ws)) \
        or "Aucune surveillance."


def watch_remove(which: str):
    with _lock:
        ws = _load()
        keep = [w for i, w in enumerate(ws) if not (which.strip() == str(i + 1) or which.lower() in w["name"].lower() or which in w["url"])]
        _save(keep)
    return f"{len(ws) - len(keep)} surveillance(s) supprimée(s)."


def start():
    def loop():
        time.sleep(90)
        while True:
            try:
                with _lock:
                    ws = _load()
                due = [w for w in ws if time.time() >= w.get("next", 0)]
                for w in due:
                    try:
                        msg = check_one(w)
                        if msg:
                            _alert(msg)
                    except Exception:
                        pass
                    w["next"] = time.time() + w["hours"] * 3600
                if due:
                    with _lock:
                        cur = {x["url"] + x["mode"]: x for x in due}
                        _save([cur.get(x["url"] + x["mode"], x) for x in _load()])
            except Exception:
                pass
            time.sleep(300)
    threading.Thread(target=loop, daemon=True).start()


S = {"type": "string"}
SPECS = [
    ("watch_add", "Surveille une page web et prévient : mode=prix (baisse de prix, target = prix cible), mode=mot (un mot apparaît, ex. « en stock »), "
     "mode=change (la page change). hours = fréquence (défaut 6).",
     {"type": "object", "properties": {"url": S, "name": S, "mode": S, "target": {"type": "number"}, "word": S, "hours": {"type": "number"}},
      "required": ["url"]}),
    ("watch_list", "Liste les pages surveillées (prix actuels).", {"type": "object", "properties": {}}),
    ("watch_remove", "Arrête une surveillance (numéro ou nom).", {"type": "object", "properties": {"which": S}, "required": ["which"]}),
]
FUNCS = {"watch_add": watch_add, "watch_list": watch_list, "watch_remove": watch_remove}
DANGEROUS = set()
