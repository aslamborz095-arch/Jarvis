"""Visuels graphiques nets : affiche, flyer, carte, logo, publication, miniature. Composés en HTML/SVG puis photographiés en haute définition.

Différence avec generate_image : le texte est toujours juste et lisible, le fichier s'imprime (PDF) et se retouche (creation_edit).
"""
import pathlib, random, re, shutil, tempfile, time
import studio

ROOT = pathlib.Path.home() / "Documents" / "Jarvis"
SORTIE, SOURCES = ROOT / "Visuels", ROOT / ".sources"
# nom : (largeur, hauteur en px, agrandissement, format d'impression)
FORMATS = {"affiche": (1000, 1414, 2.5, "210mm 297mm"), "flyer": (840, 1188, 2.5, "148mm 210mm"), "carte": (850, 550, 2, "85mm 55mm"), "carre": (1080, 1080, 2, ""), "publication": (1080, 1350, 2, ""),
           "story": (1080, 1920, 1.5, ""), "banniere": (1600, 600, 2, ""), "miniature": (1280, 720, 2, ""), "logo": (1000, 1000, 2, "")}
GENRES = {"poster": "affiche", "a4": "affiche", "a5": "flyer", "prospectus": "flyer", "tract": "flyer", "visite": "carte", "carte de visite": "carte", "instagram": "publication", "post": "publication", "portrait": "publication",
          "reel": "story", "tiktok": "story", "facebook": "banniere", "couverture": "banniere", "paysage": "miniature", "youtube": "miniature", "invitation": "flyer", "square": "carre"}

DEMANDE = """Tu es directeur artistique et graphiste. Compose un visuel fini : {genre}, {l} × {h} px exactement. Titre de travail : « {t} ».
Demande : {b}
{vrai}
Méthode : trouve d'abord UNE idée visuelle forte, propre au sujet (pas un fond décoré avec du texte dessus). Puis compose.
- Composition imposée : {piste}
- NE DESSINE JAMAIS de personne, de visage, de main, de corps ni d'animal : ces tracés sont toujours ratés. Évoque le sujet par ses objets, ses lignes, son terrain, ses mots.
- SVG intégré : formes géométriques exactes (cercles, bandes, arcs, grilles, découpes). Jamais d'emoji. Pas de personnage connu, de logo ni de marque existante.
- Diplômes, titres et palmarès : recopiés mot pour mot depuis les faits connus, jamais abrégés ni gonflés (« arbitre national » ne devient pas « coach national »).
- Hiérarchie nette : un élément domine (au moins un tiers de la surface), une information principale, le reste discret. Peu de texte, uniquement utile. Aucune phrase creuse.
- Palette de 2 à 4 couleurs, contraste franc. Pas de dégradé violet, pas de halo flou, pas de rangée de cartes ou d'icônes.
- Typographie système forte : "Segoe UI Black", "Bahnschrift", "Impact", "Georgia", "Franklin Gothic Heavy", "Cascadia Mono" ; tailles très contrastées, interlignage serré sur les titres.
- Marge de sécurité de {m} px : aucun texte au-delà. Aucun texte coupé, aucun chevauchement gênant, rien ne dépasse de la zone.
{plus}
Technique : un fichier HTML complet ; body sans marge, overflow hidden, exactement {l}px × {h}px ; CSS et SVG intégrés ; aucune ressource externe, aucun script, aucune animation.
Réponds uniquement avec le code HTML."""

# Pistes solides sans dessin figuratif : une au hasard, pour que deux affiches ne se ressemblent pas
PISTES = ("un seul mot court du sujet en lettres géantes, entier et lisible, posé sur une forme géométrique franche ; les informations dans l'espace restant.",
          "le terrain ou l'objet du sujet vu exactement du dessus, réduit à trois ou quatre formes pleines qui débordent du cadre ; texte posé dans une zone calme.",
          "deux grands aplats de couleur qui s'affrontent en diagonale ; le titre passe de l'un à l'autre et change de couleur à la frontière.",
          "le même mot ou la même forme répété du haut en bas, dont une seule ligne change (couleur, position ou taille) et porte le message.",
          "grille suisse : fond uni clair, titre immense calé à gauche, un disque ou un arc énorme coupé par le bord, informations en petites colonnes nettes.",
          "un chiffre ou une lettre gigantesque utilisé comme fenêtre, avec un motif de lignes à l'intérieur ; tout le reste très sobre.")

