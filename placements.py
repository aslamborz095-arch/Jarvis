"""Placements : suivi du bitcoin (BTC), de NVIDIA (NVDA) et de TotalEnergies (TTE.PA) en euros, sans clé d'API.

- Sources gratuites avec repli : BTC = CoinGecko → Gemini (btceur) → Binance ; actions = Yahoo Finance (chart) → stooq.com (CSV).
  Les cours en USD sont convertis en € (frankfurter.app). Délais courts, cache 10 min, jamais d'exception : en cas d'échec, dernier cours connu.
- Variation du jour, variation sur 7 jours ; positions (quantité + prix d'achat, facultatifs) → valeur et plus/moins-value.
- Alertes : seuil au-dessus / en dessous d'un prix, ou mouvement du jour de ±X % (par défaut ±5 % sur chaque placement).
  Une seule annonce vocale par alerte et par jour. Vérification toutes les 10 min. État dans data/placements.json.
"""
import re, json, time, pathlib, datetime, threading, unicodedata

BASE = pathlib.Path(__file__).parent
FILE = BASE / "data" / "placements.json"
EVERY = 10 * 60
TTL = 10 * 60
TIMEOUT = 8
DEFAULT_PCT = 5.0
_lock = threading.Lock()
_cache = {}   # clé -> (heure, cotation)

ASSETS = {
    "btc": {"name": "Bitcoin", "unit": "bitcoin", "symbol": "BTC", "stooq": None, "aliases": ("bitcoin", "btc", "bitcoins", "bit coin")},
    "nvda": {"name": "NVIDIA", "unit": "action NVIDIA", "symbol": "NVDA", "stooq": "nvda.us", "aliases": ("nvidia", "nvda", "envidia")},
    "tte": {"name": "TotalEnergies", "unit": "action TotalEnergies", "symbol": "TTE.PA", "stooq": "tte.fr",
            "aliases": ("totalenergies", "total energies", "total energie", "total energies", "total", "tte", "tte.pa")},
}
UA = {"User-Agent": "Mozilla/5.0 (compatible; Jarvis/1.0)"}


# ───────────────────────── utilitaires ─────────────────────────
def _norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9. ]+", " ", s).strip()


def resolve(name):
    """« bitcoin », « NVIDIA », « total energies »… → clé d'actif ('btc', 'nvda', 'tte') ou None."""
    n = _norm(name)
    if n in ASSETS:
        return n
    for k, a in ASSETS.items():
        if n in a["aliases"] or any(re.search(rf"\b{re.escape(al)}\b", n) for al in a["aliases"]):
            return k
    return None


def fmt(v, dec=None):
    if v is None:
        return "?"
    if dec is None:
        dec = 0 if abs(v) >= 1000 else 2
    return f"{v:,.{dec}f}".replace(",", " ").replace(".", ",") + " €"


def pct(v):
    return "?" if v is None else (("+" if v > 0 else "") + f"{v:.1f}".replace(".", ",") + " %")


def _read():
    try:
        d = json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        d = {}
    d.setdefault("holdings", {})
    d.setdefault("alerts", [])
    d.setdefault("fired", {})
    d.setdefault("last", {})
    return d


def _write(d):
    try:
        FILE.parent.mkdir(exist_ok=True)
        FILE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:
        pass


def _get(url, params=None):
    import httpx
    r = httpx.get(url, params=params, headers=UA, timeout=TIMEOUT, follow_redirects=True)
    r.raise_for_status()
    return r


def _json(url, params=None):
    return _get(url, params).json()


def _change(now, ref):
    return round((now - ref) / ref * 100, 2) if now is not None and ref else None


# ───────────────────────── change USD → EUR ─────────────────────────
def usd_eur():
    """Taux USD→EUR (cache 10 min). None si indisponible."""
    c = _cache.get("fx")
    if c and time.time() - c[0] < TTL:
        return c[1]
    rate = None
    for url, params, pick in (
        ("https://api.frankfurter.app/latest", {"from": "USD", "to": "EUR"}, lambda j: j["rates"]["EUR"]),
        ("https://api.frankfurter.dev/v1/latest", {"base": "USD", "symbols": "EUR"}, lambda j: j["rates"]["EUR"]),
    ):
        try:
            rate = float(pick(_json(url, params)))
            if rate > 0:
                break
        except Exception:
            rate = None
    if rate:
        _cache["fx"] = (time.time(), rate)
        return rate
    return c[1] if c else None


