"""Création de vrais documents (comme Claude) : Word, PDF, Excel, PowerPoint, Markdown, rangés dans Documents\\Jarvis.

Le contenu s'écrit en Markdown simple :
  # Titre, ## Sous-titre, ### …, - puce, 1. liste, **gras**, lignes de tableau | a | b |, ligne vide = paragraphe,
  « --- » = nouvelle page (Word/PDF) ou nouvelle diapo (PowerPoint).
Excel : chaque tableau Markdown devient une feuille (« ## Nom » juste avant = nom de la feuille) ; sinon une ligne par ligne.
"""
import glob, json, threading
import re, uuid, pathlib, datetime


_CIBLE = [None]      # retouche : on réécrit le même fichier au lieu d'en créer un autre


def _out(title, ext):
    if _CIBLE[0]:
        return _CIBLE[0]
    d = pathlib.Path.home() / "Documents" / "Jarvis"
    d.mkdir(parents=True, exist_ok=True)
    name = re.sub(r'[<>:"/\\|?*\n\r\t]+', " ", title).strip()[:80] or "Document Jarvis"
    p = d / f"{name}.{ext}"
    if p.exists():
        p = d / f"{name} {datetime.datetime.now():%Y-%m-%d %H%M}.{ext}"
    return p


class Serre(str):
    """Ligne suivie d'une autre sans ligne vide (adresse, signature) : pas d'espace entre les deux."""


def parse(md):
    """→ liste de blocs (kind, data) : h1/h2/h3, p, ul, ol, table, page."""
    blocks, table, lst, brk, prec = [], [], None, True, ""
    def flush():
        nonlocal table, lst
        if table:
            rows = [[re.sub(r"\s*<br\s*/?>\s*", "\n", c, flags=re.I).strip() for c in r.strip().strip("|").split("|")] for r in table
                    if not re.match(r"^\s*\|?\s*:?-{2,}", r)]
            blocks.append(("table", rows))
            table = []
        if lst:
            blocks.append(lst)
            lst = None
    for line in md.replace("\r", "").split("\n"):
        s = line.rstrip()
        if not s.strip().startswith("|"):
            s = re.sub(r"\s*<br\s*/?>\s*", " ", s, flags=re.I)
        if s.strip().startswith("|"):
            if lst:
                blocks.append(lst); lst = None
            table.append(s); continue
        if table:
            flush()
        m = re.match(r"^(#{1,3})\s+(.*)", s)
        if m:
            flush(); brk = True; blocks.append((f"h{len(m.group(1))}", m.group(2).strip())); continue
        if s.strip() == "---":
            flush(); blocks.append(("page", None)); continue
        m = re.match(r"^\s*[-*•]\s+(.*)", s)
        if m:
            if not lst or lst[0] != "ul":
                flush(); lst = ("ul", [])
            lst[1].append(m.group(1)); continue
        m = re.match(r"^\s*\d+[.)]\s+(.*)", s)
        if m:
            if not lst or lst[0] != "ol":
                flush(); lst = ("ol", [])
            lst[1].append(m.group(1)); continue
        if not s.strip():
            flush(); brk = True; continue
        if lst:
            flush()
        if blocks and blocks[-1][0] == "p" and not brk and not (len(prec) < 62 and re.match(r"[A-ZÀ-Ý\d\[(]", s.strip())):   # lignes consécutives = même paragraphe, sauf lignes courtes (adresse, signature)
            blocks[-1] = ("p", blocks[-1][1] + " " + s.strip())
        else:
            if blocks and blocks[-1][0] == "p" and not brk:
                blocks[-1] = ("p", Serre(blocks[-1][1]))
            blocks.append(("p", s.strip()))
        brk, prec = False, s.strip()
        continue
    flush()
    return blocks


def _runs(par, text):
    """Ajoute du texte avec **gras** à un paragraphe Word."""
    for i, part in enumerate(re.split(r"\*\*", text)):
        if part:
            par.add_run(part).bold = bool(i % 2)


ACCENT = "1F5F52"
LETTRE = re.compile(r"(?i)(lettre|courrier)\b")


def _unites(blocks):
    """« 30 » dans une colonne de montants en € → « 30 € »."""
    for k, v in blocks:
        for j in range(1, len(v[0]) if k == "table" and v else 0):
            c = [r[j].strip() for r in v[1:] if j < len(r) and r[j].strip()]
            u = [x[-1] for x in c if re.fullmatch(r"[\d\s,.]*\d\s*€", x)]
            nus = [x for x in c if re.fullmatch(r"\d[\d\s]*(?:[,.]\d+)?", x)]
            if nus and len(u) + len(nus) == len(c) and len(u) > len(nus):
                for r in v[1:]:
                    if j < len(r) and r[j].strip() in nus:
                        r[j] = r[j].strip() + " €"
    return blocks


