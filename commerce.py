"""Vente et réseaux sociaux : annonces et contenus prêts à publier.

listing_generate : annonce optimisée pour Etsy (titre ≤ 140 caractères, 13 tags ≤ 20 caractères), Vinted, leboncoin, Shopify,
  Amazon KDP, eBay — titre, description, mots-clés, prix conseillé ; à partir d'une description ou d'une photo.
social_pack : pack de publications pour Instagram / TikTok / Facebook / LinkedIn sur un thème : N posts avec accroche, texte,
  hashtags, idée de visuel, et images générées (facultatif). Rangé dans Documents\\Jarvis\\Réseaux\\<thème>.
"""
import json, pathlib, re, time

ROOT = pathlib.Path.home() / "Documents" / "Jarvis"
RULES = {
    "etsy": "titre ≤ 140 caractères, mots-clés recherchés en premier ; exactement 13 tags de 20 caractères maximum chacun ; description structurée "
            "(accroche, ce que l'acheteur reçoit, format/dimensions, utilisation, mentions légales produit numérique si PDF) ; en français ET en anglais",
    "vinted": "titre court (marque, type, taille, couleur, état) ; description honnête : état, défauts, mesures, envoi rapide ; 5 hashtags",
    "leboncoin": "titre ≤ 50 caractères clair ; description : état, caractéristiques, raison de la vente, remise en main propre / envoi ; pas d'emoji excessif",
    "shopify": "titre produit, description persuasive en paragraphes courts + liste des bénéfices, méta-titre ≤ 60 caractères, méta-description ≤ 155",
    "kdp": "titre + sous-titre, description Amazon (accroche, contenu, pour qui), 7 mots-clés backend, 2 catégories BISAC suggérées",
    "ebay": "titre ≤ 80 caractères, caractéristiques en liste, état, description",
}


def _llm(p, tokens=2000, fast=False):
    import evolve
    return (evolve._llm(p, tokens, fast=fast) or "").strip()


def etsy_tags(out):
    """Étiquettes Etsy trouvées dans l'annonce → (valides ≤ 20 caractères sans doublon, 13 au plus ; trop longues)."""
    m = re.search(r"^\W*TAGS\W*?:\s*(.+)$", out, re.M)
    tags = [re.sub(r"^[\s#*\-\d.]+|[\s*.]+$", "", t) for t in re.split(r"[,;|]", m.group(1))] if m else []
    tags = list(dict.fromkeys(t for t in tags if t))
    return [t for t in tags if len(t) <= 20][:13], [t for t in tags if len(t) > 20]


def listing_generate(product: str, platform: str = "etsy", price_hint: str = "", photo: str = ""):
    plat = platform.lower().strip()
    rules = RULES.get(plat, RULES["shopify"])
    seen = ""
    if photo:
        try:
            import vision, pathlib as pl
            seen = vision.ask(pl.Path(photo).read_bytes(), "Décris précisément ce produit pour une annonce de vente : type, matière, couleur, "
                                                             "marque visible, état, défauts, dimensions estimées.")[0]
        except Exception:
            seen = ""
    out = _llm(f"Rédige une annonce de vente pour {plat}. Produit : {product}\n" + (f"Ce que montre la photo : {seen}\n" if seen else "") +
               (f"Indication de prix : {price_hint}\n" if price_hint else "") +
               f"Règles {plat} : {rules}.\nAjoute un prix conseillé réaliste (fourchette) et 3 conseils pour vendre plus vite. "
               "N'invente AUCUN fait : ni motif de vente, ni état, ni entretien, ni option, ni boîte de vitesses. Ce qui manque s'écrit entre crochets, par exemple [kilométrage]. "
               "Texte simple : pas de #, pas de **, pas de lignes de séparation. Titres suivis de deux-points. Ordre : titre, description prête à coller, prix conseillé, conseils. "
               "Aucune fausse promesse, aucun faux avis, aucune marque protégée qui n'est pas le vrai produit." +
               ("\nTermine par UNE ligne exactement sous cette forme : TAGS: tag1, tag2, … (16 propositions, 20 caractères maximum chacune, espaces compris)"
                if plat == "etsy" else ""), 2500)
    if not out:
        return "Annonce impossible (IA indisponible)."
    out = re.sub(r"(?m)^\s*(?:\*{3,}|-{3,})\s*$\n?|^#+\s*", "", out).replace("**", "")
    if plat == "etsy":   # contrôle des contraintes Etsy
        good, bad = etsy_tags(out)
        out = re.sub(r"^\W*TAGS\W*?:.*$", "", out, flags=re.M).rstrip()
        out += f"\n\nTAGS vérifiés ({len(good)}/13, ≤ 20 caractères) : " + (", ".join(good) or "aucun")
        if len(good) < 13:
            out += f"\n⚠ Il manque {13 - len(good)} tag(s)." + (f" Trop longs, à raccourcir : {', '.join(bad)}" if bad else "")
    d = ROOT / "Annonces"
    d.mkdir(parents=True, exist_ok=True)
    import creator
    f = d / f"{plat}-{creator._slug(product)[:40]}-{time.strftime('%H%M%S')}.txt"
    f.write_text(out, encoding="utf-8")
    return f"{out}\n\n(enregistrée dans « Fichiers de Jarvis », dossier Annonces : {f.name})"


