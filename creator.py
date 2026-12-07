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


GEMINI_IMAGE_MODELS = ("gemini-3.5-flash-image", "gemini-2.5-flash-image", "gemini-2.0-flash-preview-image-generation")


def _gemini_image(prompt, w, h):
    """Génération d'image par l'API Gemini (renvoie les octets, ou None si indisponible / quota)."""
    import os, base64, httpx, providers
    g = next((p for p in providers.available() if p["id"] == "gemini"), None)
    key = g["key"] if g else os.getenv("GEMINI_API_KEY")
    if not key:
        return None
    ratio = "1:1" if abs(w - h) < 64 else ("16:9" if w / h > 1.6 else "4:3" if w > h else "9:16" if h / w > 1.6 else "3:4")
    for model in ([os.getenv("GEMINI_IMAGE_MODEL")] if os.getenv("GEMINI_IMAGE_MODEL") else []) + list(GEMINI_IMAGE_MODELS):
        try:
            r = httpx.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                           params={"key": key}, timeout=120,
                           json={"contents": [{"parts": [{"text": f"{prompt}. Aspect ratio {ratio}."}]}],
                                 "generationConfig": {"responseModalities": ["IMAGE", "TEXT"]}})
            if r.status_code != 200:
                continue
            for part in r.json().get("candidates", [{}])[0].get("content", {}).get("parts", []):
                data = (part.get("inlineData") or part.get("inline_data") or {}).get("data")
                if data:
                    return base64.b64decode(data)
        except Exception:
            continue
    return None


def generate_image(description: str, format: str = "carre"):
    """format : carre | portrait | paysage | story | banniere."""
    import httpx
    w, h = SIZES.get(_slug(format).lower().replace("-", ""), SIZES["carre"])
    prompt = _llm(PROMPT.format(d=description), 200, True).strip('"').split("\n")[0][:600] or description
    d = ROOT / "Images"
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{_slug(description)[:40]}-{time.strftime('%Y%m%d-%H%M%S')}.jpg"
    img = _gemini_image(prompt, w, h)                  # 1) Gemini (meilleure qualité, clé déjà configurée)
    if img:
        p.write_bytes(img)
        return f"Image créée (Gemini) : {p}\n(lien téléphone : /api/doc/Images/{p.name})\nPrompt utilisé : {prompt}"
    url = (f"https://image.pollinations.ai/prompt/{urllib.parse.quote(prompt)}"   # 2) Flux gratuit
           f"?width={w}&height={h}&model=flux&nologo=true&enhance=true&seed={random.randint(1, 10**6)}")
    last = ""
    for attempt in range(2):
        try:
            import os
            tok = os.getenv("POLLINATIONS_TOKEN")   # jeton gratuit (auth.pollinations.ai) : haute définition, sans filigrane
            r = httpx.get(url, timeout=120, follow_redirects=True, headers={"Authorization": f"Bearer {tok}"} if tok else {})
            if r.status_code == 200 and r.headers.get("content-type", "").startswith("image"):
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
