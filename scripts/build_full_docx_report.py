# -*- coding: utf-8 -*-
"""
Script xây dựng Báo cáo Đồ án Cuối kỳ (.docx) chuẩn học thuật ĐH Bách Khoa - ĐH Đà Nẵng
Tham chiếu:
1. FORM_BAOCAO (1).pptx (Cấu trúc 11 slides chuẩn báo cáo cuối kỳ)
2. BAO_CAO_CUOI_KY_MHMM_DeTai_2_7_QML_DDoS_Cong_Minh.docx (Chuẩn trình bày, khung bìa, TOC tự động, phân trang La Mã/Ả Rập)

Nhóm thực hiện: Nhóm 4
1. Nguyễn Công Minh (102230306 - SĐT: 0825385889)
2. Ngô Văn Công (102230284 - SĐT: 0775745371)
Giảng viên hướng dẫn: ThS. Nguyễn Thế Xuân Ly
"""

import os
import argparse
from docx import Document
from docx.shared import Inches, Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.section import WD_SECTION
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS_DIR = os.path.join(BASE_DIR, "report_assets")
SLIDE_FIG_DIR = os.path.join(BASE_DIR, "figures_slide")
OUT_DOCX_1 = os.path.join(BASE_DIR, "Bao_Cao_Cuoi_Ky_IoT_Botnet_ML_Nhom4.docx")
OUT_PDF = os.path.join(BASE_DIR, "Bao_Cao_Cuoi_Ky_IoT_Botnet_ML_Nhom4.pdf")


def set_run_font(run, name="Times New Roman", size_pt=13, bold=None, italic=None, color_rgb=None):
    run.font.name = name
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rFonts.set(qn(attr), name)
    if size_pt is not None:
        run.font.size = Pt(size_pt)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    if color_rgb is not None:
        run.font.color.rgb = color_rgb


def set_cell_shading(cell, color_hex):
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="{color_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def set_cell_margins(cell, top=90, bottom=90, left=120, right=120):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def set_row_cant_split(row):
    trPr = row._tr.get_or_add_trPr()
    if trPr.find(qn("w:cantSplit")) is None:
        trPr.append(OxmlElement("w:cantSplit"))


def set_row_header(row):
    trPr = row._tr.get_or_add_trPr()
    if trPr.find(qn("w:tblHeader")) is None:
        trPr.append(OxmlElement("w:tblHeader"))


def set_cover_page_borders(section):
    sectPr = section._sectPr
    pgBorders = OxmlElement("w:pgBorders")
    pgBorders.set(qn("w:offsetFrom"), "page")
    for side in ("top", "left", "bottom", "right"):
        b = OxmlElement(f"w:{side}")
        b.set(qn("w:val"), "double")
        b.set(qn("w:sz"), "18")
        b.set(qn("w:space"), "24")
        b.set(qn("w:color"), "0D3B66")
        pgBorders.append(b)
    sectPr.append(pgBorders)


def clear_page_borders(section):
    sectPr = section._sectPr
    for old in sectPr.findall(qn("w:pgBorders")):
        sectPr.remove(old)


def set_page_numbering(section, fmt="decimal", start=None):
    sectPr = section._sectPr
    for old in sectPr.findall(qn("w:pgNumType")):
        sectPr.remove(old)
    pgNumType = OxmlElement("w:pgNumType")
    pgNumType.set(qn("w:fmt"), fmt)
    if start is not None:
        pgNumType.set(qn("w:start"), str(start))
    sectPr.append(pgNumType)


def add_field(paragraph, field_text, font_size=10, italic=False, color_rgb=RGBColor(100, 100, 100)):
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


def configure_section_geometry(section, top=2.5, bottom=2.5, left=3.0, right=2.0):
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(top)
    section.bottom_margin = Cm(bottom)
    section.left_margin = Cm(left)
    section.right_margin = Cm(right)
    section.header_distance = Cm(1.25)
    section.footer_distance = Cm(1.25)


def setup_styles_and_settings(doc):
    # Enable automatic field update on open
    settings_el = doc.settings.element
    if settings_el.find(qn("w:updateFields")) is None:
        uf = OxmlElement("w:updateFields")
        uf.set(qn("w:val"), "true")
        settings_el.append(uf)

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(13)
    normal.paragraph_format.line_spacing = 1.35
    normal.paragraph_format.space_after = Pt(6)
    rPr = normal.element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rFonts.set(qn(attr), "Times New Roman")

    heading_specs = [
        ("Heading 1", 16, True, False, RGBColor(0x0D, 0x3B, 0x66), 14, 8),
        ("Heading 2", 14, True, False, RGBColor(0x1D, 0x4E, 0x89), 10, 6),
        ("Heading 3", 13, True, True, RGBColor(0x1E, 0x29, 0x3B), 8, 4),
    ]
    for style_name, sz, bld, itl, col, sb, sa in heading_specs:
        st = doc.styles[style_name]
        st.font.name = "Times New Roman"
        st.font.size = Pt(sz)
        st.font.bold = bld
        st.font.italic = itl
        st.font.color.rgb = col
        st.paragraph_format.space_before = Pt(sb)
        st.paragraph_format.space_after = Pt(sa)
        st.paragraph_format.keep_with_next = True
        st.paragraph_format.line_spacing = 1.25
        hrPr = st.element.get_or_add_rPr()
        hrFonts = hrPr.find(qn("w:rFonts"))
        if hrFonts is None:
            hrFonts = OxmlElement("w:rFonts")
            hrPr.insert(0, hrFonts)
        for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            hrFonts.set(qn(attr), "Times New Roman")


def add_heading_custom(doc, text, level=1):
    p = doc.add_heading(text, level=level)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.keep_with_next = True
    cols = {
        1: RGBColor(0x0D, 0x3B, 0x66),
        2: RGBColor(0x1D, 0x4E, 0x89),
        3: RGBColor(0x1E, 0x29, 0x3B),
    }
    sizes = {1: 16, 2: 14, 3: 13}
    for r in p.runs:
        set_run_font(r, size_pt=sizes[level], bold=True, italic=(level == 3), color_rgb=cols[level])
    return p


def add_body_para(doc, text, bold_prefix=None, justify=True, indent=True):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY if justify else WD_ALIGN_PARAGRAPH.LEFT
    if indent:
        p.paragraph_format.first_line_indent = Cm(0.8)
    p.paragraph_format.line_spacing = 1.35
    p.paragraph_format.space_after = Pt(6)
    if bold_prefix:
        r_pre = p.add_run(bold_prefix)
        set_run_font(r_pre, size_pt=13, bold=True)
    r = p.add_run(text)
    set_run_font(r, size_pt=13, bold=False)
    return p


def add_bullet_para(doc, bold_prefix, text):
    p = doc.add_paragraph(style="List Bullet")
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.3
    p.paragraph_format.space_after = Pt(4)
    if bold_prefix:
        r_pre = p.add_run(bold_prefix)
        set_run_font(r_pre, size_pt=13, bold=True)
    r = p.add_run(text)
    set_run_font(r, size_pt=13, bold=False)
    return p


def add_styled_table(doc, headers, rows, caption_text=None, col_widths=None, center_cols=None):
    if caption_text:
        p_cap = doc.add_paragraph()
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.space_before = Pt(8)
        p_cap.paragraph_format.space_after = Pt(4)
        p_cap.paragraph_format.keep_with_next = True
        r_cap = p_cap.add_run(caption_text)
        set_run_font(r_cap, size_pt=12, bold=True, color_rgb=RGBColor(0x0D, 0x3B, 0x66))

    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False

    hdr_row = table.rows[0]
    set_row_header(hdr_row)
    set_row_cant_split(hdr_row)
    for idx, h_text in enumerate(headers):
        cell = hdr_row.cells[idx]
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_shading(cell, "0D3B66")
        set_cell_margins(cell, top=100, bottom=100, left=100, right=100)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.1
        r = p.add_run(h_text)
        set_run_font(r, size_pt=11, bold=True, color_rgb=RGBColor(255, 255, 255))

    center_set = set(center_cols) if center_cols is not None else {0}
    for r_idx, row_data in enumerate(rows):
        row = table.rows[r_idx + 1]
        set_row_cant_split(row)
        bg_color = "F4F7FB" if r_idx % 2 == 1 else "FFFFFF"
        for c_idx, val in enumerate(row_data):
            cell = row.cells[c_idx]
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_shading(cell, bg_color)
            set_cell_margins(cell, top=80, bottom=80, left=100, right=100)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if c_idx in center_set else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.15
            r = p.add_run(str(val))
            set_run_font(r, size_pt=11, bold=(c_idx == 0))

    if col_widths:
        tblPr = table._tbl.tblPr
        tblLayout = OxmlElement("w:tblLayout")
        tblLayout.set(qn("w:type"), "fixed")
        tblPr.append(tblLayout)
        for idx, w in enumerate(col_widths):
            table.columns[idx].width = Cm(w)
        for row in table.rows:
            for idx, w in enumerate(col_widths):
                row.cells[idx].width = Cm(w)

    p_sp = doc.add_paragraph()
    p_sp.paragraph_format.space_after = Pt(3)
    p_sp.paragraph_format.space_before = Pt(0)
    return table


def add_figure_with_caption(doc, img_filename, caption_text, width_inches=5.9, folder=ASSETS_DIR):
    img_path = os.path.join(folder, img_filename)
    assert os.path.exists(img_path), f"LỖI CHÍ MẠNG: Tập tin ảnh không tồn tại: {img_path}"

    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(8)
    p_img.paragraph_format.space_after = Pt(3)
    p_img.paragraph_format.keep_with_next = True
    run_img = p_img.add_run()
    run_img.add_picture(img_path, width=Inches(width_inches))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_after = Pt(10)
    r_cap = p_cap.add_run(caption_text)
    set_run_font(r_cap, size_pt=11.5, bold=True, italic=True, color_rgb=RGBColor(0x1E, 0x29, 0x3B))


def insert_toc_field(doc):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(8)

    r_begin = p.add_run()
    set_run_font(r_begin, size_pt=12)
    fld1 = OxmlElement("w:fldChar")
    fld1.set(qn("w:fldCharType"), "begin")
    fld1.set(qn("w:dirty"), "true")
    r_begin._r.append(fld1)

    r_instr = p.add_run()
    set_run_font(r_instr, size_pt=12)
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = ' TOC \\o "1-3" \\h \\z \\u '
    r_instr._r.append(instr)

    r_sep = p.add_run()
    set_run_font(r_sep, size_pt=12)
    fld2 = OxmlElement("w:fldChar")
    fld2.set(qn("w:fldCharType"), "separate")
    r_sep._r.append(fld2)

    r_ph = p.add_run("Đang tự động cập nhật Mục lục từ các đề mục Heading 1–3...")
    set_run_font(r_ph, size_pt=12, italic=True, color_rgb=RGBColor(100, 116, 139))

    r_end = p.add_run()
    set_run_font(r_end, size_pt=12)
    fld3 = OxmlElement("w:fldChar")
    fld3.set(qn("w:fldCharType"), "end")
    r_end._r.append(fld3)


def set_paragraph_bottom_border(paragraph, color_hex="94A3B8", sz="4"):
    pPr = paragraph._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), sz)
    bottom.set(qn("w:space"), "4")
    bottom.set(qn("w:color"), color_hex)
    pBdr.append(bottom)
    pPr.append(pBdr)


