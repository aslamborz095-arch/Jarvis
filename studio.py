"""Atelier de création : applis interactives, retouche de ce qui a déjà été créé, et contrôle réel avant livraison.

create_app      : jeu, outil, calculateur, tableau de bord… en un seul fichier HTML, données gardées sur l'appareil.
creation_edit   : modifie une création existante (par petits remplacements), l'ancienne version est gardée.
creation_undo   : revient à la version d'avant.
finition(html)  : ouvre la page dans Edge ou Chrome sans fenêtre, clique partout, relève les erreurs, la regarde
                  (vision), fait corriger, puis garde la meilleure version. Rien n'est livré sans avoir été ouvert.
"""
import html as _h, json, os, pathlib, re, shutil, subprocess, tempfile, threading, time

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

KIT = """Un socle déjà testé est injecté dans la page (ne le réécris pas, ne le redéfinis pas) : une feuille de style complète et l'objet global Kit.
THÈME, sur <body data-theme="…"> : nuit (sombre bleuté), papier (chaud, titres à empattement), sport (noir et citron), acier (clair, professionnel), corail (vif, arrondi), foret (sombre vert) ; sans attribut : clair naturel. Choisis selon le sujet.
Variables CSS : --fond --carte --encre --doux --trait --accent --sur (texte sur accent) --second --rouge --vert --r. Utilise-les pour toute couleur, même dans un canvas (j.couleur("--accent")).
CLASSES : .page (conteneur) .entete (titre à gauche, actions à droite) .chiffres .carte .grille (style="--min:260px") .deux (2/3 + 1/3) .rang .pousse .onglets .liste .etat (vert|rouge|second) .vide .jauge>i .defile .doux ; button.fort (action principale) button.nu (discret).
JAVASCRIPT :
- const d = Kit.memo("cle", valeurInitiale) → d.v (données), d.garder() enregistre et relance les affichages, d.change(v => {{…tout redessiner…}})
- Kit.fiche(titre, [{{nom,label,type:"text|number|date|time|long|checkbox",options:[…],choix:[suggestions],requis:1,demi:1,min,pas,placeholder,defaut}}], valeurs|null, v => {{…}}, "Bouton") : fenêtre de saisie pour créer ET modifier
- Kit.liste("#ou", items, x => ({{titre,detail,droite,etat:["Payée","vert"],actions:{{Modifier:()=>…,Supprimer:()=>…}}}}), {{titre,texte,bouton,faire}}) ; Kit.chiffres("#ou", [["Total du mois","120 €",true],…]) ; Kit.onglets("#ou", ["A","B"], nom => {{…}})
- Kit.mot("Supprimé", "Annuler", () => …) message bref ; Kit.demander(question, faire, "Bouton") confirmation
- Kit.barres / Kit.courbe / Kit.anneau("#ou", [["janv.",120],…], Kit.euro) ; Kit.euro(n) Kit.nombre(n) Kit.date("2026-12-27") Kit.auj() Kit.mois() ; Kit.csv("nom.csv", [[…],…]) ; Kit.son(hz, ms) ; Kit.esc(texte) obligatoire avant tout innerHTML
- const j = Kit.jeu("#ou", {{l:480,h:640,maj(dt,j){{}},dessin(ctx,j){{}},touche(t,j){{}},appui(x,y,j){{}}}}) : t = gauche|droite|haut|bas|espace|entree (clavier et glissé du doigt), j.touches.has("gauche"), j.souris, j.go(), j.stop(), j.pause()
Écris seulement ce qui est propre à cette appli : structure, CSS particulier, logique. Mets le script en fin de body."""

RELECTURE = """Demande de l'utilisateur : {b}

Voici le code de l'application (le socle Kit est injecté ailleurs et fonctionne) :
{html}

Compare point par point. Liste seulement ce que l'utilisateur a demandé et qui manque ou ne marche pas, puis toute valeur inventée visible au premier lancement (score, total ou historique déjà rempli), puis les bogues certains de logique (calcul faux, donnée perdue, bouton sans effet).
Réponds RAS si tout y est, sinon une ligne par problème, 6 au plus, précise."""