# ───────────────────────── analyse des réponses (pures, testables) ─────────────────────────
def from_series(series, price=None, rate=1.0):
    """series : liste [(timestamp_epoch, clôture)] croissante, en devise d'origine. → cotation en €.
    Jour = cours actuel vs clôture précédente ; 7 jours = vs clôture la plus récente d'il y a ≥ 7 jours."""
    series = [(t, c) for t, c in series if c]
    if not series:
        return None
    last_t, last_c = series[-1]
    price = price if price else last_c
    today = datetime.datetime.fromtimestamp(last_t).date() == datetime.date.today()
    # le dernier point est celui du jour (en cours) s'il date d'aujourd'hui ; sinon c'est la clôture de la veille
    prev = series[-2][1] if today and len(series) > 1 else last_c
    ref_t = last_t - 7 * 86400 + 3600
    older = [c for t, c in series if t <= ref_t]
    week_ref = older[-1] if older else series[0][1]
    return {"price": round(price * rate, 2), "day": _change(price, prev), "week": _change(price, week_ref), "ts": time.time()}


def parse_yahoo(j):
    """Réponse du endpoint chart de Yahoo → (série, prix, devise)."""
    res = j["chart"]["result"][0]
    meta = res["meta"]
    ts = res.get("timestamp") or []
    closes = res["indicators"]["quote"][0].get("close") or []
    series = [(t, c) for t, c in zip(ts, closes) if c]
    return series, meta.get("regularMarketPrice"), (meta.get("currency") or "EUR").upper()


def parse_stooq(csv_text):
    """CSV stooq (Date,Open,High,Low,Close,Volume) → série [(epoch, clôture)]."""
    out = []
    for line in csv_text.strip().splitlines()[1:]:
        p = line.split(",")
        if len(p) < 5:
            continue
        try:
            t = datetime.datetime.strptime(p[0], "%Y-%m-%d").replace(hour=12).timestamp()
            out.append((t, float(p[4])))
        except ValueError:
            continue
    return out


# ───────────────────────── sources ─────────────────────────
def _btc_coingecko():
    j = _json("https://api.coingecko.com/api/v3/simple/price", {"ids": "bitcoin", "vs_currencies": "eur", "include_24hr_change": "true"})["bitcoin"]
    price = float(j["eur"])
    day = j.get("eur_24h_change")
    week = None
    try:
        pr = _json("https://api.coingecko.com/api/v3/coins/bitcoin/market_chart", {"vs_currency": "eur", "days": "7"})["prices"]
        week = _change(price, pr[0][1])
    except Exception:
        pass
    return {"price": round(price, 2), "day": round(day, 2) if day is not None else None, "week": week, "ts": time.time()}


def _btc_gemini():
    j = _json("https://api.gemini.com/v2/ticker/btceur")
    price = float(j["close"])
    ch = j.get("changes") or []
    day = _change(price, float(ch[-1])) if ch else _change(price, float(j["open"]))   # changes = prix horaires sur 24 h (récent → ancien)
    week = None
    try:
        c = _json("https://api.gemini.com/v2/candles/btceur/1day")   # [temps ms, open, high, low, close, vol], récent d'abord
        week = _change(price, float(c[min(7, len(c) - 1)][4])) if c else None
    except Exception:
        pass
    return {"price": round(price, 2), "day": day, "week": week, "ts": time.time()}


def _btc_binance():
    j = _json("https://api.binance.com/api/v3/ticker/24hr", {"symbol": "BTCEUR"})
    price = float(j["lastPrice"])
    week = None
    try:
        k = _json("https://api.binance.com/api/v3/klines", {"symbol": "BTCEUR", "interval": "1d", "limit": 8})
        week = _change(price, float(k[0][4]))
    except Exception:
        pass
    return {"price": round(price, 2), "day": round(float(j["priceChangePercent"]), 2), "week": week, "ts": time.time()}


def _stock_yahoo(symbol):
    j = _json(f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}", {"range": "1mo", "interval": "1d"})
    series, price, ccy = parse_yahoo(j)
    rate = 1.0
    if ccy != "EUR":
        rate = usd_eur() if ccy == "USD" else None
        if not rate:
            raise ValueError("conversion indisponible")
    q = from_series(series, price, rate)
    if not q:
        raise ValueError("pas de données")
    return q


