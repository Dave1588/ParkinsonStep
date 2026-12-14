"""Small python-pptx helpers for the class deck: CJK-aware text, shapes, arrows, tables, charts."""

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

EA_FONT = "Microsoft JhengHei"  # every run also gets an East Asian face, or CJK falls back to a serif
LEFT, CENTER, RIGHT = PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.RIGHT
TOP, MIDDLE, BOTTOM = MSO_ANCHOR.TOP, MSO_ANCHOR.MIDDLE, MSO_ANCHOR.BOTTOM


def rgb(hex_color: str) -> RGBColor:
    return RGBColor.from_string(hex_color)


def new_presentation(width_in: float = 10, height_in: float = 5.625) -> Presentation:
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(width_in), Inches(height_in)
    return prs


def blank_slide(prs, background: str | None = None):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    if background:
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = rgb(background)
    return slide


def style_run(run, face: str, size: float, bold: bool, color: str, italic: bool = False) -> None:
    font = run.font
    font.name, font.size, font.bold, font.italic = face, Pt(size), bold, italic
    run._r.get_or_add_rPr().set("lang", "zh-TW")
    font.color.rgb = rgb(color)
    rpr = run._r.get_or_add_rPr()
    ea = rpr.find(qn("a:ea"))
    if ea is None:
        ea = rpr.makeelement(qn("a:ea"), {})
        rpr.append(ea)
    ea.set("typeface", EA_FONT)


def style_chart_font(font, face: str, color: str) -> None:
    """Chart text (legend, ticks, data labels): same typeface as the slides plus the CJK face."""
    font.name = face
    font.color.rgb = rgb(color)
    rpr = font._rPr
    ea = rpr.find(qn("a:ea"))
    if ea is None:
        ea = rpr.makeelement(qn("a:ea"), {})
        rpr.append(ea)
    ea.set("typeface", EA_FONT)


def _bullet(paragraph, char: str, color: str, indent_in: float) -> None:
    ppr = paragraph._p.get_or_add_pPr()
    ppr.set("marL", str(Inches(indent_in)))
    ppr.set("indent", str(-Inches(indent_in)))
    clr = ppr.makeelement(qn("a:buClr"), {})
    clr.append(clr.makeelement(qn("a:srgbClr"), {"val": color}))
    ppr.append(clr)
    ppr.append(ppr.makeelement(qn("a:buFont"), {"typeface": "Arial"}))
    ppr.append(ppr.makeelement(qn("a:buChar"), {"char": char}))


def _cjk_line_breaks(paragraph) -> None:
    """Traditional Chinese line breaking: no closing bracket or comma at the start of a line."""
    ppr = paragraph._p.get_or_add_pPr()
    ppr.set("eaLnBrk", "1")
    ppr.set("hangingPunct", "1")


def text(slide, x, y, w, h, paras, *, face="Arial", size=16, color="2D2D2D", bold=False, align=LEFT,
         anchor=TOP, space_after=0, bullet=None, bullet_color=None, indent=0.25, margin=0.04,
         line_spacing=None):
    """paras: list of paragraphs; each is a str or a list of (text, overrides) runs."""
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = box.text_frame
    frame.word_wrap = True
    frame.vertical_anchor = anchor
    for side in ("left", "right", "top", "bottom"):
        setattr(frame, f"margin_{side}", Inches(margin))
    for i, para in enumerate(paras):
        p = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        p.alignment = align
        p.space_after = Pt(space_after)
        if line_spacing:
            p.line_spacing = line_spacing
        _cjk_line_breaks(p)
        for chunk, opts in ([(para, {})] if isinstance(para, str) else para):
            run = p.add_run()
            run.text = chunk
            style_run(run, opts.get("face", face), opts.get("size", size), opts.get("bold", bold),
                      opts.get("color", color), opts.get("italic", False))
        if bullet:
            _bullet(p, bullet, bullet_color or color, indent)
    return box


