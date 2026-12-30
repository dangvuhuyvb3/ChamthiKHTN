"""Mẫu phiếu KHTN-thi học kì (2 mặt, 3 phân môn THCS) có định vị ArUco dưới đường cắt phách."""
import copy
from functools import lru_cache
from pathlib import Path

from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from omrkit import Template
from omrkit.generator.pdf_sheet import _aruco_image_reader
from omrkit.io.pdf_fonts import get_pdf_fonts

PX = 200 / 25.4
PT = 72 / 25.4
PAGE_W_MM = 210.0
PAGE_H_MM = 297.0
PAGE_W_PT = PAGE_W_MM * PT
PAGE_H_PT = PAGE_H_MM * PT
CUT_Y_MM = 34.5

KHTN_NAME = "KHTN-thi học kì"

KHTN_SECTIONS = [
    {
        "id": "nl",
        "name": "Năng lượng và sự biến đổi",
        "short": "Năng lượng",
        "tn": [1, 2, 3, 4],
        "ds": [1],
        "tln": [1, 2],
        "essay_labels": "Câu 8, Câu 9",
    },
    {
        "id": "ch",
        "name": "Chất và sự biến đổi chất",
        "short": "Chất & SBĐC",
        "tn": [5, 6, 7, 8],
        "ds": [2],
        "tln": [3, 4],
        "essay_labels": "Câu 17, Câu 18",
    },
    {
        "id": "vs",
        "name": "Vật sống",
        "short": "Vật sống",
        "tn": [9, 10, 11, 12],
        "ds": [],
        "tln": [5, 6, 7, 8],
        "essay_labels": "Câu 27, Câu 28",
    },
]

def khtn_preset(name=KHTN_NAME):
    return {
        "name": name,
        "layout": "khtn_hk",
        "tn": 12,
        "tn_pts": 0.25,
        "ds": 2,
        "ds_pts": [0.1, 0.25, 0.5, 1.0],
        "tln": 8,
        "tln_pts": 0.25,
        "manual": 0,  # Tự luận GV chấm tay; nhập vào app là tùy chọn theo từng phân môn
        "labels": {
            "tn": [1, 2, 3, 4, 10, 11, 12, 13, 19, 20, 21, 22],
            "ds": [5, 14],
            "tln": [6, 7, 15, 16, 23, 24, 25, 26],
        },
        "sections": copy.deepcopy(KHTN_SECTIONS),
        "keys": {},
    }

_SERIF_CANDIDATES = (
    ("C:/Windows/Fonts/times.ttf", "C:/Windows/Fonts/timesbd.ttf", "C:/Windows/Fonts/timesi.ttf"),
    ("/System/Library/Fonts/Supplemental/Times New Roman.ttf",
     "/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf",
     "/System/Library/Fonts/Supplemental/Times New Roman Italic.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSerifCondensed.ttf",
     "/usr/share/fonts/truetype/dejavu/DejaVuSerifCondensed-Bold.ttf",
     "/usr/share/fonts/truetype/dejavu/DejaVuSerifCondensed-Italic.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
     "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
     "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf"),
)

@lru_cache(maxsize=1)
def get_exam_fonts():
    """Trả về (regular, bold, italic, unicode_ready) ưu tiên font có chân sắc nét cho phiếu thi."""
    registered = set(pdfmetrics.getRegisteredFontNames())
    for reg_p, bold_p, ital_p in _SERIF_CANDIDATES:
        if Path(reg_p).is_file() and Path(bold_p).is_file():
            try:
                if "ExamSerif" not in registered:
                    pdfmetrics.registerFont(TTFont("ExamSerif", reg_p))
                if "ExamSerif-Bold" not in registered:
                    pdfmetrics.registerFont(TTFont("ExamSerif-Bold", bold_p))
                if Path(ital_p).is_file():
                    if "ExamSerif-Italic" not in registered:
                        pdfmetrics.registerFont(TTFont("ExamSerif-Italic", ital_p))
                    ital_name = "ExamSerif-Italic"
                else:
                    ital_name = "ExamSerif"
                return ("ExamSerif", "ExamSerif-Bold", ital_name, True)
            except Exception:
                continue
    f = get_pdf_fonts()
    return (f.regular, f.bold, f.regular, f.unicode_ready)

