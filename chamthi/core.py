"""Đợt chấm: cấu hình, tạo phiếu, quét cuốn chiếu PDF/ảnh, sao lưu/khôi phục và tính điểm."""
import json, re, shutil, tempfile, zipfile
from pathlib import Path, PurePosixPath
import cv2
import numpy as np
import pypdfium2 as pdfium
from PIL import Image, ImageOps
from reportlab.pdfgen.canvas import Canvas
from omrkit import OMRScanner, Template
from omrkit.generator.pdf_sheet import _aruco_image_reader
from omrkit.io.loader import LoadedPage
from omrkit.io.pdf_fonts import get_pdf_fonts
from omrkit.vision.visualizer import render_annotated_sheet
from .quality import washed_out
from . import khtn

ROOT = Path.home() / "ChamThi"
MAX = {"tn": 40, "ds": 8, "tln": 12}
MAX_STANDARD = {"tn": 40, "ds": 8, "tln": 6}
DEFAULT = {"name": "", "tn": 12, "tn_pts": 0.25, "ds": 4, "ds_pts": [0.1, 0.25, 0.5, 1.0],
           "tln": 6, "tln_pts": 0.5, "manual": 0, "keys": {}}
PX = 200 / 25.4
MAX_SCAN_EDGE = 2600  # A4 ở 200 DPI = 2339px; tự co nếu trang PDF/ảnh quá khổ

def folder(name):
    return ROOT / re.sub(r'[\\/:*?"<>|]', "_", name).strip()

