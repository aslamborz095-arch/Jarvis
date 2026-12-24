"""Titres de l'actualité, sans IA ni clé (flux RSS publics). Une source en panne → la suivante."""
import html, re, xml.etree.ElementTree as ET

FEEDS = (("franceinfo", "https://www.francetvinfo.fr/titres.rss"), ("Le Monde", "https://www.lemonde.fr/rss/une.xml"),
         ("Google Actualités", "https://news.google.com/rss?hl=fr&gl=FR&ceid=FR:fr"))


def _titles(url, n):
    import httpx
    r = httpx.get(url, timeout=8, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0 (Jarvis, lecteur RSS personnel)"})
    r.raise_for_status()
    if len(r.content) > 5_000_000 or b"<!ENTITY" in r.content[:4000]:
        raise ValueError("flux refusé")
    out = []
    for it in ET.fromstring(r.content).iter("item"):
        t = re.sub(r"\s+", " ", html.unescape(it.findtext("title") or "")).strip()
        if t and t not in out:
            out.append(t)
        if len(out) >= n:
            break
    return out


def news_headlines(sujet: str = "", nombre: int = 5):
    """Titres du jour (sujet vide) ou sur un sujet précis."""
    import urllib.parse
    n = max(1, min(int(nombre or 5), 10))
    s = (sujet or "").strip()
    feeds = (("Google Actualités", "https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": s, "hl": "fr", "gl": "FR", "ceid": "FR:fr"})),) if s else FEEDS
    for nom, url in feeds:
        try:
            t = _titles(url, n)
        except Exception as e:
            print(f"[actu] {nom} : {type(e).__name__}", flush=True)
            continue
        if t:
            return f"L'actualité{' sur ' + s if s else ''}, selon {nom} :\n" + "\n".join(f"{i}. {x}" for i, x in enumerate(t, 1))
    return "Je n'ai pas pu lire l'actualité, monsieur."


SPECS = [("news_headlines", "Titres de l'actualité du jour en France, ou sur un sujet (sujet). À utiliser au lieu d'une recherche web pour « les infos ».",
          {"type": "object", "properties": {"sujet": {"type": "string"}, "nombre": {"type": "integer"}}, "required": []})]
FUNCS = {"news_headlines": news_headlines}
