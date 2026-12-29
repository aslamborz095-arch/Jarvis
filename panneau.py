"""Panneaux à imprimer, lisibles de loin : consignes, information, affiche de vente avec prix. Mise en page calculée : le texte remplit la feuille.
L'affiche dessinée par l'IA laissait un tiers de la page vide et des règles illisibles à deux mètres (29/12)."""
import html, re, time

COULEURS = {"consignes": ("#0b4a8f", "#fff"), "interdiction": ("#b3171d", "#fff"), "information": ("#0f5b4c", "#fff"), "vente": ("#ffd60a", "#111")}


def _taille(texte, largeur, maxi, mini):
    """Corps (en centièmes de largeur) pour que le mot le plus long et la phrase tiennent."""
    mot = max((len(x) for x in texte.split()), default=1)
    return max(mini, min(maxi, largeur / (mot * .62), (largeur * largeur * .30 / max(1, len(texte))) ** .5))


def page(genre, titre, lignes, prix="", tel="", bas="", languettes=False):
    e, (fond, encre) = html.escape, COULEURS[genre]
    marque = lambda x: re.sub(r"(\[[^\]]{2,40}\])", r"<mark>\1</mark>", e(x))
    n, L = max(1, len(lignes)), 100
    long = max((len(x) for x in lignes), default=1)
    if genre == "vente":
        prixmarque = marque(prix)
        corps = f"""<header><small>À vendre</small><h1 style="font-size:{_taille(titre, 88, 13, 6):.1f}vw">{e(titre)}</h1></header>
<main class=v><div class=prix style="font-size:{min(23, 88 / (max(4, len(prix)) * .56)):.1f}vw">{prixmarque}</div>
<ul style="font-size:{min(5.6, 88 / max(12, long) / .52):.1f}vw">{"".join(f"<li>{marque(x)}</li>" for x in lignes)}</ul><div class=tel style="font-size:{min(11, 88 / (len(tel) * .56)):.1f}vw">{marque(tel)}</div></main>"""
        if languettes:
            corps += "<footer class=l>" + "".join(f"<div><span><b>{e(titre[:26])}</b><br>{e(tel)}</span></div>" for _ in range(9)) + "</footer>"
    else:
        dispo = 88 / n      # hauteur d'une règle, en centièmes de largeur (la feuille fait 141 de haut)
        t = max(3.2, min(12 if n == 1 else 7, dispo * .42, (74 * dispo * .72 / (long * .56)) ** .5))
        corps = f"""<header><h1 style="font-size:{_taille(titre, 88, 13, 7):.1f}vw">{e(titre)}</h1></header>
<main class=c><ol style="font-size:{t:.2f}vw">{"".join(f"<li><b>{i}</b><span>{marque(x)}</span></li>" if n > 1 else f"<li><span>{marque(x)}</span></li>" for i, x in enumerate(lignes, 1))}</ol></main>"""
    if bas and not (genre == "vente" and languettes):
        corps += f"<footer class=b>{marque(bas)}</footer>"
    h = f"""<!DOCTYPE html><html lang=fr><head><meta charset=utf-8><title>{e(titre)}</title><style>
*{{box-sizing:border-box;margin:0;padding:0}}body{{width:1000px;height:1414px;overflow:hidden;display:flex;flex-direction:column;background:#fff;color:#111;font-family:"Segoe UI",Inter,Arial,sans-serif;-webkit-print-color-adjust:exact;print-color-adjust:exact}}
header{{background:{fond};color:{encre};padding:6vw}}h1{{font-weight:800;line-height:1.04;letter-spacing:-.02em;text-wrap:balance}}small{{display:block;font-size:7vw;font-weight:600;line-height:1.1;margin-bottom:1vw}}
main{{flex:1;min-height:0;padding:3vw 6vw;display:flex;flex-direction:column}}ol{{list-style:none;flex:1;display:flex;flex-direction:column}}.c li{{flex:1;display:flex;align-items:center;gap:4vw;border-bottom:.35vw solid #c9ced6;font-weight:600;line-height:1.2}}.c li:last-child{{border:0}}.c b{{color:{fond};font-size:1.5em;font-weight:800;min-width:1.1em;font-variant-numeric:tabular-nums}}
.v{{justify-content:space-evenly}}.prix{{font-weight:800;line-height:1;letter-spacing:-.03em;white-space:nowrap}}.v ul{{list-style:none;columns:{2 if n > 3 and long < 24 else 1};column-gap:6vw}}.v li{{padding:.28em 0;border-bottom:.25vw solid #c9ced6;break-inside:avoid;font-weight:600}}.tel{{font-weight:800;line-height:1.1;white-space:nowrap;font-variant-numeric:tabular-nums}}
.b{{padding:0 6vw 5vw;font-size:3vw;color:#333}}mark{{background:#ffe89a;color:#111;padding:0 .12em}}.l{{display:flex;height:26vw;border-top:.25vw dashed #555}}.l div{{flex:1;border-left:.25vw dashed #555;display:flex;align-items:center;justify-content:center}}.l div:first-child{{border:0}}.l span{{writing-mode:vertical-rl;font-size:2.1vw;line-height:1.35;white-space:nowrap}}
</style></head><body>{corps}</body></html>"""
    return re.sub(r"(\d*\.?\d+)vw", lambda m: f"{float(m[1]) * 10:g}px", h)      # feuille de 1000 × 1414 px : même rendu à l'écran et à l'impression


