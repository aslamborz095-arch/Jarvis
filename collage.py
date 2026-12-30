"""Collages de photos : avant / après, grille, bande. Calculé, sans IA, original jamais touché (30/12)."""
import itertools, math, pathlib, re, time

ROOT = pathlib.Path.home() / "Documents" / "Jarvis"
EXT = "jpg,jpeg,png,webp,bmp"
FORMATS = {"post": (1080, 1350), "carre": (1080, 1080), "story": (1080, 1920), "paysage": (1920, 1080), "etsy": (2000, 1600)}
FOND, MARGE = (12, 16, 20), 12


def _chemins(photos):
    """Noms ou chemins → fichiers. Renvoie (fichiers, premier nom introuvable)."""
    import tools
    out = []
    for n in photos:
        n = str(n).strip().strip("«»\"' ")
        p = tools._path(n) if re.search(r"[\\/]", n) else None
        if p is None:
            nom, _, ext = n.rpartition(".") if re.search(r"(?i)\.(?:jpe?g|png|webp|bmp)$", n) else (n, "", "")
            L = [x for x in tools.find_files(nom, ext=ext or EXT, limit=5).splitlines()[1:] if x.strip()]
            L = [x for x in L if pathlib.Path(x) not in out] or L
            p = pathlib.Path(L[0]) if L else None
        if not p or not p.is_file():
            return out, n
        out.append(p)
    return out, ""


def dernieres(n):
    """Les n dernières photos envoyées à Jarvis, de la plus ancienne à la plus récente."""
    d = ROOT / "Photos"
    L = sorted((f for f in d.glob("*.*") if f.suffix.lower().strip(".") in EXT.split(",")), key=lambda f: f.stat().st_mtime) if d.is_dir() else []
    return L[-n:]


def rangees(ratios, w, h, m=MARGE):
    """Découpe en rangées qui rogne le moins : [(x, y, l, h)] dans l'ordre des photos."""
    n, mieux = len(ratios), None
    for coupes in itertools.product((0, 1), repeat=n - 1):
        R, r = [], [ratios[0]]
        for c, a in zip(coupes, ratios[1:]):
            if c:
                R.append(r); r = [a]
            else:
                r.append(a)
        R.append(r)
        H = [(w - m * (len(r) + 1)) / sum(r) for r in R]
        libre = h - m * (len(R) + 1)
        k = libre / sum(H)
        cout = abs(math.log(k)) + .6 * math.log(max(H) / min(H)) + .04 * abs(len(R) - math.sqrt(n * h / w))
        if min(H) * k > 60 and (mieux is None or cout < mieux[0]):
            mieux = (cout, R, H, k)
    _, R, H, k = mieux
    out, y = [], m
    for i, (r, hh) in enumerate(zip(R, H)):
        x, ht = m, round(hh * k) if i < len(R) - 1 else h - m - y
        for j, a in enumerate(r):
            l = round((w - m * (len(r) + 1)) * a / sum(r)) if j < len(r) - 1 else w - m - x
            out.append((x, y, l, ht)); x += l + m
        y += ht + m
    return out


