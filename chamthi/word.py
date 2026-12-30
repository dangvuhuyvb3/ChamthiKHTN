"""Đọc "Hướng dẫn chấm" dạng Word: bảng ngoài có cột Dạng/Câu, nội dung (chứa bảng đáp án), Điểm."""
import logging, re
import docx
from . import core

log = logging.getLogger(__name__)
CODE = re.compile(r"^(?:Mã đề\s*)?(\d{3})$")
MANUAL_HINTS = ("tự luận", "trả lời ngắn", "tln", "chấm tay", "viết")

def nums(s):
    return [float(x.replace(",", ".")) for x in re.findall(r"\d+(?:[.,]\d+)?", s)]

def pairs(grid, qs):
    """Trả về (mã đề, câu, giá trị) cho cả 3 kiểu bảng đáp án."""
    head, body = grid[0], grid[1:]
    if all(CODE.match(c) for c in head):  # mỗi ô "Câu 19: A"
        for row in body:
            for code, cell in zip(head, row):
                m = re.match(r"Câu\s*(\d+)\s*:\s*(.+)", cell, re.S)
                if m:
                    yield CODE.match(code)[1], int(m[1]), m[2]
    elif all(CODE.match(c) for c in head[1:]):  # dòng là câu, cột là mã
        for row in body:
            for code, cell in zip(head[1:], row[1:]):
                yield CODE.match(code)[1], int(row[0]), cell
    else:  # dòng là mã, cột là câu hoặc ý a-d
        for row in body:
            if CODE.match(row[0]):
                if head[1].lower() == "a":
                    yield row[0], qs[0], "".join(row[1:])
                else:
                    for q, cell in zip(head[1:], row[1:]):
                        yield row[0], int(q), cell

def read(path):
    """Trả về (cấu hình đợt chấm, bản tóm tắt để soát)."""
    found = {"tn": {}, "ds": {}}  # câu -> (điểm, {mã: đáp án})
    manual, manual_qs, total, warnings = 0, [], 0, []
    for table in docx.Document(path).tables:
        for row in table.rows:
            cells = row.cells
            if len(cells) < 4:
                continue
            label = cells[1].text
            m = re.search(r"Câu\s*(\d+)(?:\s*[-–]\s*(\d+))?", label)
            if not m:
                continue
            qs = list(range(int(m[1]), int(m[2] or m[1]) + 1))
            score = sum(nums(re.sub(r"\(.*?\)", "", cells[3].text, flags=re.S)))
            if not score:
                raise ValueError(f"Câu {qs[0]}: không đọc được cột Điểm")
            total += score
            part = "tn" if "TNKQ" in label else "ds" if "Sai" in label else None
            if not part:  # trả lời ngắn bằng chữ và tự luận: giáo viên chấm
                manual += score; manual_qs += qs
                clean = " ".join(label.split())
                low = clean.lower()
                has_tables = bool(cells[2].tables)
                if has_tables or not any(h in low for h in MANUAL_HINTS):
                    q_range = f"{qs[0]}" if len(qs) == 1 else f"{qs[0]}-{qs[-1]}"
                    msg = f"Câu {q_range}: không nhận ra dạng ('{clean}') -> chuyển sang chấm tay"
                    if has_tables:
                        msg += " (dòng này có bảng đáp án, cần kiểm tra lại)"
                    log.warning(msg)
                    warnings.append(msg)
                continue
            if part == "tn":
                pts = score / len(qs)
            else:
                tiers = dict(re.findall(r"Đúng\s*0?([1-4])\s*ý\D*?(\d+(?:[.,]\d+)?)", cells[2].text))
                if len(tiers) != 4:
                    raise ValueError(f"Câu {qs[0]}: không đọc đủ 4 mức điểm Đúng/Sai")
                pts = [nums(tiers[k])[0] for k in "1234"]
            keys = {q: {} for q in qs}
            for t in cells[2].tables:
                grid = [[c.text.strip() for c in r.cells] for r in t.rows]
                for code, q, value in pairs(grid, qs):
                    if q not in keys:
                        raise ValueError(f"Bảng của câu {qs[0]} lại có câu {q}")
                    pattern = r"[^A-D]" if part == "tn" else r"[^ĐS]"
                    keys[q][code] = re.sub(pattern, "", value.upper())
            for q in qs:
                found[part][q] = (pts, keys[q])
    codes = sorted({c for p in found.values() for _, k in p.values() for c in k})
    if not codes:
        raise ValueError("Không tìm thấy bảng đáp án đúng mẫu")
    for part, size in (("tn", 1), ("ds", 4)):
        for q, (_, k) in found[part].items():
            for c in codes:
                if len(k.get(c, "")) != size:
                    raise ValueError(f"Câu {q}, mã {c}: thiếu hoặc sai đáp án")
    tn, ds = sorted(found["tn"]), sorted(found["ds"])
    cfg = {**core.DEFAULT, "tn": len(tn), "ds": len(ds), "tln": 0, "manual": round(manual, 3),
           "labels": {"tn": tn, "ds": ds},
           "pts": {"tn": [found["tn"][q][0] for q in tn], "ds": [found["ds"][q][0] for q in ds], "tln": []},
           "keys": {c: {"tn": "".join(found["tn"][q][1][c] for q in tn),
                        "ds": "".join(found["ds"][q][1][c] for q in ds), "tln": []} for c in codes}}
    lines = [f"Tổng điểm: {total:g}" + ("" if abs(total - 10) < 1e-6 else "  (KHÁC 10, hãy kiểm tra!)"),
             f"Máy chấm: {len(tn)} câu trắc nghiệm {tn}, {len(ds)} câu đúng/sai {ds}",
             f"Chấm tay: {manual:g} điểm, câu {manual_qs}"]
    if warnings:
        lines.append("CẢNH BÁO DẠNG CÂU:")
        lines.extend(f"  - {w}" for w in warnings)
    for c in codes:
        k = cfg["keys"][c]
        lines.append(f"Mã {c}: {k['tn']} | " + " ".join(k["ds"][i:i + 4] for i in range(0, len(k["ds"]), 4)))
    return cfg, "\n".join(lines)