APP = """Tu es à la fois développeur et designer d'applications. Crée « {t} », une application web qui marche vraiment.
{r}
{g}
{k}
Reprends d'abord chaque élément cité dans la demande : aucun ne doit manquer. Puis choisis les 4 à 7 fonctions qui rendent l'outil vraiment utile (saisie rapide, modification, suppression avec annulation, tri ou filtre, bilan chiffré,
export si pertinent). Pour un jeu : seulement le jeu (pas de tableau de bord, d'export ni de saisie manuelle), visible en entier sans défiler ; boucle fluide (requestAnimationFrame), score, meilleur score gardé, difficulté qui monte, pause, commandes clavier ET tactiles, écran de fin.
Textes en français, titre compris. AU PREMIER LANCEMENT tout est à zéro : scores, records, totaux, compteurs, historique vides (jamais « Meilleur score 1 450 » avant la première partie). N'invente aucun chiffre, aucun nom ni aucun avis : les données viennent de l'utilisateur. Un exemple de démonstration est permis seulement s'il est annoncé comme exemple et effaçable.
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
const r={debord:large(),texte:(document.body.innerText||'').trim().length,dessin:document.querySelectorAll('canvas,svg').length,clics:0,coupable:'',ecrase:'',coupe:'',large:innerWidth};
for(const e of document.querySelectorAll('body *')){const x=[...e.childNodes].filter(y=>y.nodeType===3).map(y=>y.data.trim()).join('');if(x.length<3||e.closest('script,style,defs'))continue;const g=document.createRange();g.selectNodeContents(e);const b=e.closest('svg')?e.getBoundingClientRect():g.getBoundingClientRect();if(b.width&&(b.right>innerWidth+3||b.bottom>innerHeight+3||b.left<-3||b.top<-3)){r.coupe=x.slice(0,50);break}}
for(const e of document.querySelectorAll('body *')){const x=[...e.childNodes].filter(y=>y.nodeType===3).map(y=>y.data.trim()).join('');if(x.length<9||e.closest('script,style,svg'))continue;const b=e.getBoundingClientRect();if(b.width>0&&b.width<34&&b.height>90){r.ecrase=x.slice(0,40);break}}
if(r.debord>4)for(const e of document.querySelectorAll('body *')){const b=e.getBoundingClientRect();if(b.right>innerWidth+4&&b.width>40){r.coupable=(e.tagName+(e.id?'#'+e.id:'')+(e.classList[0]?'.'+e.classList[0]:'')).toLowerCase();break}}
for(const i of document.querySelectorAll('input:not([type=file]):not([type=checkbox]):not([type=radio]),textarea')){try{i.value=i.type==='date'?'2026-12-27':i.type==='time'?'12:00':i.type==='color'?'#335577':/number|range/.test(i.type)?'12':'Essai';i.dispatchEvent(new Event('input',{bubbles:true}));i.dispatchEvent(new Event('change',{bubbles:true}))}catch(x){}}
for(const b of [...document.querySelectorAll('button,[role=button],input[type=submit]')].slice(0,40)){try{b.click();r.clics++}catch(x){n(x.message)}}
setTimeout(()=>{r.erreurs=E;r.fin=(document.body.innerText||'').trim().length;parent.postMessage({sonde:r},'*')},900)},500))})()</script>"""


def _llm(p, tokens, fast=False):
    """Longue création : réponse en flux avec le meilleur modèle libre. Avant : coupé à 45 s, un petit modèle finissait le travail (5 Ko, champ oublié)."""
    import creator, providers
    if tokens < 7000 or fast:
        return creator._llm(p, tokens, fast)
    n, vu = [0], [0.0]

    def on(x):
        n[0] += len(x)
        if time.time() - vu[0] > 2:
            vu[0] = time.time()
            _etape(f"ÉCRITURE {n[0] // 1000 + 1} KO")
    rang = {"top": 0, "mid": 1, "fast": 2}
    providers.LONG.on = True
    try:
        for f in sorted(providers.available(), key=lambda f: (f["id"] != "gemini", rang.get(providers.PRESETS.get(f["id"], {}).get("tier"), 1))):
            try:
                n[0] = 0
                m = providers.call(f, [{"role": "user", "content": p}], None, max_tokens=tokens, on_delta=on, fort=True)
                if m.get("content"):
                    print(f"[studio] {f['id']} {providers.ACTIVE.get(f['id'], '')} : {len(m['content'])} caractères", flush=True)
                    return m["content"].strip()
            except providers.ProviderError as e:
                print(f"[studio] {f['id']} : {str(e)[:160]}", flush=True)
                if e.status != 413:
                    providers.cool(e)
    finally:
        providers.LONG.on = False
    return creator._llm(p, tokens, fast)


