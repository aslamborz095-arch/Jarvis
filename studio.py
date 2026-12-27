"""Atelier de création : applis interactives, retouche de ce qui a déjà été créé, et contrôle réel avant livraison.

create_app      : jeu, outil, calculateur, tableau de bord… en un seul fichier HTML, données gardées sur l'appareil.
creation_edit   : modifie une création existante (par petits remplacements), l'ancienne version est gardée.
creation_undo   : revient à la version d'avant.
finition(html)  : ouvre la page dans Edge ou Chrome sans fenêtre, clique partout, relève les erreurs, la regarde
                  (vision), fait corriger, puis garde la meilleure version. Rien n'est livré sans avoir été ouvert.
"""
import html as _h, json, os, pathlib, re, shutil, subprocess, tempfile, time

ROOT = pathlib.Path.home() / "Documents" / "Jarvis"
APPS, SITES = ROOT / "Applis", ROOT / "Sites"
APERCUS, VERSIONS = ROOT / ".apercus", ROOT / ".versions"

REGLES = """Règles techniques :
- UN seul fichier HTML complet, <!DOCTYPE html>, <meta charset="utf-8">, viewport, CSS et JavaScript intégrés ;
- aucune ressource externe (pas de CDN, pas de police web, pas d'image distante) : icônes en SVG intégré, graphiques en SVG ou canvas ;
- JavaScript moderne et simple, sans framework ; chaque bouton fait vraiment quelque chose ; aucun « bientôt disponible » ;
- données gardées avec localStorage, lues et écrites dans un try/catch ; gère le premier lancement (liste vide) avec un vrai texte d'accueil ;
- marche au doigt et à la souris, de 360 px à 1920 px de large, sans défilement horizontal ; zones tactiles de 44 px au moins ;
- pas d'alert(), confirm() ni prompt() : des fenêtres intégrées à la page."""

GOUT = """Exigence visuelle : niveau studio, pas un modèle générique.
- choisis une direction artistique précise, liée au sujet, et tiens-la : une palette courte (fond, texte, un accent, un second accent rare), une vraie hiérarchie de tailles ;
- pas de dégradé violet, pas de cartes toutes identiques, pas d'emoji en guise d'icône ; contrastes lisibles (4,5:1) ;
- espacements réguliers (multiples de 8), alignements nets, états survol / focus / actif / désactivé ;
- animations courtes et utiles (150 à 300 ms), coupées si prefers-reduced-motion."""

APP = """Tu es à la fois développeur et designer d'applications. Crée « {t} », une application web qui marche vraiment.
{r}
{g}
Avant d'écrire, choisis les 4 à 7 fonctions qui rendent l'outil vraiment utile (saisie rapide, modification, suppression avec annulation, tri ou filtre, bilan chiffré,
export si pertinent). Pour un jeu : boucle fluide (requestAnimationFrame), score, meilleur score gardé, difficulté qui monte, pause, commandes clavier ET tactiles, écran de fin.
Textes en français. N'invente aucun chiffre, aucun nom ni aucun avis : les données viennent de l'utilisateur. Un exemple de démonstration est permis seulement s'il est annoncé comme exemple et effaçable.
Demande : {b}
Réponds uniquement avec le code HTML complet."""

RETOUCHE = """Voici une page HTML. {quoi}
Réponds UNIQUEMENT par des blocs de remplacement, un par passage modifié, exactement sous cette forme :
<<<<<<< AVANT
texte copié à l'identique depuis la page (assez long pour être unique)
=======
nouveau texte
>>>>>>> APRES
Ne touche à rien d'autre. Garde la page en un seul fichier, sans ressource externe.

PAGE :
{html}"""

REFAIRE = """Voici une page HTML. {quoi}
Réécris la page complète avec ces changements, sans rien perdre du reste. Réponds uniquement avec le code HTML complet.

{html}"""

OEIL = """Voici la capture d'une page que tu viens de concevoir : « {t} ». Cherche seulement les défauts visibles et graves : texte illisible ou coupé, éléments qui se chevauchent,
grande zone vide, bouton cassé, alignement raté, contraste trop faible, page qui semble inachevée.
Réponds RAS s'il n'y en a pas, sinon une ligne par défaut (5 au plus), précise et corrigeable."""

