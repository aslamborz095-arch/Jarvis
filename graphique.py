"""Graphiques nets à partir de nombres déjà connus : barres, colonnes, courbe, parts.

create_chart : aperçu interactif dans l'interface (survol, tableau des valeurs) + image PNG à partager. Dessin en SVG calculé ici, sans IA.
"""
import html, json, math, re, time

SOMBRE = dict(fond="#0a1218", encre="#efefef", doux="#9fb0b8", grille="#1d2b34", axe="#3a4c57", c=["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23"])
CLAIR = dict(fond="#ffffff", encre="#191919", doux="#666666", grille="#e7e7e7", axe="#c2c2c2", c=["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"])
W, H = 920, 520


def nb(x, unite=""):
    d = 0 if abs(x - round(x)) < 0.005 or abs(x) >= 10000 else 1 if unite not in ("€", "CHF") and abs(x * 10 - round(x * 10)) < 0.005 else 2
    t = f"{x:,.{d}f}".replace(",", " ").replace(".", ",")
    return t + (" " + unite if unite else "")


def _pas(haut, n=5):
    if haut <= 0:
        return 1
    b = haut / n
    e = 10 ** math.floor(math.log10(b))
    return next(m * e for m in (1, 2, 2.5, 5, 10) if m * e >= b)


def _coupe(t, n):
    """Étiquette sur deux lignes au plus."""
    if len(t) <= n:
        return [t]
    mots, l = t.split(), [""]
    for m in mots:
        if len(l[-1]) + len(m) + 1 <= n or not l[-1]:
            l[-1] = (l[-1] + " " + m).strip()
        else:
            l.append(m)
    l = l if len(l) <= 2 else [l[0], " ".join(l[1:])]
    return [x if len(x) <= n + 2 else x[:n] + "…" for x in l]


