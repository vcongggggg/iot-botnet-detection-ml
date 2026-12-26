# -*- coding: utf-8 -*-
"""
Script xây dựng Báo cáo Đồ án Cuối kỳ (.docx / .pdf) chuẩn học thuật ĐH Bách Khoa - ĐH Đà Nẵng
Chuẩn hóa theo phong cách và quy chuẩn đồ án chuyên ngành PBL6:
  - 100% Times New Roman, bảng màu Navy (#1B365D) + Slate, cỡ chữ cố định ĐHBK.
  - Khổ A4, lề chuẩn (trái 3.5 cm, phải/trên/dưới 2.0/2.5/2.5 cm, BODY_WIDTH = 15.5 cm).
  - Không in đậm tùy tiện trong thân bài / gạch đầu dòng / ô dữ liệu bảng.
  - Công thức toán học OMML chuẩn Word kèm giải thích "Trong đó:".
  - Mục lục tự động cấp 1-2, danh mục Hình/Bảng 2-pass Word COM + PyMuPDF số trang thật.
"""

from __future__ import annotations

import argparse
import os
import re
import time
from html import escape as _xml_escape
from typing import Any

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS_DIR = os.path.join(BASE_DIR, "report_assets")
SLIDE_FIG_DIR = os.path.join(BASE_DIR, "figures_slide")
OUT_DOCX_1 = os.path.join(BASE_DIR, "Bao_Cao_Cuoi_Ky_IoT_Botnet_ML_Nhom4.docx")
OUT_PDF = os.path.join(BASE_DIR, "Bao_Cao_Cuoi_Ky_IoT_Botnet_ML_Nhom4.pdf")

# ---------------------------------------------------------------------------
# Bảng màu & Kích thước chuẩn ĐHBK - ĐHĐN (PBL6 Style)
# ---------------------------------------------------------------------------
NAVY_HEX = "1B365D"
NAVY_RGB = RGBColor(0x1B, 0x36, 0x5D)
BLACK_RGB = RGBColor(0x00, 0x00, 0x00)
CAPTION_RGB = RGBColor(0x33, 0x41, 0x55)
SUBTITLE_RGB = RGBColor(0x33, 0x33, 0x33)
HEADER_GRAY_RGB = RGBColor(0x66, 0x66, 0x66)
WHITE_RGB = RGBColor(0xFF, 0xFF, 0xFF)

BODY_WIDTH_CM = 15.5  # 21.0 - 3.5 - 2.0
BODY_WIDTH_DXA = 8788

SIZE_H1 = 16.0
SIZE_H2 = 14.0
SIZE_H3 = 13.0
SIZE_BODY = 13.0
SIZE_CAPTION = 12.0
SIZE_TABLE = 11.0
SIZE_WIDE_TABLE = 9.5
SIZE_HEADER_FOOTER = 10.0


# ---------------------------------------------------------------------------
# OOXML & Typography Helpers (100% Times New Roman)
# ---------------------------------------------------------------------------

def _force_rfonts(el: Any, font_name: str = "Times New Roman") -> None:
    rPr = el if el.tag == qn("w:rPr") else el.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme", "w:csTheme"):
        qn_attr = qn(attr)
        if qn_attr in rFonts.attrib:
            del rFonts.attrib[qn_attr]
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rFonts.set(qn(attr), font_name)


def set_run_font(run: Any, name: str = "Times New Roman", size_pt: float | None = SIZE_BODY,
                 bold: bool | None = None, italic: bool | None = None,
                 color_rgb: RGBColor | None = None) -> None:
    run.font.name = "Times New Roman"
    _force_rfonts(run._r, "Times New Roman")
    if size_pt is not None:
        run.font.size = Pt(size_pt)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    if color_rgb is not None:
        run.font.color.rgb = color_rgb


def _set_style_font(style: Any, size_pt: float, bold: bool = False, italic: bool = False,
                    color: RGBColor = BLACK_RGB) -> None:
    style.font.name = "Times New Roman"
    style.font.size = Pt(size_pt)
    style.font.bold = bold
    style.font.italic = italic
    style.font.color.rgb = color
    _force_rfonts(style._element, "Times New Roman")


def set_cell_shading(cell: Any, color_hex: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    existing = tcPr.find(qn("w:shd"))
    if existing is not None:
        tcPr.remove(existing)
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="{color_hex}"/>')
    tcPr.append(shading)


def set_cell_margins(cell: Any, top: int = 60, bottom: int = 60, left: int = 75, right: int = 75) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    existing = tcPr.find(qn("w:tcMar"))
    if existing is not None:
        tcPr.remove(existing)
    tcMar = OxmlElement("w:tcMar")
    for m, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def set_row_cant_split(row: Any) -> None:
    trPr = row._tr.get_or_add_trPr()
    if trPr.find(qn("w:cantSplit")) is None:
        trPr.append(OxmlElement("w:cantSplit"))


def set_row_header(row: Any) -> None:
    trPr = row._tr.get_or_add_trPr()
    if trPr.find(qn("w:tblHeader")) is None:
        trPr.append(OxmlElement("w:tblHeader"))


def _set_table_borders(table: Any, color_hex: str = "CBD5E1", sz: str = "4") -> None:
    tblPr = table._tbl.tblPr
    existing = tblPr.find(qn("w:tblBorders"))
    if existing is not None:
        tblPr.remove(existing)
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:color="{color_hex}" w:sz="{sz}" w:space="0"/>'
        f'<w:left w:val="single" w:color="{color_hex}" w:sz="{sz}" w:space="0"/>'
        f'<w:bottom w:val="single" w:color="{color_hex}" w:sz="{sz}" w:space="0"/>'
        f'<w:right w:val="single" w:color="{color_hex}" w:sz="{sz}" w:space="0"/>'
        f'<w:insideH w:val="single" w:color="{color_hex}" w:sz="{sz}" w:space="0"/>'
        f'<w:insideV w:val="single" w:color="{color_hex}" w:sz="{sz}" w:space="0"/>'
        "</w:tblBorders>"
    )
    tblPr.append(borders)


def _set_table_fixed_width(table: Any, col_widths_cm: list[float]) -> None:
    tblPr = table._tbl.tblPr
    total_dxa = sum(int(round(w * 566.929)) for w in col_widths_cm)
    existing_w = tblPr.find(qn("w:tblW"))
    if existing_w is not None:
        tblPr.remove(existing_w)
    tblPr.append(parse_xml(f'<w:tblW {nsdecls("w")} w:w="{total_dxa}" w:type="dxa"/>'))

    existing_layout = tblPr.find(qn("w:tblLayout"))
    if existing_layout is not None:
        tblPr.remove(existing_layout)
    tblPr.append(parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>'))

    tblGrid = table._tbl.find(qn("w:tblGrid"))
    if tblGrid is not None:
        table._tbl.remove(tblGrid)
    new_grid = OxmlElement("w:tblGrid")
    for w_cm in col_widths_cm:
        gc = OxmlElement("w:gridCol")
        gc.set(qn("w:w"), str(int(round(w_cm * 566.929))))
        new_grid.append(gc)
    tblPr.addnext(new_grid)

    table.autofit = False
    for row in table.rows:
        for idx, w_cm in enumerate(col_widths_cm):
            if idx < len(row.cells):
                dxa = int(round(w_cm * 566.929))
                tcPr = row.cells[idx]._tc.get_or_add_tcPr()
                old_w = tcPr.find(qn("w:tcW"))
                if old_w is not None:
                    tcPr.remove(old_w)
                tcPr.append(parse_xml(f'<w:tcW {nsdecls("w")} w:w="{dxa}" w:type="dxa"/>'))


def set_cover_page_borders(section: Any) -> None:
    sectPr = section._sectPr
    for old in sectPr.findall(qn("w:pgBorders")):
        sectPr.remove(old)
    pgBorders = OxmlElement("w:pgBorders")
    pgBorders.set(qn("w:offsetFrom"), "page")
    for side in ("top", "left", "bottom", "right"):
        b = OxmlElement(f"w:{side}")
        b.set(qn("w:val"), "double")
        b.set(qn("w:sz"), "18")
        b.set(qn("w:space"), "24")
        b.set(qn("w:color"), "000000")
        pgBorders.append(b)
    sectPr.append(pgBorders)


def clear_page_borders(section: Any) -> None:
    sectPr = section._sectPr
    for old in sectPr.findall(qn("w:pgBorders")):
        sectPr.remove(old)


def set_page_numbering(section: Any, fmt: str = "decimal", start: int | None = None) -> None:
    sectPr = section._sectPr
    for old in sectPr.findall(qn("w:pgNumType")):
        sectPr.remove(old)
    pgNumType = OxmlElement("w:pgNumType")
    pgNumType.set(qn("w:fmt"), fmt)
    if start is not None:
        pgNumType.set(qn("w:start"), str(start))
    sectPr.append(pgNumType)


def add_field(paragraph: Any, field_text: str, font_size: float = SIZE_HEADER_FOOTER,
              italic: bool = False, color_rgb: RGBColor = BLACK_RGB) -> None:
    r_begin = paragraph.add_run()
    set_run_font(r_begin, size_pt=font_size, italic=italic, color_rgb=color_rgb)
    fld1 = OxmlElement("w:fldChar")
    fld1.set(qn("w:fldCharType"), "begin")
    r_begin._r.append(fld1)

    r_instr = paragraph.add_run()
    set_run_font(r_instr, size_pt=font_size, italic=italic, color_rgb=color_rgb)
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = field_text
    r_instr._r.append(instr)

    r_sep = paragraph.add_run()
    set_run_font(r_sep, size_pt=font_size, italic=italic, color_rgb=color_rgb)
    fld2 = OxmlElement("w:fldChar")
    fld2.set(qn("w:fldCharType"), "separate")
    r_sep._r.append(fld2)

    r_val = paragraph.add_run("1")
    set_run_font(r_val, size_pt=font_size, italic=italic, color_rgb=color_rgb)

    r_end = paragraph.add_run()
    set_run_font(r_end, size_pt=font_size, italic=italic, color_rgb=color_rgb)
    fld3 = OxmlElement("w:fldChar")
    fld3.set(qn("w:fldCharType"), "end")
    r_end._r.append(fld3)


def configure_section_geometry(section: Any, top: float = 2.5, bottom: float = 2.5,
                               left: float = 3.5, right: float = 2.0) -> None:
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(top)
    section.bottom_margin = Cm(bottom)
    section.left_margin = Cm(left)
    section.right_margin = Cm(right)
    section.header_distance = Cm(1.25)
    section.footer_distance = Cm(1.25)


def setup_styles_and_settings(doc: Document) -> None:
    settings_el = doc.settings.element
    if settings_el.find(qn("w:updateFields")) is None:
        uf = OxmlElement("w:updateFields")
        uf.set(qn("w:val"), "true")
        settings_el.append(uf)
    compat = settings_el.find(qn("w:compat"))
    if compat is None:
        compat = OxmlElement("w:compat")
        settings_el.append(compat)
    if compat.find(qn("w:doNotExpandShiftReturn")) is None:
        compat.append(OxmlElement("w:doNotExpandShiftReturn"))

    styles_el = doc.styles.element
    doc_def = styles_el.find(qn("w:docDefaults"))
    if doc_def is not None:
        rPrDef = doc_def.find(qn("w:rPrDefault"))
        if rPrDef is not None:
            rPr_inner = rPrDef.find(qn("w:rPr"))
            if rPr_inner is not None:
                _force_rfonts(rPr_inner, "Times New Roman")

    normal = doc.styles["Normal"]
    _set_style_font(normal, SIZE_BODY, bold=False, italic=False, color=BLACK_RGB)
    npf = normal.paragraph_format
    npf.line_spacing = 1.5
    npf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    npf.first_line_indent = Cm(1.0)
    npf.space_before = Pt(0)
    npf.space_after = Pt(6)

    h1 = doc.styles["Heading 1"]
    _set_style_font(h1, SIZE_H1, bold=True, italic=False, color=NAVY_RGB)
    h1pf = h1.paragraph_format
    h1pf.alignment = WD_ALIGN_PARAGRAPH.CENTER
    h1pf.page_break_before = True
    h1pf.line_spacing = 1.3
    h1pf.space_before = Pt(6)
    h1pf.space_after = Pt(12)
    h1pf.first_line_indent = Cm(0)
    h1pf.keep_with_next = True

    h2 = doc.styles["Heading 2"]
    _set_style_font(h2, SIZE_H2, bold=True, italic=False, color=NAVY_RGB)
    h2pf = h2.paragraph_format
    h2pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
    h2pf.keep_with_next = True
    h2pf.line_spacing = 1.3
    h2pf.space_before = Pt(12)
    h2pf.space_after = Pt(6)
    h2pf.first_line_indent = Cm(0)

    h3 = doc.styles["Heading 3"]
    _set_style_font(h3, SIZE_H3, bold=True, italic=True, color=BLACK_RGB)
    h3pf = h3.paragraph_format
    h3pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
    h3pf.keep_with_next = True
    h3pf.line_spacing = 1.3
    h3pf.space_before = Pt(8)
    h3pf.space_after = Pt(4)
    h3pf.first_line_indent = Cm(0)

    for toc_lvl, indent_cm, is_bold in [("toc 1", 0.0, True), ("toc 2", 0.6, False)]:
        if toc_lvl in doc.styles:
            ts = doc.styles[toc_lvl]
        else:
            ts = doc.styles.add_style(toc_lvl, WD_STYLE_TYPE.PARAGRAPH)
            ts.base_style = doc.styles["Normal"]
        ts.style_id = toc_lvl.replace(" ", "").upper()
        _set_style_font(
            ts,
            SIZE_BODY,
            bold=is_bold,
            italic=False,
            color=NAVY_RGB if toc_lvl == "toc 1" else BLACK_RGB,
        )
        tpf = ts.paragraph_format
        tpf.alignment = WD_ALIGN_PARAGRAPH.LEFT
        tpf.left_indent = Cm(indent_cm)
        tpf.right_indent = Cm(1.0)
        tpf.first_line_indent = Cm(0)
        tpf.line_spacing = 1.2
        tpf.space_before = Pt(2.5 if toc_lvl == "toc 1" else 0.5)
        tpf.space_after = Pt(1.0)
        pPr = ts._element.get_or_add_pPr()
        tabs = pPr.find(qn("w:tabs"))
        if tabs is not None:
            pPr.remove(tabs)
        pPr.append(parse_xml(f'<w:tabs {nsdecls("w")}><w:tab w:val="right" w:leader="dot" w:pos="{BODY_WIDTH_DXA}"/></w:tabs>'))


def _add_front_matter_title(doc: Document, title: str, page_break: bool = True) -> None:
    """Tiêu đề phần tiền đề cùng cỡ Heading 1 (16pt Bold Navy CENTER) nhưng không đưa vào TOC."""
    p = doc.add_paragraph(style="Normal")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.page_break_before = page_break
    p.paragraph_format.line_spacing = 1.3
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(12)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(title)
    set_run_font(r, size_pt=SIZE_H1, bold=True, italic=False, color_rgb=NAVY_RGB)


def add_heading_custom(doc: Document, text: str, level: int = 1, page_break_before: bool | None = None):
    p = doc.add_paragraph(style=f"Heading {level}")
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.keep_with_next = True
    if level == 1:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if page_break_before is not None:
            p.paragraph_format.page_break_before = page_break_before
        col = NAVY_RGB
        sz = SIZE_H1
        itl = False
    elif level == 2:
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        col = NAVY_RGB
        sz = SIZE_H2
        itl = False
    else:
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        col = BLACK_RGB
        sz = SIZE_H3
        itl = True
    r = p.add_run(text)
    set_run_font(r, size_pt=sz, bold=True, italic=itl, color_rgb=col)
    return p


def add_body_para(doc: Document, text: str, bold_prefix: str | None = None,
                  justify: bool = True, indent: bool = True):
    """Đoạn văn chuẩn 13pt Times New Roman đen, không in đậm tùy tiện tiền tố."""
    p = doc.add_paragraph(style="Normal")
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY if justify else WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.first_line_indent = Cm(1.0) if indent else Cm(0)
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(6)
    combined = f"{bold_prefix}{text}" if bold_prefix else text
    r = p.add_run(combined)
    set_run_font(r, size_pt=SIZE_BODY, bold=False, italic=False, color_rgb=BLACK_RGB)
    return p


def add_bullet_para(doc: Document, bold_prefix: str | None, text: str, level: int = 0):
    """Bullet phân cấp chuẩn PBL6 ('-' -> '+' -> '•'), thụt treo, 13pt thường."""
    prefixes = {0: "- ", 1: "+ "}
    prefix = prefixes.get(level, "• ")
    indents_cm = {0: 1.0, 1: 1.6}
    left_cm = indents_cm.get(level, 2.2)

    p = doc.add_paragraph(style="Normal")
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.left_indent = Cm(left_cm)
    p.paragraph_format.first_line_indent = Cm(-0.4)
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(3)
    combined = f"{prefix}{bold_prefix or ''}{text}"
    r = p.add_run(combined)
    set_run_font(r, size_pt=SIZE_BODY, bold=False, italic=False, color_rgb=BLACK_RGB)
    return p


def _normalize_col_widths(col_widths: list[float] | None, ncols: int) -> list[float]:
    if not col_widths:
        each = round(BODY_WIDTH_CM / ncols, 2)
        ws = [each] * ncols
        ws[-1] = round(ws[-1] + (BODY_WIDTH_CM - sum(ws)), 2)
        return ws
    total = sum(col_widths)
    if abs(total - BODY_WIDTH_CM) <= 0.02:
        return list(col_widths)
    scaled = [round(w * BODY_WIDTH_CM / total, 2) for w in col_widths]
    diff = round(BODY_WIDTH_CM - sum(scaled), 2)
    widest = max(range(len(scaled)), key=lambda idx: scaled[idx])
    scaled[widest] = round(scaled[widest] + diff, 2)
    return scaled


def add_styled_table(doc: Document, headers: list[str], rows: list[list[str] | tuple[Any, ...]],
                     caption_text: str | None = None, col_widths: list[float] | None = None,
                     center_cols: set[int] | None = None, font_size_pt: float | None = None):
    if caption_text:
        p_cap = doc.add_paragraph(style="Normal")
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.first_line_indent = Cm(0)
        p_cap.paragraph_format.space_before = Pt(8)
        p_cap.paragraph_format.space_after = Pt(4)
        p_cap.paragraph_format.line_spacing = 1.2
        p_cap.paragraph_format.keep_with_next = True
        r_cap = p_cap.add_run(caption_text)
        set_run_font(r_cap, size_pt=SIZE_CAPTION, bold=False, italic=True, color_rgb=CAPTION_RGB)

    ncols = len(headers)
    norm_widths = _normalize_col_widths(col_widths, ncols)
    body_sz = font_size_pt if font_size_pt is not None else (SIZE_WIDE_TABLE if ncols >= 9 else SIZE_TABLE)

    table = doc.add_table(rows=1 + len(rows), cols=ncols)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_table_borders(table, color_hex="CBD5E1", sz="4")
    _set_table_fixed_width(table, norm_widths)

    hdr_row = table.rows[0]
    set_row_header(hdr_row)
    set_row_cant_split(hdr_row)
    for idx, h_text in enumerate(headers):
        cell = hdr_row.cells[idx]
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_shading(cell, NAVY_HEX)
        set_cell_margins(cell, top=65, bottom=65, left=40 if ncols >= 6 else 75, right=40 if ncols >= 6 else 75)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = Pt(1)
        p.paragraph_format.space_after = Pt(1)
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.keep_with_next = True
        r = p.add_run(h_text)
        set_run_font(r, size_pt=body_sz, bold=True, italic=False, color_rgb=WHITE_RGB)

    center_set = set(center_cols) if center_cols is not None else {0}
    for r_idx, row_data in enumerate(rows):
        row = table.rows[r_idx + 1]
        set_row_cant_split(row)
        bg_color = "F4F7FA" if r_idx % 2 == 1 else "FFFFFF"
        for c_idx in range(ncols):
            val = row_data[c_idx] if c_idx < len(row_data) else ""
            cell = row.cells[c_idx]
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_shading(cell, bg_color)
            set_cell_margins(cell, top=55, bottom=55, left=40 if ncols >= 6 else 75, right=40 if ncols >= 6 else 75)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if c_idx in center_set else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(1)
            p.paragraph_format.line_spacing = 1.15
            r = p.add_run(str(val))
            # Chuẩn PBL6: dữ liệu trong bảng không in đậm cột 0
            set_run_font(r, size_pt=body_sz, bold=False, italic=False, color_rgb=BLACK_RGB)

    p_sp = doc.add_paragraph(style="Normal")
    p_sp.paragraph_format.first_line_indent = Cm(0)
    p_sp.paragraph_format.space_before = Pt(0)
    p_sp.paragraph_format.space_after = Pt(4)
    p_sp.paragraph_format.line_spacing = 1.0
    return table


def add_figure_with_caption(doc: Document, img_filename: str, caption_text: str,
                            width_inches: float = 5.7, folder: str = ASSETS_DIR) -> None:
    img_path = os.path.join(folder, img_filename)
    assert os.path.exists(img_path), f"LỖI CHÍ MẠNG: Tập tin ảnh không tồn tại: {img_path}"

    width_cm = min(14.8, max(11.5, round(width_inches * 2.45, 2)))
    p_img = doc.add_paragraph(style="Normal")
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.first_line_indent = Cm(0)
    p_img.paragraph_format.space_before = Pt(8)
    p_img.paragraph_format.space_after = Pt(2)
    p_img.paragraph_format.keep_with_next = True
    run_img = p_img.add_run()
    run_img.add_picture(img_path, width=Cm(width_cm))

    p_cap = doc.add_paragraph(style="Normal")
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.first_line_indent = Cm(0)
    p_cap.paragraph_format.space_before = Pt(4)
    p_cap.paragraph_format.space_after = Pt(8)
    p_cap.paragraph_format.line_spacing = 1.2
    r_cap = p_cap.add_run(caption_text)
    set_run_font(r_cap, size_pt=SIZE_CAPTION, bold=False, italic=True, color_rgb=CAPTION_RGB)


def insert_toc_field(doc: Document) -> None:
    """Chèn mục lục tự động cấp 1-2 chuẩn PBL6."""
    p = doc.add_paragraph(style="Normal")
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(4)
    pPr = p._p.get_or_add_pPr()
    pPr.append(parse_xml(f'<w:tabs {nsdecls("w")}><w:tab w:val="right" w:leader="dot" w:pos="{BODY_WIDTH_DXA}"/></w:tabs>'))

    r_begin = p.add_run()
    set_run_font(r_begin, size_pt=SIZE_BODY, color_rgb=BLACK_RGB)
    fld1 = OxmlElement("w:fldChar")
    fld1.set(qn("w:fldCharType"), "begin")
    fld1.set(qn("w:dirty"), "true")
    r_begin._r.append(fld1)

    r_instr = p.add_run()
    set_run_font(r_instr, size_pt=SIZE_BODY, color_rgb=BLACK_RGB)
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = 'TOC \\o "1-2" \\h \\z \\u'
    r_instr._r.append(instr)

    r_sep = p.add_run()
    set_run_font(r_sep, size_pt=SIZE_BODY, color_rgb=BLACK_RGB)
    fld2 = OxmlElement("w:fldChar")
    fld2.set(qn("w:fldCharType"), "separate")
    r_sep._r.append(fld2)

    r_ph = p.add_run("Đang tự động cập nhật Mục lục từ các đề mục cấp 1–2...")
    set_run_font(r_ph, size_pt=SIZE_BODY, italic=True, color_rgb=HEADER_GRAY_RGB)

    r_end = p.add_run()
    set_run_font(r_end, size_pt=SIZE_BODY, color_rgb=BLACK_RGB)
    fld3 = OxmlElement("w:fldChar")
    fld3.set(qn("w:fldCharType"), "end")
    r_end._r.append(fld3)


def set_paragraph_bottom_border(paragraph: Any, color_hex: str = "CCCCCC", sz: str = "4") -> None:
    pPr = paragraph._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), sz)
    bottom.set(qn("w:space"), "4")
    bottom.set(qn("w:color"), color_hex)
    pBdr.append(bottom)
    pPr.append(pBdr)


