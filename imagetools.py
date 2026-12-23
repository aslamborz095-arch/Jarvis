"""Retouche d'images locale et gratuite.

image_edit : détourer (fond transparent ou couleur), redimensionner, recadrer au format réseau social, compresser,
convertir, améliorer (netteté, contraste, couleurs), noir et blanc, flou, ajouter un texte ou un filigrane, pivoter, miroir.
Résultat à côté de l'original (ou Documents\\Jarvis\\Images) avec un suffixe : l'original n'est jamais modifié.
"""
import os, pathlib, time

ROOT = pathlib.Path.home() / "Documents" / "Jarvis" / "Images"
RATIOS = {"story": (1080, 1920), "reel": (1080, 1920), "tiktok": (1080, 1920), "post": (1080, 1350), "carre": (1080, 1080),
          "youtube": (1280, 720), "miniature": (1280, 720), "banniere": (1500, 500), "etsy": (2000, 1600), "pinterest": (1000, 1500)}
FONTS = ["C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/segoeuib.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]


def _font(size):
    from PIL import ImageFont
    for f in FONTS:
        if pathlib.Path(f).exists():
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def _remove_bg(img):
    import devices
    rembg = devices._need("rembg", "rembg[cpu]")
    if not hasattr(_remove_bg, "s"):
        _remove_bg.s = rembg.new_session("u2netp")   # petit modèle (5 Mo), rapide sur le PC
    return rembg.remove(img, session=_remove_bg.s)


def image_edit(path: str, action: str, value: str = ""):
    from PIL import Image, ImageEnhance, ImageFilter, ImageOps, ImageDraw
    src = pathlib.Path(os.path.expandvars(os.path.expanduser((path or "").strip().strip('"'))))
    if not src.exists():
        latest = sorted(ROOT.glob("*.*"), key=lambda p: p.stat().st_mtime)[-1:] if ROOT.exists() else []
        if path.strip().lower() in ("", "derniere", "dernière", "last") and latest:
            src = latest[0]
        else:
            return "Image introuvable (donne le chemin, ou « dernière » pour la dernière image créée)."
    img = ImageOps.exif_transpose(Image.open(src))
    a, v = action.lower().strip(), (value or "").strip()
    ext = src.suffix.lower() if src.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp") else ".png"
    if a in ("detourer", "détourer", "fond", "remove_bg", "transparent"):
        img = _remove_bg(img.convert("RGBA"))
        if v:   # couleur de fond : « blanc », « #ffeedd »…
            col = {"blanc": "white", "noir": "black"}.get(v.lower(), v)
            bg = Image.new("RGBA", img.size, col)
            bg.alpha_composite(img)
            img = bg
        ext = ".png" if not v else ext
    elif a in ("redimensionner", "resize"):
        w, _, h = v.lower().partition("x")
        w = int(w or img.width)
        img = img.resize((w, int(h) if h else round(img.height * w / img.width)), Image.LANCZOS)
    elif a in ("recadrer", "format", "crop"):
        size = RATIOS.get(v.lower().replace("é", "e"))
        if not size and "x" in v:
            size = tuple(int(x) for x in v.lower().split("x")[:2])
        if not size:
            return f"Formats : {', '.join(RATIOS)} ou LARGEURxHAUTEUR."
        img = ImageOps.fit(img, size, Image.LANCZOS, centering=(0.5, 0.45))
    elif a in ("compresser", "compress"):
        img, ext = img.convert("RGB"), ".jpg"
    elif a in ("convertir", "convert"):
        ext = "." + (v.lower().lstrip(".") or "png").replace("jpeg", "jpg")
    elif a in ("ameliorer", "améliorer", "enhance"):
        img = img.convert("RGB")
        img = ImageOps.autocontrast(img, cutoff=1)
        img = ImageEnhance.Color(img).enhance(1.15)
        img = ImageEnhance.Sharpness(img).enhance(1.6)
        if max(img.size) < 1600:   # petite image : agrandissement x2 propre
            img = img.resize((img.width * 2, img.height * 2), Image.LANCZOS).filter(ImageFilter.UnsharpMask(2, 80, 2))
    elif a in ("noir et blanc", "nb", "gris", "grayscale"):
        img = ImageOps.grayscale(img)
    elif a in ("flou", "blur"):
        img = img.filter(ImageFilter.GaussianBlur(float(v or 6)))
    elif a in ("pivoter", "rotate"):
        img = img.rotate(-float(v or 90), expand=True)
    elif a in ("miroir", "flip"):
        img = ImageOps.mirror(img)
    elif a in ("texte", "text", "filigrane", "watermark"):
        if not v:
            return "Donne le texte (value)."
        img = img.convert("RGBA")
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        wm = a in ("filigrane", "watermark")
        f = _font(max(18, img.width // (28 if wm else 14)))
        box = d.textbbox((0, 0), v, font=f)
        tw, th = box[2] - box[0], box[3] - box[1]
        x, y = ((img.width - tw - img.width // 30, img.height - th - img.height // 30) if wm else ((img.width - tw) // 2, int(img.height * 0.08)))
        d.text((x, y), v, font=f, fill=(255, 255, 255, 140 if wm else 255), stroke_width=max(2, f.size // 14),
               stroke_fill=(0, 0, 0, 120 if wm else 230))
        img = Image.alpha_composite(img, layer)
    else:
        return ("Actions : detourer [couleur], redimensionner LxH, recadrer story/post/carre/youtube/etsy/pinterest, compresser, "
                "convertir png/jpg/webp, ameliorer, noir et blanc, flou, pivoter, miroir, texte, filigrane.")
    out_dir = src.parent if os.access(src.parent, os.W_OK) else ROOT
    out = out_dir / f"{src.stem}-{a.split()[0]}-{time.strftime('%H%M%S')}{ext}"
    if ext in (".jpg", ".jpeg"):
        img = img.convert("RGB")
        img.save(out, quality=82 if a.startswith("compress") else 92, optimize=True, progressive=True)
    else:
        img.save(out)
    kb = out.stat().st_size // 1024
    return f"Image retouchée : {out} ({img.width}x{img.height}, {kb} Ko)" + (f"\n(lien téléphone : /api/doc/Images/{out.name})" if out_dir == ROOT else "")


S = {"type": "string"}
SPECS = [
    ("image_edit", "Retouche une image du PC sans abîmer l'original : detourer (fond transparent, ou value=couleur), redimensionner (value=LxH), "
     "recadrer (value=story|post|carre|youtube|etsy|pinterest|LxH), compresser, convertir (png|jpg|webp), ameliorer, noir et blanc, flou, "
     "pivoter (degrés), miroir, texte (titre en haut), filigrane (coin). path = chemin ou « dernière ».",
     {"type": "object", "properties": {"path": S, "action": S, "value": S}, "required": ["path", "action"]}),
]
FUNCS = {"image_edit": image_edit}
DANGEROUS = set()