def svg(genre, noms, series, unite, t, W=W, H=H):
    e, o = html.escape, []
    txt = lambda x, y, s, a="start", c=None, p=15, g=400: o.append(f"<text x='{x:.1f}' y='{y:.1f}' text-anchor='{a}' fill='{c or t['encre']}' font-size='{p}' font-weight='{g}' stroke='{t['fond']}' stroke-width='4' paint-order='stroke' stroke-linejoin='round'>{e(s)}</text>")
    vals = [v for _, vs in series for v in vs if v is not None]
    n, k = len(noms), len(series)
    info = lambda i, s, v: f"data-n='{e(noms[i], quote=True)}' data-s='{e(series[s][0] or '', quote=True)}' data-v='{e(nb(v, unite), quote=True)}'"
    if genre == "parts":
        vs, tot = series[0][1], sum(series[0][1])
        etroit = W < 600
        cx, cy, r, ep, a = (W / 2, 165, 150, 50, -math.pi / 2) if etroit else (260, H / 2, 185, 62, -math.pi / 2)
        gx = 30 if etroit else 520
        for i, v in enumerate(vs):
            b = a + 2 * math.pi * v / tot
            j = 1.2 / r if n > 1 else 0      # écart de 2 px entre deux parts
            a1, b1 = a + j, max(a + j + 0.002, b - j)
            if n == 1:
                b1 = a1 + 2 * math.pi - 0.001
            pt = lambda ang, ray: f"{cx + ray * math.cos(ang):.2f} {cy + ray * math.sin(ang):.2f}"
            g = 1 if b1 - a1 > math.pi else 0
            o.append(f"<path class=m tabindex=0 {info(i, 0, v)} fill='{t['c'][i]}' d='M{pt(a1, r)}A{r} {r} 0 {g} 1 {pt(b1, r)}L{pt(b1, r - ep)}A{r - ep} {r - ep} 0 {g} 0 {pt(a1, r - ep)}Z'/>")
            a = b
        txt(cx, cy - 2, nb(tot, unite), "middle", p=30, g=600); txt(cx, cy + 24, "au total", "middle", t["doux"])
        y0 = 365 if etroit else cy - (n - 1) * 29
        for i, v in enumerate(vs):
            y = y0 + i * 58
            o.append(f"<rect x='{gx}' y='{y - 11:.1f}' width='14' height='14' rx='3' fill='{t['c'][i]}'/>")
            txt(gx + 26, y + 1, _coupe(noms[i], 34)[0], p=16); txt(gx + 26, y + 22, f"{nb(v, unite)}, soit {nb(round(v / tot * 100, 1 if v / tot < .1 else 0), '%')}", c=t["doux"])
        return "".join(o)
    haut, bas = max(vals + [0]), min(vals + [0])
    legende = 34 if k > 1 else 0
    if legende:
        x = 8
        for s, (nom, _) in enumerate(series):
            o.append(f"<rect x='{x}' y='6' width='14' height='14' rx='3' fill='{t['c'][s]}'/>"); txt(x + 21, 18, nom, c=t["doux"]); x += 21 + len(nom) * 8.2 + 26
    if genre == "barres":
        ce = 16 if W < 600 else 28
        g = min(300, 26 + max(len(l) for x in noms for l in _coupe(x, ce)) * 8.1)
        fin = 18 + max(len(nb(v, unite)) for v in vals) * 8.4
        d, larg = W - fin, W - fin - g
        ech = lambda v: g + (v - bas) / ((haut - bas) or 1) * larg
        pas = (H - legende - 12) / n
        ep = min(24, (pas - 8) / k - 2)
        for i, nom in enumerate(noms):
            y = legende + 6 + i * pas + pas / 2
            ls = _coupe(nom, ce)
            for q, l in enumerate(ls):
                txt(g - 14, y + 5 + (q - (len(ls) - 1) / 2) * 17, l, "end")
            for s, (_, vs) in enumerate(series):
                v = vs[i]
                if v is None:
                    continue
                yy, x0, x1 = y - (ep + 2) * k / 2 + s * (ep + 2) + 1, ech(0), ech(v)
                r, sens = min(4, abs(x1 - x0)), 1 if v >= 0 else -1
                o.append(f"<path class=m tabindex=0 {info(i, s, v)} fill='{t['c'][s]}' d='M{x0:.1f} {yy:.1f}H{x1 - r * sens:.1f}Q{x1:.1f} {yy:.1f} {x1:.1f} {yy + r:.1f}V{yy + ep - r:.1f}Q{x1:.1f} {yy + ep:.1f} {x1 - r * sens:.1f} {yy + ep:.1f}H{x0:.1f}Z'/>")
                if ep > 11:
                    txt(max(x1, x0) + 9, yy + ep / 2 + 5, nb(v, unite))
        o.append(f"<path d='M{ech(0):.1f} {legende}V{H - 8}' stroke='{t['axe']}'/>")
        return "".join(o)
    # colonnes et courbe : même repère
    p = _pas(haut - bas)
    maxi, mini = math.ceil(haut / p - 1e-9) * p, math.floor(bas / p + 1e-9) * p
    if genre == "colonnes" and bas < 0 and (bas - mini) < .45 * p:      # place pour la valeur sous la colonne
        mini -= p
    if genre == "courbe" and bas >= 0 and min(vals) > 0.6 * haut:      # une courbe peut ne pas partir de zéro : l'axe le montre
        mini = math.floor(min(vals) / p) * p
        p = _pas(haut - mini)
        mini, maxi = math.floor(min(vals) / p) * p, math.ceil(haut / p - 1e-9) * p
        if maxi == mini:
            maxi += p
    yh, yb = legende + 26, H - 52
    Y = lambda v: yb - (v - mini) / ((maxi - mini) or 1) * (yb - yh)
    grad = [mini + i * p for i in range(int(round((maxi - mini) / p)) + 1)]
    g = 18 + max(len(nb(x, unite)) for x in grad) * 8.2
    d = W - (20 if genre != "courbe" else 20 + max([len(nb(vs[-1], unite)) for _, vs in series if vs[-1] is not None] or [0]) * 8.6)
    for x in grad:
        o.append(f"<path d='M{g:.1f} {Y(x):.1f}H{d:.1f}' stroke='{t['axe'] if abs(x) < 1e-9 or x == mini == grad[0] and mini > 0 else t['grille']}'/>"); txt(g - 10, Y(x) + 5, nb(x, unite), "end", t["doux"], 14)
    pas = (d - g) / n
    saut = max(1, math.ceil(n * max(len(x) for x in noms) * 7.6 / (d - g))) if max(len(x) for x in noms) < 14 or n > 9 else 1
    for i, nom in enumerate(noms):
        if i % saut == 0:
            for q, l in enumerate(_coupe(nom, max(6, int(pas * saut / 8)))):
                txt(g + pas * (i + .5), yb + 24 + q * 18, l, "middle", t["doux"], 14)
    if genre == "courbe":
        X = lambda i: g + pas * (i + .5)
        fins = []
        for s, (_, vs) in enumerate(series):
            pts = [(X(i), Y(v), i, v) for i, v in enumerate(vs) if v is not None]
            tr = "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y, *_ in pts)
            if k == 1:
                o.append(f"<path d='{tr}L{pts[-1][0]:.1f} {Y(mini):.1f}L{pts[0][0]:.1f} {Y(mini):.1f}Z' fill='{t['c'][s]}' opacity='.1'/>")
            o.append(f"<path d='{tr}' fill='none' stroke='{t['c'][s]}' stroke-width='2' stroke-linejoin='round' stroke-linecap='round'/>")
            for x, y, i, v in pts:
                r = 5 if n <= 24 or i == pts[-1][2] else 0
                o.append(f"<g class=m tabindex=0 {info(i, s, v)}><circle cx='{x:.1f}' cy='{y:.1f}' r='16' fill='transparent'/>" + (f"<circle cx='{x:.1f}' cy='{y:.1f}' r='{r}' fill='{t['c'][s]}' stroke='{t['fond']}' stroke-width='2'/>" if r else "") + "</g>")
            fins.append((pts[-1][1], pts[-1][0], pts[-1][3]))
        fins.sort()
        dern = -99
        for y, x, v in fins:
            if y - dern >= 17:
                txt(x + 12, y + 5, nb(v, unite), g=600); dern = y
        return "".join(o)
    ep = min(24 if k > 1 or n > 12 else 56, (pas * .72) / k - 2)
    for i in range(n):
        for s, (_, vs) in enumerate(series):
            v = vs[i]
            if v is None:
                continue
            x, y0, y1 = g + pas * (i + .5) - (ep + 2) * k / 2 + s * (ep + 2) + 1, Y(0), Y(v)
            r, sens = min(4, abs(y1 - y0)), 1 if v >= 0 else -1
            o.append(f"<path class=m tabindex=0 {info(i, s, v)} fill='{t['c'][s]}' d='M{x:.1f} {y0:.1f}V{y1 + r * sens:.1f}Q{x:.1f} {y1:.1f} {x + r:.1f} {y1:.1f}H{x + ep - r:.1f}Q{x + ep:.1f} {y1:.1f} {x + ep:.1f} {y1 + r * sens:.1f}V{y0:.1f}Z'/>")
            if k == 1 and pas > len(nb(v, unite)) * 8:
                txt(x + ep / 2, y1 - 9 if v >= 0 else y1 + 20, nb(v, unite), "middle")
    return "".join(o)