# ---------------------------------------------------------------------------
# OMML Word Equations + "Trong đó:" Helpers (chuẩn PBL6)
# ---------------------------------------------------------------------------

def _omml_r(text: str, upright: bool = False, sz_half: int = 26) -> str:
    sty = "<m:rPr><m:sty m:val=\"p\"/></m:rPr>" if upright else ""
    return (
        f"<m:r>{sty}"
        "<w:rPr><w:rFonts w:ascii=\"Times New Roman\" w:hAnsi=\"Times New Roman\" w:cs=\"Times New Roman\"/>"
        f"<w:sz w:val=\"{sz_half}\"/><w:szCs w:val=\"{sz_half}\"/></w:rPr>"
        f"<m:t xml:space=\"preserve\">{_xml_escape(text)}</m:t></m:r>"
    )


def _omml_sub(base: str, sub: str) -> str:
    return f"<m:sSub><m:e>{base}</m:e><m:sub>{sub}</m:sub></m:sSub>"


def _omml_sup(base: str, sup: str) -> str:
    return f"<m:sSup><m:e>{base}</m:e><m:sup>{sup}</m:sup></m:sSup>"


def _omml_subsup(base: str, sub: str, sup: str) -> str:
    return f"<m:sSubSup><m:e>{base}</m:e><m:sub>{sub}</m:sub><m:sup>{sup}</m:sup></m:sSubSup>"


def _omml_frac(num: str, den: str) -> str:
    return f"<m:f><m:num>{num}</m:num><m:den>{den}</m:den></m:f>"


def _omml_nary(sub: str, sup: str, body: str, op: str = "\u2211") -> str:
    return (
        f"<m:nary><m:naryPr><m:chr m:val=\"{op}\"/><m:limLoc m:val=\"undOvr\"/></m:naryPr>"
        f"<m:sub>{sub}</m:sub><m:sup>{sup}</m:sup><m:e>{body}</m:e></m:nary>"
    )


def _omml_acc(base: str, chr_val: str = "\u0302") -> str:
    return f"<m:acc><m:accPr><m:chr m:val=\"{chr_val}\"/></m:accPr><m:e>{base}</m:e></m:acc>"


def _omml_delim(body: str, beg: str = "(", end: str = ")") -> str:
    return (
        f"<m:d><m:dPr><m:begChr m:val=\"{_xml_escape(beg)}\"/>"
        f"<m:endChr m:val=\"{_xml_escape(end)}\"/></m:dPr><m:e>{body}</m:e></m:d>"
    )


def _add_numbered_equation(doc: Document, omath_inner: str, eq_num: str) -> None:
    tbl = doc.add_table(rows=1, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    tblPr = tbl._tbl.tblPr
    tblPr.append(parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:left w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:bottom w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:right w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:insideH w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:insideV w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        "</w:tblBorders>"
    ))
    tblPr.append(parse_xml(
        f'<w:tblCellMar {nsdecls("w")}>'
        '<w:top w:w="50" w:type="dxa"/><w:left w:w="0" w:type="dxa"/>'
        '<w:bottom w:w="50" w:type="dxa"/><w:right w:w="0" w:type="dxa"/>'
        "</w:tblCellMar>"
    ))
    _set_table_fixed_width(tbl, [13.8, 1.7])
    set_row_cant_split(tbl.rows[0])
    for idx_c in (0, 1):
        tbl.rows[0].cells[idx_c].vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    p_eq = tbl.rows[0].cells[0].paragraphs[0]
    p_eq.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_eq.paragraph_format.first_line_indent = Cm(0)
    p_eq.paragraph_format.space_before = Pt(2)
    p_eq.paragraph_format.space_after = Pt(2)
    omath_para = parse_xml(
        '<m:oMathPara xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math" '
        'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<m:oMath>{omath_inner}</m:oMath></m:oMathPara>"
    )
    p_eq._p.append(omath_para)

    p_num = tbl.rows[0].cells[1].paragraphs[0]
    p_num.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p_num.paragraph_format.first_line_indent = Cm(0)
    p_num.paragraph_format.space_before = Pt(2)
    p_num.paragraph_format.space_after = Pt(2)
    r_num = p_num.add_run(eq_num)
    set_run_font(r_num, size_pt=SIZE_CAPTION, bold=False, italic=False, color_rgb=CAPTION_RGB)


def _add_trong_do_block(doc: Document, items: list[str]) -> None:
    p_intro = doc.add_paragraph(style="Normal")
    p_intro.paragraph_format.first_line_indent = Cm(1.0)
    p_intro.paragraph_format.space_before = Pt(2)
    p_intro.paragraph_format.space_after = Pt(2)
    r_intro = p_intro.add_run("Trong đó:")
    set_run_font(r_intro, size_pt=SIZE_BODY, bold=False, italic=False, color_rgb=BLACK_RGB)
    for item in items:
        add_bullet_para(doc, None, item, level=0)


def _add_theory_equations(doc: Document) -> None:
    """Chèn 3 công thức toán học OMML chuẩn Word kèm giải thích 'Trong đó:' tại Mục 1.2.4."""
    # (1.1) Logistic Regression Sigmoid
    sig_expr = (
        _omml_r("P")
        + _omml_delim(_omml_r("y = 1 | x", upright=False))
        + _omml_r(" = ", upright=True)
        + _omml_frac(
            _omml_r("1", upright=True),
            _omml_r("1 + ", upright=True)
            + _omml_sup(
                _omml_r("e"),
                _omml_r("\u2212", upright=True)
                + _omml_delim(_omml_sup(_omml_r("w"), _omml_r("T")) + _omml_r("x") + _omml_r(" + ", upright=True) + _omml_r("b")),
            ),
        )
    )
    _add_numbered_equation(doc, sig_expr, "(1.1)")

    # (1.2) Gradient Boosting Objective (XGBoost / LightGBM)
    y_hat_sub_sup = _omml_subsup(
        _omml_acc(_omml_r("y")),
        _omml_r("i"),
        _omml_delim(_omml_r("t") + _omml_r("\u22121", upright=True)),
    )
    obj_expr = (
        _omml_sup(_omml_r("Obj", upright=True), _omml_delim(_omml_r("t")))
        + _omml_r(" = ", upright=True)
        + _omml_nary(
            _omml_r("i") + _omml_r("=1", upright=True),
            _omml_r("N"),
            _omml_r("L")
            + _omml_delim(
                _omml_sub(_omml_r("y"), _omml_r("i"))
                + _omml_r(", ", upright=True)
                + y_hat_sub_sup
                + _omml_r(" + ", upright=True)
                + _omml_sub(_omml_r("f"), _omml_r("t"))
                + _omml_delim(_omml_sub(_omml_r("x"), _omml_r("i")))
            ),
        )
        + _omml_r(" + \u03a9", upright=True)
        + _omml_delim(_omml_sub(_omml_r("f"), _omml_r("t")))
    )
    _add_numbered_equation(doc, obj_expr, "(1.2)")

    # (1.3) F1-Score
    f1_expr = (
        _omml_sub(_omml_r("F"), _omml_r("1", upright=True))
        + _omml_r(" = ", upright=True)
        + _omml_frac(
            _omml_r("2 \u00b7 ", upright=True) + _omml_r("Precision", upright=True) + _omml_r(" \u00b7 ", upright=True) + _omml_r("Recall", upright=True),
            _omml_r("Precision", upright=True) + _omml_r(" + ", upright=True) + _omml_r("Recall", upright=True),
        )
    )
    _add_numbered_equation(doc, f1_expr, "(1.3)")

    _add_trong_do_block(doc, [
        "x_i, y_i: vector 12 đặc trưng đầu vào và nhãn lớp nhị phân thực tế (0: Benign, 1: Malicious) của luồng mạng thứ i (i = 1, ..., N).",
        "w, b: vector trọng số và hệ số chệch (bias) của mô hình phân loại tuyến tính Logistic Regression.",
        "Obj^(t): hàm mục tiêu của mô hình tăng cường cây quyết định (XGBoost / LightGBM) tại vòng lặp thứ t.",
        "y_hat_i^(t-1): giá trị dự đoán tích lũy của mẫu thứ i sau (t - 1) cây quyết định trước đó.",
        "f_t(x_i): đầu ra của cây quyết định thứ t được cộng thêm tại bước t.",
        "L(·), Ω(f_t): hàm mất mát nhị phân (binary log-loss) và thành phần điều chuẩn kiểm soát độ phức tạp cây f_t để hạn chế quá khớp.",
        "Precision, Recall, F_1: độ chính xác dương tính, độ phủ phát hiện và trung bình điều hòa F1-Score dùng để đánh giá phân loại mất cân bằng lớp.",
    ])


# ---------------------------------------------------------------------------
# Builder Chính (Hỗ trợ 2-Pass Word COM + PyMuPDF Page Convergence)
# ---------------------------------------------------------------------------