def _Y(y_mm):
    return PAGE_H_PT - y_mm * PT

def _draw_scissors(pdf, x_mm, y_mm):
    """Vẽ biểu tượng cái kéo sắc nét bằng vector tại đường cắt phách."""
    pdf.saveState()
    pdf.setStrokeColor(colors.black)
    pdf.setLineWidth(0.75)
    pdf.circle((x_mm + 1.1) * PT, _Y(y_mm - 1.15), 0.85 * PT, stroke=1, fill=0)
    pdf.circle((x_mm + 1.1) * PT, _Y(y_mm + 1.15), 0.85 * PT, stroke=1, fill=0)
    pdf.line((x_mm + 1.8) * PT, _Y(y_mm - 0.65), (x_mm + 5.2) * PT, _Y(y_mm + 1.15))
    pdf.line((x_mm + 1.8) * PT, _Y(y_mm + 0.65), (x_mm + 5.2) * PT, _Y(y_mm - 1.15))
    pdf.restoreState()

def _draw_cut_line(pdf, y_mm):
    _draw_scissors(pdf, 7.0, y_mm)
    pdf.saveState()
    pdf.setStrokeColor(colors.black)
    pdf.setLineWidth(0.65)
    pdf.setDash(4.5, 3.0)
    pdf.line(13.5 * PT, _Y(y_mm), 203.0 * PT, _Y(y_mm))
    pdf.restoreState()

def _fmt_pts(v):
    return f"{v:g}".replace(".", ",")

