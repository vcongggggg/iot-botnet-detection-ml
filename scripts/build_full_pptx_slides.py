# -*- coding: utf-8 -*-
"""
Script xây dựng bộ Slide Thuyết Trình Đồ Án Cuối Kỳ (Nhóm 4 — DUT)
Đề tài: Phát hiện và phân loại hành vi mã độc Botnet IoT (Mirai, Hajime, Torii, Muhstik, Hakai)
Phong cách: PBL6 Executive Dark-Light Sandwich (Midnight Navy #0F1D3A + Teal #028090 / #2DD4BF + Semantic Tints),
Widescreen 16:9 (13.333" x 7.5"), tuân thủ 100% slide-craft-pro.
"""

from __future__ import annotations

import argparse
import os
from typing import Any

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml import parse_xml
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

# ---------------------------------------------------------------------------
# ĐƯỜNG DẪN TÀI NGUYÊN & ĐẦU RA
# ---------------------------------------------------------------------------
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
ASSETS_DIR = os.path.join(PROJECT_DIR, "report_assets")
SLIDE_FIGS_DIR = os.path.join(PROJECT_DIR, "figures_slide")
OUTPUT_PPTX = os.path.join(PROJECT_DIR, "Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pptx")
OUTPUT_PDF = os.path.join(PROJECT_DIR, "Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pdf")

SLIDE_W = 13.333
SLIDE_H = 7.5
TOTAL_SLIDES = 14

# ---------------------------------------------------------------------------
# BẢNG MÀU CHUẨN PBL6 (NAVY / TEAL / SEMANTIC TINTS)
# ---------------------------------------------------------------------------
NAVY        = RGBColor(0x0F, 0x1D, 0x3A)  # #0F1D3A - Nền tối Bìa & Kết luận
NAVY_MID    = RGBColor(0x16, 0x2B, 0x52)  # #162B52 - Card nền tối
TEAL_DEEP   = RGBColor(0x00, 0x68, 0x74)  # #006874 - Vòng tròn giữa / Pill
TEAL        = RGBColor(0x02, 0x80, 0x90)  # #028090 - Màu nhấn chính & Banner đáy
TEAL_DARK   = RGBColor(0x02, 0x5E, 0x6B)  # #025E6B - Chữ nhấn trên nền sáng
TEAL_BRIGHT = RGBColor(0x2D, 0xD4, 0xBF)  # #2DD4BF - Chữ nhấn trên nền tối
ICE_BLUE    = RGBColor(0xE0, 0xF2, 0xFE)  # #E0F2FE - Phụ đề / Text phụ trên nền tối

BG_LIGHT     = RGBColor(0xF8, 0xFA, 0xFC)  # #F8FAFC - Nền nội dung sáng
WHITE        = RGBColor(0xFF, 0xFF, 0xFF)
BORDER_SLATE = RGBColor(0xCB, 0xD5, 0xE1)
BORDER_BLUE  = RGBColor(0xBF, 0xDB, 0xFE)
BORDER_TEAL  = RGBColor(0x99, 0xF6, 0xE4)
BORDER_RED   = RGBColor(0xFE, 0xCA, 0xCA)
BORDER_AMBER = RGBColor(0xFD, 0xE6, 0x8A)

TINT_BLUE    = RGBColor(0xEF, 0xF6, 0xFF)
TINT_TEAL    = RGBColor(0xF0, 0xFD, 0xFA)
TINT_RED     = RGBColor(0xFE, 0xF2, 0xF2)
TINT_AMBER   = RGBColor(0xFF, 0xFB, 0xEB)
TINT_SLATE   = RGBColor(0xF1, 0xF5, 0xF9)

TEXT_DARK   = RGBColor(0x0F, 0x1D, 0x3A)
TEXT_BODY   = RGBColor(0x1E, 0x29, 0x3B)
TEXT_MUTED  = RGBColor(0x47, 0x55, 0x69)
TEXT_FOOTER = RGBColor(0x64, 0x74, 0x8B)
TEXT_RED    = RGBColor(0xB9, 0x1C, 0x1C)
TEXT_TEAL   = RGBColor(0x0F, 0x76, 0x6E)
TEXT_BLUE   = RGBColor(0x03, 0x69, 0xA1)
TEXT_AMBER  = RGBColor(0xB4, 0x53, 0x09)
TEXT_GREEN  = RGBColor(0x04, 0x78, 0x57)

FONT_HEAD = "Cambria"
FONT_BODY = "Calibri"
FONT_CODE = "Courier New"

FOOTER_LEFT = "Đồ án Cuối kỳ Kiểm thử Xâm nhập: IoT Botnet Detection ML  |  Nhóm 4: Nguyễn Công Minh & Ngô Văn Công"


def resolve_img(rel_name: str) -> str:
    p1 = os.path.join(ASSETS_DIR, rel_name)
    if os.path.exists(p1):
        return p1
    p2 = os.path.join(SLIDE_FIGS_DIR, rel_name)
    if os.path.exists(p2):
        return p2
    raise FileNotFoundError(f"Không tìm thấy hình ảnh: {rel_name}")


# ---------------------------------------------------------------------------
# PBL6 Visual Helpers (Safe Geometry, Semantic Cards, KPIs, Tables)
# ---------------------------------------------------------------------------

def set_bg(slide: Any, color: RGBColor) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def set_notes(slide: Any, text: str) -> None:
    slide.notes_slide.notes_text_frame.text = text.strip()


def add_rect(
    slide: Any,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    fill: RGBColor | None = WHITE,
    line: RGBColor | None = BORDER_SLATE,
    line_pt: float = 1.0,
    rounded: bool = True,
    adjust: float = 0.04,
) -> Any:
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shp = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    if rounded and len(shp.adjustments) > 0:
        shp.adjustments[0] = adjust
    if fill is not None:
        shp.fill.solid()
        shp.fill.fore_color.rgb = fill
    else:
        shp.fill.background()
    if line is not None:
        shp.line.color.rgb = line
        shp.line.width = Pt(line_pt)
    else:
        shp.line.fill.background()
    shp.text = ""
    return shp


def add_circle(
    slide: Any,
    x: float,
    y: float,
    size: float,
    *,
    fill: RGBColor,
    line: RGBColor | None = None,
    text: str = "",
    text_color: RGBColor = WHITE,
    font_size: float = 14.0,
    font_name: str = FONT_BODY,
) -> Any:
    shp = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(size), Inches(size))
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill
    if line is not None:
        shp.line.color.rgb = line
        shp.line.width = Pt(1.0)
    else:
        shp.line.fill.background()
    tf = shp.text_frame
    tf.word_wrap = False
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Inches(0)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    if text:
        run = p.add_run()
        run.text = text
        run.font.name = font_name
        run.font.size = Pt(font_size)
        run.font.bold = True
        run.font.color.rgb = text_color
    return shp


def add_textbox(
    slide: Any,
    x: float,
    y: float,
    w: float,
    h: float,
    paragraphs: list[tuple[str, dict[str, Any]]],
    *,
    anchor: MSO_ANCHOR = MSO_ANCHOR.TOP,
    margin: tuple[float, float, float, float] = (0.04, 0.04, 0.02, 0.02),
) -> Any:
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = Inches(margin[0])
    tf.margin_right = Inches(margin[1])
    tf.margin_top = Inches(margin[2])
    tf.margin_bottom = Inches(margin[3])

    for idx, (txt, style) in enumerate(paragraphs):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = style.get("align", PP_ALIGN.LEFT)
        p.space_before = Pt(style.get("space_before", 0))
        p.space_after = Pt(style.get("space_after", 3))
        if "line_spacing" in style:
            p.line_spacing = style["line_spacing"]
        r = p.add_run()
        r.text = txt
        r.font.name = style.get("font", FONT_BODY)
        r.font.size = Pt(style.get("size", 14.0))
        r.font.bold = style.get("bold", False)
        r.font.italic = style.get("italic", False)
        r.font.color.rgb = style.get("color", TEXT_BODY)
    return tb


def add_card_shell(
    slide: Any,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    fill: RGBColor = WHITE,
    border: RGBColor = BORDER_SLATE,
    border_pt: float = 1.0,
    badge_text: str | None = None,
    badge_color: RGBColor = TEAL,
    title: str = "",
    title_color: RGBColor = TEXT_DARK,
    title_size: float = 15.5,
) -> tuple[float, float, float]:
    """Vẽ card bo góc chuẩn PBL6 + badge tròn đánh số (tùy chọn) + tiêu đề."""
    add_rect(slide, x, y, w, h, fill=fill, line=border, line_pt=border_pt, rounded=True, adjust=0.04)

    title_x = x + 0.18
    title_w = w - 0.36
    if badge_text is not None:
        b_size = 0.34
        add_circle(
            slide,
            x + 0.14,
            y + 0.12,
            b_size,
            fill=badge_color,
            text=badge_text,
            font_size=12.0 if len(badge_text) >= 2 else 14.0,
        )
        title_x = x + 0.56
        title_w = w - 0.72

    if title:
        add_textbox(
            slide,
            title_x,
            y + 0.10,
            title_w,
            0.38,
            [(title, {"font": FONT_HEAD, "size": title_size, "bold": True, "color": title_color, "space_after": 0})],
            anchor=MSO_ANCHOR.MIDDLE,
            margin=(0.02, 0.02, 0.0, 0.0),
        )
    content_y = y + 0.54
    return x + 0.18, content_y, w - 0.36