# Ajouté à une copie de la page, jamais au fichier livré : relève les erreurs, clique sur tout, mesure les débordements.
SONDE = """<script>(()=>{const E=[],n=(m)=>{m=String(m).slice(0,220);if(E.length<8&&!E.includes(m)&&!/ResizeObserver/.test(m))E.push(m)};
addEventListener('error',e=>n(e.message?e.message+' (ligne '+(e.lineno||'?')+')':'ressource introuvable'),true);
addEventListener('unhandledrejection',e=>n('promesse : '+((e.reason&&e.reason.message)||e.reason)));
const ce=console.error;console.error=(...a)=>{n(a.join(' '));ce(...a)};
window.alert=()=>{};window.confirm=()=>true;window.prompt=()=>'1';window.open=()=>null;window.print=()=>{};
addEventListener('load',()=>setTimeout(()=>{const d=document.documentElement,large=()=>d.scrollWidth-innerWidth;
const r={debord:large(),texte:(document.body.innerText||'').trim().length,dessin:document.querySelectorAll('canvas,svg').length,clics:0,coupable:''};
if(r.debord>4)for(const e of document.querySelectorAll('body *')){const b=e.getBoundingClientRect();if(b.right>innerWidth+4&&b.width>40){r.coupable=(e.tagName+(e.id?'#'+e.id:'')+(e.classList[0]?'.'+e.classList[0]:'')).toLowerCase();break}}
for(const i of document.querySelectorAll('input:not([type=file]):not([type=checkbox]):not([type=radio]),textarea')){try{i.value=i.type==='date'?'2026-12-27':i.type==='time'?'12:00':i.type==='color'?'#335577':/number|range/.test(i.type)?'12':'Essai';i.dispatchEvent(new Event('input',{bubbles:true}));i.dispatchEvent(new Event('change',{bubbles:true}))}catch(x){}}
for(const b of [...document.querySelectorAll('button,[role=button],input[type=submit]')].slice(0,40)){try{b.click();r.clics++}catch(x){n(x.message)}}
setTimeout(()=>{r.erreurs=E;r.fin=(document.body.innerText||'').trim().length;parent.postMessage({sonde:r},'*')},900)},500))})()</script>"""


def _llm(p, tokens, fast=False):
    import creator
    return creator._llm(p, tokens, fast)


def _etape(label):
    try:
        import brain
        brain.emit({"t": "stage", "label": label})
    except Exception:
        pass


def _complet(prompt, tokens=16000):
    """Page entière, même longue : si l'IA s'arrête en route, elle reprend où elle en était."""
    import creator
    txt = _llm(prompt, tokens)
    for _ in range(2):
        if not txt or creator._html(txt) or "<" not in txt:
            break
        suite = _llm("Ce code HTML s'est arrêté en route. Écris UNIQUEMENT la suite exacte, à partir du dernier caractère, jusqu'à </html>, sans répéter ni commenter.\n\nDÉBUT (extrait) :\n"
                     + txt[:3000] + "\n[…]\nFIN ACTUELLE :\n" + txt[-5000:], tokens)
        suite = re.sub(r"^```\w*\n|\n?```\s*$", "", suite)
        if not suite.strip():
            break
        for n in range(min(300, len(suite)), 15, -1):      # l'IA répète souvent les derniers mots
            if txt.endswith(suite[:n]):
                suite = suite[n:]
                break
        txt += suite
    return creator._html(txt)


# ---------- Ouvrir la page pour de vrai ----------
def navigateur():
    if os.name == "nt":
        for v in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
            for s in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"):
                p = pathlib.Path(os.getenv(v) or "C:\\") / s
                if p.is_file():
                    return str(p)
    return next((x for x in map(shutil.which, ("google-chrome", "chromium", "chromium-browser", "microsoft-edge")) if x), None)


def _ouvre(nav, dossier, *args, limite=45):
    cmd = [nav, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio", "--hide-scrollbars",
           "--disable-background-networking", "--host-resolver-rules=MAP * ~NOTFOUND", f"--user-data-dir={dossier / 'profil'}", *args]      # aucune connexion vers l'extérieur
    if os.name != "nt" and hasattr(os, "geteuid") and os.geteuid() == 0:
        cmd.insert(1, "--no-sandbox")
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0, start_new_session=os.name != "nt")
    try:
        return p.communicate(timeout=limite)[0].decode("utf-8", "replace")
    except subprocess.TimeoutExpired:      # page en boucle : tout l'arbre de processus, sinon elle continue à occuper le PC
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
        else:
            os.killpg(p.pid, 9)
        p.wait(10)
        raise