def _pastille(im, texte, x, y, taille):
    """Mot blanc sur pastille sombre, lisible sur toute photo."""
    from PIL import Image, ImageDraw
    from imagetools import _font
    f = _font(taille); d = ImageDraw.Draw(im); b = d.textbbox((0, 0), texte, font=f)
    l, h, p = b[2] - b[0], b[3] - b[1], round(taille * .55)
    c = Image.new("RGBA", (l + p * 2, h + round(p * 1.3)), (0, 0, 0, 0))
    ImageDraw.Draw(c).rounded_rectangle((0, 0, c.width - 1, c.height - 1), c.height // 2, fill=(8, 12, 16, 205))
    ImageDraw.Draw(c).text((p - b[0], round(p * .65) - b[1]), texte, font=f, fill=(255, 255, 255, 255))
    im.paste(c, (round(x), round(y)), c)


def photo_collage(photos=None, style="grille", labels=None, format="post", name=""):
    from PIL import Image, ImageDraw, ImageOps
    if isinstance(photos, str):
        photos = [x for x in re.split(r"\s*[,;\n]\s*", photos) if x]
    if isinstance(labels, str):
        labels = [x.strip() for x in labels.split(",") if x.strip()]
    F, manque = _chemins(photos or [])
    if manque:
        return f"Erreur : je ne trouve pas la photo « {manque} »."
    duo = style.lower().startswith("avant")
    if len(F) < 2 or len(F) > 9 or duo and len(F) != 2:
        return "Erreur : il faut exactement deux photos pour un avant / après." if duo else "Erreur : il faut entre deux et neuf photos."
    I = []
    for f in F:
        try:
            with Image.open(f) as x:
                x.draft("RGB", (2400, 2400)); x = ImageOps.exif_transpose(x); x.thumbnail((2400, 2400)); I.append(x.convert("RGB"))
        except Exception:
            return f"Erreur : « {f.name} » n'est pas une photo lisible."
    w, h = FORMATS.get(format, FORMATS["post"])
    R = [i.width / i.height for i in I]
    if duo:      # même cadre pour les deux, sinon la comparaison trompe
        m, large = MARGE, math.sqrt(R[0] * R[1]) > w / h
        Z = [(m, m, w - 2 * m, (h - 3 * m) // 2), (m, (h + m) // 2, w - 2 * m, (h - 3 * m) // 2)] if large else [(m, m, (w - 3 * m) // 2, h - 2 * m), ((w + m) // 2, m, (w - 3 * m) // 2, h - 2 * m)]
        labels = (labels or ["Avant", "Après"])[:2]
    else:
        Z = rangees(R, w, h)
    out = Image.new("RGB", (w, h), FOND)
    for n, (i, (x, y, l, ht)) in enumerate(zip(I, Z)):
        coin = Image.new("L", (l, ht), 0); ImageDraw.Draw(coin).rounded_rectangle((0, 0, l - 1, ht - 1), 14, fill=255)
        out.paste(ImageOps.fit(i, (l, ht), Image.LANCZOS, centering=(.5, .42)), (x, y), coin)
        if labels and n < len(labels):
            _pastille(out, labels[n], x + 22, y + 22, max(26, round(w / 27)))
    d = ROOT / "Images"; d.mkdir(parents=True, exist_ok=True)
    nom = re.sub(r'[\\/:*?"<>|]', " ", name or ("Avant après" if duo else "Collage")).strip()[:50]
    p = d / f"{nom} {time.strftime('%d-%m %Hh%M-%S')}.jpg"
    out.save(p, quality=93, subsampling=0)
    rogne = [f.name for f, a, (_, _, l, ht) in zip(F, R, Z) if min(a / (l / ht), (l / ht) / a) < .62]
    return f"Image créée : {p}\n{len(F)} photos, {w} × {h}. Originaux intacts." + (f" Photo nettement rognée : {', '.join(rogne)}." if rogne else "")


DEMANDE = re.compile(r"^\s*(?:jarvis[, ]+)?(?:peux[- ]tu )?(?:fais|faire|cr[ée]e[rz]?|pr[ée]pare)(?:[- ]moi)?\s+(?:un|une)\s+(avant[ /-]*(?:et )?apr[èe]s|collage|montage photos?|grille de photos)\s+(?:(carr[ée]|story|paysage)\s+)?(?:avec|de|des)\s+(.+?)\s*[.!?]*$", re.I | re.S)
NB = {"deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8, "neuf": 9}


def demande(message):
    """« Fais un avant après avec photo1 et photo2 », « fais un collage de mes 4 dernières photos »."""
    m = DEMANDE.match(re.sub(r"^\s*\[[^\]]*\]\s*", "", message or ""))
    if not m or len(m[3]) > 400:
        return None
    duo, forme, reste = m[1].lower().startswith("avant"), {"c": "carre", "s": "story", "p": "paysage"}.get((m[2] or " ")[0].lower(), "post"), re.sub(r"(?i)^(?:(?:les|mes|ces)\s+)?(?:photos?|images?)\s+(?=\S)", "", m[3])
    d = re.match(r"(?i)^(?:mes |les )?(\d|" + "|".join(NB) + r") derni[èe]res (?:photos?|images?)$", m[3])
    if d:
        n = NB.get(d[1].lower()) or int(d[1]); L = dernieres(n)
        if len(L) < n:
            return f"Je n'ai que {len(L)} photo{'s' if len(L) > 1 else ''} reçue{'s' if len(L) > 1 else ''}. Envoyez-les avec le trombone, puis redemandez."
    else:
        L = [x for x in re.split(r"\s*,\s*|\s+et\s+", reste) if x.strip()]
        if len(L) < 2 or max(map(len, L)) > 90:
            return None
    r = photo_collage([str(x) for x in L], "avant_apres" if duo else "grille", format=forme)
    if r.startswith("Erreur : "):
        return r[9:10].upper() + r[10:]
    import brain
    brain._cartes("photo_collage", r)
    return ("Avant / après prêt, monsieur. " if duo else "Collage prêt, monsieur. ") + r.split("\n", 1)[1]


SPECS = [("photo_collage", "Assemble de vraies photos en une image : style avant_apres (deux photos, même cadre) ou grille (2 à 9). photos = noms ou chemins. labels = mots écrits sur chaque photo.", {"type": "object", "properties": {
    "photos": {"type": "array", "items": {"type": "string"}}, "style": {"type": "string", "enum": ["grille", "avant_apres"]}, "labels": {"type": "array", "items": {"type": "string"}},
    "format": {"type": "string", "enum": list(FORMATS)}, "name": {"type": "string"}}, "required": ["photos"]})]
FUNCS = {"photo_collage": photo_collage}
DANGEROUS = set()
