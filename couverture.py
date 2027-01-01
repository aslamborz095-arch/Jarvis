"""Couverture de livre : image Kindle (1600 × 2560) et PDF d'impression complet, dos calculé selon les pages (01/01/2027).
Dessin calculé, sans IA ni image d'autrui. Mesures Amazon KDP : fond perdu 3,2 mm, texte au dos à partir de 79 pages, dos = pages × épaisseur du papier."""
import html, math, random, re, threading, time

# fond, fond 2, encre, vif, second
STYLES = {"romance": ("#12070b", "#3a0d18", "#f4e6dc", "#c4183c", "#8d7a6c"), "thriller": ("#0b0e12", "#1b2229", "#f2f0ea", "#e9b44c", "#6f7b85"), "fantasy": ("#0c1626", "#284766", "#f3ecd9", "#e8c27a", "#7f9bb5"), "guide": ("#f2ede2", "#e1d8c6", "#14181d", "#d8401f", "#1d4f5c"), "roman": ("#e9dfcf", "#cf9a6b", "#22262b", "#a8402a", "#3c5a66")}
NOMS = {"romance": "dark romance", "thriller": "thriller", "fantasy": "fantastique", "guide": "guide pratique", "roman": "roman"}
PAPIER = {"blanc": .0572, "creme": .0635}
FORMATS = {"12,7 × 20,3": (127, 203.2), "14 × 21,6": (139.7, 215.9), "15,2 × 22,9": (152.4, 228.6), "14,8 × 21": (148, 210)}


def _style(t):
    from toolbox import plain
    t = plain(t or "")
    return ("romance" if re.search(r"romance|amour|passion|sensuel", t) else "thriller" if re.search(r"thriller|policier|polar|suspense|noir", t) else "fantasy" if re.search(r"fantas|science|magie|dystopie", t)
            else "guide" if re.search(r"guide|pratique|methode|sport|physique|entrainement|ebook|cuisine|business|boxe|mma|lutte|recettes?", t) else "roman")