def save(cfg, make_pdf=True):
    is_khtn = cfg.get("layout") == "khtn_hk"
    limits = MAX if is_khtn else MAX_STANDARD
    for k, m in limits.items():
        if not 0 <= cfg[k] <= m:
            raise ValueError(f"Số câu phần {k.upper()} phải từ 0 đến {m}")
    if is_khtn and (cfg["tn"], cfg["ds"], cfg["tln"]) != (12, 2, 8):
        raise ValueError("Mẫu phiếu KHTN-thi học kì có bố cục cố định: 12 TN, 2 Đúng/Sai, 8 Trả lời ngắn")
    if cfg.get("manual", 0) < 0:
        raise ValueError("Điểm chấm tay tối đa phải từ 0 trở lên")
    if not cfg["name"].strip() or not any(cfg[k] for k in MAX):
        raise ValueError("Cần có tên đợt và ít nhất một câu")
    d = folder(cfg["name"]); d.mkdir(parents=True, exist_ok=True)
    (d / "session.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), "utf-8")
    if make_pdf or not (d / "template.json").exists() or not (d / "phieu.pdf").exists():
        make_sheet(cfg, d)

def ensure_builtin_sessions():
    """Tự động nạp sẵn mẫu đợt 'KHTN-thi học kì' vào dữ liệu app ở lần chạy đầu tiên."""
    ROOT.mkdir(parents=True, exist_ok=True)
    marker = ROOT / ".seeded_khtn_hk"
    d = folder(khtn.KHTN_NAME)
    if not marker.exists() and not (d / "session.json").exists():
        save(khtn.khtn_preset())
        marker.write_text("ok", encoding="utf-8")

def load(name, file="session.json", default=None):
    p = folder(name) / file
    return json.loads(p.read_text("utf-8")) if p.exists() else default

def sessions():
    return sorted(p.parent.name for p in ROOT.glob("*/session.json"))

def label(cfg, part, i):
    """Số câu như trong đề."""
    lb = (cfg.get("labels") or {}).get(part)
    return lb[i] if lb else i + 1

def make_sheet(cfg, d):
    if cfg.get("layout") == "khtn_hk":
        return khtn.make_khtn_sheet(cfg, d)
    f = get_pdf_fonts()
    pdf = Canvas(str(d / "phieu.pdf"), pagesize=(595.28, 841.89))
    pt = 72 / 25.4
    Y = lambda y: 841.89 - y * pt
    def text(x, y, s, size=8):
        pdf.setFont(f.bold, size); pdf.drawString(x * pt, Y(y), f.format_text(s))
    corners = [(13.5, 13.5), (196.5, 13.5), (196.5, 283.5), (13.5, 283.5)]
    for i, (x, y) in enumerate(corners):
        pdf.drawImage(_aruco_image_reader(i), (x - 7.5) * pt, Y(y + 7.5), 15 * pt, 15 * pt)
    blocks = []
    def block(name, labels, opts, x, y, bg, lg, vertical=False, group=None):
        b = dict(name=name, labels=labels, options=opts, origin=[x * PX, y * PX],
                 bubble_radius=1.7 * PX, bubbles_gap=bg * PX, labels_gap=lg * PX,
                 direction="vertical" if vertical else "horizontal",
                 field_type="grid_digits" if vertical else "mcq", group_as=group)
        blocks.append(b)
        for i in range(len(labels)):
            for j, o in enumerate(opts):
                cx, cy = (x + i * lg, y + j * bg) if vertical else (x + j * bg, y + i * lg)
                pdf.circle(cx * pt, Y(cy), 1.7 * pt)
                pdf.setFont(f.regular, 5); pdf.drawCentredString(cx * pt, Y(cy + 0.7), f.format_text(o))
    text(25, 16, cfg["name"], 12)
    text(25, 30, "Họ tên: ..........................................")
    text(25, 40, "Lớp: ...............")
    digits = [str(i) for i in range(10)]
    for gid, title, n, x in (("SBD", "Số báo danh", 6, 120), ("MADE", "Mã đề", 3, 165)):
        text(x - 2, 32, title)
        block(gid, [f"{gid}{i}" for i in range(n)], digits, x, 37, 4.4, 4.8, True, gid)
    if cfg["tn"]:
        text(25, 85, "PHẦN I")
        for c in range((cfg["tn"] + 9) // 10):
            qs = range(c * 10 + 1, min(cfg["tn"], c * 10 + 10) + 1)
            x = 30 + c * 45
            for r, q in enumerate(qs):
                text(x - 8, 91 + r * 4.6, str(label(cfg, "tn", q - 1)), 7)
            block(f"tn{c}", [f"tn{q}" for q in qs], list("ABCD"), x, 90, 7, 4.6)
    if cfg["ds"]:
        text(25, 139, "PHẦN II  (Đ = đúng, S = sai)")
        for q in range(cfg["ds"]):
            x, y = 32 + (q % 4) * 45, 147 + (q // 4) * 25
            text(x, y - 3.5, f"Câu {label(cfg, 'ds', q)}")
            for r, a in enumerate("abcd"):
                text(x - 6, y + 1 + r * 4.6, a)
            block(f"ds{q + 1}", [f"ds{q + 1}{a}" for a in "abcd"], ["Đ", "S"], x, y, 8, 4.6)
    if cfg["tln"]:
        text(25, 195, "PHẦN III")
        for q in range(cfg["tln"]):
            x = 24 + q * 30
            text(x, 201, f"Câu {label(cfg, 'tln', q)}")
            block(f"tln{q + 1}", [f"tln{q + 1}_{i}" for i in range(4)], ["-", ","] + digits,
                  x, 206, 4.6, 5, True)
    pdf.save()
    Template(name="chamthi", page_width=round(210 * PX), page_height=round(297 * PX),
             registration={"mode": "aruco", "target_corners": [(x * PX, y * PX) for x, y in corners]},
             blocks=blocks).to_file(d / "template.json")

def _page_key(filename, page_num, total_pages):
    """Tạo khóa bài duy nhất; PDF nhiều trang đánh số có đệm 0 (_p01.._p50) để sắp xếp đúng thứ tự."""
    if total_pages <= 1:
        return filename
    width = max(2, len(str(total_pages)))
    return f"{filename}_p{page_num:0{width}d}"

def _count_pages(paths):
    """Đếm nhanh tổng số trang trên toàn bộ các tệp chọn quét."""
    total = 0
    for p in paths:
        if p.suffix.lower() == ".pdf":
            try:
                doc = pdfium.PdfDocument(p.read_bytes())
                try:
                    total += max(1, len(doc))
                finally:
                    doc.close()
            except Exception:
                total += 1
        else:
            total += 1
    return total

def _render_pdf_page(pdf_doc, idx, dpi=200):
    """Render 1 trang PDF sang ảnh BGR, tự động co tỉ lệ nếu trang lớn quá khổ A4."""
    page = pdf_doc[idx]
    try:
        w_pt, h_pt = page.get_size()
        scale = dpi / 72.0
        long_pt = max(w_pt, h_pt)
        if long_pt > 0 and long_pt * scale > MAX_SCAN_EDGE:
            scale = MAX_SCAN_EDGE / long_pt
        bitmap = page.render(scale=scale)
        try:
            pil_img = bitmap.to_pil()
            arr = np.asarray(pil_img.convert("RGB"), dtype=np.uint8)
            return cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
        finally:
            bitmap.close()
    finally:
        page.close()

def _load_image_bgr(file):
    """Đọc tệp ảnh (tự xoay theo EXIF, tự co nếu ảnh camera quá lớn)."""
    with Image.open(file) as img:
        oriented = ImageOps.exif_transpose(img)
        w, h = oriented.size
        if max(w, h) > MAX_SCAN_EDGE:
            ratio = MAX_SCAN_EDGE / float(max(w, h))
            oriented = oriented.resize((max(1, round(w * ratio)), max(1, round(h * ratio))), Image.Resampling.LANCZOS)
        arr = np.asarray(oriented.convert("RGB"), dtype=np.uint8)
        return cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)

def scan(name, files, progress=lambda i, n: None, cancel=None):
    """Quét cuốn chiếu từng trang (PDF nhiều trang không tốn RAM), cập nhật tiến độ theo trang."""
    d = folder(name); (d / "anh").mkdir(exist_ok=True)
    scanner = OMRScanner(Template.from_file(d / "template.json"))
    results = load(name, "results.json", {})
    paths = [Path(f) for f in files]
    total_pages = _count_pages(paths)
    done_pages = 0
    cancelled = False
    progress(0, total_pages)

    def _preserved(key):
        prev = results.get(key, {})
        out = {"hand": prev.get("hand")}
        if "hand_sec" in prev:
            out["hand_sec"] = prev["hand_sec"]
        if "stt" in prev:
            out["stt"] = prev["stt"]
        return out

    def record(key, res, img):
        entry = _preserved(key)
        entry.update({
            "error": res.error and "Không đọc được phiếu: kiểm tra đủ 4 ô góc, ảnh rõ, đúng phiếu",
            "answers": {k: v.value for k, v in res.fields.items()},
            "flags": sorted({r.field_id for r in res.review_items}),
        })
        if img is not None and not res.error:
            glare = washed_out(img, scanner.template)
            entry["glare"] = glare
            entry["flags"] = sorted(set(entry["flags"]) | set(glare))
        results[key] = entry
        if img is not None:
            ok, buf = cv2.imencode(".jpg", render_annotated_sheet(img, res))
            if ok:
                buf.tofile(str(d / "anh" / f"{key}.jpg"))

    for file in paths:
        if cancel is not None and cancel.is_set():
            cancelled = True
            break
        if file.suffix.lower() == ".pdf":
            try:
                pdf_doc = pdfium.PdfDocument(file.read_bytes())
            except Exception:
                entry = _preserved(file.name)
                entry.update({"error": "Không mở được tệp PDF (hỏng hoặc sai định dạng)", "answers": {}, "flags": []})
                results[file.name] = entry
                done_pages += 1
                progress(done_pages, total_pages)
                continue
            try:
                n_pages = len(pdf_doc)
                if n_pages == 0:
                    entry = _preserved(file.name)
                    entry.update({"error": "Tệp PDF không có trang nào", "answers": {}, "flags": []})
                    results[file.name] = entry
                    done_pages += 1
                    progress(done_pages, total_pages)
                    continue
                for idx in range(n_pages):
                    if cancel is not None and cancel.is_set():
                        cancelled = True
                        break
                    key = _page_key(file.name, idx + 1, n_pages)
                    try:
                        bgr = _render_pdf_page(pdf_doc, idx, dpi=scanner.dpi)
                        h, w = bgr.shape[:2]
                        page_obj = LoadedPage(source_name=file.name, page_index=idx,
                                              image_bgr=bgr, original_width=w, original_height=h)
                        res, img = scanner.scan_page(page_obj)
                        record(key, res, img)
                    except Exception:
                        entry = _preserved(key)
                        entry.update({"error": f"Không đọc được trang {idx + 1} của tệp PDF", "answers": {}, "flags": []})
                        results[key] = entry
                    done_pages += 1
                    if done_pages % 10 == 0:
                        put_results(name, results)
                    progress(done_pages, total_pages)
            finally:
                pdf_doc.close()
        else:
            try:
                bgr = _load_image_bgr(file)
                h, w = bgr.shape[:2]
                page_obj = LoadedPage(source_name=file.name, page_index=0,
                                      image_bgr=bgr, original_width=w, original_height=h)
                res, img = scanner.scan_page(page_obj)
                record(file.name, res, img)
            except Exception:
                entry = _preserved(file.name)
                entry.update({"error": "Không mở được tệp (hỏng hoặc sai định dạng)", "answers": {}, "flags": []})
                results[file.name] = entry
            done_pages += 1
            if done_pages % 10 == 0:
                put_results(name, results)
            progress(done_pages, total_pages)
    put_results(name, results)
    return done_pages, total_pages, cancelled

def put_results(name, results):
    (folder(name) / "results.json").write_text(json.dumps(results, ensure_ascii=False), "utf-8")

def backup(name, zip_path):
    """Nén toàn bộ thư mục đợt chấm thành một file .zip duy nhất."""
    d = folder(name)
    if not (d / "session.json").exists():
        raise ValueError(f"Không tìm thấy đợt chấm '{name}'")
    dst = Path(zip_path).resolve()
    if dst.is_relative_to(d.resolve()):
        raise ValueError("Không thể lưu file sao lưu vào chính thư mục đợt chấm")
    count = 0
    with zipfile.ZipFile(dst, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(d.rglob("*")):
            if p.is_file():
                rel = p.relative_to(d).as_posix()
                zf.write(p, arcname=f"{d.name}/{rel}")
                count += 1
    return count

def _parse_backup(zf):
    """Kiểm tra file zip sao lưu hợp lệ và trả về (prefix_parts, session_member)."""
    sessions_found = []
    for info in zf.infolist():
        if info.is_dir():
            continue
        raw = info.filename.replace("\\", "/")
        parts = PurePosixPath(raw).parts
        if not parts or parts[0] == "__MACOSX":
            continue
        if any(p in ("..", "") or ":" in p for p in parts) or raw.startswith("/"):
            raise ValueError(f"Tệp sao lưu chứa đường dẫn không an toàn: {info.filename}")
        if parts[-1] == "session.json" and len(parts) <= 2:
            sessions_found.append((parts[:-1], info.filename))
    if not sessions_found:
        raise ValueError("Tệp zip không hợp lệ (không tìm thấy session.json)")
    if len(sessions_found) > 1:
        raise ValueError("Tệp zip chứa nhiều hơn một đợt chấm")
    return sessions_found[0]

def inspect_backup(zip_path):
    """Đọc thông tin tóm tắt của file sao lưu trước khi khôi phục."""
    with zipfile.ZipFile(zip_path, "r") as zf:
        prefix, sess_member = _parse_backup(zf)
        try:
            cfg = json.loads(zf.read(sess_member).decode("utf-8"))
        except Exception as e:
            raise ValueError(f"Không đọc được session.json trong tệp sao lưu: {e}")
        if not isinstance(cfg, dict) or not str(cfg.get("name", "")).strip():
            raise ValueError("session.json trong tệp sao lưu thiếu tên đợt")
        res_name = "/".join((*prefix, "results.json"))
        papers = 0
        if res_name in zf.namelist():
            try:
                res = json.loads(zf.read(res_name).decode("utf-8"))
                if isinstance(res, dict):
                    papers = len(res)
            except Exception:
                pass
        return {"name": cfg["name"].strip(), "folder": folder(cfg["name"]).name, "papers": papers}

def restore(zip_path, overwrite=False, new_name=None):
    """Giải nén và khôi phục đợt chấm từ file .zip vào ROOT."""
    ROOT.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        prefix, sess_member = _parse_backup(zf)
        cfg = json.loads(zf.read(sess_member).decode("utf-8"))
        if not isinstance(cfg, dict) or not str(cfg.get("name", "")).strip():
            raise ValueError("session.json trong tệp sao lưu không hợp lệ")
        target_name = (new_name or cfg["name"]).strip()
        if not target_name:
            raise ValueError("Tên đợt không được để trống")
        dst = folder(target_name)
        if dst.exists() and not overwrite:
            raise FileExistsError(f"Đợt chấm '{target_name}' đã tồn tại")

        staging = Path(tempfile.mkdtemp(prefix=".restore_", dir=ROOT))
        old_backup = None
        try:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                raw = info.filename.replace("\\", "/")
                parts = PurePosixPath(raw).parts
                if not parts or parts[0] == "__MACOSX":
                    continue
                if prefix and parts[:len(prefix)] != prefix:
                    continue
                rel_parts = parts[len(prefix):]
                if not rel_parts:
                    continue
                out = staging.joinpath(*rel_parts)
                out.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info, "r") as src, open(out, "wb") as f_out:
                    shutil.copyfileobj(src, f_out)

            if new_name and target_name != cfg["name"]:
                cfg["name"] = target_name
                (staging / "session.json").write_text(
                    json.dumps(cfg, ensure_ascii=False, indent=2), "utf-8"
                )
            if not (staging / "template.json").exists() or not (staging / "phieu.pdf").exists():
                make_sheet(cfg, staging)

            if dst.exists():
                old_backup = Path(tempfile.mkdtemp(prefix=".old_", dir=ROOT))
                old_backup.rmdir()
                dst.rename(old_backup)
            staging.rename(dst)
            if old_backup and old_backup.exists():
                shutil.rmtree(old_backup, ignore_errors=True)
            return dst.name
        except Exception:
            if old_backup and old_backup.exists() and not dst.exists():
                old_backup.rename(dst)
            shutil.rmtree(staging, ignore_errors=True)
            raise

def parse_key(cfg, tn, ds, tln):
    """tn: 'ABCD..', ds: 'ĐSĐS SSĐĐ ..', tln: '2,5; -3; 12'"""
    tn = re.sub(r"[^A-D]", "", tn.upper())
    ds = re.sub(r"[^ĐS]", "", ds.upper().replace("D", "Đ"))
    tln = [s.strip().replace(".", ",") for s in tln.split(";") if s.strip()]
    for label, got, need in (("I", len(tn), cfg["tn"]), ("II (số ý)", len(ds), 4 * cfg["ds"]),
                             ("III", len(tln), cfg["tln"])):
        if got != need:
            raise ValueError(f"Đáp án phần {label}: nhập {got}, cần {need}")
    return {"tn": tn, "ds": ds, "tln": tln}

def grade(cfg, answers):
    """Trả về (mã đề, điểm I, điểm II, điểm III) hoặc None nếu chưa có đáp án mã đề."""
    code = "".join(answers.get(f"MADE{i}", "") for i in range(3))
    key = cfg["keys"].get(code) or cfg["keys"].get("*")
    if not key:
        return code, None
    from .answers import points
    pts = points(cfg)
    p1 = sum(pts["tn"][i] for i, a in enumerate(key["tn"]) if answers.get(f"tn{i + 1}") == a)
    p2 = 0
    for q in range(cfg["ds"]):
        n = sum(answers.get(f"ds{q + 1}{a}") == key["ds"][q * 4 + j] for j, a in enumerate("abcd"))
        p2 += pts["ds"][q][n - 1] if n else 0
    p3 = sum(pts["tln"][q] for q, a in enumerate(key["tln"])
             if "".join(answers.get(f"tln{q + 1}_{i}", "") for i in range(4)) == a)
    return code, (round(p1, 3), round(p2, 3), round(p3, 3))

def grade_sections(cfg, answers):
    """Tính điểm OMR riêng từng phân môn cho đợt có 'sections' (vd: KHTN-thi học kì)."""
    code = "".join(answers.get(f"MADE{i}", "") for i in range(3))
    key = cfg["keys"].get(code) or cfg["keys"].get("*")
    if not key:
        return code, None
    from .answers import points
    pts = points(cfg)
    scores = {}
    for sec in cfg.get("sections", []):
        s = 0.0
        for idx in sec.get("tn", []):
            i = idx - 1
            if answers.get(f"tn{idx}") == key["tn"][i]:
                s += pts["tn"][i]
        for idx in sec.get("ds", []):
            q = idx - 1
            n = sum(answers.get(f"ds{idx}{a}") == key["ds"][q * 4 + j] for j, a in enumerate("abcd"))
            s += pts["ds"][q][n - 1] if n else 0
        for idx in sec.get("tln", []):
            q = idx - 1
            if "".join(answers.get(f"tln{idx}_{j}", "") for j in range(4)) == key["tln"][q]:
                s += pts["tln"][q]
        scores[sec["id"]] = round(s, 3)
    return code, scores

HEAD = ["Bài", "SBD", "Mã đề", "Phần I", "Phần II", "Phần III", "Chấm tay", "Tổng", "Ghi chú"]

def table_headers(cfg):
    secs = cfg.get("sections") if cfg else None
    if secs:
        return ["Bài", "STT/Phách", "Mã đề", *[s.get("short", s["name"]) for s in secs], "Tự luận", "Tổng", "Ghi chú"]
    return list(HEAD)

def rows(name):
    cfg = load(name)
    secs = cfg.get("sections")
    if secs:
        for key, r in load(name, "results.json", {}).items():
            a = r["answers"]
            code, omr_secs = grade_sections(cfg, a)
            note = r["error"] or ("Chưa có đáp án mã đề" if omr_secs is None else "")
            glare = r.get("glare", [])
            if glare:
                note = f"ẢNH LOÁ/MỜ {len(glare)} ô: chụp lại hoặc kiểm tra tay. " + note
            if r["flags"]:
                note += " Cần xem: " + ", ".join(r["flags"])
            hand_sec = r.get("hand_sec") or {}
            hand_vals = [hand_sec.get(s["id"]) for s in secs]
            has_any_hand = any(v is not None for v in hand_vals)
            hand_sum = round(sum(v or 0 for v in hand_vals), 2) if has_any_hand else ""
            if omr_secs is None or r["error"] or glare:
                sec_cols = ["" for _ in secs]
                total = ""
            else:
                sec_cols = [round(omr_secs[s["id"]] + (hand_sec.get(s["id"]) or 0), 2) for s in secs]
                if cfg.get("manual") and not has_any_hand:
                    note = "Chưa nhập điểm chấm tay. " + note
                    total = ""
                else:
                    total = round(sum(sec_cols), 2)
            yield [key, r.get("stt", ""), code, *sec_cols, hand_sum, total, note.strip()]
        return

    for key, r in load(name, "results.json", {}).items():
        a = r["answers"]
        code, s = grade(cfg, a)
        note = r["error"] or ("Chưa có đáp án mã đề" if s is None else "")
        glare = r.get("glare", [])
        if glare:
            note = f"ẢNH LOÁ/MỜ {len(glare)} ô: chụp lại hoặc kiểm tra tay. " + note
        if r["flags"]:
            note += " Cần xem: " + ", ".join(r["flags"])
        sbd = "".join(a.get(f"SBD{i}", "") for i in range(6))
        hand = r.get("hand")
        score = ["", "", ""] if s is None or r["error"] or glare else list(s)
        total = ""
        if score[0] != "":
            if cfg.get("manual") and hand is None:
                note = "Chưa nhập điểm chấm tay. " + note
            else:
                total = round(sum(score) + (hand or 0), 2)
        score += ["" if hand is None else hand, total]
        yield [key, sbd, code, *score, note.strip()]

def _export_sections(name, cfg, path):
    """Xuất Excel theo đúng mẫu 'file mẫu để xuất điểm.xlsx' + sheet Chi tiết chấm."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    secs = cfg["sections"]
    n_sec = len(secs)
    wb = Workbook()

    thin = Side(style="thin", color="888888")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    hdr_fill = PatternFill("solid", fgColor="1F4E78")
    sub_fill = PatternFill("solid", fgColor="D9E2F3")
    zebra_fill = PatternFill("solid", fgColor="F7FAFC")
    hdr_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    sub_font = Font(name="Calibri", size=11, bold=True, color="1F4E78")
    body_font = Font(name="Calibri", size=11)
    bold_font = Font(name="Calibri", size=11, bold=True)
    center = Alignment(horizontal="center", vertical="center", wrap_text=True)
    left_a = Alignment(horizontal="left", vertical="center", wrap_text=True)

    # --- SHEET 1: Điểm từng phần (khớp cấu trúc file mẫu để xuất điểm.xlsx) ---
    ws = wb.active
    ws.title = "Điểm từng phần"
    ws.views.sheetView[0].showGridLines = True

    # Hàng 2: A2 trống có khung, B2..D2 gộp "Điểm từng phần", các cột phụ trợ bên phải
    last_sec_col = 1 + n_sec
    ws.cell(2, 1, "")
    ws.merge_cells(start_row=2, start_column=2, end_row=2, end_column=last_sec_col)
    ws.cell(2, 2, "Điểm từng phần")
    extra_heads = ["Tổng điểm", "Mã đề", "Bài (tệp/trang)", "Ghi chú"]
    for idx_e, eh in enumerate(extra_heads, start=last_sec_col + 1):
        ws.merge_cells(start_row=2, start_column=idx_e, end_row=3, end_column=idx_e)
        ws.cell(2, idx_e, eh)

    # Hàng 3: Số thứ tự | <Tên đầy đủ từng phân môn>
    ws.cell(3, 1, "Số thứ tự")
    for idx_s, sec in enumerate(secs, start=2):
        ws.cell(3, idx_s, sec["name"])

    total_cols = last_sec_col + len(extra_heads)
    for r_i in (2, 3):
        for c_i in range(1, total_cols + 1):
            cell = ws.cell(r_i, c_i)
            cell.border = border
            cell.alignment = center
            if r_i == 2:
                cell.fill = hdr_fill
                cell.font = hdr_font
            else:
                cell.fill = sub_fill
                cell.font = sub_font
    ws.row_dimensions[2].height = 24
    ws.row_dimensions[3].height = 26

    # --- SHEET 2: Chi tiết chấm (tách riêng Trắc nghiệm OMR & Tự luận chấm tay từng phân môn) ---
    ws2 = wb.create_sheet("Chi tiết chấm")
    detail_heads = ["Số thứ tự", "Bài (tệp/trang)", "Mã đề"]
    for sec in secs:
        short = sec.get("short", sec["name"])
        detail_heads.extend([f"{short} (TN)", f"{short} (Tự luận)", f"{short} (Cộng)"])
    detail_heads.extend(["Tổng chung", "Ghi chú"])
    ws2.append(detail_heads)
    for c_i in range(1, len(detail_heads) + 1):
        c = ws2.cell(1, c_i)
        c.fill = hdr_fill; c.font = hdr_font; c.alignment = center; c.border = border
    ws2.row_dimensions[1].height = 26

    results = load(name, "results.json", {})
    for row_idx, (key, r) in enumerate(results.items(), start=1):
        a = r["answers"]
        code, omr_secs = grade_sections(cfg, a)
        note = r["error"] or ("Chưa có đáp án mã đề" if omr_secs is None else "")
        glare = r.get("glare", [])
        if glare:
            note = f"ẢNH LOÁ/MỜ {len(glare)} ô: chụp lại hoặc kiểm tra tay. " + note
        if r["flags"]:
            note += " Cần xem: " + ", ".join(r["flags"])
        note = note.strip()

        hand_sec = r.get("hand_sec") or {}
        stt_val = r.get("stt", "").strip()
        if stt_val.isdigit():
            stt_cell = int(stt_val)
        elif stt_val:
            stt_cell = stt_val
        else:
            stt_cell = row_idx

        excel_r = 3 + row_idx
        valid_omr = omr_secs is not None and not r["error"] and not glare

        ws.cell(excel_r, 1, stt_cell)
        for idx_s, sec in enumerate(secs, start=2):
            if valid_omr:
                val = round(omr_secs[sec["id"]] + (hand_sec.get(sec["id"]) or 0), 2)
                c = ws.cell(excel_r, idx_s, val)
                c.number_format = "0.00"
            else:
                ws.cell(excel_r, idx_s, None)

        first_l = get_column_letter(2)
        last_l = get_column_letter(last_sec_col)
        c_tot = ws.cell(excel_r, last_sec_col + 1, f'=IF(COUNT({first_l}{excel_r}:{last_l}{excel_r})>0,SUM({first_l}{excel_r}:{last_l}{excel_r}),"")')
        c_tot.number_format = "0.00"
        ws.cell(excel_r, last_sec_col + 2, code)
        ws.cell(excel_r, last_sec_col + 3, key)
        ws.cell(excel_r, last_sec_col + 4, note)

        for c_i in range(1, total_cols + 1):
            cell = ws.cell(excel_r, c_i)
            cell.border = border
            cell.font = bold_font if c_i == last_sec_col + 1 else body_font
            cell.alignment = left_a if c_i >= last_sec_col + 3 else center
            if row_idx % 2 == 0:
                cell.fill = zebra_fill

        # Sheet 2 row
        r2 = row_idx + 1
        ws2.cell(r2, 1, stt_cell)
        ws2.cell(r2, 2, key)
        ws2.cell(r2, 3, code)
        col_ptr = 4
        sum_refs = []
        for sec in secs:
            omr_v = round(omr_secs[sec["id"]], 2) if valid_omr else None
            man_v = hand_sec.get(sec["id"])
            c_omr = ws2.cell(r2, col_ptr, omr_v)
            c_man = ws2.cell(r2, col_ptr + 1, round(man_v, 2) if man_v is not None else None)
            l1, l2 = get_column_letter(col_ptr), get_column_letter(col_ptr + 1)
            c_sub = ws2.cell(r2, col_ptr + 2, f'=IF(COUNT({l1}{r2}:{l2}{r2})>0,SUM({l1}{r2}:{l2}{r2}),"")')
            for cc in (c_omr, c_man, c_sub):
                cc.number_format = "0.00"
            sum_refs.append(f"{get_column_letter(col_ptr + 2)}{r2}")
            col_ptr += 3
        c_all = ws2.cell(r2, col_ptr, f'=IF(COUNT({",".join(sum_refs)})>0,SUM({",".join(sum_refs)}),"")')
        c_all.number_format = "0.00"
        ws2.cell(r2, col_ptr + 1, note)
        for c_i in range(1, col_ptr + 2):
            cell = ws2.cell(r2, c_i)
            cell.border = border
            cell.font = bold_font if c_i == col_ptr else body_font
            cell.alignment = left_a if c_i in (2, col_ptr + 1) else center
            if row_idx % 2 == 0:
                cell.fill = zebra_fill

    # Độ rộng cột & cố định tiêu đề
    ws.column_dimensions["A"].width = 14
    for idx_s in range(2, last_sec_col + 1):
        ws.column_dimensions[get_column_letter(idx_s)].width = 28
    ws.column_dimensions[get_column_letter(last_sec_col + 1)].width = 14
    ws.column_dimensions[get_column_letter(last_sec_col + 2)].width = 11
    ws.column_dimensions[get_column_letter(last_sec_col + 3)].width = 24
    ws.column_dimensions[get_column_letter(last_sec_col + 4)].width = 36
    ws.freeze_panes = "A4"

    ws2.column_dimensions["A"].width = 12
    ws2.column_dimensions["B"].width = 24
    ws2.column_dimensions["C"].width = 10
    for c_i in range(4, len(detail_heads)):
        ws2.column_dimensions[get_column_letter(c_i)].width = 15
    ws2.column_dimensions[get_column_letter(len(detail_heads))].width = 36
    ws2.freeze_panes = "A2"

    wb.save(path)

def export(name, path):
    cfg = load(name)
    if cfg.get("sections"):
        return _export_sections(name, cfg, path)
    from openpyxl import Workbook
    wb = Workbook(); ws = wb.active
    ws.append(HEAD)
    for row in rows(name):
        ws.append(row)
    wb.save(path)