def add_kpi_card(
    slide: Any,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    value: str,
    label: str,
    sub: str = "",
    fill: RGBColor = WHITE,
    border: RGBColor = BORDER_SLATE,
    val_color: RGBColor = TEAL,
    label_color: RGBColor = TEXT_DARK,
    sub_color: RGBColor = TEXT_MUTED,
    val_size: float = 28.0,
) -> None:
    add_rect(slide, x, y, w, h, fill=fill, line=border, line_pt=1.1, rounded=True, adjust=0.07)
    paras: list[tuple[str, dict[str, Any]]] = [
        (value, {"font": FONT_HEAD, "size": val_size, "bold": True, "color": val_color, "align": PP_ALIGN.CENTER, "space_after": 2}),
        (label, {"font": FONT_BODY, "size": 14.0, "bold": True, "color": label_color, "align": PP_ALIGN.CENTER, "space_after": 2}),
    ]
    if sub:
        paras.append((sub, {"font": FONT_BODY, "size": 12.0, "color": sub_color, "align": PP_ALIGN.CENTER, "space_after": 0}))
    add_textbox(slide, x + 0.08, y + 0.06, w - 0.16, h - 0.12, paras, anchor=MSO_ANCHOR.MIDDLE, margin=(0.02, 0.02, 0.02, 0.02))


def add_bullets(
    slide: Any,
    left: float,
    top: float,
    width: float,
    height: float,
    items: list[Any],
    *,
    font_size: float = 14.0,
    text_color: RGBColor = TEXT_BODY,
    kw_color: RGBColor = TEXT_DARK,
    space_after: float = 6.0,
    bullet_char: str = "• ",
    line_spacing: float = 1.15,
) -> Any:
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        p.line_spacing = line_spacing
        if isinstance(item, tuple):
            kw, body = item[0], item[1]
            c_kw = item[2] if len(item) > 2 else kw_color
            r1 = p.add_run()
            r1.text = bullet_char + kw + ": "
            r1.font.name = FONT_BODY
            r1.font.size = Pt(font_size)
            r1.font.bold = True
            r1.font.color.rgb = c_kw

            r2 = p.add_run()
            r2.text = body
            r2.font.name = FONT_BODY
            r2.font.size = Pt(font_size)
            r2.font.color.rgb = text_color
        else:
            r = p.add_run()
            r.text = bullet_char + str(item)
            r.font.name = FONT_BODY
            r.font.size = Pt(font_size)
            r.font.color.rgb = text_color
    return tb


def add_fitted_picture(slide: Any, img_name: str, left: float, top: float, max_w: float, max_h: float) -> None:
    """Chèn ảnh khóa aspect ratio (chỉ truyền 1 chiều width) và căn giữa khung."""
    path = resolve_img(img_name)
    with Image.open(path) as im:
        iw, ih = im.size
    ar = iw / ih
    if max_w / max_h > ar:
        draw_h = max_h
        draw_w = draw_h * ar
    else:
        draw_w = max_w
        draw_h = draw_w / ar
    x = left + (max_w - draw_w) / 2.0
    y = top + (max_h - draw_h) / 2.0
    slide.shapes.add_picture(path, Inches(x), Inches(y), width=Inches(draw_w))


def set_cell_borders(cell: Any, border_hex: str = "CBD5E1", sz_pt: float = 0.75) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    sz = str(int(sz_pt * 12700))
    for edge in ("lnL", "lnR", "lnT", "lnB"):
        for existing in tc_pr.findall(qn(f"a:{edge}")):
            tc_pr.remove(existing)
        ln = parse_xml(
            f'<a:{edge} xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" w="{sz}" cap="flat" cmpd="sng" algn="ctr">'
            f'<a:solidFill><a:srgbClr val="{border_hex}"/></a:solidFill>'
            f'</a:{edge}>'
        )
        tc_pr.append(ln)


def style_cell(cell: Any, text: str, *, font_size: float = 11.0, bold: bool = False,
               color: RGBColor = TEXT_BODY, fill: RGBColor = WHITE, align: PP_ALIGN = PP_ALIGN.LEFT) -> None:
    cell.fill.solid()
    cell.fill.fore_color.rgb = fill
    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
    cell.margin_left = Inches(0.07)
    cell.margin_right = Inches(0.07)
    cell.margin_top = Inches(0.03)
    cell.margin_bottom = Inches(0.03)
    set_cell_borders(cell)
    tf = cell.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = align
    p.space_before = Pt(0)
    p.space_after = Pt(0)
    r = p.add_run()
    r.text = text
    r.font.name = FONT_BODY
    r.font.size = Pt(font_size)
    r.font.bold = bold
    r.font.color.rgb = color


def add_styled_table(
    slide: Any,
    x: float,
    y: float,
    w: float,
    h: float,
    headers: list[str],
    rows: list[list[str]],
    col_widths: list[float],
    *,
    font_size: float = 11.0,
    header_size: float = 11.5,
    header_fill: RGBColor = NAVY,
    alt_fill: RGBColor = TINT_SLATE,
    highlight_rows: dict[int, RGBColor] | None = None,
    right_align_cols: set[int] | None = None,
    center_cols: set[int] | None = None,
) -> Any:
    n_rows = 1 + len(rows)
    n_cols = len(headers)
    shape = slide.shapes.add_table(n_rows, n_cols, Inches(x), Inches(y), Inches(w), Inches(h))
    tbl = shape.table
    for c_idx, cw in enumerate(col_widths):
        tbl.columns[c_idx].width = Inches(cw)

    right_cols = right_align_cols or set()
    ctr_cols = center_cols or set()
    hl = highlight_rows or {}

    for c_idx, h_txt in enumerate(headers):
        al = PP_ALIGN.RIGHT if c_idx in right_cols else (PP_ALIGN.CENTER if c_idx in ctr_cols else PP_ALIGN.LEFT)
        style_cell(tbl.cell(0, c_idx), h_txt, font_size=header_size, bold=True, color=WHITE, fill=header_fill, align=al)

    for r_idx, row in enumerate(rows):
        bg = hl.get(r_idx, alt_fill if r_idx % 2 == 1 else WHITE)
        is_hl = r_idx in hl
        fg = TEAL_DARK if is_hl else TEXT_BODY
        for c_idx, val in enumerate(row):
            al = PP_ALIGN.RIGHT if c_idx in right_cols else (PP_ALIGN.CENTER if c_idx in ctr_cols else PP_ALIGN.LEFT)
            style_cell(tbl.cell(r_idx + 1, c_idx), val, font_size=font_size, bold=(is_hl or c_idx == 0), color=fg, fill=bg, align=al)
    return shape


def add_content_chrome(slide: Any, kicker: str, title: str, slide_num: int, title_size: float = 26.0) -> None:
    """Chrome sáng chuẩn PBL6: kicker TEAL, tiêu đề Cambria 26pt không gạch chân, footer đồng bộ."""
    set_bg(slide, BG_LIGHT)
    add_textbox(
        slide,
        0.55,
        0.24,
        11.8,
        0.28,
        [(kicker.upper(), {"font": FONT_BODY, "size": 11.0, "bold": True, "color": TEAL, "space_after": 0})],
        anchor=MSO_ANCHOR.MIDDLE,
        margin=(0.0, 0.0, 0.0, 0.0),
    )
    add_textbox(
        slide,
        0.55,
        0.54,
        12.23,
        0.56,
        [(title.rstrip("."), {"font": FONT_HEAD, "size": title_size, "bold": True, "color": TEXT_DARK, "space_after": 0})],
        anchor=MSO_ANCHOR.TOP,
        margin=(0.0, 0.0, 0.0, 0.0),
    )
    add_textbox(
        slide,
        0.55,
        7.08,
        10.7,
        0.30,
        [(FOOTER_LEFT, {"font": FONT_BODY, "size": 10.0, "color": TEXT_FOOTER, "space_after": 0})],
        anchor=MSO_ANCHOR.MIDDLE,
        margin=(0.0, 0.0, 0.0, 0.0),
    )
    add_textbox(
        slide,
        11.65,
        7.08,
        1.13,
        0.30,
        [(f"{slide_num} / {TOTAL_SLIDES}", {"font": FONT_BODY, "size": 10.0, "bold": True, "color": TEXT_DARK, "align": PP_ALIGN.RIGHT, "space_after": 0})],
        anchor=MSO_ANCHOR.MIDDLE,
        margin=(0.0, 0.0, 0.0, 0.0),
    )


# ---------------------------------------------------------------------------
# XÂY DỰNG 14 SLIDE CHUẨN PBL6 DESIGN SYSTEM
# ---------------------------------------------------------------------------

