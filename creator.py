"""Création visuelle (comme Claude) : images générées par IA et pages web complètes.

- generate_image(description, format) : l'IA rapide écrit un prompt détaillé en anglais, puis l'image est générée
  gratuitement (Pollinations, sans clé) et rangée dans Documents\\Jarvis\\Images.
- create_webpage(title, brief) : l'IA puissante écrit une page HTML autonome (design soigné, responsive, sans dépendance),
  rangée dans Documents\\Jarvis\\Sites ; visible aussi depuis le téléphone via /api/doc/<nom>.
"""
import re, time, random, pathlib, urllib.parse

ROOT = pathlib.Path.home() / "Documents" / "Jarvis"
SIZES = {"carre": (1024, 1024), "portrait": (832, 1216), "paysage": (1216, 832), "story": (768, 1344), "banniere": (1536, 640)}

PROMPT = """Write ONE detailed English prompt for an AI image generator from this French request.
Include subject, style, lighting, colors, composition, mood, quality keywords. No text in the image unless asked.
Never depict a real identifiable person, a copyrighted character, a logo or a brand. Max 70 words. Reply with the prompt only.
Request: {d}"""

PAGE = """Tu es un excellent designer web. Écris une page web COMPLÈTE en un seul fichier HTML :
- <!DOCTYPE html>, <meta charset="utf-8">, viewport, titre « {t} » ;
- CSS intégré soigné et moderne (typographie système, palette cohérente, espacements généreux, responsive mobile, mode sombre si pertinent) ;
- contenu réel et utile en français (pas de lorem ipsum), sections claires ; JavaScript intégré seulement si utile ;
- aucune ressource externe (pas de CDN, pas de police web, pas d'image distante ; icônes en emoji ou SVG intégré) ;
- pas de faux témoignages, faux avis, ni imitation d'une vraie marque.
Demande : {b}
Réponds uniquement avec le code HTML."""


def _slug(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-")[:50] or "jarvis"


def _llm(p, tokens, fast):
    import evolve
    return (evolve._llm(p, tokens, fast=fast) or "").strip()


def generate_image(description: str, format: str = "carre"):
    """format : carre | portrait | paysage | story | banniere."""
    import httpx
    w, h = SIZES.get(_slug(format).lower().replace("-", ""), SIZES["carre"])
    prompt = _llm(PROMPT.format(d=description), 200, True).strip('"').split("\n")[0][:600] or description
    url = (f"https://image.pollinations.ai/prompt/{urllib.parse.quote(prompt)}"
           f"?width={w}&height={h}&nologo=true&enhance=false&seed={random.randint(1, 10**6)}")
    last = ""
    for attempt in range(2):
        try:
            r = httpx.get(url, timeout=120, follow_redirects=True)
            if r.status_code == 200 and r.headers.get("content-type", "").startswith("image"):
                d = ROOT / "Images"
                d.mkdir(parents=True, exist_ok=True)
                p = d / f"{_slug(description)[:40]}-{time.strftime('%Y%m%d-%H%M%S')}.jpg"
                p.write_bytes(r.content)
                return f"Image créée : {p}\n(lien téléphone : /api/doc/Images/{p.name})\nPrompt utilisé : {prompt}"
            last = f"{r.status_code} {r.text[:120]}"
        except Exception as e:
            last = str(e)
        time.sleep(3)
    return f"Génération d'image impossible pour l'instant ({last})."


def create_webpage(title: str, brief: str):
    html = _llm(PAGE.format(t=title, b=brief), 7000, False)
    m = re.search(r"(?is)<!doctype html.*</html>", html) or re.search(r"(?is)<html.*</html>", html)
    if not m:
        return "Page impossible : l'IA n'a pas rendu de HTML (quota ?). Réessaie dans un moment."
    html = m.group(0)
    html = re.sub(r'(?is)<(script|link)[^>]+(src|href)="https?://[^"]+"[^>]*>(\s*</script>)?', "", html)   # aucune ressource externe
    d = ROOT / "Sites"
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{_slug(title)}.html"
    if p.exists():
        p = d / f"{_slug(title)}-{time.strftime('%H%M%S')}.html"
    p.write_text(html, encoding="utf-8")
    return f"Page créée : {p} ({len(html) // 1024} Ko)\n(lien téléphone : /api/doc/Sites/{p.name}) — ouvre-la avec open_target si l'utilisateur veut la voir."


S = {"type": "string"}
SPECS = [
    ("generate_image", "Génère une image par IA (illustration, visuel, logo-concept, fond d'écran, miniature, affiche…) rangée dans Documents\\Jarvis\\Images. "
     "format = carre | portrait | paysage | story | banniere. Pas de vraie personne identifiable, ni personnage ou marque protégés.",
     {"type": "object", "properties": {"description": S, "format": S}, "required": ["description"]}),
    ("create_webpage", "Crée une page web complète et soignée (site vitrine, page de présentation, CV en ligne, mini-outil, page d'événement…) "
     "en un fichier HTML dans Documents\\Jarvis\\Sites.",
     {"type": "object", "properties": {"title": S, "brief": S}, "required": ["title", "brief"]}),
]
FUNCS = {"generate_image": generate_image, "create_webpage": create_webpage}
DANGEROUS = set()