def page(titre, genre, noms, series, unite, source, t):
    e = html.escape
    tete = "".join(f"<th>{e(n or 'Valeur')}</th>" for n, _ in series)
    corps = "".join(f"<tr><td>{e(n)}</td>" + "".join(f"<td>{e(nb(vs[i], unite)) if vs[i] is not None else ''}</td>" for _, vs in series) + "</tr>" for i, n in enumerate(noms))
    haut = 330 + 58 * len(noms) if genre == 'parts' else max(400, 46 + 24 * len(noms) * (len(series) + 1)) if genre == 'barres' else 400
    dessins = ''.join(f'<svg class={c} viewBox="0 0 {w} {h}" role=img aria-label="{e(titre, quote=True)}">{svg(genre, noms, series, unite, t, w, h)}</svg>' for c, w, h in ((('large', W, H), ('etroit', 440, haut)) if t is SOMBRE else (('large', W, H),)))
    return f"""<!DOCTYPE html><html lang=fr><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>{e(titre)}</title><style>
*{{box-sizing:border-box}}html{{scrollbar-width:thin;scrollbar-color:#3a5563 {t['fond']}}}body{{margin:0;padding:26px 30px;background:{t['fond']};color:{t['encre']};font:15px/1.45 "Segoe UI",system-ui,sans-serif}}h1{{font-size:25px;font-weight:600;line-height:1.25;margin:0 0 18px;text-wrap:balance}}
svg{{display:block;width:100%;height:auto;font-family:inherit;font-variant-numeric:tabular-nums}}.etroit{{display:none}}.m{{outline:0;transition:opacity .12s}}svg:hover .m:not(:hover){{opacity:.55}}.m:focus-visible{{stroke:{t['encre']};stroke-width:2}}
#i{{position:fixed;pointer-events:none;background:{t['encre']};color:{t['fond']};padding:7px 11px;border-radius:8px;font-size:14px;opacity:0;transition:opacity .1s;max-width:240px}}#i b{{display:block;font-size:16px}}.src{{color:{t['doux']};font-size:13px;margin:14px 0 0}}
details{{margin-top:14px;color:{t['doux']}}}summary{{cursor:pointer;font-size:14px}}table{{border-collapse:collapse;margin-top:8px;font-variant-numeric:tabular-nums;color:{t['encre']}}}td,th{{padding:6px 18px 6px 0;text-align:right;border-bottom:1px solid {t['grille']};font-weight:400}}th{{color:{t['doux']}}}td:first-child,th:first-child{{text-align:left}}
@media(max-width:560px){{body{{padding:18px 14px}}h1{{font-size:21px}}.etroit{{display:block}}.large{{display:none}}}}</style></head><body><h1>{e(titre)}</h1>{dessins}
{f'<p class=src>Source : {e(source)}</p>' if source else ''}<details><summary>Voir les valeurs</summary><table><tr><th></th>{tete}</tr>{corps}</table></details><div id=i role=status></div>
<script>const b=document.getElementById("i"),v=(m,x,y)=>{{b.replaceChildren(Object.assign(document.createElement("b"),{{textContent:m.dataset.v}}),m.dataset.n+(m.dataset.s?", "+m.dataset.s:""));b.style.opacity=1;const w=b.offsetWidth;b.style.left=Math.max(6,Math.min(innerWidth-w-6,x-w/2))+"px";b.style.top=Math.max(6,y-b.offsetHeight-14)+"px"}};
document.querySelectorAll(".m").forEach(m=>{{m.onpointermove=m.onpointerdown=e=>v(m,e.clientX,e.clientY);m.onpointerleave=m.onblur=()=>b.style.opacity=0;m.onfocus=()=>{{const r=m.getBoundingClientRect();v(m,r.x+r.width/2,r.y)}}}})</script></body></html>"""