def social_pack(theme: str, count: int = 5, network: str = "instagram", images: bool = True, brand: str = ""):
    n = max(1, min(int(count or 5), 10))
    raw = _llm(f"Crée {n} publications {network} sur le thème : {theme}." + (f" Marque / compte : {brand}." if brand else "") +
               " Pour chacune : accroche (1re ligne qui arrête le défilement), texte (≤ 120 mots, ton direct), appel à l'action, 8-12 hashtags "
               "pertinents (mix gros/moyens/niche), meilleure heure de publication, et une description d'image (sans texte, sans personne réelle). "
               'Réponds UNIQUEMENT en JSON : {"posts": [{"accroche": "", "texte": "", "cta": "", "hashtags": "", "heure": "", "image": ""}]}', 4000)
    try:
        posts = json.loads(re.search(r"\{.*\}", raw, re.S).group(0))["posts"][:n]
    except Exception:
        return "Pack impossible (IA indisponible ou réponse illisible)."
    import creator
    d = ROOT / "Réseaux" / f"{creator._slug(theme)[:40]}-{time.strftime('%Y%m%d-%H%M')}"
    d.mkdir(parents=True, exist_ok=True)
    fmt = "story" if network.lower() in ("tiktok", "reels", "story") else "portrait" if network.lower() == "instagram" else "carre"
    lines = []
    for i, p in enumerate(posts, 1):
        img = ""
        if images and p.get("image"):
            r = creator.generate_image(p["image"], fmt)
            m = re.search(r"Image créée[^:]*: (.+?)\n", r + "\n")
            if m and pathlib.Path(m.group(1).strip()).exists():
                src = pathlib.Path(m.group(1).strip())
                img = d / f"post{i}{src.suffix}"
                img.write_bytes(src.read_bytes())
        lines.append(f"=== Post {i} ({p.get('heure', '')}) ===\n{p.get('accroche', '')}\n\n{p.get('texte', '')}\n\n{p.get('cta', '')}\n\n"
                     f"{p.get('hashtags', '')}\nVisuel : {img.name if img else p.get('image', '')}\n")
    (d / "publications.txt").write_text("\n".join(lines), encoding="utf-8")
    return f"Pack de {len(posts)} publication(s) {network} prêt : {d}\n\n" + lines[0][:700] + ("\n…" if len(lines) > 1 else "")


S = {"type": "string"}
SPECS = [
    ("listing_generate", "Rédige une annonce de vente optimisée : platform = etsy (13 tags) | vinted | leboncoin | shopify | kdp | ebay ; "
     "photo = chemin d'une photo du produit (facultatif) ; prix conseillé inclus.",
     {"type": "object", "properties": {"product": S, "platform": S, "price_hint": S, "photo": S}, "required": ["product"]}),
    ("social_pack", "Crée un pack de publications pour les réseaux (instagram, tiktok, facebook, linkedin) : accroches, textes, hashtags, heures, "
     "et images générées. count 1-10.",
     {"type": "object", "properties": {"theme": S, "count": {"type": "integer"}, "network": S, "images": {"type": "boolean"}, "brand": S},
      "required": ["theme"]}),
]
FUNCS = {"listing_generate": listing_generate, "social_pack": social_pack}
DANGEROUS = set()