def build_presentation() -> None:
    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W)
    prs.slide_height = Inches(SLIDE_H)
    blank = prs.slide_layouts[6]

    # =========================================================================
    # SLIDE 1: TRANG BÌA (PBL6 DARK NAVY + CONCENTRIC CIRCLES + BOTTOM TEAL BAR)
    # =========================================================================
    s1 = prs.slides.add_slide(blank)
    set_bg(s1, NAVY)

    add_circle(s1, 9.20, 0.35, 5.20, fill=NAVY_MID)
    add_circle(s1, 10.05, 1.20, 3.55, fill=TEAL_DEEP)
    add_circle(s1, 10.75, 1.90, 2.15, fill=TEAL, text="NIDS", font_size=26.0, font_name=FONT_HEAD)

    add_rect(s1, 0.70, 0.62, 6.75, 0.44, fill=TEAL_DEEP, line=TEAL_BRIGHT, line_pt=1.0, rounded=True, adjust=0.45)
    add_textbox(
        s1, 0.84, 0.64, 6.47, 0.40,
        [("ĐỒ ÁN CUỐI KỲ HỌC PHẦN KIỂM THỬ XÂM NHẬP (NHÓM 4)", {"font": FONT_BODY, "size": 13.5, "bold": True, "color": WHITE, "space_after": 0})],
        anchor=MSO_ANCHOR.MIDDLE, margin=(0.04, 0.04, 0.0, 0.0),
    )

    add_textbox(
        s1, 0.70, 1.32, 9.35, 2.50,
        [
            ("Phát Hiện và Phân Loại Hành Vi Mã Độc Botnet Trên Thiết Bị IoT Sử Dụng Machine Learning", {"font": FONT_HEAD, "size": 31.0, "bold": True, "color": WHITE, "space_after": 12, "line_spacing": 1.15}),
            ("Stratosphere IoT-23 (Đủ 23 Kịch Bản: 3,18M Luồng Sạch Từ 325M Gốc) — Hybrid-L2 & 7 Hành Vi", {"font": FONT_BODY, "size": 14.5, "italic": True, "color": ICE_BLUE, "space_after": 0}),
        ],
        anchor=MSO_ANCHOR.TOP, margin=(0.0, 0.0, 0.0, 0.0),
    )

    add_rect(s1, 0.70, 4.20, 6.60, 1.65, fill=NAVY_MID, line=TEAL, line_pt=1.0, rounded=True, adjust=0.06)
    add_textbox(
        s1, 0.88, 4.32, 6.24, 1.42,
        [
            ("NHÓM SINH VIÊN THỰC HIỆN (NHÓM 4)", {"font": FONT_BODY, "size": 13.5, "bold": True, "color": TEAL_BRIGHT, "space_after": 6}),
            ("• Nguyễn Công Minh (102230306 — 23T_DT3 — 0825385889)", {"font": FONT_BODY, "size": 14.0, "color": WHITE, "space_after": 4}),
            ("• Ngô Văn Công (102230284 — 23T_DT3 — 0775745371)", {"font": FONT_BODY, "size": 14.0, "color": WHITE, "space_after": 0}),
        ],
        anchor=MSO_ANCHOR.MIDDLE,
    )

    add_rect(s1, 7.50, 4.20, 5.13, 1.65, fill=NAVY_MID, line=TEAL, line_pt=1.0, rounded=True, adjust=0.06)
    add_textbox(
        s1, 7.68, 4.32, 4.77, 1.42,
        [
            ("GIẢNG VIÊN HƯỚNG DẪN & ĐƠN VỊ", {"font": FONT_BODY, "size": 13.5, "bold": True, "color": TEAL_BRIGHT, "space_after": 6}),
            ("• GVHD: ThS. Nguyễn Thế Xuân Ly", {"font": FONT_BODY, "size": 15.0, "bold": True, "color": WHITE, "space_after": 4}),
            ("• Khoa CNTT — Trường ĐH Bách khoa, ĐH Đà Nẵng", {"font": FONT_BODY, "size": 14.0, "color": ICE_BLUE, "space_after": 0}),
        ],
        anchor=MSO_ANCHOR.MIDDLE,
    )

    add_rect(s1, 0.0, 6.45, SLIDE_W, 1.05, fill=TEAL, line=None, rounded=False)
    add_textbox(
        s1, 0.70, 6.56, 11.93, 0.82,
        [
            ("Đà Nẵng, Tháng 12/2026   |   Báo Cáo Đồ Án Cuối Kỳ — Kiểm Thử Xâm Nhập", {"font": FONT_HEAD, "size": 16.0, "bold": True, "color": WHITE, "align": PP_ALIGN.CENTER, "space_after": 2}),
            ("Phát Hiện Nhị Phân & 7 Nhóm Hành Vi (gồm Okiru)  •  Tầng Chặn Bổ Trợ Hybrid-L2  •  Diễn Tập 3 Bên", {"font": FONT_BODY, "size": 14.0, "color": ICE_BLUE, "align": PP_ALIGN.CENTER, "space_after": 0}),
        ],
        anchor=MSO_ANCHOR.MIDDLE,
    )

    set_notes(s1, (
        "Kính chào ThS. Nguyễn Thế Xuân Ly cùng các bạn. Hôm nay Nhóm 4 gồm Nguyễn Công Minh và Ngô Văn Công "
        "xin trình bày đồ án cuối kỳ học phần Kiểm thử Xâm nhập với đề tài Phát hiện và Phân loại Hành vi Mã độc Botnet IoT "
        "sử dụng Machine Learning trên toàn bộ 23 kịch bản Stratosphere IoT-23 (lấy mẫu luồng chuẩn hóa 3,18 triệu luồng sạch từ hơn 325 triệu luồng thô). "
        "Bài trình bày đi qua bốn phần chính: bối cảnh bài toán và quy trình làm sạch chống rò rỉ dữ liệu, "
        "kiến trúc phát hiện lai 2 tầng, kết quả thực nghiệm đa mô hình cùng 5 phép thử zero-day ngoài miền, và hệ thống Live Demo 3 bên."
    ))

    # =========================================================================
    # SLIDE 2: 01 / ĐẶT VẤN ĐỀ & MỤC TIÊU (4 THẺ SEMANTIC TINT + BADGE 01..04)
    # =========================================================================
    s2 = prs.slides.add_slide(blank)
    add_content_chrome(s2, "01 / ĐẶT VẤN ĐỀ & MỤC TIÊU", "Thách Thức Giám Sát Botnet IoT & Mục Tiêu Đề Tài", 2)

    cards_s2 = [
        (0.55, 1.26, "01", TEAL, TINT_BLUE, BORDER_BLUE, "Thiết bị IoT dễ bị biến thành Botnet", [
            ("Lỗ hổng phổ biến", "Camera IP, router gia đình hay giữ mật khẩu điều khiển từ xa (Telnet) mặc định."),
            ("Cách tấn công đa dạng", "Mirai, Hajime, Okiru quét cổng ồ ạt; Torii liên lạc bí mật về máy chủ điều khiển (C&C)."),
        ]),
        (6.81, 1.26, "02", TEXT_RED, TINT_RED, BORDER_RED, "Hạn chế của tường lửa mẫu chữ ký cũ", [
            ("Bỏ sót biến thể mới", "Luật tĩnh viết sẵn (như Snort/Suricata) chỉ bắt mẫu cũ, đổi cổng là bị lọt."),
            ("Khó lộ kết nối ngầm", "Kênh điều khiển (C&C) của Torii gửi ít gói, chậm giống lưu lượng SmartHome sạch."),
        ]),
        (0.55, 4.14, "03", TEXT_AMBER, TINT_AMBER, BORDER_AMBER, "Yêu cầu khi chặn trực tiếp trong mạng", [
            ("Xử lý dưới 0,5 ms/luồng", "Phải phân loại từng luồng kết nối tức thì, tránh làm nghẽn thiết bị nhúng."),
            ("Ít báo động giả", "Không chặn nhầm gói tin bình thường như đồng bộ giờ (NTP) hay cảm biến (MQTT)."),
        ]),
        (6.81, 4.14, "04", TEXT_TEAL, TINT_TEAL, BORDER_TEAL, "Mục tiêu 3 phần của đồ án", [
            ("AI dùng 12 đặc trưng", "Bỏ địa chỉ IP phòng lab; vừa lọc sạch/độc vừa phân biệt 7 nhóm hành vi."),
            ("Kiểm chứng & Diễn tập", "Giải thích quyết định AI, thử 5 họ chưa từng học và demo 3 bên thực tế."),
        ]),
    ]
    for cx, cy, badge, bcol, cfill, cborder, ctitle, items in cards_s2:
        tx, ty, tw = add_card_shell(
            s2, cx, cy, 5.97, 2.66, fill=cfill, border=cborder, badge_text=badge, badge_color=bcol, title=ctitle, title_size=16.5
        )
        add_bullets(s2, tx, ty + 0.08, tw, 1.88, items, font_size=14.5, space_after=10)

    set_notes(s2, (
        "Ở phần đặt vấn đề, các thiết bị IoT như camera hay router gia dụng thường có cấu hình bảo mật yếu và cổng Telnet mở, "
        "tạo điều kiện cho botnet Mirai, Hajime hay Muhstik lây nhiễm làm bàn đạp DDoS. Trong khi đó, hệ thống IDS "
        "dựa vào chữ ký truyền thống gặp khó khăn trước các biến thể mới và những dòng C&C ẩn danh tần suất thấp như Torii. "
        "Do thiết bị IoT yêu cầu độ trễ phản hồi rất thấp, mục tiêu của nhóm là xây dựng một pipeline Học máy chỉ dùng "
        "12 đặc trưng hành vi luồng mạng, không học vẹt IP, đạt suy luận dưới 0,5 mili-giây và tích hợp vào mô hình "
        "giám sát 3 bên để kiểm chứng thực tế."
    ))

    # =========================================================================
    # SLIDE 3: 02 / DỮ LIỆU & TIỀN XỬ LÝ (1/2) — ZEEK SAMPLE + KPI CARDS
    # =========================================================================
    s3 = prs.slides.add_slide(blank)
    add_content_chrome(s3, "02 / DỮ LIỆU & TIỀN XỬ LÝ (1/2)", "Tổng Quan Tập Dữ Liệu Thô Stratosphere IoT-23 (Zeek Log)", 3)

    tx3, ty3, tw3 = add_card_shell(
        s3, 0.55, 1.22, 12.23, 3.36, fill=WHITE, border=BORDER_SLATE,
        badge_text="01", badge_color=NAVY,
        title="4 dòng log mạng thực tế IoT-23 (23 cột gốc — lọc giữ 12 đặc trưng hành vi thuần)",
        title_size=15.5,
    )

    cols_z = [
        ("Thời gian / ID (Loại)", True),
        ("IP nguồn (Loại)", True),
        ("Dịch vụ (Loại)", True),
        ("Cổng đích", False),
        ("Giao thức", False),
        ("Trạng thái", False),
        ("Chuỗi cờ", False),
        ("Byte gửi", False),
        ("Nhãn thật", False),
    ]
    rows_z = [
        ["1532525568 / CQqEh...", "192.168.100.111", "-", "23", "tcp", "S0", "S", "-", "Malicious"],
        ["1551388036 / C5EGA...", "192.168.1.200", "-", "23", "tcp", "S0", "S", "0", "Malicious"],
        ["1526113xxx / CYvq0...", "192.168.100.103", "-", "7311", "tcp", "S0", "S", "-", "Benign"],
        ["1526198xxx / CO0xl...", "192.168.100.103", "-", "14472", "udp", "S0", "D", "-", "Benign"],
    ]
    tbl_s3 = s3.shapes.add_table(5, 9, Inches(tx3), Inches(ty3 + 0.04), Inches(tw3), Inches(2.14)).table
    col_ws = [2.05, 1.50, 1.22, 0.96, 0.88, 1.00, 0.90, 0.92, 1.32]
    s_fac = tw3 / sum(col_ws)
    for j, wv in enumerate(col_ws):
        tbl_s3.columns[j].width = Inches(wv * s_fac)

    for j, (cname, is_drop) in enumerate(cols_z):
        hdr_bg = TEXT_RED if is_drop else NAVY
        style_cell(tbl_s3.cell(0, j), cname, font_size=10.5, bold=True, color=WHITE, fill=hdr_bg, align=PP_ALIGN.CENTER)

    for i, rdata in enumerate(rows_z, 1):
        is_mal = (rdata[-1] == "Malicious")
        for j, val in enumerate(rdata):
            is_drop = cols_z[j][1]
            if is_drop:
                bg, fg = TINT_RED, TEXT_RED
            elif j == 8:
                bg = TINT_RED if is_mal else TINT_TEAL
                fg = TEXT_RED if is_mal else TEXT_TEAL
            else:
                bg = WHITE if i % 2 == 1 else TINT_SLATE
                fg = TEXT_BODY
            style_cell(tbl_s3.cell(i, j), val, font_size=10.5, bold=(j == 8), color=fg, fill=bg, align=PP_ALIGN.CENTER)

    add_textbox(
        s3, tx3, ty3 + 2.26, tw3, 0.34,
        [("Chú thích: Ô đỏ = cột định danh phòng lab hoặc cột khuyết '-' bị loại bỏ; ô xanh/xám = đặc trưng hành vi thuần giữ lại.", {"font": FONT_BODY, "size": 12.0, "bold": True, "color": TEXT_MUTED, "space_after": 0})],
        anchor=MSO_ANCHOR.MIDDLE, margin=(0.0, 0.0, 0.0, 0.0),
    )

    add_kpi_card(
        s3, 0.55, 4.78, 2.85, 2.04,
        value="3.178.692", label="Luồng sạch từ 23 kịch bản", sub="3,45M thô -> lọc 274.073 nhiễu",
        fill=TINT_BLUE, border=BORDER_BLUE, val_color=NAVY, val_size=26.0,
    )
    add_kpi_card(
        s3, 3.60, 4.78, 2.85, 2.04,
        value="80 / 20", label="Chia tập chống rò rỉ", sub="2.542.956 Train / 635.736 Test",
        fill=TINT_TEAL, border=BORDER_TEAL, val_color=TEAL_DARK, val_size=26.0,
    )
    tx3r, ty3r, tw3r = add_card_shell(
        s3, 6.65, 4.78, 6.13, 2.04, fill=WHITE, border=BORDER_SLATE,
        badge_text="02", badge_color=TEAL,
        title="Lấy mẫu Kịch bản B & Data Hygiene", title_size=15.5,
    )
    add_bullets(s3, tx3r, ty3r + 0.04, tw3r, 1.32, [
        ("Streaming 250k/kịch bản", "Phủ đủ 20 mã độc + 3 honeypot sạch từ 325M dòng thô 8,94 GB."),
        ("Lệch 20,5:1 & Data Hygiene", "Lọc 274k nhãn nhiễu Capture-35/43; tối ưu ngưỡng tự nhiên 95,3%:4,7%."),
    ], font_size=13.5, space_after=6)

    set_notes(s3, (
        "Slide này minh họa 4 dòng log Zeek thực tế trích từ tập IoT-23. Nếu giữ cột định danh IP phòng lab hay timestamp và uid, "
        "mô hình sẽ học vẹt địa chỉ máy thay vì hành vi kết nối. Vì vậy nhóm dùng chiến lược lấy mẫu giới hạn 250 nghìn luồng mỗi kịch bản "
        "trên đủ 23 tệp gốc (gần 325 triệu luồng thô), kết hợp bước Data Hygiene lọc bỏ 274.073 luồng nhiễu chéo nhãn ở Capture-35-1 và Capture-43-1, "
        "rồi chia phân tầng 80/20 thành 2.542.956 dòng Train và 635.736 dòng Clean Test độc lập (tỷ lệ lệch lớp 95,34% Malicious : 4,66% Benign, xấp xỉ 20,5:1)."
    ))

    # =========================================================================
    # SLIDE 4: 02 / DỮ LIỆU & TIỀN XỬ LÝ (2/2) — EDA HEATMAP + ANTI-LEAKAGE
    # =========================================================================
    s4 = prs.slides.add_slide(blank)
    add_content_chrome(s4, "02 / DỮ LIỆU & TIỀN XỬ LÝ (2/2)", "Phân Bố Hành Vi Cổng & Quy Trình Chống Rò Rỉ 12 Đặc Trưng", 4)

    tx4, ty4, tw4 = add_card_shell(
        s4, 0.55, 1.24, 6.75, 5.58, fill=WHITE, border=BORDER_SLATE,
        title="Heatmap Cổng đích vs Trạng thái Kết nối (Test)", title_size=15.5,
    )
    add_fitted_picture(s4, "fig18_port_connstate_heatmap.png", tx4, ty4 + 0.04, tw4, 4.42)
    add_textbox(
        s4, tx4, 6.34, tw4, 0.38,
        [("Ghi chú: 84,21% lưu lượng Benign trên Test mang trạng thái S0 (chủ yếu UDP cổng 53/123).", {"font": FONT_BODY, "size": 12.0, "bold": True, "color": TEXT_MUTED, "space_after": 0})],
        anchor=MSO_ANCHOR.MIDDLE, margin=(0.0, 0.0, 0.0, 0.0),
    )

    steps_s4 = [
        (1.24, "01", NAVY, TINT_BLUE, BORDER_BLUE, "Làm sạch 12 cột trước khi đưa vào AI", [
            ("9 cột số (cổng, byte, gói)", "Chuyển ký hiệu thiếu '-' về 0 để phép tính số học không bị lỗi."),
            ("3 cột chữ (giao thức, cờ)", "Gom các giá trị trống về chung một nhãn 'UNKNOWN'."),
        ]),
        (3.16, "02", TEAL, TINT_TEAL, BORDER_TEAL, "Đổi chữ sang số — không lộ tập Kiểm thử", [
            ("Học từ điển chỉ trên Train", "OrdinalEncoder lập bảng (3 giao thức, 13 trạng thái, 185 chuỗi cờ)."),
            ("An toàn khi gặp giá trị lạ", "Chuỗi mới chưa từng thấy lúc học tự gán mã -1 thay vì lỗi."),
        ]),
        (5.08, "03", TEXT_GREEN, TINT_SLATE, BORDER_SLATE, "Chuẩn hóa thang đo & Dùng chung 1 quy trình", [
            ("Tách theo loại mô hình", "Đưa 9 cột số về cùng thang đo cho mô hình tuyến tính; cây giữ gốc."),
            ("Train & Chạy thật giống hệt", "Mọi bước test và demo đi qua cùng bộ biến đổi để tránh sai lệch."),
        ]),
    ]
    for cy, badge, bcol, cfill, cborder, stitle, spts in steps_s4:
        tx, ty, tw = add_card_shell(
            s4, 7.52, cy, 5.26, 1.74, fill=cfill, border=cborder,
            badge_text=badge, badge_color=bcol, title=stitle, title_size=15.0,
        )
        add_bullets(s4, tx, ty + 0.02, tw, 1.12, spts, font_size=14.0, space_after=4)

    set_notes(s4, (
        "Biểu đồ heatmap bên trái chỉ ra lý do không thể dùng luật tĩnh đơn giản: tới 84,21 phần trăm lưu lượng "
        "sạch trên tập Test 23 kịch bản cũng mang trạng thái S0 (chủ yếu qua cổng DNS 53 và đồng bộ giờ 123 bằng UDP). Vì vậy cần mô hình AI học "
        "đồng thời nhiều đặc trưng. Ở cột bên phải là quy trình xử lý 12 cột: bước 1 đưa khuyết thiếu về 0/UNKNOWN; "
        "bước 2 dùng OrdinalEncoder học từ điển chỉ trên Train (3 proto, 13 conn_state, 185 history, nhãn mới -> -1); "
        "bước 3 chuẩn hóa thang đo 9 cột số cho Logistic Regression còn mô hình cây giữ nguyên giá trị gốc."
    ))

    # =========================================================================
    # SLIDE 5: 03 / KIẾN TRÚC HỆ THỐNG — SƠ ĐỒ HERO + 3 TRỤ CỘT
    # =========================================================================
    s5 = prs.slides.add_slide(blank)
    add_content_chrome(s5, "03 / KIẾN TRÚC HỆ THỐNG", "Kiến Trúc Phòng Thủ Lai 2 Tầng & Chuỗi Xử Lý Inline", 5)

    add_rect(s5, 0.55, 1.20, 12.23, 3.60, fill=WHITE, line=BORDER_SLATE, line_pt=1.0, rounded=True, adjust=0.03)
    add_fitted_picture(s5, "fig1_system_architecture.png", 0.72, 1.26, 11.89, 3.48)

    pillars_s5 = [
        (0.55, "L1", NAVY, TINT_BLUE, BORDER_BLUE, "Tầng L1: Phân loại bằng AI", [
            ("Chặn nhanh nhị phân", "Phân biệt gói sạch hay độc dưới 0,5 ms/luồng."),
            ("Nhận diện 7 hành vi", "Gắn nhãn PortScan, Okiru, DDoS, BruteForce, C&C, Torii."),
        ]),
        (4.70, "L2", TEAL, TINT_TEAL, BORDER_TEAL, "Tầng L2: Khóa IP & Luật bổ trợ", [
            ("Khóa cứng IP-Blacklist", "IP đã vi phạm bị chặn mọi gói sau, không cho lách."),
            ("Luật Hybrid-L2", "Bắt thêm cổng C&C nhạy cảm (4444/6667/8443) & quét cổng."),
        ]),
        (8.85, "IO", TEXT_GREEN, TINT_SLATE, BORDER_SLATE, "Bảo vệ IoT Đóng Mặc Định", [
            ("Chặn ngay khi vi phạm", "Trả mã 403 cấm truy cập hoặc ngắt kết nối tức thì."),
            ("An toàn khi mất AI", "Trạm giám sát ngắt -> trả 503 giữ nguyên thiết bị."),
        ]),
    ]
    for lx, badge, bcol, cfill, cborder, ptitle, ppts in pillars_s5:
        tx, ty, tw = add_card_shell(
            s5, lx, 4.98, 3.93, 1.88, fill=cfill, border=cborder,
            badge_text=badge, badge_color=bcol, title=ptitle, title_size=15.0,
        )
        add_bullets(s5, tx, ty + 0.04, tw, 1.20, ppts, font_size=14.0, space_after=5)

    set_notes(s5, (
        "Sơ đồ kiến trúc tổng thể của hệ thống gồm ba trụ cột phối hợp khép kín. Ở tầng đầu tiên, bộ suy luận "
        "nhị phân phân tách lưu lượng sạch và độc hại theo thời gian thực; khi phát hiện bất thường, mô hình đa lớp "
        "7 hành vi (gồm thêm Okiru) sẽ gắn nhãn chi tiết nhóm tấn công. Ở tầng bảo vệ thứ hai, cổng IP-Blacklist kiểm tra địa chỉ "
        "nguồn trước để triệt tiêu hành vi lách tường lửa, đồng thời lớp Hybrid-L2 kích hoạt luật cổng C&C và cửa sổ trượt 60 giây. "
        "Thiết bị IoT nạn nhân vận hành Fail-Closed trả 403/503."
    ))

    # =========================================================================
    # SLIDE 6: 04 / THIẾT KẾ THỰC NGHIỆM (ANTI-SPOILER)
    # =========================================================================
    s6 = prs.slides.add_slide(blank)
    add_content_chrome(s6, "04 / THIẾT KẾ THỰC NGHIỆM", "Cấu Hình 5 Thuật Toán Đối Sánh & 4 Tuyến Kiểm Định", 6)

    tx6, ty6, tw6 = add_card_shell(
        s6, 0.55, 1.24, 7.35, 5.58, fill=WHITE, border=BORDER_SLATE,
        badge_text="01", badge_color=NAVY,
        title="5 Mô hình Nhị phân huấn luyện trên 2.542.956 luồng", title_size=15.5,
    )
    add_styled_table(
        s6, tx6, ty6 + 0.06, tw6, 3.86,
        ["Thuật toán", "Dạng dữ liệu 12 cột", "Cấu hình huấn luyện chính"],
        [
            ["Logistic Regression", "9 số chuẩn hóa + 3 mã chữ", "Tối đa 200 vòng lặp (seed=42)"],
            ["Decision Tree", "9 số gốc + 3 mã chữ", "1 cây quyết định, sâu tối đa 12"],
            ["Random Forest", "9 số gốc + 3 mã chữ", "25 cây song song, sâu tối đa 12"],
            ["XGBoost", "9 số gốc + 3 mã chữ", "100 cây tăng cường (hist), sâu 6, lr=0,1"],
            ["LightGBM (Điều chuẩn)", "9 số gốc + 3 mã chữ", "250 cây, sâu 7, 31 lá, lr=0,08, col=0,7, L2=5"],
        ],
        [1.95, 2.05, 2.99],
        font_size=11.0, header_size=12.0,
        highlight_rows={4: TINT_TEAL}, center_cols={1},
    )
    add_bullets(s6, tx6, 5.90, tw6, 0.78, [
        ("Đóng gói dùng lại đồng bộ", "Lưu mô hình kèm bộ mã hóa chữ và bộ chuẩn hóa 9 cột số vào 2 tệp .joblib."),
    ], font_size=14.0, space_after=2)

    tx6a, ty6a, tw6a = add_card_shell(
        s6, 8.12, 1.24, 4.66, 2.64, fill=TINT_AMBER, border=BORDER_AMBER,
        badge_text="02", badge_color=TEXT_AMBER,
        title="Xử lý lệch lớp (Nhị phân vs 7 lớp)", title_size=15.0,
    )
    add_bullets(s6, tx6a, ty6a + 0.06, tw6a, 1.88, [
        ("Nhị phân 20,5 : 1", "Giữ phân bố tự nhiên tốt hơn balanced weight (tránh tụt Demo 23/28->9/28)."),
        ("Đa lớp 7 hành vi (thêm Okiru)", "Phạt nghịch đảo tần suất cho lớp hiếm Torii (24 mẫu): Tổng / (7 x số mẫu)."),
    ], font_size=13.5, space_after=7)

    tx6b, ty6b, tw6b = add_card_shell(
        s6, 8.12, 4.10, 4.66, 2.72, fill=TINT_BLUE, border=BORDER_BLUE,
        badge_text="03", badge_color=TEAL,
        title="4 phép kiểm chứng độ tin cậy", title_size=15.5,
    )
    add_bullets(s6, tx6b, ty6b + 0.06, tw6b, 1.98, [
        ("Đo phân tách tổng thể", "Tính ROC/PR-AUC trên 635.736 luồng 23s & chéo 1,14M tập cũ."),
        ("Giải thích & Thử bỏ cột", "Đo đóng góp từng cột (SHAP 10k mẫu) & học lại khi bỏ cột cổng."),
        ("Thử 5 mã độc chưa từng học", "Giấu từng họ khỏi Train (LOSO gồm Okiru), thử cùng ~26,6k gói sạch."),
    ], font_size=13.5, space_after=6)

    set_notes(s6, (
        "Trong thiết kế thực nghiệm trên 23 kịch bản (2.542.956 dòng Train sạch), LightGBM được tinh chỉnh điều chuẩn "
        "(250 cây, sâu 7, 31 lá, learning_rate=0.08, colsample_bytree=0.7, reg_lambda=5.0) giúp triệt tiêu báo động giả ở cổng dịch vụ 8088. "
        "Về xử lý lệch lớp 20,5:1 ở bài toán nhị phân, thực nghiệm đối chứng chứng minh giữ phân bố tự nhiên kết hợp chỉnh ngưỡng vượt trội hơn class_weight='balanced'. "
        "Với bài toán đa lớp 7 hành vi (gồm thêm Okiru), nhóm áp dụng trọng số mẫu nghịch đảo cho lớp hiếm Torii (24 dòng Train)."
    ))

    # =========================================================================
    # SLIDE 7: 05 / KẾT QUẢ THỰC NGHIỆM (1/4) — BẢNG 5 MÔ HÌNH + ROC/PR-AUC
    # =========================================================================
    s7 = prs.slides.add_slide(blank)
    add_content_chrome(s7, "05 / KẾT QUẢ THỰC NGHIỆM (1/4)", "Đối Sánh 5 Thuật Toán & Đường Cong ROC / PR-AUC (635,7k Test 23s)", 7)

    add_styled_table(
        s7, 0.55, 1.20, 12.23, 2.24,
        ["Mô hình (Test 635.736)", "Accuracy", "Precision", "Recall", "F1-Score", "ROC-AUC", "PR-AUC", "Train (s)"],
        [
            ["Logistic Regression", "99,25%", "99,37%", "99,85%", "99,61%", "0,962827", "0,997111", "23,78"],
            ["Decision Tree", "99,84%", "99,84%", "99,99%", "99,92%", "0,999592", "0,999967", "17,81"],
            ["Random Forest", "99,75%", "99,74%", "99,998%", "99,87%", "0,999920", "0,999996", "51,45"],
            ["XGBoost", "99,97%", "99,98%", "99,995%", "99,99%", "0,999955", "0,999998", "34,95"],
            ["LightGBM (Đề xuất)", "99,99%", "99,99%", "99,998%", "99,9954%", "0,999998", "1,000000", "45,24"],
        ],
        [2.45, 1.32, 1.32, 1.32, 1.44, 1.50, 1.50, 1.38],
        font_size=11.0, header_size=11.5,
        highlight_rows={4: TINT_TEAL},
        right_align_cols={1, 2, 3, 4, 5, 6, 7},
    )

    add_rect(s7, 0.55, 3.60, 7.82, 3.26, fill=WHITE, line=BORDER_SLATE, line_pt=1.0, rounded=True, adjust=0.04)
    add_fitted_picture(s7, "fig15_roc_curves.png", 0.67, 3.68, 7.58, 3.10)

    tx7r, ty7r, tw7r = add_card_shell(
        s7, 8.57, 3.60, 4.21, 3.26, fill=TINT_TEAL, border=BORDER_TEAL, border_pt=1.2,
        badge_text="★", badge_color=TEAL,
        title="Vì sao chọn LightGBM?", title_color=TEAL_DARK, title_size=16.0,
    )
    add_bullets(s7, tx7r, ty7r + 0.04, tw7r, 2.52, [
        ("Phân tách cao nhất", "ROC-AUC 0,999998 & PR-AUC 1,000000 dẫn đầu tuyệt đối."),
        ("Chính xác trên cả 2 bộ", "Đạt 99,991% (23s) & 99,986% (1,14M cũ); FPR chỉ 0,14%."),
        ("Đủ nhanh chặn tức thì", "Trễ 0,18 ms/luồng C++ Booster (< 0,5 ms chuẩn IPS)."),
        ("0/50 hạt giống cổng 8088", "Triệt tiêu hoàn toàn báo động giả cổng dịch vụ nhờ col=0,7, L2=5."),
    ], font_size=13.5, space_after=4)

    set_notes(s7, (
        "Bảng kết quả đối sánh trên 635.736 luồng kiểm thử sạch (23 kịch bản) cho thấy LightGBM vượt trội toàn diện so với "
        "XGBoost, Random Forest, Decision Tree và Logistic Regression: đạt Accuracy 99,9912%, F1-Score 99,9954%, "
        "ROC-AUC 0,999998 và PR-AUC tiệm cận 1,000000; FPR giảm còn 0,14% (chỉ 41 FP trên 29.620 luồng sạch, thấp gấp 3,5 lần XGBoost với 144 FP). "
        "Độ trễ đơn luồng C++ Booster đạt 0,1819 ms/flow (P95 0,1874 ms), đồng thời kiểm định chéo trên tập cũ 1,14M vẫn giữ 99,9863% Accuracy."
    ))

    # =========================================================================
    # SLIDE 8: 05 / KẾT QUẢ THỰC NGHIỆM (2/4) — CONFUSION MATRIX
    # =========================================================================
    s8 = prs.slides.add_slide(blank)
    add_content_chrome(s8, "05 / KẾT QUẢ THỰC NGHIỆM (2/4)", "Ma Trận Nhầm Lẫn Nhị Phân & Đa Lớp 7 Hành Vi (gồm Okiru)", 8)

    tx8l, ty8l, tw8l = add_card_shell(
        s8, 0.55, 1.24, 5.95, 4.66, fill=WHITE, border=BORDER_SLATE,
        badge_text="01", badge_color=NAVY,
        title="Nhị phân (Đúng sạch 29.579 | Nhầm 41 | Bỏ sót 15)", title_size=14.5,
    )
    add_fitted_picture(s8, "fig6_confusion_matrix.png", tx8l, ty8l + 0.04, tw8l, 3.96)

    tx8r, ty8r, tw8r = add_card_shell(
        s8, 6.72, 1.24, 6.06, 4.66, fill=WHITE, border=BORDER_SLATE,
        badge_text="02", badge_color=TEAL,
        title="Đa lớp 7 hành vi (Độ đúng 99,98% | Macro F1 98,59%)", title_size=14.5,
    )
    add_fitted_picture(s8, "figure_multiclass_confusion_matrix.png", tx8r, ty8r + 0.04, tw8r, 3.96)

    add_rect(s8, 0.55, 6.04, 12.23, 0.84, fill=TINT_TEAL, line=BORDER_TEAL, line_pt=1.0, rounded=True, adjust=0.14)
    add_bullets(s8, 0.78, 6.14, 11.78, 0.66, [
        ("F1 từng lớp (7 nhóm)", "Sạch 99,85% | Quét cổng 99,99% | Okiru 100,00% | DDoS 100,00% | BruteForce 98,99% | C&C 98,99% | Torii 92,31% (6/6 đa lớp).")
    ], font_size=13.5, space_after=0, bullet_char="★ ", kw_color=TEAL_DARK)

    set_notes(s8, (
        "Hai ma trận nhầm lẫn trên toàn bộ 635.736 luồng kiểm thử sạch của 23 kịch bản. Bên trái là mô hình Nhị phân: "
        "trong hơn 606 nghìn luồng tấn công chỉ bỏ sót 15 luồng (Recall 99,9975%), còn trong 29.620 luồng sạch chỉ báo nhầm 41 luồng (FPR 0,14%). "
        "Bên phải là mô hình Đa lớp 7 hành vi (bổ sung lớp Okiru từ các kịch bản mới): Accuracy tổng thể đạt 99,98% và Macro F1 tăng lên 98,59%; "
        "Okiru và DDoS đạt F1 100,00%, còn Torii đạt 6/6 Recall (F1 92,31%) nhờ trọng số cân bằng lớp hiếm."
    ))

    # =========================================================================
    # SLIDE 9: 05 / KẾT QUẢ THỰC NGHIỆM (3/4) — SHAP & ABLATION
    # =========================================================================
    s9 = prs.slides.add_slide(blank)
    add_content_chrome(s9, "05 / KẾT QUẢ THỰC NGHIỆM (3/4)", "AI Dựa Vào Cột Nào & Kiểm Chứng Không Học Vẹt Cổng", 9)

    tx9l, ty9l, tw9l = add_card_shell(
        s9, 0.55, 1.24, 5.95, 4.66, fill=WHITE, border=BORDER_SLATE,
        badge_text="01", badge_color=NAVY,
        title="Mức đóng góp từng cột (SHAP — 10.000 mẫu Test)", title_size=14.5,
    )
    add_fitted_picture(s9, "fig24_shap_summary.png", tx9l, ty9l + 0.04, tw9l, 3.96)

    tx9r, ty9r, tw9r = add_card_shell(
        s9, 6.72, 1.24, 6.06, 4.66, fill=WHITE, border=BORDER_SLATE,
        badge_text="02", badge_color=TEAL,
        title="Bỏ từng nhóm cột & Train lại thật (Ablation 2,54M)", title_size=14.5,
    )
    add_fitted_picture(s9, "ablation.png", tx9r, ty9r + 0.04, tw9r, 3.96)

    add_rect(s9, 0.55, 6.04, 12.23, 0.84, fill=TINT_BLUE, line=BORDER_BLUE, line_pt=1.0, rounded=True, adjust=0.14)
    add_bullets(s9, 0.78, 6.14, 11.78, 0.66, [
        ("Không lệ thuộc số cổng", "Cổng đích (1,39) & Cổng nguồn (0,94) đóng góp lớn nhất, nhưng bỏ CẢ 2 CỘT CỔNG thì F1 chỉ giảm 0,32% xuống 99,67%.")
    ], font_size=14.0, space_after=0, bullet_char="★ ", kw_color=NAVY)

    set_notes(s9, (
        "Để chứng minh mô hình không học vẹt số hiệu cổng, nhóm thực hiện hai kiểm chứng độc lập trên dữ liệu 23 kịch bản. "
        "Bên trái, Native TreeSHAP (10k mẫu) cho thấy sự đóng góp cân bằng hơn nhờ điều chuẩn colsample=0,7: cổng đích id.resp_p (1,39), "
        "cổng nguồn id.orig_p (0,94), giao thức proto (0,68), orig_ip_bytes (0,54), orig_pkts (0,43) và history (0,41). "
        "Bên phải, True Retrain Ablation khi bỏ hoàn toàn cả hai cột cổng thì F1 chỉ giảm 0,32% (từ 99,9954% xuống 99,6718%)."
    ))

    # =========================================================================
    # SLIDE 10: 05 / KẾT QUẢ THỰC NGHIỆM (4/4) — LOSO & OOD
    # =========================================================================
    s10 = prs.slides.add_slide(blank)
    add_content_chrome(s10, "05 / KẾT QUẢ THỰC NGHIỆM (4/4)", "Thử Nghiệm 5 Họ Mã Độc Chưa Từng Học (Zero-Day / LOSO)", 10)

    tx10l, ty10l, tw10l = add_card_shell(
        s10, 0.55, 1.24, 7.35, 5.58, fill=WHITE, border=BORDER_SLATE,
        badge_text="01", badge_color=NAVY,
        title="Giấu hẳn 1 họ khỏi Train — kiểm cùng ~26.600 mẫu sạch", title_size=15.0,
    )
    add_fitted_picture(s10, "fig23_loso_ood_matrix.png", tx10l, ty10l + 0.04, tw10l, 4.86)

    ood_cards = [
        (1.24, 1.62, "✓", TEXT_GREEN, TINT_TEAL, BORDER_TEAL, "Tổng quát tốt họ tương đồng", [
            ("Muhstik & Mirai-Var", "Chưa từng gặp nhưng đạt F1 = 90,51% (PR 0,996) và 81,75%."),
        ]),
        (3.00, 2.12, "!", TEXT_RED, TINT_RED, BORDER_RED, "Điểm mù ngưỡng 0,5 với C&C lạ", [
            ("Torii (ẩn khi học)", "ROC-AUC 0,9665–0,9998 nhưng tại ngưỡng 0,5 bắt 0/30."),
            ("Hakai & Okiru (OOD)", "F1 đạt 35,37% (Hakai) và 66,48% (Okiru) dù ROC > 0,997."),
        ]),
        (5.28, 1.54, "→", TEAL, TINT_BLUE, BORDER_BLUE, "Kết luận thiết kế tường lửa", [
            ("Ghép tầng luật Hybrid-L2", "Không phó mặc 1 ngưỡng 0,5 -> bổ sung luật tầng 2."),
        ]),
    ]
    for cy, ch, badge, bcol, cfill, cborder, ot, opts in ood_cards:
        tx, ty, tw = add_card_shell(
            s10, 8.12, cy, 4.66, ch, fill=cfill, border=cborder,
            badge_text=badge, badge_color=bcol, title=ot, title_size=15.0,
        )
        add_bullets(s10, tx, ty + 0.02, tw, ch - 0.62, opts, font_size=13.5, space_after=4)

    set_notes(s10, (
        "Ở phép thử 5-Scenario Leave-One-Scenario-Out trên 23 kịch bản, nhóm rút hoàn toàn từng họ (kể cả Okiru mới thêm) khỏi Train. "
        "Nhờ học thêm nhiều mẫu tấn công đa dạng hơn cùng LightGBM điều chuẩn, LOSO_Mirai-Var tăng vọt lên F1 = 81,75% và LOSO_Hakai lên F1 = 35,37%; "
        "Muhstik đạt F1 = 90,51% và Okiru đạt F1 = 66,48% (ROC 0,9983). Riêng dòng C&C ẩn danh Torii dù có ROC-AUC 0,9665 đến 0,9998 vẫn rơi về 0/30 tại ngưỡng 0,5 — "
        "chứng minh vẫn cần phòng tuyến Hybrid-L2 bọc lót."
    ))

    # =========================================================================
    # SLIDE 11: 06 / HỆ THỐNG LIVE DEMO 3 BÊN (1/2)
    # =========================================================================
    s11 = prs.slides.add_slide(blank)
    add_content_chrome(s11, "06 / HỆ THỐNG LIVE DEMO 3 BÊN (1/2)", "Môi Trường Diễn Tập Thực Chiến & Hardening Bảo Mật", 11)

    tx11a, ty11a, tw11a = add_card_shell(
        s11, 0.55, 1.24, 6.28, 2.70, fill=WHITE, border=BORDER_SLATE,
        badge_text="R", badge_color=TEXT_RED,
        title="Bên 1: Red Team Attacker Console (:9090)", title_size=14.5,
    )
    add_fitted_picture(s11, "attacker_console.png", tx11a, ty11a, tw11a, 2.08)

    tx11b, ty11b, tw11b = add_card_shell(
        s11, 0.55, 4.10, 6.28, 2.72, fill=WHITE, border=BORDER_SLATE,
        badge_text="V", badge_color=TEAL,
        title="Bên 3: Victim SmartHome IoT (:8088 / Telnet :2323)", title_size=14.5,
    )
    add_fitted_picture(s11, "victim_portal.png", tx11b, ty11b, tw11b, 2.10)

    tx11c, ty11c, tw11c = add_card_shell(
        s11, 7.03, 1.24, 5.75, 2.40, fill=TINT_TEAL, border=BORDER_TEAL,
        badge_text="01", badge_color=TEAL,
        title="Diễn tập 3 bên & Kết nối mạng thật", title_size=15.5,
    )
    add_bullets(s11, tx11c, ty11c + 0.04, tw11c, 1.72, [
        ("5 Kịch bản thực chiến", "4 luồng sạch + 28 luồng tấn công (quét cổng, dò Telnet, C&C, DDoS)."),
        ("Đọc log mạng Zeek thật", "Cầu nối tự đọc đuôi log thật, làm sạch ô trống '-' như lúc Train."),
    ], font_size=14.0, space_after=6)

    tx11d, ty11d, tw11d = add_card_shell(
        s11, 7.03, 3.82, 5.75, 3.00, fill=TINT_BLUE, border=BORDER_BLUE,
        badge_text="02", badge_color=NAVY,
        title="6 lớp bảo vệ tự kiểm thử (36/36 PyTest)", title_size=15.5,
    )
    add_bullets(s11, tx11d, ty11d + 0.04, tw11d, 2.30, [
        ("Chống lách & chèn mã", "Kiểm tra IP-Blacklist trước; lọc mã độc XSS trên giao diện SOC."),
        ("Khóa API & Giới hạn RAM", "Xác thực bằng token bí mật; chặn SSRF; giới hạn 10.000 IP lưu vết."),
        ("Đóng an toàn (Fail-Closed)", "Thiết bị IoT trả 403 nếu bị khóa, hoặc 503 khi mất kết nối bộ AI."),
    ], font_size=14.0, space_after=6)

    set_notes(s11, (
        "Mô hình demo của nhóm tách thành ba phân hệ độc lập: giao diện tấn công ở cổng 9090 bắn ra 5 kịch bản "
        "gồm 4 luồng Benign sạch và 28 luồng mã độc, trong đó kịch bản Brute-Force mở cả kết nối TCP thật vào cổng Telnet 2323 "
        "của thiết bị IoT nạn nhân ở cổng 8088. Ngoài luồng mô phỏng, cầu nối Zeek conn.log đọc log mạng thật và chuẩn hóa "
        "an toàn mọi giá trị thiếu, cùng bản tách độc lập blue_team/ và red_team/ trên cổng 9091 dùng RED_CONSOLE_TOKEN. Toàn bộ phần mềm demo đã được gia cố bảo mật và kiểm thử tự động đạt 36 trên 36 bài PyTest: "
        "kiểm tra IP-Blacklist trước để chống bypass, xác thực X-SOC-Token bằng hmac.compare_digest không nhúng token vào HTML, "
        "chặn XSS, chặn SSRF, giới hạn bộ nhớ và bảo đảm thiết bị Victim Fail-Closed trả HTTP 503 khi mất kết nối NIDS."
    ))

    # =========================================================================
    # SLIDE 12: 06 / HỆ THỐNG LIVE DEMO 3 BÊN (2/2) — SOC DASHBOARD + KPI
    # =========================================================================
    s12 = prs.slides.add_slide(blank)
    add_content_chrome(s12, "06 / HỆ THỐNG LIVE DEMO 3 BÊN (2/2)", "Trung Tâm Giám Sát SOC Dashboard & Độ Trễ Thực Tế", 12)

    tx12l, ty12l, tw12l = add_card_shell(
        s12, 0.55, 1.24, 8.20, 5.58, fill=WHITE, border=BORDER_SLATE,
        badge_text="B", badge_color=NAVY,
        title="SOC Dashboard sau vòng Hybrid-L2 (28/28 Malicious bị chặn, 0% FP)", title_size=15.0,
    )
    add_fitted_picture(s12, "dashboard_demo.png", tx12l, ty12l + 0.04, tw12l, 4.86)

    add_kpi_card(
        s12, 8.95, 1.24, 3.83, 1.74,
        value="5,97 ms", label="Độ trễ HTTP toàn trình TB",
        sub="Đo 100 lượt kiểm tra thật (P95 = 16,25 ms)",
        fill=TINT_TEAL, border=BORDER_TEAL, val_color=TEAL_DARK, val_size=28.0,
    )
    add_kpi_card(
        s12, 8.95, 3.16, 3.83, 1.74,
        value="0,23 ms", label="Suy luận tại bộ giám sát AI",
        sub="Chạy cả Nhị phân + 7 lớp + Hybrid-L2",
        fill=TINT_BLUE, border=BORDER_BLUE, val_color=NAVY, val_size=28.0,
    )
    add_kpi_card(
        s12, 8.95, 5.08, 3.83, 1.74,
        value="0 / 4", label="Báo động giả trên Benign",
        sub="Thông suốt 100% gói NTP, MQTT, HTTP 8088",
        fill=WHITE, border=BORDER_SLATE, val_color=TEXT_GREEN, val_size=28.0,
    )

    set_notes(s12, (
        "Ảnh chụp màn hình SOC Dashboard ghi nhận ngay sau vòng diễn tập thứ ba của chế độ Hybrid-L2 với "
        "blacklist đã được reset sạch trước mỗi vòng. Giao diện hiển thị rõ trạng thái Auto-Block đang bật, "
        "Hybrid-L2 đang bật, danh sách IP khóa cùng phân loại chi tiết từ mô hình đa lớp 7 hành vi. "
        "Độ trễ HTTP toàn trình trung bình đạt 5,97 ms (P95 là 16,25 ms), AI Guardian EMA chỉ 0,23–0,26 ms và không chặn nhầm cổng 8088 hay gói Benign nào."
    ))

    # =========================================================================
    # SLIDE 13: 07 / ĐỐI SÁNH ML-ONLY VS HYBRID-L2
    # =========================================================================
    s13 = prs.slides.add_slide(blank)
    add_content_chrome(s13, "07 / ĐỐI SÁNH ML-ONLY VS HYBRID-L2", "Tác Động Của Phòng Thủ Lai 2 Tầng Trên 3 Vòng Reset Sạch", 13)

    tx13l, ty13l, tw13l = add_card_shell(
        s13, 0.55, 1.24, 7.62, 5.58, fill=WHITE, border=BORDER_SLATE,
        badge_text="01", badge_color=NAVY,
        title="Đối sánh 5 kịch bản (Trung bình 3 vòng reset sạch Blacklist)", title_size=15.0,
    )
    add_fitted_picture(s13, "demo_scenarios.png", tx13l, ty13l + 0.04, tw13l, 4.86)

    tx13t, ty13t, tw13t = add_card_shell(
        s13, 8.37, 1.24, 4.41, 2.74, fill=WHITE, border=BORDER_SLATE,
        badge_text="02", badge_color=NAVY,
        title="Tổng hợp 28 luồng tấn công", title_size=15.5,
    )
    add_styled_table(
        s13, tx13t, ty13t + 0.04, tw13t, 1.94,
        ["Lớp phòng vệ", "Chặn (Mal)", "Benign FP"],
        [
            ["ML trực tiếp (L1)", "23/28 (82,1%)", "0/4 (0%)"],
            ["ML + IP-Blacklist", "27/28 (96,4%)", "0/4 (0%)"],
            ["Hybrid-L2", "28/28 (100%)", "0/4 (0%)"],
        ],
        [1.72, 1.25, 1.08],
        font_size=11.0, header_size=11.5,
        highlight_rows={2: TINT_TEAL},
        right_align_cols={1, 2},
    )

    tx13b, ty13b, tw13b = add_card_shell(
        s13, 8.37, 4.16, 4.41, 2.66, fill=TINT_TEAL, border=BORDER_TEAL, border_pt=1.2,
        badge_text="★", badge_color=TEAL,
        title="Phân tích đóng góp từng lớp", title_color=TEAL_DARK, title_size=15.5,
    )
    add_bullets(s13, tx13b, ty13b + 0.04, tw13b, 1.96, [
        ("ML trực tiếp 23/28", "Bắt BruteForce 6/6, Hajime 10/10, Mirai 6/8, Torii 1/4."),
        ("IP-Blacklist bù 4/28", "Khóa tức thì 2 Mirai & 2 Torii tiếp theo từ IP đã lộ."),
        ("Hybrid-L2 bù 1/28", "Bắt trọn gói Torii C&C đầu tiên cổng 4444/6667/8443."),
    ], font_size=14.0, space_after=5)

    set_notes(s13, (
        "Biểu đồ chứng minh định lượng cho kiến trúc phòng thủ hai tầng sau khi reset sạch IP-Blacklist trước mỗi vòng. "
        "Nhờ LightGBM điều chuẩn mới, ML trực tiếp nâng từ 21/28 lên 23/28 (82,1%, Mirai Scan 6/8) với 0/4 Benign FP. "
        "Khi bật IP-Blacklist ở chế độ ML-Only, hệ thống đạt 27/28 (96,4%), chỉ lọt gói Torii C&C đầu tiên. "
        "Khi kích hoạt Hybrid-L2, tầng L2 bắt nốt gói Torii đầu tiên đó, đạt 28/28 (100%) với 0/4 báo động giả."
    ))

    # =========================================================================
    # SLIDE 14: 08 / KẾT LUẬN & HƯỚNG PHÁT TRIỂN (CHUẨN PBL6 SLIDE 24)
    # =========================================================================
    s14 = prs.slides.add_slide(blank)
    set_bg(s14, NAVY)

    add_circle(s14, 9.45, 0.25, 4.90, fill=NAVY_MID)
    add_circle(s14, 10.25, 1.05, 3.30, fill=TEAL_DEEP)
    add_circle(s14, 10.90, 1.70, 2.00, fill=TEAL)

    add_textbox(
        s14, 0.55, 0.30, 8.5, 0.28,
        [("08 / KẾT LUẬN & HƯỚNG PHÁT TRIỂN", {"font": FONT_BODY, "size": 11.0, "bold": True, "color": TEAL_BRIGHT, "space_after": 0})],
        anchor=MSO_ANCHOR.MIDDLE, margin=(0.0, 0.0, 0.0, 0.0),
    )
    add_textbox(
        s14, 0.55, 0.60, 9.2, 0.54,
        [("Tổng Kết Nghiên Cứu & Hướng Nâng Cấp Tiếp Theo", {"font": FONT_HEAD, "size": 26.0, "bold": True, "color": WHITE, "space_after": 0})],
        anchor=MSO_ANCHOR.MIDDLE, margin=(0.0, 0.0, 0.0, 0.0),
    )

    add_rect(s14, 0.55, 1.38, 6.00, 4.55, fill=NAVY_MID, line=TEAL, line_pt=1.2, rounded=True, adjust=0.05)
    add_textbox(
        s14, 0.78, 1.54, 5.54, 4.22,
        [
            ("KẾT LUẬN CỐT LÕI ĐÃ ĐẠT ĐƯỢC", {"font": FONT_HEAD, "size": 17.0, "bold": True, "color": TEAL_BRIGHT, "space_after": 10}),
            ("• Đủ 23 kịch bản & Data Hygiene: 2,54M Train / 635,7k Test từ 325M dòng thô, 12 đặc trưng chống rò rỉ.", {"font": FONT_BODY, "size": 14.0, "color": WHITE, "space_after": 8}),
            ("• LightGBM điều chuẩn: Acc 99,99%, F1 99,9954%, ROC-AUC 0,999998, FPR 0,14%, trễ 0,18 ms; Đa lớp 7 họ 98,59%.", {"font": FONT_BODY, "size": 14.0, "color": ICE_BLUE, "space_after": 8}),
            ("• Phòng thủ Hybrid-L2: ML 23/28 -> Hybrid-L2 chặn 28/28 (100%), 0/4 Benign FP trên diễn tập 3 bên.", {"font": FONT_BODY, "size": 14.0, "color": WHITE, "space_after": 0}),
        ],
    )

    add_rect(s14, 6.78, 1.38, 6.00, 4.55, fill=NAVY_MID, line=TEAL, line_pt=1.2, rounded=True, adjust=0.05)
    add_textbox(
        s14, 7.01, 1.54, 5.54, 4.22,
        [
            ("HẠN CHẾ & HƯỚNG PHÁT TRIỂN TIẾP THEO", {"font": FONT_HEAD, "size": 17.0, "bold": True, "color": TEAL_BRIGHT, "space_after": 10}),
            ("• Hiệu chỉnh ngưỡng hậu nghiệm: Giữ phân bố tự nhiên 20,5:1 + chỉnh ngưỡng thay vì ép cân bằng trọng số.", {"font": FONT_BODY, "size": 14.0, "color": WHITE, "space_after": 8}),
            ("• Thêm đặc trưng theo cửa sổ thời gian: Đếm số cổng quét theo giây đưa thẳng vào đầu vào AI.", {"font": FONT_BODY, "size": 14.0, "color": ICE_BLUE, "space_after": 8}),
            ("• Phát hiện bất thường mới: Kết hợp học hành vi bình thường (Isolation Forest) bắt zero-day C&C.", {"font": FONT_BODY, "size": 14.0, "color": WHITE, "space_after": 0}),
        ],
    )

    add_rect(s14, 0.0, 6.22, SLIDE_W, 1.28, fill=TEAL, line=None, rounded=False)
    add_textbox(
        s14, 0.60, 6.32, 12.13, 1.08,
        [
            ("CẢM ƠN THẦY CÔ ĐÃ LẮNG NGHE!   |   Sẵn Sàng Demo Trực Tiếp & Q&A", {"font": FONT_HEAD, "size": 20.0, "bold": True, "color": WHITE, "align": PP_ALIGN.CENTER, "space_after": 4}),
            ("Kho mã nguồn & 2 Notebook: https://github.com/vcongggggg/iot-botnet-detection-ml", {"font": FONT_BODY, "size": 14.0, "bold": True, "color": ICE_BLUE, "align": PP_ALIGN.CENTER, "space_after": 0}),
        ],
        anchor=MSO_ANCHOR.MIDDLE,
    )

    set_notes(s14, (
        "Tóm lại, đồ án đã nâng cấp thành công lên trọn bộ 23 kịch bản Stratosphere IoT-23 (3,18 triệu luồng sạch sau Data Hygiene "
        "từ 325 triệu luồng thô), lựa chọn LightGBM điều chuẩn đạt Accuracy 99,99%, F1 99,9954%, ROC-AUC 0,999998 và độ trễ 0,1819 ms; "
        "đồng thời kiểm chứng đa lớp 7 họ (gồm Okiru) và hệ thống Live Demo 3 bên đạt 28/28 (100%, 0/4 Benign FP). "
        "Nhóm xin cảm ơn thầy cô và sẵn sàng demo trực tiếp cũng như giải đáp câu hỏi phản biện."
    ))

    prs.save(OUTPUT_PPTX)
    print(f"[+] Đã xuất Slide mới tại: {OUTPUT_PPTX} ({len(prs.slides)} slides)")


def export_pptx_to_pdf(pptx_path: str = OUTPUT_PPTX, pdf_path: str = OUTPUT_PDF) -> None:
    import win32com.client
    ppt = win32com.client.DispatchEx("PowerPoint.Application")
    pres = ppt.Presentations.Open(os.path.abspath(pptx_path), ReadOnly=1, Untitled=0, WithWindow=0)
    try:
        pres.SaveAs(os.path.abspath(pdf_path), 32)
    finally:
        try:
            pres.Close()
        except Exception:
            pass
        try:
            ppt.Quit()
        except Exception:
            pass
    print(f"[+] Đã xuất Slide PDF thành công tại: {pdf_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pptx (+ optional PDF export)")
    parser.add_argument("--export-pdf", action="store_true", help="Export PPTX to PDF via PowerPoint COM")
    args = parser.parse_args()
    build_presentation()
    if args.export_pdf:
        export_pptx_to_pdf()