def essai(html, capture=None):
    """Ouvre la page (largeur téléphone), clique partout. Renvoie la liste des défauts, ou None si aucun navigateur. capture : image PNG (1280 px de large)."""
    nav = navigateur()
    if not nav:
        return None
    d = pathlib.Path(tempfile.mkdtemp(prefix="jarvis-essai-"))
    try:
        sonde = re.sub(r"(?i)(<head[^>]*>)", lambda m: m.group(1) + SONDE, html, count=1) if re.search(r"(?i)<head", html) else SONDE + html
        cadre = ("<!DOCTYPE html><meta charset=utf-8><pre id=rapport>rien</pre><script>addEventListener('message',e=>{if(e.data&&e.data.sonde)document.getElementById('rapport').textContent=JSON.stringify(e.data.sonde)})</script>"
                 f'<iframe style="width:390px;height:844px;border:0" srcdoc="{_h.escape(sonde, quote=True)}"></iframe>')
        (d / "essai.html").write_text(cadre, encoding="utf-8")
        dom = _ouvre(nav, d, "--window-size=1000,1000", "--virtual-time-budget=9000", "--dump-dom", (d / "essai.html").as_uri())
        m = re.search(r'(?s)<pre id="?rapport"?>(.*?)</pre>', dom)
        r = json.loads(_h.unescape(m.group(1))) if m and m.group(1).strip().startswith("{") else None
        out = []
        if r is None:
            if m:
                out.append("la page ne finit pas de se charger (boucle sans fin ou script bloquant)")
        else:
            out += ["erreur JavaScript : " + x for x in r.get("erreurs", [])]
            if r["debord"] > 4:
                out.append(f"sur téléphone (390 px) la page déborde de {r['debord']} px en largeur" + (f", à cause de {r['coupable']}" if r["coupable"] else ""))
            if r["texte"] < 40 and not r["dessin"]:
                out.append("la page est vide au démarrage")
        if capture:
            (d / "page.html").write_text(html, encoding="utf-8")
            _ouvre(nav, d, "--window-size=1280,860", "--virtual-time-budget=5000", f"--screenshot={d / 'vue.png'}", (d / "page.html").as_uri())
            if (d / "vue.png").is_file():
                pathlib.Path(capture).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(d / "vue.png", capture)
        return out
    except (subprocess.TimeoutExpired, OSError, ValueError) as e:
        print(f"[studio] essai impossible : {type(e).__name__} {str(e)[:120]}", flush=True)
        return None
    finally:
        shutil.rmtree(d, ignore_errors=True)


def _appliquer(html, reponse):
    """Blocs AVANT / APRES. Un bloc introuvable est ignoré ; renvoie (page, nombre appliqué)."""
    n = 0
    for avant, apres in re.findall(r"(?s)<{5,} ?AVANT[^\n]*\n(.*?)\n={5,}[^\n]*\n(.*?)\n?>{5,} ?APR", reponse or ""):
        if avant.strip() and html.count(avant) == 1:
            html, n = html.replace(avant, apres), n + 1
        elif avant.strip():      # espaces de début de ligne différents
            rx = r"\s*\n\s*".join(re.escape(l.strip()) for l in avant.strip().splitlines() if l.strip())
            if len(re.findall(rx, html)) == 1:
                html, n = re.sub(rx, lambda m: apres.strip(), html), n + 1
    return html, n


def modifier(html, quoi):
    import creator
    neuf, n = _appliquer(html, _llm(RETOUCHE.format(quoi=quoi, html=html[:90000]), 9000))
    if n and creator._html(neuf):
        return neuf
    neuf = _complet(REFAIRE.format(quoi=quoi, html=html[:60000]))
    return neuf if len(neuf) > len(html) * 0.5 else html


