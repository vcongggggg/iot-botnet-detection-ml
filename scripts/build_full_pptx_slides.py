# -*- coding: utf-8 -*-
"""
Script xây dựng bộ Slide Thuyết Trình Đồ Án Cuối Kỳ (Nhóm 4 — DUT)
Đề tài: Phát hiện và phân loại hành vi mã độc Botnet IoT (Mirai, Hajime, Torii, Muhstik, Hakai)
Phong cách: Executive Midnight Navy + Teal Trust, Widescreen 16:9 (13.333" x 7.5").
"""

import os
import argparse
from PIL import Image
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn
from pptx.oxml import parse_xml

# ---------------------------------------------------------------------------
# ĐƯỜNG DẪN TÀI NGUYÊN & ĐẦU RA
# ---------------------------------------------------------------------------
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
ASSETS_DIR = os.path.join(PROJECT_DIR, "report_assets")
SLIDE_FIGS_DIR = os.path.join(PROJECT_DIR, "figures_slide")
OUTPUT_PPTX = os.path.join(PROJECT_DIR, "Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pptx")
OUTPUT_PDF = os.path.join(PROJECT_DIR, "Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pdf")

TOTAL_SLIDES = 14

# ---------------------------------------------------------------------------
# BẢNG MÀU CHUẨN EXECUTIVE NAVY + TEAL
# ---------------------------------------------------------------------------
C_DARK_BG     = RGBColor(15, 29, 58)     # #0F1D3A - Nền Bìa & Kết luận
C_DARK_CARD   = RGBColor(22, 43, 82)     # #162B52 - Card trên nền tối
C_DARK_RING   = RGBColor(23, 55, 94)     # #17375E - Vòng tròn trang trí bìa
C_LIGHT_BG    = RGBColor(248, 250, 252)  # #F8FAFC - Nền nội dung sáng
C_WHITE       = RGBColor(255, 255, 255)  # #FFFFFF - Card nội dung
C_TEAL        = RGBColor(2, 128, 144)    # #028090 - Màu nhấn chính
C_TEAL_DARK   = RGBColor(2, 94, 107)     # #025E6B - Chữ nhấn trên nền sáng
C_TEAL_BRIGHT = RGBColor(45, 212, 191)   # #2DD4BF - Chữ nhấn trên nền tối
C_TEAL_SOFT   = RGBColor(224, 242, 241)  # #E0F2F1 - Hàng highlight trong bảng
C_TINT        = RGBColor(238, 244, 249)  # #EEF4F9 - Ô bảng chẵn / thẻ nhẹ
C_TEXT        = RGBColor(15, 23, 42)     # #0F172A - Văn bản chính trên nền sáng
C_MUTED       = RGBColor(71, 85, 105)    # #475569 - Chú thích phụ
C_LIGHT_TEXT  = RGBColor(226, 232, 240)  # #E2E8F0 - Văn bản chính trên nền tối
C_LIGHT_SUB   = RGBColor(186, 210, 235)  # #BAD2EB - Chú thích phụ trên nền tối
C_BORDER      = RGBColor(203, 213, 225)  # #CBD5E1 - Viền card mảnh
C_RED         = RGBColor(153, 27, 27)    # #991B1B - Tiêu đề cột loại bỏ / cảnh báo
C_RED_SOFT    = RGBColor(254, 242, 242)  # #FEF2F2 - Nền đỏ nhạt
C_AMBER       = RGBColor(180, 83, 9)     # #B45309 - Điểm lưu ý / Hybrid-L2
C_GREEN       = RGBColor(4, 120, 87)     # #047857 - Trạng thái đạt chuẩn

FONT_HEADING = "Cambria"
FONT_BODY = "Calibri"


def resolve_img(rel_name: str) -> str:
    p1 = os.path.join(ASSETS_DIR, rel_name)
    if os.path.exists(p1):
        return p1
    p2 = os.path.join(SLIDE_FIGS_DIR, rel_name)
    if os.path.exists(p2):
        return p2
    raise FileNotFoundError(f"Không tìm thấy hình ảnh: {rel_name}")


def set_bg(slide, color: RGBColor):
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_rounded_card(slide, left, top, width, height, bg_color=C_WHITE, border_color=C_BORDER, border_pt=0.9, radius=0.03):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
    if len(shape.adjustments) > 0:
        shape.adjustments[0] = radius
    shape.fill.solid()
    shape.fill.fore_color.rgb = bg_color
    if border_color is not None:
        shape.line.color.rgb = border_color
        shape.line.width = Pt(border_pt)
    else:
        shape.line.fill.background()
    return shape


def add_header(slide, eyebrow: str, title: str):
    """Tiêu đề sáng chuẩn Executive không gạch chân thô."""
    tb_e = slide.shapes.add_textbox(Inches(0.6), Inches(0.24), Inches(12.1), Inches(0.28))
    tf_e = tb_e.text_frame
    tf_e.word_wrap = True
    tf_e.margin_left = tf_e.margin_right = tf_e.margin_top = tf_e.margin_bottom = 0
    pe = tf_e.paragraphs[0]
    re = pe.add_run()
    re.text = eyebrow.upper()
    re.font.name = FONT_BODY
    re.font.size = Pt(12)
    re.font.bold = True
    re.font.color.rgb = C_TEAL_DARK

    tb_t = slide.shapes.add_textbox(Inches(0.6), Inches(0.50), Inches(12.1), Inches(0.58))
    tf_t = tb_t.text_frame
    tf_t.word_wrap = True
    tf_t.margin_left = tf_t.margin_right = tf_t.margin_top = tf_t.margin_bottom = 0
    pt = tf_t.paragraphs[0]
    rt = pt.add_run()
    rt.text = title.rstrip(".")
    rt.font.name = FONT_HEADING
    rt.font.size = Pt(26)
    rt.font.bold = True
    rt.font.color.rgb = C_DARK_BG


def add_footer(slide, slide_num: int):
    tb_l = slide.shapes.add_textbox(Inches(0.6), Inches(7.06), Inches(9.8), Inches(0.28))
    tf_l = tb_l.text_frame
    tf_l.margin_left = tf_l.margin_right = tf_l.margin_top = tf_l.margin_bottom = 0
    pl = tf_l.paragraphs[0]
    rl = pl.add_run()
    rl.text = "Kiểm thử Xâm nhập (DUT)  |  Nhóm 4: Nguyễn Công Minh & Ngô Văn Công"
    rl.font.name = FONT_BODY
    rl.font.size = Pt(10.5)
    rl.font.color.rgb = C_MUTED

    tb_r = slide.shapes.add_textbox(Inches(11.0), Inches(7.06), Inches(1.73), Inches(0.28))
    tf_r = tb_r.text_frame
    tf_r.margin_left = tf_r.margin_right = tf_r.margin_top = tf_r.margin_bottom = 0
    pr = tf_r.paragraphs[0]
    pr.alignment = PP_ALIGN.RIGHT
    rr = pr.add_run()
    rr.text = f"{slide_num} / {TOTAL_SLIDES}"
    rr.font.name = FONT_BODY
    rr.font.size = Pt(10.5)
    rr.font.bold = True
    rr.font.color.rgb = C_DARK_BG


def add_card_title(slide, left, top, width, text, color=C_DARK_BG, size=16):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(0.36))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]
    r = p.add_run()
    r.text = text
    r.font.name = FONT_HEADING
    r.font.size = Pt(size)
    r.font.bold = True
    r.font.color.rgb = color


def add_bullets(slide, left, top, width, height, items, font_size=14, text_color=C_TEXT, kw_color=C_DARK_BG, space_after=6, bullet_char="▸ "):
    """items: list of (keyword, body) or plain str."""
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        p.line_spacing = 1.15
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
            r.text = bullet_char + item
            r.font.name = FONT_BODY
            r.font.size = Pt(font_size)
            r.font.color.rgb = text_color


def add_fitted_picture(slide, img_name: str, left: float, top: float, max_w: float, max_h: float):
    """Chèn ảnh giữ nguyên tỷ lệ gốc (chỉ truyền 1 chiều) và căn giữa khung."""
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


def set_cell_borders(cell, border_hex="CBD5E1", sz="6350"):
    tcPr = cell._tc.get_or_add_tcPr()
    for tag in ("a:lnL", "a:lnR", "a:lnT", "a:lnB"):
        old = tcPr.find(qn(tag))
        if old is not None:
            tcPr.remove(old)
        ln = parse_xml(
            f'<{tag} xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" w="{sz}" cap="flat" cmpd="sng" algn="ctr">'
            f'<a:solidFill><a:srgbClr val="{border_hex}"/></a:solidFill>'
            f'</{tag}>'
        )
        tcPr.append(ln)


def style_cell(cell, text, font_size=11, bold=False, color=C_TEXT, fill=C_WHITE, align=PP_ALIGN.LEFT):
    cell.fill.solid()
    cell.fill.fore_color.rgb = fill
    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
    cell.margin_left = Inches(0.08)
    cell.margin_right = Inches(0.08)
    cell.margin_top = Inches(0.04)
    cell.margin_bottom = Inches(0.04)
    set_cell_borders(cell)
    tf = cell.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = align
    r = p.add_run()
    r.text = text
    r.font.name = FONT_BODY
    r.font.size = Pt(font_size)
    r.font.bold = bold
    r.font.color.rgb = color


