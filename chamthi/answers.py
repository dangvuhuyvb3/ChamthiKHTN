"""Đáp án + điểm từng câu: cửa sổ nhập trong app và file Excel mẫu."""
import tkinter as tk
from tkinter import ttk
from . import core

def num(v):
    x = float(str(v).strip().replace(",", "."))
    if not x >= 0:
        raise ValueError("Điểm phải từ 0 trở lên")
    return x

def text(v):
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return "" if v is None else str(v).strip().replace(".", ",")

def points(cfg):
    """Điểm từng câu; chưa chỉnh riêng thì lấy điểm chung của đợt."""
    p = cfg.get("pts") or {}
    return {k: p.get(k) or [cfg[f"{k}_pts"]] * cfg[k] for k in core.MAX}

def make_key(cfg, tn, ds, tln):
    for i, a in enumerate(tn):
        if len(a) != 1:
            raise ValueError(f"Phần I câu {i + 1}: thiếu hoặc sai đáp án")
    for i, a in enumerate(ds):
        if len(a) != 4:
            raise ValueError(f"Phần II câu {i + 1}: cần đúng 4 ý Đ/S")
    for i, a in enumerate(tln):
        if not a or len(a) > 4 or set(a) - set("-,0123456789"):
            raise ValueError(f"Phần III câu {i + 1}: đáp án tối đa 4 ký tự số, dấu - và dấu phẩy")
    return core.parse_key(cfg, "".join(tn), "".join(ds), ";".join(tln))

SHEETS = (("tn", "Phần I", ["Điểm"]), ("ds", "Phần II", ["Đúng 1 ý", "Đúng 2 ý", "Đúng 3 ý", "Đúng 4 ý"]),
          ("tln", "Phần III", ["Điểm"]))

def export_template(cfg, path):
    from openpyxl import Workbook
    from openpyxl.styles import Font
    wb = Workbook(); wb.remove(wb.active)
    pts, codes = points(cfg), list(cfg["keys"]) or ["101", "102", "103", "104"]
    for part, title, heads in SHEETS:
        ws = wb.create_sheet(title)
        ws.append(["Câu", *heads, *codes])
        for i in range(cfg[part]):
            p = pts[part][i]
            row = [core.label(cfg, part, i), *(p if part == "ds" else [p])]
            for c in codes:
                k = cfg["keys"].get(c)
                row.append("" if not k else k["ds"][4 * i:4 * i + 4] if part == "ds" else k[part][i])
            ws.append(row)
        for cells in ws.iter_rows():
            for c in cells[1 + len(heads):]:
                c.number_format = "@"
        for c in ws[1]:
            c.font = Font(bold=True)
    wb.save(path)

def import_excel(cfg, path):
    from openpyxl import load_workbook
    wb = load_workbook(path, data_only=True)
    pts, cols = {}, {}
    for part, title, heads in SHEETS:
        if not cfg[part]:
            pts[part] = []
            continue
        rows = [list(r) for r in wb[title].iter_rows(values_only=True)]
        body = rows[1:cfg[part] + 1]
        if len(body) < cfg[part]:
            raise ValueError(f"{title}: thiếu dòng, cần {cfg[part]} câu")
        n = 1 + len(heads)
        pts[part] = [[num(x) for x in r[1:n]] if part == "ds" else num(r[1]) for r in body]
        for j, head in enumerate(rows[0][n:], n):
            vals = [text(r[j]).upper() for r in body]
            if head is not None and any(vals):
                code = text(head)
                code = code.zfill(3) if code.isdigit() else code
                cols.setdefault(code, {})[part] = vals
    if not cols:
        raise ValueError("File chưa có đáp án nào")
    keys = {}
    for code, k in cols.items():
        try:
            keys[code] = make_key(cfg, *[k.get(p, [""] * cfg[p]) for p in core.MAX])
        except ValueError as e:
            raise ValueError(f"Mã {code}: {e}")
    cfg.update(keys=keys, pts=pts)
    core.save(cfg, make_pdf=False)
    return len(keys)

def editor(app, name):
    cfg = core.load(name); pts = points(cfg)
    w = tk.Toplevel(app); w.title("Đáp án và điểm từng câu")
    top = ttk.Frame(w, padding=6); top.pack(fill="x")
    ttk.Label(top, text="Mã đề (hoặc *):").pack(side="left")
    code = ttk.Combobox(top, values=list(cfg["keys"]), width=8); code.pack(side="left", padx=4)
    book = ttk.Notebook(w); book.pack(fill="both", expand=True)
    ans, score = {}, {}

    def box(parent, row, col, values=None, width=5):
        e = ttk.Combobox(parent, values=values, width=width) if values else ttk.Entry(parent, width=width)
        e.grid(row=row, column=col, padx=2, pady=1)
        return e

    for part, title, heads in SHEETS:
        tab = ttk.Frame(book, padding=8); book.add(tab, text=title)
        ans[part], score[part] = [], []
        labels = ["Câu", *(list("abcd") if part == "ds" else ["Đáp án"]), *heads]
        for i in range(cfg[part]):
            block, row = divmod(i, 20)
            base = block * (len(labels) + 1)
            if not row:
                for j, h in enumerate(labels):
                    ttk.Label(tab, text=h).grid(row=0, column=base + j)
            ttk.Label(tab, text=str(core.label(cfg, part, i))).grid(row=row + 1, column=base)
            if part == "ds":
                ans[part].append([box(tab, row + 1, base + 1 + j, ["Đ", "S"], 3) for j in range(4)])
                score[part].append([box(tab, row + 1, base + 5 + j) for j in range(4)])
                for e, v in zip(score[part][i], pts[part][i]):
                    e.insert(0, v)
            else:
                ans[part].append(box(tab, row + 1, base + 1, list("ABCD") if part == "tn" else None, 7))
                score[part].append(box(tab, row + 1, base + 2))
                score[part][i].insert(0, pts[part][i])

    def put(e, v):
        e.delete(0, "end"); e.insert(0, v)

    def show(*_):
        k = cfg["keys"].get(code.get().strip())
        if not k:
            return
        for i, e in enumerate(ans["tn"]):
            put(e, k["tn"][i])
        for i, group in enumerate(ans["ds"]):
            for j, e in enumerate(group):
                put(e, k["ds"][4 * i + j])
        for i, e in enumerate(ans["tln"]):
            put(e, k["tln"][i])

    def save():
        c = code.get().strip()
        if c != "*" and not (len(c) == 3 and c.isdigit()):
            raise ValueError("Mã đề gồm 3 chữ số, hoặc *")
        key = make_key(cfg, [e.get().strip().upper() for e in ans["tn"]],
                       ["".join(e.get().strip().upper().replace("D", "Đ") for e in g) for g in ans["ds"]],
                       [text(e.get()) for e in ans["tln"]])
        new = {p: [[num(e.get()) for e in x] if p == "ds" else num(x.get()) for x in score[p]] for p in core.MAX}
        cfg["keys"][c] = key; cfg["pts"] = new
        core.save(cfg, make_pdf=False); code["values"] = list(cfg["keys"]); app.refresh()
        w.title(f"Đã lưu mã {c}")

    code.bind("<<ComboboxSelected>>", show)
    ttk.Button(top, text="Lưu mã này", command=app.safe(save)).pack(side="left")
    if cfg["keys"]:
        code.set(next(iter(cfg["keys"]))); show()