def avec_kit(html):
    """Injecte le socle (socle/kit.css, kit.js) dans la page : elle reste un fichier unique qui marche partout."""
    d = pathlib.Path(__file__).parent / "socle"
    bloc = (f'<style id="kit-css">{(d / "kit.css").read_text(encoding="utf-8")}</style>\n<script id="kit-js">{(d / "kit.js").read_text(encoding="utf-8")}</script>\n')
    html = sans_kit(html)
    return re.sub(r"(?is)(<head[^>]*>(?:\s*<meta[^>]*>|\s*<title>.*?</title>)*)", lambda m: m.group(1) + "\n" + bloc, html, count=1) if re.search(r"(?i)<head", html) else bloc + html


def sans_kit(html):
    return re.sub(r'(?s)\n?<style id="kit-css">.*?</style>\n<script id="kit-js">.*?</script>\n', "", html)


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
        try:
            p.wait(10)
        except subprocess.TimeoutExpired:
            pass
        raise


def essai(html, capture=None, tailles=((390, 844), (1100, 844)), fixe=False):
    """Ouvre la page (largeur téléphone), clique partout. Renvoie la liste des défauts, ou None si aucun navigateur. capture : image PNG (1280 px de large)."""
    nav = navigateur()
    if not nav:
        return None
    d = pathlib.Path(tempfile.mkdtemp(prefix="jarvis-essai-"))
    try:
        sonde = re.sub(r"(?i)(<head[^>]*>)", lambda m: m.group(1) + SONDE, html, count=1) if re.search(r"(?i)<head", html) else SONDE + html
        cadre = ("<!DOCTYPE html><meta charset=utf-8><pre id=rapport>rien</pre><script>const R=[];addEventListener('message',e=>{if(e.data&&e.data.sonde){R.push(e.data.sonde);document.getElementById('rapport').textContent=JSON.stringify(R)}})</script>"
                 + "".join(f'<iframe style="width:{l}px;height:{h}px;border:0" srcdoc="{_h.escape(sonde, quote=True)}"></iframe>' for l, h in tailles))      # téléphone et ordinateur
        (d / "essai.html").write_text(cadre, encoding="utf-8")
        dom = _ouvre(nav, d, f"--window-size={max(1000, tailles[-1][0])},1000", "--virtual-time-budget=9000", "--dump-dom", (d / "essai.html").as_uri())
        m = re.search(r'(?s)<pre id="?rapport"?>(.*?)</pre>', dom)
        r = json.loads(_h.unescape(m.group(1))) if m and m.group(1).strip().startswith("[") else None
        out = []
        if r is None:
            if m:
                out.append("la page ne finit pas de se charger (boucle sans fin ou script bloquant)")
        else:
            for r in sorted(r, key=lambda r: r["large"]):
                ou = f"sur {'téléphone' if r['large'] < 500 else 'ordinateur'} ({r['large']} px)"
                src = sonde.split("\n")
                for x in r.get("erreurs", []):
                    n = re.search(r"\(ligne (\d+)\)", x)
                    extrait = src[int(n[1]) - 1].strip()[:140] if n and 0 < int(n[1]) <= len(src) else ""
                    out.append("erreur JavaScript : " + x + (f" ; ligne en cause : {extrait}" if extrait else ""))
                if r["debord"] > 4:
                    out.append(f"{ou} la page déborde de {r['debord']} px en largeur" + (f", à cause de {r['coupable']}" if r["coupable"] else ""))
                if fixe and r["coupe"]:
                    out.append(f"un texte sort de la zone visible : « {r['coupe']} »")
                if r["ecrase"]:
                    out.append(f"{ou} un texte est écrasé, une lettre par ligne : « {r['ecrase']} »")
                if r["texte"] < 40 and not r["dessin"]:
                    out.append("la page est vide au démarrage")
            out = list(dict.fromkeys(out))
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
    """Retouche d'une page ; le socle est retiré pendant le travail de l'IA, puis remis."""
    if 'id="kit-js"' in html:
        nu = sans_kit(html)
        neuf = modifier(nu, quoi + "\n(La page utilise le socle Kit, injecté ailleurs : " + KIT.replace("{{", "{").replace("}}", "}") + ")")
        return html if neuf == nu else avec_kit(neuf)
    import creator
    rep = _llm(RETOUCHE.format(quoi=quoi, html=html[:90000]), 9000)
    neuf, n = _appliquer(html, rep)
    if n and creator._html(neuf):
        return neuf
    entier = creator._html(rep) if not n and "<<<<" not in rep else ""      # l'IA a rendu toute la page : on la prend au lieu de recommencer (2 min perdues le 27/12)
    if len(entier) > len(html) * 0.5:
        return entier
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