def _stock_stooq(sym):
    csv = _get("https://stooq.com/q/d/l/", {"s": sym, "i": "d"}).text
    series = parse_stooq(csv)[-40:]
    rate = 1.0
    if sym.endswith(".us"):
        rate = usd_eur()
        if not rate:
            raise ValueError("conversion indisponible")
    q = from_series(series, None, rate)
    if not q:
        raise ValueError("pas de données")
    return q


def _fetch(key):
    a = ASSETS[key]
    chain = [_btc_coingecko, _btc_gemini, _btc_binance] if key == "btc" else [
        lambda: _stock_yahoo(a["symbol"]), lambda: _stock_stooq(a["stooq"])]
    for f in chain:
        try:
            q = f()
            if q and q.get("price"):
                return q
        except Exception:
            continue
    return None


def quote(key, force=False):
    """Cotation d'un actif {price, day, week, ts, stale?} ; cache 10 min ; repli sur le dernier cours connu ; None si rien."""
    c = _cache.get(key)
    if c and not force and time.time() - c[0] < TTL:
        return c[1]
    q = None
    try:
        q = _fetch(key)
    except Exception:
        q = None
    if q:
        _cache[key] = (time.time(), q)
        try:
            with _lock:
                st = _read()
                st["last"][key] = q
                _write(st)
        except Exception:
            pass
        return q
    old = (c[1] if c else None) or _read()["last"].get(key)
    if old:
        old = dict(old)
        old["stale"] = True
        return old
    return None


def quotes(force=False):
    out = {}
    for k in ASSETS:
        try:
            out[k] = quote(k, force)
        except Exception:
            out[k] = None
    return out


# ───────────────────────── positions ─────────────────────────
def position(key, q, holdings):
    """→ {qty, buy, value, cost, gain, gain_pct} ou None si aucune position."""
    h = holdings.get(key)
    if not h or not h.get("qty"):
        return None
    qty, buy = float(h["qty"]), h.get("buy")
    value = round(qty * q["price"], 2) if q else None
    cost = round(qty * float(buy), 2) if buy else None
    gain = round(value - cost, 2) if value is not None and cost is not None else None
    return {"qty": qty, "buy": buy, "value": value, "cost": cost, "gain": gain,
            "gain_pct": round(gain / cost * 100, 2) if gain is not None and cost else None}


def _num(x):
    return f"{x:g}".replace(".", ",")


# ───────────────────────── alertes ─────────────────────────
def effective_alerts(alerts):
    """Alertes utilisateur + alerte par défaut ±5 % pour chaque actif qui n'a pas d'alerte en % personnalisée."""
    out = list(alerts)
    for k in ASSETS:
        if not any(a["asset"] == k and a["kind"] == "pct" for a in alerts):
            out.append({"id": f"defaut-{k}", "asset": k, "kind": "pct", "value": DEFAULT_PCT, "default": True})
    return out


def triggered(alerts, qs, fired, today):
    """Alertes déclenchées aujourd'hui et pas encore annoncées → liste de (alerte, texte)."""
    res = []
    for a in effective_alerts(alerts):
        q = qs.get(a["asset"])
        if not q or q.get("stale") or fired.get(a["id"]) == today:
            continue
        name, p, v = ASSETS[a["asset"]]["name"], q["price"], a["value"]
        if a["kind"] == "above" and p >= v:
            res.append((a, f"Alerte : {name} est passé au-dessus de {fmt(v)}, il est à {fmt(p)}, monsieur."))
        elif a["kind"] == "below" and p <= v:
            res.append((a, f"Alerte : {name} est passé sous {fmt(v)}, il est à {fmt(p)}, monsieur."))
        elif a["kind"] == "pct" and q.get("day") is not None and abs(q["day"]) >= v:
            sens = "monte" if q["day"] > 0 else "baisse"
            res.append((a, f"Alerte : {name} {sens} de {str(round(abs(q['day']), 1)).replace('.', ',')} % aujourd'hui, à {fmt(p)}, monsieur."))
    return res


def _announce(txt):
    try:
        import wake
        wake.push("placements", text=txt)
        threading.Thread(target=wake.speak, args=(txt,), daemon=True).start()
    except Exception:
        pass