PLUS = {"logo": "- Logo : un symbole simple, reconnaissable en 24 px, 2 couleurs au plus, plus le nom ; fond uni ; aucune illustration détaillée, aucun slogan non demandé.",
        "carte": "- Carte de visite : nom, activité, coordonnées ; textes d'au moins 26 px ; beaucoup de vide.", "miniature": "- Miniature vidéo : 5 mots au plus, lisibles sur un téléphone (110 px au moins).",
        "story": "- Laisse libres 250 px en haut et 340 px en bas (boutons de l'application)."}


def _genre(g):
    from toolbox import plain
    g = plain(g or "").strip()
    return g if g in FORMATS else next((v for k, v in {**{f: f for f in FORMATS}, **GENRES}.items() if k in g), "affiche")


def photo(html, genre, png, pdf=None):
    """Rend le visuel : PNG haute définition, PDF à la taille d'impression."""
    l, h, z, papier = FORMATS[genre]
    nav = studio.navigateur()
    if not nav:
        return False
    d = pathlib.Path(tempfile.mkdtemp(prefix="jarvis-visuel-"))
    try:
        (d / "v.html").write_text(html, encoding="utf-8")
        studio._ouvre(nav, d, f"--window-size={l},{h}", f"--force-device-scale-factor={z}", "--virtual-time-budget=2500", f"--screenshot={d / 'v.png'}", (d / "v.html").as_uri(), limite=70)
        if not (d / "v.png").is_file():
            return False
        png.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(d / "v.png", png)
        if pdf and papier:
            lm = float(papier.split("mm")[0])
            css = f"<style>@page{{size:{papier};margin:0}}@media print{{html{{zoom:{lm / 25.4 * 96 / l:.5f};-webkit-print-color-adjust:exact;print-color-adjust:exact}}}}</style>"
            (d / "p.html").write_text(re.sub(r"(?i)</head>", lambda m: css + m.group(0), html, count=1), encoding="utf-8")
            studio._ouvre(nav, d, "--no-pdf-header-footer", f"--print-to-pdf={d / 'v.pdf'}", (d / "p.html").as_uri(), limite=70)
            if (d / "v.pdf").is_file():
                shutil.copyfile(d / "v.pdf", pdf)
        return True
    except Exception as e:
        print(f"[visuel] {type(e).__name__} {str(e)[:120]}", flush=True)
        return False
    finally:
        shutil.rmtree(d, ignore_errors=True)


def _cadre(html, genre):
    """Impose la zone exacte, quoi que l'IA ait écrit."""
    l, h, *_ = FORMATS[genre]
    html = re.sub(r'(?is)<script(?! id="ajuste").*?</script>', "", studio._propre(html))
    if 'id="cadre-visuel"' in html:
        return html
    # Filet de sécurité : un texte qui sort du cadre est réduit jusqu'à tenir (« INTERDI », 28/12)
    ajuste = f"""<script id="ajuste">addEventListener('load',()=>{{const L={l},H={h},M={round(min(l, h) * .03)};for(const e of document.querySelectorAll('body *')){{if(e.closest('script,style,defs')||![...e.childNodes].some(n=>n.nodeType===3&&n.data.trim()))continue;
const mes=()=>{{if(e.closest('svg'))return e.getBoundingClientRect();const g=document.createRange();g.selectNodeContents(e);return g.getBoundingClientRect()}};let t=parseFloat(getComputedStyle(e).fontSize),n=0;
while(n++<40&&t>12){{const b=mes();if(!b.width||(b.left>=-1&&b.right<=L+1&&b.bottom<=H+1))break;if(n===1&&b.width<=L-2*M)break;t*=.94;e.style.setProperty('font-size',t+'px','important')}}}}}})</script>"""
    css = ajuste + f'<style id="cadre-visuel">html,body{{margin:0!important;padding:0;width:{l}px!important;height:{h}px!important;overflow:hidden!important}}*{{box-sizing:border-box;animation:none!important}}</style>'
    return re.sub(r"(?i)</head>", lambda m: css + m.group(0), html, count=1) if re.search(r"(?i)</head>", html) else css + html