def finition(html, titre, nom, regarder=True):
    """Essai réel, correction (deux fois au plus), coup d'œil. Renvoie (page, phrase de compte rendu)."""
    vue = APERCUS / f"{nom}.png"
    _etape("ESSAI")
    defauts = essai(html, vue)
    if defauts is None:
        return html, "Pas pu être testée ici : à vérifier à l'ouverture."
    corriges = 0
    for _ in range(2):
        if not defauts:
            break
        _etape("CORRECTION")
        neuf = modifier(html, "Corrige ces défauts constatés en l'ouvrant :\n- " + "\n- ".join(defauts))
        if neuf == html:
            break
        reste = essai(neuf, vue)
        if reste is None or len(reste) >= len(defauts):      # pas mieux : on garde l'ancienne
            break
        corriges += len(defauts) - len(reste)
        html, defauts = neuf, reste
    if regarder and vue.is_file():
        try:
            import vision
            from PIL import Image
            _etape("CONTRÔLE VISUEL")
            avis = vision.ask(Image.open(vue).convert("RGB"), OEIL.format(t=titre))[0].strip()
            if avis and not re.match(r"\W*RAS\b", avis) and "indisponible" not in avis[:40]:
                neuf = modifier(html, "Corrige ces défauts visuels, sans changer le reste :\n" + avis[:1200])
                reste = essai(neuf) if neuf != html else None
                if reste is not None and len(reste) <= len(defauts):
                    html, defauts, corriges = neuf, reste, corriges + 1
        except Exception as e:
            print(f"[studio] contrôle visuel : {type(e).__name__} {str(e)[:120]}", flush=True)
    if corriges:
        essai(html, vue)
    return html, ("Ouverte et testée : aucun défaut relevé." if not defauts else "Testée, il reste : " + " ; ".join(defauts)[:300] + ".") + (f" {corriges} défaut(s) corrigé(s) avant livraison." if corriges else "")


def _propre(html):
    return re.sub(r'(?is)<(script|link|img|iframe)[^>]+(?:src|href)="(?:https?:)?//[^"]+"[^>]*>(\s*</\1>)?', "", html)


def _nouveau(dossier, titre):
    import creator
    dossier.mkdir(parents=True, exist_ok=True)
    p = dossier / f"{creator._slug(titre)}.html"
    return p if not p.exists() else dossier / f"{creator._slug(titre)}-{time.strftime('%H%M%S')}.html"


def create_app(name: str, brief: str):
    _etape("CONCEPTION")
    html = _propre(_complet(APP.format(t=name, b=brief, r=REGLES, g=GOUT)))
    if not html:
        return "Appli impossible : l'IA n'a pas rendu de code complet (quota ?). Réessaie dans un moment."
    p = _nouveau(APPS, name)
    html, bilan = finition(html, name, p.stem)
    p.write_text(html, encoding="utf-8")
    return f"Appli créée : {p} ({max(1, len(html) // 1024)} Ko). {bilan} Pour la changer : creation_edit."


# ---------- Reprendre une création ----------
def liste(limite=200):
    """Tout ce que Jarvis a créé, du plus récent au plus ancien."""
    out = []
    for d in [ROOT, *(x for x in (ROOT.iterdir() if ROOT.is_dir() else []) if x.is_dir() and not x.name.startswith(".") and x.name not in ("Recus", "Photos", "Transcriptions"))]:
        try:
            fs = [f for f in d.iterdir() if f.is_file() and not f.name.startswith((".", "~"))]
        except OSError:
            continue
        for f in fs:
            c = carte(f)
            if c:
                s = f.stat()
                out.append({**c, "date": s.st_mtime, "taille": s.st_size})
    return sorted(out, key=lambda x: -x["date"])[:limite]


GENRES = {"image": "jpg jpeg png webp gif svg", "video": "mp4 webm mov", "audio": "mp3 wav m4a ogg", "3d": "stl", "document": "pdf docx xlsx pptx md txt csv"}
GENRE = {e: g for g, es in GENRES.items() for e in es.split()}


def carte(p):
    """Fiche affichable d'un fichier de Documents\\Jarvis : genre, nom, dossier. Rien pour le reste."""
    p = pathlib.Path(p)
    if p.parent != ROOT and p.parent.parent != ROOT or p.parent.name.startswith("."):
        return None
    ext = p.suffix.lower().lstrip(".")
    g = ("appli" if p.parent == APPS else "site") if ext in ("html", "htm") else GENRE.get(ext)
    if not g:
        return None
    titre = ""
    if g in ("appli", "site"):
        try:
            with open(p, encoding="utf-8", errors="replace") as fh:
                m = re.search(r"(?is)<title>\s*(.{2,70}?)\s*</title>", fh.read(4000))
            titre = _h.unescape(m.group(1)) if m else ""
        except OSError:
            pass
    return {"genre": g, "nom": p.name, "titre": titre or re.sub(r"-\d{6,8}(-\d{4,6})?$", "", p.stem).replace("-", " ").strip().capitalize() or p.name, "dossier": "_" if p.parent == ROOT else p.parent.name,
            "apercu": f"{p.stem}.png" if (APERCUS / f"{p.stem}.png").is_file() else ""}