def check(announce=True):
    """Relit les cours, déclenche (une fois par jour) les alertes. Renvoie les textes d'alerte."""
    qs = quotes()
    today = datetime.date.today().isoformat()
    with _lock:
        st = _read()
        st["fired"] = {k: v for k, v in st["fired"].items() if v == today}
        hits = triggered(st["alerts"], qs, st["fired"], today)
        for a, _ in hits:
            st["fired"][a["id"]] = today
        _write(st)
    if announce:
        for _, txt in hits:
            _announce(txt)
    return [t for _, t in hits]


# ───────────────────────── état, résumé, /tableau ─────────────────────────
def listing():
    """Données pour /tableau."""
    st = _read()
    qs = {k: _cache[k][1] if k in _cache else st["last"].get(k) for k in ASSETS}   # sans réseau : la page reste instantanée
    rows, tot_v, tot_c = [], 0.0, 0.0
    for k, a in ASSETS.items():
        q = qs.get(k)
        pos = position(k, q, st["holdings"])
        if pos and pos["value"] is not None:
            tot_v += pos["value"]
            tot_c += pos["cost"] or 0
        rows.append({"key": k, "name": a["name"], "symbol": a["symbol"], "price": q and q["price"], "day": q and q["day"],
                     "week": q and q["week"], "stale": bool(q and q.get("stale")), "position": pos})
    al = [{"asset": ASSETS[a["asset"]]["name"], "kind": a["kind"], "value": a["value"], "default": bool(a.get("default"))}
          for a in effective_alerts(st["alerts"])]
    return {"actifs": rows, "alertes": al, "valeur": round(tot_v, 2), "gain": round(tot_v - tot_c, 2) if tot_c else None,
            "active": any(r["price"] for r in rows)}


def describe_alert(a):
    n = ASSETS[a["asset"]]["name"]
    if a["kind"] == "above":
        return f"{n} au-dessus de {fmt(a['value'])}"
    if a["kind"] == "below":
        return f"{n} sous {fmt(a['value'])}"
    return f"{n} à ±{_num(a['value'])} % sur la journée"


def summary(refresh=True):
    """Phrase(s) parlée(s) : cours, variations, positions."""
    qs = quotes(force=False) if refresh else {k: _cache[k][1] if k in _cache else _read()["last"].get(k) for k in ASSETS}
    st = _read()
    parts, val, cost, stale = [], 0.0, 0.0, False
    for k, a in ASSETS.items():
        q = qs.get(k)
        if not q:
            parts.append(f"{a['name']} : cours indisponible")
            continue
        stale = stale or bool(q.get("stale"))
        s = f"{a['name']} {fmt(q['price'])}, {pct(q['day'])} aujourd'hui"
        if q.get("week") is not None:
            s += f", {pct(q['week'])} sur 7 jours"
        pos = position(k, q, st["holdings"])
        if pos and pos["value"] is not None:
            s += f". Vous en détenez {_num(pos['qty'])}, soit {fmt(pos['value'])}"
            val += pos["value"]
            if pos["gain"] is not None:
                s += f", {'plus' if pos['gain'] >= 0 else 'moins'}-value de {fmt(abs(pos['gain']))} ({pct(pos['gain_pct'])})"
                cost += pos["cost"]
        parts.append(s)
    if not any(qs.values()):
        return "Je n'arrive pas à joindre les cours en ce moment, monsieur."
    txt = ". ".join(parts) + "."
    if val and sum(1 for k in ASSETS if position(k, qs.get(k), st["holdings"])) > 1:
        txt += f" Total de vos placements : {fmt(val)}" + (f", soit {'+' if val >= cost else '-'}{fmt(abs(val - cost))} par rapport à vos achats." if cost else ".")
    if stale:
        txt += " Certains cours datent un peu, les sources ne répondent pas."
    return txt


# ───────────────────────── outils ─────────────────────────
def placements_status(refresh: bool = True):
    """Outil : cours + variations + positions + alertes actives."""
    txt = summary(refresh)
    al = [describe_alert(a) for a in _read()["alerts"]]
    return txt + (" Alertes : " + " ; ".join(al) + "." if al else " Alerte par défaut : ±5 % sur la journée.")