def nettoie(labels, series):
    """→ (noms, [(nom, valeurs)]) ou un message d'erreur."""
    if isinstance(series, str):
        try:
            series = json.loads(series)
        except ValueError:
            return "Valeurs illisibles : series = liste d'objets name, values."
    if isinstance(series, dict):
        series = [series]
    if series and all(isinstance(x, (int, float)) for x in series):
        series = [{"name": "", "values": series}]
    noms, out = [str(x).strip()[:60] for x in labels or []], []

    def f(x):
        if x is None or x == "":
            return None
        if isinstance(x, (int, float)):
            return float(x)
        m = re.search(r"-?\d+(?:[.,]\d+)?", re.sub(r"(?<=\d)[\s\u202f\xa0](?=\d)", "", str(x)))
        return float(m[0].replace(",", ".")) if m else None
    for s in series or []:
        v = [f(x) for x in (s.get("values") or [])] if isinstance(s, dict) else []
        if len(v) != len(noms) or not any(x is not None and math.isfinite(x) for x in v):
            return f"Il faut une valeur par étiquette : {len(noms)} étiquettes, {len(v)} valeurs."
        out.append((str(s.get("name") or "").strip()[:40], v))
    if not noms or not out:
        return "Aucune valeur : demande les nombres à l'utilisateur ou lis-les avec un outil, puis recommence."
    if len(noms) > 60 or len(out) > 6:
        return "Trop de données pour un graphique lisible : 60 étiquettes et 6 séries au plus. Regroupe-les."
    return noms, out


TEMPS = re.compile(r"(?i)\b(?:janv|f[ée]v|mars|avr|mai|juin|juil|ao[ûu]t|sept|oct|nov|d[ée]c|lun|mar|mer|jeu|ven|sam|dim|semaine|s\d+|20\d\d|\d{1,2}/\d{1,2}|\d{1,2} ?h)")