def _bloc(js, i):
    """Position juste après l'accolade qui ferme celle ouverte en i ; chaînes, gabarits et commentaires sautés."""
    n, k, pile = 0, i, []
    while k < len(js):
        c = js[k]
        if pile and pile[-1] == "`":
            if c == "\\":
                k += 1
            elif c == "`":
                pile.pop()
            elif js.startswith("${", k):
                pile.append(n); n += 1; k += 1
        elif c in "\"'":
            k += 1
            while k < len(js) and js[k] != c and js[k] != "\n":
                k += 2 if js[k] == "\\" else 1
        elif c == "`":
            pile.append("`")
        elif js.startswith("//", k):
            k = js.find("\n", k)
            if k < 0:
                return -1
        elif js.startswith("/*", k):
            k = js.find("*/", k) + 1
            if k < 1:
                return -1
        elif c == "/" and re.search(r"[(,=:\[!&|?{};]\s*$", js[max(0, k - 12):k]):      # expression régulière
            k += 1
            while k < len(js) and js[k] not in "/\n":
                k += 2 if js[k] == "\\" else 1
        elif c == "{":
            n += 1
        elif c == "}":
            n -= 1
            if pile and pile[-1] == n:
                pile.pop()
            elif n == 0:
                return k + 1
        k += 1
    return -1


def sans_kit_refait(html):
    """L'IA réécrit parfois l'objet Kit dans sa page : il masque le vrai, puis une retouche l'ampute et plus rien ne démarre (28/12)."""
    for _ in range(3):
        m = re.search(r"(?:(?:const|let|var)\s+|window\.)Kit\s*=\s*(?:window\.Kit\s*\|\|\s*)?\{", html)
        f = _bloc(html, m.end() - 1) if m else -1
        if f < 0:
            break
        html = html[:m.start()] + re.sub(r"\A\s*;", "", html[f:])
    return html


def _propre(html):
    return re.sub(r'(?is)<(script|link|img|iframe)[^>]+(?:src|href)="(?:https?:)?//[^"]+"[^>]*>(\s*</\1>)?', "", html)


def _nouveau(dossier, titre):
    import creator
    dossier.mkdir(parents=True, exist_ok=True)
    p = dossier / f"{creator._slug(titre)}.html"
    return p if not p.exists() else dossier / f"{creator._slug(titre)}-{time.strftime('%H%M%S')}.html"


