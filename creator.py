"""Création visuelle (comme Claude) : images générées par IA et pages web complètes.

- generate_image(description, format) : l'IA rapide écrit un prompt détaillé en anglais, puis l'image est générée
  gratuitement (Pollinations, sans clé) et rangée dans Documents\\Jarvis\\Images.
- create_webpage(title, brief) : l'IA puissante écrit une page HTML autonome (design soigné, responsive, sans dépendance),
  rangée dans Documents\\Jarvis\\Sites ; visible aussi depuis le téléphone via /api/doc/<nom>.
"""
import re, time, random, pathlib, urllib.parse
import perso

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
- aucune ressource externe (pas de CDN, pas de police web, pas d'image distante ; icônes en SVG intégré) ;
- pas de faux témoignages, faux avis, ni imitation d'une vraie marque ;
- direction artistique propre au sujet, tenue du début à la fin : palette courte, grande hiérarchie de tailles, compositions variées d'une section à l'autre ;
  pas de dégradé violet, pas de rangées de cartes identiques partout, contrastes lisibles, aucun débordement à 390 px de large.
- niveau agence : section d'accroche (hero) forte avec appel à l'action, au moins 6 sections riches (bénéfices, détails, étapes,
  tarifs ou offre si pertinent, FAQ, contact), cartes, dégradés subtils, ombres douces, animations légères au défilement
  (IntersectionObserver), menu fixe avec ancres, pied de page complet ; textes précis et convaincants, pas de remplissage.
Plan à suivre :
{plan}
Demande : {b}
Réponds uniquement avec le code HTML."""

PLAN = """Prépare le plan d'une page web « {t} ». Demande : {b}
Donne en 15 lignes max : public visé, objectif, ton, palette (3-4 couleurs hex), polices système, liste des sections avec
leur contenu concret (titres, arguments, chiffres réalistes non inventés si inconnus, questions FAQ). Pas de code."""

ENRICH = """Voici une page HTML trop courte ou trop simple. Réécris-la en version complète et plus riche (mêmes règles :
fichier unique, aucune ressource externe, contenu réel en français, responsive, au moins 6 sections, animations légères).
Réponds uniquement avec le code HTML complet.

{html}"""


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


def _titre(p, t):
    """Le vrai titre, accents compris, pour l'interface."""
    try:
        import studio
        studio.APERCUS.mkdir(parents=True, exist_ok=True)
        (studio.APERCUS / f"{p.stem}.titre").write_text(t[:1].upper() + t[1:], encoding="utf-8")
    except OSError:
        pass


ATTENTE = []      # images demandées pendant que le quota gratuit est vide


def _nom(p):
    import studio
    return (studio.carte(p) or {}).get("titre") or p.stem


def _plus_tard(description, format, toutes=600, essais=18):
    """Réessaie toutes les 10 minutes pendant 3 heures, puis prévient."""
    import threading
    if (description, format) in ATTENTE or len(ATTENTE) >= 5:
        return
    ATTENTE.append((description, format))
    if len(ATTENTE) > 1:
        return      # le fil déjà lancé s'en occupe

    def go():
        for _ in range(essais):
            time.sleep(toutes)
            while ATTENTE:
                r = generate_image(*ATTENTE[0])
                if not r.startswith("Image créée"):
                    break
                ATTENTE.pop(0)
                p = pathlib.Path(r.split(" : ", 1)[1].splitlines()[0].strip())
                _dire(f"Votre image est prête : {_nom(p)}.", p)
            if not ATTENTE:
                return
        n = len(ATTENTE)
        ATTENTE.clear()
        _dire(f"Quota d'images toujours vide après 3 heures : {n} image(s) abandonnée(s). Redemandez plus tard.")
    threading.Thread(target=go, daemon=True).start()


def _dire(t, p=None):
    try:
        import studio, wake
        c = studio.carte(p) if p else None
        wake.push("notice", text=t, **({"carte": c} if c else {}))
    except Exception as e:
        print(f"[image] {t} ({type(e).__name__})", flush=True)


def generate_image(description: str, format: str = "carre"):
    """format : carre | portrait | paysage | story | banniere."""
    import httpx
    w, h = SIZES.get(_slug(format).lower().replace("-", ""), SIZES["carre"])
    prompt = _llm(PROMPT.format(d=description), 200, True).strip('"').split("\n")[0][:600] or description
    prompt = re.sub(r"(?i)\b(?:movie |vintage |film )?poster\b", "illustration", prompt) + ", full bleed artwork filling the entire frame, no border, no paper edges" + ("" if re.search(r"(?i)texte|[ée]crit|mot\b|slogan|titre", description) else ", no text")
    d = ROOT / "Images"
    d.mkdir(parents=True, exist_ok=True)
    court = " ".join(description.split())[:60]
    court = court if len(" ".join(description.split())) <= 60 else court.rsplit(" ", 1)[0]      # jamais coupé au milieu d'un mot
    p = d / f"{_slug(court)}-{time.strftime('%Y%m%d-%H%M%S')}.jpg"
    img = _gemini_image(prompt, w, h)                  # 1) Gemini (meilleure qualité, clé déjà configurée)
    if img:
        p.write_bytes(img); _titre(p, court)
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
                p.write_bytes(r.content); _titre(p, court)
                return f"Image créée : {p}\n(lien téléphone : /api/doc/Images/{p.name})\nPrompt utilisé : {prompt}"
            last = f"{r.status_code} {r.text[:120]}"
        except Exception as e:
            last = str(e)
        time.sleep(3)
    if re.search(r"402|429|FREE_LIMIT|rate", last):
        _plus_tard(description, format)
        return "Image en attente : le quota gratuit d'images est atteint. Dis à l'utilisateur, en une phrase, qu'elle sera créée toute seule dès qu'il se libère et qu'il sera prévenu. Ne propose rien d'autre."
    return f"Génération d'image impossible pour l'instant ({last})."


def _html(txt):
    m = re.search(r"(?is)<!doctype html.*</html>", txt or "") or re.search(r"(?is)<html.*</html>", txt or "")
    return m.group(0) if m else ""


VRAI = """
RÈGLE ABSOLUE, avant toute autre : n'invente aucun fait sur l'activité. Ville, tarifs, téléphone, adresse, horaires, délai de réponse, diplômes, nombre de clients, avantage fiscal (crédit d'impôt, service à la personne) :
seulement s'ils figurent dans la demande ou dans les faits connus. Sinon écris un repère entre crochets, par exemple [tarif], [téléphone], [ville], [e-mail]. Pas de nom de marque inventé : [nom de l'activité].
Ne parle ni de son employeur, ni de sa famille, ni de sa vie privée.
Faits connus sur l'utilisateur, à utiliser seulement s'ils servent la page :
{f}"""


CONNU = __import__("threading").local()      # rempli par brain avant chaque création : tout ce que l'utilisateur a vraiment dit


def connu():
    import tools
    return getattr(CONNU, "t", "") + "\n" + "\n".join(x.get("note", "") for x in tools.load_notes())


def sans_contact(txt):
    """Téléphone ou e-mail jamais donné : repère (« 06 00 00 00 00 » et une adresse inventée sur une carte de visite, 28/12)."""
    c = connu(); chiffres = re.sub(r"\D", "", c)
    txt = re.sub(r"(?<![\w.])(?:\+33|\+41|0)[ .\u202f\xa0-]?[1-9](?:[ .\u202f\xa0-]?\d{2}){4}(?!\d)", lambda m: m.group(0) if re.sub(r"\D", "", m.group(0))[-9:] in chiffres else "[téléphone]", txt)
    return re.sub(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", lambda m: m.group(0) if m.group(0).lower() in c.lower() else "[e-mail]", txt)


def _faits(demande=""):
    livre = "|roman" if re.search(r"roman|livre|auteur|[ée]crivain", demande, re.I) else ""      # ses romans n'ont rien à faire sur une page de coach
    import tools
    # phrase par phrase : « agent de sûreté aux urgences » n'a rien à faire sur une page publique (constaté le 26/12)
    n = [p for x in tools.load_notes() for p in re.split(r"(?<=[.!?])\s+", x["note"]) if not re.search(r"agent de s|urgences|h[ôo]pital|infirmier|de nuit|m[èe]re|copine", p, re.I)]
    if not re.search(r"s[ée]curit|s[ûu]ret|ssiap|incendie", demande, re.I):      # diplôme de sécurité incendie : hors sujet ailleurs
        n = [re.sub(r"\s*,?\s*SSIAP(?:\s*\d)?(?:\s*\([^)]*\))?", "", x) for x in n]
    if not re.search(perso.get("projet_a_part", perso.RIEN), demande, re.I):      # un projet à part, sans rapport avec son activité
        n = [x for x in n if not re.search(perso.get("projet_a_part", perso.RIEN), x, re.I)]
    return "\n".join("- " + x for x in n if re.search(r"coach|lutte|dipl[ôo]m|licence|arbitre|vit [àa]" + livre, x, re.I)
                     and (livre or not re.search(r"roman", x, re.I))) or "- (aucun)"


def _sans_prix(html, brief):
    """Un prix absent de la demande est une invention (« 75 € la séance » le 26/12). Même règle pour les coordonnées."""
    html = sans_contact(html)
    ok = {re.sub(r"\D", "", x) for x in re.findall(r"\d[\d  .,]*", brief)}
    return re.sub(r"\d[\d\u202f\xa0 ]*(?:[.,]\d\d?)?(?=\s?(?:€|&euro;|euros?\b))", lambda m: m.group(0) if re.sub(r"\D", "", m.group(0)) in ok else "[tarif] ", html)


def _ville(html, demande):
    """« [ville] » remplacé par la sienne, seulement pour sa propre activité (l'IA reformule la demande : « mon » disparaît souvent)."""
    if not re.search(r"\b(mon|ma|mes)\b|coach|lutte|" + (perso.PRENOM or perso.RIEN), demande, re.I):
        return html
    html = re.sub(r"\s*\[[^\]<>]{2,30} / [^\]<>]{2,30}\]", "", html)      # « LYON [France / Suisse] » : hésitation de l'IA, pas un repère
    from proactive import _v
    v = _v[2].strip() if len(_v) == 3 and _v[2].strip() else perso.VILLE or "[ville]"
    return re.sub(r"\[(?:votre |ma )?ville\]", lambda m: v, html, flags=re.I)


def create_webpage(title: str, brief: str):
    """Plan (IA rapide) → page (IA puissante) → enrichissement si elle est trop maigre → ouverte, testée, regardée et corrigée (studio.py)."""
    from studio import _complet, _nouveau, finition
    demande = brief
    brief += VRAI.format(f=_faits(demande))
    plan = _llm(PLAN.format(t=title, b=brief), 900, True) or "(libre)"
    html = _complet(PAGE.format(t=title, b=brief, plan=plan[:2500]), 14000)
    if not html:
        return "Page impossible : l'IA n'a pas rendu de HTML (quota ?). Réessaie dans un moment."
    if len(html) < 9000 or html.lower().count("<section") < 5:
        better = _complet(ENRICH.format(html=html[:20000]) + VRAI.format(f=_faits(demande)), 14000)
        if len(better) > len(html):
            html = better
    html = re.sub(r'(?is)<(script|link)[^>]+(src|href)="https?://[^"]+"[^>]*>(\s*</script>)?', "", html)   # aucune ressource externe
    html = _sans_prix(html, demande)
    html = _ville(html, demande)
    p = _nouveau(ROOT / "Sites", title)
    html, bilan = finition(html, title, p.stem)
    html = _ville(_sans_prix(html, demande), demande)      # la correction peut réinventer des coordonnées
    vides = sorted({x.lower() for x in re.findall(r"\[([A-Za-zÀ-ÿ' -]{3,40})\]", re.sub(r"(?is)<(script|style).*?</\1>", "", html))})[:8]
    p.write_text(html, encoding="utf-8")
    return f"Page créée : {p} ({len(html) // 1024} Ko)\n(lien téléphone : /api/doc/Sites/{p.name}) — déjà affichée à l'écran de l'utilisateur. {bilan}" + (f"\nÀ compléter : {', '.join(vides)}." if vides else "")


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