def shape(slide, kind, x, y, w, h, *, fill=None, line=None, line_w=1.0, radius=None, dash=False):
    s = slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill:
        s.fill.solid()
        s.fill.fore_color.rgb = rgb(fill)
    else:
        s.fill.background()
    if line:
        s.line.color.rgb = rgb(line)
        s.line.width = Pt(line_w)
        if dash:
            _dash(s.line)
    else:
        s.line.fill.background()
    s.shadow.inherit = False
    if radius is not None and kind == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radius
    return s


def rect(slide, x, y, w, h, **kw):
    return shape(slide, MSO_SHAPE.RECTANGLE, x, y, w, h, **kw)


def labelled(slide, kind, x, y, w, h, paras, *, fill=None, line=None, line_w=1.0, radius=0.08, **text_kw):
    shape(slide, kind, x, y, w, h, fill=fill, line=line, line_w=line_w, radius=radius)
    text_kw.setdefault("align", CENTER)
    text_kw.setdefault("anchor", MIDDLE)
    return text(slide, x, y, w, h, paras, **text_kw)


def arrow(slide, x1, y1, x2, y2, color, width=1.5, dash=False):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = rgb(color)
    c.line.width = Pt(width)
    if dash:
        _dash(c.line)
    ln = c.line._get_or_add_ln()
    ln.append(ln.makeelement(qn("a:tailEnd"), {"type": "triangle", "w": "med", "len": "med"}))
    return c


def _dash(line) -> None:
    ln = line._get_or_add_ln()
    ln.append(ln.makeelement(qn("a:prstDash"), {"val": "dash"}))


def picture(slide, path, x, y, w=None, h=None):
    kw = {}
    if w is not None:
        kw["width"] = Inches(w)
    if h is not None:
        kw["height"] = Inches(h)
    return slide.shapes.add_picture(str(path), Inches(x), Inches(y), **kw)


def image_ratio(path) -> float:
    """height / width of an image file."""
    from PIL import Image
    with Image.open(path) as im:
        return im.height / im.width


def table(slide, x, y, w, rows, col_widths, *, face="Arial", size=12, header_fill="1F4E79",
          header_color="FFFFFF", body_color="2D2D2D", row_fills=None, row_h=0.3, bold_first_col=False,
          rule="CCCCCC"):
    """rows[0] is the header. row_fills: {row_index: hex} for highlighted rows."""
    n_rows, n_cols = len(rows), len(rows[0])
    gf = slide.shapes.add_table(n_rows, n_cols, Inches(x), Inches(y), Inches(w), Inches(row_h * n_rows))
    tbl = gf.table
    tbl.first_row = True
    # plain style: no banding from the default theme style
    tbl_pr = gf._element.graphic.graphicData.tbl.tblPr
    tbl_pr.set("bandRow", "0")
    for j, cw in enumerate(col_widths):
        tbl.columns[j].width = Inches(cw)
    for i, row in enumerate(rows):
        tbl.rows[i].height = Inches(row_h)
        for j, value in enumerate(row):
            cell = tbl.cell(i, j)
            cell.margin_left = cell.margin_right = Inches(0.06)
            cell.margin_top = cell.margin_bottom = Inches(0.03)
            cell.vertical_anchor = MIDDLE
            frame = cell.text_frame
            frame.word_wrap = True
            p = frame.paragraphs[0]
            run = p.add_run()
            run.text = str(value)
            header = i == 0
            style_run(run, face, size, header or (bold_first_col and j == 0),
                      header_color if header else body_color)
            cell.fill.solid()
            fill = header_fill if header else (row_fills or {}).get(i, "FFFFFF")
            cell.fill.fore_color.rgb = rgb(fill)
            _cell_borders(cell, rule)
    return gf


def _cell_borders(cell, color: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    # schema order: lnL, lnR, lnT, lnB must come before the cell fill, or PowerPoint asks to repair the file
    for index, tag in enumerate(("a:lnL", "a:lnR", "a:lnT", "a:lnB")):
        ln = tc_pr.makeelement(qn(tag), {"w": "6350"})
        fill = ln.makeelement(qn("a:solidFill"), {})
        fill.append(fill.makeelement(qn("a:srgbClr"), {"val": color}))
        ln.append(fill)
        tc_pr.insert(index, ln)


def notes(slide, body: str) -> None:
    slide.notes_slide.notes_text_frame.text = body