def _totaux(blocks):
    """Ligne « Total » laissée vide par l'IA : la somme est calculée ici."""
    for k, v in blocks:
        if k != "table" or len(v) < 4 or not re.match(r"(?i)\W*total", v[-1][0] if v[-1] else ""):
            continue
        for j in range(1, len(v[0])):
            if j < len(v[-1]) and v[-1][j].strip():
                continue
            u = [re.fullmatch(r"\**\s*(-?[\d\s]*\d(?:[,.]\d+)?)\s*(€|CHF|kg|km|h|min)?\s*\**", r[j].strip()) if j < len(r) else None for r in v[1:-1]]
            if not all(u) or len({m[2] for m in u}) > 1 or not u[0][2]:
                continue
            x = sum(float(re.sub(r"\s", "", m[1]).replace(",", ".")) for m in u)
            v[-1] += [""] * (j + 1 - len(v[-1]))
            v[-1][j] = (f"{x:,.0f}" if abs(x - round(x)) < 0.005 else f"{x:,.2f}").replace(",", " ").replace(".", ",") + f" {u[0][2]}"
    return blocks


def _droite(t):
    return bool(re.fullmatch(r"[-+]?[\d  ., ]+ ?(?:€|%|h|min|kg|km|CHF|francs?)?", t.strip())) and any(c.isdigit() for c in t)


def _docx(title, blocks):
    import docx
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH as AL
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt, RGBColor
    d = docx.Document()
    lettre = bool(LETTRE.match(title))
    sec = d.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.3)
    sec.top_margin, sec.bottom_margin = Cm(2.2), Cm(2.0)
    coul = RGBColor.from_string(ACCENT)
    st = d.styles

    def police(x, nom):
        x.font.name = nom
        rf = x.element.get_or_add_rPr().get_or_add_rFonts()
        for k in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
            rf.attrib.pop(qn(k), None)
        rf.set(qn("w:eastAsia"), nom)
    n = st["Normal"]
    police(n, "Calibri"); n.font.size = Pt(11)
    n.paragraph_format.space_after, n.paragraph_format.line_spacing = Pt(7), 1.12
    for nom, pt, av, ap in (("Title", 27, 0, 14), ("Heading 1", 17, 20, 6), ("Heading 2", 13.5, 15, 4), ("Heading 3", 11.5, 10, 3)):
        x = st[nom]
        police(x, "Calibri"); x.font.size, x.font.bold = Pt(pt), True
        x.font.color.rgb = RGBColor(0x1B, 0x24, 0x22) if nom in ("Title", "Heading 3") else coul
        x.paragraph_format.space_before, x.paragraph_format.space_after, x.paragraph_format.keep_with_next = Pt(av), Pt(ap), True
        for bord in x.element.findall(".//" + qn("w:pBdr")):
            bord.getparent().remove(bord)
    for nom in ("List Bullet", "List Number"):
        st[nom].paragraph_format.space_after = Pt(3)
    d.core_properties.title, d.core_properties.author, d.core_properties.language = title, "", "fr-FR"

    def champ(par, code):
        for typ, txt in (("begin", None), (None, code), ("end", None)):
            r = par.add_run(); r.font.size, r.font.color.rgb = Pt(9), RGBColor(0x7A, 0x86, 0x82)
            e = OxmlElement("w:fldChar" if typ else "w:instrText")
            e.set(qn("w:fldCharType"), typ) if typ else setattr(e, "text", txt)
            r._r.append(e)

    def fond(cel, hexa):
        e = OxmlElement("w:shd"); e.set(qn("w:val"), "clear"); e.set(qn("w:fill"), hexa); cel._tc.get_or_add_tcPr().append(e)
    if not lettre:
        pied = sec.footer.paragraphs[0]
        pied.alignment = AL.RIGHT
        champ(pied, "PAGE"); r = pied.add_run(" / "); r.font.size, r.font.color.rgb = Pt(9), RGBColor(0x7A, 0x86, 0x82); champ(pied, "NUMPAGES")
        if not blocks or blocks[0] != ("h1", title):      # une lettre commence par l'expéditeur, pas par un titre
            d.add_heading(title, 0)
    num = 0
    for i, (k, v) in enumerate(blocks):
        if k in ("h1", "h2", "h3"):
            d.add_heading(_net(v), 0 if i == 0 and (k, v) == ("h1", title) else int(k[1]))
        elif k == "p":
            p = d.add_paragraph()
            _runs(p, v)
            if isinstance(v, Serre):
                p.paragraph_format.space_after = Pt(0)
            elif lettre:
                p.paragraph_format.space_after = Pt(13)
        elif k in ("ul", "ol"):
            num += k == "ol"
            for j, it in enumerate(v, 1):
                if k == "ul":
                    _runs(d.add_paragraph(style="List Bullet"), it)
                else:      # numéros écrits : Word continuait la numérotation d'une liste à l'autre
                    p = d.add_paragraph(); p.paragraph_format.left_indent, p.paragraph_format.first_line_indent, p.paragraph_format.space_after = Cm(0.9), Cm(-0.7), Pt(3)
                    p.paragraph_format.tab_stops.add_tab_stop(Cm(0.9))
                    r = p.add_run(f"{j}.\t"); r.bold, r.font.color.rgb = True, coul
                    _runs(p, it)
        elif k == "table" and v:
            nc = max(len(r) for r in v)
            t = d.add_table(rows=0, cols=nc)
            t.alignment = WD_TABLE_ALIGNMENT.CENTER
            b = OxmlElement("w:tblBorders")
            for cote in ("top", "bottom", "insideH"):
                e = OxmlElement(f"w:{cote}")
                for a_, val in (("val", "single"), ("sz", "4"), ("color", "D5DCD8")):
                    e.set(qn(f"w:{a_}"), val)
                b.append(e)
            t._tbl.tblPr.append(b)
            for i2, row in enumerate(v):
                ligne = t.add_row()
                e = OxmlElement("w:cantSplit"); ligne._tr.get_or_add_trPr().append(e)
                if i2 == 0:
                    ligne._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))      # en-tête répété à chaque page
                for j, c in enumerate(row + [""] * (nc - len(row))):
                    p = ligne.cells[j].paragraphs[0]
                    p.paragraph_format.space_before = p.paragraph_format.space_after = Pt(4)
                    _runs(p, c)
                    if _droite(c):
                        p.alignment = AL.RIGHT
                    if i2 == 0:
                        fond(ligne.cells[j], ACCENT)
                        if all(_droite(x[j]) or not x[j].strip() for x in v[1:] if j < len(x)) and len(v) > 1:
                            p.alignment = AL.RIGHT
                        for r in p.runs:
                            r.bold, r.font.color.rgb = True, RGBColor(255, 255, 255)
                    elif re.match(r"(?i)\W*total", row[0] if row else ""):
                        for r in p.runs:
                            r.bold = True
            d.add_paragraph().paragraph_format.space_after = Pt(2)
        elif k == "page":
            d.add_page_break()
    p = _out(title, "docx")
    d.save(p)
    _apercu(p, title, blocks)
    return p


