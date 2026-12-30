"""Outils PDF et QR code, locaux et gratuits.

pdf_tool : fusionner, découper, extraire des pages, pivoter, compresser, protéger par mot de passe, retirer un mot de passe connu,
images → PDF (scans, photos de documents), PDF → images, nombre de pages.
qr_code : QR code PNG (lien, texte, Wi-Fi, contact) dans Documents\\Jarvis\\Images.
Les originaux ne sont jamais modifiés.
"""
import os, pathlib, re, time

ROOT = pathlib.Path.home() / "Documents" / "Jarvis"


def _p(s):
    return pathlib.Path(os.path.expandvars(os.path.expanduser(s.strip().strip('"'))))


def _pages(spec, n):
    """« 1-3,5 » → [0,1,2,4] (pages humaines à partir de 1)."""
    out = []
    for part in (spec or "").replace(" ", "").split(","):
        if not part:
            continue
        a, _, b = part.partition("-")
        a = int(a) if a else 1
        b = int(b) if b else (n if _ else a)
        out += [i - 1 for i in range(a, b + 1) if 1 <= i <= n]
    return out


def _out(name, ext=".pdf"):
    d = ROOT / "PDF"
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{name}-{time.strftime('%H%M%S')}{ext}"


def pdf_tool(action: str, files: str, value: str = ""):
    from pypdf import PdfReader, PdfWriter
    paths = [_p(f) for f in files.split("|") if f.strip()]
    missing = [str(p) for p in paths if not p.exists()]
    if not paths or missing:
        return f"Fichier introuvable : {', '.join(missing) or '(aucun)'}. Sépare plusieurs fichiers par « | »."
    a, v = action.lower().strip(), (value or "").strip()
    first = paths[0]
    w = PdfWriter()
    if a in ("fusionner", "merge"):
        for p in paths:
            for pg in PdfReader(p).pages:
                w.add_page(pg)
        out = _out(f"{first.stem}-fusion")
    elif a in ("extraire", "extract", "garder"):
        r = PdfReader(first)
        for i in _pages(v, len(r.pages)):
            w.add_page(r.pages[i])
        out = _out(f"{first.stem}-p{v.replace(',', '_')}")
    elif a in ("supprimer", "retirer", "delete"):
        r = PdfReader(first)
        drop = set(_pages(v, len(r.pages)))
        for i, pg in enumerate(r.pages):
            if i not in drop:
                w.add_page(pg)
        out = _out(f"{first.stem}-sans-p{v.replace(',', '_')}")
    elif a in ("decouper", "découper", "split"):
        r, made = PdfReader(first), []
        for i, pg in enumerate(r.pages):
            one = PdfWriter(); one.add_page(pg)
            o = _out(f"{first.stem}-page{i + 1}")
            with open(o, "wb") as f:
                one.write(f)
            made.append(o.name)
        return f"{len(made)} fichiers créés dans {ROOT / 'PDF'} : {', '.join(made[:10])}{'…' if len(made) > 10 else ''}"
    elif a in ("pivoter", "rotate"):
        for pg in PdfReader(first).pages:
            w.add_page(pg.rotate(int(v or 90)))
        out = _out(f"{first.stem}-pivote")
    elif a in ("compresser", "compress"):
        for pg in PdfReader(first).pages:
            w.add_page(pg)
        for pg in w.pages:
            pg.compress_content_streams()
        try:
            w.compress_identical_objects(remove_identicals=True, remove_orphans=True)
        except Exception:
            pass
        for pg in w.pages:   # images lourdes recompressées en JPEG
            try:
                for im in pg.images:
                    if len(im.data) > 150_000:
                        im.replace(im.image.convert("RGB"), quality=70)
            except Exception:
                pass
        out = _out(f"{first.stem}-compresse")
    elif a in ("proteger", "protéger", "chiffrer", "encrypt"):
        if not v:
            return "Donne le mot de passe (value)."
        for pg in PdfReader(first).pages:
            w.add_page(pg)
        try:
            w.encrypt(v, algorithm="AES-256")
        except Exception:   # bibliothèque cryptography absente : chiffrement standard
            w.encrypt(v)
        out = _out(f"{first.stem}-protege")
    elif a in ("deverrouiller", "déverrouiller", "decrypt"):
        r = PdfReader(first)
        if r.is_encrypted and not r.decrypt(v):
            return "Mot de passe incorrect."
        for pg in r.pages:
            w.add_page(pg)
        out = _out(f"{first.stem}-ouvert")
    elif a in ("images", "images_vers_pdf", "scan", "photos"):
        from PIL import Image, ImageOps
        ims = [ImageOps.exif_transpose(Image.open(p)).convert("RGB") for p in paths]
        out = _out(f"{first.stem}-scan")
        ims[0].save(out, save_all=True, append_images=ims[1:], resolution=150)
        return f"PDF créé : {out} ({len(ims)} page(s))"
    elif a in ("vers_images", "en_images", "to_images"):
        import devices
        fitz = devices._need("fitz", "pymupdf")
        doc, made = fitz.open(first), []
        for i, pg in enumerate(doc):
            o = _out(f"{first.stem}-page{i + 1}", ".png")
            pg.get_pixmap(dpi=int(v or 150)).save(o)
            made.append(o.name)
        return f"{len(made)} image(s) créée(s) dans {ROOT / 'PDF'}."
    elif a in ("pages", "infos", "info"):
        r = PdfReader(first)
        return f"{first.name} : {len(r.pages)} page(s), {first.stat().st_size // 1024} Ko{', protégé' if r.is_encrypted else ''}."
    else:
        return ("Actions : fusionner (a.pdf|b.pdf), extraire (value=1-3,5), supprimer (pages), decouper, pivoter (90), compresser, "
                "proteger (mot de passe), deverrouiller (mot de passe), images (photos → PDF), vers_images, pages.")
    with open(out, "wb") as f:
        w.write(f)
    return f"PDF créé : {out} ({len(w.pages)} page(s), {out.stat().st_size // 1024} Ko)\n(lien téléphone : /api/doc/PDF/{out.name})"