def build_complete_word_report(page_map: dict[str, str] | None = None) -> None:
    pm = page_map or {}
    doc = Document()
    setup_styles_and_settings(doc)

    # =========================================================================
    # SECTION 1: TRANG BÌA (KHUNG VIỀN ĐÔI ĐEN CHUẨN ĐHBK - ĐHĐN / PBL6)
    # =========================================================================
    sec1 = doc.sections[0]
    configure_section_geometry(sec1, top=2.0, bottom=2.0, left=3.0, right=2.0)
    set_cover_page_borders(sec1)
    sec1.header.is_linked_to_previous = False
    sec1.footer.is_linked_to_previous = False

    def _cpara(text: str = "", size: float = 13.0, bold: bool = False, italic: bool = False,
               color: RGBColor = BLACK_RGB, sb: float = 0, sa: float = 2, ls: float = 1.15) -> Any:
        p = doc.add_paragraph(style="Normal")
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = Pt(sb)
        p.paragraph_format.space_after = Pt(sa)
        p.paragraph_format.line_spacing = ls
        if text:
            r = p.add_run(text)
            set_run_font(r, size_pt=size, bold=bold, italic=italic, color_rgb=color)
        return p

    _cpara("ĐẠI HỌC ĐÀ NẴNG", size=13.0, bold=True, sb=4, sa=2)
    _cpara("TRƯỜNG ĐẠI HỌC BÁCH KHOA", size=13.5, bold=True, sb=0, sa=2)
    _cpara("KHOA CÔNG NGHỆ THÔNG TIN", size=15.0, bold=True, sb=0, sa=4)
    _cpara("Tel. (+84.0236) 3736949, Fax. (84-511) 3842771", size=11.0, bold=False, sb=0, sa=2)
    _cpara("Website: http://dut.udn.vn/khoacntt, E-mail: cntt@dut.udn.vn", size=11.0, bold=False, sb=0, sa=14)

    logo_path = os.path.join(ASSETS_DIR, "dut_it_faculty_logo.jpeg")
    if os.path.exists(logo_path):
        p_logo = _cpara(sb=4, sa=14, ls=1.0)
        p_logo.add_run().add_picture(logo_path, width=Cm(3.2))

    _cpara("BÁO CÁO ĐỒ ÁN CUỐI KỲ", size=20.0, bold=True, color=NAVY_RGB, sb=4, sa=4)
    _cpara("HỌC PHẦN: KIỂM THỬ XÂM NHẬP (PENETRATION TESTING)", size=14.5, bold=True, color=BLACK_RGB, sb=0, sa=16)
    _cpara("ĐỀ TÀI (NHÓM 4):", size=13.0, bold=True, sb=0, sa=6)
    _cpara(
        "PHÁT HIỆN VÀ PHÂN LOẠI HÀNH VI MÃ ĐỘC BOTNET\n"
        "TRÊN THIẾT BỊ IoT SỬ DỤNG MACHINE LEARNING",
        size=15.5, bold=True, color=NAVY_RGB, sb=0, sa=6, ls=1.22,
    )
    _cpara(
        "(Nghiên cứu trên Đủ 23 Kịch bản Bộ dữ liệu Stratosphere IoT-23 — Mirai, Hajime, Okiru, Torii, Muhstik, Hakai\n"
        "và Hệ thống Giả lập Phòng vệ AI NIDS/IPS 3 Bên Thời gian thực)",
        size=12.0, italic=True, color=SUBTITLE_RGB, sb=0, sa=22, ls=1.18,
    )

    sv_table = doc.add_table(rows=3, cols=3)
    sv_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_table_borders(sv_table, color_hex="000000", sz="6")
    _set_table_fixed_width(sv_table, [6.5, 4.0, 3.0])
    cover_rows = [
        ["Họ tên sinh viên", "Mã sinh viên", "Lớp"],
        ["Nguyễn Công Minh", "102230306", "23T_DT3"],
        ["Ngô Văn Công", "102230284", "23T_DT3"],
    ]
    for r_i, r_vals in enumerate(cover_rows):
        set_row_cant_split(sv_table.rows[r_i])
        for c_i, val in enumerate(r_vals):
            cell = sv_table.rows[r_i].cells[c_i]
            if r_i == 0:
                set_cell_shading(cell, "EAF0F6")
            set_cell_margins(cell, top=80, bottom=80, left=80, right=80)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(1)
            p.paragraph_format.line_spacing = 1.15
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if (r_i == 0 or c_i in (1, 2)) else WD_ALIGN_PARAGRAPH.LEFT
            r = p.add_run(val)
            set_run_font(r, size_pt=11.5, bold=(r_i == 0), italic=False, color_rgb=BLACK_RGB)

    _cpara("GVHD :  TS. Nguyễn Năng Hùng Vân", size=14.0, bold=True, sb=24, sa=40)
    _cpara("Đà Nẵng, 12/2026", size=14.0, italic=True, sb=18, sa=2)

    # =========================================================================
    # SECTION 2: PHẦN TIỀN ĐỀ (LA MÃ i, ii, iii... — CÙNG CẤU TRÚC PBL6)
    # =========================================================================
    sec2 = doc.add_section(WD_SECTION.NEW_PAGE)
    configure_section_geometry(sec2, top=2.5, bottom=2.5, left=3.5, right=2.0)
    clear_page_borders(sec2)
    set_page_numbering(sec2, fmt="lowerRoman", start=1)
    sec2.header.is_linked_to_previous = False
    sec2.footer.is_linked_to_previous = False
    p_ft2 = sec2.footer.paragraphs[0]
    p_ft2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_ft2.paragraph_format.first_line_indent = Cm(0)
    add_field(p_ft2, "PAGE", font_size=SIZE_HEADER_FOOTER, italic=True, color_rgb=BLACK_RGB)

    # 1. LỜI CẢM ƠN VÀ LỜI CAM ĐOAN
    _add_front_matter_title(doc, "LỜI CẢM ƠN VÀ LỜI CAM ĐOAN", page_break=False)
    for txt in [
        (
            "Nhóm nghiên cứu (Nhóm 4) xin bày tỏ lòng biết ơn chân thành tới Giảng viên hướng dẫn TS. Nguyễn Năng Hùng Vân "
            "cùng quý Thầy, Cô Khoa Công nghệ Thông tin, Trường Đại học Bách khoa — Đại học Đà Nẵng đã tận tình giảng dạy, "
            "định hướng nghiên cứu và góp ý chuyên sâu giúp nhóm hoàn thiện Đồ án cuối kỳ học phần Kiểm thử Xâm nhập."
        ),
        (
            "Nhóm cũng xin cảm ơn Stratosphere Laboratory (Czech Technical University in Prague) đã công bố bộ dữ liệu "
            "Stratosphere IoT-23 cùng cộng đồng phần mềm mã nguồn mở (LightGBM, XGBoost, Scikit-learn, SHAP, Zeek) đã cung cấp "
            "nền tảng chuẩn mực để nhóm thực hiện các kiểm định định lượng."
        ),
        (
            "Nhóm xin cam đoan toàn bộ quy trình tái lập, lấy mẫu 23 kịch bản và tiền xử lý dữ liệu (build_23scenarios_dataset.py, "
            "train_pipeline.py), mã nguồn kiểm thử và đánh giá (evaluate_shap.py, evaluate_multiclass.py, evaluate_ablation.py, "
            "evaluate_ood.py, evaluate_23s_full.py), hệ thống diễn tập 3 bên (live_demo/) và mọi số liệu thực nghiệm trong báo cáo này đều do hai thành viên "
            "Nguyễn Công Minh và Ngô Văn Công trực tiếp thiết kế, thực thi và kiểm chứng độc lập."
        ),
    ]:
        add_body_para(doc, txt, indent=True)

    p_sign = doc.add_paragraph(style="Normal")
    p_sign.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p_sign.paragraph_format.first_line_indent = Cm(0)
    p_sign.paragraph_format.space_before = Pt(18)
    r_sign = p_sign.add_run("Đà Nẵng, tháng 12 năm 2026\nNhóm sinh viên thực hiện: Nguyễn Công Minh & Ngô Văn Công")
    set_run_font(r_sign, size_pt=SIZE_BODY, bold=False, italic=True, color_rgb=BLACK_RGB)

    # 2. MỤC LỤC (TOC 1-2 ONLY)
    _add_front_matter_title(doc, "MỤC LỤC", page_break=True)
    insert_toc_field(doc)

    # 3. DANH MỤC HÌNH ẢNH (2-pass số trang thật)
    _add_front_matter_title(doc, "DANH MỤC HÌNH ẢNH", page_break=True)
    fig_list = [
        ("Hình 1.1", "Kiến trúc tổng thể hệ thống phòng vệ AI NIDS và mô hình giả lập 3 bên"),
        ("Hình 1.2", "Quy trình 6 bước xây dựng dữ liệu 23 kịch bản, Data Hygiene, huấn luyện và kiểm định mô hình ML"),
        ("Hình 2.1", "Phân bố nhãn lớp Benign (4,66%) và Malicious (95,34%) trên 3.178.692 luồng sạch 23 kịch bản IoT-23"),
        ("Hình 2.2", "Phân bố trạng thái kết nối Zeek (conn_state) theo nhãn Benign và Malicious"),
        ("Hình 2.3", "Phân bố giao thức tầng giao vận (TCP, UDP, ICMP) theo nhãn lưu lượng"),
        ("Hình 2.4", "Top 10 cổng đích bị Botnet tấn công nhiều nhất trong Stratosphere IoT-23"),
        ("Hình 2.5", "Phân bố thời lượng phiên kết nối (duration) thang log10 giữa Benign và Malicious"),
        ("Hình 2.6", "So sánh tải trọng truyền tải (orig_bytes và resp_bytes) giữa Benign và Malicious"),
        ("Hình 2.7", "Phân bố số lượng gói tin gửi từ nguồn (orig_pkts) minh họa quét cổng SYN 1 gói"),
        ("Hình 2.8", "Tỷ lệ phân bố các kịch bản và họ mã độc Botnet IoT trong dữ liệu 23 kịch bản"),
        ("Hình 2.9", "Ma trận tương quan Pearson và điểm Mutual Information trên 100.000 mẫu Train phân tầng"),
        ("Hình 2.10", "Bản đồ nhiệt tỷ lệ độc hại (%) theo cổng đích x conn_state trên Test Set 23s (Benign S0 = 84,21%)"),
        ("Hình 2.11", "Hồ sơ đặc trưng lưu lượng (median thang symlog) của 7 lớp hành vi trên toàn bộ 2,54M Train"),
        ("Hình 2.12", "Tỷ lệ giá trị khuyết thiếu ('-') trong Zeek Conn-Log trên 2,54M luồng Train"),
        ("Hình 2.13", "Ma trận kịch bản (scenario_tag) x nhãn chi tiết (detailed-label) trên toàn bộ 3.178.692 bản ghi sạch 23s"),
        ("Hình 2.14", "Đường cong đánh đổi ngưỡng quyết định (0,01–0,95) trên 100.000 mẫu validation split lấy từ train (in-sample với deployed bundle)"),
        ("Hình 2.15", "Đối sánh F1-Score và thời gian huấn luyện 5 mô hình ML (benchmark_results.csv — 23s)"),
        ("Hình 2.16", "Đối sánh thời gian huấn luyện và thời gian suy luận Clean Test Set 23s (635.736 dòng) của 5 mô hình ML"),
        ("Hình 2.17", "Ma trận nhầm lẫn của LightGBM Canonical trên 635.736 luồng kiểm thử độc lập 23 kịch bản"),
        ("Hình 2.18", "Đường cong ROC-AUC và PR-AUC của 5 mô hình trên toàn bộ 635.736 luồng Clean Test 23s"),
        ("Hình 2.19", "Xếp hạng mức độ đóng góp 12 đặc trưng theo Split Count thực tế trong LightGBM"),
        ("Hình 2.20", "Giải thích mức độ ảnh hưởng đặc trưng với Native TreeSHAP trên 10.000 mẫu Test phân tầng"),
        ("Hình 2.21", "Phân tích bất đối xứng lưu lượng gói tin gửi (orig_pkts) và nhận (resp_pkts)"),
        ("Hình 2.22", "Tỷ lệ phát hiện (Recall / TNR) của mô hình nhị phân theo từng họ mã độc (7 lớp hành vi)"),
        ("Hình 2.23", "Ma trận nhầm lẫn chuẩn hóa của mô hình Multiclass LightGBM 7 lớp hành vi"),
        ("Hình 2.24", "Đối sánh True Retrain Ablation Study (F1-Score & PR-AUC) trên 635.736 luồng Clean Test 23s"),
        ("Hình 2.25", "Ma trận 5-Scenario Leave-One-Scenario-Out (LOSO) với Fixed Benign Hold-out Pool"),
        ("Hình 2.26", "Đối sánh ROC-AUC và PR-AUC trên 6.495 luồng Torii thô (Deployed Overlap vs Strict OOD)"),
        ("Hình 3.1", "Ảnh chụp thực tế giao diện Quản trị viên Admin SOC Dashboard (Cổng 5000)"),
        ("Hình 3.2", "Ảnh chụp thực tế giao diện Thiết bị IoT Nạn nhân Victim Portal (Cổng 8088)"),
        ("Hình 3.3", "Ảnh chụp thực tế giao diện Kẻ tấn công Red Team Botnet Console (Cổng 9090)"),
        ("Hình 3.4", "Đối sánh 3 lớp phòng thủ (ML Trực tiếp vs ML + IP-Blacklist vs Hybrid-L2) qua 3 lượt reset sạch trên Demo 3 bên"),
        ("Hình 3.5", "Lưu đồ xử lý luồng mạng thời gian thực 4 bước trong AI NIDS Guardian và cơ chế đóng an toàn Fail-Closed"),
    ]
    fig_rows = [[sym, title, pm.get(sym, "...")] for sym, title in fig_list]
    add_styled_table(
        doc,
        ["Ký hiệu", "Tên hình ảnh / biểu đồ", "Trang"],
        fig_rows,
        col_widths=[2.3, 11.4, 1.8],
        center_cols={0, 2},
        font_size_pt=SIZE_TABLE,
    )

    # 4. DANH MỤC BẢNG BIỂU (2-pass số trang thật)
    _add_front_matter_title(doc, "DANH MỤC BẢNG BIỂU", page_break=True)
    tbl_list = [
        ("Bảng 1.1", "Đối sánh đặc điểm kỹ thuật và dấu hiệu mạng của 3 họ Botnet: Mirai, Hajime, Torii"),
        ("Bảng 2.1", "Mô tả 23 trường dữ liệu nguyên bản trong Zeek Conn-Log (Stratosphere IoT-23)"),
        ("Bảng 2.2", "Thống kê phân bố nhãn 23 kịch bản sau Streaming Sampling, Data Hygiene và Stratified 80/20 (3.178.692 dòng sạch)"),
        ("Bảng 2.3", "Kết quả đối sánh định lượng 5 thuật toán Machine Learning trên Clean Test Set 23s (635.736 dòng)"),
        ("Bảng 2.4", "Báo cáo phân loại chi tiết của LightGBM điều chuẩn trên 635.736 luồng Clean Test 23s"),
        ("Bảng 2.5", "Bảng xếp hạng ROC-AUC và PR-AUC thực nghiệm của 5 mô hình trên Clean Test Set 23s (635.736 dòng)"),
        ("Bảng 2.6", "Đối sánh mức độ đóng góp 12 đặc trưng theo Split Count và Native TreeSHAP (10.000 mẫu Test 23s)"),
        ("Bảng 2.7", "Tỷ lệ phát hiện (Recall / TNR) của mô hình nhị phân theo từng họ mã độc và kịch bản (7 lớp)"),
        ("Bảng 2.8", "Kết quả đánh giá mô hình Multiclass LightGBM phân loại 7 lớp hành vi"),
        ("Bảng 2.9", "Kết quả phân tích độ nhạy đặc trưng bằng True Retrain Ablation trên 635.736 luồng Clean Test 23s"),
        ("Bảng 2.10", "Xếp hạng mức độ quan trọng đặc trưng theo Permutation Importance phân tầng (50.000 mẫu Test 23s)"),
        ("Bảng 2.11", "Kết quả kiểm thử ngoài miền (5-Scenario LOSO & Torii Raw OOD) với Fixed Benign Pool"),
        ("Bảng 2.12", "Thực nghiệm đối chứng xử lý mất cân bằng lớp 20,5:1 trên Clean Test (635.736 dòng) và Live Demo 32 luồng"),
        ("Bảng 3.1", "Cấu hình cổng dịch vụ và vai trò của 3 phân hệ trong hệ thống giả lập"),
        ("Bảng 3.2", "Kết quả kiểm thử thực chiến 5 kịch bản lưu lượng (ML Trực tiếp vs ML + IP-Blacklist vs Hybrid-L2)"),
    ]
    tbl_rows = [[sym, title, pm.get(sym, "...")] for sym, title in tbl_list]
    add_styled_table(
        doc,
        ["Ký hiệu", "Tên bảng số liệu", "Trang"],
        tbl_rows,
        col_widths=[2.3, 11.4, 1.8],
        center_cols={0, 2},
        font_size_pt=SIZE_TABLE,
    )

    # 5. DANH MỤC CÁC TỪ VIẾT TẮT
    _add_front_matter_title(doc, "DANH MỤC CÁC TỪ VIẾT TẮT", page_break=True)
    abbrev_rows = [
        ("AI", "Artificial Intelligence", "Trí tuệ nhân tạo"),
        ("API", "Application Programming Interface", "Giao diện lập trình ứng dụng"),
        ("AUC", "Area Under the Curve", "Diện tích dưới đường cong đánh giá"),
        ("C&C / C2", "Command and Control", "Máy chủ ra lệnh và điều khiển mã độc"),
        ("CART", "Classification and Regression Trees", "Thuật toán cây quyết định phân loại và hồi quy"),
        ("CPU", "Central Processing Unit", "Bộ xử lý trung tâm"),
        ("CSV", "Comma-Separated Values", "Tập tin văn bản phân cách bằng dấu phẩy"),
        ("CTU", "Czech Technical University", "Đại học Kỹ thuật Séc (Đơn vị phát hành IoT-23)"),
        ("DDoS", "Distributed Denial of Service", "Tấn công từ chối dịch vụ phân tán"),
        ("DHT", "Distributed Hash Table", "Bảng băm phân tán (giao thức P2P của Hajime)"),
        ("EDA", "Exploratory Data Analysis", "Phân tích khám phá dữ liệu"),
        ("EFB", "Exclusive Feature Bundling", "Kỹ thuật bó đặc trưng loại trừ trong LightGBM"),
        ("FNR", "False Negative Rate", "Tỷ lệ bỏ sót mẫu độc hại (Âm tính giả)"),
        ("FPR", "False Positive Rate", "Tỷ lệ cảnh báo giả (Dương tính giả)"),
        ("GOSS", "Gradient-based One-Side Sampling", "Kỹ thuật lấy mẫu đơn phía theo gradient"),
        ("HTTP", "HyperText Transfer Protocol", "Giao thức truyền tải siêu văn bản"),
        ("IDS", "Intrusion Detection System", "Hệ thống phát hiện xâm nhập thụ động"),
        ("IoT", "Internet of Things", "Internet vạn vật"),
        ("IPS", "Intrusion Prevention System", "Hệ thống ngăn chặn xâm nhập chủ động"),
        ("JSON", "JavaScript Object Notation", "Định dạng trao đổi dữ liệu có cấu trúc"),
        ("LAN", "Local Area Network", "Mạng cục bộ"),
        ("LightGBM", "Light Gradient Boosting Machine", "Thuật toán học máy tăng cường độ dốc nhẹ"),
        ("LOSO", "Leave-One-Scenario-Out", "Chiến lược kiểm thử loại bỏ luân phiên từng kịch bản ngoài miền"),
        ("ML", "Machine Learning", "Học máy"),
        ("NIDS", "Network Intrusion Detection System", "Hệ thống phát hiện xâm nhập cấp độ mạng"),
        ("OOD", "Out-of-Distribution", "Kiểm thử ngoài miền phân phối dữ liệu huấn luyện"),
        ("PCAP", "Packet Capture", "Tập tin lưu trữ gói tin mạng thô"),
        ("PR-AUC", "Precision-Recall Area Under Curve", "Diện tích dưới đường cong Precision-Recall"),
        ("RCE", "Remote Code Execution", "Lỗ hổng thực thi mã từ xa"),
        ("ROC", "Receiver Operating Characteristic", "Đường cong đặc trưng hoạt động bộ thu"),
        ("SHAP", "SHapley Additive exPlanations", "Phương pháp giải thích đóng góp đặc trưng dựa trên lý thuyết trò chơi"),
        ("SOC", "Security Operations Center", "Trung tâm giám sát và vận hành an ninh mạng"),
        ("SYN", "Synchronize Sequence Numbers", "Cờ đồng bộ khởi tạo kết nối TCP"),
        ("TCP/UDP", "Transmission Control / User Datagram Protocol", "Giao thức tầng giao vận"),
        ("TNR", "True Negative Rate", "Tỷ lệ nhận diện đúng lưu lượng sạch"),
        ("XGBoost", "eXtreme Gradient Boosting", "Thuật toán tăng cường độ dốc cực đại"),
        ("XSS", "Cross-Site Scripting", "Lỗ hổng chèn mã kịch bản phía máy khách"),
    ]
    add_styled_table(
        doc,
        ["Từ viết tắt", "Thuật ngữ tiếng Anh", "Nghĩa tiếng Việt"],
        abbrev_rows,
        col_widths=[2.6, 5.2, 7.7],
        center_cols={0},
        font_size_pt=SIZE_TABLE,
    )

    # 6. PHÂN CÔNG CÔNG VIỆC
    _add_front_matter_title(doc, "PHÂN CÔNG CÔNG VIỆC", page_break=True)
    assign_rows = [
        ("1", "Khảo sát 16 tài liệu học thuật về an ninh IoT, Botnet (Mirai, Hajime, Torii), Zeek Conn-Log và phương pháp đánh giá PR-AUC/OOD", "Nguyễn Công Minh\nNgô Văn Công"),
        ("2", "Lấy mẫu Streaming Capped Sampling (250k/kịch bản) trên 23/23 tệp IoT-23, Data Hygiene (3.178.692 dòng sạch), chia Stratified 80/20 và chuẩn hóa 12 đặc trưng (nids_encoders.py)", "Ngô Văn Công"),
        ("3", "Huấn luyện và đối sánh 5 thuật toán ML (train_pipeline.py), tối ưu điều chuẩn cổng 8088, đóng gói bundle Nhị phân và Đa lớp 7 hành vi", "Ngô Văn Công"),
        ("4", "Thực hiện EDA chuyên sâu toàn tập (generate_eda_figures.py, generate_advanced_eda.py) và giải mã Native TreeSHAP (evaluate_shap.py)", "Nguyễn Công Minh"),
        ("5", "Kiểm định ROC/PR-AUC toàn tập, True Retrain Ablation, Permutation Importance và 5-Scenario LOSO OOD (evaluate_ablation.py, evaluate_ood.py)", "Ngô Văn Công\nNguyễn Công Minh"),
        ("6", "Xây dựng phân hệ Blue Team Trạm gác AI NIDS / SOC Dashboard (:5000) tích hợp Hybrid-L2, bảo mật X-SOC-Token & cầu nối Zeek log", "Ngô Văn Công"),
        ("7", "Xây dựng phân hệ Red Team Botnet Console (:9090) với 5 kịch bản kiểm thử và Thiết bị IoT Nạn nhân (:8088/:2323) Fail-Closed", "Nguyễn Công Minh"),
        ("8", "Chạy kiểm thử tự động PyTest (55/55: 29 full-suite + 7 tách Blue/Red + 8 test_minh_features + 8 test_real_packet_lab + 3 test_roadmap_experiments), diễn tập đo lường thực chiến 3 vòng reset sạch (run_demo_and_capture.py) và hoàn thiện báo cáo/slide", "Nguyễn Công Minh\nNgô Văn Công"),
    ]
    add_styled_table(
        doc,
        ["TT", "Nội dung công việc thực hiện", "Sinh viên phụ trách"],
        assign_rows,
        col_widths=[1.1, 9.7, 4.7],
        center_cols={0},
        font_size_pt=SIZE_TABLE,
    )

    # =========================================================================
    # SECTION 3: NỘI DUNG CHÍNH (SỐ TRANG Ả RẬP BẮT ĐẦU TỪ 1)
    # =========================================================================
    sec3 = doc.add_section(WD_SECTION.NEW_PAGE)
    configure_section_geometry(sec3, top=2.5, bottom=2.5, left=3.5, right=2.0)
    clear_page_borders(sec3)
    set_page_numbering(sec3, fmt="decimal", start=1)
    sec3.header.is_linked_to_previous = False
    sec3.footer.is_linked_to_previous = False

    p_hd3 = sec3.header.paragraphs[0]
    p_hd3.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p_hd3.paragraph_format.first_line_indent = Cm(0)
    p_hd3.paragraph_format.space_before = Pt(0)
    p_hd3.paragraph_format.space_after = Pt(2)
    set_paragraph_bottom_border(p_hd3, color_hex="CCCCCC", sz="4")
    r_hd3 = p_hd3.add_run("Báo cáo Đồ án Cuối kỳ Học phần Kiểm thử Xâm nhập  |  Phát hiện & Phân loại Botnet IoT (Nhóm 4)")
    set_run_font(r_hd3, size_pt=SIZE_HEADER_FOOTER, bold=False, italic=True, color_rgb=HEADER_GRAY_RGB)

    p_ft3 = sec3.footer.paragraphs[0]
    p_ft3.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_ft3.paragraph_format.first_line_indent = Cm(0)
    p_ft3.paragraph_format.space_before = Pt(0)
    p_ft3.paragraph_format.space_after = Pt(0)
    add_field(p_ft3, "PAGE", font_size=SIZE_HEADER_FOOTER, italic=False, color_rgb=BLACK_RGB)

    # =========================================================================
    # MỞ ĐẦU (5 MỤC)
    # =========================================================================
    add_heading_custom(doc, "MỞ ĐẦU", level=1, page_break_before=False)

    add_heading_custom(doc, "1. Tính cấp thiết và lý do chọn đề tài", level=2)
    add_body_para(
        doc,
        "Sự bùng nổ của hệ sinh thái Internet vạn vật (IoT) đã đưa hàng tỷ thiết bị như camera giám sát IP, "
        "bộ định tuyến gia đình, cảm biến công nghiệp và khóa cửa thông minh kết nối trực tiếp vào mạng toàn cầu. "
        "Tuy nhiên, do bị giới hạn chặt chẽ về chi phí phần cứng, bộ nhớ RAM và năng lượng, phần lớn thiết bị IoT "
        "thương mại thiếu các cơ chế bảo vệ cơ bản: sử dụng mật khẩu mặc định cứng (hard-coded credentials), "
        "mở dịch vụ quản trị từ xa không mã hóa (Telnet cổng 23/2323, SSH cổng 22, ADB cổng 5555) và chậm vá lỗi firmware "
        "như cảnh báo trong chuẩn OWASP Internet of Things (IoT) Top 10 (16)."
    )
    add_body_para(
        doc,
        "Điểm yếu này đã biến thiết bị IoT thành mục tiêu lây nhiễm hàng đầu của các mạng máy tính ma (Botnet) "
        "như Mirai theo nghiên cứu của M. Antonakakis và cộng sự (2) (gây bão DDoS vượt mức 1,2 Tbps), Hajime theo phân tích "
        "của S. Edwards và I. Profetis (5) (mạng ngang hàng P2P không máy chủ điều khiển cố định) và Torii theo báo cáo "
        "của J. Kroustek và cộng sự (6) (backdoor đa kiến trúc có cơ chế ẩn mình bền vững). Các hệ thống phát hiện xâm nhập "
        "dựa trên chữ ký tĩnh (Signature-based IDS) dễ dàng bị qua mặt khi mã độc thay đổi payload hoặc dùng kết nối mã hóa. "
        "Ngược lại, hành vi giao tiếp mạng ở tầng giao vận và phiên kết nối (quét cổng SYN tốc độ cao, vét cạn mật khẩu, "
        "kết nối C&C định kỳ, bão gói tin DDoS) luôn để lại dấu ấn đặc trưng trong nhật ký luồng mạng (Zeek Conn-Log). "
        "Vì vậy, đề tài \"Phát hiện và phân loại hành vi mã độc Botnet trên thiết bị IoT sử dụng Machine Learning\" mang ý nghĩa "
        "cấp thiết cả về nghiên cứu học thuật lẫn thực hành kiểm thử xâm nhập."
    )

    add_heading_custom(doc, "2. Mục tiêu của đề tài", level=2)
    add_bullet_para(doc, "Phân tích lý thuyết và hành vi mã độc: ", "Làm rõ kiến trúc mạng IoT, bề mặt tấn công phổ biến và giải phẫu vòng đời hoạt động trên nhật ký Zeek Conn-Log của 3 họ Botnet tiêu biểu: Mirai (2), Hajime (5) và Torii (6).")
    add_bullet_para(doc, "Xử lý toàn diện 23 kịch bản dữ liệu lớn chống rò rỉ: ", "Khai thác toàn bộ 23/23 kịch bản Stratosphere IoT-23 (1) (khoảng 325,31 triệu luồng thô từ gói 8,94 GB) bằng kỹ thuật Streaming Capped Sampling (250.000 dòng/kịch bản) kết hợp Data Hygiene lọc sạch 274.073 dòng nhiễu chéo nhãn (còn 3.178.692 luồng sạch), chia phân tầng Stratified 80/20 (2.542.956 dòng Train / 635.736 dòng Clean Test độc lập) và loại bỏ hoàn toàn định danh tĩnh.")
    add_bullet_para(doc, "Đối sánh đa thuật toán và kiểm chứng nâng cao: ", "Thực nghiệm khách quan 5 thuật toán (Logistic Regression, Decision Tree, Random Forest, XGBoost, LightGBM điều chuẩn), phân tích mất cân bằng 20,5:1, phân loại đa lớp (7 lớp hành vi), giải thích bằng Native TreeSHAP, True Retrain Ablation, Permutation Importance và kiểm thử ngoài miền 5 kịch bản LOSO (Hakai, Muhstik, Mirai-Var, Torii, Okiru) bằng PR-AUC.")
    add_bullet_para(doc, "Xây dựng hệ thống thực nghiệm 3 bên: ", "Triển khai mô hình giả lập Tấn công - Phòng thủ 3 phân hệ (Red Team Botnet Console cổng 9090, AI NIDS Admin SOC Dashboard cổng 5000 tích hợp Hybrid-L2 & Multiclass, Victim IoT Smart Camera cổng 8088 & Telnet 2323) hỗ trợ diễn tập trực tiếp trên 1 hoặc 2 máy tính qua mạng LAN/Wi-Fi.")

    add_heading_custom(doc, "3. Phạm vi và đối tượng nghiên cứu", level=2)
    add_bullet_para(doc, "Đối tượng nghiên cứu: ", "Siêu dữ liệu luồng mạng (Network Flow Metadata) trích xuất theo chuẩn Zeek conn.log (7) từ bộ dữ liệu quốc tế Stratosphere IoT-23 của S. Garcia và cộng sự (1) cùng lưu lượng mô phỏng các pha Botnet Kill-Chain.")
    add_bullet_para(doc, "Phạm vi nghiên cứu: ", "Tập trung vào bài toán phát hiện và phân loại xâm nhập tại cổng mạng biên (IoT Gateway NIDS/IPS) đối với 4 nhóm hành vi chính: Horizontal Port Scan, Telnet/SSH Credential Brute-Force, C&C Beaconing và DDoS SYN/UDP Flood. Hệ thống thực nghiệm Chương 3 được thiết kế dưới dạng Simulation Testbed trong môi trường phòng Lab, kèm cầu nối live_demo/live_pcap_bridge.py hỗ trợ đọc luồng Zeek conn.log thời gian thực.")

    add_heading_custom(doc, "4. Nội dung thực hiện của đề tài", level=2)
    add_body_para(
        doc,
        "Nhóm thực hiện tuần tự 4 khối công việc chính: (1) Hệ thống hóa cơ sở lý thuyết về an ninh IoT, Zeek Conn-Log "
        "và 5 thuật toán học máy; (2) Thiết kế pipeline lấy mẫu đủ 23 kịch bản (scripts/build_23scenarios_dataset.py), Data Hygiene và tiền xử lý 12 đặc trưng chống rò rỉ dữ liệu (train_pipeline.py) "
        "(2.542.956 dòng Train / 635.736 dòng Clean Test từ 325,31 triệu luồng thô), kèm đối chứng trên 690.553 dòng Test thô và 3 Honeypot sạch; "
        "(3) Thực hiện kiểm định chuyên sâu (Native TreeSHAP, Multiclass 7 lớp, True Retrain Ablation, Permutation Importance, 5-Scenario LOSO OOD, và thực nghiệm đối chứng mất cân bằng 20,5:1); "
        "và (4) Đóng gói hai mô hình LightGBM Binary (iot_nids_bundle.joblib) và Multiclass 7 lớp (iot_nids_multiclass_bundle.joblib) "
        "vào hệ thống phòng vệ 3 bên đa luồng thời gian thực kèm phòng tuyến Hybrid-L2."
    )

    add_heading_custom(doc, "5. Bố cục của báo cáo", level=2)
    add_body_para(doc, "Ngoài phần Mở đầu, Kết luận và Tài liệu tham khảo, nội dung chính của báo cáo được tổ chức thành 3 chương:")
    add_bullet_para(doc, "Chương 1 - Cơ sở lý thuyết: ", "Trình bày tổng quan đề tài, đặc thù bề mặt tấn công IoT, giải phẫu 3 họ Botnet (Mirai, Hajime, Torii), kiến trúc Zeek NIDS và nguyên lý 5 thuật toán học máy cùng bộ chỉ số đánh giá.")
    add_bullet_para(doc, "Chương 2 - Đề xuất mô hình và thực nghiệm: ", "Mô tả trọn bộ 23 kịch bản Stratosphere IoT-23, kỹ thuật lấy mẫu Streaming Capped Sampling & Data Hygiene, phân tích mất cân bằng 20,5:1, quy trình tiền xử lý 12 đặc trưng chống rò rỉ dữ liệu, EDA chuyên sâu, đối sánh 5 mô hình trên Clean Test (635.736 dòng), cùng SHAP, Multiclass 7 lớp, True Retrain Ablation, Permutation Importance và 5-Scenario LOSO OOD.")
    add_bullet_para(doc, "Chương 3 - Xây dựng hệ thống phát hiện và phân loại mã độc Botnet IoT: ", "Trình bày môi trường công nghệ, kiến trúc 3 phân hệ bảo mật (ThreadingHTTPServer, X-SOC-Token, chống XSS, Hybrid-L2, Multiclass), các chức năng cho Admin/User/Red Team và kết quả kiểm thử thực chiến 3 lớp (ML Trực tiếp, ML + IP-Blacklist và Hybrid-L2).")

    # =========================================================================
    # CHƯƠNG 1: CƠ SỞ LÝ THUYẾT
    # =========================================================================
    add_heading_custom(doc, "CHƯƠNG 1: CƠ SỞ LÝ THUYẾT", level=1)

    add_heading_custom(doc, "1.1. Giới thiệu về đề tài", level=2)
    add_body_para(
        doc,
        "Trong hoạt động kiểm thử xâm nhập (Penetration Testing) theo đề cương học phần (15) và vận hành an ninh mạng hiện đại, "
        "việc bảo vệ thiết bị IoT gặp trở ngại lớn vì phần lớn thiết bị đầu cuối sử dụng hệ điều hành nhúng rút gọn "
        "(như Embedded Linux, BusyBox) với vài chục MB bộ nhớ RAM, không đủ tài nguyên cài đặt phần mềm phòng chống mã độc "
        "tại đầu cuối (EDR/Antivirus). Do đó, hướng tiếp cận thực tế nhất là đặt Hệ thống Phát hiện và Ngăn chặn Xâm nhập "
        "Mạng tích hợp Học máy (AI NIDS/IPS) tại cổng mạng biên (IoT Gateway / Router) để giám sát toàn bộ lưu lượng ra vào, "
        "tương đồng với các nghiên cứu dùng N-BaIoT của Y. Meidan và cộng sự (9) và Bot-IoT của N. Koroniotis và cộng sự (10)."
    )
    add_body_para(
        doc,
        "Thay vì giải mã từng gói tin thô (Deep Packet Inspection) vốn tốn tài nguyên và mất hiệu lực trước lưu lượng mã hóa, "
        "đề tài tập trung khai thác siêu dữ liệu luồng mạng (Flow Metadata) cấp độ kết nối. Mục tiêu là phân loại chính xác "
        "lưu lượng sạch (Benign) và lưu lượng mã độc Botnet (Malicious) trong thời gian thực, đồng thời hỗ trợ quản trị viên "
        "kích hoạt cơ chế chặn IP tự động (IPS Auto-Block) để cô lập thiết bị bị nhiễm hoặc nguồn quét từ bên ngoài."
    )

    add_figure_with_caption(
        doc,
        "fig1_system_architecture.png",
        "Hình 1.1: Kiến trúc tổng thể hệ thống phòng vệ AI NIDS và mô hình giả lập 3 bên",
        width_inches=6.0,
    )

    add_heading_custom(doc, "1.2. Giới thiệu về các lý thuyết liên quan", level=2)

    add_heading_custom(doc, "1.2.1. Đặc thù kiến trúc mạng IoT và bề mặt tấn công", level=3)
    add_body_para(
        doc,
        "Kiến trúc IoT gồm ba tầng: tầng thiết bị cảm biến (Perception Layer), tầng truyền dẫn và cổng mạng biên (Network/Gateway Layer) "
        "và tầng ứng dụng/đám mây (Application Layer). Qua khảo sát thực tế kiểm thử xâm nhập và tổng quan DDoS trong IoT của C. Kolias và cộng sự (13), "
        "bề mặt tấn công trọng yếu nằm ở các dịch vụ mở mặc định:"
    )
    add_bullet_para(doc, "Dịch vụ Telnet (TCP 23, 2323) và SSH (TCP 22): ", "Hàng loạt camera IP và router gia dụng vẫn giữ tài khoản quản trị mặc định (root:vizxv, admin:admin, root:xc3511) mà không ép buộc người dùng đổi mật khẩu lần đầu.")
    add_bullet_para(doc, "Giao thức quản trị từ xa TR-069 / CWMP (TCP 7547) và HTTP/UPnP (TCP 80, 8080, 37215): ", "Thường tồn tại lỗ hổng tiêm lệnh hệ thống (Command Injection) hoặc vượt qua cơ chế xác thực (Authentication Bypass).")
    add_bullet_para(doc, "Giao diện gỡ lỗi Android Debug Bridge - ADB (TCP 5555): ", "Bị mở công khai trên nhiều đầu thu kỹ thuật số và Smart TV, cho phép kẻ tấn công nạp trực tiếp tập tin nhị phân độc hại.")

    add_heading_custom(doc, "1.2.2. Giải phẫu hành vi 3 họ mã độc Botnet IoT: Mirai, Hajime và Torii", level=3)
    add_body_para(
        doc,
        "Ba họ mã độc Mirai (2), Hajime (5) và Torii (6) trong bộ dữ liệu Stratosphere IoT-23 đại diện cho ba thế hệ kiến trúc Botnet khác biệt rõ nét về phương thức điều khiển và dấu vết lưu lượng:"
    )
    add_bullet_para(
        doc,
        "1. Mirai (2016 — Kiến trúc C&C tập trung): ",
        "Theo phân tích của M. Antonakakis và cộng sự (2), Mirai sử dụng module Scanner thực hiện quét SYN ngang (Horizontal Port Scan) trên dải IPv4 nhắm vào cổng 23 và 2323. "
        "Khi thấy cổng mở, module Brute-Forcer dò 62 cặp mật khẩu mặc định, báo về máy chủ Loader để tải nhị phân tương ứng kiến trúc CPU (ARM, MIPS, x86) và nhận lệnh tấn công DDoS (SYN, UDP, ACK, HTTP Flood) từ máy chủ C&C tập trung."
    )
    add_bullet_para(
        doc,
        "2. Hajime (Cuối 2016 — Kiến trúc ngang hàng P2P): ",
        "Theo báo cáo kỹ thuật của S. Edwards và I. Profetis (5), Hajime loại bỏ máy chủ C&C tập trung bằng mạng ngang hàng sử dụng BitTorrent DHT qua UDP/TCP động. "
        "Hajime quét Telnet 23/2323 và khai thác các cổng 5358, 7547; sau khi lây nhiễm thường khóa các cổng dịch vụ để ngăn mã độc khác (như Mirai) tái chiếm thiết bị."
    )
    add_bullet_para(
        doc,
        "3. Torii (2018 — Backdoor ẩn mình bền vững): ",
        "Theo nghiên cứu của J. Kroustek và cộng sự tại Avast Threat Labs (6), Torii không tập trung vào quét cổng ồ ạt hay DDoS gây chú ý như Mirai/Hajime. Torii thiết lập nhiều cơ chế khởi chạy bền vững "
        "trong hệ thống tệp Linux nhúng, mã hóa liên lạc và duy trì kết nối C&C âm thầm (beaconing / reverse shell) qua các cổng 443, 4444, 6667, 8443 để đánh cắp thông tin và thực thi lệnh từ xa."
    )

    botnet_compare_rows = [
        ("Mirai", "Centralized C&C & Loader", "Quét SYN cổng 23, 2323, 22, 8080; Brute-force 62 cặp mật khẩu", "DDoS quy mô lớn (SYN, UDP, HTTP Flood)", "Hàng loạt luồng S0 (history='S', orig_bytes=0, duration=0s) kèm bão gói tin"),
        ("Hajime", "Peer-to-Peer (BitTorrent DHT)", "Quét cổng 23/2323 và khai thác TR-069 (7547)", "Mở rộng mạng P2P, khóa cổng thiết bị, DDoS", "Luồng quét S0 mật độ cao xen kẽ gói UDP/TCP trao đổi P2P"),
        ("Torii", "Stealthy Multi-tier C&C", "Xâm nhập tài khoản yếu, nạp binary đa kiến trúc", "Gián điệp, đánh cắp dữ liệu, Reverse Shell", "Kết nối C&C lưu lượng nhỏ, kéo dài hoặc chu kỳ tới cổng 4444/6667/8443"),
    ]
    add_styled_table(
        doc,
        ["Họ Botnet", "Kiến trúc điều khiển", "Phương thức lây lan", "Mục tiêu chính", "Dấu vết trên Zeek Conn-Log"],
        botnet_compare_rows,
        caption_text="Bảng 1.1: Đối sánh đặc điểm kỹ thuật và dấu hiệu mạng của 3 họ Botnet: Mirai, Hajime, Torii",
        col_widths=[2.0, 2.9, 3.6, 3.3, 4.2],
        center_cols={0},
    )

    add_heading_custom(doc, "1.2.3. Hệ thống phát hiện xâm nhập mạng (NIDS/IPS) và định dạng Zeek Conn-Log", level=3)
    add_body_para(
        doc,
        "Công cụ giám sát mạng Zeek (trước đây gọi là Bro do V. Paxson phát triển (7)) tổng hợp các gói tin thuộc cùng một phiên giao tiếp 5-tuple "
        "(IP nguồn, cổng nguồn, IP đích, cổng đích, giao thức) thành một bản ghi luồng duy nhất trong tập tin conn.log. "
        "Hai trường đặc biệt giàu ngữ nghĩa bảo mật của Zeek là trạng thái kết nối (conn_state) và chuỗi lịch sử cờ TCP (history): "
        "luồng hợp lệ hoàn chỉnh thường mang conn_state = SF và history = ShADadFf, trong khi luồng quét cổng hoặc SYN flood "
        "không nhận hồi âm mang conn_state = S0, history = S, duration = 0 và resp_bytes = 0."
    )

    add_heading_custom(doc, "1.2.4. Cơ sở lý thuyết 5 thuật toán Machine Learning và hệ thống chỉ số đánh giá", level=3)
    add_body_para(
        doc,
        "Đề tài đối sánh 5 thuật toán học máy có giám sát đại diện cho 3 nhóm phương pháp phân loại dữ liệu bảng:"
    )
    add_bullet_para(doc, "1. Logistic Regression: ", "Mô hình tuyến tính sử dụng hàm Sigmoid (công thức 1.1) trong thư viện Scikit-learn của F. Pedregosa và cộng sự (14) làm đường cơ sở (baseline). Tốc độ nhanh nhưng bị hạn chế trước các ranh giới phi tuyến giữa cổng đích và cờ TCP.")
    add_bullet_para(doc, "2. Decision Tree (CART): ", "Phân tách không gian đặc trưng theo ngưỡng tối ưu hóa độ thuần khiết Gini. Khớp tốt với ranh giới phi tuyến của dữ liệu mạng nhưng một cây đơn dễ bị quá khớp (Overfitting) với dữ liệu nhiễu.")
    add_bullet_para(doc, "3. Random Forest: ", "Kết hợp nhiều cây quyết định độc lập theo cơ chế Bagging (lấy mẫu có hoàn lại và chọn ngẫu nhiên tập con đặc trưng) theo đề xuất của L. Breiman (8), giúp giảm phương sai nhưng chi phí huấn luyện và bộ nhớ cao hơn.")
    add_bullet_para(doc, "4. XGBoost (Histogram Tree): ", "Theo bài báo của T. Chen và C. Guestrin (4), thuật toán xây dựng chuỗi cây Boosting tuần tự tối thiểu hóa hàm mục tiêu đạo hàm bậc hai kèm điều chuẩn L1/L2 (công thức 1.2), dùng phân thùng histogram để tăng tốc trên tập dữ liệu triệu dòng.")
    add_bullet_para(doc, "5. LightGBM (Leaf-wise GBDT): ", "Theo công trình của G. Ke và cộng sự (3), LightGBM phát triển cây theo chiến lược Leaf-wise (chọn nút lá giảm mất mát nhiều nhất) kết hợp GOSS và EFB trên nền tảng phân thùng histogram, tối ưu thời gian huấn luyện và bộ nhớ cho dữ liệu quy mô lớn.")

    _add_theory_equations(doc)

    add_body_para(
        doc,
        "Về hệ thống chỉ số đánh giá: Ngoài Accuracy, Precision, Recall, F1-Score (công thức 1.3) và ROC-AUC, theo phân tích của "
        "T. Saito và M. Rehmsmeier (11), báo cáo đặc biệt sử dụng PR-AUC (Precision-Recall Area Under Curve) và Macro F1-Score trong bài toán "
        "mất cân bằng lớp cực đoan (95,34% Malicious / 4,66% Benign trên 23 kịch bản, tức lệch 20,5:1, hoặc 99,89% Benign / 0,11% Torii ở kiểm thử OOD). "
        "Nguyên nhân là ROC-AUC có thể đạt giá trị rất cao (trên 0,96) ngay cả khi mô hình bỏ sót hoàn toàn lớp thiểu số nếu số lượng mẫu âm tính áp đảo tuyệt đối, "
        "trong khi PR-AUC phản ánh trung thực độ suy giảm ở lớp thiểu số."
    )

    add_figure_with_caption(
        doc,
        "fig1_2_ml_pipeline_steps.png",
        "Hình 1.2: Quy trình 6 bước xây dựng dữ liệu 23 kịch bản, Data Hygiene, huấn luyện và kiểm định mô hình ML",
        width_inches=6.0,
    )

    add_heading_custom(doc, "1.3. Kết chương 1", level=2)
    add_body_para(
        doc,
        "Chương 1 đã trình bày bối cảnh an ninh IoT, phân tích cơ chế vận hành của 3 họ Botnet Mirai, Hajime, Torii trên cấu trúc "
        "nhật ký Zeek Conn-Log, đồng thời hệ thống hóa 5 thuật toán học máy và lý do sử dụng bộ chỉ số bổ sung PR-AUC cho dữ liệu mất cân bằng. "
        "Đây là nền tảng trực tiếp để xây dựng quy trình tiền xử lý và thiết kế thực nghiệm trong Chương 2."
    )

    # =========================================================================
    # CHƯƠNG 2: ĐỀ XUẤT MÔ HÌNH VÀ THỰC NGHIỆM
    # =========================================================================
    add_heading_custom(doc, "CHƯƠNG 2: ĐỀ XUẤT MÔ HÌNH VÀ THỰC NGHIỆM", level=1)

    add_heading_custom(doc, "2.1. Giới thiệu bài toán và bộ dữ liệu chuẩn Stratosphere IoT-23", level=2)
    add_body_para(
        doc,
        "Bài toán cốt lõi là xây dựng bộ phân loại f(x_i) -> y_i thuộc {0: Benign, 1: Malicious} trên các vector đặc trưng luồng mạng "
        "thu thập từ Stratosphere IoT-23 Malware Dataset của S. Garcia và cộng sự (1), đồng thời mở rộng sang bài toán phân loại đa lớp "
        "(7 lớp hành vi: Benign, PortScan, Okiru, DDoS, C&C Generic, Attack/BruteForce, Torii C&C) bên cạnh các bộ dữ liệu tham chiếu như TON_IoT (12). "
        "Nhằm khai thác trọn vẹn toàn bộ 23/23 kịch bản trong gói chuẩn Stratosphere IoT-23 (8,94 GB, khoảng 325,31 triệu luồng thô), "
        "nhóm áp dụng kỹ thuật Streaming Capped Sampling (giới hạn tối đa 250.000 dòng/kịch bản) trích xuất 3.452.765 luồng, "
        "sau đó lọc bỏ 274.073 dòng nhiễu chéo nhãn (Data Hygiene) để thu về tập hợp nhất sạch gồm 3.178.692 bản ghi (data_23s/*.parquet)."
    )

    add_figure_with_caption(
        doc,
        "fig2_class_distribution.png",
        "Hình 2.1: Phân bố nhãn lớp Benign (4,66%) và Malicious (95,34%) trên 3.178.692 luồng sạch 23 kịch bản IoT-23",
        width_inches=5.8,
    )

    iot23_features_rows = [
        ("1", "ts", "Float", "Thời điểm khởi tạo phiên (Unix Timestamp)", "Loại bỏ (tránh học vẹt theo mốc thời gian)"),
        ("2", "uid", "String", "Mã định danh duy nhất của phiên trong Zeek", "Loại bỏ (ID ngẫu nhiên không mang hành vi)"),
        ("3", "id.orig_h", "String", "Địa chỉ IP nguồn", "Loại bỏ khi train (tránh phụ thuộc IP phòng Lab)"),
        ("4", "id.orig_p", "Integer", "Cổng nguồn (Source Port)", "Giữ lại — Đặc trưng số học (Top 2 Split Count: 1.299)"),
        ("5", "id.resp_h", "String", "Địa chỉ IP đích", "Loại bỏ khi train (tránh học vẹt IP đích)"),
        ("6", "id.resp_p", "Integer", "Cổng đích (Destination Port)", "Giữ lại — Đặc trưng số học (Top 1 Split Count: 2.201 & SHAP: 1,3935)"),
        ("7", "proto", "Categorical", "Giao thức tầng giao vận (tcp, udp, icmp)", "Giữ lại — Mã hóa OrdinalEncoder(unknown_value=-1) (Top 3 SHAP: 0,6827)"),
        ("8", "service", "Categorical", "Dịch vụ tầng ứng dụng nhận diện được", "Loại bỏ (>98% giá trị khuyết '-')"),
        ("9", "duration", "Float", "Thời lượng kết nối (giây)", "Giữ lại — Đặc trưng số học (Split Count: 643)"),
        ("10", "orig_bytes", "Integer", "Số byte tải trọng gửi từ nguồn", "Giữ lại — Đặc trưng số học"),
        ("11", "resp_bytes", "Integer", "Số byte tải trọng phản hồi từ đích", "Giữ lại — Đặc trưng số học"),
        ("12", "conn_state", "Categorical", "Trạng thái kết nối Zeek (S0, SF, REJ...)", "Giữ lại — Mã hóa OrdinalEncoder(unknown_value=-1) (Split Count: 416)"),
        ("13", "local_orig", "Boolean", "Cờ nguồn nội bộ", "Loại bỏ (100% giá trị rỗng '-')"),
        ("14", "local_resp", "Boolean", "Cờ đích nội bộ", "Loại bỏ (100% giá trị rỗng '-')"),
        ("15", "missed_bytes", "Integer", "Số byte thất thoát khi bắt gói", "Loại bỏ (phụ thuộc phần cứng capture)"),
        ("16", "history", "Categorical", "Chuỗi lịch sử cờ TCP (S, ShADadFf...)", "Giữ lại — Mã hóa OrdinalEncoder(unknown_value=-1) (SHAP: 0,4063)"),
        ("17", "orig_pkts", "Integer", "Số gói tin gửi từ nguồn", "Giữ lại — Đặc trưng số học"),
        ("18", "orig_ip_bytes", "Integer", "Tổng byte IP (kèm header) từ nguồn", "Giữ lại — Đặc trưng số học (Top 4 SHAP: 0,5416)"),
        ("19", "resp_pkts", "Integer", "Số gói tin phản hồi từ đích", "Giữ lại — Đặc trưng số học"),
        ("20", "resp_ip_bytes", "Integer", "Tổng byte IP phản hồi từ đích", "Giữ lại — Đặc trưng số học"),
        ("21", "tunnel_parents", "Set[String]", "UID của phiên đóng gói đường hầm (nếu có)", "Loại bỏ (không dùng làm đặc trưng hành vi)"),
        ("22", "label", "Target", "Nhãn gốc Benign / Malicious", "Biến mục tiêu y nhị phân (0 / 1)"),
        ("23", "detailed-label", "Target", "Nhãn chi tiết họ mã độc / hành vi", "Biến mục tiêu y đa lớp (7 lớp)"),
    ]
    add_styled_table(
        doc,
        ["TT", "Tên trường", "Kiểu", "Ý nghĩa trong Zeek Conn-Log", "Quyết định xử lý trong Pipeline ML"],
        iot23_features_rows,
        caption_text="Bảng 2.1: Mô tả 23 trường dữ liệu nguyên bản trong Zeek Conn-Log (Stratosphere IoT-23)",
        col_widths=[1.0, 2.6, 2.0, 5.2, 5.2],
        center_cols={0},
    )

    add_heading_custom(doc, "2.2. Chiến lược 23 kịch bản, Data Hygiene, trích xuất 12 đặc trưng và EDA chuyên sâu", level=2)
    add_body_para(
        doc,
        "Để xử lý toàn bộ 23 kịch bản (~325,31 triệu dòng, 8,94 GB nén) mà không tràn RAM hay bị các file hàng chục triệu dòng nuốt chửng lớp hiếm, "
        "script scripts/build_23scenarios_dataset.py áp dụng kỹ thuật Streaming Capped Sampling (giới hạn tối đa 250.000 dòng/kịch bản theo stride đều đặn). "
        "Đặc biệt, khi kiểm toán Data Hygiene, nhóm phát hiện trong Capture-35-1 và Capture-43-1 tồn tại 274.073 luồng gán nhãn Benign cho TCP cổng 23 trạng thái S0 "
        "trùng khớp hệt chữ ký quét Telnet (gây FPR tới 64,97% trên test thô chưa lọc), nên chỉ lọc bỏ đúng nhiễu cổng 23 của 2 kịch bản này (219.256 Train + 54.817 Test) "
        "và giữ nguyên Capture-33-1 để bảo toàn neo Benign cổng cao (>= 8080). Kết quả chia Stratified 80/20 (seed=42, Bảng 2.2): "
        "Train 23s gồm 2.542.956 luồng (2.424.455 Malicious — 95,34%; 118.501 Benign — 4,66%, lệch 20,5:1) và Clean Test 23s gồm 635.736 luồng (606.116 Malicious; 29.620 Benign)."
    )
    add_body_para(
        doc,
        "Điểm mấu chốt trong quy chuẩn chống rò rỉ dữ liệu: OrdinalEncoder(handle_unknown=\"use_encoded_value\", unknown_value=-1) "
        "được fit DUY NHẤT trên tập Train (proto: 3 lớp, conn_state: 13 lớp, history: 185 lớp, \"UNKNOWN\" ở chỉ số 176) để xử lý an toàn mọi giá trị lạ ngoài miền; "
        "còn StandardScaler được fit DUY NHẤT trên 9 cột số học của tập Train (scaler.mean_.shape == (9,)) và chỉ cấp cho mô hình tuyến tính Logistic Regression, "
        "trong khi 4 mô hình cây (Decision Tree, Random Forest, XGBoost, LightGBM) nhận trực tiếp ma trận [raw_9, encoded_3] dạng np.float32."
    )

    split_stats_rows = [
        ("Tập Huấn luyện sạch (train_23s.parquet — 80%)", "2.542.956", "2.424.455 (95,34%)", "118.501 (4,66%)", "Đã lọc 219.256 nhiễu"),
        ("Tập Kiểm thử sạch (test_23s.parquet — 20%)", "635.736", "606.116 (95,34%)", "29.620 (4,66%)", "Đã lọc 54.817 nhiễu"),
        ("Tập Kiểm thử thô (test_23s_raw_unfiltered.parquet)", "690.553", "606.116 (87,77%)", "84.437 (12,23%)", "Đối chứng chưa lọc"),
        ("TỔNG SẠCH 23 KỊCH BẢN (Train + Clean Test)", "3.178.692", "3.030.571 (95,34%)", "148.121 (4,66%)", "Từ ~325,31M dòng thô"),
    ]
    add_styled_table(
        doc,
        ["Tập dữ liệu", "Tổng bản ghi", "Malicious (Nhãn 1)", "Benign (Nhãn 0)", "Ghi chú Hygiene"],
        split_stats_rows,
        caption_text="Bảng 2.2: Thống kê phân bố nhãn 23 kịch bản sau Streaming Sampling, Data Hygiene và Stratified 80/20 (3.178.692 dòng sạch)",
        col_widths=[4.8, 2.4, 3.1, 2.9, 2.8],
        center_cols={1, 2, 3, 4},
    )

    add_body_para(
        doc,
        "Phân tích khám phá dữ liệu (EDA) cơ bản (Hình 2.2 đến Hình 2.8) và EDA chuyên sâu toàn tập (Hình 2.9 đến Hình 2.14) trên 23 kịch bản chỉ ra các đặc tính cốt lõi: "
        "(1) Lưu lượng tấn công từ các họ botnet IoT (Mirai, Hajime, Okiru, Torii...) tập trung cường độ cao ở cổng Telnet 23/2323, SSH 22, HTTP 80/8080/8081; "
        "(2) Trên toàn bộ 635.736 dòng Clean Test 23s (Hình 2.10), tỷ lệ lưu lượng Benign mang trạng thái conn_state = S0 vẫn ở mức rất cao là 84,21% "
        "(chủ yếu UDP cổng 53, 123 hoặc kết nối IoT timeout), tiếp tục bác bỏ luật tĩnh lọc S0 và khẳng định cần kết hợp cổng đích (id.resp_p), giao thức (proto), cờ và dung lượng; "
        "(3) Hồ sơ trung vị 7 lớp hành vi trên 2,54 triệu luồng Train thang symlog (Hình 2.11) tách rõ PortScan (duration = 0,00s, orig_pkts = 2,00, orig_ip_bytes = 80,00 B) và Okiru (orig_pkts = 1,00, orig_ip_bytes = 40,00 B) "
        "khỏi Torii C&C (duration = 0,60s, orig_ip_bytes = 90,00 B) và Attack/BruteForce (duration = 3,95s, orig_pkts = 14,00, orig_ip_bytes = 1.325,00 B, resp_bytes = 1.801,00 B); "
        "(4) Kiểm tra khuyết thiếu '-' (Hình 2.12) xác nhận service, local_orig và local_resp khuyết gần như tuyệt đối nên bị loại bỏ; "
        "(5) Ma trận 23 kịch bản x nhãn chi tiết trên 3.178.692 bản ghi (Hình 2.13) phơi bày lệch kép khi PortScan và Okiru chiếm phần lớn còn Torii chỉ có 30 luồng (24 Train + 6 Test); "
        "và (6) Đường cong ngưỡng 0,01–0,95 (Hình 2.14) cho thấy ngưỡng 0,50 duy trì F1 > 99,99% với FPR = 0,14%."
    )

    add_body_para(
        doc,
        "Để tránh việc tổng số luồng che khuất khác biệt giữa capture, Notebook 01 bổ sung bảng EDA theo từng scenario và split (Train/Clean Test), kèm số mẫu và tỷ lệ nhãn; bảng này giúp xác nhận độ phủ 23/23 kịch bản và nhận diện capture có thành phần nhãn lệch mạnh. Notebook cũng đo tỷ lệ thiếu trên 12 đặc trưng từ sentinel gốc (NaN, '-', '(empty)', chuỗi rỗng) trước khi chuẩn hóa, rồi đối chiếu median và phân vị 90 (P90) của duration, orig_pkts, orig_ip_bytes và resp_bytes giữa 7 lớp hành vi. Median mô tả mức điển hình, P90 cho thấy đuôi phân phối; hai thống kê được báo cùng support để không diễn giải quá mức lớp Torii rất hiếm (24 mẫu Train, 6 mẫu Clean Test). Đây là EDA mô tả trên split đã qua Data Hygiene; tập Clean Test chỉ dùng để mô tả/đánh giá theo thiết kế, không dùng để fit preprocessing hoặc chọn ngưỡng."
    )

    add_figure_with_caption(doc, "fig3_conn_state_analysis.png", "Hình 2.2: Phân bố trạng thái kết nối Zeek (conn_state) theo nhãn Benign và Malicious", width_inches=5.7)
    add_figure_with_caption(doc, "fig09_protocol_distribution.png", "Hình 2.3: Phân bố giao thức tầng giao vận (TCP, UDP, ICMP) theo nhãn lưu lượng", width_inches=5.6)
    add_figure_with_caption(doc, "fig10_top_ports.png", "Hình 2.4: Top 10 cổng đích bị Botnet tấn công nhiều nhất trong Stratosphere IoT-23", width_inches=5.8)
    add_figure_with_caption(doc, "fig11_duration_distribution.png", "Hình 2.5: Phân bố thời lượng phiên kết nối (duration) thang log10 giữa Benign và Malicious", width_inches=5.7)
    add_figure_with_caption(doc, "fig12_bytes_distribution.png", "Hình 2.6: So sánh tải trọng truyền tải (orig_bytes và resp_bytes) giữa Benign và Malicious", width_inches=6.0)
    add_figure_with_caption(doc, "fig13_packets_distribution.png", "Hình 2.7: Phân bố số lượng gói tin gửi từ nguồn (orig_pkts) minh họa quét cổng SYN 1 gói", width_inches=5.7)
    add_figure_with_caption(doc, "fig14_botnet_family_breakdown.png", "Hình 2.8: Tỷ lệ phân bố các kịch bản và họ mã độc Botnet IoT trong dữ liệu 23 kịch bản", width_inches=5.8)
    add_figure_with_caption(doc, "fig17_correlation_mi_eda.png", "Hình 2.9: Ma trận tương quan Pearson và điểm Mutual Information trên 100.000 mẫu Train phân tầng", width_inches=6.0)
    add_figure_with_caption(doc, "fig18_port_connstate_heatmap.png", "Hình 2.10: Bản đồ nhiệt tỷ lệ độc hại (%) theo cổng đích x conn_state trên Test Set 23s (Benign S0 = 84,21%)", width_inches=5.8)
    add_figure_with_caption(doc, "fig19_attack_class_profiles.png", "Hình 2.11: Hồ sơ đặc trưng lưu lượng (median thang symlog) của 7 lớp hành vi trên toàn bộ 2,54M Train", width_inches=6.0)
    add_figure_with_caption(doc, "fig20_missing_pattern_eda.png", "Hình 2.12: Tỷ lệ giá trị khuyết thiếu ('-') trong Zeek Conn-Log trên 2,54M luồng Train", width_inches=5.7)
    add_figure_with_caption(doc, "fig21_scenario_sublabel_matrix.png", "Hình 2.13: Ma trận kịch bản (scenario_tag) x nhãn chi tiết (detailed-label) trên toàn bộ 3.178.692 bản ghi sạch 23s", width_inches=5.9)
    add_figure_with_caption(doc, "fig22_threshold_tuning_pr.png", "Hình 2.14: Đường cong đánh đổi ngưỡng quyết định (0,01–0,95) trên 100.000 mẫu validation split lấy từ train (in-sample với deployed bundle)", width_inches=5.8)

    add_heading_custom(doc, "2.3. Kịch bản thực nghiệm và thiết lập môi trường huấn luyện", level=2)
    add_body_para(
        doc,
        "Toàn bộ thực nghiệm được chuẩn hóa theo quy trình chống rò rỉ dữ liệu (train_pipeline.py --dataset-mode 23s) trên Python 3.12 (LightGBM, XGBoost, Scikit-learn):"
    )
    add_bullet_para(
        doc,
        "Kịch bản 1 — Huấn luyện và đối sánh chuẩn hóa trên 23 kịch bản (train_pipeline.py): ",
        "Huấn luyện trực tiếp cả 5 mô hình trên toàn bộ 2.542.956 dòng của train_23s.parquet và đánh giá công bằng trên 635.736 dòng Clean Test (đối chứng thêm trên tập thô chưa lọc 690.553 dòng và 3 Honeypot sạch thuần). "
        "Bộ siêu tham số chuẩn hóa: Logistic Regression (max_iter=200), Decision Tree (max_depth=12), Random Forest (n_estimators=25, max_depth=12), XGBoost (n_estimators=100, max_depth=6, lr=0.1, hist) "
        "và LightGBM điều chuẩn (n_estimators=250, max_depth=7, num_leaves=31, lr=0.08, colsample_bytree=0.7, reg_lambda=5.0) giúp loại bỏ hoàn toàn báo động giả cổng 8088 (0/50 hạt giống) do nhiễu cổng 8081 ở Capture-48/52 gây ra. "
        "Script xuất đồng thời gói nhị phân iot_nids_bundle.joblib (provenance B-23s-Hygiene) và gói đa lớp 7 hành vi iot_nids_multiclass_bundle.joblib."
    )
    add_bullet_para(
        doc,
        "Kịch bản 2 — Đánh giá chuyên sâu và kiểm định ngoài miền (scripts/): ",
        "Bao gồm scripts/compute_roc.py (ROC-AUC và PR-AUC cho 5 mô hình trên 635.736 dòng Clean Test 23s), scripts/evaluate_shap.py (Native TreeSHAP 10k mẫu), "
        "scripts/evaluate_multiclass.py (Per-family Recall & Multiclass 7 lớp), scripts/evaluate_ablation.py (True Retrain Ablation & Permutation Importance 50k phân tầng) "
        "và scripts/evaluate_ood.py + scripts/evaluate_23s_full.py (Clean 5-Scenario LOSO OOD, Torii Raw OOD, 3 Honeypot TNR và thực nghiệm đối chứng mất cân bằng 20,5:1)."
    )

    add_heading_custom(doc, "2.4. Kết quả thực nghiệm và đối sánh 5 mô hình Machine Learning", level=2)
    add_body_para(
        doc,
        "Bảng 2.3, Hình 2.15 và Hình 2.16 tổng hợp kết quả đo đạc thực tế ghi nhận trong tệp benchmark_results.csv khi chạy train_pipeline.py --dataset-mode 23s "
        "(huấn luyện trên 2.542.956 dòng train_23s.parquet và suy luận đánh giá trực tiếp trên toàn bộ 635.736 dòng test_23s.parquet):"
    )

    benchmark_rows = [
        ("1", "Logistic Regression", "99,25%", "99,37%", "99,85%", "99,61%", "23,78s", "0,108s"),
        ("2", "Decision Tree (CART)", "99,84%", "99,84%", "99,99%", "99,92%", "17,81s", "0,103s"),
        ("3", "Random Forest", "99,75%", "99,74%", "100,00%", "99,87%", "51,45s", "2,458s"),
        ("4", "XGBoost (Hist)", "99,97%", "99,98%", "99,995%", "99,99%", "34,95s", "1,535s"),
        ("5", "LightGBM (Điều chuẩn)", "99,99%", "99,99%", "99,998%", "99,9954%", "45,24s", "19,485s"),
    ]
    add_styled_table(
        doc,
        ["TT", "Mô hình ML", "Accuracy", "Precision", "Recall", "F1-Score", "Train", "Infer (635,7k)"],
        benchmark_rows,
        caption_text="Bảng 2.3: Kết quả đối sánh định lượng 5 thuật toán Machine Learning trên Clean Test Set 23s (635.736 dòng)",
        col_widths=[0.8, 3.6, 1.9, 1.9, 1.8, 2.0, 1.8, 2.2],
        center_cols={0, 2, 3, 4, 5, 6, 7},
    )

    add_figure_with_caption(doc, "fig5_model_benchmark.png", "Hình 2.15: Đối sánh F1-Score và thời gian huấn luyện 5 mô hình ML (benchmark_results.csv — 23s)", width_inches=6.0)
    add_figure_with_caption(doc, "fig16_time_comparison.png", "Hình 2.16: Đối sánh thời gian huấn luyện và thời gian suy luận Clean Test Set 23s (635.736 dòng) của 5 mô hình ML", width_inches=6.0)

    add_body_para(
        doc,
        "Nhận xét đối sánh: Trong nhóm 5 thuật toán đối chứng, LightGBM (3) điều chuẩn (250 cây, sâu 7, 31 lá, colsample_bytree=0.7, reg_lambda=5.0) dẫn đầu tuyệt đối "
        "cả về Accuracy (99,9912%), F1-Score (99,9954%), ROC-AUC (0,999998) lẫn FPR thấp nhất (0,14% — 41 FP trên 29.620 luồng sạch, thấp gấp 3,5 lần XGBoost 144 FP và gấp 93 lần Logistic Regression 3.840 FP). "
        "Khi kiểm tra riêng trên 3 tập Honeypot sạch thuần (Capture 4-1, 5-1, 7-1), mô hình đạt độ đặc hiệu TNR = 99,23%. Ở suy luận đơn luồng thời gian thực qua LightGBM C++ Booster API (num_threads=1), độ trễ đạt 0,1819 ms/luồng (P95 = 0,1874 ms), đáp ứng chuẩn < 0,5 ms."
    )

    test_report_rows = [
        ("Benign (Nhãn 0)", "0,9995 (99,95%)", "0,9986 (99,86%)", "0,9991 (99,91%)", "29.620"),
        ("Malicious (Nhãn 1)", "0,9999 (99,9932%)", "1,0000 (99,9975%)", "1,0000 (99,9954%)", "606.116"),
        ("Macro Average", "0,9997 (99,97%)", "0,9993 (99,93%)", "0,9995 (99,95%)", "635.736"),
        ("Weighted Average", "0,9999 (99,99%)", "0,9999 (99,99%)", "0,9999 (99,99%)", "635.736"),
    ]
    add_styled_table(
        doc,
        ["Lớp phân loại", "Precision", "Recall", "F1-Score", "Số mẫu (Support)"],
        test_report_rows,
        caption_text="Bảng 2.4: Báo cáo phân loại chi tiết của LightGBM điều chuẩn trên 635.736 luồng Clean Test 23s",
        col_widths=[4.0, 3.1, 3.1, 3.1, 2.7],
        center_cols={1, 2, 3, 4},
    )

    add_body_para(
        doc,
        "Ma trận nhầm lẫn trên 635.736 luồng Clean Test 23s (Hình 2.17) ghi nhận: True Positives = 606.101 / 606.116 "
        "(Recall = 99,9975%, Precision = 99,9932%, F1 = 99,9954%, chỉ bỏ sót FN = 15 luồng) và True Negatives = 29.579 / 29.620 "
        "(TNR = 99,86%, chỉ có FP = 41 luồng báo động giả, tương ứng FPR = 0,14%). Nếu không lọc Data Hygiene trên tập thô 690.553 dòng, FPR vọt lên 64,97% (54.858 FP) "
        "do xung đột gán nhãn cổng 23 trong Capture-35-1 và Capture-43-1 — khẳng định tầm quan trọng sống còn của bước Data Hygiene."
    )
    add_figure_with_caption(doc, "fig6_confusion_matrix.png", "Hình 2.17: Ma trận nhầm lẫn của LightGBM Canonical trên 635.736 luồng kiểm thử độc lập 23 kịch bản", width_inches=5.5)

    add_body_para(
        doc,
        "Bảng 2.5 và Hình 2.18 trình bày chỉ số ROC-AUC và PR-AUC trích xuất từ roc_auc_results.csv (chạy bằng scripts/compute_roc.py "
        "trên toàn bộ 635.736 luồng test_23s.parquet). LightGBM dẫn đầu tuyệt đối cả hai chỉ số: ROC-AUC = 0,999998 và PR-AUC = 1,000000 (0,99999992)."
    )

    auc_table_rows = [
        ("1", "Logistic Regression", "0,962827", "0,997111", "Ranh giới tuyến tính yếu hơn ở vùng giao thoa 23 kịch bản"),
        ("2", "Decision Tree (CART)", "0,999592", "0,999967", "Biên phân tách bậc thang từ cây đơn lẻ"),
        ("3", "Random Forest", "0,999920", "0,999996", "Phân tách tốt nhờ 25 cây Bagging nhưng FPR 5,24%"),
        ("4", "XGBoost (Hist)", "0,999955", "0,999998", "Cao thứ 2, FPR = 0,49% (144 FP)"),
        ("5", "LightGBM (Đề xuất)", "0,999998", "1,000000", "Dẫn đầu tuyệt đối cả ROC-AUC lẫn PR-AUC trên 635,7k Test 23s"),
    ]
    add_styled_table(
        doc,
        ["TT", "Mô hình ML", "ROC-AUC", "PR-AUC", "Nhận xét trên Clean Test Set 23s (635.736 dòng)"],
        auc_table_rows,
        caption_text="Bảng 2.5: Bảng xếp hạng ROC-AUC và PR-AUC thực nghiệm của 5 mô hình trên Clean Test Set 23s (635.736 dòng)",
        col_widths=[1.0, 3.6, 2.2, 2.2, 7.0],
        center_cols={0, 2, 3},
    )
    add_figure_with_caption(doc, "fig15_roc_curves.png", "Hình 2.18: Đường cong ROC-AUC và PR-AUC của 5 mô hình trên toàn bộ 635.736 luồng Clean Test 23s", width_inches=5.9)

    add_body_para(
        doc,
        "Thực nghiệm đối chứng xử lý mất cân bằng lớp 20,5:1 (95,34% Malicious vs 4,66% Benign, Bảng 2.12 — tệp data_23s/imbalance_comparison.json): "
        "Khi thử ép cân bằng trọng số trực tiếp lúc huấn luyện nhị phân (class_weight='balanced' 20,5:1 hoặc cost-sensitive {0:3, 1:1}), tuy FPR trên tĩnh giảm nhẹ từ 0,14% xuống 0,06%–0,07%, "
        "nhưng xác suất hậu nghiệm bị dịch lệch mạnh về Benign khiến khả năng phát hiện trực tiếp trên luồng tấn công thật (Live Demo 32 luồng) sụt thảm hại từ 23/28 xuống chỉ còn 7/28 và 9/28 (Hybrid-L2 cũng rớt còn 15/28 và 22/28). "
        "Ngược lại, giữ nguyên phân bố tự nhiên (Natural) kết hợp điều chuẩn cây + hiệu chỉnh ngưỡng sau suy luận bảo toàn trọn vẹn xác suất gốc và đạt 28/28 (0/4 FP)."
    )
    imbalance_rows = [
        ("Natural + Ngưỡng 0,50 (Đề xuất)", "99,9954%", "0,1384%", "41 / 15", "23 / 28", "28 / 28", "0 / 4"),
        ("Natural + Ngưỡng 0,75", "99,9952%", "0,0945%", "28 / 30", "—", "—", "—"),
        ("Natural + Ngưỡng 0,90", "99,9918%", "0,0608%", "18 / 81", "—", "—", "—"),
        ("Natural + Ngưỡng 0,95", "99,9869%", "0,0405%", "12 / 147", "—", "—", "—"),
        ("Soft Cost-Sensitive {0:3, 1:1}", "99,9957%", "0,0743%", "22 / 30", "7 / 28", "15 / 28", "0 / 4"),
        ("Full Balanced class_weight='balanced'", "99,9926%", "0,0608%", "18 / 72", "9 / 28", "22 / 28", "1 / 4"),
    ]
    add_styled_table(
        doc,
        ["Chiến lược xử lý lệch 20,5:1", "F1-Score", "FPR", "FP / FN", "Demo ML", "Demo L2", "Demo FP"],
        imbalance_rows,
        caption_text="Bảng 2.12: Thực nghiệm đối chứng xử lý mất cân bằng lớp 20,5:1 trên Clean Test (635.736 dòng) và Live Demo 32 luồng",
        col_widths=[4.9, 1.9, 1.8, 2.2, 1.7, 1.7, 1.8],
        center_cols={1, 2, 3, 4, 5, 6},
    )

    add_heading_custom(doc, "2.5. Đánh giá chuyên sâu: Feature Importance & SHAP, đa lớp, Ablation và kiểm thử LOSO OOD", level=2)

    add_heading_custom(doc, "2.5.1. Giải mã đóng góp đặc trưng qua Split Count và Native TreeSHAP", level=3)
    add_body_para(
        doc,
        "Kiểm tra đồng thời tần suất tách nút (Split Count) từ iot_nids_bundle.joblib (tổng 7.034 splits trên 250 cây, Hình 2.19) "
        "và giá trị Native TreeSHAP trung bình tuyệt đối |SHAP| trên 10.000 mẫu Test phân tầng từ scripts/evaluate_shap.py (Bảng 2.6, Hình 2.20) "
        "cho thấy điều chuẩn colsample_bytree=0.7 phân bố tầm quan trọng cân đối giữa nhóm cổng và hành vi: cổng đích id.resp_p dẫn đầu (2.201 splits, SHAP = 1,3935), "
        "theo sau là cổng nguồn id.orig_p (1.299 splits, SHAP = 0,9372), giao thức proto (0,6827), orig_ip_bytes (0,5416), orig_pkts (0,4344), history (0,4063) và duration (0,3177)."
    )

    fi_shap_rows = [
        ("1", "id.resp_p", "2.201", "1,3935", "Cổng đích dịch vụ (Telnet 23/2323, SSH 22, HTTP 80/8080)"),
        ("2", "id.orig_p", "1.299", "0,9372", "Cổng nguồn kết nối (dải cổng cao ngẫu nhiên / botnet)"),
        ("3", "proto", "130", "0,6827", "Giao thức tầng giao vận (TCP/UDP/ICMP)"),
        ("4", "orig_ip_bytes", "663", "0,5416", "Tổng byte IP từ nguồn (gói thăm dò 40/60 byte)"),
        ("5", "orig_pkts", "411", "0,4344", "Số gói tin gửi từ nguồn"),
        ("6", "history", "522", "0,4063", "Chuỗi lịch sử cờ TCP (S, ShADadFf...)"),
        ("7", "duration", "643", "0,3177", "Thời lượng kết nối phiên mạng (s)"),
        ("8", "conn_state", "416", "0,1298", "Trạng thái kết nối Zeek (S0, SF, REJ...)"),
        ("9", "resp_pkts", "243", "0,0275", "Số gói tin phản hồi từ đích"),
        ("10", "resp_ip_bytes", "206", "0,0090", "Tổng byte IP phản hồi từ đích"),
        ("11", "orig_bytes", "223", "0,0064", "Số byte tải trọng ứng dụng gửi từ nguồn"),
        ("12", "resp_bytes", "77", "0,0027", "Số byte tải trọng phản hồi từ đích"),
    ]
    add_styled_table(
        doc,
        ["Hạng SHAP", "Đặc trưng", "Split Count", "Mean |SHAP|", "Vai trò phân biệt hành vi"],
        fi_shap_rows,
        caption_text="Bảng 2.6: Đối sánh mức độ đóng góp 12 đặc trưng theo Split Count và Native TreeSHAP (10.000 mẫu Test 23s)",
        col_widths=[1.8, 2.8, 2.2, 2.4, 6.8],
        center_cols={0, 2, 3},
    )

    add_figure_with_caption(doc, "fig4_feature_importance.png", "Hình 2.19: Xếp hạng mức độ đóng góp 12 đặc trưng theo Split Count thực tế trong LightGBM", width_inches=5.8)
    add_figure_with_caption(doc, "fig24_shap_summary.png", "Hình 2.20: Giải thích mức độ ảnh hưởng đặc trưng với Native TreeSHAP trên 10.000 mẫu Test phân tầng", width_inches=5.8)
    add_figure_with_caption(doc, "fig7_traffic_asymmetry.png", "Hình 2.21: Phân tích bất đối xứng lưu lượng gói tin gửi (orig_pkts) và nhận (resp_pkts)", width_inches=5.8)

    add_heading_custom(doc, "2.5.2. Đánh giá Recall theo họ mã độc và mô hình đa lớp 7 hành vi (Multiclass LightGBM)", level=3)
    add_body_para(
        doc,
        "Khi dùng scripts/evaluate_multiclass.py phân rã kết quả của mô hình nhị phân trên 635.736 luồng Clean Test 23s theo từng họ mã độc (Bảng 2.7, Hình 2.22), "
        "mô hình đạt 99,9982% trên PortScan (394.893/394.900), 100,00% trên Okiru (130.920/130.920), 100,00% trên DDoS (75.931/75.931), 99,84% trên C&C Generic (3.076/3.081), "
        "99,92% trên Attack/BruteForce (1.277/1.278), 99,86% TNR trên Benign (29.579/29.620, FPR = 0,14%), và 66,67% (4/6) trên Torii C&C (vẫn bỏ sót 2/6 mẫu hiếm do ngưỡng tĩnh 0,5)."
    )

    per_family_rows = [
        ("Benign (Lưu lượng sạch)", "29.620", "29.579", "99,86% (TNR)", "Tỷ lệ báo động giả FPR = 0,14% (41 mẫu FP)"),
        ("PortScan (Mirai/Hajime)", "394.900", "394.893", "99,9982%", "Nhận diện gần như tuyệt đối nhờ tổ hợp cổng, S0 và volume"),
        ("Okiru (Botnet ARC)", "130.920", "130.920", "100,00%", "Phát hiện 100% lưu lượng botnet Okiru trên 23 kịch bản"),
        ("DDoS (SYN/UDP Flood)", "75.931", "75.931", "100,00%", "Bắt chính xác 100% nhờ bất thường lưu lượng gói tin"),
        ("C&C (Generic)", "3.081", "3.076", "99,84%", "Phát hiện tốt kết nối IRC / C&C / FileDownload"),
        ("Attack / BruteForce", "1.278", "1.277", "99,92%", "Nhận diện luồng dò mật khẩu cổng 22/23"),
        ("Torii (C&C)", "6", "4", "66,67%", "Đạt 66,67%, vẫn sót 2/6 luồng hiếm tại ngưỡng 0,5"),
    ]
    add_styled_table(
        doc,
        ["Họ mã độc / Hành vi", "Số mẫu Test", "Đoán đúng", "Recall / TNR", "Nhận xét kỹ thuật"],
        per_family_rows,
        caption_text="Bảng 2.7: Tỷ lệ phát hiện (Recall / TNR) của mô hình nhị phân theo từng họ mã độc và kịch bản (7 lớp)",
        col_widths=[3.6, 2.2, 2.2, 2.6, 5.4],
        center_cols={1, 2, 3},
    )

    add_body_para(
        doc,
        "Để phân loại chi tiết 7 lớp hành vi (gom FileDownload vào C&C Generic để có 0 mẫu ngoài lớp), "
        "mô hình Multiclass LightGBM (iot_nids_multiclass_bundle.joblib) sử dụng trọng số phạt nghịch đảo tần suất trên 2.542.956 dòng Train và kiểm định trên 635.736 dòng Test (Bảng 2.8, Hình 2.23). "
        "Mô hình đa lớp đạt Overall Accuracy = 99,98% (99,9780%) và Macro Average F1 = 98,59% (Macro Precision = 97,60%, Macro Recall = 99,73%), đặc biệt lớp Okiru và DDoS đều đạt F1 = 100,00%, còn Torii đạt 6/6 Recall (F1 = 92,31%)."
    )

    multiclass_rows = [
        ("Attack / BruteForce", "98,75%", "99,22%", "98,99%", "1.278"),
        ("Benign", "99,80%", "99,91%", "99,85%", "29.620"),
        ("C&C (Generic)", "99,12%", "98,86%", "98,99%", "3.081"),
        ("DDoS", "100,00%", "100,00%", "100,00%", "75.931"),
        ("Okiru", "100,00%", "100,00%", "100,00%", "130.920"),
        ("PortScan", "99,99%", "99,98%", "99,99%", "394.900"),
        ("Torii (C&C)", "85,71%", "100,00%", "92,31%", "6 (Cỡ mẫu rất nhỏ)"),
        ("Macro Average", "97,60%", "99,73%", "98,59%", "635.736"),
        ("Weighted / Overall Acc", "—", "—", "99,98% (Acc)", "635.736"),
    ]
    add_styled_table(
        doc,
        ["Lớp hành vi", "Precision", "Recall", "F1-Score", "Số mẫu Test"],
        multiclass_rows,
        caption_text="Bảng 2.8: Kết quả đánh giá mô hình Multiclass LightGBM phân loại 7 lớp hành vi",
        col_widths=[4.0, 2.8, 2.8, 2.8, 3.6],
        center_cols={1, 2, 3, 4},
    )

    add_figure_with_caption(doc, "per_family_recall.png", "Hình 2.22: Tỷ lệ phát hiện (Recall / TNR) của mô hình nhị phân theo từng họ mã độc (7 lớp hành vi)", width_inches=5.8, folder=SLIDE_FIG_DIR)
    add_figure_with_caption(doc, "figure_multiclass_confusion_matrix.png", "Hình 2.23: Ma trận nhầm lẫn chuẩn hóa của mô hình Multiclass LightGBM 7 lớp hành vi", width_inches=5.5)

    add_heading_custom(doc, "2.5.3. Phân tích độ nhạy đặc trưng bằng True Retrain Ablation và Permutation Importance", level=3)
    add_body_para(
        doc,
        "scripts/evaluate_ablation.py thực hiện True Retrain Ablation trên 2.542.956 dòng Train và 635.736 dòng Test (Bảng 2.9, Hình 2.24): "
        "khi loại bỏ cả hai cổng mạng (id.resp_p & id.orig_p), F1 giảm nhẹ chỉ -0,3236% (từ 99,9954% xuống 99,6718%, PR-AUC 0,998579), "
        "còn khi bỏ các nhóm đặc trưng khác (Flow Volume, Categorical Group, history, duration), mô hình tái huấn luyện vẫn duy trì F1 >= 99,9917%."
    )

    ablation_rows = [
        ("Baseline (Đủ 12 đặc trưng)", "Không loại", "99,9912%", "99,9932%", "99,9975%", "99,9954%", "1,000000", "0,0000%"),
        ("Drop Both Ports (còn 10)", "id.resp_p, id.orig_p", "99,3724%", "99,3904%", "99,9548%", "99,6718%", "0,998579", "-0,3236%"),
        ("Drop Categorical Group (còn 9)", "proto, conn_state, history", "99,9841%", "99,9860%", "99,9974%", "99,9917%", "1,000000", "-0,0037%"),
        ("Drop Flow Volume (còn 6)", "6 cột bytes & pkts", "99,9879%", "99,9894%", "99,9979%", "99,9936%", "1,000000", "-0,0017%"),
        ("Drop Connection History (còn 11)", "history", "99,9915%", "99,9931%", "99,9980%", "99,9955%", "1,000000", "+0,0002%"),
        ("Drop Flow Duration (còn 11)", "duration", "99,9915%", "99,9934%", "99,9977%", "99,9955%", "1,000000", "+0,0002%"),
    ]
    add_styled_table(
        doc,
        ["Kịch bản True Retrain", "Đặc trưng bị loại", "Acc", "Prec", "Rec", "F1-Score", "PR-AUC", "Delta F1"],
        ablation_rows,
        caption_text="Bảng 2.9: Kết quả phân tích độ nhạy đặc trưng bằng True Retrain Ablation trên 635.736 luồng Clean Test 23s",
        col_widths=[3.6, 2.7, 1.5, 1.5, 1.5, 1.7, 1.7, 1.8],
        center_cols={2, 3, 4, 5, 6, 7},
    )
    add_figure_with_caption(doc, "figure_ablation_study.png", "Hình 2.24: Đối sánh True Retrain Ablation Study (F1-Score & PR-AUC) trên 635.736 luồng Clean Test 23s", width_inches=5.8)

    add_body_para(
        doc,
        "Phép đo Stratified Permutation Importance trên 50.000 mẫu Test 23s (permutation_importance_results.csv — Bảng 2.10) cũng khẳng định nhất quán: "
        "id.resp_p đứng đầu với 0,0352 ± 0,0006, theo sau là proto (0,0039), id.orig_p (0,0032), orig_ip_bytes (0,0030) và conn_state (0,0016)."
    )

    perm_rows = [
        ("1", "id.resp_p", "0,0352", "± 0,0006", "Cổng đích dịch vụ (Ảnh hưởng lớn nhất khi hoán vị)"),
        ("2", "proto", "0,0039", "± 0,0004", "Giao thức tầng giao vận"),
        ("3", "id.orig_p", "0,0032", "± 0,0002", "Cổng nguồn kết nối"),
        ("4", "orig_ip_bytes", "0,0030", "± 0,0002", "Tổng byte IP gửi từ nguồn"),
        ("5", "conn_state", "0,0016", "± 0,00003", "Trạng thái kết nối Zeek"),
        ("6", "history", "0,0007", "± 0,00003", "Chuỗi cờ trạng thái TCP"),
        ("7–12", "duration, resp_pkts, orig_pkts, orig_bytes, resp_bytes, resp_ip_bytes", "≤ 0,00003", "≤ 0,00001", "Được bù trừ chéo bởi các đặc trưng tương quan còn lại"),
    ]
    add_styled_table(
        doc,
        ["Hạng", "Đặc trưng", "Importance Mean", "Độ lệch chuẩn", "Ghi chú đánh giá"],
        perm_rows,
        caption_text="Bảng 2.10: Xếp hạng mức độ quan trọng đặc trưng theo Permutation Importance phân tầng (50.000 mẫu Test 23s)",
        col_widths=[1.4, 4.4, 2.6, 2.4, 5.2],
        center_cols={0, 2, 3},
    )

    add_heading_custom(doc, "2.5.4. Kiểm thử ngoài miền (5-Scenario LOSO OOD) và sự trung thực của PR-AUC", level=3)
    add_body_para(
        doc,
        "Để đánh giá khách quan khả năng khái quát hóa khi gặp họ Botnet chưa từng thấy trên 23 kịch bản, scripts/evaluate_ood.py thiết lập quy chuẩn Clean 5-Scenario Leave-One-Scenario-Out (LOSO): "
        "cố định Hold-out Benign Pool gồm 26.599 mẫu Benign ngoài đích rút 100% từ test_23s.parquet (0% giao cắt với Train); với mỗi họ mục tiêu (Hakai, Muhstik, Mirai-Var, Torii, Okiru), Fold Train loại sạch họ đó và fit mới OrdinalEncoder(unknown_value=-1). "
        "Song song, đối chứng thêm Deployed Bundle (giao thoa 24/30 mẫu Torii trong Train) vs Strict OOD (0 mẫu Torii) trên 6.495 luồng gốc của Capture-20-1 & 21-1 (Bảng 2.11, Hình 2.25 và Hình 2.26)."
    )

    ood_rows = [
        ("LOSO_Hakai (Train 2.534.633 | 1.644/26.599)", "95,33%", "90,93%", "21,96% (361/1.644)", "35,37%", "0,9973", "0,8969", "0,14%", "78,04%"),
        ("LOSO_Muhstik (Train 2.418.074 | 30.314/26.599)", "90,75%", "99,86%", "82,76% (25.087/30.314)", "90,51%", "0,9954", "0,9956", "0,13%", "17,24%"),
        ("LOSO_Mirai-Var (Train 2.524.441 | 4.245/26.599)", "95,72%", "99,06%", "69,59% (2.954/4.245)", "81,75%", "0,9933", "0,9627", "0,11%", "30,41%"),
        ("LOSO_Torii (Train 2.537.760 | 30/26.599)", "99,78%", "0,00%", "0,00% (0/30)", "0,00%", "0,9665", "0,0626", "0,11%", "100,00%"),
        ("LOSO_Okiru (Train 2.019.568 | 130.920/26.599)", "58,26%", "99,94%", "49,81% (65.209/130.920)", "66,48%", "0,9983", "0,9994", "0,15%", "50,19%"),
        ("Torii Raw — Deployed Bundle (Overlap 24/30)", "99,85%", "100,00%", "66,67% (20/30)", "80,00%", "1,0000", "1,0000", "0,00%", "33,33%"),
        ("Torii Raw — Strict OOD (0 Torii in Train)", "99,54%", "0,00%", "0,00% (0/30)", "0,00%", "0,9998", "0,9157", "0,00%", "100,00%"),
    ]
    add_styled_table(
        doc,
        ["Kịch bản kiểm thử OOD", "Acc", "Prec", "Recall", "F1", "ROC", "PR-AUC", "FPR", "FNR"],
        ood_rows,
        caption_text="Bảng 2.11: Kết quả kiểm thử ngoài miền (5-Scenario LOSO & Torii Raw OOD) với Fixed Benign Pool",
        col_widths=[4.4, 1.3, 1.3, 2.4, 1.3, 1.4, 1.4, 1.2, 1.3],
        center_cols={1, 2, 3, 4, 5, 6, 7, 8},
    )

    add_body_para(
        doc,
        "Phát hiện khoa học quan trọng từ 5-LOSO OOD trên 23 kịch bản (Bảng 2.11): "
        "(1) Nhờ học trên toàn bộ 23 kịch bản kết hợp LightGBM điều chuẩn, mô hình khái quát hóa tốt ngoài miền ở các họ quét và DDoS: "
        "LOSO_Muhstik đạt F1 = 90,51% (PR-AUC = 0,9956), LOSO_Mirai-Var đạt F1 = 81,75% (PR-AUC = 0,9627), LOSO_Okiru đạt F1 = 66,48% (ROC-AUC = 0,9983, PR-AUC = 0,9994) và LOSO_Hakai đạt F1 = 35,37% (PR-AUC = 0,8969); "
        "(2) Ngược lại, với họ C&C ẩn danh tần suất siêu thấp như Torii (LOSO_Torii và Strict_OOD_on_Torii_Raw), dù ROC-AUC đạt 0,9665–0,9998 nhưng Recall tại ngưỡng tĩnh 0,5 vẫn bằng 0,00% (0/30), còn PR-AUC của LOSO_Torii chỉ đạt 0,0626 — tái khẳng định cái bẫy ROC-AUC trên dữ liệu mất cân bằng theo T. Saito và M. Rehmsmeier (11) và sự tất yếu của tầng Hybrid-L2 ở Chương 3."
    )
    add_figure_with_caption(doc, "fig23_loso_ood_matrix.png", "Hình 2.25: Ma trận 5-Scenario Leave-One-Scenario-Out (LOSO) với Fixed Benign Hold-out Pool", width_inches=5.9)
    add_figure_with_caption(doc, "figure_ood_pr_roc_curve.png", "Hình 2.26: Đối sánh ROC-AUC và PR-AUC trên 6.495 luồng Torii thô (Deployed Overlap vs Strict OOD)", width_inches=6.0)

    add_heading_custom(doc, "2.6. Kết chương 2", level=2)
    add_body_para(
        doc,
        "Chương 2 đã hoàn thiện quy trình lấy mẫu Streaming Capped Sampling & Data Hygiene trên toàn bộ 23 kịch bản Stratosphere IoT-23 (1) (2.542.956 Train / 635.736 Clean Test), "
        "giải quyết dứt điểm thiên lệch cổng dịch vụ 8088 nhờ LightGBM điều chuẩn (Accuracy 99,9912%, F1 = 99,9954%, ROC-AUC = 0,999998, PR-AUC = 1,000000, FPR = 0,14%), "
        "chứng minh chiến lược xử lý mất cân bằng 20,5:1 tối ưu, và công bố minh bạch kết quả Đa lớp 7 họ (Macro F1 = 98,59%) cùng 5-Scenario LOSO OOD. Chương 3 trình bày triển khai hệ thống 3 bên cùng Hybrid-L2."
    )

    # =========================================================================
    # CHƯƠNG 3: XÂY DỰNG HỆ THỐNG PHÁT HIỆN VÀ PHÂN LOẠI MÃ ĐỘC BOTNET IoT
    # =========================================================================
    add_heading_custom(doc, "CHƯƠNG 3: XÂY DỰNG HỆ THỐNG PHÁT HIỆN VÀ PHÂN LOẠI MÃ ĐỘC BOTNET IoT", level=1)

    add_heading_custom(doc, "3.1. Giới thiệu về môi trường và công nghệ triển khai", level=2)
    add_body_para(
        doc,
        "Hệ thống kiểm thử thực nghiệm được xây dựng theo kiến trúc Simulation Testbed 3 Bên trong thư mục live_demo/ "
        "(kèm 2 phân hệ triển khai độc lập blue_team/ và red_team/ cổng :9091 bảo vệ bằng RED_CONSOLE_TOKEN để chạy trên 1 laptop hoặc tách 2 laptop qua LAN/Wi-Fi), "
        "đồng thời tích hợp cầu nối live_demo/live_pcap_bridge.py hỗ trợ đọc nhật ký Zeek conn.log (7) thực tế theo thời gian thực để đẩy vào /api/inspect_flow. "
        "Nền tảng sử dụng Python 3.12 (ThreadingHTTPServer đa luồng, socket, threading, joblib, LightGBM C++ Booster API, NumPy) và giao diện Web HTML5/CSS3/Fetch API "
        "cập nhật thời gian thực mỗi 1 giây. Bảng 3.1 thống nhất vai trò và cổng kết nối của cả 3 phân hệ."
    )

    arch_nodes_rows = [
        ("Bên 1: Kẻ tấn công (Red Team Console)", "live_demo/attacker_botnet_console.py", "TCP 9090 (Web UI & CLI --auto-demo)", "Kiểm thử viên xâm nhập (Red Team)", "Phát động 4 kịch bản tấn công Botnet + 1 luồng Benign đối chứng, kết nối TCP thật tới cổng Telnet 2323 của Victim"),
        ("Bên 2: Trạm gác AI NIDS (Admin SOC)", "live_demo/ai_nids_guardian_server.py", "TCP 5000 (SOC UI & REST API)", "Quản trị viên An ninh mạng (Admin)", "Nạp LightGBM Binary + Multiclass 7 lớp, suy luận C++ Booster (0,23–0,26 ms EMA), chạy Hybrid-L2, xác thực X-SOC-Token và chống XSS"),
        ("Bên 3: Thiết bị IoT Nạn nhân (Victim)", "blue_team/iot_network_sensor.py (HTML: victim_iot_server.py)", "TCP 8088 (Web UI) & TCP 2323 (Telnet)", "Người sử dụng cuối (User) & IoT Device", "Giả lập Camera DUT-SmartCam-Pro-X1, gửi telemetry hợp lệ định kỳ, mở Telnet 2323 và thực thi Fail-Closed 403/503"),
    ]
    add_styled_table(
        doc,
        ["Phân hệ", "Tập tin mã nguồn", "Cổng dịch vụ", "Đối tượng sử dụng", "Chức năng chính"],
        arch_nodes_rows,
        caption_text="Bảng 3.1: Cấu hình cổng dịch vụ và vai trò của 3 phân hệ trong hệ thống giả lập",
        col_widths=[3.0, 3.2, 2.5, 2.8, 4.5],
        center_cols={2},
    )

    add_heading_custom(doc, "3.2. Các chức năng của hệ thống", level=2)

    add_heading_custom(doc, "3.2.1. Chức năng của người quản trị (Admin — Trạm gác AI NIDS / SOC Dashboard :5000)", level=3)
    add_body_para(
        doc,
        "Giao diện Admin SOC Dashboard tại http://127.0.0.1:5000 vận hành trên máy chủ đa luồng ThreadingHTTPServer, cung cấp 5 nhóm chức năng nghiệp vụ và bảo mật:"
    )
    add_bullet_para(doc, "1. Giám sát KPI an ninh và độ trễ C++ Booster: ", "Hiển thị tổng số luồng kiểm tra, Benign, Malicious, số yêu cầu đã chặn, số IP đang khóa và độ trễ AI trung bình (EMA) sử dụng mảng NumPy np.float32 cùng LightGBM C++ Booster API (num_threads=1).")
    add_bullet_para(doc, "2. Phân loại hành vi tích hợp Multiclass 7 lớp + Rule hậu xử lý: ", "Khi phát hiện Malicious, Guardian suy luận trực tiếp bằng mô hình Multiclass LightGBM 7 lớp (iot_nids_multiclass_bundle.joblib) kết hợp hàm classify_botnet_behavior() để gán nhãn hành vi cụ thể trên bảng Live Flow Stream.")
    add_bullet_para(doc, "3. Phòng tuyến kép Hybrid-L2 (Sliding Window & C&C Ports): ", "Cho phép Admin bật/tắt tầng Hybrid-L2 ngay trên giao diện: phát hiện các cổng C&C nhạy cảm của Torii/IRC (4444, 6667, 8443) và phát hiện quét cổng trượt >= 5 cổng đích khác nhau trong cửa sổ 60 giây cho mỗi IP nguồn.")
    add_bullet_para(doc, "4. Bảo mật quản trị X-SOC-Token & chống XSS: ", "Mọi API quản trị (/api/admin/toggle_autoblock, /api/admin/toggle_l2, /api/admin/block_ip, /api/admin/unblock_ip, /api/admin/clear_logs, /api/admin/export_csv) đều bắt buộc xác thực header X-SOC-Token qua hmac.compare_digest() (trả HTTP 403 nếu thiếu/sai); giao diện JS sử dụng hàm escapeHtml() khi render toàn bộ bảng luồng và Blacklist.")
    add_bullet_para(doc, "5. Xuất nhật ký kiểm toán CSV: ", "Cho phép tải xuống tệp iot_nids_security_logs.csv (UTF-8 BOM) phục vụ điều tra sự cố sau diễn tập.")
    add_figure_with_caption(doc, "dashboard_demo.png", "Hình 3.1: Ảnh chụp thực tế giao diện Quản trị viên Admin SOC Dashboard (Cổng 5000)", width_inches=6.1, folder=SLIDE_FIG_DIR)

    add_heading_custom(doc, "3.2.2. Chức năng của người sử dụng (User — Thiết bị IoT Nạn nhân DUT-SmartCam-Pro-X1 :8088 & :2323)", level=3)
    add_body_para(
        doc,
        "Giao diện Smart Home IoT Portal tại http://127.0.0.1:8088 (Hình 3.2) vận hành trên ThreadingHTTPServer, mô phỏng góc nhìn người sử dụng thiết bị IoT gia đình:"
    )
    add_bullet_para(doc, "1. Theo dõi cảm biến và trạng thái thiết bị: ", "Hiển thị nhiệt độ, độ ẩm, trạng thái khóa cửa thông minh, chế độ ghi hình HD 1080p và bộ đếm gói telemetry sạch đã gửi.")
    add_bullet_para(doc, "2. Tương tác người dùng và Telemetry nền hợp lệ: ", "Cung cấp các nút đồng bộ NTP (cổng 123 UDP), gửi bản tin MQTT (cổng 1883 TCP) hoặc đổi trạng thái khóa cửa; đồng thời tự động phát sinh luồng sạch (conn_state=SF, history=ShADadFf) gửi qua Gateway AI NIDS.")
    add_bullet_para(doc, "3. Kiểm soát truy cập Fail-Closed (HTTP 403 / 503) và Telnet Daemon :2323: ", "Mở socket TCP thật tại cổng 2323; mọi yêu cầu HTTP GET tới cổng 8088 đều kiểm tra qua /api/inspect_flow — trả HTTP 403 FORBIDDEN nếu Gateway ra lệnh BLOCK, và fail-closed trả HTTP 503 SERVICE UNAVAILABLE (DEGRADED_ALERT) nếu Guardian mất kết nối thay vì cho qua mù.")
    add_figure_with_caption(doc, "victim_portal.png", "Hình 3.2: Ảnh chụp thực tế giao diện Thiết bị IoT Nạn nhân Victim Portal (Cổng 8088)", width_inches=6.0, folder=SLIDE_FIG_DIR)

    add_heading_custom(doc, "3.2.3. Chức năng kiểm thử xâm nhập (Red Team — Attacker Botnet Console :9090)", level=3)
    add_body_para(
        doc,
        "Trạm Kẻ tấn công (http://127.0.0.1:9090 hoặc chế độ CLI --auto-demo, Hình 3.3) cho phép kiểm thử viên cấu hình IP nguồn giả lập, "
        "địa chỉ Guardian Server và phát động tuần tự 5 kịch bản: (1) Mirai Horizontal Port Scan (8 cổng 23, 2323, 22, 80, 5555, 8080, 7547, 37215), "
        "(2) Mirai Telnet Brute-Force (6 phiên nhắm cổng 2323 kèm kết nối TCP thật tới cổng 2323), (3) Torii C&C Beaconing (4 luồng qua cổng 4444, 6667, 8443), "
        "(4) Hajime DDoS SYN Flood (10 luồng cổng 80) và (5) Benign Traffic đối chứng (4 luồng sạch qua cổng 443, 123, 53, 8088)."
    )
    add_figure_with_caption(doc, "attacker_console.png", "Hình 3.3: Ảnh chụp thực tế giao diện Kẻ tấn công Red Team Botnet Console (Cổng 9090)", width_inches=6.0, folder=SLIDE_FIG_DIR)

    add_heading_custom(doc, "3.3. Kết quả kiểm thử thực chiến 5 kịch bản tấn công - phòng thủ (ML trực tiếp vs ML + IP-Blacklist vs Hybrid-L2)", level=2)
    add_body_para(
        doc,
        "Để đảm bảo tính khách quan 100%, script scripts/run_demo_and_capture.py thực hiện reset sạch toàn bộ nhật ký và Blacklist (/api/admin/clear_logs kèm clear_blacklist=True) "
        "trước mỗi lượt chạy, đo tách biệt 3 lượt ở chế độ không L2 và 3 lượt ở chế độ Hybrid-L2 (32 luồng/lượt: 28 tấn công + 4 sạch), không dùng bất kỳ cờ gợi ý nào, "
        "đồng thời tách bạch rõ 3 lớp phát hiện/chặn trong demo_results_summary.json: ML Trực tiếp (LightGBM), Hệ thống ML + IP-Blacklist (không L2) và Hybrid-L2 (Bảng 3.2, Hình 3.4)."
    )

    live_test_rows = [
        ("0", "benign_traffic", "443, 123, 53, 8088 (SF)", "0/4\n(0,0% FP)", "0/4\n(0,0% FP)", "0/4\n(0,0% FP)", "100% ALLOW hợp lệ (kể cả HTTP 8088)"),
        ("1", "Mirai Port Scan (S0)", "23, 2323, 22, 80, 5555, 8080, 7547, 37215", "6/8\n(75,0%)", "8/8\n(100,0%)", "8/8\n(100,0%)", "ML bắt 6/8 cổng; gate IP-Blacklist re-block 2 luồng sau"),
        ("2", "Credential Brute-Force", "2323 x 6 (RSTO / ShADar)", "6/6\n(100,0%)", "6/6\n(100,0%)", "6/6\n(100,0%)", "ML chặn 6/6 + tự động đưa IP vào Blacklist"),
        ("3", "Torii C&C Reverse Shell", "4444 (x2), 6667, 8443 (SF, ShADadFf)", "1/4\n(25,0%)", "3/4\n(75,0%)", "4/4\n(100,0%)", "ML bắt cổng 6667; gate re-block 2 luồng sau; L2 chặn nốt 4444 đầu"),
        ("4", "Hajime DDoS SYN Flood", "80 x 10 (S0, orig_ip_bytes=4800)", "10/10\n(100,0%)", "10/10\n(100,0%)", "10/10\n(100,0%)", "ML chặn 10/10 + Multiclass phân loại DDoS"),
        ("TỔNG", "Tổng hợp 28 luồng tấn công", "5 kịch bản (3 lượt reset sạch)", "23/28\n(82,1%)", "27/28\n(96,4%)", "28/28\n(100,0%)", "0/4 FP; ML+BL: 23 ML + 4 re-block; Hybrid-L2: 23 ML + 1 L2 + 4 re-block"),
    ]
    add_styled_table(
        doc,
        ["TT", "Kịch bản diễn tập", "Cổng đích & Trạng thái", "ML Trực tiếp", "ML + Blacklist", "Hybrid-L2", "Phân tích cơ chế hệ thống"],
        live_test_rows,
        caption_text="Bảng 3.2: Kết quả kiểm thử thực chiến 5 kịch bản lưu lượng (ML Trực tiếp vs ML + IP-Blacklist vs Hybrid-L2)",
        col_widths=[1.25, 2.65, 2.50, 1.95, 2.05, 1.95, 3.65],
        center_cols={0, 3, 4, 5},
    )

    add_body_para(
        doc,
        "Đánh giá hiệu năng thực chiến: Bảng 3.2 tách bạch rõ ML Trực tiếp (LightGBM điều chuẩn) đạt 23/28 (82,1%: 6/8 Mirai Scan, 6/6 Brute-Force, 1/4 Torii cổng 6667, 10/10 Hajime). "
        "Chế độ ML + IP-Blacklist (không L2) đạt 27/28 (96,4%: 23 ML + 4 gate re-block trên IP đã khóa gồm 2 cổng Mirai Scan sau & 2 luồng Torii sau cổng 4444/8443), vẫn lọt luồng Torii 4444 đầu tiên. "
        "Khi bật Hybrid-L2, tầng L2 chặn nốt luồng Torii 4444 đầu tiên (23 ML + 1 L2-only + 4 gate re-block), đạt 28/28 (100,0%) với 0/4 FP (0,0%, bao gồm thông suốt cổng HTTP 8088). "
        "Guardian AI EMA đạt 0,23–0,26 ms qua các vòng đo; HTTP E2E /api/inspect_flow đạt mean 5,97 ms (P95 = 16,25 ms)."
    )
    add_figure_with_caption(doc, "demo_scenarios.png", "Hình 3.4: Đối sánh 3 lớp phòng thủ (ML Trực tiếp vs ML + IP-Blacklist vs Hybrid-L2) qua 3 lượt reset sạch trên Demo 3 bên", width_inches=4.9, folder=SLIDE_FIG_DIR)
    add_figure_with_caption(doc, "fig3_5_live_defense_flow.png", "Hình 3.5: Lưu đồ xử lý luồng mạng thời gian thực 4 bước trong AI NIDS Guardian và cơ chế đóng an toàn Fail-Closed", width_inches=6.0)

    add_heading_custom(doc, "3.4. Kết chương 3", level=2)
    add_body_para(
        doc,
        "Chương 3 đã trình bày kiến trúc triển khai, các cải tiến bảo mật và hiệu năng của 3 phân hệ (Admin SOC :5000, Victim IoT :8088/:2323, Red Team :9090), "
        "cùng kết quả đối sánh thực chiến minh bạch giữa ML Trực tiếp (82,1%), ML + IP-Blacklist (96,4%) và Hybrid-L2 (100,0%)."
    )

    # =========================================================================
    # KẾT LUẬN
    # =========================================================================
    add_heading_custom(doc, "KẾT LUẬN", level=1)

    add_heading_custom(doc, "1. Kết quả đạt được", level=2)
    add_bullet_para(doc, "Xử lý dữ liệu lớn 23 kịch bản chuẩn mực chống rò rỉ: ", "Hoàn thành lấy mẫu Streaming Capped Sampling & Data Hygiene (scripts/build_23scenarios_dataset.py) từ 325,31 triệu luồng thô (23 kịch bản) thành 2.542.956 Train / 635.736 Clean Test, chỉ fit OrdinalEncoder(unknown_value=-1) và StandardScaler (shape (9,)) trên tập Train.")
    add_bullet_para(doc, "Đối sánh và kiểm định đa chiều: ", "Đánh giá công bằng 5 thuật toán trên Clean Test (635.736 dòng) và 3 Honeypot sạch (TNR 99,23%), lựa chọn LightGBM điều chuẩn (Accuracy 99,9912%, F1-Score 99,9954%, ROC-AUC 0,999998, PR-AUC 1,000000, FPR = 0,14% với FP=41/29.620, FN=15, đơn luồng C++ Booster 0,1819 ms/luồng); hoàn tất Native TreeSHAP, Multiclass 7 lớp (Macro F1 = 98,59%), True Retrain Ablation, Permutation Importance, đối chứng mất cân bằng 20,5:1 và 5-Scenario LOSO OOD.")
    add_bullet_para(doc, "Hệ thống mô phỏng 3 bên bảo mật & thực chiến: ", "Xây dựng hoàn chỉnh 3 phân hệ trên ThreadingHTTPServer (Red Team :9090, Admin SOC :5000, Victim IoT :8088/:2323 với Fail-Closed 403/503), tích hợp trực tiếp LightGBM Binary + Multiclass 7 lớp, Hybrid-L2 (nâng mức chặn từ 23/28 = 82,1% ML trực tiếp và 27/28 = 96,4% ML + IP-Blacklist lên 28/28 = 100%, 0% FP, AI EMA 0,23–0,26 ms, HTTP E2E mean 5,97 ms / P95 16,25 ms), xác thực X-SOC-Token, escapeHtml() chống XSS và cầu nối live_demo/live_pcap_bridge.py.")

    add_heading_custom(doc, "2. Hạn chế của đề tài", level=2)
    add_bullet_para(doc, "Khả năng khái quát hóa Zero-day C&C thuần túy ở lớp ML-Only: ", "Thực nghiệm 5-Scenario LOSO OOD chỉ ra khi loại bỏ hoàn toàn dòng C&C ẩn danh tần suất thấp như Torii (LOSO_Torii F1 = 0,00%, PR-AUC = 0,0626), mô hình nhị phân ML-Only ở ngưỡng 0,5 vẫn bỏ sót — đòi hỏi phải có tầng Hybrid-L2 bổ trợ.")
    add_bullet_para(doc, "Mức độ tích hợp mạng tầng kernel: ", "Hệ thống đã có cầu nối live_demo/live_pcap_bridge.py theo dõi tệp Zeek conn.log thời gian thực, nhưng chưa bắt gói tin thô trực tiếp ở tầng kernel (libpcap / eBPF / XDP) trên phần cứng định tuyến nhúng.")
    add_bullet_para(doc, "Xác thực cấp độ doanh nghiệp: ", "Cơ chế X-SOC-Token phục vụ an toàn cho môi trường phòng Lab và kiểm thử; khi triển khai thực tế nhiều quản trị viên cần nâng cấp lên quản lý phiên đăng nhập JWT/RBAC và lưu trữ nhật ký bền vững trên cơ sở dữ liệu.")

    add_heading_custom(doc, "3. Hướng phát triển của đề tài", level=2)
    add_bullet_para(doc, "Triển khai phòng thủ đa tầng tại Gateway Linux nhúng: ", "Tích hợp trực tiếp Zeek / Suricata kết hợp eBPF/XDP trên phần cứng biên (Raspberry Pi / OpenWrt), phối hợp LightGBM (bắt tấn công bạo lực tốc độ cao) với Hybrid-L2 và mô hình phát hiện bất thường chuỗi thời gian (LSTM/Deep Autoencoder) cho Zero-day C&C.")
    add_bullet_para(doc, "Học liên kết và nâng cấp SOC doanh nghiệp: ", "Áp dụng Federated Learning để cập nhật mẫu Botnet mới giữa nhiều IoT Gateway mà không lộ dữ liệu người dùng, đồng thời bổ sung RBAC/JWT và SIEM forwarding cho Admin SOC Dashboard.")

    # =========================================================================
    # TÀI LIỆU THAM KHẢO (DANH SÁCH PHẲNG (1)..(16) CHUẨN PBL6)
    # =========================================================================
    add_heading_custom(doc, "TÀI LIỆU THAM KHẢO", level=1)
    references = [
        "(1) S. Garcia, A. Parmisano, and M. J. Erquiaga, \"IoT-23: A labeled dataset with malicious and benign IoT network traffic,\" Stratosphere Laboratory, AIC Group, FEL, Czech Technical University in Prague, Tech. Rep., Jan. 2020. [Online]. Available: https://www.stratosphereips.org/datasets-iot23",
        "(2) M. Antonakakis et al., \"Understanding the Mirai Botnet,\" in Proc. 26th USENIX Security Symposium (USENIX Security 17), Vancouver, BC, Canada, Aug. 2017, pp. 1093–1110.",
        "(3) G. Ke, Q. Meng, T. Finley, T. Wang, W. Chen, W. Ma, Q. Ye, and T.-Y. Liu, \"LightGBM: A Highly Efficient Gradient Boosting Decision Tree,\" in Advances in Neural Information Processing Systems (NeurIPS), vol. 30, Long Beach, CA, USA, 2017, pp. 3146–3154.",
        "(4) T. Chen and C. Guestrin, \"XGBoost: A Scalable Tree Boosting System,\" in Proc. 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining (KDD '16), San Francisco, CA, USA, Aug. 2016, pp. 785–794.",
        "(5) S. Edwards and I. Profetis, \"Hajime: Analysis of a decentralized internet worm for IoT devices,\" Rapidity Networks, Security Research Report, Oct. 2016.",
        "(6) J. Kroustek, V. Iliushin, A. Shirokova, J. Neduchal, and M. Hron, \"Torii botnet - Not another Mirai variant,\" Avast Threat Labs, Sept. 2018. [Online]. Available: https://blog.avast.com/new-torii-botnet-threat-research",
        "(7) V. Paxson, \"Bro: A system for detecting network intruders in real-time,\" Computer Networks, vol. 31, no. 23–24, pp. 2435–2463, Dec. 1999.",
        "(8) L. Breiman, \"Random Forests,\" Machine Learning, vol. 45, no. 1, pp. 5–32, Oct. 2001.",
        "(9) Y. Meidan et al., \"N-BaIoT: Network-Based Detection of IoT Botnet Attacks Using Deep Autoencoders,\" IEEE Pervasive Computing, vol. 17, no. 3, pp. 12–22, Jul.–Sept. 2018.",
        "(10) N. Koroniotis, N. Moustafa, E. Sitnikova, and B. Turnbull, \"Towards the development of realistic botnet dataset in the Internet of Things for network forensic analytics: Bot-IoT dataset,\" Future Generation Computer Systems, vol. 100, pp. 779–796, Nov. 2019.",
        "(11) T. Saito and M. Rehmsmeier, \"The Precision-Recall Plot Is More Informative than the ROC Plot When Evaluating Binary Classifiers on Imbalanced Datasets,\" PLOS ONE, vol. 10, no. 3, e0118432, Mar. 2015.",
        "(12) A. Alsaedi, N. Moustafa, Z. Tari, A. Mahmood, and A. Anwar, \"TON_IoT Telemetry Dataset: A New Generation Dataset of IoT and IIoT for Data-Driven Intrusion Detection Systems,\" IEEE Access, vol. 8, pp. 165130–165150, 2020.",
        "(13) C. Kolias, G. Kambourakis, A. Stavrou, and J. Voas, \"DDoS in the IoT: Mirai and Other Botnets,\" IEEE Computer, vol. 50, no. 7, pp. 80–84, Jul. 2017.",
        "(14) F. Pedregosa et al., \"Scikit-learn: Machine Learning in Python,\" Journal of Machine Learning Research (JMLR), vol. 12, pp. 2825–2830, Oct. 2011.",
        "(15) Khoa Công nghệ Thông tin - Trường Đại học Bách Khoa, Đại học Đà Nẵng, \"Đề cương chi tiết Học phần Kiểm thử Xâm nhập (Penetration Testing),\" Đà Nẵng, 2025.",
        "(16) OWASP Foundation, \"OWASP Internet of Things (IoT) Top 10 Security Vulnerabilities,\" OWASP Technical Standard, 2024.",
    ]
    for ref in references:
        p_ref = doc.add_paragraph(style="Normal")
        p_ref.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p_ref.paragraph_format.left_indent = Cm(0.8)
        p_ref.paragraph_format.first_line_indent = Cm(-0.8)
        p_ref.paragraph_format.line_spacing = 1.10
        p_ref.paragraph_format.space_before = Pt(0)
        p_ref.paragraph_format.space_after = Pt(1.0)
        r = p_ref.add_run(ref)
        set_run_font(r, size_pt=11.5, bold=False, italic=False, color_rgb=BLACK_RGB)

    doc.save(OUT_DOCX_1)
    print(f"[+] Đã xuất báo cáo DOCX thành công tại: {OUT_DOCX_1}")