def controle(html, genre, titre, png, regarder=True):
    """Mesure (texte coupé ou hors zone) et coup d'œil, puis une correction."""
    l, h, *_ = FORMATS[genre]
    defauts = studio.essai(html, tailles=((l, h),), fixe=True) or []
    if regarder and photo(html, genre, png):
        try:
            import vision
            from PIL import Image
            studio._etape("CONTRÔLE VISUEL")
            avis = vision.ask(Image.open(png).convert("RGB"), studio.OEIL.format(t=titre) + "\nC'est un visuel graphique : signale aussi un dessin informe ou une illustration maladroite (à remplacer par une forme géométrique franche) ou sans rapport avec le sujet, et un texte mal orthographié.")[0].strip()
            if avis and not re.match(r"\W*RAS\b", avis) and "indisponible" not in avis[:40].lower():
                defauts += [avis[:1200]]
        except Exception as e:
            print(f"[visuel] contrôle : {type(e).__name__} {str(e)[:100]}", flush=True)
    if not defauts:
        return html, False
    studio._etape("CORRECTION")
    neuf = _cadre(studio.modifier(html, f"C'est un visuel fixe de {l} × {h} px. Corrige ces défauts sans changer l'idée :\n- " + "\n- ".join(defauts)), genre)
    avant, apres = studio.essai(html, tailles=((l, h),), fixe=True), studio.essai(neuf, tailles=((l, h),), fixe=True)
    return (neuf, True) if neuf != html and len(apres or []) <= len(avant or []) else (html, False)


def create_visual(title: str, brief: str, kind: str = "affiche"):
    import creator
    t0, g = time.time(), _genre(kind)
    l, h, *_ = FORMATS[g]
    studio._etape("CONCEPTION")
    html = studio._complet(DEMANDE.format(genre=g, l=l, h=h, m=round(min(l, h) * 0.06), t=title, b=brief, vrai=creator.VRAI.format(f=creator._faits(brief)), plus=PLUS.get(g, ""), piste=random.choice(PISTES) if g != "logo" else "un symbole géométrique unique, centré, et le nom."), 12000)
    if not html:
        return "Visuel impossible : l'IA n'a pas rendu de composition complète (quota ?). Réessaie dans un moment."
    html = _cadre(creator._ville(creator._sans_prix(html, brief), brief), g)
    nom = f"{creator._slug(title)}-{time.strftime('%Y%m%d-%H%M%S')}"
    png, pdf = SORTIE / f"{nom}.png", SORTIE / f"{nom}.pdf"
    html, corrige = controle(html, g, title, png, regarder=time.time() - t0 < 120)
    if not photo(html, g, png, pdf):
        return "Visuel impossible : ni Edge ni Chrome n'a pu le photographier."
    SOURCES.mkdir(parents=True, exist_ok=True)
    (SOURCES / f"{nom}.{g}.html").write_text(html, encoding="utf-8")
    vides = sorted({x.lower() for x in re.findall(r"\[([A-Za-zÀ-ÿ' -]{3,40})\]", re.sub(r"(?is)<style.*?</style>", "", html))})[:8]
    return f"Visuel créé : {png}" + (f"\nPour imprimer : {pdf}" if pdf.is_file() else "") + ("\nCorrigé après contrôle." if corrige else "") + (f"\nÀ compléter : {', '.join(vides)}." if vides else "")


def refaire(source):
    """Après une retouche (studio.creation_edit) : nouvelle photo du visuel."""
    nom, g = source.name[:-5].rsplit(".", 1)
    png, pdf = SORTIE / f"{nom}.png", SORTIE / f"{nom}.pdf"
    photo(source.read_text(encoding="utf-8"), g, png, pdf)
    return png


S = {"type": "string"}
SPECS = [("create_visual", "Compose un visuel graphique avec du texte juste et net : affiche, flyer, carte de visite, logo, invitation, publication Instagram, story, bannière, miniature YouTube. PNG haute définition, PDF pour l'impression. "
          "kind = affiche | flyer | carte | logo | carre | publication | story | banniere | miniature. brief = sujet, textes exacts, ambiance. Pour une photo ou une illustration sans texte : generate_image.",
          {"type": "object", "properties": {"title": S, "brief": S, "kind": S}, "required": ["title", "brief", "kind"]})]
FUNCS = {"create_visual": create_visual}