def create_app(name: str, brief: str):
    t0 = time.time()
    name = name.replace("_", " ").strip()
    _etape("CONCEPTION")
    html = _propre(_complet(APP.format(t=name, b=brief, r=REGLES, g=GOUT, k=KIT.format()), 20000))
    if not html:
        return "Appli impossible : l'IA n'a pas rendu de code complet (quota ?). Réessaie dans un moment."
    html = avec_kit(sans_kit_refait(html))
    _etape("RELECTURE")
    manque = _llm(RELECTURE.format(b=brief, html=sans_kit(html)[:60000]), 2500).strip()
    if manque and not re.match(r"\W*RAS\b", manque):
        html = modifier(html, "Corrige ces points relevés à la relecture :\n" + manque[:1500])
    p = _nouveau(APPS, name)
    html, bilan = finition(html, name, p.stem, regarder=time.time() - t0 < 150)      # IA lentes : pas de second tour, l'attente deviendrait pénible
    if "SyntaxError" in bilan:      # une page qui ne démarre pas : réécrite en entier, une fois
        _etape("RÉÉCRITURE")
        neuf = _propre(_complet(REFAIRE.format(quoi="Le script ne démarre pas (" + bilan[:300] + "). N'écris jamais l'objet Kit : il existe déjà. " + KIT.format(), html=sans_kit(html)[:60000]), 20000))
        if neuf:
            html, bilan = finition(avec_kit(sans_kit_refait(neuf)), name, p.stem, regarder=False)
    if "SyntaxError" in bilan:
        (APERCUS / f"{p.stem}.png").unlink(missing_ok=True)
        return "Appli impossible cette fois : le code écrit par l'IA ne démarre pas, même après correction. Rien n'a été gardé. Dis-le simplement et propose de réessayer."
    p.write_text(html, encoding="utf-8")
    return f"Appli créée : {p} ({max(1, len(html) // 1024)} Ko). {bilan} Pour la changer : creation_edit."


# ---------- Reprendre une création ----------
_VIGNETTES, _VIG_FIL = [], [None]


def vignette(page, png):
    """Photo d'un document pour la galerie, une à la fois, en arrière-plan."""
    if not navigateur() or (page, png) in _VIGNETTES:
        return
    _VIGNETTES.append((page, png))
    if _VIG_FIL[0] and _VIG_FIL[0].is_alive():
        return

    def go():
        import shutil, tempfile
        while _VIGNETTES:
            a, b = _VIGNETTES[0]
            d = pathlib.Path(tempfile.mkdtemp(prefix="jarvis-vig-"))
            try:
                src = a.read_text(encoding="utf-8")
                (d / "p.html").write_text(src if 'id="kit-css"' in src or '<style id=sombre>' in src else src.replace("</head>", "<style>@media screen{body{background:#fff!important;padding:0!important}main{border-radius:0!important}}</style></head>", 1), encoding="utf-8")
                _ouvre(navigateur(), d, "--window-size=860,575", f"--screenshot={d / 'p.png'}", (d / "p.html").as_uri(), limite=40)
                if (d / "p.png").is_file():
                    shutil.copyfile(d / "p.png", b)
            except Exception as e:
                print(f"[vignette] {type(e).__name__} {str(e)[:100]}", flush=True)
            finally:
                shutil.rmtree(d, ignore_errors=True)
                _VIGNETTES.pop(0)
    _VIG_FIL[0] = threading.Thread(target=go, daemon=True)
    _VIG_FIL[0].start()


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
                if c.get("page") and not c["apercu"] and len(_VIGNETTES) < 12:      # document créé avant les vignettes
                    vignette(APERCUS / c["page"], APERCUS / f"{f.name}.png")
                s = f.stat()
                if c["genre"] == "appli" and c["apercu"] and (APERCUS / c["apercu"]).stat().st_mtime < 1798452000 < time.time() and len(_VIGNETTES) < 12:      # vignettes blanches d'avant le 28/12, 11 h : refaites une fois
                    vignette(f, APERCUS / c["apercu"])
                out.append({**c, "date": s.st_mtime, "taille": s.st_size})
    return sorted(_sans_double(out), key=lambda x: -x["date"])[:limite]


