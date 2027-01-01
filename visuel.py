"""Visuels graphiques nets : affiche, flyer, carte, logo, publication, miniature. Composés en HTML/SVG puis photographiés en haute définition.

Différence avec generate_image : le texte est toujours juste et lisible, le fichier s'imprime (PDF) et se retouche (creation_edit).
"""
import pathlib, random, re, shutil, tempfile, time
import studio

ROOT = pathlib.Path.home() / "Documents" / "Jarvis"
SORTIE, SOURCES = ROOT / "Visuels", ROOT / ".sources"
# nom : (largeur, hauteur en px, agrandissement, format d'impression)
FORMATS = {"affiche": (1000, 1414, 2.5, "210mm 297mm"), "flyer": (840, 1188, 2.5, "148mm 210mm"), "carte": (850, 550, 2, "85mm 55mm"), "carre": (1080, 1080, 2, ""), "publication": (1080, 1350, 2, ""),
           "story": (1080, 1920, 1.5, ""), "banniere": (1600, 600, 2, ""), "miniature": (1280, 720, 2, ""), "logo": (1000, 1000, 2, ""), "_livre": (800, 1280, 2, ""), "_vente": (1500, 1125, 2, "")}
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
- Aucun texte à cheval sur deux couleurs de fond, ni de la même couleur que la forme derrière lui.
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


MESURE = """<pre id="mesure"></pre><script id="mesure-js">addEventListener('load',()=>setTimeout(()=>{const T=[...document.querySelectorAll('body *')],R=[],vus={};
T.forEach(e=>{const t=e.textContent.trim();if(e.children.length===0&&t)vus[t]=(vus[t]||0)+1});
T.forEach((e,i)=>{if(e.closest('script,style,defs,#mesure')||![...e.childNodes].some(n=>n.nodeType===3&&n.data.trim()))return;const s=getComputedStyle(e),t=e.textContent.trim();if(vus[t]>1||parseFloat(s.opacity)<.6||s.webkitBackgroundClip==='text')return;
for(let p=e;p&&p.nodeType===1;p=p.parentElement){const q=getComputedStyle(p);if(q.mixBlendMode!=='normal'||q.clipPath!=='none'||q.writingMode!=='horizontal-tb')return}
const g=document.createRange();g.selectNodeContents(e);const b=[...g.getClientRects()].map(r=>[r.left,r.top,r.right,r.bottom].map(Math.round));const svg=!!e.closest('svg');R.push({i,t:t.slice(0,60),c:svg?s.fill:s.color,s:parseFloat(s.fontSize),b,svg})});
document.getElementById('mesure').textContent=JSON.stringify(R)},300))</script>"""
SANS_TEXTE = "<style id='sans-texte'>*{color:transparent!important;-webkit-text-fill-color:transparent!important;text-shadow:none!important;-webkit-text-stroke-color:transparent!important}svg text,svg tspan{fill:transparent!important;stroke:none!important}</style>"


def _corrections(textes, img):
    """Pour chaque texte illisible sur son fond réel : la couleur (ou le fond) qui le rend lisible. Rouge sur rouge d'une carte de visite, 28/12."""
    lum = lambda c: sum(k * ((v / 12.92) if v <= .03928 else ((v + .055) / 1.055) ** 2.4) for k, v in zip((.2126, .7152, .0722), (x / 255 for x in c[:3])))
    ct = lambda a, b: (max(a, b) + .05) / (min(a, b) + .05)
    out = []
    for t in textes:
        m = re.match(r"rgba?\(([\d.]+), ?([\d.]+), ?([\d.]+)(?:, ?([\d.]+))?\)", t["c"])
        if not m or (m[4] and float(m[4]) < .5):
            continue
        fond = {}
        for x0, y0, x1, y1 in t["b"]:
            x0, y0, x1, y1 = max(0, x0), max(0, y0), min(img.width, x1), min(img.height, y1)
            if x1 - x0 > 3 and y1 - y0 > 3:
                for n, c in img.crop((x0, y0, x1, y1)).resize((min(120, x1 - x0), min(24, y1 - y0)), 0).getcolors(4096) or []:
                    fond[c] = fond.get(c, 0) + n
        if not fond:
            continue
        tot = sum(fond.values()); L = {c: lum(c) for c in fond}
        mini = 2 if t["s"] >= 60 else 3
        mauvais = lambda c: sum(n for f, n in fond.items() if ct(lum(c), L[f]) < mini) / tot
        moi = tuple(float(m[k]) for k in (1, 2, 3))
        if mauvais(moi) <= .08:
            continue
        choix = min(((255, 255, 255), (17, 17, 17)), key=mauvais)
        gros = max(fond, key=fond.get)
        out.append({"i": t["i"], "svg": t["svg"], "c": "#fff" if choix[0] == 255 else "#111", "f": "" if mauvais(choix) <= .08 or t["svg"] else "#111" if choix[0] == 255 else "#fff", "t": t["t"]})
    return out