def _tige(r, x, y, a, n, bas):
    """Une ronce : elle avance, tourne, porte des épines et des feuilles."""
    P, E, c = [(x, y)], [], r.uniform(-.05, .05)
    for i in range(n):
        c = max(-.11, min(.11, c + r.uniform(-.045, .045)))
        a += c
        x, y = x + 15 * math.cos(a), y + 15 * math.sin(a)
        if y > bas:      # rien derrière le nom de l'auteur
            break
        P.append((x, y))
        k = 1 - i / n
        if i % 5 == 2:
            s = 1 if (i // 5) % 2 else -1
            bx, by, l = a + s * 1.25, a + s * .5, 22 * k + 9
            E.append(f'<path d="M{x - 6 * math.cos(a):.1f} {y - 6 * math.sin(a):.1f}L{x + l * math.cos(bx):.1f} {y + l * math.sin(bx):.1f}L{x + 7 * math.cos(a):.1f} {y + 7 * math.sin(a):.1f}Z"/>')
        if i % 11 == 7:
            s, l = (1 if (i // 11) % 2 else -1), 62 * k + 26
            f = a + s * .95
            p, q = (x + l * math.cos(f), y + l * math.sin(f)), .36 * l
            m = (x + l * .5 * math.cos(f), y + l * .5 * math.sin(f))
            nx, ny = -math.sin(f) * q, math.cos(f) * q
            E.append(f'<path d="M{x:.1f} {y:.1f}Q{m[0] + nx:.1f} {m[1] + ny:.1f} {p[0]:.1f} {p[1]:.1f}Q{m[0] - nx:.1f} {m[1] - ny:.1f} {x:.1f} {y:.1f}Z"/>')
    d = f"M{P[0][0]:.1f} {P[0][1]:.1f}" + "".join(f"Q{P[i][0]:.1f} {P[i][1]:.1f} {(P[i][0] + P[i + 1][0]) / 2:.1f} {(P[i][1] + P[i + 1][1]) / 2:.1f}" for i in range(1, len(P) - 1))
    return f'<path d="{d}" fill="none" stroke="currentColor" stroke-width="7" stroke-linecap="round"/>{"".join(E)}'


def _rose(cx, cy, R, vif):
    """Une rose vue de face : pétales posés à l'angle d'or, du grand au petit, du clair au sombre."""
    o, n = [], 30
    for i in range(n):
        t = i / (n - 1)
        r, a = R * (1 - t) ** .8 * .6, math.degrees(i * 2.39996)
        w, k = R * (.62 - .46 * t), .42 + .58 * (1 - t) ** .9
        c = "#" + "".join(f"{max(0, min(255, int(int(vif[j:j + 2], 16) * k))):02x}" for j in (1, 3, 5))
        b = "#" + "".join(f"{max(0, min(255, int(int(vif[j:j + 2], 16) * min(1.35, k * 1.5) + 18 * k))):02x}" for j in (1, 3, 5))
        o.append(f'<g transform="translate({cx} {cy}) rotate({a:.1f}) translate({r:.1f} 0)"><path d="M{-w * .75:.1f} 0C{-w * .6:.1f} {-w * 1.05:.1f} {w * .55:.1f} {-w * 1.1:.1f} {w * .72:.1f} {-w * .22:.1f}C{w * .8:.1f} {w * .1:.1f} {w * .75:.1f} {w * .3:.1f} {w * .7:.1f} {w * .36:.1f}C{w * .4:.1f} {w * 1.05:.1f} {-w * .6:.1f} {w:.1f} {-w * .75:.1f} 0Z" fill="{c}" stroke="{b}" stroke-width="{max(1.2, R * .012):.1f}"/></g>')
    return "".join(o)


def dessin(s, H, graine):
    """Le décor, sur 800 de large ; il déborde exprès pour le fond perdu."""
    r, (f, f2, encre, vif, sec) = random.Random(graine), STYLES[s]
    if s == "romance":
        y = H * .69
        T = "".join(_tige(r, *d, r_n, H - 150) for d, r_n in (((400, y + 10, 3.45), 44), ((400, y + 10, -.3), 44), ((395, y + 40, 2.85), 40), ((405, y + 40, .3), 40)))
        return f'<rect x="-60" y="-60" width="920" height="{H + 120}" fill="{f}"/><ellipse cx="400" cy="{y:.0f}" rx="620" ry="{H * .4:.0f}" fill="{f2}"/><ellipse cx="400" cy="{y:.0f}" rx="430" ry="{H * .27:.0f}" fill="{vif}" opacity=".16"/><g color="{sec}" fill="{sec}">{T}</g>{_rose(400, round(y), 168, vif)}'
    if s == "thriller":
        L = "".join(f'<path d="M-60 {i * 58 - 200}L860 {i * 58 - 400}v26L-60 {i * 58 - 160}Z" fill="{f2}"/>' for i in range(int(H / 58) + 10))
        x = 520
        return f'<rect x="-60" y="-60" width="920" height="{H + 120}" fill="{f}"/>{L}<path d="M{x} {H * .36:.0f}h150V{H * .8:.0f}H{x}Z" fill="{vif}"/><path d="M{x} {H * .8:.0f}h150L{x - 40} {H + 60}H{x - 420}Z" fill="{vif}" opacity=".34"/><path d="M{x + 150} {H * .36:.0f}l96 -34V{H * .8 + 52:.0f}l-96 -52Z" fill="#05070a"/><circle cx="{x + 168}" cy="{H * .6:.0f}" r="7" fill="{vif}"/>'
    if s in ("fantasy", "roman"):
        C = []
        for k in range(5):
            y, p = H * (.52 + k * .095), []
            a, b, ph = 74 - k * 8, r.uniform(.006, .011), r.uniform(0, 6)
            for x in range(-60, 881, 20):
                p.append(f"{x} {y + a * math.sin(x * b + ph) + a * .5 * math.sin(x * b * 2.7 + ph * 2) + (r.uniform(-9, 9) if s == 'fantasy' else 0):.0f}")
            t = k / 4
            A, B = (f2, "#04080f") if s == "fantasy" else (vif, sec)
            c = "#" + "".join(f"{int(int(A[j:j + 2], 16) * (1 - t) + int(B[j:j + 2], 16) * t):02x}" for j in (1, 3, 5))
            C.append(f'<path d="M-60 {H + 60}L{"L".join(p)}L880 {H + 60}Z" fill="{c}"/>')
        E = "".join(f'<circle cx="{r.uniform(-40, 840):.0f}" cy="{r.uniform(-20, H * .5):.0f}" r="{r.uniform(.8, 2.6):.1f}" fill="{encre}" opacity="{r.uniform(.3, .9):.2f}"/>' for _ in range(110)) if s == "fantasy" else ""
        return f'<rect x="-60" y="-60" width="920" height="{H + 120}" fill="{f}"/>{E}<circle cx="{560 if s == "fantasy" else 400}" cy="{H * (.47 if s == "fantasy" else .55):.0f}" r="{120 if s == "fantasy" else 165}" fill="{vif if s == "fantasy" else f2}"/>{"".join(C)}'
    return (f'<rect x="-60" y="-60" width="920" height="{H + 120}" fill="{f}"/><path d="M-60 {H * .58:.0f}L860 {H * .44:.0f}V{H + 60}H-60Z" fill="{sec}"/><circle cx="590" cy="{H * .66:.0f}" r="250" fill="{vif}"/><circle cx="590" cy="{H * .66:.0f}" r="176" fill="none" stroke="{f}" stroke-width="16"/><circle cx="590" cy="{H * .66:.0f}" r="60" fill="{f}"/>')


def _lignes(t, n, lib, lar, haut, maxi):
    """Coupe le texte pour l'écrire le plus gros possible, sans finir une ligne sur un petit mot. → (lignes, corps)"""
    M, best = t.split(), None
    for k in range(2 ** min(8, max(0, len(M) - 1))):
        L, c = [], [M[0]]
        for i, w in enumerate(M[1:]):
            if i < 8 and k >> i & 1:
                L.append(" ".join(c)); c = [w]
            else:
                c.append(w)
        L.append(" ".join(c))
        if len(L) > n:
            continue
        corps = min(maxi, lib / (max(map(len, L)) * lar), haut / (len(L) * 1.06))
        note = corps * .9 ** sum(len(l.split()[-1]) <= 3 and not l.split()[-1].isdigit() for l in L[:-1]) * .78 ** sum(len(l) <= 3 for l in L) * .97 ** len(L) * (1 - .15 * (1 - min(map(len, L)) / max(map(len, L))))
        if best is None or note > best[0]:
            best = (note, L, corps)
    return best[1], best[2]


def face(s, titre, auteur, sous, H, graine):
    f, f2, encre, vif, sec = STYLES[s]
    e = html.escape
    serif = s in ("romance", "fantasy", "roman")
    fam, maj, lar = ("Georgia,'Times New Roman',serif", s != "roman", .80 if s != "roman" else .55) if serif else ("'Segoe UI Black','Arial Black',Inter,Arial,sans-serif", True, .80)
    lib, haut = 660, H * .3
    T, c = _lignes(titre.upper() if maj else titre, 5, lib, lar, haut, 150)
    g = s in ("guide", "thriller")
    x, anc = (70, "start") if g else (400, "middle")
    y = (150 if g else 176) + c * .74
    t = "".join(f'<text x="{x}" y="{y + i * c * 1.06:.0f}" font-size="{c:.0f}" letter-spacing="{c * (.03 if serif and maj else -.01):.1f}">{e(l)}</text>' for i, l in enumerate(T))
    bas = y + (len(T) - 1) * c * 1.06
    sst = ""
    if sous:
        S, cs = _lignes(sous, 1 if len(sous) < 32 else 2, lib, .53, 120, 34)
        sst = "".join(f'<text x="{x}" y="{bas + 62 + i * cs * 1.3:.0f}" font-size="{cs:.0f}" font-weight="400" font-family="{"Georgia,serif" if serif else "'Segoe UI',Inter,Arial,sans-serif"}">{e(l)}</text>' for i, l in enumerate(S))
    ca = min(46, 600 / (max(8, len(auteur)) * .78))
    ya, coul = (96, encre) if s != "guide" else (H - 74, f)
    a = f'<text x="{x}" y="{ya if s != "romance" else H - 74:.0f}" font-size="{ca:.0f}" letter-spacing="{ca * .1:.1f}" font-weight="400" fill="{coul}">{e(auteur.upper())}</text>'
    return f'{dessin(s, H, graine)}<g fill="{encre}" text-anchor="{anc}" font-weight="{400 if serif else 900}" font-family="{fam}">{t}{sst}{a}</g>'


def page_face(s, titre, auteur, sous):
    return f'<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><title>{html.escape(titre)}</title><style>*{{margin:0}}body{{width:800px;height:1280px;overflow:hidden}}svg{{display:block}}</style></head><body><svg width="800" height="1280" viewBox="0 0 800 1280">{face(s, titre, auteur, sous, 1280, titre)}</svg></body></html>'


def page_impression(s, titre, auteur, sous, resume, pages, papier, format_mm):
    """Quatrième, dos et première, à plat, fond perdu compris. → (html, largeur, hauteur, dos) en mm"""
    W, Hm = format_mm
    b, dos = 3.2, round((pages + pages % 2) * PAPIER[papier], 2)
    L, T = 2 * W + dos + 2 * b, Hm + 2 * b
    f, f2, encre, vif, sec = STYLES[s]
    e, H = html.escape, 800 * Hm / W
    k = 800 / W
    serif = s in ("romance", "fantasy", "roman")
    fam = "Georgia,'Times New Roman',serif" if serif else "'Segoe UI',Inter,Arial,sans-serif"
    paras = [x.strip() for x in re.split(r"\n+", resume) if x.strip()] or ["[résumé au dos du livre]"]
    n = sum(map(len, paras)) + 60 * len(paras)
    corps = max(8.5, min(12.5, 12.5 * (1150 / max(1150, n)) ** .5 * (W / 139.7)))
    txt_dos = ""
    if pages >= 79 and dos >= 5.4:
        cd = min(5.6, (dos - 3.4) * .82, (Hm - 40) / (len(titre + auteur) * .72 + 6))
        txt_dos = f'<div style="position:absolute;left:{b + W}mm;top:0;width:{dos}mm;height:{T}mm"><div style="position:absolute;left:50%;top:50%;width:{Hm - 26}mm;transform:translate(-50%,-50%) rotate(-90deg);display:flex;justify-content:space-between;white-space:nowrap;font:{400 if serif else 700} {cd:.2f}mm/1 {fam};color:{encre};letter-spacing:.03em"><span>{e(auteur)}</span><span>{e(titre.upper() if s != "roman" else titre)}</span></div></div>'
    h = f"""<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><title>{e(titre)}</title><style>@page{{size:{L}mm {T}mm;margin:0}}*{{margin:0;box-sizing:border-box;-webkit-print-color-adjust:exact;print-color-adjust:exact}}body{{width:{L}mm;height:{T}mm;position:relative;overflow:hidden;background:{f}}}
.dos4{{position:absolute;left:{b + 14}mm;top:{b + 20}mm;width:{W - 28}mm;max-height:{Hm - 66}mm;color:{encre};font:{corps:.1f}pt/1.5 {fam}}}.dos4 p+p{{margin-top:3.2mm}}.dos4 p:first-child{{font-size:1.18em;line-height:1.4}}</style></head><body>
<svg style="position:absolute;left:{b + W + dos}mm;top:0" width="{W + b}mm" height="{T}mm" viewBox="0 {-b * k:.2f} {(W + b) * k:.2f} {T * k:.2f}">{face(s, titre, auteur, sous, H, titre)}</svg>
<div style="position:absolute;left:{b + 14}mm;top:{b + 13}mm;width:18mm;height:.7mm;background:{vif}"></div><div class="dos4">{"".join(f"<p>{e(x)}</p>" for x in paras)}</div>{txt_dos}</body></html>"""
    return h, L, T, dos


def create_book_cover(title: str, author: str = "", genre: str = "", subtitle: str = "", blurb: str = "", pages: int = 0, paper: str = "creme", size: str = ""):
    import creator, docmaker, studio, visuel
    titre = re.sub(r"\s+", " ", str(title or "")).strip()[:90]
    if not titre:
        return "Refusé : donne le titre du livre."
    auteur = re.sub(r"\s+", " ", str(author or "")).strip()[:50] or "[nom d'auteur]"
    s, pap = _style(f"{genre} {subtitle}" if (genre or subtitle) else titre), "blanc" if "blanc" in str(paper).lower() else "creme"
    try:
        n = int(pages or 0)
    except (TypeError, ValueError):
        n = 0
    if n and not 24 <= n <= 776:
        return "Refusé : Amazon imprime un broché de 24 à 776 pages environ."
    fm = next((v for v in FORMATS.values() if size and re.sub(r"[^\d]", "", str(size))[:3] == re.sub(r"[^\d]", "", next(k for k, x in FORMATS.items() if x == v))[:3]), FORMATS["14 × 21,6"])
    base = f"Couverture-{creator._slug(titre)[:40]}-{time.strftime('%Y%m%d-%H%M%S')}"
    png, jpg, pdf = (visuel.SORTIE / f"{base}{x}" for x in (".png", ".jpg", "-impression.pdf"))
    if not visuel.photo(page_face(s, titre, auteur, subtitle[:110]), "_livre", png):
        return "Couverture impossible : ni Edge ni Chrome n'a pu la photographier."
    from PIL import Image
    im = Image.open(png).convert("RGB")
    if any(im.getpixel(c) == (255, 255, 255) for c in ((1590, 2550), (1400, 2500), (10, 2550), (1590, 10), (800, 2200))):      # carré blanc laissé par le navigateur, vu une fois à l'essai
        visuel.photo(page_face(s, titre, auteur, subtitle[:110]), "_livre", png)
    Image.open(png).convert("RGB").save(jpg, quality=92, dpi=(300, 300))
    png.unlink()
    studio.APERCUS.mkdir(parents=True, exist_ok=True)
    (studio.APERCUS / f"{base}.titre").write_text(f"Couverture, {titre}", encoding="utf-8")
    r = f"Visuel créé : {jpg}\nCouverture « {titre} », style {NOMS[s]}.\nKindle : image JPG de 1600 × 2560, prête à envoyer."
    if n:
        h, L, T, dos = page_impression(s, titre, auteur, subtitle[:110], blurb or "", n, pap, fm)
        v = lambda x: f"{x:.1f}".replace(".", ",")
        threading.Thread(target=lambda: docmaker.imprime(h, pdf), name="couverture-pdf", daemon=True).start()
        r += f"\nBroché : {pdf.name}, prêt dans une minute. {n} pages, papier {'crème' if pap == 'creme' else 'blanc'}, format {v(fm[0] / 10)} × {v(fm[1] / 10)} cm. Dos de {v(dos)} mm, fichier de {v(L)} × {v(T)} mm." + ("" if n >= 79 else " Moins de 79 pages : Amazon refuse un texte sur le dos, je l'ai laissé vide.")
        if not blurb:
            r += "\nAu dos, il manque le résumé : dites « avec ce résumé : … »."
    else:
        r += "\nPour la version imprimée, dites-moi le nombre de pages : le dos en dépend."
    if auteur.startswith("["):
        r += "\nIl manque le nom d'auteur."
    return r + "\nAvant de publier : regardez-la en tout petit, comme sur Amazon, et contrôlez le broché dans l'aperçu KDP."


def dit(m):
    import brain, instant
    from toolbox import plain
    src = re.sub(r"[“”]", '"', getattr(instant.SOURCE, "t", "") or m.string)
    q = plain(src)
    t = re.search(r"[«\"]\s*(.{2,90}?)\s*[»\"]", src) or re.search(r"(?:intitulée?|titrée?|s'appelle|titre ?:?)\s+([^,.;:]{2,80})", src)
    if not t:
        return "Donnez-moi le titre entre guillemets, l'auteur, le genre et le nombre de pages.\nExemple : crée la couverture de mon roman « La nuit des ronces » de Léa Martin, dark romance, 240 pages."
    apres = src[t.end():]
    a = re.search(r"(?:\b(?:de|par)|auteure? ?:?)\s+((?:[A-ZÀ-Ý][\w'’.-]*\s?){1,4})", apres)
    n = re.search(r"(\d{2,3}) ?pages", q)
    res = re.search(r"r[ée]sum[ée] ?: ?(.+)$", src, re.S)
    sst = re.search(r"sous-titre ?:? ?[«\"]?\s*([^»\",;]{3,100})", src)
    f = next((k for k in FORMATS if re.search(re.escape(k.split(" ")[0]).replace(",", "[.,]") + r" ?(?:x|×|sur|par) ?\d", src)), "")
    reste = src[:t.start()] + " " + re.split(r"r[ée]sum[ée] ?:", apres)[0]
    r = create_book_cover(t[1], (a[1].strip() if a else ""), reste, sst[1].strip() if sst else "", res[1].strip()[:1800] if res else "", int(n[1]) if n else 0, "blanc" if "papier blanc" in q else "creme", f)
    if r.startswith("Visuel créé : "):
        brain._cartes("create_book_cover", r)
        return r.split("\n", 1)[1]
    return r[9:] if r.startswith("Refusé : ") else r


S = {"type": "string"}
SPECS = [("create_book_cover", "Couverture de livre Amazon KDP en quelques secondes : image Kindle, et PDF broché avec dos calculé si pages est connu. genre : dark romance, thriller, fantastique, guide, roman. blurb = résumé au dos. N'invente ni auteur ni nombre de pages.",
          {"type": "object", "properties": {"title": S, "author": S, "genre": S, "subtitle": S, "blurb": S, "pages": {"type": "integer"}, "paper": S, "size": S}, "required": ["title"]})]
FUNCS = {"create_book_cover": create_book_cover}
DANGEROUS = set()
