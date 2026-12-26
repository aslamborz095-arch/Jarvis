"""Création de vrais documents (comme Claude) : Word, PDF, Excel, PowerPoint, Markdown, rangés dans Documents\\Jarvis.

Le contenu s'écrit en Markdown simple :
  # Titre, ## Sous-titre, ### …, - puce, 1. liste, **gras**, lignes de tableau | a | b |, ligne vide = paragraphe,
  « --- » = nouvelle page (Word/PDF) ou nouvelle diapo (PowerPoint).
Excel : chaque tableau Markdown devient une feuille (« ## Nom » juste avant = nom de la feuille) ; sinon une ligne par ligne.
"""
import re, uuid, pathlib, datetime


def _out(title, ext):
    d = pathlib.Path.home() / "Documents" / "Jarvis"
    d.mkdir(parents=True, exist_ok=True)
    name = re.sub(r'[<>:"/\\|?*\n\r\t]+', " ", title).strip()[:80] or "Document Jarvis"
    p = d / f"{name}.{ext}"
    if p.exists():
        p = d / f"{name} {datetime.datetime.now():%Y-%m-%d %H%M}.{ext}"
    return p


def parse(md):
    """→ liste de blocs (kind, data) : h1/h2/h3, p, ul, ol, table, page."""
    blocks, table, lst, brk, prec = [], [], None, True, ""
    def flush():
        nonlocal table, lst
        if table:
            rows = [[c.strip() for c in r.strip().strip("|").split("|")] for r in table
                    if not re.match(r"^\s*\|?\s*:?-{2,}", r)]
            blocks.append(("table", rows))
            table = []
        if lst:
            blocks.append(lst)
            lst = None
    for line in md.replace("\r", "").split("\n"):
        s = line.rstrip()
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


def _docx(title, blocks):
    import docx
    from docx.shared import Pt
    d = docx.Document()
    d.styles["Normal"].font.name = "Calibri"
    d.styles["Normal"].font.size = Pt(11)
    if (not blocks or blocks[0] != ("h1", title)) and not re.match(r"(?i)(lettre|courrier)\b", title):      # une lettre commence par l'expéditeur, pas par un titre
        d.add_heading(title, 0)
    for k, v in blocks:
        if k in ("h1", "h2", "h3"):
            d.add_heading(v, int(k[1]))
        elif k == "p":
            _runs(d.add_paragraph(), v)
        elif k in ("ul", "ol"):
            for it in v:
                _runs(d.add_paragraph(style="List Bullet" if k == "ul" else "List Number"), it)
        elif k == "table" and v:
            t = d.add_table(rows=0, cols=max(len(r) for r in v))
            t.style = "Light Grid Accent 1"
            for i, row in enumerate(v):
                cells = t.add_row().cells
                for j, c in enumerate(row):
                    cells[j].text = c.replace("**", "")
                    if i == 0:
                        for r in cells[j].paragraphs[0].runs:
                            r.bold = True
        elif k == "page":
            d.add_page_break()
    p = _out(title, "docx")
    d.save(p)
    return p


def _pdf(title, blocks):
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
            _total(ws)
            for c in ws[1]:
                c.font = Font(bold=True, color="FFFFFF")
                c.fill = PatternFill("solid", fgColor="1F4E79")
            for col in ws.columns:
                ws.column_dimensions[col[0].column_letter].width = min(50, max(10, max(len(str(c.value or "")) for c in col) + 2))
            ws.freeze_panes = "A2"
            name = None
    if not wb.sheetnames:   # pas de tableau : une ligne par ligne de texte
        ws = wb.create_sheet(title[:31] or "Feuille 1")
        for k, v in blocks:
            for it in (v if k in ("ul", "ol") else [v] if isinstance(v, str) else []):
                ws.append([it])
    p = _out(title, "xlsx")
    wb.save(p)
    return p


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
    from pptx import Presentation
    from pptx.util import Pt
    pr = Presentation()
    s = pr.slides.add_slide(pr.slide_layouts[0])
    s.shapes.title.text = title
    slides, cur = [], None
    for k, v in blocks:
        if k in ("h1", "h2") or k == "page" or cur is None:
            cur = {"title": v if k in ("h1", "h2") else "", "lines": []}
            slides.append(cur)
            if k in ("h1", "h2", "page"):
                continue
        if k in ("ul", "ol"):
            cur["lines"] += v
        elif k in ("p", "h3"):
            cur["lines"].append(v)
        elif k == "table":
            cur["lines"] += [" | ".join(r) for r in v]
    for sl in slides:
        if not sl["title"] and not sl["lines"]:
            continue
        x = pr.slides.add_slide(pr.slide_layouts[1])
        x.shapes.title.text = sl["title"]
        tf = x.placeholders[1].text_frame
        for i, line in enumerate(sl["lines"][:10]):
            para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            para.text = line.replace("**", "")
            para.font.size = Pt(20 if len(sl["lines"]) <= 6 else 16)
    p = _out(title, "pptx")
    pr.save(p)
    return p


def create_document(title: str, content: str, format: str = "docx"):
    """Crée le document et renvoie son chemin."""
    f = format.lower().strip(". ")
    f = {"word": "docx", "doc": "docx", "excel": "xlsx", "xls": "xlsx", "powerpoint": "pptx", "ppt": "pptx",
         "diaporama": "pptx", "markdown": "md", "texte": "md", "txt": "md"}.get(f, f)
    blocks = parse(content)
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
    vides = list(dict.fromkeys(x.strip().lower() for x in re.findall(r"\[([^\[\]\n]{3,60})\](?!\()", content) if re.search(r"[a-zà-ÿ]{3}", x)))
    return f"Document créé : {p}" + (". À compléter : " + ", ".join(vides[:8]) + "." if vides else "")


S = {"type": "string"}
SPECS = [("create_document", "Crée un vrai document rangé dans Documents\\Jarvis : format docx (Word), pdf, xlsx (Excel), pptx (PowerPoint) ou md. "
          "content en Markdown : # titres, - puces, 1. listes, **gras**, tableaux | a | b |, --- = nouvelle page/diapo. "
          "Pour Excel : un tableau Markdown par feuille (## Nom avant le tableau). Ouvre-le ensuite avec open_target si l'utilisateur veut le voir.",
          {"type": "object", "properties": {"title": S, "content": S, "format": S}, "required": ["title", "content"]})]
FUNCS = {"create_document": create_document}
DANGEROUS = set()
