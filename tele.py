"""Programme télé de la TNT (xmltvfr.fr, public, sans clé). Un seul téléchargement par jour, gardé dans data/tele.json."""
import datetime, gzip, json, pathlib, re, threading

URL = "https://xmltvfr.fr/xmltv/xmltv_tnt.xml.gz"
FILE = pathlib.Path(__file__).parent / "data" / "tele.json"
_lock = threading.Lock()
NOMS = {"TF1.fr": "TF1", "France2.fr": "France 2", "France3.fr": "France 3", "CanalPlus.fr": "Canal+", "France5.fr": "France 5", "M6.fr": "M6", "Arte.fr": "Arte", "W9.fr": "W9", "TMC.fr": "TMC",
        "NT1.fr": "TFX", "France4.fr": "France 4", "Gulli.fr": "Gulli", "T18.fr": "T18", "NOVO19.fr": "Novo19", "TF1SeriesFilms.fr": "TF1 Séries Films", "LEquipe21.fr": "L'Équipe", "6ter.fr": "6ter",
        "Numero23.fr": "RMC Story", "RMCDecouverte.fr": "RMC Découverte", "Cherie25.fr": "Chérie 25", "CStar.fr": "CStar", "LaChaineParlementaire.fr": "LCP", "ParisPremiere.fr": "Paris Première"}
GRANDES = 12


def _lire(xml):
    """[[chaîne, début, fin, titre, genre]] ; heures en AAAAMMJJHHMM, heure de Paris."""
    import xml.etree.ElementTree as ET
    out = []
    for p in ET.fromstring(xml).iter("programme"):
        c = p.get("channel")
        if c in NOMS:
            out.append([c, p.get("start", "")[:12], p.get("stop", "")[:12], " ".join((p.findtext("title") or "").split()), " ".join((p.findtext("category") or "").split())])
    return out


def _telecharge():
    import httpx
    r = httpx.get(URL, timeout=40, follow_redirects=True, headers={"User-Agent": "Jarvis-assistant-personnel/1.0"})
    r.raise_for_status()
    return gzip.decompress(r.content) if r.content[:2] == b"\x1f\x8b" else r.content


def programmes():
    with _lock:
        j = datetime.date.today().isoformat()
        try:
            d = json.loads(FILE.read_text(encoding="utf-8"))
        except Exception:
            d = {}
        if d.get("jour") != j:
            d = {"jour": j, "p": _lire(_telecharge())}
            FILE.parent.mkdir(exist_ok=True)
            FILE.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        return d["p"]


def _chaine(nom):
    from toolbox import plain
    s = lambda x: re.sub(r"[^a-z0-9+]", "", plain(x))
    n = s(nom)
    return next((k for k, v in NOMS.items() if s(v) == n or (n in ("canal", "canalplus") and k == "CanalPlus.fr")), None)


def tv_programme(quand: str = "ce soir", chaine: str = "", now=None):
    from toolbox import plain
    now = now or datetime.datetime.now()
    q = plain(quand or "ce soir")
    c = _chaine(chaine) if chaine else None
    if chaine and not c:
        return f"Je n'ai pas le programme de {chaine}, seulement celui des chaînes de la TNT, monsieur."
    try:
        ps = programmes()
    except Exception as e:
        return f"Programme télé indisponible ({type(e).__name__}). Voir https://www.programme-tv.net"
    direct = bool(re.search(r"moment|maintenant|direct", q))
    jour = now + datetime.timedelta(days=1 if "demain" in q else 0)
    f = "%Y%m%d%H%M"
    h = lambda s: f"{s[8:10]} h {s[10:12]}"
    if c and not direct:
        a, b = jour.replace(hour=20, minute=30).strftime(f), jour.replace(hour=23, minute=59).strftime(f)
        ls = [f"- {h(x[1])} : {x[3]}" + (f" ({x[4].lower()})" if x[4] else "") for x in ps if x[0] == c and a <= x[1] <= b]
        return f"{NOMS[c]}, {'demain soir' if 'demain' in q else 'ce soir'} :\n" + "\n".join(ls) if ls else f"Aucun programme trouvé pour {NOMS[c]}."
    t = now.strftime(f) if direct else jour.replace(hour=21, minute=30).strftime(f)      # 21 h 30 : le programme principal a commencé partout
    ls = []
    for k in ([c] if c else list(NOMS)[:GRANDES]):
        x = next((x for x in ps if x[0] == k and x[1] <= t < x[2]), None)
        if x:
            ls.append(f"- {NOMS[k]}, {h(x[1])} : {x[3]}" + (f" ({x[4].lower()})" if x[4] else ""))
    if not ls:
        return "Programme télé indisponible pour ce moment, monsieur. Voir https://www.programme-tv.net"
    return ("En ce moment à la télé :\n" if direct else f"À la télé {'demain soir' if 'demain' in q else 'ce soir'} :\n") + "\n".join(ls)


S = {"type": "string"}
SPECS = [("tv_programme", "Programme télé de la TNT : ce soir, demain soir ou en ce moment ; chaine facultative.", {"type": "object", "properties": {"quand": S, "chaine": S}})]
FUNCS = {"tv_programme": tv_programme}
DANGEROUS = set()