PROTEGE = re.compile(r"^\s*(?:jarvis[, ]+)?(?:peux[- ]tu )?(?:prot[èe]ge[rz]?|verrouille[rz]?|mets un mot de passe (?:sur|à|a))\s+(?:(?:le|mon|ce|la|ma)\s+)?(?:(?:pdf|document|fichier)\s+)?(.{3,80}?)(?:\s+(?:avec|par) un mot de passe)?\s*[.!?]*$", re.I)


def proteger_demande(message):
    """« Protège le PDF contrat » : copie chiffrée, mot de passe créé ici, jamais montré à une IA ni gardé."""
    t = re.sub(r"^\s*\[[^\]]*\]\s*", "", message or "").strip()
    m = PROTEGE.match(t)
    if not m or not re.search(r"(?i)\bpdf\b|mot de passe", t) or re.search(r"(?i)\b(?:comment|etsy|puis|et)\b", t):
        return None
    import pctools, tools
    nom = re.sub(r"(?i)\.pdf$", "", m[1].strip("«»\"' "))
    if re.search(r"[\\/]", nom):
        p = tools._path(nom + ".pdf")
    else:
        L = [x for x in tools.find_files(nom, ext="pdf", limit=5).splitlines()[1:] if x.strip()]
        p = pathlib.Path(L[0]) if L else None
    if not p or not p.is_file():
        return f"Je ne trouve pas le PDF « {nom} »."
    from pypdf import PdfReader
    if PdfReader(p).is_encrypted:
        return f"« {p.name} » a déjà un mot de passe."
    mdp = pctools.password_generate(4, "phrase").split(" (")[0]
    r = pdf_tool("proteger", str(p), mdp)
    if not r.startswith("PDF créé"):
        return r
    out = r.split(" : ", 1)[1].split(".pdf")[0] + ".pdf"
    return (f"Copie protégée : « {pathlib.Path(out).name} », dans « Fichiers de Jarvis », dossier PDF.\nMot de passe, à noter maintenant : {mdp} (phrase de passe, non enregistrée)\n"
            "Donnez-le à l'autre personne par un autre moyen que le fichier : PDF par mail, mot de passe par SMS. L'original reste sans mot de passe.")


def qr_code(content: str, kind: str = "lien", name: str = ""):
    import devices
    qrcode = devices._need("qrcode", "qrcode")
    k = (kind or "lien").lower()
    data = content
    if k == "wifi":   # content = « nom du réseau | mot de passe »
        ssid, _, pwd = content.partition("|")
        data = f"WIFI:T:WPA;S:{ssid.strip()};P:{pwd.strip()};;"
    elif k == "contact":   # content = « Nom | téléphone | email »
        f = [x.strip() for x in content.split("|")] + ["", "", ""]
        data = f"BEGIN:VCARD\nVERSION:3.0\nFN:{f[0]}\nTEL:{f[1]}\nEMAIL:{f[2]}\nEND:VCARD"
    q = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=12, border=3)
    q.add_data(data); q.make(fit=True)
    d = ROOT / "Images"; d.mkdir(parents=True, exist_ok=True)
    import creator
    out = d / f"qr-{creator._slug(name or (k if k in ("wifi", "contact") else content))[:30]}-{time.strftime('%H%M%S')}.png"
    q.make_image(fill_color="black", back_color="white").save(out)
    return f"QR code créé : {out}\n(lien téléphone : /api/doc/Images/{out.name})"


S = {"type": "string"}
SPECS = [
    ("pdf_tool", "Outils PDF : fusionner, extraire/supprimer des pages (value=1-3,5), decouper, pivoter, compresser, proteger/deverrouiller "
     "(value=mot de passe), images (photos de documents → PDF), vers_images, pages. files = chemins séparés par « | ».",
     {"type": "object", "properties": {"action": S, "files": S, "value": S}, "required": ["action", "files"]}),
    ("qr_code", "Crée un QR code PNG. kind = lien | texte | wifi (content=« réseau | mot de passe ») | contact (« Nom | tél | email »).",
     {"type": "object", "properties": {"content": S, "kind": S, "name": S}, "required": ["content"]}),
]
FUNCS = {"pdf_tool": pdf_tool, "qr_code": qr_code}
DANGEROUS = set()
