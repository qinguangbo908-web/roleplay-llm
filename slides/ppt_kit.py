"""PPT 绘制工具：深色科技风配色、文本框、卡片、表格、原生图表、图片自适应。"""
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Inches, Pt

FONT = "Microsoft YaHei"
MONO = "Consolas"
BG = RGBColor(0x0B, 0x12, 0x20)
PANEL = RGBColor(0x13, 0x20, 0x3A)
PANEL2 = RGBColor(0x18, 0x29, 0x4A)
LINE = RGBColor(0x2A, 0x3F, 0x66)
TEXT = RGBColor(0xE6, 0xF1, 0xFF)
MUTED = RGBColor(0x8A, 0xA4, 0xC8)
ACCENT = RGBColor(0x38, 0xBD, 0xF8)
ORANGE = RGBColor(0xF5, 0x9E, 0x0B)
GREEN = RGBColor(0x34, 0xD3, 0x99)
RED = RGBColor(0xF8, 0x71, 0x71)
PURPLE = RGBColor(0xA7, 0x8B, 0xFA)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
SERIES = [RGBColor(0x64, 0x74, 0x8B), RGBColor(0x94, 0xA3, 0xB8), ACCENT, ORANGE]

W, H = 13.333, 7.5


def new_deck():
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(W), Inches(H)
    return prs


def new_slide(prs, notes=""):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = BG
    if notes:
        s.notes_slide.notes_text_frame.text = notes
    return s


def _font(run, size, color, bold, font):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    rpr = run._r.get_or_add_rPr()
    for tag in ("a:latin", "a:ea", "a:cs"):
        el = rpr.find(qn(tag))
        if el is None:
            el = OxmlElement(tag)
            rpr.append(el)
        el.set("typeface", font)


def text(slide, x, y, w, h, paras, size=16, color=TEXT, bold=False, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, font=FONT, line_spacing=1.15, space_after=4):
    """paras: 字符串，或列表；列表元素为字符串或 (字符串, 选项字典)。
    选项：size/color/bold/bullet/align/font/indent。"""
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    for side in ("margin_left", "margin_right", "margin_top", "margin_bottom"):
        setattr(tf, side, Inches(0.04))
    items = [paras] if isinstance(paras, str) else paras
    for i, item in enumerate(items):
        t, kw = (item, {}) if isinstance(item, str) else item
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = kw.get("align", align)
        p.line_spacing = line_spacing
        p.space_after = Pt(kw.get("space_after", space_after))
        sz, col, b, fnt = kw.get("size", size), kw.get("color", color), kw.get("bold", bold), kw.get("font", font)
        if kw.get("indent"):
            _font(p.add_run(), sz, col, b, fnt)
            p.runs[-1].text = "      "
        if kw.get("bullet"):
            r = p.add_run()
            r.text = kw["bullet"] if isinstance(kw["bullet"], str) else "▸ "
            _font(r, sz, kw.get("bullet_color", ACCENT), True, fnt)
        r = p.add_run()
        r.text = t
        _font(r, sz, col, b, fnt)
    return box


def bullets(slide, x, y, w, h, items, size=15, color=TEXT, bullet_color=ACCENT, space_after=8):
    return text(slide, x, y, w, h, [(t, {"bullet": True, "bullet_color": bullet_color}) if isinstance(t, str) else
                                    (t[0], {"bullet": True, "bullet_color": bullet_color, **t[1]}) for t in items],
                size=size, color=color, space_after=space_after)


def rect(slide, x, y, w, h, fill=PANEL, line=None, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.06, line_w=1.0):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid()
        s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(line_w)
    s.shadow.inherit = False
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radius
    return s


def label_shape(s, t, size=14, color=TEXT, bold=True, align=PP_ALIGN.CENTER):
    tf = s.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    for side in ("margin_left", "margin_right"):
        setattr(tf, side, Inches(0.06))
    lines = t.split("\n")
    for i, ln in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        r = p.add_run()
        r.text = ln
        _font(r, size if i == 0 else size - 3, color if i == 0 else MUTED, bold if i == 0 else False, FONT)
    return s


def title(slide, t, sub=None, num=None):
    rect(slide, 0.55, 0.5, 0.08, 0.62, fill=ACCENT, shape=MSO_SHAPE.RECTANGLE)
    text(slide, 0.8, 0.36, 10.5, 0.7, t, size=28, bold=True)
    if sub:
        text(slide, 0.82, 0.98, 11.5, 0.45, sub, size=14, color=MUTED)
    if num:
        text(slide, 11.6, 0.42, 1.2, 0.5, num, size=14, color=MUTED, align=PP_ALIGN.RIGHT)


def card(slide, x, y, w, h, heading, lines=(), accent=ACCENT, size=13, head_size=17, icon=None):
    rect(slide, x, y, w, h, fill=PANEL, line=LINE)
    rect(slide, x, y, w, 0.07, fill=accent, shape=MSO_SHAPE.RECTANGLE)
    head = f"{icon}  {heading}" if icon else heading
    text(slide, x + 0.2, y + 0.18, w - 0.4, 0.5, head, size=head_size, bold=True, color=TEXT)
    if lines:
        bullets(slide, x + 0.2, y + 0.68, w - 0.4, h - 0.8, list(lines), size=size, bullet_color=accent, space_after=5)


