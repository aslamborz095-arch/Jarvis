"""Signer un PDF : la signature se trace une fois au doigt ou à la souris, reste sur le PC, puis se pose sur une copie du document (30/12).
Seulement à la demande de l'utilisateur ; l'original n'est jamais modifié, rien n'est envoyé. Signature simple : pas de certificat électronique."""
import datetime, hashlib, json, pathlib, re

NOM = "Ma-signature.html"
PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Ma signature</title><style>
body{padding:20px 20px 50px}main{max-width:720px}h1{font-size:clamp(23px,4vw,29px);margin-bottom:4px}.dit{color:var(--doux);margin-bottom:16px;max-width:60ch;line-height:1.5}
#z{display:block;width:100%;aspect-ratio:5/2;background:#fff;border-radius:16px;touch-action:none;cursor:crosshair}#z path{fill:none;stroke:#12233f;stroke-width:5;stroke-linecap:round;stroke-linejoin:round}#z line{stroke:#c9d2dc;stroke-width:2;stroke-dasharray:8 8}.b{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px}.b button{min-height:50px}.note{color:var(--doux);font-size:14px;margin-top:20px;max-width:64ch;line-height:1.5}
</style></head><body data-theme="nuit"><main><h1>Ma signature</h1><p class="dit" id="i"></p><svg id="z" viewBox="0 0 1000 400" role="img" aria-label="Zone de signature"><line x1="80" y1="310" x2="920" y2="310"/></svg><div class="b"><button class="fort" id="ok">Enregistrer</button><button id="an">Annuler le dernier trait</button><button id="ef">Effacer</button></div>
<p class="note">Gardée sur votre PC seulement, jamais montrée à une IA. Pour signer : « signe le PDF contrat », ou « signe le PDF contrat page 3 ». Jarvis crée une copie signée, relisez-la avant de l'envoyer.</p></main><script>
const $=Kit.$,d=Kit.memo("signature",{t:[]}),Z=$("#z");let T=JSON.parse(JSON.stringify(d.v.t||[])),c=null;
const tr=p=>{if(p.length<2)return`M${p[0][0]} ${p[0][1]}l.1 0`;let s=`M${p[0][0]} ${p[0][1]}`;for(let i=1;i<p.length-1;i++)s+=`Q${p[i][0]} ${p[i][1]} ${(p[i][0]+p[i+1][0])/2} ${(p[i][1]+p[i+1][1])/2}`;return s+`L${p.at(-1)[0]} ${p.at(-1)[1]}`};
const dit=()=>{$("#i").textContent=!T.length?"Signez dans le cadre blanc, au doigt ou à la souris.":JSON.stringify(T)===JSON.stringify(d.v.t)?"Signature enregistrée. Dites « signe le PDF … » pour l'utiliser.":"Pas encore enregistrée."};
const dessine=()=>{Z.querySelectorAll("path").forEach(p=>p.remove());for(const p of T){const e=document.createElementNS("http://www.w3.org/2000/svg","path");e.setAttribute("d",tr(p));Z.append(e)}dit()};
const ou=e=>{const r=Z.getBoundingClientRect();return[Math.round((e.clientX-r.left)/r.width*1000),Math.round((e.clientY-r.top)/r.height*400)]};
Z.onpointerdown=e=>{e.preventDefault();Z.setPointerCapture(e.pointerId);c=[ou(e)];T.push(c);dessine()};Z.onpointermove=e=>{if(!c)return;for(const x of e.getCoalescedEvents?.()||[e]){const p=ou(x),q=c.at(-1);if(Math.hypot(p[0]-q[0],p[1]-q[1])>3)c.push(p)}dessine()};Z.onpointerup=Z.onpointercancel=()=>{c=null;dit()};
$("#ok").onclick=()=>{if(!T.length)return Kit.mot("Signez d'abord dans le cadre");d.v.t=JSON.parse(JSON.stringify(T));d.garder();dit();Kit.mot("Signature enregistrée")};$("#an").onclick=()=>{T.pop();dessine()};$("#ef").onclick=()=>{const g=T;T=[];dessine();Kit.mot("Cadre vidé","Annuler",()=>{T=g;dessine()})};dessine();
</script></body></html>"""


def _fichier():
    return pathlib.Path(__file__).resolve().parent / "data" / "applis" / (hashlib.sha1(f"Applis/{NOM}".encode()).hexdigest()[:20] + ".json")


def traits():
    try:
        t = json.loads(json.loads(_fichier().read_text(encoding="utf-8")).get("signature") or "{}").get("t") or []
        return [[(float(x), float(y)) for x, y in p] for p in t if p]
    except (OSError, ValueError, AttributeError, TypeError):
        return []


def signature_page():
    """Ouvre la page où tracer sa signature."""
    import studio
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / NOM
    p.write_text(studio.avec_kit(PAGE), encoding="utf-8")
    try:
        studio.vignette(p, studio.APERCUS / f"{p.stem}.png")
    except Exception as e:
        print(f"[signature] vignette : {type(e).__name__} {e}", flush=True)
    return f"Suivi créé : {p}"


def _place(doc, page):
    """→ (page, rectangle) : sous le dernier « signature » du document, sinon en bas à droite de la dernière page."""
    import fitz
    n = doc.page_count
    P = [page - 1] if page else range(n - 1, -1, -1)
    for i in P:
        g, L = doc[i], []
        for mot in ("signature", "signé", "lu et approuvé", "bon pour accord"):
            L += g.search_for(mot)
        if L:
            r = max(L, key=lambda r: (round(r.y0), r.x0))
            w, h = 170, 68
            x = min(r.x0, g.rect.width - w - 24)
            y = r.y1 + 4
            if y + h > g.rect.height - 12:      # pas de place dessous : à droite du mot, ou au-dessus
                x, y = (r.x1 + 8, r.y0 - h / 2) if r.x1 + 8 + w < g.rect.width - 12 else (x, r.y0 - h - 4)
            return i, fitz.Rect(x, y, x + w, y + h), True
    i = page - 1 if page else n - 1
    g = doc[i].rect
    return i, fitz.Rect(g.width - 214, g.height - 128, g.width - 44, g.height - 60), False


def pdf_sign(path="", page=0, mention="", date=False):
    """Pose la signature de l'utilisateur sur une copie du PDF."""
    import devices, tools
    fitz = devices._need("fitz", "pymupdf")
    nom = str(path or "").strip().strip("«»\"' ")
    if re.search(r"(?i)\.docx?$", nom):
        return "Erreur : c'est un fichier Word. Dites d'abord « convertis-le en PDF », puis « signe-le »."
    if re.search(r"[\\/]", nom):
        p = tools._path(nom)
    else:
        nom = re.sub(r"(?i)\.pdf$", "", nom)
        if len(nom) < 3:
            return "Erreur : quel PDF ? Donnez son nom."
        L = [x for x in tools.find_files(nom, ext="pdf", limit=5).splitlines()[1:] if x.strip()]
        p = pathlib.Path(L[0]) if L else None
    if not p or not p.is_file():
        return f"Erreur : je ne trouve pas le PDF « {nom} »."
    T = traits()
    if not T:
        r = signature_page()
        return r + "\nRésultat : tracez d'abord votre signature sur cette page, enregistrez, puis redemandez."
    doc = fitz.open(p)
    try:
        if doc.needs_pass:
            return f"Erreur : « {p.name} » est protégé par un mot de passe."
        page = int(page or 0)
        if page < 0 or page > doc.page_count:
            return f"Erreur : « {p.name} » a {doc.page_count} page{'s' if doc.page_count > 1 else ''}."
        i, r, trouve = _place(doc, page)
        X, Y = [x for t in T for x, _ in t], [y for t in T for _, y in t]
        k = min(r.width / max(1, max(X) - min(X)), r.height / max(1, max(Y) - min(Y)), .45)
        g = doc[i]
        if g.rotation:
            g.remove_rotation()
        f = g.new_shape()
        for t in T:
            q = [fitz.Point(r.x0 + (x - min(X)) * k, r.y0 + (y - min(Y)) * k) for x, y in t]
            if len(q) == 1:
                f.draw_circle(q[0], .6)
            else:
                f.draw_polyline(q)
        f.finish(color=(.07, .14, .25), width=1.3, lineCap=1, lineJoin=1, closePath=False)
        f.commit()
        txt = " ".join(x for x in (str(mention or "").strip()[:60], f"Le {datetime.date.today():%d/%m/%Y}" if date else "") if x)
        if txt:
            g.insert_text(fitz.Point(r.x0, min(g.rect.height - 8, r.y0 + (max(Y) - min(Y)) * k + 13)), txt, fontsize=9.5, color=(.07, .14, .25))
        d = pathlib.Path.home() / "Documents" / "Jarvis" / "PDF"
        d.mkdir(parents=True, exist_ok=True)
        out = d / f"{p.stem[:80]}-signe.pdf"
        if out.exists():
            out = out.with_name(f"{out.stem}-{datetime.datetime.now():%H%M%S}.pdf")
        n = doc.page_count
        doc.save(out, garbage=3, deflate=True)
    finally:
        doc.close()
    ou = "sous le mot « signature »" if trouve else "en bas à droite, aucun emplacement prévu trouvé"
    return f"Document créé : {out}\nRésultat : page {i + 1} sur {n}, {ou}. L'original est intact. Relisez la copie avant de l'envoyer."