def lisible(html, genre):
    """Mesure le contraste réel de chaque texte et corrige sans IA. Renvoie (page, nombre de textes corrigés)."""
    import json, html as _html
    from PIL import Image
    l, h, *_ = FORMATS[genre]
    html = re.sub(r'(?is)<script id="lisible">.*?</script>', "", html)
    nav = studio.navigateur()
    if not nav:
        return html, 0
    d = pathlib.Path(tempfile.mkdtemp(prefix="jarvis-visuel-"))
    fin = lambda x: re.sub(r"(?i)</body>", lambda m: x + m.group(0), html, count=1) if re.search(r"(?i)</body>", html) else html + x
    try:
        (d / "m.html").write_text(fin(MESURE), encoding="utf-8")
        dom = studio._ouvre(nav, d, f"--window-size={l},{h}", "--virtual-time-budget=2500", "--dump-dom", (d / "m.html").as_uri(), limite=40)
        m = re.search(r'(?s)<pre id="mesure">(\[.*?)</pre>', dom)
        if not m:
            return html, 0
        (d / "f.html").write_text(fin(SANS_TEXTE), encoding="utf-8")
        studio._ouvre(nav, d, f"--window-size={l},{h}", "--virtual-time-budget=2500", f"--screenshot={d / 'f.png'}", (d / "f.html").as_uri(), limite=40)
        c = _corrections(json.loads(_html.unescape(m.group(1))), Image.open(d / "f.png").convert("RGB"))
    except Exception as e:
        print(f"[visuel] contraste : {type(e).__name__} {str(e)[:100]}", flush=True)
        return html, 0
    finally:
        shutil.rmtree(d, ignore_errors=True)
    if not c:
        return html, 0
    js = "".join(f"p(T[{x['i']}],{json.dumps(x['c'])},{json.dumps(x['f'])},{int(x['svg'])});" for x in c)
    js = ('<script id="lisible">addEventListener(\'load\',()=>{const T=document.querySelectorAll(\'body *\'),p=(e,c,f,s)=>{if(!e)return;e.style.setProperty(s?\'fill\':\'color\',c,\'important\');e.style.setProperty(\'text-shadow\',\'none\',\'important\');'
          'if(f){const g=document.createElement(\'span\');g.style.cssText=\'background:\'+f+\';padding:.12em .35em;box-decoration-break:clone;-webkit-box-decoration-break:clone\';g.append(...e.childNodes);e.append(g)}};' + js.replace("</", "<\\/") + "})</script>")
    return re.sub(r"(?i)</head>", lambda m: js + m.group(0), html, count=1), len(c)


def _mots(html):
    from toolbox import plain
    return set(re.findall(r"[a-z0-9@.]{2,}", plain(re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(style|script|title).*?</\1>", " ", html)))))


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
    neuf = _cadre(studio.modifier(html, f"C'est un visuel fixe de {l} × {h} px. Corrige ces défauts sans changer l'idée ni les textes : aucun mot nouveau, les repères entre crochets sont voulus et restent tels quels :\n- " + "\n- ".join(defauts)), genre)
    avant, apres = studio.essai(html, tailles=((l, h),), fixe=True), studio.essai(neuf, tailles=((l, h),), fixe=True)
    if _mots(neuf) - _mots(html):      # la correction inventait un téléphone, un e-mail et une ville (28/12)
        print(f"[visuel] correction refusée, mots ajoutés : {sorted(_mots(neuf) - _mots(html))[:6]}", flush=True)
        return html, False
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
    html, n = lisible(html, g)
    corrige = corrige or bool(n)
    if not photo(html, g, png, pdf):
        return "Visuel impossible : ni Edge ni Chrome n'a pu le photographier."
    SOURCES.mkdir(parents=True, exist_ok=True)
    (SOURCES / f"{nom}.{g}.html").write_text(html, encoding="utf-8")
    studio.APERCUS.mkdir(parents=True, exist_ok=True)
    (studio.APERCUS / f"{nom}.titre").write_text(title.strip()[:80], encoding="utf-8")      # accents gardés à l'écran
    vides = sorted({x.lower() for x in re.findall(r"\[([A-Za-zÀ-ÿ' -]{3,40})\]", re.sub(r"(?is)<style.*?</style>", "", html))})[:8]
    return f"Visuel créé : {png}" + (f"\nPour imprimer : {pdf}" if pdf.is_file() else "") + ("\nCorrigé après contrôle." if corrige else "") + (f"\nÀ compléter : {', '.join(vides)}." if vides else "")


def refaire(source):
    """Après une retouche (studio.creation_edit) : nouvelle photo du visuel."""
    nom, g = source.name[:-5].rsplit(".", 1)
    png, pdf = SORTIE / f"{nom}.png", SORTIE / f"{nom}.pdf"
    html, _n = lisible(source.read_text(encoding="utf-8"), g)
    source.write_text(html, encoding="utf-8")
    photo(html, g, png, pdf)
    return png


S = {"type": "string"}
SPECS = [("create_visual", "Compose un visuel graphique avec du texte juste et net : affiche, flyer, carte de visite, logo, invitation, publication Instagram, story, bannière, miniature YouTube. PNG haute définition, PDF pour l'impression. "
          "kind = affiche | flyer | carte | logo | carre | publication | story | banniere | miniature. brief = sujet, textes exacts, ambiance. Pour une photo ou une illustration sans texte : generate_image.",
          {"type": "object", "properties": {"title": S, "brief": S, "kind": S}, "required": ["title", "brief", "kind"]})]
FUNCS = {"create_visual": create_visual}