def placements_alert(asset: str, kind: str = "pct", value: float = DEFAULT_PCT):
    """Outil : crée/remplace une alerte. kind = below (sous), above (au-dessus) ou pct (mouvement du jour ±X %)."""
    k = resolve(asset)
    if not k:
        return "Je ne suis que le bitcoin, NVIDIA et TotalEnergies, monsieur."
    kind = {"sous": "below", "dessous": "below", "baisse": "below", "au-dessus": "above", "dessus": "above", "monte": "above",
            "%": "pct", "pourcent": "pct", "variation": "pct"}.get(str(kind).lower(), str(kind).lower())
    if kind not in ("above", "below", "pct"):
        return "Type d'alerte inconnu : sous, au-dessus ou pourcentage."
    try:
        v = float(str(value).replace(",", ".").replace(" ", ""))
    except ValueError:
        return "Je n'ai pas compris le seuil, monsieur."
    if v <= 0:
        return "Le seuil doit être positif, monsieur."
    with _lock:
        st = _read()
        # une alerte en % par actif ; pour les seuils, une seule par sens (above / below)
        st["alerts"] = [a for a in st["alerts"] if not (a["asset"] == k and a["kind"] == kind)]
        a = {"id": f"{k}-{kind}-{int(time.time())}", "asset": k, "kind": kind, "value": v}
        st["alerts"].append(a)
        st["fired"].pop(a["id"], None)
        _write(st)
    return f"C'est noté, monsieur : alerte vocale si {describe_alert(a)}."


def placements_alert_remove(asset: str = ""):
    """Outil : supprime les alertes d'un actif (ou toutes si asset vide) ; l'alerte par défaut ±5 % reste."""
    k = resolve(asset) if asset else None
    if asset and not k:
        return "Je ne suis que le bitcoin, NVIDIA et TotalEnergies, monsieur."
    with _lock:
        st = _read()
        n = len(st["alerts"])
        st["alerts"] = [a for a in st["alerts"] if k and a["asset"] != k]
        _write(st)
    n -= len(st["alerts"])
    return f"{n} alerte{'s' if n > 1 else ''} supprimée{'s' if n > 1 else ''}, monsieur." if n else "Aucune alerte à supprimer, monsieur."


def placements_holding(asset: str, quantity: float, buy_price: float = 0):
    """Outil : enregistre une position (quantité, prix d'achat unitaire en € facultatif). quantity=0 la supprime."""
    k = resolve(asset)
    if not k:
        return "Je ne suis que le bitcoin, NVIDIA et TotalEnergies, monsieur."
    try:
        q = float(str(quantity).replace(",", ".").replace(" ", ""))
        b = float(str(buy_price or 0).replace(",", ".").replace(" ", ""))
    except ValueError:
        return "Je n'ai pas compris la quantité ou le prix, monsieur."
    with _lock:
        st = _read()
        if q <= 0:
            st["holdings"].pop(k, None)
            _write(st)
            return f"Position {ASSETS[k]['name']} supprimée, monsieur."
        st["holdings"][k] = {"qty": q, "buy": b or None}
        _write(st)
    s = f"Noté, monsieur : {_num(q)} {ASSETS[k]['unit']}" + (f" achetés à {fmt(b)}" if b else "") + "."
    qt = quote(k)
    pos = position(k, qt, {k: {"qty": q, "buy": b or None}}) if qt else None
    if pos and pos["value"] is not None:
        s += f" Valeur actuelle {fmt(pos['value'])}"
        if pos["gain"] is not None:
            s += f", {'plus' if pos['gain'] >= 0 else 'moins'}-value de {fmt(abs(pos['gain']))}"
        s += "."
    return s


def enabled():
    return True


def start():
    def loop():
        time.sleep(120)
        while True:
            try:
                check()
            except Exception:
                pass
            time.sleep(EVERY)
    threading.Thread(target=loop, daemon=True).start()