def export_docx_to_pdf(docx_path: str = OUT_DOCX_1, pdf_path: str = OUT_PDF) -> None:
    import win32com.client

    word = win32com.client.DispatchEx("Word.Application")
    word.Visible = False
    word.DisplayAlerts = 0
    doc_com = None
    try:
        doc_com = word.Documents.Open(os.path.abspath(docx_path))
        doc_com.Fields.Update()
        for ti in range(1, doc_com.TablesOfContents.Count + 1):
            doc_com.TablesOfContents(ti).Update()
        doc_com.Repaginate()
        doc_com.Save()
        doc_com.ExportAsFixedFormat(os.path.abspath(pdf_path), 17)
    finally:
        if doc_com is not None:
            try:
                doc_com.Close(False)
            except Exception:
                pass
        try:
            word.Quit()
        except Exception:
            pass
        time.sleep(0.5)
    print(f"[+] Đã xuất báo cáo PDF thành công tại: {pdf_path}")


def extract_caption_pages(pdf_path: str) -> dict[str, str]:
    """Trích xuất số trang Ả Rập thật (tính từ MỞ ĐẦU = trang 1) cho 31 Hình & 14 Bảng."""
    import fitz

    pdf = fitz.open(pdf_path)
    try:
        body_start_idx: int | None = None
        for idx in range(len(pdf)):
            txt = pdf[idx].get_text("text")
            compact = re.sub(r"\s+", "", txt)
            if "MỞĐẦU" in compact and "1.Tínhcấpthiết" in compact and "....." not in compact:
                body_start_idx = idx
                break
        if body_start_idx is None:
            raise RuntimeError("Không tìm thấy trang bắt đầu 'MỞ ĐẦU' trong PDF.")

        page_map: dict[str, str] = {}
        cap_re = re.compile(r"^(Hình|Bảng)\s*(\d+\.\d+)\s*:")
        for idx in range(body_start_idx, len(pdf)):
            arabic_page = idx - body_start_idx + 1
            for ln in pdf[idx].get_text("text").splitlines():
                norm_ln = re.sub(r"\s+", " ", ln.strip())
                m = cap_re.match(norm_ln)
                if m:
                    key = f"{m.group(1)} {m.group(2)}"
                    if key not in page_map:
                        page_map[key] = str(arabic_page)
        return page_map
    finally:
        pdf.close()


