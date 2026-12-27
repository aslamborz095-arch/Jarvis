"""Présentations PowerPoint soignées : 16:9, thèmes, vrais graphiques modifiables, notes de l'orateur.

create_presentation(title, brief) : l'IA prépare un plan structuré (JSON), ce module le met en page.
rendu(title, diapos, theme)      : mise en page seule, utilisée aussi par create_document(format=pptx).
Genres : titre, section, points, chiffres, deux, etapes, graphique, tableau, citation, fin.
"""
import json, re

# fond, texte, texte doux, accent, second, filet
THEMES = {"clair": ("F6F7F4", "18211F", "5C6965", "1F6F5C", "D9822B", "D8DDD8"), "nuit": ("0E141B", "EEF3F7", "93A4B2", "5CC8F2", "F2B35C", "2A3743"),
          "sport": ("111311", "F1F4EE", "9AA396", "C6F04A", "FF7A45", "2E332D"), "papier": ("F6F1E7", "2B2620", "7A6F62", "A4452C", "2F6270", "DED4C2"),
          "acier": ("F2F5F9", "17202E", "5F6D80", "2455C3", "D3572F", "D3DBE6")}
L, H, M = 13.333, 7.5, 0.75      # pouces ; marge

PLAN = """Prépare une présentation : « {t} ». Demande : {b}
{vrai}
Réponds UNIQUEMENT par un JSON : {{"theme":"clair|nuit|sport|papier|acier","diapos":[…]}}
Genres de diapo (champ "genre"), varie-les, jamais deux « points » de suite si un autre genre convient :
- {{"genre":"titre","titre":"…","sous":"…"}} (première)
- {{"genre":"section","titre":"…","sous":"…"}} seulement au-delà de 10 diapos
- {{"genre":"points","titre":"…","points":[{{"t":"idée en 2 à 5 mots","d":"une phrase"}}]}} 3 à 5 points
- {{"genre":"chiffres","titre":"…","chiffres":[{{"v":"48 h","d":"ce que ça mesure"}}]}} 1 à 3 chiffres, donnés ou calculés, jamais inventés
- {{"genre":"deux","titre":"…","gauche":{{"t":"…","l":["…"]}},"droite":{{"t":"…","l":["…"]}}}} comparaison
- {{"genre":"etapes","titre":"…","etapes":[{{"t":"…","d":"…"}}]}} 3 à 5 étapes qui se suivent vraiment
- {{"genre":"graphique","titre":"ce que montre le graphique","type":"barres|courbe|anneau","unite":"€","noms":["…"],"valeurs":[1,2]}} seulement avec des données de la demande
- {{"genre":"tableau","titre":"…","lignes":[["entête","…"],["…","…"]]}} 7 lignes et 5 colonnes au plus
- {{"genre":"citation","texte":"…","auteur":"…"}} seulement une phrase fournie par l'utilisateur
- {{"genre":"fin","titre":"…","sous":"prochaine action"}} (dernière)
Le titre d'une diapo dit son message (« Deux séances suffisent »), pas son sujet (« Fréquence »). {n} diapos environ. Chaque diapo a aussi "notes" : 2 à 4 phrases à dire à l'oral."""


def _t(x):
    if isinstance(x, (list, tuple)):      # l'IA rend parfois une liste de phrases (notes affichées « ['…', '…'] » le 27/12)
        x = " ".join(map(str, x))
    return re.sub(r"\*\*|__|`", "", str(x or "")).strip()