def create_chart(title: str, labels: list, series: list, kind: str = "", unit: str = "", source: str = ""):
    import docmaker, pathlib, shutil, studio, tempfile
    x = nettoie(labels, series)
    if isinstance(x, str):
        return x
    noms, ss = x
    k = (kind or "").lower()
    temps = sum(bool(TEMPS.match(n)) for n in noms) > len(noms) / 2
    genre = "courbe" if re.search(r"courbe|ligne|line|evol|évol", k) else "parts" if re.search(r"part|camembert|pie|donut|secteur", k) else "barres" if re.search(r"^barres?$|horiz", k) else "colonnes" if re.search(r"colonne|column|bar", k) else ""
    if not genre:
        genre = "courbe" if temps and len(noms) > 7 else "colonnes" if temps or len(noms) <= 6 and max(map(len, noms)) <= 14 else "barres"
    if genre == "parts" and (len(ss) > 1 or len(noms) > 6 or any(v is None or v <= 0 for v in ss[0][1])):
        genre = "barres"      # au-delà de six parts, un camembert ne se lit plus
    if genre == "courbe" and len(noms) < 3 or genre == "colonnes" and (len(noms) > 24 or not temps and len(noms) > 8):
        genre = "barres" if not temps else "colonnes" if len(noms) < 3 else "courbe"
    if genre == "barres" and not temps and len(ss) == 1:      # le plus grand en haut
        o = sorted(range(len(noms)), key=lambda i: -(ss[0][1][i] or 0))
        noms, ss = [noms[i] for i in o], [(ss[0][0], [ss[0][1][i] for i in o])]
    if genre == "barres" and len(noms) > 20:
        return "Trop d'étiquettes pour des barres lisibles : garde les 20 plus importantes."
    unit = {"euro": "€", "euros": "€", "eur": "€", "chf": "CHF", "pourcent": "%"}.get((unit or "").strip().lower(), (unit or "").strip())[:12]
    d = studio.ROOT / "Visuels"
    d.mkdir(parents=True, exist_ok=True)
    import creator
    p = d / f"{creator._slug(title)[:60]}-{time.strftime('%Y%m%d-%H%M%S')}.png"
    nav, tmp = studio.navigateur(), pathlib.Path(tempfile.mkdtemp(prefix="jarvis-graph-"))
    try:
        if not nav:
            return "Graphique impossible : ni Edge ni Chrome sur cet ordinateur."
        fixe = page(title, genre, noms, ss, unit, source, CLAIR).replace("<details>", "<details hidden>").replace("body{margin:0;", "body{margin:0;overflow:hidden;", 1)
        (tmp / "p.html").write_text(fixe, encoding="utf-8")
        studio._ouvre(nav, tmp, f"--window-size=1000,{670 if source else 640}", "--force-device-scale-factor=2", f"--screenshot={tmp / 'p.png'}", (tmp / "p.html").as_uri(), limite=45)
        if not (tmp / "p.png").is_file():
            return "Graphique impossible : le navigateur n'a pas répondu."
        shutil.copyfile(tmp / "p.png", p)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    studio.APERCUS.mkdir(parents=True, exist_ok=True)
    (studio.APERCUS / f"{p.name}.html").write_text(page(title, genre, noms, ss, unit, source, SOMBRE), encoding="utf-8")
    (studio.APERCUS / f"{p.stem}.titre").write_text(title, encoding="utf-8")
    return f"Graphique créé : {p}"


S = {"type": "string"}
SPECS = [("create_chart", "Dessine un graphique net et interactif (barres, colonnes, courbe, parts) et une image PNG, à partir de nombres donnés par l'utilisateur ou lus par un outil. Jamais de valeur inventée. "
          "labels = étiquettes ; series = [{name, values}] ; kind vide = choix automatique ; unit = €, %, kg… Pour analyser un fichier de données, python_run d'abord.",
          {"type": "object", "properties": {"title": S, "labels": {"type": "array", "items": S}, "series": {"type": "array", "items": {"type": "object", "properties": {"name": S, "values": {"type": "array", "items": {"type": "number"}}}, "required": ["values"]}},
                                            "kind": S, "unit": S, "source": S}, "required": ["title", "labels", "series"]})]
FUNCS = {"create_chart": create_chart}
DANGEROUS = set()