def _sans_double(l):
    """Le PDF d'impression d'un visuel ne compte pas à part."""
    im = {(c["dossier"], pathlib.Path(c["nom"]).stem) for c in l if c["genre"] in ("image", "appli")}
    return [c for c in l if not (c["nom"].endswith(".pdf") and (c["dossier"], pathlib.Path(c["nom"]).stem) in im)]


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
    elif (APERCUS / f"{p.stem}.titre").is_file():      # le vrai titre, accents compris
        titre = (APERCUS / f"{p.stem}.titre").read_text(encoding="utf-8")[:80]
    maj = lambda x: x[:1].upper() + x[1:]
    return {"genre": g, "nom": p.name, "titre": titre or maj(re.sub(r"(-\d{6,8}(-\d{4,6})?| \d{4}-\d\d-\d\d \d{4})$", "", p.stem).replace(" - ", " : ").replace("-", " ").replace("_", " ").strip()) or p.name, "dossier": "_" if p.parent == ROOT else p.parent.name,
            "apercu": next((n for n in (f"{p.name}.png", f"{p.stem}.png") if (APERCUS / n).is_file()), ""), **next(({"page": n} for n in (f"{p.name}.html", f"{p.stem}.html") if ext in ("pptx", "docx", "pdf", "xlsx", "png") and (APERCUS / n).is_file()), {})}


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
    return _sans_double(out)[:6]


def trouver(name=""):
    from toolbox import plain
    fs = [f for d in (APPS, SITES, ROOT / ".sources") if d.is_dir() for f in d.glob("*.html")]
    mots = [w for w in re.findall(r"[a-z0-9]{3,}", plain(name)) if w not in ("page", "site", "appli", "application", "app", "jeu", "derniere", "dernier", "affiche", "flyer", "logo", "visuel", "carte", "banniere", "html", "mon", "les", "des")]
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
    if p.parent.name == ".sources":
        import visuel
        neuf, bilan = visuel._cadre(neuf, p.stem.rsplit(".", 1)[1]), ""
    else:
        neuf, bilan = finition(neuf, p.stem, p.stem, regarder=False)
    VERSIONS.mkdir(parents=True, exist_ok=True)
    (VERSIONS / f"{p.stem}.{time.strftime('%Y%m%d-%H%M%S')}.html").write_text(html, encoding="utf-8")
    for vieux in sorted(VERSIONS.glob(f"{p.stem}.2*.html"))[:-10]:
        vieux.unlink()
    p.write_text(neuf, encoding="utf-8")
    if p.parent.name == ".sources":
        return f"Visuel modifié : {visuel.refaire(p)}. L'ancienne version est gardée : creation_undo."
    return f"Page modifiée : {p}. {bilan} L'ancienne version est gardée : creation_undo."


def creation_undo(name: str = ""):
    p = trouver(name)
    vs = sorted(VERSIONS.glob(f"{p.stem}.2*.html")) if p else []
    if not vs:
        return "Aucune version précédente gardée."
    p.write_text(vs[-1].read_text(encoding="utf-8"), encoding="utf-8")
    vs[-1].unlink()
    if p.parent.name == ".sources":
        import visuel
        return f"Version précédente remise : {visuel.refaire(p)}"
    essai(p.read_text(encoding="utf-8"), APERCUS / f"{p.stem}.png")
    return f"Version précédente remise : {p}"


def creations_list():
    l = liste(12)
    return "Dernières créations :\n" + "\n".join(f"- {c['titre']} ({c['genre']}, {time.strftime('%d/%m', time.localtime(c['date']))})" for c in l) if l else "Rien de créé pour l'instant."


S = {"type": "string"}
SPECS = [
    ("create_app", "Crée une vraie application interactive (jeu, outil, calculateur, suivi, minuteur, quiz, tableau de bord, simulateur, graphique interactif…) qui garde ses données, "
     "ouverte et testée avant livraison. brief = tout ce que l'utilisateur a demandé, en détail. Pour une page de présentation : create_webpage.",
     {"type": "object", "properties": {"name": S, "brief": S}, "required": ["name", "brief"]}),
    ("creation_edit", "Modifie une page, une appli ou un visuel (affiche, logo…) déjà créé (couleur, texte, fonction en plus, correction) sans la refaire. name vide = la dernière.",
     {"type": "object", "properties": {"changes": S, "name": S}, "required": ["changes"]}),
    ("creation_undo", "Annule la dernière modification d'une page ou d'une appli créée. name vide = la dernière.", {"type": "object", "properties": {"name": S}}),
    ("creations_list", "Liste les dernières créations de Jarvis (applis, sites, images, vidéos, documents, 3D).", {"type": "object", "properties": {}}),
]
FUNCS = {"create_app": create_app, "creation_edit": creation_edit, "creation_undo": creation_undo, "creations_list": creations_list}