def _dits(x, dit):
    """Tous les nombres de ce texte viennent de l'utilisateur."""
    net = lambda s: re.sub(r"(?<=\d)[\s.\u202f\xa0](?=\d{3}\b)", "", s)
    return all(k in re.findall(r"\d+", net(dit)) for k in re.findall(r"\d+", net(x)))


def create_sign(title: str, lines: list = None, kind: str = "consignes", price: str = "", phone: str = "", footer: str = "", tear_off: bool = False):
    import billing, creator, studio, visuel
    from toolbox import plain
    dit = getattr(creator.CONNU, "t", "")
    q = plain(getattr(creator.CONNU, "q", "") or "") if dit else ""
    t = lambda x, n: re.sub(r"\s+", " ", re.sub(r"\*\*", "", str(x or ""))).strip()[:n]
    genre = "vente" if price or re.search(r"vente|vendre", plain(kind)) else next((g for g in COULEURS if g in plain(kind)), "consignes")
    titre = re.sub(r"\s+", " ", re.sub(r"(?i)\b(?:(?:à|a) )?vendre\b\s*:?|\b(?:étiquette|affiche|panneau)(?: de (?:prix|vente))?\b\s*:?" if genre == "vente" else r"^$", "", t(title, 60))).strip(" ,:-")
    titre = titre or ("" if genre == "vente" else "Information")
    if isinstance(lines, str):
        lines = re.split(r"\n|;", lines)
    ls = [re.sub(r"^\s*(?:\d+[.)]|[-•])\s*", "", t(x, 110)) for x in lines or []]
    ls, retire = [x for x in ls if x], []
    if genre == "vente" and dit:      # kilométrage, contrôle technique, options : jamais devinés
        su = dit      # jamais les notes gardées en mémoire : elles sont privées, l'affiche est publique
        mots = set(re.findall(r"[a-z0-9]{4,}", plain(su)))
        retire = [x for x in ls if "[" not in x and (not _dits(x, su) or not set(re.findall(r"[a-z0-9]{4,}", plain(x))) & mots and re.search(r"[A-Za-z]{4}", x))]
        ls = [x for x in ls if x not in retire]
    if genre == "vente":
        if len(titre) < 3 and ls:      # titre oublié : la première ligne nomme l'objet
            titre = ls.pop(0)
        ls = [x for x in ls if not re.match(r"(?i)prix\b", x)]      # déjà écrit en grand
        ls = [y[:1].upper() + y[1:] for x in ls if (y := re.sub(rf"(?i)^{re.escape(titre)}\s*,?\s*|^(?:année|moteur|carburant)\s*:?\s*(?=\S)", "", x).strip())]
    if genre != "vente" and not ls:
        return "Il faut au moins une ligne de texte."
    if len(ls) > (8 if genre == "vente" else 7):
        return "Trop de lignes pour être lu de loin : 7 au plus, une phrase courte chacune."
    if genre == "vente":
        price = t(price, 20) if not dit or price and _dits(str(price), dit) else ""
        m = re.fullmatch(r"(\d[\d .\u202f\xa0]*)\s*(?:€|euros?|eur)?", price, re.I)
        price = f"{int(re.sub(r'\D', '', m[1])):,}".replace(",", " ") + " €" if m else price or "[prix]"
        chiffres = lambda x: re.sub(r"\D", "", x)
        tel = t(phone, 20) if phone and (not dit or chiffres(phone) and chiffres(phone) in chiffres(dit)) else (billing._lit("emetteur.json", {}).get("phone") or "[téléphone]")
        titre = titre if len(titre) > 2 else "[objet]"
    else:
        price = tel = ""
    pied = t(footer, 90) if footer and (not dit or _dits(footer, dit)) else ""
    lang = bool(tear_off) or bool(re.search(r"languette|detachable", q))
    h = page(genre, titre, ls, price, tel, pied, lang)
    nom = f"Panneau-{creator._slug(titre)[:40]}-{time.strftime('%Y%m%d-%H%M%S')}"
    png, pdf = visuel.SORTIE / f"{nom}.png", visuel.SORTIE / f"{nom}.pdf"
    if not visuel.photo(h, "affiche", png, pdf):
        return "Panneau impossible : ni Edge ni Chrome n'a pu le photographier."
    visuel.SOURCES.mkdir(parents=True, exist_ok=True)
    (visuel.SOURCES / f"{nom}.affiche.html").write_text(h, encoding="utf-8")
    studio.APERCUS.mkdir(parents=True, exist_ok=True)
    (studio.APERCUS / f"{nom}.titre").write_text(("À vendre, " if genre == "vente" else "") + titre, encoding="utf-8")
    vides = sorted(set(re.findall(r"\[([^\]]{2,40})\]", " ".join(ls + [price, tel, pied]))))
    return f"Visuel créé : {png}\nPour imprimer (A4) : {pdf}" + (f"\nÀ compléter : {', '.join(vides)}. Donnez-les moi, je le refais." if vides else "") + (f"\nRetiré, car vous ne l'avez pas dit : {' ; '.join(retire[:4])}." if retire else "")