def rendu(title, diapos, theme="clair"):
    from pptx import Presentation
    from pptx.chart.data import CategoryChartData
    from pptx.dml.color import RGBColor
    from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
    from pptx.util import Inches as I, Pt
    import docmaker
    fond, encre, doux, accent, second, filet = (RGBColor.from_string(x) for x in THEMES.get(theme, THEMES["clair"]))
    sombre = theme in ("nuit", "sport")
    police = "Georgia" if theme == "papier" else "Segoe UI Semibold"
    pr = Presentation()
    pr.slide_width, pr.slide_height = I(L), I(H)
    vide = pr.slide_layouts[5]      # « titre seul » : le titre reste un vrai titre (plan, lecteur d'écran)

    def taille(txt, larg, haut, maxi, mini=12):
        """Plus grande taille qui tient dans la boîte (largeur moyenne d'un caractère : 0,52 corps)."""
        for pt in range(maxi, mini - 1, -1):
            par_ligne = max(1, int(larg * 72 / (pt * 0.52)))
            if sum(max(1, -(-len(x) // par_ligne)) for x in txt.split("\n")) * pt * 1.22 <= haut * 72:
                return pt
        return mini

    def boite(s, x, y, w, h, txt, pt, coul=None, gras=False, f=None, ancre=MSO_ANCHOR.TOP, al=PP_ALIGN.LEFT, forme=None):
        b = forme or s.shapes.add_textbox(I(x), I(y), I(w), I(h))
        if forme is not None:
            b.left, b.top, b.width, b.height = I(x), I(y), I(w), I(h)
        tf = b.text_frame
        tf.word_wrap, tf.vertical_anchor = True, ancre
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        for i, l in enumerate(_t(txt).split("\n")):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.alignment, p.line_spacing = al, 1.05
            r = p.add_run()
            r.text = l
            r.font.size, r.font.bold, r.font.name, r.font.color.rgb = Pt(pt), gras, f or "Segoe UI", coul or encre
        return b

    def trait(s, x, y, w, h, coul):
        r = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, I(x), I(y), I(w), I(h))
        r.fill.solid(); r.fill.fore_color.rgb = coul; r.line.fill.background()
        _plat(r)
        return r

    def _plat(f):      # sans l'ombre du style par défaut
        for x in f._element.findall("{http://schemas.openxmlformats.org/presentationml/2006/main}style"):
            f._element.remove(x)

    total = len(diapos)
    for n, d in enumerate(diapos, 1):
        g = d.get("genre") or "points"
        s = pr.slides.add_slide(vide)
        plein = g in ("titre", "section", "fin")
        s.background.fill.solid()
        s.background.fill.fore_color.rgb = accent if g == "section" else fond
        titre = _t(d.get("titre") or (title if g == "titre" else ""))
        if plein:
            clair = (RGBColor.from_string("101410") if sombre else RGBColor.from_string("FFFFFF")) if g == "section" else encre
            pt = taille(titre, L - 3.2, 2.9, 60 if g == "titre" else 50, 28)
            boite(s, M, 1.5, L - 3.2, 3.0, titre, pt, clair, f=police, ancre=MSO_ANCHOR.BOTTOM, forme=s.shapes.title)
            if d.get("sous"):
                boite(s, M, 4.8, L - 4.5, 1.3, d["sous"], taille(_t(d["sous"]), L - 4.5, 1.2, 22), clair if g == "section" else doux)
            if g != "section":
                trait(s, L - 0.42, 0, 0.42, H, accent)
        elif g == "citation":
            txt = "« " + _t(d.get("texte")) .strip("«» ") + " »"
            boite(s, M, 1.4, L - 2 * M - 1, 3.9, txt, taille(txt, L - 2 * M - 1, 3.7, 40, 20), encre, f=police, ancre=MSO_ANCHOR.MIDDLE, forme=s.shapes.title)
            boite(s, M, 5.6, 8, 0.6, d.get("auteur"), 18, accent)
        else:
            pt = taille(titre, L - 2 * M, 1.1, 34, 22)
            boite(s, M, 0.62, L - 2 * M, 1.15, titre, pt, f=police, ancre=MSO_ANCHOR.MIDDLE, forme=s.shapes.title)
            y0, haut = 2.15, 4.55
            if g == "points":
                ps = [p if isinstance(p, dict) else {"t": "", "d": p} for p in (d.get("points") or [])][:7]
                pas = haut / max(3, len(ps))
                corps = min([taille(_t(p.get("d")), (8.0 if any(q.get("t") for q in ps) else 11), pas - 0.2, 20) for p in ps] or [18])
                for i, p in enumerate(ps):
                    y = y0 + i * pas
                    trait(s, M, y, L - 2 * M, 0.012, filet)
                    if any(q.get("t") for q in ps):
                        boite(s, M, y + 0.12, 3.5, pas - 0.2, p.get("t"), taille(_t(p.get("t")), 3.5, pas - 0.2, 21, 13), accent, f=police)
                        boite(s, M + 3.85, y + 0.13, 8.0, pas - 0.2, p.get("d"), corps)
                    else:
                        boite(s, M, y + 0.13, 11.6, pas - 0.2, p.get("d"), corps)
            elif g == "chiffres":
                cs = (d.get("chiffres") or [])[:3]
                w = (L - 2 * M) / max(1, len(cs))
                for i, c in enumerate(cs):
                    boite(s, M + i * w, 2.5, w - 0.5, 1.7, c.get("v"), taille(_t(c.get("v")), w - 0.5, 1.5, 88, 30), accent if i == 0 else encre, f=police, ancre=MSO_ANCHOR.BOTTOM)
                    boite(s, M + i * w, 4.4, w - 0.7, 1.8, c.get("d"), taille(_t(c.get("d")), w - 0.7, 1.7, 20), doux)
            elif g == "deux":
                w = (L - 2 * M - 0.8) / 2
                cols = [d.get("gauche") or {}, d.get("droite") or {}]
                corps = min(taille("\n".join(map(_t, c.get("l") or [""])), w - 0.4, 3.4, 20) for c in cols)
                for i, c in enumerate(cols):
                    x = M + i * (w + 0.8)
                    trait(s, x, y0, w, 0.05, accent if i == 0 else second)
                    boite(s, x, y0 + 0.22, w, 0.6, c.get("t"), 24, f=police)
                    b = boite(s, x, y0 + 1.0, w, 3.5, "\n".join(map(_t, c.get("l") or [])), corps)
                    for p in b.text_frame.paragraphs:
                        p.space_after = Pt(9)
            elif g == "etapes":
                es = (d.get("etapes") or [])[:5]
                w = (L - 2 * M) / max(1, len(es))
                trait(s, M, 2.95, L - 2 * M, 0.03, filet)
                tt = min([taille(_t(e.get("t")), w - 0.35, 0.95, 22, 13) for e in es] or [18])
                td = min([taille(_t(e.get("d")), w - 0.35, 1.9, 18, 12) for e in es] or [16])
                for i, e in enumerate(es):
                    o = s.shapes.add_shape(MSO_SHAPE.OVAL, I(M + i * w), I(2.665), I(0.6), I(0.6))
                    o.fill.solid(); o.fill.fore_color.rgb = accent; o.line.fill.background(); _plat(o)
                    tf = o.text_frame
                    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
                    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER; tf.vertical_anchor = MSO_ANCHOR.MIDDLE
                    r = p.add_run(); r.text = str(i + 1); r.font.size, r.font.bold, r.font.color.rgb = Pt(18), True, fond
                    boite(s, M + i * w, 3.55, w - 0.35, 1.0, e.get("t"), tt, f=police)
                    boite(s, M + i * w, 4.6, w - 0.35, 2.0, e.get("d"), td, doux)
            elif g == "graphique" and d.get("valeurs"):
                vs = [_nb(v) for v in d["valeurs"]]
                noms = [_t(x) for x in (d.get("noms") or [])][:len(vs)] + [""] * (len(vs) - len(d.get("noms") or []))
                cd = CategoryChartData(); cd.categories = noms; cd.add_series(_t(d.get("unite")) or titre, vs)
                typ = {"courbe": XL_CHART_TYPE.LINE_MARKERS, "anneau": XL_CHART_TYPE.DOUGHNUT}.get(d.get("type"), XL_CHART_TYPE.COLUMN_CLUSTERED)
                ch = s.shapes.add_chart(typ, I(M), I(y0 - 0.1), I(L - 2 * M), I(haut + 0.25), cd).chart
                ch.has_title, ch.font.size, ch.font.name, ch.font.color.rgb = False, Pt(16), "Segoe UI", doux
                ch.has_legend = d.get("type") == "anneau"
                pl = ch.plots[0]
                pl.has_data_labels = True
                dl = pl.data_labels
                u = _t(d.get("unite"))[:8].replace('"', "")
                dl.number_format, dl.number_format_is_linked = '#,##0.##' + (f'" {u}"' if u else "") if any(v % 1 for v in vs) else '#,##0' + (f'" {u}"' if u else ""), False
                dl.font.size, dl.font.bold, dl.font.color.rgb = Pt(16), True, encre
                if d.get("type") == "anneau":
                    ch.legend.position, ch.legend.include_in_layout, ch.legend.font.size = XL_LEGEND_POSITION.RIGHT, False, Pt(18)
                    dl.font.color.rgb = fond
                    for i in range(len(vs)):
                        pt_ = pl.series[0].points[i]
                        pt_.format.fill.solid(); pt_.format.fill.fore_color.rgb = (accent, second, doux, encre, filet)[i % 5]
                else:
                    ch.value_axis.visible = False
                    ch.value_axis.has_major_gridlines = False
                    if min(vs) >= 0:
                        ch.value_axis.minimum_scale = 0
                    ch.category_axis.format.line.color.rgb = filet
                    se = pl.series[0]
                    if d.get("type") == "courbe":
                        se.smooth = False
                        se.format.line.color.rgb, se.format.line.width = accent, Pt(3)
                        se.marker.format.fill.solid(); se.marker.format.fill.fore_color.rgb = accent
                        dl.position = XL_LABEL_POSITION.ABOVE
                    else:
                        pl.gap_width = 60
                        se.format.fill.solid(); se.format.fill.fore_color.rgb = accent
            elif g == "tableau" and d.get("lignes"):
                ls = [list(map(_t, l))[:6] for l in d["lignes"] if l][:9]
                nc = max(map(len, ls))
                pas = min(0.62, haut / len(ls))
                tb = s.shapes.add_table(len(ls), nc, I(M), I(y0), I(L - 2 * M), I(pas * len(ls)))
                tb._element.graphic.graphicData.tbl.tblPr.set("bandRow", "0")
                tb._element.graphic.graphicData.tbl.tblPr.find("{http://schemas.openxmlformats.org/drawingml/2006/main}tableStyleId").text = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"      # sans quadrillage
                corps = 18 if nc <= 4 and len(ls) <= 7 and max(len(c) for l in ls for c in l) < 34 else 14
                for i, l in enumerate(ls):
                    tb.table.rows[i].height = I(pas)
                    for j in range(nc):
                        c = tb.table.cell(i, j)
                        c.fill.solid(); c.fill.fore_color.rgb = accent if i == 0 else fond
                        c.vertical_anchor = MSO_ANCHOR.MIDDLE
                        p = c.text_frame.paragraphs[0]
                        v = l[j] if j < len(l) else ""
                        r = p.add_run(); r.text = v
                        r.font.size, r.font.name, r.font.bold, r.font.color.rgb = Pt(corps), "Segoe UI", i == 0, fond if i == 0 else encre
                        if i and re.fullmatch(r"[-+]?[\d  ., ]+ ?(?:€|%|h|min|kg|CHF)?", v):
                            p.alignment = PP_ALIGN.RIGHT
            boite(s, L - M - 1.5, 6.98, 1.5, 0.3, f"{n} / {total}", 11, doux, al=PP_ALIGN.RIGHT)
            boite(s, M, 6.98, 8, 0.3, title, 11, doux)
        if d.get("notes"):
            s.notes_slide.notes_text_frame.text = _t(d["notes"])
    p = docmaker._out(title, "pptx")
    pr.save(p)
    try:
        import studio
        studio.APERCUS.mkdir(parents=True, exist_ok=True)
        (studio.APERCUS / f"{p.stem}.html").write_text(apercu(title, diapos, theme), encoding="utf-8")
    except Exception as e:
        print(f"[diapo] aperçu : {type(e).__name__} {e}", flush=True)
    return p


def apercu(title, diapos, theme="clair"):
    """Les mêmes diapos en page web, pour les montrer tout de suite dans l'interface (PowerPoint reste le vrai fichier)."""
    import html as h
    f, e, d, a, s, l = ("#" + x for x in THEMES.get(theme, THEMES["clair"]))
    t = lambda x: h.escape(_t(x)).replace("\n", "<br>")
    out = []
    for n, x in enumerate(diapos, 1):
        g, c = x.get("genre") or "points", ""
        if g in ("titre", "section", "fin"):
            c = f"<h1>{t(x.get('titre') or title)}</h1><p class=d>{t(x.get('sous'))}</p>"
        elif g == "citation":
            c = f"<h1>« {t(x.get('texte'))} »</h1><p class=a>{t(x.get('auteur'))}</p>"
        else:
            c = f"<h2>{t(x.get('titre'))}</h2>"
            if g == "points":
                c += "<dl>" + "".join(f"<div><dt>{t(p.get('t') if isinstance(p, dict) else '')}</dt><dd>{t(p.get('d') if isinstance(p, dict) else p)}</dd></div>" for p in x.get("points") or []) + "</dl>"
            elif g == "chiffres":
                c += "<div class=r>" + "".join(f"<div><b class=v>{t(p.get('v'))}</b><p class=d>{t(p.get('d'))}</p></div>" for p in x.get("chiffres") or []) + "</div>"
            elif g == "deux":
                c += "<div class=r>" + "".join(f"<div class=c><h3>{t(k.get('t'))}</h3>" + "".join(f"<p>{t(i)}</p>" for i in k.get("l") or []) + "</div>" for k in (x.get("gauche") or {}, x.get("droite") or {})) + "</div>"
            elif g == "etapes":
                c += "<div class=r>" + "".join(f"<div><b class=n>{i}</b><h3>{t(p.get('t'))}</h3><p class=d>{t(p.get('d'))}</p></div>" for i, p in enumerate(x.get("etapes") or [], 1)) + "</div>"
            elif g == "graphique":
                vs = [_nb(v) for v in x.get("valeurs") or []]
                m = max(vs + [0]) or 1
                c += "<div class='r g'>" + "".join(f"<div><small>{v:g} {t(x.get('unite'))}</small><i style='height:{max(1, v / m * 34):.1f}cqh'></i><small>{t(k)}</small></div>" for k, v in zip(list(x.get("noms") or []) + [""] * len(vs), vs)) + "</div>"
            elif g == "tableau":
                c += "<table>" + "".join("<tr>" + "".join(f"<td>{t(k)}</td>" for k in li) + "</tr>" for li in x.get("lignes") or []) + "</table>"
        out.append(f"<section class='{g if g in ('titre', 'section', 'fin', 'citation') else 'p'}'>{c}<em>{n} / {len(diapos)}</em></section>")
    return f"""<!DOCTYPE html><html lang=fr><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>{h.escape(title)}</title><style>
*{{box-sizing:border-box;margin:0}}html{{scrollbar-width:thin}}body{{background:#0a1218;padding:14px;display:grid;gap:14px;font:400 16px "Segoe UI",system-ui,sans-serif}}
section{{container-type:size;position:relative;aspect-ratio:16/9;width:100%;max-width:1200px;margin:auto;border-radius:10px;overflow:hidden;background:{f};color:{e}}}section>*{{margin-left:6cqw;margin-right:6cqw}}
h1,h2,h3,dt,.v{{font-family:{"Georgia,serif" if theme == "papier" else '"Segoe UI Semibold","Segoe UI",system-ui,sans-serif'};font-weight:600;text-wrap:balance}}
h1{{font-size:6cqw;line-height:1.08;margin-top:20cqh;max-width:80cqw}}h1+p{{font-size:2.3cqw;margin-top:3cqh;max-width:70cqw}}.titre,.fin{{border-right:3cqw solid {a}}}.section{{background:{a};color:{f}}}.citation h1{{font-size:4.4cqw}}
h2{{font-size:3.3cqw;line-height:1.15;padding-top:9cqh;margin-bottom:6cqh}}h3{{font-size:2.1cqw;margin-bottom:1.5cqh}}p,dd,td{{font-size:1.75cqw;line-height:1.35}}.d{{color:{d}}}.a{{color:{a}}}
dl div{{display:grid;grid-template-columns:24cqw 1fr;gap:2cqw;border-top:1px solid {l};padding:1.8cqh 0}}dt{{color:{a};font-size:1.9cqw}}dt:empty{{display:none}}dt:empty+dd{{grid-column:1/3}}
.r{{display:flex;gap:4cqw;margin-top:9cqh}}.r>div{{flex:1}}.v{{font-size:7cqw;line-height:1.1;display:block;margin-bottom:2cqh}}.r>div:first-child .v{{color:{a}}}.c{{border-top:3px solid {a};padding-top:2.5cqh}}.c+.c{{border-color:{s}}}.c p{{margin-bottom:1.5cqh}}
.n{{display:grid;place-items:center;width:4.4cqw;height:4.4cqw;border-radius:50%;background:{a};color:{f};font-size:1.7cqw;margin-bottom:3cqh}}.g{{align-items:end;text-align:center;gap:2.5cqw;margin-top:4cqh}}.g i{{display:block;background:{a};margin:1cqh 0;border-radius:3px 3px 0 0}}small{{font-size:1.5cqw}}
table{{width:calc(100% - 12cqw);border-collapse:collapse}}td{{padding:1.6cqh 1cqw;border-bottom:1px solid {l}}}tr:first-child td{{background:{a};color:{f};font-weight:600}}em{{position:absolute;right:0;bottom:3cqh;font-size:1.1cqw;font-style:normal;color:{d}}}
</style></head><body>{"".join(out)}</body></html>"""


def _nb(v):
    try:
        return float(re.sub(r"[^\d.,-]", "", str(v)).replace(",", ".") or 0)
    except ValueError:
        return 0.0


def depuis_blocs(title, blocks):
    """Markdown déjà découpé par docmaker.parse → diapos."""
    out, cur = [{"genre": "titre", "titre": title}], None
    for k, v in blocks:
        if k in ("h1", "h2", "page") or cur is None:
            cur = {"genre": "points", "titre": v if k in ("h1", "h2") else "", "points": []}
            if k == "h1" and _t(v).lower() == title.lower():
                cur["titre"] = ""
            out.append(cur)
            if k in ("h1", "h2", "page"):
                continue
        if k == "table":
            out.append({"genre": "tableau", "titre": cur["titre"] or title, "lignes": v})
            cur = {"genre": "points", "titre": cur["titre"], "points": cur["points"]} if not cur["points"] else cur
            continue
        for l in v if k in ("ul", "ol") else [v]:
            m = re.match(r"^\**([^:*]{2,40}?)\** ?: \**(.+)$", str(l))
            cur["points"].append({"t": m[1], "d": m[2]} if m else {"t": "", "d": l})
    fin = []
    for d in out:
        if d["genre"] == "points":
            ps = d["points"]
            if not all(p["t"] for p in ps):
                ps = [{"t": "", "d": (p["t"] + " : " if p["t"] else "") + p["d"]} for p in ps]
            for i in range(0, len(ps), 6):      # avant : tout ce qui dépassait dix lignes disparaissait
                fin.append({**d, "titre": d["titre"] + (" (suite)" if i and d["titre"] else ""), "points": ps[i:i + 6]})
        else:
            fin.append(d)
    return fin


GENERAL = """Sujet général. N'invente AUCUN chiffre, pourcentage, statistique, étude, loi ni nom d'organisme : seulement ceux de la demande. Pas de repère entre crochets, pas de coordonnées, rien sur l'utilisateur."""


def sans_invention(ds, brief):
    """« 100 % des services concernés » (27/12) : un chiffre mis en grand qui ne vient pas de la demande est retiré, comme les graphiques sans données."""
    ok = {x.lstrip("0") or "0" for x in re.findall(r"\d+", brief)}
    connu = lambda v: all((x.lstrip("0") or "0") in ok for x in re.findall(r"\d+", str(v)))
    out = []
    for d in ds:
        if d.get("genre") == "chiffres":
            d = {**d, "chiffres": [c for c in d.get("chiffres") or [] if isinstance(c, dict) and connu(c.get("v"))]}
            if not d["chiffres"]:
                continue
        if d.get("genre") == "graphique" and not all(connu(v) for v in d.get("valeurs") or [""]):
            continue
        out.append(d)
    return out or [{"genre": "titre"}]


def create_presentation(title: str, brief: str, slides: int = 8, theme: str = ""):
    import creator, studio
    studio._etape("PLAN")
    perso = re.search(r"\b(?:mon|ma|mes|moi|mien\w*|coach\w*|lutte)\b", title + " " + brief, re.I)
    rep = creator._llm(PLAN.format(t=title, b=brief[:9000], n=max(3, min(int(slides or 8), 25)), vrai=creator.VRAI.format(f=creator._faits(brief)) if perso else GENERAL), 6500, False)
    m = re.search(r"(?s)\{.*\}", rep)
    try:
        d = json.loads(m.group(0)) if m else {}
        ds = [x for x in d.get("diapos") or [] if isinstance(x, dict)]
    except ValueError:
        ds = []
    if not ds:
        return "Présentation impossible : l'IA n'a pas rendu de plan complet (quota ?). Réessaie dans un moment."
    ds = sans_invention(ds, title + " " + brief)
    if ds[0].get("genre") != "titre":
        ds.insert(0, {"genre": "titre", "titre": title})
    studio._etape("MISE EN PAGE")
    p = rendu(title, ds, theme if theme in THEMES else d.get("theme", "clair"))
    vides = list(dict.fromkeys(x.lower() for x in re.findall(r"\[([^\[\]\n]{3,50})\]", json.dumps([{k: v for k, v in x.items()} for x in ds], ensure_ascii=False)) if re.fullmatch(r"[A-Za-zÀ-ÿ' -]+", x)))[:8]
    return f"Présentation créée : {p} ({len(ds)} diapos, avec notes à dire)." + (f" À compléter : {', '.join(vides)}." if vides else "")


S = {"type": "string"}
SPECS = [("create_presentation", "Crée une présentation PowerPoint soignée (diaporama, pitch, exposé, formation, bilan) avec mise en page variée, vrais graphiques et notes de l'orateur. brief = sujet, public et TOUTES les données fournies par l'utilisateur. "
          "theme facultatif : clair, nuit, sport, papier, acier.",
          {"type": "object", "properties": {"title": S, "brief": S, "slides": {"type": "integer"}, "theme": S}, "required": ["title", "brief"]})]
FUNCS = {"create_presentation": create_presentation}