def cartes(texte):
    """Fichiers créés cités dans le résultat d'un outil → fiches affichées à l'écran."""
    out = []
    for m in re.finditer(r"(?:[A-Za-z]:\\|/)[^\n\"<>|*?]*?[\\/]Jarvis[\\/][^\n\"<>|*?]*?\.(?:html?|" + "|".join(GENRE) + r")\b", texte or ""):
        p = pathlib.Path(m.group(0))
        try:
            c = carte(p) if p.is_file() else None
        except OSError:
            c = None
        if c and c not in out:
            out.append(c)
    return out[:6]


def trouver(name=""):
    from toolbox import plain
    fs = [f for d in (APPS, SITES) if d.is_dir() for f in d.glob("*.html")]
    mots = [w for w in re.findall(r"[a-z0-9]{3,}", plain(name)) if w not in ("page", "site", "appli", "application", "app", "jeu", "derniere", "dernier", "html", "mon", "les", "des")]
    note = lambda f: sum(w in plain(f.stem) for w in mots)
    fs.sort(key=lambda f: (note(f), f.stat().st_mtime), reverse=True)
    return fs[0] if fs and (not mots or note(fs[0])) else None


def creation_edit(changes: str, name: str = ""):
    p = trouver(name)
    if not p:
        return "Aucune page ou appli de ce nom dans Documents\\Jarvis. creations_list donne la liste."
    html = p.read_text(encoding="utf-8")
    _etape("MODIFICATION")
    neuf = _propre(modifier(html, "Applique cette demande de l'utilisateur, sans rien inventer (ni prix, ni avis, ni chiffre) : " + changes))
    if neuf == html:
        return f"Modification impossible sur {p.name} : l'IA n'a rien changé (quota ?). La page est intacte."
    neuf, bilan = finition(neuf, p.stem, p.stem, regarder=False)
    VERSIONS.mkdir(parents=True, exist_ok=True)
    (VERSIONS / f"{p.stem}.{time.strftime('%Y%m%d-%H%M%S')}.html").write_text(html, encoding="utf-8")
    for vieux in sorted(VERSIONS.glob(f"{p.stem}.2*.html"))[:-10]:
        vieux.unlink()
    p.write_text(neuf, encoding="utf-8")
    return f"Page modifiée : {p}. {bilan} L'ancienne version est gardée : creation_undo."


def creation_undo(name: str = ""):
    p = trouver(name)
    vs = sorted(VERSIONS.glob(f"{p.stem}.2*.html")) if p else []
    if not vs:
        return "Aucune version précédente gardée."
    p.write_text(vs[-1].read_text(encoding="utf-8"), encoding="utf-8")
    vs[-1].unlink()
    essai(p.read_text(encoding="utf-8"), APERCUS / f"{p.stem}.png")
    return f"Version précédente remise : {p}"


def creations_list():
    l = liste(12)
    return "Dernières créations :\n" + "\n".join(f"- {c['titre']} ({c['genre']}, {time.strftime('%d/%m', time.localtime(c['date']))})" for c in l) if l else "Rien de créé pour l'instant."


S = {"type": "string"}
SPECS = [
    ("create_app", "Crée une vraie application interactive (jeu, outil, calculateur, suivi, minuteur, quiz, tableau de bord, simulateur, carte mentale, frise, graphique interactif…) qui garde ses données, "
     "ouverte et testée avant livraison. brief = tout ce que l'utilisateur a demandé, en détail. Pour une page de présentation : create_webpage.",
     {"type": "object", "properties": {"name": S, "brief": S}, "required": ["name", "brief"]}),
    ("creation_edit", "Modifie une page ou une appli déjà créée (couleur, texte, fonction en plus, correction) sans la refaire. name vide = la dernière.",
     {"type": "object", "properties": {"changes": S, "name": S}, "required": ["changes"]}),
    ("creation_undo", "Annule la dernière modification d'une page ou d'une appli créée. name vide = la dernière.", {"type": "object", "properties": {"name": S}}),
    ("creations_list", "Liste les dernières créations de Jarvis (applis, sites, images, vidéos, documents, 3D).", {"type": "object", "properties": {}}),
]
FUNCS = {"create_app": create_app, "creation_edit": creation_edit, "creation_undo": creation_undo, "creations_list": creations_list}