SPECS = [
    ("placements_status", "Placements : cours en € du bitcoin, de NVIDIA et de TotalEnergies, variation du jour et sur 7 jours, valeur et plus/moins-value des positions, alertes actives : « où en sont mes placements ? », « combien vaut le bitcoin ? ». refresh=true actualise les cours.",
     {"type": "object", "properties": {"refresh": {"type": "boolean"}}, "required": []}),
    ("placements_alert", "Crée une alerte vocale sur un placement : « alerte si le bitcoin passe sous 80000 » (asset=bitcoin, kind=below, value=80000), « préviens-moi si NVIDIA dépasse 150 » (kind=above), « alerte si Total bouge de 3 % » (kind=pct, value=3). Une annonce par alerte et par jour.",
     {"type": "object", "properties": {"asset": {"type": "string", "description": "bitcoin, nvidia ou totalenergies"}, "kind": {"type": "string", "enum": ["below", "above", "pct"]}, "value": {"type": "number"}}, "required": ["asset", "kind", "value"]}),
    ("placements_alert_remove", "Supprime les alertes de placements d'un actif (ou toutes si asset est vide).",
     {"type": "object", "properties": {"asset": {"type": "string"}}, "required": []}),
    ("placements_holding", "Enregistre une position : « j'ai 3 actions NVIDIA achetées à 120 euros » (asset=nvidia, quantity=3, buy_price=120), « j'ai 0,05 bitcoin ». quantity=0 supprime la position.",
     {"type": "object", "properties": {"asset": {"type": "string"}, "quantity": {"type": "number"}, "buy_price": {"type": "number", "description": "prix d'achat unitaire en euros, facultatif"}}, "required": ["asset", "quantity"]}),
]
FUNCS = {"placements_status": placements_status, "placements_alert": placements_alert,
         "placements_alert_remove": placements_alert_remove, "placements_holding": placements_holding}
DANGEROUS = set()


if __name__ == "__main__":   # auto-test hors ligne : python placements.py
    import tempfile
    FILE = pathlib.Path(tempfile.mkdtemp()) / "placements.json"
    assert resolve("le Bitcoin") == "btc" and resolve("NVIDIA") == "nvda" and resolve("Total Energies") == "tte" and resolve("tesla") is None
    assert fmt(85432.1) == "85 432 €" and fmt(120.5) == "120,50 €" and pct(1.234) == "+1,2 %" and pct(-3) == "-3,0 %"
    now = time.time()
    day = 86400
    ser = [(now - (10 - i) * day, 100 + i) for i in range(11)]   # 100 … 110, dernier point = aujourd'hui
    q = from_series(ser, 110, 0.9)
    assert q["price"] == 99.0 and q["day"] == round(1 / 109 * 100, 2) and q["week"] == round(7 / 103 * 100, 2), q
    yj = {"chart": {"result": [{"meta": {"regularMarketPrice": 110, "currency": "USD"}, "timestamp": [int(t) for t, _ in ser],
                                "indicators": {"quote": [{"close": [c for _, c in ser]}]}}]}}
    s, p, c = parse_yahoo(yj)
    assert len(s) == 11 and p == 110 and c == "USD"
    sq = parse_stooq("Date,Open,High,Low,Close,Volume\n2026-12-16,1,2,0,50.5,10\n2026-12-17,1,2,0,51,10\n")
    assert [c for _, c in sq] == [50.5, 51.0]
    placements_holding("nvidia", 3, 120)
    st = _read()
    assert st["holdings"]["nvda"] == {"qty": 3.0, "buy": 120.0}
    pos = position("nvda", {"price": 150}, st["holdings"])
    assert (pos["value"], pos["cost"], pos["gain"], pos["gain_pct"]) == (450.0, 360.0, 90.0, 25.0), pos
    assert "sous" in placements_alert("bitcoin", "below", 80000) and "au-dessus" in placements_alert("nvda", "above", 150)
    assert "positif" in placements_alert("bitcoin", "below", -1) and "bitcoin, NVIDIA" in placements_alert("tesla", "below", 5)
    st = _read()
    today = "2026-12-19"
    qs = {"btc": {"price": 79000, "day": -2.0}, "nvda": {"price": 151, "day": 6.2}, "tte": {"price": 60, "day": 1.0}}
    hits = triggered(st["alerts"], qs, {}, today)
    assert sorted(a["asset"] + ":" + a["kind"] for a, _ in hits) == ["btc:below", "nvda:above", "nvda:pct"], hits
    assert all("monsieur" in t for _, t in hits)
    fired = {a["id"]: today for a, _ in hits}
    assert triggered(st["alerts"], qs, fired, today) == []                      # une seule annonce par jour
    assert triggered(st["alerts"], {"btc": {"price": 1, "day": 50, "stale": True}}, {}, today) == []   # cours périmé : pas d'alerte
    assert "alerte" in placements_alert("tte", "pct", 3).lower()
    assert "supprimée" in placements_alert_remove("bitcoin")
    print(placements_alert_remove(""))
    assert placements_holding("nvidia", 0).startswith("Position")
    print("placements : auto-test OK")