def build_converged_report(export_pdf: bool = False) -> None:
    print("=" * 78)
    print("  XÂY DỰNG BÁO CÁO ĐỒ ÁN CUỐI KỲ (.DOCX) CHUẨN ĐHBK - ĐHĐN (PBL6 STYLE)")
    print("=" * 78)

    if not export_pdf:
        build_complete_word_report(page_map=None)
        return

    tmp_pdf = os.path.join(BASE_DIR, "_tmp_report_pass.pdf")
    try:
        # Pass 1: build -> Word COM update + temp PDF -> trích page_map_1
        build_complete_word_report(page_map=None)
        export_docx_to_pdf(OUT_DOCX_1, tmp_pdf)
        page_map_1 = extract_caption_pages(tmp_pdf)
        print(f"[Pass 1] Extracted {len(page_map_1)} caption page numbers.")

        # Pass 2: rebuild với exact page numbers -> Word COM + final PDF -> verify convergence
        build_complete_word_report(page_map=page_map_1)
        export_docx_to_pdf(OUT_DOCX_1, OUT_PDF)
        page_map_2 = extract_caption_pages(OUT_PDF)
        if page_map_2 != page_map_1:
            print("[Pass 2] Page map shifted; running Pass 3 convergence...")
            build_complete_word_report(page_map=page_map_2)
            export_docx_to_pdf(OUT_DOCX_1, OUT_PDF)
            page_map_3 = extract_caption_pages(OUT_PDF)
            if page_map_3 != page_map_2:
                raise RuntimeError(f"Page map did not converge: {page_map_2} vs {page_map_3}")
            final_map = page_map_3
        else:
            final_map = page_map_2
        print(f"[OK] Converged exact page numbers for {len(final_map)} figures/tables.")
    finally:
        if os.path.exists(tmp_pdf):
            os.remove(tmp_pdf)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build Bao_Cao_Cuoi_Ky_IoT_Botnet_ML_Nhom4.docx (+ 2-pass PDF convergence)")
    parser.add_argument("--export-pdf", action="store_true", help="Run 2-pass Word COM TOC/page convergence and export PDF")
    args = parser.parse_args()
    build_converged_report(export_pdf=args.export_pdf)