def set_notes(slide, text: str):
    notes = slide.notes_slide
    notes.notes_text_frame.text = text.strip()


# ---------------------------------------------------------------------------
# XÂY DỰNG 14 SLIDE CHUẨN EXECUTIVE
# ---------------------------------------------------------------------------
def build_presentation():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # =========================================================================
    # SLIDE 1: TRANG BÌA (DARK EXECUTIVE NAVY + CONCENTRIC TEAL EMBLEM)
    # =========================================================================
    s1 = prs.slides.add_slide(blank)
    set_bg(s1, C_DARK_BG)

    # Biểu tượng vòng tròn đồng tâm bên phải (kiểu MH&MM)
    c_out = s1.shapes.add_shape(MSO_SHAPE.OVAL, Inches(9.55), Inches(0.20), Inches(4.5), Inches(4.5))
    c_out.fill.solid()
    c_out.fill.fore_color.rgb = C_DARK_RING
    c_out.line.fill.background()

    c_mid = s1.shapes.add_shape(MSO_SHAPE.OVAL, Inches(10.35), Inches(0.85), Inches(2.9), Inches(2.9))
    c_mid.fill.solid()
    c_mid.fill.fore_color.rgb = C_TEAL_DARK
    c_mid.line.fill.background()

    c_in = s1.shapes.add_shape(MSO_SHAPE.OVAL, Inches(11.10), Inches(1.58), Inches(1.4), Inches(1.4))
    c_in.fill.solid()
    c_in.fill.fore_color.rgb = C_TEAL
    c_in.line.fill.background()
    tf_in = c_in.text_frame
    tf_in.vertical_anchor = MSO_ANCHOR.MIDDLE
    p_in = tf_in.paragraphs[0]
    p_in.alignment = PP_ALIGN.CENTER
    r_in = p_in.add_run()
    r_in.text = "NIDS"
    r_in.font.name = FONT_HEADING
    r_in.font.size = Pt(22)
    r_in.font.bold = True
    r_in.font.color.rgb = C_WHITE

    # Header trường/khoa
    tb_uni = s1.shapes.add_textbox(Inches(0.8), Inches(0.62), Inches(9.0), Inches(0.65))
    tf_u = tb_uni.text_frame
    tf_u.word_wrap = True
    p1 = tf_u.paragraphs[0]
    r1 = p1.add_run()
    r1.text = "ĐẠI HỌC ĐÀ NẴNG  •  TRƯỜNG ĐẠI HỌC BÁCH KHOA  •  KHOA CÔNG NGHỆ THÔNG TIN"
    r1.font.name = FONT_BODY
    r1.font.size = Pt(12)
    r1.font.bold = True
    r1.font.color.rgb = C_LIGHT_TEXT

    p2 = tf_u.add_paragraph()
    p2.space_before = Pt(4)
    r2 = p2.add_run()
    r2.text = "HỌC PHẦN: KIỂM THỬ XÂM NHẬP  —  BÁO CÁO ĐỒ ÁN CUỐI KỲ"
    r2.font.name = FONT_BODY
    r2.font.size = Pt(12)
    r2.font.bold = True
    r2.font.color.rgb = C_TEAL_BRIGHT

    # Tiêu đề chính Cambria
    tb_title = s1.shapes.add_textbox(Inches(0.8), Inches(1.55), Inches(8.8), Inches(2.3))
    tf_title = tb_title.text_frame
    tf_title.word_wrap = True
    pt = tf_title.paragraphs[0]
    pt.line_spacing = 1.15
    rt = pt.add_run()
    rt.text = "Phát Hiện và Phân Loại\nHành Vi Mã Độc Botnet IoT\nBằng Machine Learning"
    rt.font.name = FONT_HEADING
    rt.font.size = Pt(36)
    rt.font.bold = True
    rt.font.color.rgb = C_WHITE

    # Phụ đề
    tb_sub = s1.shapes.add_textbox(Inches(0.8), Inches(3.98), Inches(8.8), Inches(0.80))
    tf_sub = tb_sub.text_frame
    tf_sub.word_wrap = True
    ps = tf_sub.paragraphs[0]
    rs = ps.add_run()
    rs.text = "Bộ dữ liệu Stratosphere IoT-23 (5.696.295 luồng mạng Zeek)\nHệ thống Phòng thủ Lai 2 tầng & Diễn tập Live Demo 3 Bên"
    rs.font.name = FONT_BODY
    rs.font.size = Pt(15)
    rs.font.italic = True
    rs.font.color.rgb = C_LIGHT_SUB

    # Card thông tin nhóm ở dưới
    add_rounded_card(s1, 0.8, 5.15, 11.733, 1.55, bg_color=C_DARK_CARD, border_color=C_TEAL, border_pt=1.2)
    tb_info = s1.shapes.add_textbox(Inches(1.15), Inches(5.32), Inches(11.0), Inches(1.22))
    tf_info = tb_info.text_frame
    tf_info.word_wrap = True
    pi1 = tf_info.paragraphs[0]
    ri1 = pi1.add_run()
    ri1.text = "NHÓM THỰC HIỆN (NHÓM 4 — AN TOÀN THÔNG TIN)"
    ri1.font.name = FONT_BODY
    ri1.font.size = Pt(12)
    ri1.font.bold = True
    ri1.font.color.rgb = C_TEAL_BRIGHT

    pi2 = tf_info.add_paragraph()
    pi2.space_before = Pt(6)
    ri2 = pi2.add_run()
    ri2.text = "• Nguyễn Công Minh (SĐT: 0825385889)        • Ngô Văn Công (SĐT: 0775745371)"
    ri2.font.name = FONT_BODY
    ri2.font.size = Pt(15)
    ri2.font.bold = True
    ri2.font.color.rgb = C_WHITE

    pi3 = tf_info.add_paragraph()
    pi3.space_before = Pt(5)
    ri3 = pi3.add_run()
    ri3.text = "Đà Nẵng, Tháng 12/2026"
    ri3.font.name = FONT_BODY
    ri3.font.size = Pt(13)
    ri3.font.color.rgb = C_LIGHT_SUB

    set_notes(s1, (
        "Kính chào thầy cô và các bạn. Hôm nay Nhóm 4 gồm Nguyễn Công Minh và Ngô Văn Công xin trình bày "
        "đồ án cuối kỳ học phần Kiểm thử Xâm nhập với đề tài Phát hiện và Phân loại Hành vi Mã độc Botnet IoT "
        "bằng Machine Learning trên bộ dữ liệu chuẩn Stratosphere IoT-23 quy mô gần 5,7 triệu luồng mạng Zeek. "
        "Bài trình bày đi lần lượt qua bốn phần chính: bối cảnh bài toán và chuẩn hóa dữ liệu chống rò rỉ, "
        "kiến trúc phát hiện đa tầng, kết quả thực nghiệm cùng phân tích điểm mù zero-day, và cuối cùng là "
        "hệ thống Live Demo 3 bên sẵn sàng kiểm thử trực tiếp."
    ))

    # =========================================================================
    # SLIDE 2: 01 / ĐẶT VẤN ĐỀ & MỤC TIÊU (LƯỚI 2x2 SẠCH, ANTI-SPOILER)
    # =========================================================================
    s2 = prs.slides.add_slide(blank)
    set_bg(s2, C_LIGHT_BG)
    add_header(s2, "01 / ĐẶT VẤN ĐỀ & MỤC TIÊU", "Thách Thức Giám Sát Botnet IoT & Mục Tiêu Đề Tài")
    add_footer(s2, 2)

    cards_s2 = [
        (0.6, 1.32, "1. Bùng nổ mã độc Botnet IoT", C_DARK_BG, [
            ("Bề mặt tấn công lớn", "Camera IP, router gia đình thường giữ mật khẩu Telnet mặc định."),
            ("Đa dạng họ mã độc", "Mirai, Hajime, Muhstik quét cổng ồ ạt; Torii liên lạc C&C ẩn danh."),
        ]),
        (6.8, 1.32, "2. Hạn chế của IDS chữ ký truyền thống", C_RED, [
            ("Dễ bị vượt mặt", "Luật Snort/Suricata theo chữ ký hay port cố định kém trước biến thể mới."),
            ("C&C phiên dài ít gói", "Torii ẩn dưới dạng lưu lượng chậm, giống kết nối sạch."),
        ]),
        (0.6, 4.18, "3. Yêu cầu triển khai IPS nội mạng", C_TEAL_DARK, [
            ("Suy luận < 0,5 ms", "Phân loại từng luồng đơn lẻ tức thì, không làm nghẽn thiết bị."),
            ("Giảm báo động giả", "Không chặn nhầm gói tin NTP, MQTT hay SmartHome hợp lệ."),
        ]),
        (6.8, 4.18, "4. Mục tiêu 3 tầng của đồ án", C_GREEN, [
            ("Lõi ML 12 đặc trưng", "Loại bỏ IP phòng lab; phân loại nhị phân & đa lớp 6 hành vi."),
            ("Kiểm định & Demo", "SHAP, Ablation, LOSO OOD và diễn tập Attacker - Guardian - Victim."),
        ]),
    ]
    for lx, ty, ctitle, ccol, items in cards_s2:
        add_rounded_card(s2, lx, ty, 5.93, 2.58, bg_color=C_WHITE, border_color=C_BORDER)
        add_card_title(s2, lx + 0.25, ty + 0.18, 5.4, ctitle, color=ccol, size=16.5)
        add_bullets(s2, lx + 0.25, ty + 0.68, 5.43, 1.75, items, font_size=14.5, space_after=8)

    set_notes(s2, (
        "Ở phần đặt vấn đề, các thiết bị IoT như camera hay smart plug thường có cấu hình bảo mật yếu và cổng Telnet mở, "
        "tạo điều kiện cho botnet Mirai, Hajime hay Muhstik lây nhiễm làm bàn đạp DDoS. Trong khi đó, hệ thống IDS "
        "dựa vào chữ ký truyền thống gặp khó khăn trước các biến thể mới và những dòng C&C ẩn danh tần suất thấp như Torii. "
        "Do thiết bị IoT yêu cầu độ trễ phản hồi rất thấp, mục tiêu của nhóm là xây dựng một pipeline Học máy chỉ dùng "
        "12 đặc trưng hành vi luồng mạng, không học vẹt IP, đạt suy luận dưới 0,5 mili-giây và tích hợp vào mô hình "
        "giám sát 3 bên để kiểm chứng thực tế."
    ))

    # =========================================================================
    # SLIDE 3: 02 / DỮ LIỆU & TIỀN XỬ LÝ (1/2) — BẢNG MẪU ZEEK + 4 THẺ TỔNG HỢP
    # =========================================================================
    s3 = prs.slides.add_slide(blank)
    set_bg(s3, C_LIGHT_BG)
    add_header(s3, "02 / DỮ LIỆU & TIỀN XỬ LÝ (1/2)", "Tổng Quan Tập Dữ Liệu Thô Stratosphere IoT-23 (Zeek Log)")
    add_footer(s3, 3)

    add_rounded_card(s3, 0.6, 1.25, 12.13, 3.35, bg_color=C_WHITE, border_color=C_BORDER)
    add_card_title(s3, 0.85, 1.38, 11.6, "4 dòng mẫu thực tế từ tệp IoT-23 Zeek (23 cột gốc — giữ 12 đặc trưng hành vi thuần)", size=15.5)

    cols_z = [
        ("ts / uid (Loại)", True),
        ("id.orig_h (Loại)", True),
        ("service (Loại)", True),
        ("id.resp_p", False),
        ("proto", False),
        ("conn_state", False),
        ("history", False),
        ("orig_bytes", False),
        ("label (Nhãn)", False),
    ]
    rows_z = [
        ["1532525568 / CQqEh...", "192.168.100.111", "-", "23", "tcp", "S0", "S", "-", "Malicious"],
        ["1551388036 / C5EGA...", "192.168.1.200", "-", "23", "tcp", "S0", "S", "0", "Malicious"],
        ["1526113xxx / CYvq0...", "192.168.100.103", "-", "7311", "tcp", "S0", "S", "-", "Benign"],
        ["1526198xxx / CO0xl...", "192.168.100.103", "-", "14472", "udp", "S0", "D", "-", "Benign"],
    ]
    tbl_s3 = s3.shapes.add_table(5, 9, Inches(0.85), Inches(1.85), Inches(11.63), Inches(2.15)).table
    col_ws = [1.80, 1.48, 1.15, 0.95, 0.78, 1.05, 0.88, 1.05, 1.49]
    # Scale widths exactly to 11.63
    s_fac = 11.63 / sum(col_ws)
    for j, wv in enumerate(col_ws):
        tbl_s3.columns[j].width = Inches(wv * s_fac)

    for j, (cname, is_drop) in enumerate(cols_z):
        hdr_bg = C_RED if is_drop else C_DARK_BG
        style_cell(tbl_s3.cell(0, j), cname, font_size=10.5, bold=True, color=C_WHITE, fill=hdr_bg, align=PP_ALIGN.CENTER)

    for i, rdata in enumerate(rows_z, 1):
        is_mal = (rdata[-1] == "Malicious")
        for j, val in enumerate(rdata):
            is_drop = cols_z[j][1]
            if is_drop:
                bg = C_RED_SOFT
                fg = C_RED
            elif j == 8:
                bg = C_RED_SOFT if is_mal else C_TEAL_SOFT
                fg = C_RED if is_mal else C_TEAL_DARK
            else:
                bg = C_WHITE if i % 2 == 1 else C_TINT
                fg = C_TEXT
            style_cell(tbl_s3.cell(i, j), val, font_size=10.5, bold=(j == 8), color=fg, fill=bg, align=PP_ALIGN.CENTER)

    tb_note3 = s3.shapes.add_textbox(Inches(0.85), Inches(4.12), Inches(11.6), Inches(0.35))
    tf_n3 = tb_note3.text_frame
    tf_n3.word_wrap = True
    pn3 = tf_n3.paragraphs[0]
    rn3 = pn3.add_run()
    rn3.text = "Chú thích: Ô đỏ = cột định danh phòng lab hoặc cột khuyết '-' bị loại bỏ; ô xanh = đặc trưng hành vi thuần được giữ lại."
    rn3.font.name = FONT_BODY
    rn3.font.size = Pt(12.5)
    rn3.font.bold = True
    rn3.font.color.rgb = C_MUTED

    cards_s3 = [
        (0.6, 4.78, "1. Quy mô 11 kịch bản", C_DARK_BG, [
            ("5.696.295 luồng Zeek", "Gộp 9 capture mã độc đa họ + 2 honeypot sạch."),
            ("Tránh lệch theo file", "Học đủ hành vi thực thay vì phụ thuộc 1 capture lẻ."),
        ]),
        (6.8, 4.78, "2. Chia tách & Lệch lớp", C_TEAL_DARK, [
            ("Stratified 80/20", "Train 4.557.036 luồng | Test độc lập 1.139.259 luồng."),
            ("Tỷ lệ 91,26% : 8,74%", "Malicious áp đảo (PortScan chiếm đa số trên Test)."),
        ]),
    ]
    for lx, ty, ct, cc, pts in cards_s3:
        add_rounded_card(s3, lx, ty, 5.93, 2.02, bg_color=C_WHITE, border_color=C_BORDER)
        add_card_title(s3, lx + 0.22, ty + 0.14, 5.5, ct, color=cc, size=15.5)
        add_bullets(s3, lx + 0.22, ty + 0.56, 5.5, 1.35, pts, font_size=14, space_after=5)

    set_notes(s3, (
        "Slide này minh họa 4 dòng log Zeek thực tế trích từ tập IoT-23. Khi quan sát trực tiếp hai dòng Malicious "
        "và hai dòng Benign, ta thấy địa chỉ IP nguồn 192.168.100.103 hay cột service đều là dấu gạch ngang. Nếu giữ "
        "cột định danh IP phòng lab hay timestamp và uid, mô hình sẽ học vẹt địa chỉ máy thay vì hành vi kết nối. "
        "Vì vậy nhóm hợp nhất 11 kịch bản gồm 9 họ mã độc và 2 honeypot sạch thành 5.696.295 luồng, chia phân tầng "
        "80/20 thành 4.557.036 dòng huấn luyện và 1.139.259 dòng kiểm thử độc lập, đồng thời chỉ giữ đúng 12 đặc trưng hành vi."
    ))

    # =========================================================================
    # SLIDE 4: 02 / DỮ LIỆU & TIỀN XỬ LÝ (2/2) — EDA HEATMAP + ANTI-LEAKAGE
    # =========================================================================
    s4 = prs.slides.add_slide(blank)
    set_bg(s4, C_LIGHT_BG)
    add_header(s4, "02 / DỮ LIỆU & TIỀN XỬ LÝ (2/2)", "Phân Bố Hành Vi Cổng & Quy Trình Chống Rò Rỉ 12 Đặc Trưng")
    add_footer(s4, 4)

    add_rounded_card(s4, 0.6, 1.28, 6.75, 5.52, bg_color=C_WHITE, border_color=C_BORDER)
    add_card_title(s4, 0.82, 1.42, 6.3, "Heatmap Cổng đích vs Trạng thái Kết nối (Tập Test)", size=15.5)
    add_fitted_picture(s4, "fig18_port_connstate_heatmap.png", 0.72, 1.85, 6.50, 4.45)
    tb_cap4 = s4.shapes.add_textbox(Inches(0.82), Inches(6.35), Inches(6.3), Inches(0.36))
    p_c4 = tb_cap4.text_frame.paragraphs[0]
    r_c4 = p_c4.add_run()
    r_c4.text = "Ghi chú: 90,87% lưu lượng Benign mang trạng thái S0 (chủ yếu UDP cổng 53/123)."
    r_c4.font.name = FONT_BODY
    r_c4.font.size = Pt(12)
    r_c4.font.color.rgb = C_MUTED

    steps_s4 = [
        (1.28, "Bước 1: Chuẩn hóa dữ liệu khuyết Zeek", C_DARK_BG, [
            ("9 cột số học", "id.orig_p, id.resp_p, duration, bytes, pkts ép '-' về 0,0 (float32)."),
            ("3 cột phân loại", "proto, conn_state, history đưa '-', '(empty)' về 'UNKNOWN'."),
        ]),
        (3.16, "Bước 2: Mã hóa chống rò rỉ (Zero Leakage)", C_TEAL_DARK, [
            ("OrdinalEncoder", "Fit duy nhất trên tập Train (proto 3, conn_state 13, history 230 lớp)."),
            ("An toàn OOD", "Giá trị chưa từng thấy trả về -1, không lỗi như mã hóa cứng."),
        ]),
        (5.04, "Bước 3: StandardScaler & extract_features()", C_GREEN, [
            ("Tách nhánh input", "Scaler fit trên đúng 9 cột số Train cấp cho Logistic Regression."),
            ("Nhất quán Train/Serve", "Cây dùng raw_9 + enc_3 qua 1 hàm chung trong nids_encoders.py."),
        ]),
    ]
    for ty, stitle, scol, spts in steps_s4:
        add_rounded_card(s4, 7.55, ty, 5.18, 1.76, bg_color=C_WHITE, border_color=C_BORDER)
        add_card_title(s4, 7.78, ty + 0.14, 4.75, stitle, color=scol, size=15)
        add_bullets(s4, 7.78, ty + 0.56, 4.75, 1.12, spts, font_size=14, space_after=4)

    set_notes(s4, (
        "Biểu đồ heatmap bên trái cho thấy cấu trúc phân bố hành vi trên tập kiểm thử: 90,87 phần trăm lưu lượng "
        "Benign mang trạng thái S0 (chủ yếu lưu lượng UDP cổng 53/123), bác bỏ luật lọc tĩnh theo cờ S0. Bên phải là ba bước tiền xử lý "
        "chống rò rỉ dữ liệu tuyệt đối. Thứ nhất, các dấu gạch ngang hay giá trị rỗng trong log Zeek được ép về 0,0 "
        "cho 9 cột số và chuỗi UNKNOWN cho 3 cột phân loại. Thứ hai, bộ OrdinalEncoder với tham số unknown_value bằng -1 "
        "chỉ được fit duy nhất trên tập Train để không rò rỉ từ điển Test và không bị crash khi gặp nhãn lạ. Thứ ba, "
        "StandardScaler chỉ chuẩn hóa 9 cột số học cho Logistic Regression, trong khi 4 mô hình cây nhận trực tiếp "
        "giá trị thô qua một hàm extract_features dùng chung xuyên suốt từ huấn luyện tới triển khai live."
    ))

    # =========================================================================
    # SLIDE 5: 03 / KIẾN TRÚC HỆ THỐNG — SƠ ĐỒ HERO + 3 TRỤ CỘT
    # =========================================================================
    s5 = prs.slides.add_slide(blank)
    set_bg(s5, C_LIGHT_BG)
    add_header(s5, "03 / KIẾN TRÚC HỆ THỐNG", "Kiến Trúc Phòng Thủ Lai 2 Tầng & Chuỗi Xử Lý Inline")
    add_footer(s5, 5)

    add_rounded_card(s5, 0.6, 1.24, 12.13, 3.60, bg_color=C_WHITE, border_color=C_BORDER)
    add_fitted_picture(s5, "fig1_system_architecture.png", 0.78, 1.30, 11.77, 3.48)

    pillars_s5 = [
        (0.6, "Tầng L1: Phân loại Học máy", C_DARK_BG, [
            ("Binary IPS", "Phân tách Benign vs Malicious < 0,5 ms."),
            ("Multiclass 6 lớp", "Gắn nhãn họ mã độc khi L1 báo xấu."),
        ]),
        (4.71, "Tầng L2: Hybrid-L2 & Gate", C_TEAL_DARK, [
            ("IP-Blacklist Gate", "Kiểm tra khóa IP trước khi xét gói."),
            ("Luật hành vi L2", "Cổng 4444/6667/8443 & >= 5 cổng/60s."),
        ]),
        (8.82, "Bảo vệ IoT Fail-Closed", C_GREEN, [
            ("Chặn chủ động", "Trả HTTP 403 ngay khi IP vi phạm."),
            ("Mất kết nối NIDS", "Trả 503 giữ nguyên trạng thái thiết bị."),
        ]),
    ]
    for lx, ptitle, pcol, ppts in pillars_s5:
        add_rounded_card(s5, lx, 5.02, 3.91, 1.88, bg_color=C_WHITE, border_color=C_BORDER)
        add_card_title(s5, lx + 0.18, 5.14, 3.55, ptitle, color=pcol, size=15)
        add_bullets(s5, lx + 0.18, 5.56, 3.55, 1.22, ppts, font_size=14, space_after=5)

    set_notes(s5, (
        "Sơ đồ kiến trúc tổng thể của hệ thống gồm ba trụ cột phối hợp khép kín. Ở tầng đầu tiên, bộ suy luận "
        "nhị phân phân tách lưu lượng sạch và độc hại theo thời gian thực; khi phát hiện bất thường, mô hình đa lớp "
        "6 hành vi sẽ gắn nhãn chi tiết nhóm tấn công. Ở tầng bảo vệ thứ hai, cổng IP-Blacklist luôn kiểm tra địa chỉ "
        "nguồn trước để triệt tiêu hành vi gửi gói sạch giả danh nhằm lách tường lửa, đồng thời lớp Hybrid-L2 kích hoạt "
        "các luật cổng C&C và cửa sổ trượt 60 giây. Cuối cùng, thiết bị IoT nạn nhân vận hành theo nguyên tắc "
        "Fail-Closed: mọi truy cập đều phải qua trạm gác xác thực trước khi được phép thay đổi trạng thái thiết bị."
    ))

    # =========================================================================
    # SLIDE 6: 04 / THIẾT KẾ THỰC NGHIỆM (CHƯA SPOIL KẾT QUẢ)
    # =========================================================================
    s6 = prs.slides.add_slide(blank)
    set_bg(s6, C_LIGHT_BG)
    add_header(s6, "04 / THIẾT KẾ THỰC NGHIỆM", "Cấu Hình 5 Thuật Toán Đối Sánh & 4 Tuyến Kiểm Định")
    add_footer(s6, 6)

    add_rounded_card(s6, 0.6, 1.30, 7.25, 5.50, bg_color=C_WHITE, border_color=C_BORDER)
    add_card_title(s6, 0.85, 1.44, 6.75, "5 Mô hình Nhị phân được huấn luyện trên 4.557.036 luồng", size=15.5)

    tbl_s6 = s6.shapes.add_table(6, 3, Inches(0.85), Inches(1.92), Inches(6.75), Inches(3.85)).table
    tbl_s6.columns[0].width = Inches(2.05)
    tbl_s6.columns[1].width = Inches(1.75)
    tbl_s6.columns[2].width = Inches(2.95)
    for j, htxt in enumerate(["Thuật toán", "Đầu vào 12 chiều", "Siêu tham số chính"]):
        style_cell(tbl_s6.cell(0, j), htxt, font_size=11.5, bold=True, color=C_WHITE, fill=C_DARK_BG, align=PP_ALIGN.CENTER if j > 0 else PP_ALIGN.LEFT)

    cfg_rows = [
        ["Logistic Regression", "[scaled_9, enc_3]", "max_iter=200, random_state=42"],
        ["Decision Tree", "[raw_9, enc_3]", "max_depth=12, random_state=42"],
        ["Random Forest", "[raw_9, enc_3]", "n_estimators=25, max_depth=12"],
        ["XGBoost", "[raw_9, enc_3]", "100 cây, depth=6, lr=0,1, hist"],
        ["LightGBM", "[raw_9, enc_3]", "100 cây, depth=6, lr=0,1, Booster"],
    ]
    for i, rdata in enumerate(cfg_rows, 1):
        bg = C_TEAL_SOFT if i == 5 else (C_WHITE if i % 2 == 1 else C_TINT)
        for j, val in enumerate(rdata):
            style_cell(tbl_s6.cell(i, j), val, font_size=11.5, bold=(i == 5 and j == 0), color=C_TEXT, fill=bg, align=PP_ALIGN.CENTER if j == 1 else PP_ALIGN.LEFT)

    add_bullets(s6, 0.85, 5.95, 6.75, 0.72, [
        ("Đóng gói triển khai", "Cả hai bundle .joblib lưu kèm provenance, scaler 9 cột và wrapper tương thích.")
    ], font_size=14, space_after=2)

    add_rounded_card(s6, 8.08, 1.30, 4.65, 2.60, bg_color=C_WHITE, border_color=C_BORDER)
    add_card_title(s6, 8.30, 1.44, 4.2, "Cân bằng lớp cho Multiclass 6 lớp", color=C_TEAL_DARK, size=15.5)
    add_bullets(s6, 8.30, 1.92, 4.2, 1.85, [
        ("Độ lệch cực đại", "PortScan chiếm đa số, Torii chỉ có 28 luồng Train."),
        ("Nghịch đảo tần suất", "Dùng sample_weight = N / (6 x count) để model học đủ lớp hiếm."),
    ], font_size=14, space_after=8)

    add_rounded_card(s6, 8.08, 4.12, 4.65, 2.68, bg_color=C_WHITE, border_color=C_BORDER)
    add_card_title(s6, 8.30, 4.26, 4.2, "4 Tuyến kiểm định định lượng", color=C_DARK_BG, size=15.5)
    add_bullets(s6, 8.30, 4.74, 4.2, 1.95, [
        ("ROC-AUC & PR-AUC", "Đo 6 chữ số trên toàn bộ 1.139.259 mẫu Test."),
        ("SHAP & True Ablation", "Native TreeSHAP 10k mẫu; retrain thật bỏ nhóm Port."),
        ("4-Scenario LOSO OOD", "Giữ 0% trùng lặp Benign giữa Train và Test."),
    ], font_size=14, space_after=6)

    set_notes(s6, (
        "Trong thiết kế thực nghiệm, nhóm giữ cố định siêu tham số công bằng giữa các mô hình cây với độ sâu "
        "tối đa 6 đến 12 và 100 cây tăng cường độ dốc cho XGBoost và LightGBM. Mô hình tuyến tính Logistic Regression "
        "nhận đầu vào đã chuẩn hóa bằng StandardScaler, còn các mô hình cây giữ nguyên thang đo thô để cắt ngưỡng "
        "tự nhiên. Với mô hình đa lớp 6 hành vi, do lớp Torii chỉ có 28 mẫu huấn luyện, nhóm áp dụng trọng số mẫu "
        "tỷ lệ nghịch với tần suất lớp. Toàn bộ kết quả sau đó được kiểm chứng qua bốn tuyến định lượng gồm ROC và "
        "PR-AUC, Native TreeSHAP, True Retrain Ablation và kiểm thử OOD kiểu Leave-One-Scenario-Out."
    ))

    # =========================================================================
    # SLIDE 7: 05 / KẾT QUẢ THỰC NGHIỆM (1/4) — BẢNG 5 MÔ HÌNH + ROC/PR-AUC
    # =========================================================================
    s7 = prs.slides.add_slide(blank)
    set_bg(s7, C_LIGHT_BG)
    add_header(s7, "05 / KẾT QUẢ THỰC NGHIỆM (1/4)", "Đối Sánh 5 Thuật Toán & Đường Cong ROC / PR-AUC (1,14M Test)")
    add_footer(s7, 7)

    tbl_s7 = s7.shapes.add_table(6, 8, Inches(0.6), Inches(1.24), Inches(12.13), Inches(2.22)).table
    w7 = [2.25, 1.35, 1.35, 1.35, 1.45, 1.50, 1.50, 1.38]
    for j, wv in enumerate(w7):
        tbl_s7.columns[j].width = Inches(wv)

    h7 = ["Mô hình (Test 1.139.259)", "Accuracy", "Precision", "Recall", "F1-Score", "ROC-AUC", "PR-AUC", "Train (s)"]
    for j, htxt in enumerate(h7):
        style_cell(tbl_s7.cell(0, j), htxt, font_size=11, bold=True, color=C_WHITE, fill=C_DARK_BG, align=PP_ALIGN.LEFT if j == 0 else PP_ALIGN.RIGHT)

    r7 = [
        ["Logistic Regression", "98,85%", "99,30%", "99,44%", "99,37%", "0,992799", "0,998782", "77,98"],
        ["Decision Tree", "99,99%", "99,99%", "100,00%", "99,9959%", "0,999772", "0,999956", "55,93"],
        ["Random Forest", "99,89%", "99,89%", "99,99%", "99,94%", "0,999969", "0,999997", "70,61"],
        ["XGBoost", "99,98%", "99,98%", "99,999%", "99,99%", "0,999949", "0,999995", "27,58"],
        ["LightGBM (Được chọn)", "99,99%", "99,99%", "99,999%", "99,9955%", "0,999992", "0,999999", "20,30"],
    ]
    for i, rdata in enumerate(r7, 1):
        win = (i == 5)
        bg = C_TEAL_SOFT if win else (C_WHITE if i % 2 == 1 else C_TINT)
        fg = C_TEAL_DARK if win else C_TEXT
        for j, val in enumerate(rdata):
            style_cell(tbl_s7.cell(i, j), val, font_size=11, bold=win, color=fg, fill=bg, align=PP_ALIGN.LEFT if j == 0 else PP_ALIGN.RIGHT)

    add_rounded_card(s7, 0.6, 3.64, 7.85, 3.22, bg_color=C_WHITE, border_color=C_BORDER)
    add_fitted_picture(s7, "fig15_roc_curves.png", 0.70, 3.72, 7.65, 3.06)

    add_rounded_card(s7, 8.65, 3.64, 4.08, 3.22, bg_color=C_WHITE, border_color=C_TEAL, border_pt=1.2)
    add_card_title(s7, 8.88, 3.80, 3.65, "Vì sao chọn LightGBM?", color=C_TEAL_DARK, size=16)
    add_bullets(s7, 8.88, 4.28, 3.65, 2.45, [
        ("Xếp hạng cao nhất", "ROC-AUC 0,999992 và PR-AUC 0,999999 dẫn đầu toàn bảng."),
        ("Train nhanh nhất", "Chỉ 20,30s cho 4,557 triệu dòng (nhanh gấp ~3,5 lần RF)."),
        ("Đạt chuẩn IPS inline", "C++ Booster đơn luồng 0,0906 ms/flow (Notebook 02, < 0,5 ms)."),
        ("Báo động giả rất thấp", "Benign FPR chỉ 0,08% (81/99.592 luồng sạch)."),
    ], font_size=14, space_after=6)

    set_notes(s7, (
        "Bảng kết quả đối sánh trên toàn bộ 1.139.259 luồng kiểm thử độc lập cho thấy cả 4 mô hình cây đều vượt "
        "99,89 phần trăm Accuracy, bỏ xa Logistic Regression ở mức 98,85 phần trăm do bản chất phi tuyến của dữ liệu mạng. "
        "LightGBM được lựa chọn triển khai vì đồng thời dẫn đầu chỉ số ROC-AUC đạt 0,999992 và PR-AUC đạt 0,999999, "
        "thời gian huấn luyện nhanh nhất chỉ 20,30 giây và đạt F1-Score 99,9955 phần trăm. Khi kiểm thử suy luận đơn luồng "
        "bằng C++ Booster trên Notebook 02 (trung bình 1.000 lần đo), độ trễ chỉ 0,0906 mili-giây mỗi luồng và tỷ lệ báo động giả trên "
        "tập Benign giữ ở mức 0,08 phần trăm, tức chỉ 81 trên 99.592 luồng sạch bị nhầm."
    ))

    # =========================================================================
    # SLIDE 8: 05 / KẾT QUẢ THỰC NGHIỆM (2/4) — CONFUSION MATRIX BINARY & MULTICLASS
    # =========================================================================
    s8 = prs.slides.add_slide(blank)
    set_bg(s8, C_LIGHT_BG)
    add_header(s8, "05 / KẾT QUẢ THỰC NGHIỆM (2/4)", "Ma Trận Nhầm Lẫn Nhị Phân & Đa Lớp 6 Hành Vi")
    add_footer(s8, 8)

    add_rounded_card(s8, 0.6, 1.28, 5.90, 4.65, bg_color=C_WHITE, border_color=C_BORDER)
    add_card_title(s8, 0.82, 1.40, 5.5, "LightGBM Nhị phân (TN=99.511 | FP=81 | FN=13)", size=15)
    add_fitted_picture(s8, "fig6_confusion_matrix.png", 0.72, 1.86, 5.66, 3.94)

    add_rounded_card(s8, 6.70, 1.28, 6.03, 4.65, bg_color=C_WHITE, border_color=C_BORDER)
    add_card_title(s8, 6.92, 1.40, 5.6, "LightGBM Đa lớp (Acc 99,94% | Macro F1 97,95%)", size=15)
    add_fitted_picture(s8, "figure_multiclass_confusion_matrix.png", 6.82, 1.86, 5.79, 3.94)

    add_rounded_card(s8, 0.6, 6.08, 12.13, 0.82, bg_color=C_TINT, border_color=C_TEAL, border_pt=1.0)
    add_bullets(s8, 0.82, 6.18, 11.7, 0.64, [
        ("Đọc sâu từng lớp", "Benign F1 99,96% | PortScan 99,97% | DDoS 99,98% | BruteForce 97,69% | C&C Generic 90,09% (Prec 84,33%) | Torii 2/2 trên Multiclass vs 0/2 trên Binary.")
    ], font_size=14, space_after=0, bullet_char="📌 ")

    set_notes(s8, (
        "Hai ma trận nhầm lẫn trên toàn bộ 1.139.259 luồng kiểm thử xác nhận chất lượng phân tách trên từng nhóm hành vi. "
        "Ở mô hình nhị phân bên trái, trong hơn một triệu luồng tấn công chỉ bỏ sót 13 luồng và trong gần 100 nghìn luồng "
        "sạch chỉ báo nhầm 81 luồng tương đương 0,08 phần trăm. Ở mô hình đa lớp 6 hành vi bên phải, độ chính xác tổng thể "
        "đạt 99,94 phần trăm và Macro F1 đạt 97,95 phần trăm; bốn lớp gồm Benign, PortScan, DDoS và Torii đều đạt F1 rất cao. "
        "Tuy nhiên, lớp C&C Generic có Precision 84,33 phần trăm nên F1 đạt 90,09 phần trăm, và đáng chú ý trên 2 mẫu Torii "
        "ở tập Test thì mô hình nhị phân ở ngưỡng 0,5 chỉ bắt được 0/2 trong khi đa lớp bắt đúng 2/2."
    ))

    # =========================================================================
    # SLIDE 9: 05 / KẾT QUẢ THỰC NGHIỆM (3/4) — SHAP & ABLATION
    # =========================================================================
    s9 = prs.slides.add_slide(blank)
    set_bg(s9, C_LIGHT_BG)
    add_header(s9, "05 / KẾT QUẢ THỰC NGHIỆM (3/4)", "Giải Thích Đặc Trưng (Native TreeSHAP) & Độ Bền Ablation")
    add_footer(s9, 9)

    add_rounded_card(s9, 0.6, 1.28, 5.90, 4.65, bg_color=C_WHITE, border_color=C_BORDER)
    add_card_title(s9, 0.82, 1.40, 5.5, "Native TreeSHAP (10.000 mẫu phân tầng Test)", size=15)
    add_fitted_picture(s9, "fig24_shap_summary.png", 0.72, 1.82, 5.66, 3.98)

    add_rounded_card(s9, 6.70, 1.28, 6.03, 4.65, bg_color=C_WHITE, border_color=C_BORDER)
    add_card_title(s9, 6.92, 1.40, 5.6, "True Retrain Ablation Study (Train lại thật 4,557M)", size=15)
    add_fitted_picture(s9, "ablation.png", 6.82, 1.82, 5.79, 3.98)

    add_rounded_card(s9, 0.6, 6.08, 12.13, 0.82, bg_color=C_TINT, border_color=C_TEAL, border_pt=1.0)
    add_bullets(s9, 0.82, 6.18, 11.7, 0.64, [
        ("Không lệ thuộc cổng cố định", "id.resp_p & proto dẫn đầu SHAP (1,81 và 1,73), nhưng khi bỏ CẢ 2 PORT thì F1 chỉ giảm -0,44% xuống 99,56% nhờ orig_ip_bytes & history.")
    ], font_size=14, space_after=0, bullet_char="📌 ")

    set_notes(s9, (
        "Để trả lời câu hỏi liệu mô hình có đang học vẹt số hiệu cổng hay không, nhóm thực hiện hai kiểm chứng độc lập. "
        "Biểu đồ bên trái dùng Native TreeSHAP trên 10.000 mẫu phân tầng cho thấy 4 đặc trưng có tác động mạnh nhất là "
        "cổng đích id.resp_p, giao thức proto, kích thước byte IP chiều gửi orig_ip_bytes và chuỗi lịch sử cờ history. "
        "Biểu đồ bên phải là kết quả huấn luyện lại mô hình thật trên toàn bộ tập Train khi lần lượt loại bỏ từng nhóm đặc trưng: "
        "dù gỡ bỏ hoàn toàn cả hai cột cổng nguồn và cổng đích, F1-Score chỉ giảm 0,44 phần trăm từ 99,9955 xuống 99,5554 phần trăm, "
        "chứng tỏ cây quyết định vẫn nhận diện vững vàng dựa trên cấu trúc gói tin."
    ))

    # =========================================================================
    # SLIDE 10: 05 / KẾT QUẢ THỰC NGHIỆM (4/4) — LOSO & OOD
    # =========================================================================
    s10 = prs.slides.add_slide(blank)
    set_bg(s10, C_LIGHT_BG)
    add_header(s10, "05 / KẾT QUẢ THỰC NGHIỆM (4/4)", "Kiểm Thử OOD / LOSO: Sức Mạnh & Điểm Mù Zero-Day")
    add_footer(s10, 10)

    add_rounded_card(s10, 0.6, 1.28, 7.25, 5.52, bg_color=C_WHITE, border_color=C_BORDER)
    add_card_title(s10, 0.82, 1.42, 6.8, "Ma trận 4-Scenario LOSO (Hold-out Benign Pool 50.000 mẫu Test)", size=15)
    add_fitted_picture(s10, "fig23_loso_ood_matrix.png", 0.72, 1.88, 7.01, 4.78)

    ood_cards = [
        (1.28, "Điểm mạnh: Tổng quát họ tương đồng", C_GREEN, [
            ("LOSO Muhstik", "Chưa thấy Muhstik khi train vẫn đạt F1 = 91,19% và ROC-AUC = 0,9595."),
        ]),
        (2.88, "Điểm mù ngưỡng 0,5 với Zero-day / C&C", C_RED, [
            ("Torii (Strict OOD)", "ROC-AUC = 0,9783–0,9998 nhưng ở ngưỡng 0,5 Recall chỉ 0/30 (Bundle: 11/30)."),
            ("Mirai-Var & Hakai", "F1@0,5 lần lượt còn 0,95% và 0% (Hakai trượt phân phối hoàn toàn)."),
        ]),
        (5.04, "Hàm ý thiết kế hệ thống IPS", C_TEAL_DARK, [
            ("Cần Hybrid-L2", "Không thể phó mặc cho ML đơn luồng ở ngưỡng 0,5 -> bổ sung tầng luật L2."),
        ]),
    ]
    for ty, ot, oc, opts in ood_cards:
        h_box = 1.44 if len(opts) == 1 else 2.00
        add_rounded_card(s10, 8.05, ty, 4.68, h_box, bg_color=C_WHITE, border_color=C_BORDER)
        add_card_title(s10, 8.26, ty + 0.14, 4.28, ot, color=oc, size=15)
        add_bullets(s10, 8.26, ty + 0.54, 4.28, h_box - 0.62, opts, font_size=14, space_after=5)

    set_notes(s10, (
        "Ở bài kiểm thử khắt khe nhất là Leave-One-Scenario-Out, nhóm rút hẳn từng họ mã độc khỏi tập Train và đánh giá "
        "cùng một tập 50.000 mẫu sạch trích từ tập Test để đảm bảo 0 phần trăm trùng lặp. Với họ Muhstik có hành vi gần tương đồng, "
        "mô hình vẫn đạt F1 91,19 phần trăm. Ngược lại, khi gặp mã độc khác hẳn phân phối hoặc ẩn mình ít gói như Torii, "
        "mô hình xếp hạng xác suất rất tốt với ROC-AUC từ 0,9783 tới 0,9998 nhưng xác suất thô vẫn thấp hơn ngưỡng cứng 0,5 "
        "nên Recall rớt về 0/30 ở Strict OOD và chỉ đạt 11/30 trên bundle đang chạy. Đây chính là lý do trực tiếp nhóm thiết kế "
        "thêm tầng Hybrid-L2 bù đắp cho ML thuần."
    ))

    # =========================================================================
    # SLIDE 11: 06 / HỆ THỐNG LIVE DEMO 3 BÊN (1/2) — ATTACKER, VICTIM & HARDENING
    # =========================================================================
    s11 = prs.slides.add_slide(blank)
    set_bg(s11, C_LIGHT_BG)
    add_header(s11, "06 / HỆ THỐNG LIVE DEMO 3 BÊN (1/2)", "Môi Trường Diễn Tập Thực Chiến & Hardening Bảo Mật")
    add_footer(s11, 11)

    add_rounded_card(s11, 0.6, 1.28, 6.25, 2.66, bg_color=C_WHITE, border_color=C_BORDER)
    add_card_title(s11, 0.80, 1.38, 5.85, "Bên 1: Attacker Botnet Console (:9090)", size=14.5)
    add_fitted_picture(s11, "attacker_console.png", 0.72, 1.74, 6.01, 2.12)

    add_rounded_card(s11, 0.6, 4.10, 6.25, 2.70, bg_color=C_WHITE, border_color=C_BORDER)
    add_card_title(s11, 0.80, 4.20, 5.85, "Bên 3: Victim SmartHome IoT (:8088 / Telnet :2323)", size=14.5)
    add_fitted_picture(s11, "victim_portal.png", 0.72, 4.56, 6.01, 2.16)

    add_rounded_card(s11, 7.05, 1.28, 5.68, 2.38, bg_color=C_WHITE, border_color=C_BORDER)
    add_card_title(s11, 7.28, 1.40, 5.25, "Vận hành 3 bên + Cầu nối Zeek conn.log", color=C_TEAL_DARK, size=15.5)
    add_bullets(s11, 7.28, 1.82, 5.25, 1.75, [
        ("5 Kịch bản thực tế", "4 Benign + 28 Malicious (Mirai S0, BruteForce, Torii C&C, Hajime DDoS)."),
        ("Bridge Zeek thật", "live_pcap_bridge.py chuẩn hóa '-'/(empty) thành 0,0 và UNKNOWN."),
    ], font_size=14, space_after=5)

    add_rounded_card(s11, 7.05, 3.84, 5.68, 2.96, bg_color=C_WHITE, border_color=C_BORDER)
    add_card_title(s11, 7.28, 3.98, 5.25, "6 lớp Hardening đã kiểm chứng 17/17 PyTest", color=C_DARK_BG, size=15.5)
    add_bullets(s11, 7.28, 4.42, 5.25, 2.25, [
        ("Chống bypass & XSS", "Kiểm tra IP-Blacklist trước; thoát HTML bằng escapeHtml()."),
        ("Auth, SSRF & RAM", "X-SOC-Token dùng hmac.compare_digest; chặn SSRF; MAX_TRACKED_IPS=10.000."),
        ("Victim Fail-Closed", "Kiểm tra Guardian trước khi mở khóa: 403 (BLOCK) / 503 (Mất NIDS)."),
    ], font_size=14, space_after=5)

    set_notes(s11, (
        "Mô hình demo của nhóm tách thành ba máy độc lập: giao diện tấn công ở cổng 9090 bắn ra 5 kịch bản "
        "gồm 4 luồng Benign sạch và 28 luồng mã độc, trong đó kịch bản Brute-Force mở cả kết nối TCP thật vào cổng Telnet 2323 "
        "của thiết bị IoT nạn nhân ở cổng 8088. Ngoài luồng mô phỏng, cầu nối Zeek conn.log đọc log mạng thật và chuẩn hóa "
        "an toàn mọi giá trị thiếu. Toàn bộ phần mềm demo đã được gia cố bảo mật và kiểm thử tự động đạt 17 trên 17 bài PyTest: "
        "kiểm tra IP-Blacklist trước để chống bypass, xác thực X-SOC-Token bằng hmac.compare_digest không nhúng token vào HTML, "
        "chặn XSS, chặn SSRF, giới hạn bộ nhớ và bảo đảm thiết bị Victim Fail-Closed trả HTTP 503 khi mất kết nối NIDS."
    ))

    # =========================================================================
    # SLIDE 12: 06 / HỆ THỐNG LIVE DEMO 3 BÊN (2/2) — SOC DASHBOARD HERO
    # =========================================================================
    s12 = prs.slides.add_slide(blank)
    set_bg(s12, C_LIGHT_BG)
    add_header(s12, "06 / HỆ THỐNG LIVE DEMO 3 BÊN (2/2)", "Trung Tâm Giám Sát SOC Dashboard & Độ Trễ Thực Tế")
    add_footer(s12, 12)

    add_rounded_card(s12, 0.6, 1.28, 8.20, 5.52, bg_color=C_WHITE, border_color=C_BORDER)
    add_card_title(s12, 0.82, 1.40, 7.75, "SOC Dashboard sau vòng chạy Hybrid-L2 (28/28 Malicious bị chặn, 0% FP)", size=15)
    add_fitted_picture(s12, "dashboard_demo.png", 0.74, 1.84, 7.92, 4.84)

    kpis_s12 = [
        (1.28, "9,72 ms", "Độ trễ HTTP E2E trung bình", "Đo 100 request qua /api/inspect_flow (P95 = 26,67 ms)", C_TEAL_DARK),
        (3.16, "0,56 ms", "Suy luận ML Guardian (EMA)", "Kết hợp Binary Booster + Multiclass 6 lớp + Hybrid-L2", C_DARK_BG),
        (5.04, "0 / 4", "Báo động giả trên Benign", "Giữ thông suốt hoàn toàn lưu lượng NTP, MQTT, SmartHome", C_GREEN),
    ]
    for ty, kval, klbl, ksub, kcol in kpis_s12:
        add_rounded_card(s12, 9.00, ty, 3.73, 1.76, bg_color=C_WHITE, border_color=C_BORDER)
        tb_k = s12.shapes.add_textbox(Inches(9.22), Inches(ty + 0.14), Inches(3.30), Inches(1.48))
        tf_k = tb_k.text_frame
        tf_k.word_wrap = True
        tf_k.margin_left = tf_k.margin_right = tf_k.margin_top = tf_k.margin_bottom = 0
        pk1 = tf_k.paragraphs[0]
        rk1 = pk1.add_run()
        rk1.text = kval
        rk1.font.name = FONT_HEADING
        rk1.font.size = Pt(30)
        rk1.font.bold = True
        rk1.font.color.rgb = kcol

        pk2 = tf_k.add_paragraph()
        pk2.space_before = Pt(2)
        rk2 = pk2.add_run()
        rk2.text = klbl
        rk2.font.name = FONT_BODY
        rk2.font.size = Pt(14.5)
        rk2.font.bold = True
        rk2.font.color.rgb = C_TEXT

        pk3 = tf_k.add_paragraph()
        pk3.space_before = Pt(3)
        rk3 = pk3.add_run()
        rk3.text = ksub
        rk3.font.name = FONT_BODY
        rk3.font.size = Pt(12.5)
        rk3.font.color.rgb = C_MUTED

    set_notes(s12, (
        "Ảnh chụp màn hình SOC Dashboard ghi nhận ngay sau vòng diễn tập thứ ba của chế độ Hybrid-L2 với "
        "blacklist đã được reset sạch trước mỗi vòng. Giao diện hiển thị rõ trạng thái Auto-Block đang bật, "
        "Hybrid-L2 đang bật, danh sách IP khóa cùng phân loại chi tiết từng họ tấn công từ mô hình đa lớp 6 lớp. "
        "Về hiệu năng thực tế qua HTTP cục bộ khi đo 100 request nối tiếp, độ trễ toàn trình trung bình đạt 9,72 mili-giây "
        "(P95 là 26,67 mili-giây), còn độ trễ xử lý trung bình trượt trên Guardian chỉ 0,56 mili-giây và không chặn nhầm "
        "bất kỳ luồng Benign hợp lệ nào trong 4 kịch bản sạch."
    ))

    # =========================================================================
    # SLIDE 13: 07 / ĐỐI SÁNH ML-ONLY VS HYBRID-L2 (CHỨNG MINH ĐÓNG GÓP L2)
    # =========================================================================
    s13 = prs.slides.add_slide(blank)
    set_bg(s13, C_LIGHT_BG)
    add_header(s13, "07 / ĐỐI SÁNH ML-ONLY VS HYBRID-L2", "Tác Động Của Phòng Thủ Lai 2 Tầng Trên 3 Vòng Reset Sạch")
    add_footer(s13, 13)

    add_rounded_card(s13, 0.6, 1.28, 7.60, 5.52, bg_color=C_WHITE, border_color=C_BORDER)
    add_card_title(s13, 0.82, 1.40, 7.15, "Đối sánh 5 kịch bản (Trung bình 3 vòng reset sạch Blacklist)", size=15)
    add_fitted_picture(s13, "demo_scenarios.png", 0.72, 1.84, 7.36, 4.84)

    add_rounded_card(s13, 8.40, 1.28, 4.33, 2.72, bg_color=C_WHITE, border_color=C_BORDER)
    add_card_title(s13, 8.60, 1.40, 3.95, "Tổng hợp 28 luồng tấn công", color=C_DARK_BG, size=15.5)

    tbl_s13 = s13.shapes.add_table(4, 3, Inches(8.60), Inches(1.86), Inches(3.93), Inches(1.92)).table
    tbl_s13.columns[0].width = Inches(1.65)
    tbl_s13.columns[1].width = Inches(1.18)
    tbl_s13.columns[2].width = Inches(1.10)
    for j, htxt in enumerate(["Lớp phòng vệ", "Chặn (Mal)", "Benign FP"]):
        style_cell(tbl_s13.cell(0, j), htxt, font_size=11, bold=True, color=C_WHITE, fill=C_DARK_BG, align=PP_ALIGN.LEFT if j == 0 else PP_ALIGN.RIGHT)
    r13 = [
        ["ML trực tiếp (L1)", "21/28 (75,0%)", "0/4 (0%)"],
        ["ML + IP-Blacklist", "27/28 (96,4%)", "0/4 (0%)"],
        ["Hybrid-L2", "28/28 (100%)", "0/4 (0%)"],
    ]
    for i, rdata in enumerate(r13, 1):
        win = (i == 3)
        bg = C_TEAL_SOFT if win else (C_WHITE if i % 2 == 1 else C_TINT)
        fg = C_TEAL_DARK if win else C_TEXT
        for j, val in enumerate(rdata):
            style_cell(tbl_s13.cell(i, j), val, font_size=11, bold=win, color=fg, fill=bg, align=PP_ALIGN.LEFT if j == 0 else PP_ALIGN.RIGHT)

    add_rounded_card(s13, 8.40, 4.18, 4.33, 2.62, bg_color=C_WHITE, border_color=C_TEAL, border_pt=1.2)
    add_card_title(s13, 8.60, 4.32, 3.95, "Phân tích đóng góp từng lớp", color=C_TEAL_DARK, size=15.5)
    add_bullets(s13, 8.60, 4.78, 3.95, 1.90, [
        ("ML trực tiếp 21/28", "Bắt 100% BruteForce (6/6), Hajime (10/10), 4/8 Mirai, 1/4 Torii."),
        ("IP-Blacklist bù 6/28", "Khóa tức thì 4 gói Mirai và 2 gói Torii tiếp theo từ IP đã lộ."),
        ("Hybrid-L2 bù 1/28", "Bắt trọn gói Torii C&C đầu tiên tại cổng 4444/6667/8443."),
    ], font_size=14, space_after=5)

    set_notes(s13, (
        "Đây là biểu đồ chứng minh định lượng cho kiến trúc phòng thủ hai tầng sau khi reset sạch hoàn toàn IP-Blacklist "
        "trước mỗi vòng để tránh nhiễm chéo dữ liệu giữa các lượt chạy. Mô hình LightGBM trực tiếp phát hiện 21/28 luồng tấn công "
        "tức 75 phần trăm. Khi bật khóa IP-Blacklist ở chế độ ML-Only, hệ thống chặn được 27/28 luồng nhờ khóa tiếp các luồng "
        "sau từ cùng IP nguồn, nhưng vẫn để lọt đúng 1 luồng Torii C&C đầu tiên. Khi kích hoạt Hybrid-L2, luật L2 nhận diện ngay "
        "luồng Torii C&C đầu tiên đó, nâng tổng tỷ lệ chặn lên 28/28 đạt 100 phần trăm trong khi vẫn giữ 0/4 báo động giả."
    ))

    # =========================================================================
    # SLIDE 14: 08 / KẾT LUẬN & HƯỚNG PHÁT TRIỂN (DARK EXECUTIVE CLOSING)
    # =========================================================================
    s14 = prs.slides.add_slide(blank)
    set_bg(s14, C_DARK_BG)

    tb_e14 = s14.shapes.add_textbox(Inches(0.7), Inches(0.32), Inches(11.9), Inches(0.30))
    re14 = tb_e14.text_frame.paragraphs[0].add_run()
    re14.text = "08 / KẾT LUẬN & HƯỚNG PHÁT TRIỂN"
    re14.font.name = FONT_BODY
    re14.font.size = Pt(12)
    re14.font.bold = True
    re14.font.color.rgb = C_TEAL_BRIGHT

    tb_t14 = s14.shapes.add_textbox(Inches(0.7), Inches(0.62), Inches(11.9), Inches(0.65))
    rt14 = tb_t14.text_frame.paragraphs[0].add_run()
    rt14.text = "Tổng Kết Nghiên Cứu & Hướng Nâng Cấp Tiếp Theo"
    rt14.font.name = FONT_HEADING
    rt14.font.size = Pt(28)
    rt14.font.bold = True
    rt14.font.color.rgb = C_WHITE

    add_rounded_card(s14, 0.7, 1.52, 5.82, 3.92, bg_color=C_DARK_CARD, border_color=C_TEAL, border_pt=1.2)
    add_card_title(s14, 0.98, 1.72, 5.25, "Kết luận cốt lõi", color=C_TEAL_BRIGHT, size=18)
    add_bullets(s14, 0.98, 2.24, 5.25, 3.00, [
        ("Pipeline sạch & tái lập", "4,557M Train / 1,139M Test, 12 đặc trưng hành vi với OrdinalEncoder chống rò rỉ."),
        ("Hiệu năng LightGBM", "Acc 99,99%, ROC-AUC 0,999992, Benign FPR 0,08%, Booster 0,0906 ms/flow."),
        ("Kiến trúc Hybrid-L2", "Kết hợp ML + IP-Blacklist + Hybrid-L2 đạt 28/28 (100%) trên Live Demo 3 bên."),
    ], font_size=14.5, text_color=C_LIGHT_TEXT, kw_color=C_TEAL_BRIGHT, space_after=10)

    add_rounded_card(s14, 6.81, 1.52, 5.82, 3.92, bg_color=C_DARK_CARD, border_color=C_TEAL, border_pt=1.2)
    add_card_title(s14, 7.09, 1.72, 5.25, "Hạn chế & Hướng phát triển", color=C_TEAL_BRIGHT, size=18)
    add_bullets(s14, 7.09, 2.24, 5.25, 3.00, [
        ("Hiệu chỉnh ngưỡng xác suất", "Tối ưu ngưỡng động theo tập validation thay vì giữ cứng 0,5 cho C&C ẩn danh."),
        ("Đặc trưng cửa sổ thời gian", "Đưa trực tiếp số cổng/giây theo IP nguồn vào vector đầu vào của mô hình ML."),
        ("Phát hiện bất thường mới", "Bổ sung IsolationForest / Autoencoder học lớp Benign để bắt zero-day như Hakai."),
    ], font_size=14.5, text_color=C_LIGHT_TEXT, kw_color=C_TEAL_BRIGHT, space_after=10)

    # Banner Teal đáy giống mhmm_s19
    add_rounded_card(s14, 0.7, 5.74, 11.93, 1.15, bg_color=C_TEAL, border_color=None, radius=0.04)
    tb_bl = s14.shapes.add_textbox(Inches(0.98), Inches(5.92), Inches(7.4), Inches(0.82))
    tf_bl = tb_bl.text_frame
    tf_bl.word_wrap = True
    pbl1 = tf_bl.paragraphs[0]
    rbl1 = pbl1.add_run()
    rbl1.text = "KHO MÃ NGUỒN, 2 NOTEBOOK & LIVE DEMO 3 BÊN:"
    rbl1.font.name = FONT_BODY
    rbl1.font.size = Pt(12.5)
    rbl1.font.bold = True
    rbl1.font.color.rgb = C_WHITE

    pbl2 = tf_bl.add_paragraph()
    pbl2.space_before = Pt(3)
    rbl2 = pbl2.add_run()
    rbl2.text = "https://github.com/vcongggggg/iot-botnet-detection-ml"
    rbl2.font.name = FONT_BODY
    rbl2.font.size = Pt(14)
    rbl2.font.bold = True
    rbl2.font.color.rgb = C_WHITE

    tb_br = s14.shapes.add_textbox(Inches(8.35), Inches(5.92), Inches(4.02), Inches(0.82))
    tf_br = tb_br.text_frame
    tf_br.word_wrap = True
    pbr1 = tf_br.paragraphs[0]
    pbr1.alignment = PP_ALIGN.RIGHT
    rbr1 = pbr1.add_run()
    rbr1.text = "CẢM ƠN THẦY CÔ ĐÃ LẮNG NGHE!"
    rbr1.font.name = FONT_BODY
    rbr1.font.size = Pt(15)
    rbr1.font.bold = True
    rbr1.font.color.rgb = C_WHITE

    pbr2 = tf_br.add_paragraph()
    pbr2.alignment = PP_ALIGN.RIGHT
    pbr2.space_before = Pt(3)
    rbr2 = pbr2.add_run()
    rbr2.text = "Sẵn sàng Demo trực tiếp & Q&A"
    rbr2.font.name = FONT_BODY
    rbr2.font.size = Pt(13)
    rbr2.font.italic = True
    rbr2.font.color.rgb = C_LIGHT_TEXT

    set_notes(s14, (
        "Tóm lại, đồ án đã xây dựng trọn vẹn từ khâu hợp nhất và làm sạch 5,69 triệu luồng IoT-23 theo quy trình "
        "chống rò rỉ dữ liệu, lựa chọn LightGBM đạt Accuracy 99,99 phần trăm và suy luận đơn luồng 0,0906 mili-giây (Notebook 02), "
        "cho tới hệ thống Live Demo 3 bên đạt 28/28 tức 100 phần trăm khi kết hợp Hybrid-L2. Nhóm cũng thẳng thắn nhìn nhận "
        "hạn chế tại ngưỡng 0,5 đối với các họ zero-day như Hakai và đề xuất ba hướng phát triển tiếp theo: hiệu chỉnh "
        "ngưỡng xác suất động, đưa đặc trưng cửa sổ thời gian vào thẳng mô hình ML và tích hợp bộ phát hiện bất thường "
        "không giám sát. Nhóm xin cảm ơn thầy cô và sẵn sàng chạy demo trực tiếp hoặc giải đáp các câu hỏi phản biện."
    ))

    prs.save(OUTPUT_PPTX)
    print(f"[+] Đã xuất Slide mới tại: {OUTPUT_PPTX} ({len(prs.slides)} slides)")


def export_pptx_to_pdf(pptx_path: str = OUTPUT_PPTX, pdf_path: str = OUTPUT_PDF):
    import win32com.client
    ppt = win32com.client.DispatchEx("PowerPoint.Application")
    pres = ppt.Presentations.Open(os.path.abspath(pptx_path), ReadOnly=1, Untitled=0, WithWindow=0)
    try:
        pres.SaveAs(os.path.abspath(pdf_path), 32)
    finally:
        pres.Close()
        ppt.Quit()
    print(f"[+] Đã xuất Slide PDF thành công tại: {pdf_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build Slide_Thuyet_Trinh_IoT_Botnet_ML_Nhom4.pptx (+ optional PDF export)")
    parser.add_argument("--export-pdf", action="store_true", help="Export PPTX to PDF via PowerPoint COM")
    args = parser.parse_args()
    build_presentation()
    if args.export_pdf:
        export_pptx_to_pdf()