def _net(x):
    return re.sub(r"\*\*|__|`", "", str(x or ""))


def en_html(title, blocks, papier=True):
    """Le document en page web : aperçu dans l'interface et impression PDF."""
    import html as h
    t = lambda x: re.sub(r"(https?://[^\s<)]+)", r'<a href="\1">\1</a>', re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", h.escape(str(x))).replace("**", "")).replace("\n", "<br>")
    lettre, out = bool(LETTRE.match(title)), []
    if not lettre and (not blocks or blocks[0] != ("h1", title)):
        out.append(f"<h1 class=titre>{h.escape(title)}</h1>")
    for i, (k, v) in enumerate(blocks):
        if k in ("h1", "h2", "h3"):
            out.append(f"<{k}{' class=titre' if i == 0 and (k, v) == ('h1', title) else ''}>{t(v)}</{k}>")
        elif k == "p":
            out.append(f"<p{' class=s' if isinstance(v, Serre) else ' class=l' if lettre else ''}>{t(v)}</p>")
        elif k in ("ul", "ol"):
            out.append(f"<{k}>" + "".join(f"<li>{t(x)}</li>" for x in v) + f"</{k}>")
        elif k == "table" and v:
            nc = max(map(len, v))
            dr = [len(v) > 1 and all(_droite(r[j]) or not r[j].strip() for r in v[1:] if j < len(r)) for j in range(nc)]
            li = lambda r, b: f"<tr{' class=tot' if re.match(r'(?i)[^a-z]*total', r[0] if r else '') else ''}>" + "".join(f"<{b}{' class=n' if dr[j] or _droite(c) else ''}>{t(c)}</{b}>" for j, c in enumerate(r + [""] * (nc - len(r)))) + "</tr>"
            out.append(f"<table><thead>{li(v[0], 'th')}</thead><tbody>" + "".join(li(r, "td") for r in v[1:]) + "</tbody></table>")
        elif k == "bars" and v[1]:
            haut = max(abs(x) for _, x, _ in v[1]) or 1
            out.append(f"<h3>{t(v[0])}</h3><div class=g>" + "".join(f"<span>{t(n)}</span><i><b style='width:{max(0, x) / haut * 100:.1f}%'></b></i><span class=n>{t(e)}</span>" for n, x, e in v[1]) + "</div>")
        elif k == "page":
            out.append("<div class=saut></div>")
    ecran = "@media screen{body{background:#0a1218;padding:18px}main{max-width:820px;margin:auto;background:#fff;padding:7% 8%;border-radius:8px}.saut{border-top:1px dashed #c9d2ce;margin:28px 0}}"
    pages = "" if lettre else '@bottom-right{content:counter(page) " / " counter(pages);font:9pt "Segoe UI",sans-serif;color:#7a8682}'
    return f"""<!DOCTYPE html><html lang=fr><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>{h.escape(title)}</title><style>
@page{{size:A4;margin:21mm 21mm 20mm;{pages}}}*{{box-sizing:border-box}}html{{scrollbar-width:thin;scrollbar-color:#3a5563 #0a1218}}body{{margin:0;color:#1b2422;font:10.8pt/1.5 "Segoe UI",Calibri,system-ui,sans-serif;-webkit-print-color-adjust:exact;print-color-adjust:exact;overflow-wrap:break-word}}{ecran}
h1,h2,h3{{line-height:1.22;break-after:avoid;text-wrap:balance}}.titre{{font-size:25pt;font-weight:650;letter-spacing:-.01em;margin:0 0 16pt;padding-bottom:12pt;border-bottom:2.5pt solid #{ACCENT};color:#1b2422}}h1{{font-size:17pt;color:#{ACCENT};margin:22pt 0 6pt}}h2{{font-size:13.5pt;color:#{ACCENT};margin:17pt 0 5pt}}h3{{font-size:11.3pt;margin:12pt 0 3pt}}
p{{margin:0 0 7.5pt;orphans:3;widows:3}}.s{{margin:0}}.l{{margin-bottom:13pt}}ul,ol{{margin:0 0 9pt;padding-left:17pt}}li{{margin-bottom:3.5pt;break-inside:avoid}}li::marker{{color:#{ACCENT};font-weight:600}}a{{color:#{ACCENT}}}
table{{width:100%;border-collapse:collapse;margin:6pt 0 13pt;font-size:10pt;font-variant-numeric:tabular-nums}}thead{{display:table-header-group}}tr{{break-inside:avoid}}th{{background:#{ACCENT};color:#fff;font-weight:600;text-align:left}}td,th{{padding:5.5pt 8pt;border-bottom:.6pt solid #d5dcd8;vertical-align:top}}.n{{text-align:right;white-space:nowrap}}.tot td{{font-weight:650;border-top:1.2pt solid #{ACCENT}}}.saut{{break-after:page}}.g{{display:grid;grid-template-columns:auto 1fr auto;gap:7pt 10pt;align-items:center;font-size:10pt}}.g i{{display:block;height:11pt}}.g b{{display:block;height:100%;background:#{ACCENT};border-radius:0 3pt 3pt 0}}
</style></head><body><main>{"".join(out)}</main></body></html>"""


def _apercu(p, title, blocks):
    montre(p, en_html(title, blocks))


def montre(p, page):
    """Aperçu dans l'interface, et vignette pour la galerie (faite à part : l'utilisateur n'attend pas)."""
    try:
        import studio
        studio.APERCUS.mkdir(parents=True, exist_ok=True)
        f = studio.APERCUS / f"{p.name}.html"
        f.write_text(page, encoding="utf-8")
        studio.vignette(f, studio.APERCUS / f"{p.name}.png")
    except Exception as e:
        print(f"[document] aperçu : {type(e).__name__} {e}", flush=True)


def imprime(page, dest):
    """Page HTML → PDF A4 par Edge ou Chrome. Faux si aucun navigateur ne répond."""
    import shutil, studio, tempfile
    nav = studio.navigateur()
    if not nav:
        return False
    d = pathlib.Path(tempfile.mkdtemp(prefix="jarvis-pdf-"))
    try:
        (d / "p.html").write_text(page, encoding="utf-8")
        studio._ouvre(nav, d, "--no-pdf-header-footer", f"--print-to-pdf={d / 'p.pdf'}", (d / "p.html").as_uri(), limite=60)
        if (d / "p.pdf").is_file() and (d / "p.pdf").stat().st_size > 1500:
            shutil.copyfile(d / "p.pdf", dest)
            return True
    except PermissionError:
        raise
    except Exception as e:
        print(f"[document] pdf : {type(e).__name__} {str(e)[:100]}", flush=True)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return False


def _pdf(title, blocks):
    """PDF mis en page par Edge ou Chrome ; sans navigateur, version simple."""
    p = _out(title, "pdf")
    if imprime(en_html(title, blocks), p):
        _apercu(p, title, blocks)
        return p
    return _pdf_simple(title, blocks)


def _pdf_simple(title, blocks):
    from fpdf import FPDF
    pdf = FPDF()
    pdf.set_auto_page_break(True, 15)
    pdf.add_page()
    font = "Helvetica"
    for cand in (r"C:\Windows\Fonts\arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if pathlib.Path(cand).exists():
            pdf.add_font("U", "", cand)
            bold = cand.replace("arial.ttf", "arialbd.ttf").replace("DejaVuSans.ttf", "DejaVuSans-Bold.ttf")
            pdf.add_font("U", "B", bold if pathlib.Path(bold).exists() else cand)
            font = "U"
            break
    W = pdf.w - pdf.l_margin - pdf.r_margin

    def txt(s):
        s = s.replace("**", "")
        return s if font == "U" else s.encode("latin-1", "replace").decode("latin-1")
    pdf.set_font(font, "B", 20); pdf.multi_cell(W, 10, txt(title), new_x="LMARGIN", new_y="NEXT"); pdf.ln(3)
    sizes = {"h1": 16, "h2": 14, "h3": 12}
    for k, v in blocks:
        if k in sizes:
            if k == "h1" and v == title:
                continue
            pdf.ln(2); pdf.set_font(font, "B", sizes[k]); pdf.multi_cell(W, 8, txt(v), new_x="LMARGIN", new_y="NEXT"); pdf.ln(1)
        elif k == "p":
            pdf.set_font(font, "", 11); pdf.multi_cell(W, 6, txt(v), new_x="LMARGIN", new_y="NEXT"); pdf.ln(2)
        elif k in ("ul", "ol"):
            pdf.set_font(font, "", 11)
            for i, it in enumerate(v, 1):
                pdf.multi_cell(W, 6, txt(("• " if k == "ul" else f"{i}. ") + it), new_x="LMARGIN", new_y="NEXT")
            pdf.ln(2)
        elif k == "table" and v:
            cols = max(len(r) for r in v)
            with pdf.table(col_widths=[1] * cols, text_align="LEFT") as t:
                for i, row in enumerate(v):
                    pdf.set_font(font, "B" if i == 0 else "", 10)
                    r = t.row()
                    for c in row + [""] * (cols - len(row)):
                        r.cell(txt(c))
            pdf.ln(3)
        elif k == "page":
            pdf.add_page()
    p = _out(title, "pdf")
    pdf.output(str(p))
    return p


def _xlsx(title, blocks):
    import openpyxl
    from openpyxl.styles import Font, PatternFill
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    name = None
    for k, v in blocks:
        if k in ("h1", "h2", "h3"):
            name = v
        elif k == "table" and v:
            ws = wb.create_sheet(re.sub(r"[\[\]:*?/\\]", " ", name or f"Feuille {len(wb.sheetnames) + 1}")[:31])
            for row in v:
                ws.append([_num(c) for c in row])
            for r, l in enumerate(v[1:], 2):
                for j, t in enumerate(l, 1):
                    u = _unite(t)
                    if u:      # « 600 € » reste un nombre, qui se calcule
                        ws.cell(r, j).value, ws.cell(r, j).number_format = u
            _total(ws)
            from openpyxl.styles import Alignment, Border, Side
            fin = Side(style="thin", color="D5DCD8")
            for j, col in enumerate(ws.iter_cols(min_row=1, max_row=ws.max_row), 1):
                brut = [r[j - 1] if j - 1 < len(r) else "" for r in v]
                nombre = False
                for c, t in zip(col, brut):
                    if isinstance(c.value, (int, float)) or str(c.value or "").startswith("="):
                        nombre = c.row > 1 or nombre
                    c.border = Border(bottom=fin)
                    c.alignment = Alignment(vertical="center", wrap_text=len(str(t)) > 48 or "\n" in str(t))
                fmt = next((c.number_format for c in col[1:] if c.number_format != "General"), "General")
                for c in col[1:]:
                    if str(c.value or "").startswith("="):
                        c.number_format = fmt
                if nombre:
                    col[0].alignment = Alignment(horizontal="right", vertical="center")
                ws.column_dimensions[col[0].column_letter].width = min(52, max(11, max(len(x) for t in brut for x in str(t).split("\n")) + 4))
            for c in ws[1]:
                c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor=ACCENT)
            ws.row_dimensions[1].height = 22
            if re.match(r"(?i)\W*total", str(ws.cell(ws.max_row, 1).value or "")):
                for c in ws[ws.max_row]:
                    c.font, c.border = Font(bold=True), Border(top=Side(style="medium", color=ACCENT))
            else:
                ws.auto_filter.ref = ws.dimensions
            ws.sheet_view.showGridLines = False
            _graphique(ws)
            ws.freeze_panes = "A2"
            name = None
    if not wb.sheetnames:   # pas de tableau : une ligne par ligne de texte
        ws = wb.create_sheet(title[:31] or "Feuille 1")
        for k, v in blocks:
            for it in (v if k in ("ul", "ol") else [v] if isinstance(v, str) else []):
                ws.append([it])
    p = _out(title, "xlsx")
    wb.save(p)
    _apercu(p, title, _feuilles(wb) if any(k == "table" for k, _ in blocks) else blocks)
    return p


def _feuilles(wb):
    """Le classeur tel qu'Excel le montrera : sommes calculées, montants écrits à la française, petit graphique."""
    out = []
    def ecrit(x, fmt):
        if not isinstance(x, (int, float)) or isinstance(x, bool):
            return str(x if x is not None else "")
        if "%" in fmt:
            return f"{x * 100:.1f}".rstrip("0").rstrip(".").replace(".", ",") + " %"
        u = re.search(r'"([^"]+)"', fmt)
        dec = 2 if ".00" in fmt else 0 if float(x).is_integer() else 2
        return f"{x:,.{dec}f}".replace(",", " ").replace(".", ",") + (f" {u[1].strip()}" if u else "")
    for ws in wb.worksheets:
        lignes, barres = [], []
        for r in ws.iter_rows():
            li = []
            for c in r:
                x, m = c.value, re.fullmatch(r"=SUM\(([A-Z]+)(\d+):[A-Z]+(\d+)\)", str(c.value or ""))
                if m:
                    x = sum(ws[f"{m[1]}{i}"].value or 0 for i in range(int(m[2]), int(m[3]) + 1))
                elif str(x or "").startswith("="):
                    x = "calculé dans Excel"
                li.append(ecrit(x, c.number_format))
            lignes.append(li)
        out += [("h2", ws.title)] if len(wb.worksheets) > 1 else []
        out.append(("table", lignes))
        if ws._charts:
            c = ws._charts[0].anchor
            col = next((j for j in range(1, ws.max_column + 1) if str(ws.cell(1, j).value or "") == ws._titre_graphique), 0)
            if col:
                for i in range(2, ws.max_row + 1):
                    x = ws.cell(i, col).value
                    if isinstance(x, (int, float)):
                        barres.append((str(ws.cell(i, 1).value or ""), x, lignes[i - 1][col - 1]))
                out.append(("bars", (ws._titre_graphique, barres)))
    return out


def _unite(t):
    """« 1 250,50 € » → (1250.5, format) ; rien si ce n'est pas un montant ou un pourcentage."""
    m = re.fullmatch(r"\**\s*(-?[\d  .\s]*\d(?:,\d+)?)\s*(€|%|CHF|kg|km|h|min)\s*\**", str(t).strip())
    if not m:
        return None
    try:
        x = float(re.sub(r"[  \s]", "", m[1]).replace(".", "" if "," in m[1] else ".").replace(",", "."))
    except ValueError:
        return None
    if m[2] == "%":
        return x / 100, "0.0 %" if x % 1 else "0 %"
    return (int(x) if x % 1 == 0 else x), ("#,##0" if x % 1 == 0 and m[2] != "€" else "#,##0.00") + f' "{m[2]}"'


def _graphique(ws):
    """Un tableau court avec une colonne de nombres mérite son graphique."""
    from openpyxl.chart import BarChart, Reference
    n = ws.max_row - (1 if re.match(r"(?i)\W*total", str(ws.cell(ws.max_row, 1).value or "")) else 0)
    if not 4 <= n <= 25 or ws.max_column < 2 or any(isinstance(ws.cell(r, 1).value, (int, float)) for r in range(2, n + 1)):
        return
    cs = [c for c in range(2, ws.max_column + 1) if all(isinstance(ws.cell(r, c).value, (int, float)) for r in range(2, n + 1))]
    c = next((c for c in cs if "€" in ws.cell(2, c).number_format), cs[0] if cs else 0)      # l'argent d'abord
    if not c:
        return
    g = BarChart()
    g.type, g.legend, g.title, g.gapWidth, g.height, g.width = "bar" if n > 9 else "col", None, str(ws.cell(1, c).value or ""), 60, 8.5, 16
    g.add_data(Reference(ws, min_col=c, min_row=2, max_row=n), titles_from_data=False)
    g.set_categories(Reference(ws, min_col=1, min_row=2, max_row=n))
    g.series[0].graphicalProperties.solidFill = ACCENT
    ws._titre_graphique = str(ws.cell(1, c).value or "")
    g.x_axis.delete = g.y_axis.delete = False
    g.y_axis.majorGridlines = None
    from openpyxl.utils import get_column_letter
    ws.add_chart(g, f"{get_column_letter(ws.max_column + 2)}2")      # ws.cell() créait des colonnes vides


def _total(ws):
    """Ligne « Total » écrite en dur par l'IA → vraie somme, qui suit les changements."""
    from openpyxl.utils import get_column_letter as L
    n = ws.max_row
    if n < 4 or not re.match(r"total", str(ws.cell(n, 1).value or ""), re.I):
        return
    for c in range(2, ws.max_column + 1):
        v = [ws.cell(r, c).value for r in range(2, n)]
        t = ws.cell(n, c).value
        if all(isinstance(x, (int, float)) for x in v) and (isinstance(t, (int, float)) and abs(sum(v) - t) < 0.02 or t in (None, "")):
            ws.cell(n, c).value = f"=SUM({L(c)}2:{L(c)}{n - 1})"


def _num(c):
    t = c.replace("**", "").strip()
    try:
        if re.fullmatch(r"-?\d+", t):
            return int(t)
        if re.fullmatch(r"-?\d+[.,]\d+", t):
            return float(t.replace(",", "."))
    except ValueError:
        pass
    return t


def _pptx(title, blocks):
    import diapo
    return diapo.rendu(title, diapo.depuis_blocs(title, blocks))


def create_document(title: str, content: str, format: str = "docx"):
    """Crée le document et renvoie son chemin."""
    f = format.lower().strip(". ")
    f = {"word": "docx", "doc": "docx", "excel": "xlsx", "xls": "xlsx", "powerpoint": "pptx", "ppt": "pptx",
         "diaporama": "pptx", "markdown": "md", "texte": "md", "txt": "md"}.get(f, f)
    blocks = parse(content)
    if f in ("docx", "pdf") and blocks and blocks[0][0] in ("h1", "h2") and not LETTRE.match(title):
        mots = lambda x: set(re.findall(r"\w{3,}|\d+", x.lower()))
        if len(mots(title) & mots(blocks[0][1])) >= 0.6 * max(1, len(mots(title))):      # titre répété par l'IA : une seule fois
            blocks[0] = ("h1", title)
    blocks = _unites(blocks)
    if f in ("docx", "pdf"):
        blocks = _totaux(blocks)
    try:
        if f == "docx":
            p = _docx(title, blocks)
        elif f == "pdf":
            p = _pdf(title, blocks)
        elif f == "xlsx":
            p = _xlsx(title, blocks)
        elif f == "pptx":
            p = _pptx(title, blocks)
        elif f == "md":
            p = _out(title, "md")
            p.write_text(f"# {title}\n\n{content}", encoding="utf-8")
        else:
            return "Formats possibles : docx (Word), pdf, xlsx (Excel), pptx (PowerPoint), md."
    except ImportError as e:
        return f"Bibliothèque manquante ({e.name}) : elle sera installée à la prochaine mise à jour."
    if f in ("docx", "pdf", "xlsx"):
        _source(p, title, content)
    vides = list(dict.fromkeys(x.strip().lower() for x in re.findall(r"\[([^\[\]\n]{3,60})\](?!\()", content) if re.search(r"[a-zà-ÿ]{3}", x)))
    return f"Document créé : {p}" + (". À compléter : " + ", ".join(vides[:8]) + "." if vides else "")


def _sources():
    import studio
    d = studio.ROOT / ".sources"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _source(p, title, content):
    """Texte d'origine gardé à côté : une retouche ne repart jamais de zéro."""
    try:
        (_sources() / f"{p.name}.json").write_text(json.dumps({"titre": title, "texte": content, "date": p.stat().st_mtime}, ensure_ascii=False), encoding="utf-8")
    except (OSError, AttributeError) as e:
        print(f"[document] source : {e}", flush=True)


def trouver(name=""):
    """Dernier document créé ici, ou celui dont le nom ressemble le plus."""
    from toolbox import plain
    d = _sources()
    x = re.search(r"\b(word|docx|excel|xlsx|classeur|pdf)\b", plain(name))
    ext = {"word": "docx", "excel": "xlsx", "classeur": "xlsx"}.get(x[1], x[1]) if x else ""
    fs = [(d.parent / s.name[:-5], s) for s in d.glob("*.json") if (d.parent / s.name[:-5]).is_file()]
    mots = [w for w in re.findall(r"[a-z0-9]{3,}", plain(name)) if w not in ("document", "fichier", "word", "excel", "pdf", "tableau", "docx", "xlsx", "classeur", "dernier", "derniere", "mon", "les", "des")]
    note = lambda x: sum(w in plain(x[0].stem) for w in mots)
    fs.sort(key=lambda x: (note(x), bool(ext) and x[0].suffix[1:] == ext, x[1].stat().st_mtime), reverse=True)
    return fs[0] if fs and (not mots or note(fs[0])) else None


MODIF = """Voici un document en Markdown. Modification demandée par l'utilisateur : {q}
{forme}
N'invente aucun fait, prix, nom ni date : si une information manque, écris un repère entre crochets, par exemple [montant]. Recalcule les totaux touchés. Une ligne ajoutée suit la forme des autres (majuscule, unité, colonnes) et se place avant le total.

DOCUMENT :
{t}"""
BLOCS = """Réponds UNIQUEMENT par des blocs de remplacement, un par passage modifié :
<<<<<<< AVANT
lignes copiées à l'identique depuis le document (assez long pour être unique)
=======
nouvelles lignes
>>>>>>> APRES
Ne touche à rien d'autre."""


def document_edit(changes: str = "", name: str = "", format: str = ""):
    """Modifie, convertit ou remet en arrière un document créé par Jarvis."""
    import shutil, studio, time
    if not format and not re.search(r"(?i)\b(word|docx|excel|xlsx|pdf)\b", name):      # « dans le tableau Excel » : le PDF du même nom était changé à sa place
        m = re.search(r"(?i)\b(word|excel|pdf)\b", changes)
        name += f" {m[1]}" if m and not re.search(rf"(?i)\ben {m[1]}\b", changes) else ""
    x = trouver(name)
    if not x:
        return "Aucun document de ce nom créé ici. Pour un fichier de l'utilisateur, lis-le (read_file) puis crée une nouvelle version avec create_document."
    p, src = x
    s = json.loads(src.read_text(encoding="utf-8"))
    ext, f = p.suffix[1:], re.sub(r"\W", "", (format or "").lower())
    f = {"word": "docx", "excel": "xlsx", "": ext}.get(f, f)
    vs = sorted(studio.VERSIONS.glob(f"{glob.escape(p.name)}.2*.json"))
    if re.match(r"(?i)\W*(annule|reviens|remets|version pr[ée]c[ée]dente|undo)", changes):
        if not vs:
            return "Aucune version précédente gardée pour ce document."
        v = vs[-1].with_suffix("")      # le fichier gardé porte le même nom, sans .json
        try:
            shutil.copyfile(v, p)
        except PermissionError:
            return f"{p.name} est ouvert dans un autre logiciel : fermez-le, puis redemandez."
        s = json.loads(vs[-1].read_text(encoding="utf-8"))
        _source(p, s["titre"], s["texte"])
        _apercu(p, s["titre"], _totaux(_unites(parse(s["texte"]))))
        vs[-1].unlink(); v.unlink(missing_ok=True)
        return f"Document créé : {p}. Version précédente remise."
    texte = s["texte"]
    if changes.strip():
        long = len(texte) > 5000
        rep = studio._llm(MODIF.format(q=changes, forme=BLOCS if long else "Rends le document ENTIER en Markdown avec ce changement, sans rien perdre du reste, sans commentaire ni balise de code.", t=texte[:60000]), 6000)
        if long:
            neuf, n = studio._appliquer(texte, rep)
            neuf = neuf if n else texte
        else:
            neuf = re.sub(r"\A\s*```\w*\n|\n```\s*\Z", "", rep or "").strip()
            coupe = re.search(r"(?i)supprim|enl[eè]v|retir|raccour|r[ée]sum|r[ée]dui|condens|garde (?:seulement|que)", changes)
            if len(neuf) < len(texte) * (0.15 if coupe else 0.7):      # réponse tronquée : l'original reste
                neuf = texte
        if neuf.strip() == texte.strip():
            return f"Modification impossible sur {p.name} : l'IA n'a rien changé (quota ?). Le document est intact."
        texte = neuf
    elif f == ext:
        return "Dis quoi changer (changes) ou le format voulu (format)."
    if f != ext:
        return create_document(s["titre"], texte, f)
    if abs(p.stat().st_mtime - s.get("date", 0)) > 3:      # changé à la main depuis : son travail n'est jamais écrasé
        return create_document(f"{s['titre']} (modifié)", texte, ext) + " Votre fichier d'origine, changé à la main depuis, est resté intact ; vos ajouts n'y sont pas repris."
    studio.VERSIONS.mkdir(parents=True, exist_ok=True)
    garde = studio.VERSIONS / f"{p.name}.{time.strftime('%Y%m%d-%H%M%S')}"
    shutil.copyfile(p, garde)
    pathlib.Path(f"{garde}.json").write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")
    for vieux in vs[:-9]:
        vieux.with_suffix("").unlink(missing_ok=True); vieux.unlink()
    with _VERROU:
        _CIBLE[0] = p
        try:
            r = create_document(s["titre"], texte, ext)
        except PermissionError:
            return f"{p.name} est ouvert dans un autre logiciel : fermez-le, puis redemandez."
        finally:
            _CIBLE[0] = None
    return r.replace("Document créé", "Document créé (modifié)", 1)


_VERROU = threading.Lock()
S = {"type": "string"}
SPECS = [("document_edit", "Modifie un document Word, PDF ou Excel déjà créé par Jarvis (ajouter une ligne, changer un texte, corriger, raccourcir), le convertit (format = docx, pdf, xlsx) "
          "ou remet la version précédente (changes = annule). name vide = le dernier. Jamais create_document pour une retouche.",
          {"type": "object", "properties": {"changes": S, "name": S, "format": S}}),
         ("create_document", "Crée un vrai document rangé dans Documents\\Jarvis : format docx (Word), pdf, xlsx (Excel), pptx (PowerPoint) ou md. "
          "content en Markdown : # titres, - puces, 1. listes, **gras**, tableaux | a | b |, --- = nouvelle page/diapo. "
          "Pour Excel : un tableau Markdown par feuille (## Nom avant le tableau). Ouvre-le ensuite avec open_target si l'utilisateur veut le voir.",
          {"type": "object", "properties": {"title": S, "content": S, "format": S}, "required": ["title", "content"]})]
FUNCS = {"create_document": create_document, "document_edit": document_edit}
DANGEROUS = set()