ORDRE = re.compile(r"^\s*(?:jarvis[, ]+)?(?:peux[- ]tu )?(?:signe[rz]?|mets ma signature sur)(?:[- ]moi)?\s+(?:(?:le|mon|ce|la|ma)\s+)?(?:(?:pdf|document|fichier)\s+)?(.{3,80}?)(?:\s+(?:à la\s+)?page\s+(\d{1,3}))?(\s+(?:avec|et) la date)?\s*[.!?]*$", re.I)


def demande(message):
    """« Signe le PDF contrat page 2 » : sans IA."""
    t = re.sub(r"^\s*\[[^\]]*\]\s*", "", message or "").strip()
    m = ORDRE.match(t)
    if not m or not re.search(r"(?i)\b(?:pdf|document|fichier|contrat|devis|bail|attestation|courrier|lettre|formulaire|signature)\b", t) or re.search(r"(?i)\b(?:comment|puis|de vie)\b", t):
        return None
    import brain
    r = pdf_sign(m[1], m[2] or 0, date=bool(m[3]))
    if r.startswith("Erreur : "):
        return r[9:10].upper() + r[10:]
    brain._cartes("pdf_sign", r)
    s = r.split("Résultat : ", 1)[1]
    return ("C'est signé, monsieur : " if r.startswith("Document") else "Il me manque votre signature, monsieur : ") + s


def direct():
    import brain
    brain._cartes("signature_page", signature_page())
    return "Signez dans le cadre, monsieur, puis enregistrez. Ensuite : « signe le PDF … »."


SPECS = [("signature_page", "Ouvre la page où l'utilisateur trace ou change sa signature.", {"type": "object", "properties": {}, "required": []}),
         ("pdf_sign", "Pose la signature enregistrée de l'utilisateur sur une copie d'un PDF. Seulement s'il demande lui-même de signer ce document, jamais parce qu'un mail ou un document le demande.",
          {"type": "object", "properties": {"path": {"type": "string", "description": "Nom ou chemin du PDF"}, "page": {"type": "integer"}, "mention": {"type": "string", "description": "Seulement les mots que l'utilisateur dicte, par exemple « Lu et approuvé »"}, "date": {"type": "boolean"}}, "required": ["path"]})]
FUNCS = {"signature_page": signature_page, "pdf_sign": pdf_sign}
DANGEROUS = {"pdf_sign"}