def build_complete_word_report():
    print("=" * 78)
    print("  XÂY DỰNG BÁO CÁO ĐỒ ÁN CUỐI KỲ (.DOCX) CHUẨN ĐH BÁCH KHOA - ĐH ĐÀ NẴNG")
    print("=" * 78)

    doc = Document()
    setup_styles_and_settings(doc)

    # =========================================================================
    # SECTION 1: TRANG BÌA (KHUNG VIỀN ĐÔI CHUẨN ĐHBK - ĐHĐN, KHÔNG SỐ TRANG)
    # =========================================================================
    sec1 = doc.sections[0]
    configure_section_geometry(sec1, top=2.0, bottom=2.0, left=2.5, right=2.0)
    set_cover_page_borders(sec1)
    sec1.header.is_linked_to_previous = False
    sec1.footer.is_linked_to_previous = False

    p_uni = doc.add_paragraph()
    p_uni.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_uni.paragraph_format.space_after = Pt(2)
    p_uni.paragraph_format.line_spacing = 1.15
    for line_txt, sz, bld in [
        ("ĐẠI HỌC ĐÀ NẴNG\n", 13.5, True),
        ("TRƯỜNG ĐẠI HỌC BÁCH KHOA\n", 14.5, True),
        ("KHOA CÔNG NGHỆ THÔNG TIN\n", 14, True),
    ]:
        r = p_uni.add_run(line_txt)
        set_run_font(r, size_pt=sz, bold=bld, color_rgb=RGBColor(0x0D, 0x3B, 0x66))

    p_contact = doc.add_paragraph()
    p_contact.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_contact.paragraph_format.space_after = Pt(4)
    p_contact.paragraph_format.line_spacing = 1.15
    r_ct = p_contact.add_run(
        "Tel. (+84.0236) 3736949, Fax. (84-511) 3842771\n"
        "Website: http://dut.udn.vn/khoacntt, E-mail: cntt@dut.udn.vn"
    )
    set_run_font(r_ct, size_pt=10.5, italic=True, color_rgb=RGBColor(71, 85, 105))

    p_sep = doc.add_paragraph()
    p_sep.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sep.paragraph_format.space_before = Pt(4)
    p_sep.paragraph_format.space_after = Pt(24)
    r_sep = p_sep.add_run("─────────────────────────")
    set_run_font(r_sep, size_pt=13, bold=True, color_rgb=RGBColor(0x0D, 0x3B, 0x66))

    p_type = doc.add_paragraph()
    p_type.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_type.paragraph_format.space_after = Pt(22)
    p_type.paragraph_format.line_spacing = 1.25
    r_tp1 = p_type.add_run("BÁO CÁO ĐỒ ÁN CUỐI KỲ\n")
    set_run_font(r_tp1, size_pt=16, bold=True, color_rgb=RGBColor(0x0D, 0x3B, 0x66))
    r_tp2 = p_type.add_run("HỌC PHẦN: KIỂM THỬ XÂM NHẬP (PENETRATION TESTING)")
    set_run_font(r_tp2, size_pt=14.5, bold=True, color_rgb=RGBColor(0x1D, 0x4E, 0x89))

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(10)
    p_title.paragraph_format.space_after = Pt(24)
    p_title.paragraph_format.line_spacing = 1.3
    r_lbl = p_title.add_run("ĐỀ TÀI (NHÓM 4):\n\n")
    set_run_font(r_lbl, size_pt=13.5, bold=True, color_rgb=RGBColor(0x0F, 0x17, 0x2A))
    r_tit = p_title.add_run(
        "PHÁT HIỆN VÀ PHÂN LOẠI HÀNH VI MÃ ĐỘC BOTNET\n"
        "TRÊN THIẾT BỊ IoT SỬ DỤNG MACHINE LEARNING\n\n"
    )
    set_run_font(r_tit, size_pt=17.5, bold=True, color_rgb=RGBColor(0x99, 0x1B, 0x1B))
    r_sub = p_title.add_run(
        "(Nghiên cứu trên Bộ dữ liệu Stratosphere IoT-23 — Mirai, Hajime, Torii\n"
        "và Hệ thống Giả lập Phòng vệ AI NIDS/IPS 3 Bên Thời gian thực)"
    )
    set_run_font(r_sub, size_pt=12, italic=True, color_rgb=RGBColor(51, 65, 85))

    # Bảng thông tin sinh viên (tham khảo cấu trúc QML-DDoS)
    sv_table = doc.add_table(rows=3, cols=4)
    sv_table.style = "Table Grid"
    sv_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    sv_table.autofit = False
    sv_widths = [Cm(5.2), Cm(3.2), Cm(3.4), Cm(2.4)]
    sv_headers = ["Họ tên sinh viên", "Mã sinh viên", "Số điện thoại", "Nhóm"]
    sv_data = [
        ("Nguyễn Công Minh", "102230306", "0825385889", "Nhóm 4"),
        ("Ngô Văn Công", "102230284", "0775745371", "Nhóm 4"),
    ]
    for c_i, h in enumerate(sv_headers):
        cell = sv_table.rows[0].cells[c_i]
        cell.width = sv_widths[c_i]
        set_cell_shading(cell, "E2E8F0")
        set_cell_margins(cell, 70, 70, 90, 90)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(h)
        set_run_font(r, size_pt=12, bold=True, color_rgb=RGBColor(0x0D, 0x3B, 0x66))
    for r_i, row_vals in enumerate(sv_data):
        for c_i, v in enumerate(row_vals):
            cell = sv_table.rows[r_i + 1].cells[c_i]
            cell.width = sv_widths[c_i]
            set_cell_margins(cell, 70, 70, 90, 90)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if c_i == 0 else WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(v)
            set_run_font(r, size_pt=12, bold=(c_i == 0))

    p_gvhd = doc.add_paragraph()
    p_gvhd.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_gvhd.paragraph_format.space_before = Pt(28)
    p_gvhd.paragraph_format.space_after = Pt(6)
    r_g1 = p_gvhd.add_run("Giảng viên hướng dẫn: ")
    set_run_font(r_g1, size_pt=13, bold=True)
    r_g2 = p_gvhd.add_run("ThS. Nguyễn Thế Xuân Ly")
    set_run_font(r_g2, size_pt=13, bold=False)

    p_repo = doc.add_paragraph()
    p_repo.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_repo.paragraph_format.space_after = Pt(36)
    r_rp = p_repo.add_run("Kho mã nguồn: https://github.com/vcongggggg/iot-botnet-detection-ml")
    set_run_font(r_rp, size_pt=11, italic=True, color_rgb=RGBColor(71, 85, 105))

    p_date = doc.add_paragraph()
    p_date.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_date.paragraph_format.space_before = Pt(24)
    r_dt = p_date.add_run("Đà Nẵng, 11/2026")
    set_run_font(r_dt, size_pt=13, bold=True, color_rgb=RGBColor(0x0D, 0x3B, 0x66))

    # =========================================================================
    # SECTION 2: PHẦN TIỀN ĐỀ (MỤC LỤC TỰ ĐỘNG, VIẾT TẮT, HÌNH ẢNH, BẢNG BIỂU)
    # =========================================================================
    sec2 = doc.add_section(WD_SECTION.NEW_PAGE)
    configure_section_geometry(sec2)
    clear_page_borders(sec2)
    set_page_numbering(sec2, fmt="lowerRoman", start=1)
    sec2.header.is_linked_to_previous = False
    sec2.footer.is_linked_to_previous = False
    p_ft2 = sec2.footer.paragraphs[0]
    p_ft2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_field(p_ft2, "PAGE", font_size=11, italic=False, color_rgb=RGBColor(71, 85, 105))

    # MỤC LỤC TỰ ĐỘNG WORD
    p_toc_title = doc.add_paragraph()
    p_toc_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_toc_title.paragraph_format.space_before = Pt(6)
    p_toc_title.paragraph_format.space_after = Pt(12)
    r_tt = p_toc_title.add_run("MỤC LỤC")
    set_run_font(r_tt, size_pt=16, bold=True, color_rgb=RGBColor(0x0D, 0x3B, 0x66))
    insert_toc_field(doc)
    doc.add_page_break()

    # DANH MỤC CÁC TỪ VIẾT TẮT
    add_heading_custom(doc, "DANH MỤC CÁC TỪ VIẾT TẮT", level=1)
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
        ["TỪ VIẾT TẮT", "TIẾNG ANH", "TIẾNG VIỆT"],
        abbrev_rows,
        caption_text="Bảng 0.1: Danh mục 37 từ viết tắt sử dụng trong báo cáo",
        col_widths=[2.8, 6.4, 6.8],
        center_cols={0},
    )
    doc.add_page_break()

    # DANH MỤC HÌNH ẢNH (ĐÚNG MẪU SLIDE 5 FORM_BAOCAO)
    add_heading_custom(doc, "DANH MỤC HÌNH ẢNH", level=1)
    fig_list = [
        ("Hình 1.1", "Kiến trúc tổng thể hệ thống phòng vệ AI NIDS và mô hình giả lập 3 bên"),
        ("Hình 2.1", "Phân bố nhãn lớp Benign (8,74%) và Malicious (91,26%) trên 5.696.295 bản ghi IoT-23"),
        ("Hình 2.2", "Phân bố trạng thái kết nối Zeek (conn_state) theo nhãn Benign và Malicious"),
        ("Hình 2.3", "Phân bố giao thức tầng giao vận (TCP, UDP, ICMP) theo nhãn lưu lượng"),
        ("Hình 2.4", "Top 10 cổng đích bị Botnet tấn công nhiều nhất trong Stratosphere IoT-23"),
        ("Hình 2.5", "Phân bố thời lượng phiên kết nối (duration) thang log10 giữa Benign và Malicious"),
        ("Hình 2.6", "So sánh tải trọng truyền tải (orig_bytes và resp_bytes) giữa Benign và Malicious"),
        ("Hình 2.7", "Phân bố số lượng gói tin gửi từ nguồn (orig_pkts) minh họa quét cổng SYN 1 gói"),
        ("Hình 2.8", "Tỷ lệ phân bố các kịch bản và họ mã độc Botnet IoT trong dữ liệu mẫu"),
        ("Hình 2.9", "Ma trận tương quan Pearson và điểm Mutual Information trên 100.000 mẫu Train phân tầng"),
        ("Hình 2.10", "Bản đồ nhiệt tỷ lệ độc hại (%) theo cổng đích x conn_state trên toàn bộ Test Set (Benign S0 = 90,87%)"),
        ("Hình 2.11", "Hồ sơ đặc trưng lưu lượng (median thang symlog) của 6 lớp hành vi trên toàn bộ 4,55M Train"),
        ("Hình 2.12", "Tỷ lệ giá trị khuyết thiếu ('-') trong Zeek Conn-Log trên 4,55M luồng Train"),
        ("Hình 2.13", "Ma trận 11 kịch bản (scenario_tag) x 11 nhãn chi tiết (detailed-label) trên 5.696.295 bản ghi"),
        ("Hình 2.14", "Đường cong đánh đổi ngưỡng quyết định (0,01–0,95) trên 100.000 mẫu validation split lấy từ train (in-sample với deployed bundle)"),
        ("Hình 2.15", "Đối sánh F1-Score và thời gian huấn luyện 5 mô hình ML (benchmark_results.csv)"),
        ("Hình 2.16", "Đối sánh thời gian huấn luyện và thời gian suy luận Full Test Set của 5 mô hình ML"),
        ("Hình 2.17", "Ma trận nhầm lẫn của LightGBM Canonical trên 1.139.259 luồng kiểm thử độc lập"),
        ("Hình 2.18", "Đường cong ROC-AUC và PR-AUC của 5 mô hình trên toàn bộ 1.139.259 luồng Test"),
        ("Hình 2.19", "Xếp hạng mức độ đóng góp 12 đặc trưng theo Split Count thực tế trong LightGBM"),
        ("Hình 2.20", "Giải thích mức độ ảnh hưởng đặc trưng với Native TreeSHAP trên 10.000 mẫu Test phân tầng"),
        ("Hình 2.21", "Phân tích bất đối xứng lưu lượng gói tin gửi (orig_pkts) và nhận (resp_pkts)"),
        ("Hình 2.22", "Tỷ lệ phát hiện (Recall / TNR) của mô hình nhị phân theo từng họ mã độc"),
        ("Hình 2.23", "Ma trận nhầm lẫn chuẩn hóa của mô hình Multiclass LightGBM 6 lớp hành vi"),
        ("Hình 2.24", "Đối sánh True Retrain Ablation Study (F1-Score & PR-AUC) trên 1.139.259 luồng Test"),
        ("Hình 2.25", "Ma trận 4-Scenario Leave-One-Scenario-Out (LOSO) với Fixed 50k Benign Hold-out Pool"),
        ("Hình 2.26", "Đối sánh ROC-AUC và PR-AUC trên 6.495 luồng Torii thô (Deployed Overlap vs Strict OOD)"),
        ("Hình 3.1", "Ảnh chụp thực tế giao diện Quản trị viên Admin SOC Dashboard (Cổng 5000)"),
        ("Hình 3.2", "Ảnh chụp thực tế giao diện Thiết bị IoT Nạn nhân Victim Portal (Cổng 8088)"),
        ("Hình 3.3", "Ảnh chụp thực tế giao diện Kẻ tấn công Red Team Botnet Console (Cổng 9090)"),
        ("Hình 3.4", "Đối sánh 3 lớp phòng thủ (ML Trực tiếp vs ML + IP-Blacklist vs Hybrid-L2) qua 3 lượt reset sạch"),
    ]
    add_styled_table(
        doc,
        ["SỐ TT", "TIÊU ĐỀ HÌNH ẢNH"],
        fig_list,
        caption_text="Bảng 0.2: Danh mục 31 hình ảnh và biểu đồ khoa học 300 DPI",
        col_widths=[2.8, 13.2],
        center_cols={0},
    )
    doc.add_page_break()

    # DANH MỤC BẢNG BIỂU
    add_heading_custom(doc, "DANH MỤC BẢNG BIỂU", level=1)
    tbl_list = [
        ("Bảng 1.1", "Đối sánh đặc điểm kỹ thuật và dấu hiệu mạng của 3 họ Botnet: Mirai, Hajime, Torii"),
        ("Bảng 2.1", "Mô tả 23 trường dữ liệu nguyên bản trong Zeek Conn-Log (Stratosphere IoT-23)"),
        ("Bảng 2.2", "Thống kê phân bố nhãn sau chia tách phân tầng Stratified 80/20 (5.696.295 dòng)"),
        ("Bảng 2.3", "Kết quả đối sánh định lượng 5 thuật toán Machine Learning trên Full Test Set (1.139.259 dòng)"),
        ("Bảng 2.4", "Báo cáo phân loại chi tiết của LightGBM trên 1.139.259 luồng Test độc lập"),
        ("Bảng 2.5", "Bảng xếp hạng ROC-AUC và PR-AUC thực nghiệm của 5 mô hình trên Full Test Set (1.139.259 dòng)"),
        ("Bảng 2.6", "Đối sánh mức độ đóng góp 12 đặc trưng theo Split Count và Native TreeSHAP (10.000 mẫu Test)"),
        ("Bảng 2.7", "Tỷ lệ phát hiện (Recall / TNR) của mô hình nhị phân theo từng họ mã độc và kịch bản"),
        ("Bảng 2.8", "Kết quả đánh giá mô hình Multiclass LightGBM phân loại 6 lớp hành vi"),
        ("Bảng 2.9", "Kết quả phân tích độ nhạy đặc trưng bằng True Retrain Ablation trên 1.139.259 luồng Test"),
        ("Bảng 2.10", "Xếp hạng mức độ quan trọng đặc trưng theo Permutation Importance phân tầng (50.000 mẫu Test)"),
        ("Bảng 2.11", "Kết quả kiểm thử ngoài miền (4-Scenario LOSO & Torii Raw OOD) với Fixed 50k Benign Pool"),
        ("Bảng 3.1", "Cấu hình cổng dịch vụ và vai trò của 3 phân hệ trong hệ thống giả lập"),
        ("Bảng 3.2", "Kết quả kiểm thử thực chiến 5 kịch bản lưu lượng (ML Trực tiếp vs ML + IP-Blacklist vs Hybrid-L2)"),
    ]
    add_styled_table(
        doc,
        ["SỐ TT", "TIÊU ĐỀ BẢNG BIỂU"],
        tbl_list,
        caption_text="Bảng 0.3: Danh mục 14 bảng biểu số liệu và phân tích kỹ thuật",
        col_widths=[2.8, 13.2],
        center_cols={0},
    )

    # =========================================================================
    # SECTION 3: NỘI DUNG CHÍNH (SỐ TRANG Ả RẬP BẮT ĐẦU TỪ 1)
    # =========================================================================
    sec3 = doc.add_section(WD_SECTION.NEW_PAGE)
    configure_section_geometry(sec3)
    clear_page_borders(sec3)
    set_page_numbering(sec3, fmt="decimal", start=1)
    sec3.header.is_linked_to_previous = False
    sec3.footer.is_linked_to_previous = False

    p_hd3 = sec3.header.paragraphs[0]
    p_hd3.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    set_paragraph_bottom_border(p_hd3, color_hex="CBD5E1", sz="4")
    r_hd3 = p_hd3.add_run("Báo cáo Đồ án Cuối kỳ Học phần Kiểm thử Xâm nhập — Nhóm 4 (ĐH Bách Khoa - ĐH Đà Nẵng)")
    set_run_font(r_hd3, size_pt=9.5, italic=True, color_rgb=RGBColor(100, 116, 139))

    p_ft3 = sec3.footer.paragraphs[0]
    p_ft3.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r_ft_pre = p_ft3.add_run("Phát hiện & Phân loại Botnet IoT (IoT-23) | Trang ")
    set_run_font(r_ft_pre, size_pt=10, italic=True, color_rgb=RGBColor(100, 116, 139))
    add_field(p_ft3, "PAGE", font_size=10, italic=False, color_rgb=RGBColor(51, 65, 85))

    # =========================================================================
    # MỞ ĐẦU (5 MỤC CHUẨN SLIDE 6 FORM_BAOCAO)
    # =========================================================================
    add_heading_custom(doc, "MỞ ĐẦU", level=1)

    add_heading_custom(doc, "1. Tính cấp thiết và lý do chọn đề tài", level=2)
    add_body_para(
        doc,
        "Sự bùng nổ của hệ sinh thái Internet vạn vật (IoT) đã đưa hàng tỷ thiết bị như camera giám sát IP, "
        "bộ định tuyến gia đình, cảm biến công nghiệp và khóa cửa thông minh kết nối trực tiếp vào mạng toàn cầu. "
        "Tuy nhiên, do bị giới hạn chặt chẽ về chi phí phần cứng, bộ nhớ RAM và năng lượng, phần lớn thiết bị IoT "
        "thương mại thiếu các cơ chế bảo vệ cơ bản: sử dụng mật khẩu mặc định cứng (hard-coded credentials), "
        "mở dịch vụ quản trị từ xa không mã hóa (Telnet cổng 23/2323, SSH cổng 22, ADB cổng 5555) và chậm vá lỗi firmware."
    )
    add_body_para(
        doc,
        "Điểm yếu này đã biến thiết bị IoT thành mục tiêu lây nhiễm hàng đầu của các mạng máy tính ma (Botnet) "
        "như Mirai (gây bão DDoS vượt mức 1,2 Tbps), Hajime (mạng ngang hàng P2P không máy chủ điều khiển cố định) "
        "và Torii (backdoor đa kiến trúc có cơ chế ẩn mình bền vững). Các hệ thống phát hiện xâm nhập dựa trên chữ ký tĩnh "
        "(Signature-based IDS) dễ dàng bị qua mặt khi mã độc thay đổi payload hoặc dùng kết nối mã hóa. Ngược lại, hành vi "
        "giao tiếp mạng ở tầng giao vận và phiên kết nối (quét cổng SYN tốc độ cao, vét cạn mật khẩu, kết nối C&C định kỳ, "
        "bão gói tin DDoS) luôn để lại dấu ấn đặc trưng trong nhật ký luồng mạng (Zeek Conn-Log). Vì vậy, đề tài "
        "\"Phát hiện và phân loại hành vi mã độc Botnet trên thiết bị IoT sử dụng Machine Learning\" mang ý nghĩa "
        "cấp thiết cả về nghiên cứu học thuật lẫn thực hành kiểm thử xâm nhập."
    )

    add_heading_custom(doc, "2. Mục tiêu của đề tài", level=2)
    add_bullet_para(doc, "Phân tích lý thuyết và hành vi mã độc: ", "Làm rõ kiến trúc mạng IoT, bề mặt tấn công phổ biến và giải phẫu vòng đời hoạt động trên nhật ký Zeek Conn-Log của 3 họ Botnet tiêu biểu: Mirai, Hajime và Torii.")
    add_bullet_para(doc, "Xử lý toàn diện dữ liệu lớn chống rò rỉ: ", "Khai thác 100% tập dữ liệu trích xuất từ Stratosphere IoT-23 (5.696.295 bản ghi), áp dụng chia tách phân tầng Stratified 80/20 (4.557.036 dòng Train / 1.139.259 dòng Test độc lập) và loại bỏ hoàn toàn các trường định danh tĩnh gây học vẹt.")
    add_bullet_para(doc, "Đối sánh đa thuật toán và kiểm chứng nâng cao: ", "Thực nghiệm khách quan 5 thuật toán (Logistic Regression, Decision Tree, Random Forest, XGBoost, LightGBM), mở rộng phân loại đa lớp (6 lớp hành vi), giải thích bằng Native TreeSHAP, phân tích độ nhạy (True Retrain Ablation & Permutation Importance) và kiểm thử ngoài miền 4 kịch bản LOSO (Hakai, Muhstik, Mirai-Var, Torii) bằng PR-AUC.")
    add_bullet_para(doc, "Xây dựng hệ thống thực nghiệm 3 bên: ", "Triển khai mô hình giả lập Tấn công - Phòng thủ 3 phân hệ (Red Team Botnet Console cổng 9090, AI NIDS Admin SOC Dashboard cổng 5000 tích hợp Hybrid-L2 & Multiclass, Victim IoT Smart Camera cổng 8088 & Telnet 2323) hỗ trợ diễn tập trực tiếp trên 1 hoặc 2 máy tính qua mạng LAN/Wi-Fi.")

    add_heading_custom(doc, "3. Phạm vi và đối tượng nghiên cứu", level=2)
    add_bullet_para(doc, "Đối tượng nghiên cứu: ", "Siêu dữ liệu luồng mạng (Network Flow Metadata) trích xuất theo chuẩn Zeek conn.log từ bộ dữ liệu quốc tế Stratosphere IoT-23 (Czech Technical University, 2020) cùng lưu lượng mô phỏng các pha Botnet Kill-Chain.")
    add_bullet_para(doc, "Phạm vi nghiên cứu: ", "Tập trung vào bài toán phát hiện và phân loại xâm nhập tại cổng mạng biên (IoT Gateway NIDS/IPS) đối với 4 nhóm hành vi chính: Horizontal Port Scan, Telnet/SSH Credential Brute-Force, C&C Beaconing và DDoS SYN/UDP Flood. Hệ thống thực nghiệm Chương 3 được thiết kế dưới dạng Simulation Testbed trong môi trường phòng Lab, kèm cầu nối live_demo/live_pcap_bridge.py hỗ trợ đọc luồng Zeek conn.log thời gian thực.")

    add_heading_custom(doc, "4. Nội dung thực hiện của đề tài", level=2)
    add_body_para(
        doc,
        "Nhóm thực hiện tuần tự 4 khối công việc chính: (1) Hệ thống hóa cơ sở lý thuyết về an ninh IoT, Zeek Conn-Log "
        "và 5 thuật toán học máy; (2) Thiết kế pipeline tiền xử lý 12 đặc trưng hành vi chống rò rỉ dữ liệu (train_pipeline.py), "
        "huấn luyện và đánh giá 5 mô hình trên 5.696.295 dòng dữ liệu hợp nhất từ 11 file .labeled (tái lập qua scripts/build_combined_dataset.py); "
        "(3) Thực hiện kiểm định chuyên sâu (Native TreeSHAP, Multiclass 6 lớp, True Retrain Ablation, Permutation Importance, 4-Scenario LOSO OOD); "
        "và (4) Đóng gói hai mô hình LightGBM Binary (iot_nids_bundle.joblib) và Multiclass 6 lớp (iot_nids_multiclass_bundle.joblib) "
        "vào hệ thống phòng vệ 3 bên đa luồng thời gian thực kèm phòng tuyến Hybrid-L2."
    )

    add_heading_custom(doc, "5. Bố cục của báo cáo", level=2)
    add_body_para(doc, "Báo cáo gồm 3 chương chính, phần Mở đầu, Kết luận và Tài liệu tham khảo:")
    add_bullet_para(doc, "Chương 1 - Cơ sở lý thuyết: ", "Trình bày tổng quan đề tài, đặc thù bề mặt tấn công IoT, giải phẫu 3 họ Botnet (Mirai, Hajime, Torii), kiến trúc Zeek NIDS và nguyên lý 5 thuật toán học máy cùng bộ chỉ số đánh giá.")
    add_bullet_para(doc, "Chương 2 - Đề xuất mô hình và thực nghiệm: ", "Mô tả bộ dữ liệu Stratosphere IoT-23, quy trình tiền xử lý 12 đặc trưng chống rò rỉ (Option A), EDA chuyên sâu, kết quả đối sánh 5 mô hình trên Full Test Set và các phân tích nâng cao (SHAP, Multiclass, True Retrain Ablation, Permutation Importance, 4-Scenario LOSO OOD & PR-AUC).")
    add_bullet_para(doc, "Chương 3 - Xây dựng hệ thống phát hiện và phân loại mã độc Botnet IoT: ", "Trình bày môi trường công nghệ, kiến trúc 3 phân hệ bảo mật (ThreadingHTTPServer, X-SOC-Token, chống XSS, Hybrid-L2, Multiclass), các chức năng cho Admin/User/Red Team và kết quả kiểm thử thực chiến 3 lớp (ML Trực tiếp, ML + IP-Blacklist và Hybrid-L2).")

    doc.add_page_break()

    # =========================================================================
    # CHƯƠNG 1: CƠ SỞ LÝ THUYẾT
    # =========================================================================
    add_heading_custom(doc, "CHƯƠNG 1: CƠ SỞ LÝ THUYẾT", level=1)

    add_heading_custom(doc, "1.1. Giới thiệu về đề tài", level=2)
    add_body_para(
        doc,
        "Trong hoạt động kiểm thử xâm nhập (Penetration Testing) và vận hành an ninh mạng hiện đại, "
        "việc bảo vệ thiết bị IoT gặp trở ngại lớn vì phần lớn thiết bị đầu cuối sử dụng hệ điều hành nhúng rút gọn "
        "(như Embedded Linux, BusyBox) với vài chục MB bộ nhớ RAM, không đủ tài nguyên cài đặt phần mềm phòng chống mã độc "
        "tại đầu cuối (EDR/Antivirus). Do đó, hướng tiếp cận thực tế nhất là đặt Hệ thống Phát hiện và Ngăn chặn Xâm nhập "
        "Mạng tích hợp Học máy (AI NIDS/IPS) tại cổng mạng biên (IoT Gateway / Router) để giám sát toàn bộ lưu lượng ra vào."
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
        "và tầng ứng dụng/đám mây (Application Layer). Qua khảo sát thực tế kiểm thử xâm nhập, bề mặt tấn công trọng yếu nằm ở các dịch vụ mở mặc định:"
    )
    add_bullet_para(doc, "Dịch vụ Telnet (TCP 23, 2323) và SSH (TCP 22): ", "Hàng loạt camera IP và router gia dụng vẫn giữ tài khoản quản trị mặc định (root:vizxv, admin:admin, root:xc3511) mà không ép buộc người dùng đổi mật khẩu lần đầu.")
    add_bullet_para(doc, "Giao thức quản trị từ xa TR-069 / CWMP (TCP 7547) và HTTP/UPnP (TCP 80, 8080, 37215): ", "Thường tồn tại lỗ hổng tiêm lệnh hệ thống (Command Injection) hoặc vượt qua cơ chế xác thực (Authentication Bypass).")
    add_bullet_para(doc, "Giao diện gỡ lỗi Android Debug Bridge - ADB (TCP 5555): ", "Bị mở công khai trên nhiều đầu thu kỹ thuật số và Smart TV, cho phép kẻ tấn công nạp trực tiếp tập tin nhị phân độc hại.")

    add_heading_custom(doc, "1.2.2. Giải phẫu hành vi 3 họ mã độc Botnet IoT: Mirai, Hajime và Torii", level=3)
    add_body_para(
        doc,
        "Ba họ mã độc Mirai, Hajime và Torii trong bộ dữ liệu Stratosphere IoT-23 đại diện cho ba thế hệ kiến trúc Botnet khác biệt rõ nét về phương thức điều khiển và dấu vết lưu lượng:"
    )
    add_bullet_para(
        doc,
        "1. Mirai (2016 — Kiến trúc C&C tập trung): ",
        "Sử dụng module Scanner thực hiện quét SYN ngang (Horizontal Port Scan) trên dải IPv4 nhắm vào cổng 23 và 2323. "
        "Khi thấy cổng mở, module Brute-Forcer dò 62 cặp mật khẩu mặc định, báo về máy chủ Loader để tải nhị phân tương ứng kiến trúc CPU (ARM, MIPS, x86) và nhận lệnh tấn công DDoS (SYN, UDP, ACK, HTTP Flood) từ máy chủ C&C tập trung."
    )
    add_bullet_para(
        doc,
        "2. Hajime (Cuối 2016 — Kiến trúc ngang hàng P2P): ",
        "Loại bỏ máy chủ C&C tập trung bằng mạng ngang hàng sử dụng BitTorrent DHT qua UDP/TCP động. "
        "Hajime quét Telnet 23/2323 và khai thác các cổng 5358, 7547; sau khi lây nhiễm thường khóa các cổng dịch vụ để ngăn mã độc khác (như Mirai) tái chiếm thiết bị."
    )
    add_bullet_para(
        doc,
        "3. Torii (2018 — Backdoor ẩn mình bền vững): ",
        "Không tập trung vào quét cổng ồ ạt hay DDoS gây chú ý như Mirai/Hajime. Torii thiết lập nhiều cơ chế khởi chạy bền vững "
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
        "Công cụ giám sát mạng Zeek (trước đây gọi là Bro) tổng hợp các gói tin thuộc cùng một phiên giao tiếp 5-tuple "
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
    add_bullet_para(doc, "1. Logistic Regression: ", "Mô hình tuyến tính dùng hàm Sigmoid P(y=1|x) = 1 / (1 + exp(-(w^T*x + b))) làm đường cơ sở (baseline). Tốc độ nhanh nhưng bị hạn chế trước các ranh giới phi tuyến giữa cổng đích và cờ TCP.")
    add_bullet_para(doc, "2. Decision Tree (CART): ", "Phân tách không gian đặc trưng theo ngưỡng tối ưu hóa độ thuần khiết Gini. Khớp tốt với ranh giới phi tuyến của dữ liệu mạng nhưng một cây đơn dễ bị quá khớp (Overfitting) với dữ liệu nhiễu.")
    add_bullet_para(doc, "3. Random Forest: ", "Kết hợp nhiều cây quyết định độc lập theo cơ chế Bagging (lấy mẫu có hoàn lại và chọn ngẫu nhiên tập con đặc trưng) giúp giảm phương sai, đổi lại chi phí huấn luyện và bộ nhớ cao hơn.")
    add_bullet_para(doc, "4. XGBoost (Histogram Tree): ", "Xây dựng chuỗi cây Boosting tuần tự tối thiểu hóa hàm mất mát đạo hàm bậc hai kèm điều chuẩn L1/L2, dùng thuật toán phân thùng histogram để tăng tốc trên tập dữ liệu triệu dòng.")
    add_bullet_para(doc, "5. LightGBM (Leaf-wise GBDT): ", "Phát triển cây theo chiến lược Leaf-wise (chọn nút lá giảm mất mát nhiều nhất) kết hợp phân thùng histogram, tối ưu thời gian huấn luyện và bộ nhớ cho dữ liệu quy mô lớn.")
    add_body_para(
        doc,
        "Về hệ thống chỉ số đánh giá: Ngoài Accuracy, Precision, Recall, F1-Score và ROC-AUC, báo cáo đặc biệt sử dụng "
        "PR-AUC (Precision-Recall Area Under Curve) và Macro F1-Score trong bài toán mất cân bằng lớp cực đoan (91,26% Malicious / 8,74% Benign, "
        "hoặc 99,54% Benign / 0,46% Torii ở kiểm thử OOD). Nguyên nhân là ROC-AUC có thể đạt giá trị rất cao (trên 0,96) ngay cả khi "
        "mô hình bỏ sót hoàn toàn lớp thiểu số nếu số lượng mẫu âm tính áp đảo tuyệt đối, trong khi PR-AUC phản ánh trung thực độ suy giảm ở lớp thiểu số."
    )

    add_heading_custom(doc, "1.3. Kết chương 1", level=2)
    add_body_para(
        doc,
        "Chương 1 đã trình bày bối cảnh an ninh IoT, phân tích cơ chế vận hành của 3 họ Botnet Mirai, Hajime, Torii trên cấu trúc "
        "nhật ký Zeek Conn-Log, đồng thời hệ thống hóa 5 thuật toán học máy và lý do sử dụng bộ chỉ số bổ sung PR-AUC cho dữ liệu mất cân bằng. "
        "Đây là nền tảng trực tiếp để xây dựng quy trình tiền xử lý và thiết kế thực nghiệm trong Chương 2."
    )

    doc.add_page_break()

    # =========================================================================
    # CHƯƠNG 2: ĐỀ XUẤT MÔ HÌNH VÀ THỰC NGHIỆM
    # =========================================================================
    add_heading_custom(doc, "CHƯƠNG 2: ĐỀ XUẤT MÔ HÌNH VÀ THỰC NGHIỆM", level=1)

    add_heading_custom(doc, "2.1. Giới thiệu bài toán và Bộ dữ liệu chuẩn Stratosphere IoT-23", level=2)
    add_body_para(
        doc,
        "Bài toán cốt lõi là xây dựng bộ phân loại f(x_i) -> y_i thuộc {0: Benign, 1: Malicious} trên các vector đặc trưng luồng mạng "
        "thu thập từ Stratosphere IoT-23 Malware Dataset (CTU Prague, 2020), đồng thời mở rộng đánh giá sang bài toán phân loại đa lớp "
        "(6 lớp hành vi: Benign, PortScan, DDoS, C&C Generic, Attack/BruteForce, Torii C&C). "
        "Tập dữ liệu hợp nhất thực nghiệm trong dự án gồm tổng cộng 5.696.295 bản ghi Zeek conn.log (tệp IoT23_Diverse_Combined_1GB.csv, 872,4 MB)."
    )

    add_figure_with_caption(
        doc,
        "fig2_class_distribution.png",
        "Hình 2.1: Phân bố nhãn lớp Benign (8,74%) và Malicious (91,26%) trên 5.696.295 bản ghi IoT-23",
        width_inches=5.8,
    )

    iot23_features_rows = [
        ("1", "ts", "Float", "Thời điểm khởi tạo phiên (Unix Timestamp)", "Loại bỏ (tránh học vẹt theo mốc thời gian)"),
        ("2", "uid", "String", "Mã định danh duy nhất của phiên trong Zeek", "Loại bỏ (ID ngẫu nhiên không mang hành vi)"),
        ("3", "id.orig_h", "String", "Địa chỉ IP nguồn", "Loại bỏ khi train (tránh phụ thuộc IP phòng Lab)"),
        ("4", "id.orig_p", "Integer", "Cổng nguồn (Source Port)", "Giữ lại — Đặc trưng số học (Top 2 Split Count: 281)"),
        ("5", "id.resp_h", "String", "Địa chỉ IP đích", "Loại bỏ khi train (tránh học vẹt IP đích)"),
        ("6", "id.resp_p", "Integer", "Cổng đích (Destination Port)", "Giữ lại — Đặc trưng số học (Top 1 Split Count: 1.522 & SHAP: 1,8130)"),
        ("7", "proto", "Categorical", "Giao thức tầng giao vận (tcp, udp, icmp)", "Giữ lại — Mã hóa OrdinalEncoder(unknown_value=-1) (Top 2 SHAP: 1,7338)"),
        ("8", "service", "Categorical", "Dịch vụ tầng ứng dụng nhận diện được", "Loại bỏ (>98,8% khuyết '-' trên Benign & 99,8% trên Malicious)"),
        ("9", "duration", "Float", "Thời lượng kết nối (giây)", "Giữ lại — Đặc trưng số học (Split Count: 207)"),
        ("10", "orig_bytes", "Integer", "Số byte tải trọng gửi từ nguồn", "Giữ lại — Đặc trưng số học"),
        ("11", "resp_bytes", "Integer", "Số byte tải trọng phản hồi từ đích", "Giữ lại — Đặc trưng số học"),
        ("12", "conn_state", "Categorical", "Trạng thái kết nối Zeek (S0, SF, REJ...)", "Giữ lại — Mã hóa OrdinalEncoder(unknown_value=-1) (Split Count: 217)"),
        ("13", "local_orig", "Boolean", "Cờ nguồn nội bộ", "Loại bỏ (100% giá trị rỗng '-')"),
        ("14", "local_resp", "Boolean", "Cờ đích nội bộ", "Loại bỏ (100% giá trị rỗng '-')"),
        ("15", "missed_bytes", "Integer", "Số byte thất thoát khi bắt gói", "Loại bỏ (phụ thuộc phần cứng capture)"),
        ("16", "history", "Categorical", "Chuỗi lịch sử cờ TCP (S, ShADadFf...)", "Giữ lại — Mã hóa OrdinalEncoder(unknown_value=-1) (Top 4 SHAP: 0,4791)"),
        ("17", "orig_pkts", "Integer", "Số gói tin gửi từ nguồn", "Giữ lại — Đặc trưng số học"),
        ("18", "orig_ip_bytes", "Integer", "Tổng byte IP (kèm header) từ nguồn", "Giữ lại — Đặc trưng số học (Top 3 SHAP: 0,4972)"),
        ("19", "resp_pkts", "Integer", "Số gói tin phản hồi từ đích", "Giữ lại — Đặc trưng số học"),
        ("20", "resp_ip_bytes", "Integer", "Tổng byte IP phản hồi từ đích", "Giữ lại — Đặc trưng số học"),
        ("21", "tunnel_parents", "Set[String]", "UID của phiên đóng gói đường hầm (nếu có)", "Loại bỏ (không dùng làm đặc trưng hành vi)"),
        ("22", "label", "Target", "Nhãn gốc Benign / Malicious", "Biến mục tiêu y nhị phân (0 / 1)"),
        ("23", "detailed-label", "Target", "Nhãn chi tiết họ mã độc / hành vi", "Biến mục tiêu y đa lớp (6 lớp)"),
    ]
    add_styled_table(
        doc,
        ["TT", "Tên trường", "Kiểu", "Ý nghĩa trong Zeek Conn-Log", "Quyết định xử lý trong Pipeline ML"],
        iot23_features_rows,
        caption_text="Bảng 2.1: Mô tả 23 trường dữ liệu nguyên bản trong Zeek Conn-Log (Stratosphere IoT-23)",
        col_widths=[1.0, 2.6, 2.0, 5.2, 5.2],
        center_cols={0},
    )

    add_heading_custom(doc, "2.2. Đề xuất quy trình tiền xử lý, trích xuất 12 đặc trưng và EDA chuyên sâu", level=2)
    add_body_para(
        doc,
        "Để khắc phục tình trạng chia tập Train/Test theo từng file kịch bản rời rạc khiến tập Train thiếu nhãn Benign, "
        "script scripts/build_combined_dataset.py tái lập tập hợp nhất IoT23_Diverse_Combined_1GB.csv từ 11 file Zeek .labeled gốc, "
        "sau đó scripts/split_iot23.py thực hiện chia tách phân tầng Stratified 80/20 với random_state=42 (Bảng 2.2): "
        "Train Set gồm 4.557.036 luồng (4.158.670 Malicious — 91,26%; 398.366 Benign — 8,74%) và Test Set độc lập gồm 1.139.259 luồng "
        "(1.039.667 Malicious — 91,26%; 99.592 Benign — 8,74%). Pipeline Option A chuẩn hóa chống rò rỉ dữ liệu (train_pipeline.py) "
        "giữ lại đúng 12 đặc trưng hành vi: 9 đặc trưng số học (id.orig_p, id.resp_p, duration, orig_bytes, resp_bytes, orig_pkts, "
        "orig_ip_bytes, resp_pkts, resp_ip_bytes) và 3 đặc trưng phân loại (proto, conn_state, history), chuyển các giá trị khuyết '-' hoặc '(empty)' sang 0.0 (float32)."
    )
    add_body_para(
        doc,
        "Điểm mấu chốt trong quy chuẩn Anti-Leakage Option A: OrdinalEncoder(handle_unknown=\"use_encoded_value\", unknown_value=-1) "
        "được fit DUY NHẤT trên tập Train (proto: 3 lớp, conn_state: 13 lớp, history: 230 lớp) để xử lý an toàn mọi giá trị lạ ngoài miền mà không chạm vào Test Set; "
        "còn StandardScaler được fit DUY NHẤT trên 9 cột số học của tập Train (scaler.mean_.shape == (9,)) và chỉ cấp cho mô hình tuyến tính Logistic Regression, "
        "trong khi 4 mô hình cây (Decision Tree, Random Forest, XGBoost, LightGBM) nhận trực tiếp ma trận [raw_9, encoded_3] dạng np.float32."
    )

    split_stats_rows = [
        ("Tập Huấn luyện (train_set.csv — 80%)", "4.557.036", "4.158.670 (91,26%)", "398.366 (8,74%)", "739,7 MB"),
        ("Tập Kiểm thử độc lập (test_set.csv — 20%)", "1.139.259", "1.039.667 (91,26%)", "99.592 (8,74%)", "184,9 MB"),
        ("TỔNG DỮ LIỆU HỢP NHẤT (100%)", "5.696.295", "5.198.337 (91,26%)", "497.958 (8,74%)", "924,6 MB"),
    ]
    add_styled_table(
        doc,
        ["Tập dữ liệu", "Tổng bản ghi", "Malicious (Nhãn 1)", "Benign (Nhãn 0)", "Dung lượng đĩa"],
        split_stats_rows,
        caption_text="Bảng 2.2: Thống kê phân bố nhãn sau chia tách phân tầng Stratified 80/20 (5.696.295 dòng)",
        col_widths=[4.8, 2.6, 3.2, 3.0, 2.4],
        center_cols={1, 2, 3, 4},
    )

    add_body_para(
        doc,
        "Phân tích khám phá dữ liệu (EDA) cơ bản (Hình 2.2 đến Hình 2.8) và EDA chuyên sâu toàn tập (Hình 2.9 đến Hình 2.14) chỉ ra các đặc tính cốt lõi của Stratosphere IoT-23: "
        "(1) Lưu lượng tấn công tập trung vào quét cổng Telnet 23/2323, SSH 22, HTTP 80/8080 với thời lượng phiên 0 giây và 1–2 gói tin SYN; "
        "(2) Trên toàn bộ 1.139.259 dòng của Test Set (Hình 2.10), tỷ lệ lưu lượng Benign mang trạng thái conn_state = S0 thực tế lên tới 90,87% "
        "(chủ yếu các truy vấn UDP cổng 53, 123 hoặc kết nối IoT timeout), chứng minh không thể dùng luật tĩnh lọc S0 mà mô hình bắt buộc phải kết hợp cổng đích (id.resp_p), giao thức (proto) và dung lượng byte; "
        "(3) Phân tích tương quan và Mutual Information trên 100.000 mẫu Train phân tầng (Hình 2.9) cho thấy id.resp_p (MI = 0,290) và id.orig_p (MI = 0,246) mang quan hệ phi tuyến áp đảo; "
        "(4) Hồ sơ trung vị 6 lớp hành vi trên 4,55 triệu luồng Train thang symlog (Hình 2.11) phơi bày sự đối lập giữa PortScan (duration = 0,00s, orig_pkts = 2,00, orig_ip_bytes = 120,00 B) "
        "với Torii C&C (duration = 2,64s, orig_pkts = 3,00, orig_ip_bytes = 180,00 B) và Attack/BruteForce (duration = 3,41s, orig_pkts = 14,00, orig_ip_bytes = 1.273,00 B, resp_bytes = 1.601,00 B); "
        "(5) Kiểm tra tỷ lệ khuyết thiếu '-' (Hình 2.12) xác nhận service (98,8% Benign / 99,8% Malicious), local_orig và local_resp (100,0%) bị khuyết gần như tuyệt đối nên bị loại bỏ hoàn toàn; "
        "(6) Ma trận 11 kịch bản x 11 nhãn chi tiết trên 5.696.295 dòng (Hình 2.13) cho thấy mất cân bằng kép nghiêm trọng khi >90% mẫu Malicious là PortScan còn Torii chỉ có tổng cộng 30 luồng; "
        "và (7) Đường cong đánh đổi ngưỡng 0,01–0,95 trên 100.000 mẫu validation split lấy từ train (in-sample với deployed bundle, Hình 2.14) cho thấy tại ngưỡng mặc định 0,50, LightGBM đạt F1 > 99,99% với FPR cực thấp, "
        "trong khi vùng ngưỡng thấp (<0,047) giúp tăng độ nhạy OOD nhưng đánh đổi bằng tăng báo động giả."
    )

    add_figure_with_caption(doc, "fig3_conn_state_analysis.png", "Hình 2.2: Phân bố trạng thái kết nối Zeek (conn_state) theo nhãn Benign và Malicious", width_inches=5.7)
    add_figure_with_caption(doc, "fig09_protocol_distribution.png", "Hình 2.3: Phân bố giao thức tầng giao vận (TCP, UDP, ICMP) theo nhãn lưu lượng", width_inches=5.6)
    add_figure_with_caption(doc, "fig10_top_ports.png", "Hình 2.4: Top 10 cổng đích bị Botnet tấn công nhiều nhất trong Stratosphere IoT-23", width_inches=5.8)
    add_figure_with_caption(doc, "fig11_duration_distribution.png", "Hình 2.5: Phân bố thời lượng phiên kết nối (duration) thang log10 giữa Benign và Malicious", width_inches=5.7)
    add_figure_with_caption(doc, "fig12_bytes_distribution.png", "Hình 2.6: So sánh tải trọng truyền tải (orig_bytes và resp_bytes) giữa Benign và Malicious", width_inches=6.0)
    add_figure_with_caption(doc, "fig13_packets_distribution.png", "Hình 2.7: Phân bố số lượng gói tin gửi từ nguồn (orig_pkts) minh họa quét cổng SYN 1 gói", width_inches=5.7)
    add_figure_with_caption(doc, "fig14_botnet_family_breakdown.png", "Hình 2.8: Tỷ lệ phân bố các kịch bản và họ mã độc Botnet IoT trong dữ liệu mẫu", width_inches=5.8)
    add_figure_with_caption(doc, "fig17_correlation_mi_eda.png", "Hình 2.9: Ma trận tương quan Pearson và điểm Mutual Information trên 100.000 mẫu Train phân tầng", width_inches=6.0)
    add_figure_with_caption(doc, "fig18_port_connstate_heatmap.png", "Hình 2.10: Bản đồ nhiệt tỷ lệ độc hại (%) theo cổng đích x conn_state trên toàn bộ Test Set (Benign S0 = 90,87%)", width_inches=5.8)
    add_figure_with_caption(doc, "fig19_attack_class_profiles.png", "Hình 2.11: Hồ sơ đặc trưng lưu lượng (median thang symlog) của 6 lớp hành vi trên toàn bộ 4,55M Train", width_inches=6.0)
    add_figure_with_caption(doc, "fig20_missing_pattern_eda.png", "Hình 2.12: Tỷ lệ giá trị khuyết thiếu ('-') trong Zeek Conn-Log trên 4,55M luồng Train", width_inches=5.7)
    add_figure_with_caption(doc, "fig21_scenario_sublabel_matrix.png", "Hình 2.13: Ma trận 11 kịch bản (scenario_tag) x 11 nhãn chi tiết (detailed-label) trên 5.696.295 bản ghi", width_inches=5.9)
    add_figure_with_caption(doc, "fig22_threshold_tuning_pr.png", "Hình 2.14: Đường cong đánh đổi ngưỡng quyết định (0,01–0,95) trên 100.000 mẫu validation split lấy từ train (in-sample với deployed bundle)", width_inches=5.8)

    add_heading_custom(doc, "2.3. Kịch bản thực nghiệm và Thiết lập môi trường huấn luyện", level=2)
    add_body_para(
        doc,
        "Toàn bộ thực nghiệm được chuẩn hóa theo quy trình Option A (train_pipeline.py) trên Python 3.12 (LightGBM, XGBoost, Scikit-Learn):"
    )
    add_bullet_para(
        doc,
        "Kịch bản 1 — Huấn luyện và đối sánh chuẩn hóa trên toàn tập (train_pipeline.py): ",
        "Huấn luyện trực tiếp cả 5 mô hình trên toàn bộ 4.557.036 dòng của train_set.csv và đánh giá công bằng trên toàn bộ 1.139.259 dòng của test_set.csv "
        "(0% rò rỉ dữ liệu; OrdinalEncoder & StandardScaler chỉ fit trên Train). Bộ siêu tham số chuẩn hóa: Logistic Regression (max_iter=200), "
        "Decision Tree (max_depth=12), Random Forest (n_estimators=25, max_depth=12), XGBoost (n_estimators=100, max_depth=6, learning_rate=0.1, tree_method='hist') "
        "và LightGBM (n_estimators=100, max_depth=6, learning_rate=0.1). Script xuất đồng thời gói nhị phân iot_nids_bundle.joblib và gói đa lớp 6 hành vi iot_nids_multiclass_bundle.joblib."
    )
    add_bullet_para(
        doc,
        "Kịch bản 2 — Đánh giá chuyên sâu và kiểm định ngoài miền (scripts/): ",
        "Bao gồm scripts/compute_roc.py (ROC-AUC và PR-AUC cho cả 5 mô hình trên toàn bộ 1.139.259 dòng Test), scripts/evaluate_shap.py (Native TreeSHAP trên 10.000 mẫu phân tầng), "
        "scripts/evaluate_multiclass.py (Per-family Recall & Multiclass 6 lớp), scripts/evaluate_ablation.py (True Retrain Ablation trên 1,14M Test & Permutation Importance 50k phân tầng) "
        "và scripts/evaluate_ood.py (Clean 4-Scenario LOSO OOD với Fixed 50k Benign Hold-out Pool từ test_set.csv)."
    )

    add_heading_custom(doc, "2.4. Kết quả thực nghiệm và Đối sánh 5 mô hình Machine Learning", level=2)
    add_body_para(
        doc,
        "Bảng 2.3, Hình 2.15 và Hình 2.16 tổng hợp kết quả đo đạc thực tế ghi nhận trong tệp benchmark_results.csv khi chạy train_pipeline.py "
        "(huấn luyện trên 4.557.036 dòng Train và suy luận đánh giá trực tiếp trên toàn bộ 1.139.259 dòng Test Set):"
    )

    benchmark_rows = [
        ("1", "Logistic Regression", "98,85%", "99,30%", "99,44%", "99,37%", "77,98s", "0,091s"),
        ("2", "Decision Tree (CART)", "99,99%", "99,99%", "100,00%", "99,9959%", "55,93s", "0,140s"),
        ("3", "Random Forest", "99,89%", "99,89%", "100,00%", "99,94%", "70,61s", "0,662s"),
        ("4", "XGBoost (Hist)", "99,98%", "99,98%", "100,00%", "99,99%", "27,58s", "1,009s"),
        ("5", "LightGBM (Đề xuất)", "99,99%", "99,99%", "100,00%", "99,9955%", "20,30s", "1,525s"),
    ]
    add_styled_table(
        doc,
        ["TT", "Mô hình ML", "Accuracy", "Precision", "Recall", "F1-Score", "Train", "Infer (1,14M)"],
        benchmark_rows,
        caption_text="Bảng 2.3: Kết quả đối sánh định lượng 5 thuật toán Machine Learning trên Full Test Set (1.139.259 dòng)",
        col_widths=[0.8, 3.6, 1.9, 1.9, 1.8, 2.0, 1.8, 2.2],
        center_cols={0, 2, 3, 4, 5, 6, 7},
    )

    add_figure_with_caption(doc, "fig5_model_benchmark.png", "Hình 2.15: Đối sánh F1-Score và thời gian huấn luyện 5 mô hình ML (benchmark_results.csv)", width_inches=6.0)
    add_figure_with_caption(doc, "fig16_time_comparison.png", "Hình 2.16: Đối sánh thời gian huấn luyện và thời gian suy luận Full Test Set của 5 mô hình ML", width_inches=6.0)

    add_body_para(
        doc,
        "Nhận xét đối sánh: Trong nhóm các mô hình cây phi tuyến đạt Accuracy >= 99,89%, LightGBM có thời gian huấn luyện nhanh nhất "
        "(20,30 giây trên 4,55 triệu dòng — nhanh gấp 2,76 lần Decision Tree 55,93 giây, 3,48 lần Random Forest 70,61 giây, 1,36 lần XGBoost 27,58 giây và 3,84 lần Logistic Regression 77,98 giây), "
        "đồng thời đạt F1-Score 99,9955% (tương đương Decision Tree 99,9959%) nhưng sử dụng cơ chế ensemble 100 cây boosting chống quá khớp tốt hơn cây đơn lẻ. "
        "Ở chế độ suy luận batch trên toàn bộ 1.139.259 luồng của test_set.csv, LightGBM chỉ mất 1,525 giây (tương đương ~0,00134 ms/luồng, ~747.000 luồng/giây); "
        "còn khi suy luận đơn luồng theo thời gian thực bằng LightGBM C++ Booster API (num_threads=1) trên hệ thống Gateway, độ trễ chuẩn đo được đạt 0,0906 ms/luồng (trung bình 1.000 lần — nguồn: Notebook 02)."
    )

    test_report_rows = [
        ("Benign (Nhãn 0)", "0,9999 (99,99%)", "0,9992 (99,92%)", "0,9995 (99,95%)", "99.592"),
        ("Malicious (Nhãn 1)", "0,9999 (99,9922%)", "1,0000 (99,9987%)", "1,0000 (99,9955%)", "1.039.667"),
        ("Macro Average", "0,9999 (99,99%)", "0,9996 (99,96%)", "0,9997 (99,97%)", "1.139.259"),
        ("Weighted Average", "0,9999 (99,99%)", "0,9999 (99,99%)", "0,9999 (99,99%)", "1.139.259"),
    ]
    add_styled_table(
        doc,
        ["Lớp phân loại", "Precision", "Recall", "F1-Score", "Số mẫu (Support)"],
        test_report_rows,
        caption_text="Bảng 2.4: Báo cáo phân loại chi tiết của LightGBM trên 1.139.259 luồng Test độc lập",
        col_widths=[4.0, 3.1, 3.1, 3.1, 2.7],
        center_cols={1, 2, 3, 4},
    )

    add_body_para(
        doc,
        "Ma trận nhầm lẫn trên 1.139.259 luồng Test độc lập (Hình 2.17) ghi nhận: True Positives = 1.039.654 / 1.039.667 "
        "(Recall = 99,9987%, Precision = 99,9922%, F1 = 99,9955%, chỉ bỏ sót FN = 13 luồng) và True Negatives = 99.511 / 99.592 "
        "(TNR = 99,92%, chỉ có FP = 81 luồng báo động giả, tương ứng FPR = 0,08%)."
    )
    add_figure_with_caption(doc, "fig6_confusion_matrix.png", "Hình 2.17: Ma trận nhầm lẫn của LightGBM Canonical trên 1.139.259 luồng kiểm thử độc lập", width_inches=5.5)

    add_body_para(
        doc,
        "Bảng 2.5 và Hình 2.18 trình bày chỉ số ROC-AUC và PR-AUC trích xuất từ roc_auc_results.csv (chạy bằng scripts/compute_roc.py "
        "trên toàn bộ 1.139.259 luồng của test_set.csv, với 4 mô hình đối chứng được huấn luyện đầy đủ trên 4.557.036 dòng Train giống hệt LightGBM). "
        "Kết quả chứng minh LightGBM đạt hiệu năng phân tách xác suất cao nhất ở cả hai đường cong: ROC-AUC = 0,999992 và PR-AUC = 0,999999."
    )

    auc_table_rows = [
        ("1", "Logistic Regression", "0,992799", "0,998782", "Ranh giới tuyến tính kém tách biệt ở vùng giao thoa"),
        ("2", "Decision Tree (CART)", "0,999772", "0,999956", "Biên phân tách bậc thang từ cây đơn lẻ"),
        ("3", "Random Forest", "0,999969", "0,999997", "Xếp thứ 2 nhờ trung bình hóa 25 cây Bagging"),
        ("4", "XGBoost (Hist)", "0,999949", "0,999995", "Rất cao, xấp xỉ ngưỡng tối ưu"),
        ("5", "LightGBM (Đề xuất)", "0,999992", "0,999999", "Dẫn đầu tuyệt đối cả ROC-AUC lẫn PR-AUC trên 1,14M Test"),
    ]
    add_styled_table(
        doc,
        ["TT", "Mô hình ML", "ROC-AUC", "PR-AUC", "Nhận xét trên Full Test Set (1.139.259 dòng)"],
        auc_table_rows,
        caption_text="Bảng 2.5: Bảng xếp hạng ROC-AUC và PR-AUC thực nghiệm của 5 mô hình trên Full Test Set (1.139.259 dòng)",
        col_widths=[1.0, 3.6, 2.2, 2.2, 7.0],
        center_cols={0, 2, 3},
    )
    add_figure_with_caption(doc, "fig15_roc_curves.png", "Hình 2.18: Đường cong ROC-AUC và PR-AUC của 5 mô hình trên toàn bộ 1.139.259 luồng Test", width_inches=5.9)

    add_heading_custom(doc, "2.5. Đánh giá chuyên sâu: Feature Importance & SHAP, Đa lớp, Ablation và Kiểm thử LOSO OOD", level=2)

    add_heading_custom(doc, "2.5.1. Giải mã đóng góp đặc trưng qua Split Count và Native TreeSHAP", level=3)
    add_body_para(
        doc,
        "Kiểm tra đồng thời tần suất tách nút (Split Count) từ iot_nids_bundle.joblib (tổng 2.998 splits trên 100 cây, Hình 2.19) "
        "và giá trị Native TreeSHAP trung bình tuyệt đối |SHAP| trên 10.000 mẫu Test phân tầng từ scripts/evaluate_shap.py (Bảng 2.6, Hình 2.20) "
        "cho thấy sự hội tụ rõ nét ở nhóm đặc trưng dẫn đầu: cổng đích id.resp_p đứng số 1 ở cả Split Count (1.522 splits, ~50,8%) lẫn SHAP (1,8130), "
        "theo sau ở chiều SHAP là giao thức proto (1,7338), dung lượng IP gửi đi orig_ip_bytes (0,4972) và lịch sử cờ TCP history (0,4791). "
        "Phân tích bất đối xứng gói tin (Hình 2.21) củng cố kết quả này khi lưu lượng quét Botnet có số gói gửi áp đảo không kèm phản hồi."
    )

    fi_shap_rows = [
        ("1", "id.resp_p", "1.522", "1,8130", "Cổng đích dịch vụ (Telnet 23/2323, SSH 22, HTTP 80/8080)"),
        ("2", "proto", "87", "1,7338", "Giao thức tầng giao vận (TCP/UDP/ICMP) tác động mạnh tới log-odds"),
        ("3", "orig_ip_bytes", "203", "0,4972", "Tổng byte IP từ nguồn (nhận diện gói thăm dò 40/60 byte)"),
        ("4", "history", "180", "0,4791", "Chuỗi lịch sử cờ TCP (S, ShADadFf...)"),
        ("5", "id.orig_p", "281", "0,0481", "Cổng nguồn (dùng nhiều ở các nút lá sâu trong cây)"),
        ("6", "orig_bytes", "35", "0,0412", "Số byte tải trọng ứng dụng gửi từ nguồn"),
        ("7", "duration", "207", "0,0317", "Thời lượng kết nối phiên mạng (s)"),
        ("8", "conn_state", "217", "0,0161", "Trạng thái kết nối Zeek (S0, SF, REJ...)"),
        ("9", "orig_pkts", "81", "0,0122", "Số gói tin gửi từ nguồn"),
        ("10", "resp_pkts", "70", "0,0077", "Số gói tin phản hồi từ đích"),
        ("11", "resp_ip_bytes", "65", "0,0031", "Tổng byte IP phản hồi từ đích"),
        ("12", "resp_bytes", "50", "0,0009", "Số byte tải trọng phản hồi từ đích"),
    ]
    add_styled_table(
        doc,
        ["Hạng SHAP", "Đặc trưng", "Split Count", "Mean |SHAP|", "Vai trò phân biệt hành vi"],
        fi_shap_rows,
        caption_text="Bảng 2.6: Đối sánh mức độ đóng góp 12 đặc trưng theo Split Count và Native TreeSHAP (10.000 mẫu Test)",
        col_widths=[1.8, 2.8, 2.2, 2.4, 6.8],
        center_cols={0, 2, 3},
    )

    add_figure_with_caption(doc, "fig4_feature_importance.png", "Hình 2.19: Xếp hạng mức độ đóng góp 12 đặc trưng theo Split Count thực tế trong LightGBM", width_inches=5.8)
    add_figure_with_caption(doc, "fig24_shap_summary.png", "Hình 2.20: Giải thích mức độ ảnh hưởng đặc trưng với Native TreeSHAP trên 10.000 mẫu Test phân tầng", width_inches=5.8)
    add_figure_with_caption(doc, "fig7_traffic_asymmetry.png", "Hình 2.21: Phân tích bất đối xứng lưu lượng gói tin gửi (orig_pkts) và nhận (resp_pkts)", width_inches=5.8)

    add_heading_custom(doc, "2.5.2. Đánh giá Recall theo họ mã độc và Mô hình Đa lớp 6 lớp (Multiclass LightGBM)", level=3)
    add_body_para(
        doc,
        "Các chỉ số tổng hợp trên toàn tập Test (Accuracy 99,99%) bị chi phối mạnh bởi lớp đa số PortScan (chiếm >90% mẫu độc hại). "
        "Khi dùng scripts/evaluate_multiclass.py phân rã kết quả của mô hình nhị phân trên 1.139.259 luồng Test theo từng họ mã độc (Bảng 2.7, Hình 2.22), "
        "một điểm yếu quan trọng lộ ra: mô hình đạt 100,00% trên PortScan (1.032.154/1.032.157), 99,97% trên DDoS (2.960/2.961), 99,97% trên C&C Generic (3.059/3.060), "
        "99,60% trên Attack/BruteForce (1.481/1.487) và 99,92% TNR trên Benign (99.511/99.592, FPR = 0,08%), "
        "nhưng bỏ sót hoàn toàn các mẫu Torii (C&C) trong tập Test (0/2 mẫu, Recall = 0,00%) do cỡ mẫu quá hiếm."
    )

    per_family_rows = [
        ("Benign (Lưu lượng sạch)", "99.592", "99.511", "99,92% (TNR)", "Tỷ lệ báo động giả FPR = 0,08% (81 mẫu FP)"),
        ("PortScan (Mirai/Hajime)", "1.032.157", "1.032.154", "100,00%", "Chính xác 99,9997% nhờ tổ hợp cổng đích, S0 và volume"),
        ("DDoS (SYN/UDP Flood)", "2.961", "2.960", "99,97%", "Bắt chính xác nhờ bất thường lưu lượng gói tin"),
        ("C&C (Generic)", "3.060", "3.059", "99,97%", "Phát hiện tốt kết nối IRC / C&C phổ biến"),
        ("Attack / BruteForce", "1.487", "1.481", "99,60%", "Nhận diện luồng dò mật khẩu cổng 22/23"),
        ("Torii (C&C)", "2", "0", "0,00%", "Bị bỏ sót hoàn toàn (FN = 2) do quá hiếm trong tập Train (28 dòng)"),
    ]
    add_styled_table(
        doc,
        ["Họ mã độc / Hành vi", "Số mẫu Test", "Đoán đúng", "Recall / TNR", "Nhận xét kỹ thuật"],
        per_family_rows,
        caption_text="Bảng 2.7: Tỷ lệ phát hiện (Recall / TNR) của mô hình nhị phân theo từng họ mã độc và kịch bản",
        col_widths=[3.6, 2.2, 2.2, 2.6, 5.4],
        center_cols={1, 2, 3},
    )

    add_body_para(
        doc,
        "Để phân loại chi tiết 6 lớp hành vi và khắc phục mất cân bằng lớp, mô hình Multiclass LightGBM (iot_nids_multiclass_bundle.joblib) "
        "sử dụng trọng số phạt nghịch đảo tần suất (inverse-frequency sample_weight) đã được huấn luyện trên 4.557.036 dòng và kiểm định trên 1.139.259 dòng Test (Bảng 2.8, Hình 2.23). "
        "Mô hình đa lớp đạt Overall Accuracy (Weighted) = 99,94% và Macro Average F1 = 97,95% (Macro Precision = 96,69%, Macro Recall = 99,36%); "
        "riêng lớp C&C (Generic) đạt Precision 84,33%, Recall 96,70%, F1 = 90,09% do một phần luồng C&C giao thoa hành vi với Attack/BruteForce. "
        "Với lớp Torii (C&C), mô hình đa lớp bắt trúng 2/2 mẫu trên tập Test (100,00%), tuy nhiên nhóm lưu ý cỡ mẫu N = 2 quá nhỏ để kết luận khả năng tổng quát hóa ngoài miền — nội dung này được kiểm chứng độc lập ở mục 2.5.4."
    )

    multiclass_rows = [
        ("Attack / BruteForce", "95,86%", "99,60%", "97,69%", "1.487"),
        ("Benign", "99,97%", "99,94%", "99,96%", "99.592"),
        ("C&C (Generic)", "84,33%", "96,70%", "90,09%", "3.060"),
        ("DDoS", "100,00%", "99,97%", "99,98%", "2.961"),
        ("PortScan", "99,99%", "99,94%", "99,97%", "1.032.157"),
        ("Torii (C&C)", "100,00%", "100,00%", "100,00%", "2 (Cỡ mẫu rất nhỏ)"),
        ("Macro Average", "96,69%", "99,36%", "97,95%", "1.139.259"),
        ("Weighted / Overall Acc", "—", "—", "99,94% (Acc)", "1.139.259"),
    ]
    add_styled_table(
        doc,
        ["Lớp hành vi", "Precision", "Recall", "F1-Score", "Số mẫu Test"],
        multiclass_rows,
        caption_text="Bảng 2.8: Kết quả đánh giá mô hình Multiclass LightGBM phân loại 6 lớp hành vi",
        col_widths=[4.0, 2.8, 2.8, 2.8, 3.6],
        center_cols={1, 2, 3, 4},
    )

    add_figure_with_caption(doc, "per_family_recall.png", "Hình 2.22: Tỷ lệ phát hiện (Recall / TNR) của mô hình nhị phân theo từng họ mã độc", width_inches=5.8, folder=SLIDE_FIG_DIR)
    add_figure_with_caption(doc, "figure_multiclass_confusion_matrix.png", "Hình 2.23: Ma trận nhầm lẫn chuẩn hóa của mô hình Multiclass LightGBM 6 lớp hành vi", width_inches=5.5)

    add_heading_custom(doc, "2.5.3. Phân tích độ nhạy đặc trưng bằng True Retrain Ablation và Permutation Importance", level=3)
    add_body_para(
        doc,
        "Thay vì phương pháp gán 0 tại thời điểm suy luận vốn dễ làm sai lệch nhánh mã hóa danh mục, scripts/evaluate_ablation.py thực hiện True Retrain Ablation: "
        "loại bỏ hoàn toàn từng nhóm đặc trưng và huấn luyện lại mô hình LightGBM từ đầu trên tập Train, sau đó đánh giá trên toàn bộ 1.139.259 luồng Test (Bảng 2.9, Hình 2.24). "
        "Kết quả cho thấy nhóm cổng (id.resp_p & id.orig_p) gây sụt giảm hiệu năng lớn nhất khi loại bỏ (F1 giảm -0,4400% xuống 99,5554%, PR-AUC giảm từ 0,999999 xuống 0,999258), "
        "trong khi khi loại bỏ từng nhóm khác (Flow Volume, Categorical Group, history, duration), mô hình tái huấn luyện vẫn bù đắp được phần lớn thông tin nhờ các đặc trưng tương quan còn lại."
    )

    ablation_rows = [
        ("Baseline (Đủ 12 đặc trưng)", "Không loại", "99,9917%", "99,9922%", "99,9987%", "99,9955%", "0,999999", "0,0000%"),
        ("Drop Both Ports (còn 10)", "id.resp_p, id.orig_p", "99,1850%", "99,1180%", "99,9967%", "99,5554%", "0,999258", "-0,4400%"),
        ("Drop Flow Volume (còn 6)", "6 cột bytes & pkts", "99,9867%", "99,9869%", "99,9985%", "99,9927%", "0,999999", "-0,0028%"),
        ("Drop Categorical Group (còn 9)", "proto, conn_state, history", "99,9900%", "99,9905%", "99,9986%", "99,9945%", "0,999999", "-0,0010%"),
        ("Drop Connection History (còn 11)", "history", "99,9912%", "99,9910%", "99,9994%", "99,9952%", "0,999999", "-0,0003%"),
        ("Drop Flow Duration (còn 11)", "duration", "99,9924%", "99,9926%", "99,9990%", "99,9958%", "0,999999", "+0,0003%"),
    ]
    add_styled_table(
        doc,
        ["Kịch bản True Retrain", "Đặc trưng bị loại", "Acc", "Prec", "Rec", "F1-Score", "PR-AUC", "Delta F1"],
        ablation_rows,
        caption_text="Bảng 2.9: Kết quả phân tích độ nhạy đặc trưng bằng True Retrain Ablation trên 1.139.259 luồng Test",
        col_widths=[3.6, 2.7, 1.5, 1.5, 1.5, 1.7, 1.7, 1.8],
        center_cols={2, 3, 4, 5, 6, 7},
    )
    add_figure_with_caption(doc, "figure_ablation_study.png", "Hình 2.24: Đối sánh True Retrain Ablation Study (F1-Score & PR-AUC) trên 1.139.259 luồng Test", width_inches=5.8)

    add_body_para(
        doc,
        "Song song với True Retrain Ablation, phép đo Permutation Importance (hoán vị ngẫu nhiên từng cột lặp 3 lần trên 50.000 mẫu Test phân tầng, "
        "tệp permutation_importance_results.csv — Bảng 2.10) đo mức suy giảm độ chính xác trực tiếp của mô hình đã đóng gói khi phá vỡ từng đặc trưng. "
        "id.resp_p tiếp tục dẫn đầu tuyệt đối với mức sụt giảm 0,1320 ± 0,0003 (gấp gần 7 lần đặc trưng đứng thứ hai là proto với 0,0190 ± 0,0002), "
        "khẳng định một lần nữa rủi ro phụ thuộc vào phân phối cổng đích quen thuộc nếu không có phòng tuyến bổ trợ ngoài miền."
    )

    perm_rows = [
        ("1", "id.resp_p", "0,1320", "± 0,0003", "Cổng đích dịch vụ (Ảnh hưởng lớn nhất khi bị nhiễu)"),
        ("2", "proto", "0,0190", "± 0,0002", "Giao thức tầng giao vận"),
        ("3", "orig_bytes", "0,0062", "± 0,0001", "Byte tải trọng gửi từ nguồn"),
        ("4", "history", "0,0048", "± 0,0002", "Chuỗi cờ trạng thái TCP"),
        ("5", "orig_ip_bytes", "0,0032", "± 0,0001", "Tổng byte IP gửi từ nguồn"),
        ("6", "id.orig_p", "0,0009", "± 0,00005", "Cổng nguồn"),
        ("7", "conn_state", "0,0008", "± 0,0000", "Trạng thái kết nối Zeek"),
        ("8–12", "resp_ip_bytes, duration, resp_pkts, resp_bytes, orig_pkts", "≤ 0,00004", "≤ 0,00001", "Ảnh hưởng biên nhỏ khi các đặc trưng khác còn nguyên"),
    ]
    add_styled_table(
        doc,
        ["Hạng", "Đặc trưng", "Importance Mean", "Độ lệch chuẩn", "Ghi chú đánh giá"],
        perm_rows,
        caption_text="Bảng 2.10: Xếp hạng mức độ quan trọng đặc trưng theo Permutation Importance phân tầng (50.000 mẫu Test)",
        col_widths=[1.4, 4.4, 2.6, 2.4, 5.2],
        center_cols={0, 2, 3},
    )

    add_heading_custom(doc, "2.5.4. Kiểm thử ngoài miền (4-Scenario LOSO OOD) và sự trung thực của PR-AUC", level=3)
    add_body_para(
        doc,
        "Để đánh giá khách quan khả năng khái quát hóa khi gặp họ Botnet chưa từng thấy trong lúc huấn luyện (Zero-Day / OOD) mà hoàn toàn không bị rò rỉ dữ liệu kiểm thử, "
        "scripts/evaluate_ood.py thiết lập quy chuẩn Clean 4-Scenario Leave-One-Scenario-Out (LOSO): cố định một tập Hold-out Benign Pool gồm 50.000 mẫu Benign "
        "rút 100% từ test_set.csv (random_state=42, 0% giao cắt với Train); với mỗi kịch bản mục tiêu (Hakai, Muhstik, Mirai-Var, Torii), tập Fold Train chỉ lấy từ train_set.csv "
        "sau khi loại bỏ sạch kịch bản đó, và fit mới OrdinalEncoder(unknown_value=-1) chỉ trên Fold Train. Ngoài ra, mô hình Deployed Bundle (có 28/30 mẫu Torii trong Train) "
        "và Strict OOD Torii (0 mẫu Torii trong Train) được đối chiếu thêm trên 6.495 luồng gốc của Capture-20-1 & 21-1 (30 Torii + 6.465 Benign). Toàn bộ kết quả từ ood_evaluation_results.csv được trình bày ở Bảng 2.11, Hình 2.25 và Hình 2.26."
    )

    ood_rows = [
        ("LOSO_Hakai (Train 4.548.655 | 1.601/50k)", "96,85%", "0,00%", "0,00% (0/1.601)", "0,00%", "0,00004", "0,0202", "0,054%", "100,00%"),
        ("LOSO_Muhstik (Train 4.437.068 | 29.159/50k)", "93,97%", "98,76%", "84,70% (24.699/29.159)", "91,19%", "0,9595", "0,9480", "0,62%", "15,30%"),
        ("LOSO_Mirai-Var (Train 4.538.607 | 4.339/50k)", "91,98%", "35,59%", "0,48% (21/4.339)", "0,95%", "0,8187", "0,2840", "0,076%", "99,52%"),
        ("LOSO_Torii (Train 4.551.801 | 30/50k)", "99,85%", "0,00%", "0,00% (0/30)", "0,00%", "0,9783", "0,0191", "0,09%", "100,00%"),
        ("Torii Raw — Deployed Bundle (Overlap 28/30)", "99,71%", "100,00%", "36,67% (11/30)", "53,66%", "1,0000", "1,0000", "0,00%", "63,33%"),
        ("Torii Raw — Strict OOD (0 Torii in Train)", "99,54%", "0,00%", "0,00% (0/30)", "0,00%", "0,9998", "0,9432", "0,00%", "100,00%"),
    ]
    add_styled_table(
        doc,
        ["Kịch bản kiểm thử OOD", "Acc", "Prec", "Recall", "F1", "ROC", "PR-AUC", "FPR", "FNR"],
        ood_rows,
        caption_text="Bảng 2.11: Kết quả kiểm thử ngoài miền (4-Scenario LOSO & Torii Raw OOD) với Fixed 50k Benign Pool",
        col_widths=[4.4, 1.3, 1.3, 2.4, 1.3, 1.4, 1.4, 1.2, 1.3],
        center_cols={1, 2, 3, 4, 5, 6, 7, 8},
    )

    add_body_para(
        doc,
        "Phát hiện khoa học quan trọng từ thực nghiệm LOSO OOD (Bảng 2.11): "
        "(1) Khi họ Botnet mới có cấu trúc hành vi tương đồng với dữ liệu đã học (như Muhstik với các dòng quét/brute-force), mô hình vẫn tổng quát hóa tốt (Recall = 84,70%, F1 = 91,19%, PR-AUC = 0,9480); "
        "(2) Ngược lại, khi vắng hoàn toàn các họ mang chữ ký cổng/hành vi khác biệt (LOSO_Hakai: F1 = 0,00%, PR-AUC = 0,0202; LOSO_Mirai-Var: Recall = 0,48%, F1 = 0,95%, PR-AUC = 0,2840; LOSO_Torii: Recall = 0,00%, PR-AUC = 0,0191), "
        "mô hình nhị phân bị tụt giảm nghiêm trọng dù Accuracy vẫn đạt 91,98%–99,85% và ROC-AUC trên Torii đạt tới 0,9783 — minh chứng trực diện cho cái bẫy của Accuracy và ROC-AUC trên tập mất cân bằng cực đoan, "
        "trong khi PR-AUC phản ánh trung thực mức độ sụt giảm. "
        "Cụ thể với LOSO_Hakai (ROC-AUC = 0,00004), toàn bộ 1.601/1.601 (100%) luồng Hakai trong Test đều nhắm duy nhất cổng id.resp_p = 50 (tcp, S0, S) với 0,00% mã unknown (-1), nhưng trong 4.548.655 dòng fold train, cổng 50 chỉ xuất hiện 5 lần và 0/5 (0,00%) là Malicious (100% Benign); "
        "hệ quả là 1.601/1.601 (100%) mẫu Hakai rơi xuống P(mal) < 1e-5 (so với 4/50.000 ở Benign, trung vị 0,000036) dưới giá trị SHAP trung bình id.resp_p = -19,6929 và orig_ip_bytes = -5,1986; "
        "(3) Trên 6.495 luồng Torii thô, ngay cả Deployed Bundle (có giao thoa 28/30 mẫu Torii trong Train) cũng chỉ đạt Recall 11/30 (36,67%, F1 = 53,66%) tại ngưỡng 0,5, còn Strict OOD bỏ sót 30/30 mẫu (0,00%). "
        "Kết quả này là luận cứ thực nghiệm trực tiếp dẫn tới kiến trúc Phòng thủ Đa tầng Hybrid-L2 ở Chương 3."
    )
    add_figure_with_caption(doc, "fig23_loso_ood_matrix.png", "Hình 2.25: Ma trận 4-Scenario Leave-One-Scenario-Out (LOSO) với Fixed 50k Benign Hold-out Pool", width_inches=5.9)
    add_figure_with_caption(doc, "figure_ood_pr_roc_curve.png", "Hình 2.26: Đối sánh ROC-AUC và PR-AUC trên 6.495 luồng Torii thô (Deployed Overlap vs Strict OOD)", width_inches=6.0)

    add_heading_custom(doc, "2.6. Kết chương 2", level=2)
    add_body_para(
        doc,
        "Chương 2 đã hoàn thiện quy trình Option A chống rò rỉ dữ liệu (OrdinalEncoder unknown_value=-1 & StandardScaler shape (9,) chỉ fit trên Train) "
        "trên 5.696.295 luồng Stratosphere IoT-23, chọn LightGBM (Accuracy 99,99%, F1 = 99,9955%, ROC-AUC = 0,999992, PR-AUC = 0,999999, train nhanh nhất 20,30s, FPR = 0,08%), "
        "và công bố minh bạch giới hạn khái quát hóa ngoài miền qua Native TreeSHAP, Multiclass 6 lớp (Macro F1 = 97,95%), True Retrain Ablation, Permutation Importance và 4-Scenario LOSO OOD. "
        "Chương 3 trình bày cách tích hợp mô hình cùng tầng Hybrid-L2 vào hệ thống phòng vệ 3 bên thời gian thực."
    )

    doc.add_page_break()

    # =========================================================================
    # CHƯƠNG 3: XÂY DỰNG HỆ THỐNG PHÁT HIỆN VÀ PHÂN LOẠI MÃ ĐỘC BOTNET IoT
    # =========================================================================
    add_heading_custom(doc, "CHƯƠNG 3: XÂY DỰNG HỆ THỐNG PHÁT HIỆN VÀ PHÂN LOẠI MÃ ĐỘC BOTNET IoT", level=1)

    add_heading_custom(doc, "3.1. Giới thiệu về môi trường và công nghệ triển khai", level=2)
    add_body_para(
        doc,
        "Hệ thống kiểm thử thực nghiệm được xây dựng theo kiến trúc Simulation Testbed 3 Bên trong thư mục live_demo/ "
        "(khởi chạy bằng 1 cú nhấp chuột qua start_demo_3_ben.bat trên 1 laptop hoặc phân tán trên 2 laptop qua LAN/Wi-Fi), "
        "đồng thời tích hợp cầu nối live_demo/live_pcap_bridge.py hỗ trợ đọc nhật ký Zeek conn.log thực tế theo thời gian thực để đẩy vào /api/inspect_flow. "
        "Nền tảng sử dụng Python 3.12 (ThreadingHTTPServer đa luồng, socket, threading, joblib, LightGBM C++ Booster API, NumPy) và giao diện Web HTML5/CSS3/Fetch API "
        "cập nhật thời gian thực mỗi 1 giây. Bảng 3.1 thống nhất vai trò và cổng kết nối của cả 3 phân hệ."
    )

    arch_nodes_rows = [
        ("Bên 1: Kẻ tấn công (Red Team Console)", "live_demo/attacker_botnet_console.py", "TCP 9090 (Web UI & CLI --auto-demo)", "Kiểm thử viên xâm nhập (Red Team)", "Phát động 4 kịch bản tấn công Botnet + 1 luồng Benign đối chứng, kết nối TCP thật tới cổng Telnet 2323 của Victim"),
        ("Bên 2: Trạm gác AI NIDS (Admin SOC)", "live_demo/ai_nids_guardian_server.py", "TCP 5000 (SOC UI & REST API)", "Quản trị viên An ninh mạng (Admin)", "Nạp LightGBM Binary + Multiclass 6 lớp, suy luận C++ Booster (0,56–0,63 ms EMA), chạy Hybrid-L2, xác thực X-SOC-Token và chống XSS"),
        ("Bên 3: Thiết bị IoT Nạn nhân (Victim)", "live_demo/victim_iot_server.py", "TCP 8088 (Web UI) & TCP 2323 (Telnet)", "Người sử dụng cuối (User) & IoT Device", "Giả lập Camera DUT-SmartCam-Pro-X1, gửi telemetry hợp lệ định kỳ, mở Telnet 2323 và thực thi Fail-Closed 403/503"),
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
    add_bullet_para(doc, "2. Phân loại hành vi tích hợp Multiclass 6 lớp + Rule hậu xử lý: ", "Khi phát hiện Malicious, Guardian suy luận trực tiếp bằng mô hình Multiclass LightGBM 6 lớp (iot_nids_multiclass_bundle.joblib) kết hợp hàm classify_botnet_behavior() để gán nhãn hành vi cụ thể trên bảng Live Flow Stream.")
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

    add_heading_custom(doc, "3.3. Kết quả kiểm thử thực chiến 5 kịch bản tấn công - phòng thủ (ML Trực tiếp vs ML + IP-Blacklist vs Hybrid-L2)", level=2)
    add_body_para(
        doc,
        "Để đảm bảo tính khách quan 100%, script scripts/run_demo_and_capture.py thực hiện reset sạch toàn bộ nhật ký và Blacklist (/api/admin/clear_logs kèm clear_blacklist=True) "
        "trước mỗi lượt chạy, đo tách biệt 3 lượt ở chế độ không L2 và 3 lượt ở chế độ Hybrid-L2 (32 luồng/lượt: 28 tấn công + 4 sạch), không dùng bất kỳ cờ gợi ý nào, "
        "đồng thời tách bạch rõ 3 lớp phát hiện/chặn trong demo_results_summary.json: ML Trực tiếp (LightGBM), Hệ thống ML + IP-Blacklist (không L2) và Hybrid-L2 (Bảng 3.2, Hình 3.4)."
    )

    live_test_rows = [
        ("0", "Benign SmartHome Traffic", "443, 123, 53, 8088 (SF)", "0/4\n(0,0% FP)", "0/4\n(0,0% FP)", "0/4\n(0,0% FP)", "100% ALLOW hợp lệ ở cả 3 lớp"),
        ("1", "Mirai Port Scan (S0)", "23, 2323, 22, 80, 5555, 8080, 7547, 37215", "4/8\n(50,0%)", "8/8\n(100,0%)", "8/8\n(100,0%)", "ML bắt 4/8 cổng; gate IP-Blacklist re-block 4 luồng sau"),
        ("2", "Credential Brute-Force", "2323 x 6 (RSTO / ShADar)", "6/6\n(100,0%)", "6/6\n(100,0%)", "6/6\n(100,0%)", "ML chặn 6/6 + tự động đưa IP vào Blacklist"),
        ("3", "Torii C&C Reverse Shell", "4444 (x2), 6667, 8443 (SF, ShADadFf)", "1/4\n(25,0%)", "3/4\n(75,0%)", "4/4\n(100,0%)", "ML bắt cổng 6667; gate re-block 2 luồng sau; L2 chặn nốt 4444 đầu"),
        ("4", "Hajime DDoS SYN Flood", "80 x 10 (S0, orig_ip_bytes=4800)", "10/10\n(100,0%)", "10/10\n(100,0%)", "10/10\n(100,0%)", "ML chặn 10/10 + Multiclass phân loại DDoS"),
        ("TỔNG", "Tổng hợp 28 luồng tấn công", "5 kịch bản (3 lượt reset sạch)", "21/28\n(75,0%)", "27/28\n(96,4%)", "28/28\n(100,0%)", "0/4 FP; ML+BL: 21 ML + 6 re-block; Hybrid-L2: 21 ML + 1 L2 + 6 re-block"),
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
        "Đánh giá hiệu năng thực chiến: Bảng 3.2 tách bạch rõ ML Trực tiếp (LightGBM) đạt 21/28 (75,0%: 4/8 Mirai Scan, 6/6 Brute-Force, 1/4 Torii cổng 6667, 10/10 Hajime). "
        "Chế độ ML + IP-Blacklist (không L2) đạt 27/28 (96,4%: 21 ML + 6 gate re-block trên IP đã khóa gồm 4 cổng Mirai Scan sau & 2 luồng Torii sau cổng 4444/8443), vẫn lọt luồng Torii 4444 đầu tiên. "
        "Khi bật Hybrid-L2, tầng L2 chặn nốt luồng Torii 4444 đầu tiên (21 ML + 1 L2-only + 6 gate re-block), đạt 28/28 (100,0%) với 0/4 FP (0,0%). "
        "Guardian AI EMA đạt 0,56–0,63 ms qua các vòng đo; HTTP E2E /api/inspect_flow đạt mean 9,72 ms (P95 = 26,67 ms). "
        "Minh bạch khoa học: mức tăng hệ thống 24/28 -> 27/28 khi không retrain xuất phát từ việc chuẩn hóa kịch bản Torii sang hành vi thực tế (SF, ShADadFf, phiên dài) thay cấu hình S0/1-gói mâu thuẫn trước đó — không phải ML tự mạnh lên; năng lực OOD thật trên Torii vẫn là 11/30 (Deployed Bundle trùng lặp) và 0/30 (Strict OOD)."
    )
    add_figure_with_caption(doc, "demo_scenarios.png", "Hình 3.4: Đối sánh 3 lớp phòng thủ (ML Trực tiếp vs ML + IP-Blacklist vs Hybrid-L2) qua 3 lượt reset sạch trên Demo 3 bên", width_inches=4.9, folder=SLIDE_FIG_DIR)

    add_heading_custom(doc, "3.4. Kết chương 3", level=2)
    add_body_para(
        doc,
        "Chương 3 đã trình bày kiến trúc triển khai, các cải tiến bảo mật và hiệu năng của 3 phân hệ (Admin SOC :5000, Victim IoT :8088/:2323, Red Team :9090), "
        "cùng kết quả đối sánh thực chiến minh bạch giữa ML Trực tiếp (75,0%), ML + IP-Blacklist (96,4%) và Hybrid-L2 (100,0%)."
    )

    doc.add_page_break()

    # =========================================================================
    # KẾT LUẬN (ĐÚNG SLIDE 10 FORM_BAOCAO)
    # =========================================================================
    add_heading_custom(doc, "KẾT LUẬN", level=1)

    add_heading_custom(doc, "1. Kết quả đạt được", level=2)
    add_bullet_para(doc, "Xử lý dữ liệu lớn chuẩn mực Anti-Leakage (Option A): ", "Hoàn thành tái lập (scripts/build_combined_dataset.py) và chia tách phân tầng Stratified 80/20 trên 5.696.295 bản ghi Zeek Conn-Log của Stratosphere IoT-23 (4.557.036 Train / 1.139.259 Test), chỉ fit OrdinalEncoder(unknown_value=-1) và StandardScaler (shape (9,)) trên tập Train.")
    add_bullet_para(doc, "Đối sánh và kiểm định đa chiều: ", "Đánh giá công bằng 5 thuật toán trên toàn bộ 1.139.259 dòng Test, lựa chọn LightGBM với Accuracy 99,99%, F1-Score 99,9955%, ROC-AUC 0,999992, PR-AUC 0,999999, FPR = 0,08% (TN=99.511, FP=81, FN=13, TP=1.039.654), thời gian huấn luyện nhanh nhất 20,30s, batch 0,00134 ms/luồng và đơn luồng C++ Booster 0,0906 ms/luồng (trung bình 1.000 lần — Notebook 02); đồng thời hoàn tất Native TreeSHAP, Multiclass 6 lớp (Macro F1 = 97,95%), True Retrain Ablation, Permutation Importance và 4-Scenario LOSO OOD.")
    add_bullet_para(doc, "Hệ thống mô phỏng 3 bên bảo mật & thực chiến: ", "Xây dựng hoàn chỉnh 3 phân hệ trên ThreadingHTTPServer (Red Team :9090, Admin SOC :5000, Victim IoT :8088/:2323 với Fail-Closed 403/503), tích hợp trực tiếp LightGBM Binary + Multiclass 6 lớp, Hybrid-L2 (nâng mức chặn từ 21/28 = 75,0% ML trực tiếp và 27/28 = 96,4% ML + IP-Blacklist lên 28/28 = 100%, 0% FP, AI EMA 0,56–0,63 ms, HTTP E2E mean 9,72 ms / P95 26,67 ms), xác thực X-SOC-Token, escapeHtml() chống XSS và cầu nối live_demo/live_pcap_bridge.py.")

    add_heading_custom(doc, "2. Hạn chế của đề tài", level=2)
    add_bullet_para(doc, "Khả năng khái quát hóa Zero-day thuần túy ở lớp ML-Only: ", "Thực nghiệm 4-Scenario LOSO OOD chỉ ra khi loại bỏ hoàn toàn các họ Botnet mang dấu hiệu cổng/hành vi khác biệt khỏi tập Train (Hakai F1 = 0,00%, Mirai-Var F1 = 0,95%, Torii F1 = 0,00%), mô hình nhị phân ML-Only ở ngưỡng 0,5 gặp khó khăn do phụ thuộc nặng vào id.resp_p (1.522 splits, SHAP = 1,8130) — đòi hỏi phải có tầng Hybrid-L2 bổ trợ.")
    add_bullet_para(doc, "Mức độ tích hợp mạng tầng kernel: ", "Hệ thống đã có cầu nối live_demo/live_pcap_bridge.py theo dõi tệp Zeek conn.log thời gian thực, nhưng chưa bắt gói tin thô trực tiếp ở tầng kernel (libpcap / eBPF / XDP) trên phần cứng định tuyến nhúng.")
    add_bullet_para(doc, "Xác thực cấp độ doanh nghiệp: ", "Cơ chế X-SOC-Token phục vụ an toàn cho môi trường phòng Lab và kiểm thử; khi triển khai thực tế nhiều quản trị viên cần nâng cấp lên quản lý phiên đăng nhập JWT/RBAC và lưu trữ nhật ký bền vững trên cơ sở dữ liệu.")

    add_heading_custom(doc, "3. Hướng phát triển của đề tài", level=2)
    add_bullet_para(doc, "Triển khai phòng thủ đa tầng tại Gateway Linux nhúng: ", "Tích hợp trực tiếp Zeek / Suricata kết hợp eBPF/XDP trên phần cứng biên (Raspberry Pi / OpenWrt), phối hợp LightGBM (bắt tấn công bạo lực tốc độ cao) với Hybrid-L2 và mô hình phát hiện bất thường chuỗi thời gian (LSTM/Deep Autoencoder) cho Zero-day C&C.")
    add_bullet_para(doc, "Học liên kết và nâng cấp SOC doanh nghiệp: ", "Áp dụng Federated Learning để cập nhật mẫu Botnet mới giữa nhiều IoT Gateway mà không lộ dữ liệu người dùng, đồng thời bổ sung RBAC/JWT và SIEM forwarding cho Admin SOC Dashboard.")

    doc.add_page_break()

    # =========================================================================
    # TÀI LIỆU THAM KHẢO (16 TÀI LIỆU CHUẨN IEEE/USENIX/ACM/NEURIPS)
    # =========================================================================
    add_heading_custom(doc, "TÀI LIỆU THAM KHẢO", level=1)
    references = [
        "[1] S. Garcia, A. Parmisano, and M. J. Erquiaga, \"IoT-23: A labeled dataset with malicious and benign IoT network traffic,\" Stratosphere Laboratory, AIC Group, FEL, Czech Technical University in Prague, Tech. Rep., Jan. 2020. [Online]. Available: https://www.stratosphereips.org/datasets-iot23",
        "[2] M. Antonakakis et al., \"Understanding the Mirai Botnet,\" in Proc. 26th USENIX Security Symposium (USENIX Security 17), Vancouver, BC, Canada, Aug. 2017, pp. 1093–1110.",
        "[3] G. Ke, Q. Meng, T. Finley, T. Wang, W. Chen, W. Ma, Q. Ye, and T.-Y. Liu, \"LightGBM: A Highly Efficient Gradient Boosting Decision Tree,\" in Advances in Neural Information Processing Systems (NeurIPS), vol. 30, Long Beach, CA, USA, 2017, pp. 3146–3154.",
        "[4] T. Chen and C. Guestrin, \"XGBoost: A Scalable Tree Boosting System,\" in Proc. 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining (KDD '16), San Francisco, CA, USA, Aug. 2016, pp. 785–794.",
        "[5] S. Edwards and I. Profetis, \"Hajime: Analysis of a decentralized internet worm for IoT devices,\" Rapidity Networks, Security Research Report, Oct. 2016.",
        "[6] J. Kroustek, V. Iliushin, A. Shirokova, J. Neduchal, and M. Hron, \"Torii botnet - Not another Mirai variant,\" Avast Threat Labs, Sept. 2018. [Online]. Available: https://blog.avast.com/new-torii-botnet-threat-research",
        "[7] V. Paxson, \"Bro: A system for detecting network intruders in real-time,\" Computer Networks, vol. 31, no. 23–24, pp. 2435–2463, Dec. 1999.",
        "[8] L. Breiman, \"Random Forests,\" Machine Learning, vol. 45, no. 1, pp. 5–32, Oct. 2001.",
        "[9] Y. Meidan et al., \"N-BaIoT: Network-Based Detection of IoT Botnet Attacks Using Deep Autoencoders,\" IEEE Pervasive Computing, vol. 17, no. 3, pp. 12–22, Jul.–Sept. 2018.",
        "[10] N. Koroniotis, N. Moustafa, E. Sitnikova, and B. Turnbull, \"Towards the development of realistic botnet dataset in the Internet of Things for network forensic analytics: Bot-IoT dataset,\" Future Generation Computer Systems, vol. 100, pp. 779–796, Nov. 2019.",
        "[11] T. Saito and M. Rehmsmeier, \"The Precision-Recall Plot Is More Informative than the ROC Plot When Evaluating Binary Classifiers on Imbalanced Datasets,\" PLOS ONE, vol. 10, no. 3, e0118432, Mar. 2015.",
        "[12] A. Alsaedi, N. Moustafa, Z. Tari, A. Mahmood, and A. Anwar, \"TON_IoT Telemetry Dataset: A New Generation Dataset of IoT and IIoT for Data-Driven Intrusion Detection Systems,\" IEEE Access, vol. 8, pp. 165130–165150, 2020.",
        "[13] C. Kolias, G. Kambourakis, A. Stavrou, and J. Voas, \"DDoS in the IoT: Mirai and Other Botnets,\" IEEE Computer, vol. 50, no. 7, pp. 80–84, Jul. 2017.",
        "[14] F. Pedregosa et al., \"Scikit-learn: Machine Learning in Python,\" Journal of Machine Learning Research (JMLR), vol. 12, pp. 2825–2830, Oct. 2011.",
        "[15] Khoa Công nghệ Thông tin - Trường Đại học Bách Khoa, Đại học Đà Nẵng, \"Đề cương chi tiết Học phần Kiểm thử Xâm nhập (Penetration Testing),\" Đà Nẵng, 2025.",
        "[16] OWASP Foundation, \"OWASP Internet of Things (IoT) Top 10 Security Vulnerabilities,\" OWASP Technical Standard, 2024.",
    ]
    for ref in references:
        p_ref = doc.add_paragraph()
        p_ref.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p_ref.paragraph_format.left_indent = Cm(0.8)
        p_ref.paragraph_format.first_line_indent = Cm(-0.8)
        p_ref.paragraph_format.line_spacing = 1.15
        p_ref.paragraph_format.space_after = Pt(2.5)
        r = p_ref.add_run(ref)
        set_run_font(r, size_pt=12.0)

    doc.save(OUT_DOCX_1)
    print(f"[+] Đã xuất báo cáo DOCX thành công tại: {OUT_DOCX_1}")


def export_docx_to_pdf(docx_path: str = OUT_DOCX_1, pdf_path: str = OUT_PDF):
    import win32com.client
    word = win32com.client.DispatchEx("Word.Application")
    word.Visible = False
    try:
        doc = word.Documents.Open(os.path.abspath(docx_path))
        doc.Fields.Update()
        for toc in doc.TablesOfContents:
            toc.Update()
        doc.SaveAs(os.path.abspath(pdf_path), FileFormat=17)
        doc.Close(False)
    finally:
        try:
            word.Quit()
        except Exception:
            pass
    print(f"[+] Đã xuất báo cáo PDF thành công tại: {pdf_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build Bao_Cao_Cuoi_Ky_IoT_Botnet_ML_Nhom4.docx (+ optional PDF export)")
    parser.add_argument("--export-pdf", action="store_true", help="Export DOCX to PDF via Microsoft Word COM")
    args = parser.parse_args()
    build_complete_word_report()
    if args.export_pdf:
        export_docx_to_pdf()