S = {"type": "string"}
SPECS = [("create_sign", "Crée un panneau A4 à imprimer, lisible de loin : règles ou consignes à afficher, interdiction, information, affiche ou étiquette de prix pour vendre un objet ou un véhicule. En 5 secondes. "
          "lines : consignes = 3 à 6 phrases courtes à l'impératif ou au présent ; vente = caractéristiques données par l'utilisateur, une par ligne, rien d'autre. Un visuel décoratif (événement, publicité) : create_visual.",
          {"type": "object", "properties": {"title": S, "lines": {"type": "array", "items": S}, "kind": {"type": "string", "enum": ["consignes", "interdiction", "information", "vente"]}, "price": S, "phone": S, "footer": S, "tear_off": {"type": "boolean", "description": "Languettes à détacher avec le numéro"}}, "required": ["title", "lines", "kind"]})]
FUNCS = {"create_sign": create_sign}
DANGEROUS = set()
PANNEAU = re.compile(r"(?=.*\b(?:affiche|affichette|panneau|pancarte|etiquette|ecriteau)\b)(?=.*\b(?:regles?|consignes?|reglement|interdi\w*|defense de|vendre|vente|prix)\b)(?!.*\b(?:colis|combat|gala|tournoi|club|promo\w*|livre|roman)\b)")