def stat(slide, x, y, w, value, label, color=ACCENT):
    rect(slide, x, y, w, 1.25, fill=PANEL, line=LINE)
    text(slide, x, y + 0.12, w, 0.65, value, size=32, bold=True, color=color, align=PP_ALIGN.CENTER)
    text(slide, x, y + 0.78, w, 0.4, label, size=13, color=MUTED, align=PP_ALIGN.CENTER)


def table(slide, x, y, w, h, rows, col_w=None, size=12, head_fill=RGBColor(0x0E, 0x4A, 0x6E), highlight=None,
          first_col_left=True):
    shape = slide.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w), Inches(h))
    tbl = shape.table
    tbl.horz_banding = False
    if col_w:
        for i, cw in enumerate(col_w):
            tbl.columns[i].width = Inches(cw)
    for r_i, row in enumerate(rows):
        tbl.rows[r_i].height = Inches(h / len(rows))
        for c_i, val in enumerate(row):
            cell = tbl.cell(r_i, c_i)
            cell.fill.solid()
            if r_i == 0:
                cell.fill.fore_color.rgb = head_fill
            elif highlight is not None and r_i == highlight:
                cell.fill.fore_color.rgb = RGBColor(0x12, 0x3B, 0x57)
            else:
                cell.fill.fore_color.rgb = PANEL if r_i % 2 else PANEL2
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = cell.margin_right = Inches(0.08)
            cell.margin_top = cell.margin_bottom = Inches(0.03)
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if (c_i == 0 and first_col_left) else PP_ALIGN.CENTER
            r = p.add_run()
            r.text = str(val)
            bold = r_i == 0 or (highlight is not None and r_i == highlight)
            col = WHITE if r_i == 0 else (ACCENT if highlight is not None and r_i == highlight else TEXT)
            _font(r, size, col, bold, FONT)
    return tbl


def bar_chart(slide, x, y, w, h, categories, series, colors=SERIES, fmt="0", vmax=None, horizontal=False,
              label_size=10, tick_size=12, legend=True, gap=60):
    data = CategoryChartData()
    data.categories = categories
    for name, vals in series.items():
        data.add_series(name, vals)
    kind = XL_CHART_TYPE.BAR_CLUSTERED if horizontal else XL_CHART_TYPE.COLUMN_CLUSTERED
    chart = slide.shapes.add_chart(kind, Inches(x), Inches(y), Inches(w), Inches(h), data).chart
    chart.font.size = Pt(tick_size)
    chart.font.color.rgb = TEXT
    chart.font.name = FONT
    chart.has_legend = legend and len(series) > 1
    if chart.has_legend:
        chart.legend.position = XL_LEGEND_POSITION.TOP
        chart.legend.include_in_layout = False
        chart.legend.font.color.rgb = TEXT
        chart.legend.font.size = Pt(tick_size)
    plot = chart.plots[0]
    plot.gap_width = gap
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.number_format = fmt
    dl.number_format_is_linked = False
    dl.font.size = Pt(label_size)
    dl.font.color.rgb = TEXT
    for s, c in zip(plot.series, colors):
        s.format.fill.solid()
        s.format.fill.fore_color.rgb = c
    va, ca = chart.value_axis, chart.category_axis
    if vmax is not None:
        va.maximum_scale = vmax
        va.minimum_scale = 0
    va.has_major_gridlines = True
    va.major_gridlines.format.line.color.rgb = LINE
    va.format.line.fill.background()
    va.tick_labels.font.color.rgb = MUTED
    va.tick_labels.font.size = Pt(tick_size - 1)
    va.tick_labels.number_format = fmt
    va.tick_labels.number_format_is_linked = False
    ca.format.line.color.rgb = LINE
    ca.tick_labels.font.color.rgb = TEXT
    ca.tick_labels.font.size = Pt(tick_size)
    return chart


def picture(slide, path, x, y, w, h, frame=None, pad=0.1):
    """把图片等比缩放放进 (x, y, w, h) 区域并居中；frame 为背景底板颜色。"""
    from PIL import Image

    if frame is not None:
        rect(slide, x, y, w, h, fill=frame)
        x, y, w, h = x + pad, y + pad, w - 2 * pad, h - 2 * pad
    iw, ih = Image.open(path).size
    scale = min(w / iw, h / ih)
    pw, ph = iw * scale, ih * scale
    return slide.shapes.add_picture(str(path), Inches(x + (w - pw) / 2), Inches(y + (h - ph) / 2), Inches(pw), Inches(ph))


def arrow(slide, x, y, w=0.4, h=0.3, color=ACCENT, down=False):
    s = rect(slide, x, y, w, h, fill=color, shape=MSO_SHAPE.DOWN_ARROW if down else MSO_SHAPE.RIGHT_ARROW)
    return s


def footer(slide, page, total):
    text(slide, 0.6, 7.05, 8, 0.3, "基于大语言模型的多角色扮演系统", size=10, color=LINE)
    text(slide, 11.7, 7.05, 1.1, 0.3, f"{page} / {total}", size=10, color=LINE, align=PP_ALIGN.RIGHT)