def make_khtn_sheet(cfg, d):
    """Tạo phiếu thi KHTN 2 mặt sắc nét (phieu.pdf) và file tọa độ OMR (template.json)."""
    d = Path(d)
    reg, bold, ital, _ = get_exam_fonts()
    pdf = Canvas(str(d / "phieu.pdf"), pagesize=(PAGE_W_PT, PAGE_H_PT))
    pdf.setTitle(cfg.get("name", KHTN_NAME))

    def txt(x, y, s, size=8.5, font=reg):
        pdf.setFont(font, size)
        pdf.drawString(x * PT, _Y(y), s)

    def ctxt(x, y, s, size=8.5, font=reg):
        pdf.setFont(font, size)
        pdf.drawCentredString(x * PT, _Y(y), s)

    def rtxt(x, y, s, size=8.5, font=reg):
        pdf.setFont(font, size)
        pdf.drawRightString(x * PT, _Y(y), s)

    def rect(x, y, w, h, lw=0.65, radius=0.0, dash=None):
        pdf.saveState()
        pdf.setStrokeColor(colors.black)
        pdf.setLineWidth(lw)
        if dash:
            pdf.setDash(*dash)
        if radius > 0:
            pdf.roundRect(x * PT, _Y(y + h), w * PT, h * PT, radius * PT, stroke=1, fill=0)
        else:
            pdf.rect(x * PT, _Y(y + h), w * PT, h * PT, stroke=1, fill=0)
        pdf.restoreState()

    def line(x1, y1, x2, y2, lw=0.65, dash=None):
        pdf.saveState()
        pdf.setStrokeColor(colors.black)
        pdf.setLineWidth(lw)
        if dash:
            pdf.setDash(*dash)
        pdf.line(x1 * PT, _Y(y1), x2 * PT, _Y(y2))
        pdf.restoreState()

    def field_line(x1, y, label, x_end, size=8.5, font=reg):
        txt(x1, y, label, size, font)
        start_mm = x1 + stringWidth(label, font, size) / PT + 1.0
        if start_mm < x_end:
            line(start_mm, y + 0.3, x_end, y + 0.3, lw=0.45, dash=(0.8, 1.6))

    # =========================================================================
    # MẶT 1: PHẦN PHÁCH + THÔNG TIN + 3 PHÂN MÔN TRẮC NGHIỆM + 4 MÃ ĐỊNH VỊ ARUCO
    # =========================================================================
    pdf.setStrokeColor(colors.black)
    pdf.setFillColor(colors.black)

    rect(6.0, 4.5, 198.0, 288.0, lw=0.8)

    # --- 1. PHẦN PHÁCH TRÊN ĐƯỜNG CẮT (y = 4.5 .. 31.5 mm) ---
    line(6.0, 19.0, 204.0, 19.0, lw=0.65)
    line(6.0, 31.5, 204.0, 31.5, lw=0.65)
    line(130.0, 4.5, 130.0, 19.0, lw=0.65)

    field_line(8.5, 8.8, "1. Hội đồng thi:", 127.5)
    field_line(8.5, 13.0, "2. Họ và tên thí sinh:", 127.5)
    field_line(8.5, 17.2, "3. Số báo danh:", 82.0)
    field_line(84.5, 17.2, "4. Lớp:", 127.5)

    field_line(132.5, 8.8, "5. Kỳ thi:", 201.5)
    field_line(132.5, 13.0, "6. Ngày thi:", 201.5)
    field_line(132.5, 17.2, "7. Phòng thi:", 201.5)

    cols_x = [6.0, 62.0, 84.0, 114.0, 130.0, 167.0, 204.0]
    for cx in cols_x[1:-1]:
        line(cx, 19.0, cx, 31.5, lw=0.65)
    txt(8.5, 26.5, "MÔN THI: KHOA HỌC TỰ NHIÊN", 8.3, bold)
    ctxt(73.0, 22.8, "Mã đề thi", 8.0, bold)
    for bi in range(3):
        rect(65.5 + bi * 5.0, 24.4, 4.6, 5.2, lw=0.6)
    ctxt(99.0, 22.8, "Số phách", 8.5, bold)
    ctxt(122.0, 22.8, "STT", 8.5, bold)
    ctxt(148.5, 22.8, "Giám thị 1", 8.5, bold)
    ctxt(185.5, 22.8, "Giám thị 2", 8.5, bold)

    # Đường cắt phách (đồng bộ y = 34.5 mm ở cả 2 mặt)
    _draw_cut_line(pdf, CUT_Y_MM)

    # --- 2. BỐN MÃ ĐỊNH VỊ ARUCO (12x12 mm, NẰM DƯỚI ĐƯỜNG CẮT PHÁCH) ---
    marker_mm = 12.0
    corners = [
        (14.5, 43.5),   # ID 0: Trên-Trái
        (195.5, 43.5),  # ID 1: Trên-Phải
        (195.5, 284.5), # ID 2: Dưới-Phải
        (14.5, 284.5),  # ID 3: Dưới-Trái
    ]
    for i, (cx, cy) in enumerate(corners):
        pdf.drawImage(
            _aruco_image_reader(i),
            (cx - marker_mm / 2) * PT,
            _Y(cy + marker_mm / 2),
            marker_mm * PT,
            marker_mm * PT,
        )

    blocks = []

    def add_block(name, labels, opts, x0, y0, r_mm, bg_mm, lg_mm, vertical=False, group=None):
        """Vẽ các ô tròn OMR sắc nét và ghi tọa độ chính xác vào danh sách blocks."""
        blocks.append(
            dict(
                name=name,
                labels=labels,
                options=opts,
                origin=[x0 * PX, y0 * PX],
                bubble_radius=r_mm * PX,
                bubbles_gap=bg_mm * PX,
                labels_gap=lg_mm * PX,
                direction="vertical" if vertical else "horizontal",
                field_type="grid_digits" if vertical else "mcq",
                group_as=group,
            )
        )
        pdf.saveState()
        pdf.setStrokeColor(colors.black)
        pdf.setLineWidth(0.75)
        for fi in range(len(labels)):
            for oi in range(len(opts)):
                bx, by = (x0 + fi * lg_mm, y0 + oi * bg_mm) if vertical else (x0 + oi * bg_mm, y0 + fi * lg_mm)
                pdf.circle(bx * PT, _Y(by), r_mm * PT, stroke=1, fill=0)
        pdf.restoreState()

    # --- 3. BẢNG ĐIỂM + LƯU Ý THÍ SINH + MÃ ĐỀ THI (y = 38.0 .. 92.0 mm) ---
    tx, tw = 23.0, 129.0
    rect(tx, 38.0, tw, 34.0, lw=0.65)
    line(tx, 49.0, tx + tw, 49.0, lw=0.65)
    line(tx, 60.5, tx + tw, 60.5, lw=0.65)

    ctxt(tx + tw / 2, 42.3,
         "Điểm từng phần: Năng lượng và sự biến đổi: ...... | Chất và sự biến đổi chất: ......",
         7.1, bold)
    ctxt(tx + tw / 2, 46.8, "Vật sống: .........  |  Tổng điểm: .........", 7.8, bold)

    # Căn thẳng 2 đường kẻ dọc chính (38 mm, 84 mm) xuyên suốt cả 2 dòng cho cân đối
    for dx in (38.0, 84.0):
        line(tx + dx, 49.0, tx + dx, 72.0, lw=0.65)
    line(tx + 110.0, 49.0, tx + 110.0, 60.5, lw=0.65)

    ctxt(tx + 19.0, 52.8, "Viết bằng số", 8.0, bold)
    ctxt(tx + 61.0, 52.8, "Viết bằng chữ", 8.0, bold)
    ctxt(tx + 97.0, 52.8, "Số phách", 8.0, bold)
    ctxt(tx + 119.5, 52.8, "STT", 8.0, bold)

    ctxt(tx + 19.0, 64.3, "Giám khảo 1", 8.0, bold)
    ctxt(tx + 61.0, 64.3, "Giám khảo 2", 8.0, bold)
    ctxt(tx + 106.5, 64.3, "Số tờ", 8.0, bold)
    ctxt(tx + 106.5, 69.8, "................ tờ", 8.0, reg)

    rect(tx, 74.0, tw, 18.0, lw=0.65, radius=2.5, dash=(3.0, 2.0))
    note_hdr = "Thí sinh lưu ý: "
    txt(tx + 2.5, 78.2, note_hdr, 7.6, bold)
    nh_w = stringWidth(note_hdr, bold, 7.6) / PT
    txt(tx + 2.5 + nh_w, 78.2, "- Giữ cho phiếu phẳng, không bôi bẩn, tẩy xóa, không ghi đè lên 4 ô mã", 7.4, reg)
    txt(tx + 2.5, 82.1, "định vị ở 4 góc để phần mềm chấm tự động; ghi đầy đủ các mục theo hướng dẫn.", 7.4, reg)
    txt(tx + 2.5, 86.2, "- Dùng bút chì đen hoặc bút mực tô đậm, tô kín một ô tròn tương ứng với Mã đề thi", 7.4, reg)
    txt(tx + 2.5, 90.1, "và Đáp án đúng cho từng câu trắc nghiệm.", 7.4, reg)

    # Khối Mã đề thi bên phải
    mx = 158.0
    ctxt(mx + 11.5, 40.8, "Mã đề thi", 8.5, bold)
    for bi in range(3):
        rect(mx + 2.0 + bi * 5.2, 42.3, 4.8, 4.6, lw=0.6)
    digits = [str(i) for i in range(10)]
    m_x0, m_y0, m_r, m_bg, m_lg = mx + 4.4, 50.4, 1.4, 4.2, 5.2
    rect(mx + 1.8, 48.0, 15.6, 42.6, lw=0.45)
    line(mx + 7.0, 48.0, mx + 7.0, 90.6, lw=0.35)
    line(mx + 12.2, 48.0, mx + 12.2, 90.6, lw=0.35)
    add_block("MADE", [f"MADE{i}" for i in range(3)], digits, m_x0, m_y0, m_r, m_bg, m_lg, True, "MADE")
    for di, dch in enumerate(digits):
        ctxt(mx + 20.6, m_y0 + di * m_bg + 0.9, dch, 7.2, bold)

    # --- HÀM VẼ TỪNG KHỐI CÂU HỎI ---
    tn_pts_s = _fmt_pts(cfg.get("tn_pts", 0.25))
    ds_max_s = _fmt_pts(cfg.get("ds_pts", [0.1, 0.25, 0.5, 1.0])[-1])
    tln_pts_s = _fmt_pts(cfg.get("tln_pts", 0.25))
    tln_opts = ["-", ","] + digits

    def draw_tn_box(x, y, w, h, internal_start, q_labels):
        rect(x, y, w, h, lw=0.65)
        ctxt(x + w / 2, y + 4.4, "TN 4 lựa chọn", 8.5, bold)
        ctxt(x + w / 2, y + 8.4, f"({tn_pts_s} điểm/câu)", 7.8, bold)
        col_x0 = x + 19.5
        col_gap = 6.5
        row_y0 = y + 19.0
        row_gap = 7.2
        for ci, opt in enumerate("ABCD"):
            ctxt(col_x0 + ci * col_gap, y + 14.0, opt, 8.0, bold)
        for ri, ql in enumerate(q_labels):
            rtxt(col_x0 - 4.5, row_y0 + ri * row_gap + 1.0, f"Câu {ql}", 8.0, reg)
        add_block(
            f"tn_{internal_start}",
            [f"tn{internal_start + i}" for i in range(len(q_labels))],
            list("ABCD"),
            col_x0,
            row_y0,
            1.6,
            col_gap,
            row_gap,
            vertical=False,
        )

    def draw_ds_box(x, y, w, h, ds_idx, q_label):
        rect(x, y, w, h, lw=0.65)
        ctxt(x + w / 2, y + 4.4, "TN đúng sai", 8.5, bold)
        ctxt(x + w / 2, y + 8.4, f"Câu {q_label} ({ds_max_s} điểm)", 7.8, bold)
        col_x0 = x + 16.0
        col_gap = 12.0
        row_y0 = y + 19.0
        row_gap = 7.2
        ctxt(col_x0, y + 14.0, "Đúng", 8.0, bold)
        ctxt(col_x0 + col_gap, y + 14.0, "Sai", 8.0, bold)
        for ri, sub in enumerate("abcd"):
            rtxt(col_x0 - 5.0, row_y0 + ri * row_gap + 1.0, f"{sub}.", 8.0, reg)
        add_block(
            f"ds{ds_idx}",
            [f"ds{ds_idx}{sub}" for sub in "abcd"],
            ["Đ", "S"],
            col_x0,
            row_y0,
            1.6,
            col_gap,
            row_gap,
            vertical=False,
        )

    def draw_tln_box(x, y, w, h, tln_items):
        rect(x, y, w, h, lw=0.65)
        ctxt(x + w / 2, y + 3.6, "Trả lời ngắn", 8.5, bold)
        n = len(tln_items)
        slot_w = w / n
        r_mm = 1.30
        bg_mm = 3.38
        lg_mm = 4.6
        y_q = y + 7.7
        box_y = y + 8.9
        box_h = 3.5
        y0 = y + 14.4
        for si, (tidx, ql) in enumerate(tln_items):
            sx = x + si * slot_w
            cx = sx + slot_w / 2
            ctxt(cx, y_q, f"Câu {ql} ({tln_pts_s} điểm)", 7.5, bold)
            first_cx = cx - 1.5 * lg_mm + 1.6
            for bi in range(4):
                rect(first_cx + bi * lg_mm - 2.1, box_y, 4.2, box_h, lw=0.5)
            for oi, sym in enumerate(tln_opts):
                rtxt(first_cx - 2.8, y0 + oi * bg_mm + 0.85, sym, 6.8, bold if sym in ("-", ",") else reg)
            add_block(
                f"tln{tidx}",
                [f"tln{tidx}_{bi}" for bi in range(4)],
                tln_opts,
                first_cx,
                y0,
                r_mm,
                bg_mm,
                lg_mm,
                vertical=True,
            )

    # --- 4. PHÂN MÔN 1: NĂNG LƯỢNG VÀ SỰ BIẾN ĐỔI ---
    y1 = 97.5
    txt(11.0, y1 - 1.5, "NĂNG LƯỢNG VÀ SỰ BIẾN ĐỔI (Điểm: ......................)", 8.8, bold)
    draw_tn_box(11.0, y1, 45.0, 55.0, 1, [1, 2, 3, 4])
    draw_ds_box(59.0, y1, 38.0, 55.0, 1, 5)
    draw_tln_box(100.0, y1, 99.0, 55.0, [(1, 6), (2, 7)])

    # --- 5. PHÂN MÔN 2: CHẤT VÀ SỰ BIẾN ĐỔI CHẤT ---
    y2 = 158.5
    txt(11.0, y2 - 1.5, "CHẤT VÀ SỰ BIẾN ĐỔI CHẤT (Điểm: ......................)", 8.8, bold)
    draw_tn_box(11.0, y2, 45.0, 55.0, 5, [10, 11, 12, 13])
    draw_ds_box(59.0, y2, 38.0, 55.0, 2, 14)
    draw_tln_box(100.0, y2, 99.0, 55.0, [(3, 15), (4, 16)])

    # --- 6. PHÂN MÔN 3: VẬT SỐNG ---
    y3 = 219.5
    txt(11.0, y3 - 1.5, "VẬT SỐNG (Điểm: ......................)", 8.8, bold)
    draw_tn_box(11.0, y3, 45.0, 55.0, 9, [19, 20, 21, 22])
    draw_tln_box(59.0, y3, 140.0, 55.0, [(5, 23), (6, 24), (7, 25), (8, 26)])

    # =========================================================================
    # MẶT 2: PHẦN CẮT PHÁCH + TỰ LUẬN 3 PHÂN MÔN
    # =========================================================================
    pdf.showPage()
    pdf.setStrokeColor(colors.black)
    pdf.setFillColor(colors.black)

    rect(6.0, 4.5, 198.0, 288.0, lw=0.8)
    ctxt(105.0, 21.0, "PHẦN CẮT PHÁCH", 11.5, bold)
    _draw_cut_line(pdf, CUT_Y_MM)

    essay_sections = [
        (CUT_Y_MM, 120.5, True, "NĂNG LƯỢNG VÀ SỰ BIẾN ĐỔI (Câu 8, Câu 9)"),
        (120.5, 206.5, False, "CHẤT VÀ SỰ BIẾN ĐỔI CHẤT (Câu 17, Câu 18)"),
        (206.5, 292.5, False, "VẬT SỐNG (Câu 27, Câu 28)"),
    ]
    for y_top, y_bot, show_tl_label, heading in essay_sections:
        if y_top > CUT_Y_MM:
            line(6.0, y_top, 204.0, y_top, lw=0.75)
        if show_tl_label:
            txt(13.0, y_top + 7.5, "TỰ LUẬN", 10.5, bold)
        ctxt(108.0 if show_tl_label else 105.0, y_top + 7.5, heading, 10.5, bold)
        first_line = y_top + 15.0
        step = 6.7
        for li in range(11):
            ly = first_line + li * step
            if ly < y_bot - 3.0:
                line(13.0, ly, 197.0, ly, lw=0.55, dash=(0.9, 2.2))

    pdf.save()

    Template(
        name="khtn_hk",
        page_width=round(PAGE_W_MM * PX),
        page_height=round(PAGE_H_MM * PX),
        registration={"mode": "aruco", "target_corners": [(x * PX, y * PX) for x, y in corners]},
        blocks=blocks,
    ).to_file(d / "template.json")
