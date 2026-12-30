"""Giao diện PC. Chạy: python -m chamthi.app"""
import copy, os, subprocess, sys, threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from . import core, answers, word, khtn

def preset(tn, ds, tln, tn_pts, tln_pts=0.5):
    return {"tn": tn, "ds": ds, "tln": tln, "tn_pts": tn_pts, "tln_pts": tln_pts}

PRESETS = {
    "KHTN-thi học kì (3 phân môn THCS - 2 mặt)": khtn.khtn_preset(""),
    "15 phút: 10 câu trắc nghiệm": preset(10, 0, 0, 1.0),
    "15 phút: 20 câu trắc nghiệm": preset(20, 0, 0, 0.5),
    "45 phút: 40 câu trắc nghiệm": preset(40, 0, 0, 0.25),
    "3 phần: 12 TN, 4 đúng/sai, 6 trả lời ngắn": preset(12, 4, 6, 0.25),
    "3 phần: 18 TN, 4 đúng/sai, 6 trả lời ngắn": preset(18, 4, 6, 0.25, 0.25),
}

COPY_KEYS = ("tn", "ds", "tln", "tn_pts", "ds_pts", "tln_pts", "pts")

def open_file(p):
    try:
        if sys.platform == "win32":
            os.startfile(p)
        else:
            subprocess.run(["open" if sys.platform == "darwin" else "xdg-open", str(p)], check=True)
    except OSError:
        messagebox.showinfo(
            "Mở tệp",
            f"Không tự mở được tệp (máy chưa có ứng dụng mặc định cho định dạng này).\nĐường dẫn:\n{p}",
        )

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Chấm thi trắc nghiệm"); self.geometry("1150x610")
        self._scanning = False
        self._cancel = None
        self._buttons = []
        self._modal = self
        self._current_cols = None
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        bar1 = ttk.Frame(self, padding=(6, 6, 6, 2)); bar1.pack(fill="x")
        ttk.Label(bar1, text="Đợt chấm:").pack(side="left", padx=(0, 4))
        self.pick = ttk.Combobox(bar1, state="readonly", width=32); self.pick.pack(side="left", padx=(0, 6))
        self.pick.bind("<<ComboboxSelected>>", lambda e: self.refresh())
        for text, cmd in (
            ("Đợt mới", self.new),
            ("Sửa cách chấm", self.edit),
            ("Sao lưu (.zip)", self.backup_session),
            ("Khôi phục (.zip)", self.restore_session),
        ):
            b = ttk.Button(bar1, text=text, command=self.safe(cmd))
            b.pack(side="left", padx=2)
            self._buttons.append(b)

        bar2 = ttk.Frame(self, padding=(6, 2, 6, 6)); bar2.pack(fill="x")
        for text, cmd in (
            ("Đáp án", self.key),
            ("Excel mẫu", self.template),
            ("Nạp Excel", self.load_excel),
            ("Nạp Word", self.load_word),
            ("Điểm chấm tay", self.hand),
            ("In phiếu", self.sheet),
            ("Chấm bài", self.scan),
            ("Xuất Excel", self.export),
        ):
            b = ttk.Button(bar2, text=text, command=self.safe(cmd))
            b.pack(side="left", padx=2)
            self._buttons.append(b)

        body = ttk.Frame(self); body.pack(fill="both", expand=True)
        self.table = ttk.Treeview(body, columns=core.HEAD, show="headings")
        self._apply_columns(core.HEAD)
        vsb = ttk.Scrollbar(body, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=vsb.set)
        self.table.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        self.table.bind("<Double-1>", self.safe(self.review))

        foot = ttk.Frame(self, padding=(6, 4)); foot.pack(fill="x")
        self.status = tk.StringVar(value="Sẵn sàng")
        ttk.Label(foot, textvariable=self.status, anchor="w").pack(side="left", fill="x", expand=True)
        self.pbar = ttk.Progressbar(foot, mode="determinate", length=220)
        self.pbar.pack(side="left", padx=6)
        self.stop_btn = ttk.Button(foot, text="Dừng quét", command=self.stop_scan, state="disabled")
        self.stop_btn.pack(side="left")

        core.ensure_builtin_sessions()
        default_sel = khtn.KHTN_NAME if khtn.KHTN_NAME in core.sessions() else None
        self.reload(default_sel)

    def _apply_columns(self, headers):
        if self._current_cols == tuple(headers):
            return
        self._current_cols = tuple(headers)
        self.table.configure(columns=headers)
        for h in headers:
            self.table.heading(h, text=h)
            w = 300 if h == "Ghi chú" else 130 if h == "Bài" else 95
            self.table.column(h, width=w)

    def _on_close(self):
        if self._cancel is not None:
            self._cancel.set()
        self.destroy()

    def safe(self, fn):
        def run(*_):
            try:
                fn()
            except Exception as e:
                messagebox.showerror("Lỗi", str(e))
        return run

    def name(self):
        if not self.pick.get():
            raise ValueError("Hãy tạo hoặc chọn một đợt chấm")
        return self.pick.get()

    def reload(self, select=None):
        self.pick["values"] = core.sessions()
        if select:
            self.pick.set(select)
        self.refresh()

    def refresh(self):
        self.table.delete(*self.table.get_children())
        sel = self.pick.get()
        if sel:
            cfg = core.load(sel)
            self._apply_columns(core.table_headers(cfg))
            for row in core.rows(sel):
                if not self.table.exists(row[0]):
                    self.table.insert("", "end", iid=row[0], values=row)

    def _set_busy(self, busy, text="Sẵn sàng"):
        self._scanning = busy
        state = "disabled" if busy else "normal"
        for b in self._buttons:
            b.configure(state=state)
        self.pick.configure(state="disabled" if busy else "readonly")
        self.stop_btn.configure(state="normal" if busy else "disabled")
        if not busy:
            self.pbar["value"] = 0
        self.status.set(text)

    def stop_scan(self):
        if self._cancel is not None and not self._cancel.is_set():
            self._cancel.set()
            self.stop_btn.configure(state="disabled")
            self.status.set("Đang dừng sau khi chấm xong trang hiện tại...")

    def form(self, title, fields, done):
        w = tk.Toplevel(self); w.title(title); entries = []
        self._modal = w
        for i, item in enumerate(fields):
            label, value = item[0], item[1]
            readonly = item[2] if len(item) > 2 else False
            ttk.Label(w, text=label).grid(row=i, column=0, sticky="w", padx=6, pady=3)
            e = ttk.Entry(w, width=50); e.insert(0, value)
            if readonly:
                e.configure(state="readonly")
            e.grid(row=i, column=1, padx=6)
            entries.append(e)
        def ok():
            if done(*[e.get().strip() for e in entries]) is not False:
                w.destroy()
        ttk.Button(w, text="Lưu", command=self.safe(ok)).grid(row=len(fields), column=1, pady=6)
        w.grab_set()

    def config_form(self, cfg, new):
        is_khtn = cfg.get("layout") == "khtn_hk"
        def done(name, tn, tnp, ds, dsp, tln, tlnp, man):
            tiers = [answers.num(x) for x in dsp.split(";")]
            if len(tiers) != 4:
                raise ValueError("Thang điểm đúng/sai cần 4 mức")
            tnp_v, tlnp_v, manual_v = answers.num(tnp), answers.num(tlnp), round(answers.num(man), 3)
            if new and core.folder(name).exists():
                raise ValueError("Tên đợt đã tồn tại")
            if not new and name != cfg["name"]:
                raise ValueError("Không đổi tên đợt. Hãy tạo đợt mới")
            counts = {"tn": int(tn), "ds": int(ds), "tln": int(tln)}
            changed = any(counts[k] != cfg[k] for k in counts)
            if not new and changed and core.load(name, "results.json"):
                raise ValueError("Đã chấm bài nên không đổi được số câu")
            keys = {} if changed else cfg["keys"]
            same = not changed and (tnp_v, tiers, tlnp_v) == (cfg["tn_pts"], cfg["ds_pts"], cfg["tln_pts"])
            if not new and cfg.get("pts") and not same:
                if not messagebox.askyesno(
                    "Xác nhận",
                    "Đợt này đang có thang điểm riêng cho từng câu.\n"
                    "Thay đổi điểm chung sẽ bỏ điểm từng câu và dùng điểm chung mới.\n"
                    "Bạn có muốn tiếp tục không?",
                    parent=self._modal,
                ):
                    return False
            core.save({**cfg, **counts, "name": name, "tn_pts": tnp_v, "ds_pts": tiers,
                       "tln_pts": tlnp_v, "manual": manual_v, "keys": keys,
                       "pts": cfg.get("pts") if same else None,
                       "labels": None if (changed and not is_khtn) else cfg.get("labels")},
                      make_pdf=(new or changed or is_khtn))
            self.reload(core.folder(name).name)
        self.form("Cách chấm", [
            ("Tên đợt", cfg["name"]),
            ("Phần I: số câu (0-40)", cfg["tn"], is_khtn),
            ("Điểm mỗi câu", cfg["tn_pts"]),
            ("Phần II: số câu (0-8)", cfg["ds"], is_khtn),
            ("Điểm khi đúng 1;2;3;4 ý", "; ".join(map(str, cfg["ds_pts"]))),
            ("Phần III: số câu" + (" (cố định 8)" if is_khtn else " (0-6)"), cfg["tln"], is_khtn),
            ("Điểm mỗi câu", cfg["tln_pts"]),
            ("Tối đa điểm chấm tay (0 = tự luận chấm ngoài/tùy chọn)", cfg.get("manual", 0)),
        ], done)

    def new(self):
        w = tk.Toplevel(self); w.title("Chọn mẫu phiếu")
        options = dict(PRESETS)
        for n in core.sessions():
            options[f"Giống đợt: {n}"] = core.load(n)
        pick = ttk.Combobox(w, values=list(options), state="readonly", width=60)
        pick.current(0); pick.pack(padx=10, pady=10)
        def ok():
            src = options[pick.get()]
            inherited = {k: copy.deepcopy(src[k]) for k in COPY_KEYS if k in src}
            if src.get("layout") == "khtn_hk":
                for k in ("layout", "labels", "sections"):
                    if k in src:
                        inherited[k] = copy.deepcopy(src[k])
            base = {**core.DEFAULT, **inherited, "name": "", "keys": {}}
            w.destroy(); self.config_form(base, True)
        ttk.Button(w, text="Tiếp", command=self.safe(ok)).pack(pady=6)
        w.grab_set()

    def edit(self):
        self.config_form(core.load(self.name()), False)

    def backup_session(self):
        name = self.name()
        path = filedialog.asksaveasfilename(
            title="Sao lưu đợt chấm",
            defaultextension=".zip",
            initialfile=f"{name}.zip",
            filetypes=[("Tệp sao lưu ZIP", "*.zip")],
        )
        if not path:
            return
        n = core.backup(name, path)
        self.status.set(f"Đã sao lưu đợt '{name}' ({n} tệp).")
        messagebox.showinfo("Sao lưu", f"Đã sao lưu đợt '{name}' ({n} tệp) vào:\n{path}")

    def restore_session(self):
        path = filedialog.askopenfilename(
            title="Khôi phục đợt chấm",
            filetypes=[("Tệp sao lưu ZIP", "*.zip")],
        )
        if not path:
            return
        info = core.inspect_backup(path)
        session_name = info["name"]
        overwrite = False
        new_name = None
        if core.folder(session_name).exists():
            ans = messagebox.askyesnocancel(
                "Đợt chấm đã tồn tại",
                f"Đợt '{session_name}' ({info['papers']} bài) đã có trên máy này.\n\n"
                "• Yes: Ghi đè đợt hiện tại\n"
                "• No: Lưu thành đợt với tên mới\n"
                "• Cancel: Hủy",
                parent=self,
            )
            if ans is None:
                return
            if ans:
                overwrite = True
            else:
                new_name = simpledialog.askstring(
                    "Đặt tên mới",
                    f"Nhập tên mới cho đợt khôi phục (tên gốc: {session_name}):",
                    initialvalue=f"{session_name} (bản sao)",
                    parent=self,
                )
                if not new_name or not new_name.strip():
                    return
                new_name = new_name.strip()
                if core.folder(new_name).exists():
                    raise ValueError(f"Tên đợt '{new_name}' đã tồn tại")
        restored = core.restore(path, overwrite=overwrite, new_name=new_name)
        self.reload(restored)
        self.status.set(f"Đã khôi phục đợt '{restored}'.")
        messagebox.showinfo("Khôi phục", f"Đã khôi phục đợt '{restored}' ({info['papers']} bài).")

    def key(self):
        answers.editor(self, self.name())

    def template(self):
        name = self.name()
        path = filedialog.asksaveasfilename(defaultextension=".xlsx", initialfile=f"Dap an {name}.xlsx")
        if path:
            answers.export_template(core.load(name), path); open_file(path)

    def load_excel(self):
        name = self.name()
        path = filedialog.askopenfilename(filetypes=[("Excel", "*.xlsx")])
        if path:
            n = answers.import_excel(core.load(name), path); self.refresh()
            messagebox.showinfo("Đáp án", f"Đã nạp đáp án {n} mã đề")

    def load_word(self):
        path = filedialog.askopenfilename(filetypes=[("Word", "*.docx")])
        if not path:
            return
        cfg, summary = word.read(path)
        name = simpledialog.askstring("Soát đáp án", summary + "\n\nĐúng thì đặt tên đợt chấm mới:", parent=self)
        if not name:
            return
        if core.folder(name).exists():
            raise ValueError("Tên đợt đã tồn tại")
        core.save({**cfg, "name": name}); self.reload(core.folder(name).name)

    def hand(self):
        name = self.name(); key = self.table.focus()
        if not key:
            raise ValueError("Chọn một bài trong bảng trước")
        cfg = core.load(name); results = core.load(name, "results.json") or {}
        secs = cfg.get("sections")
        if secs:
            r = results[key]
            cur_sec = r.get("hand_sec") or {}
            fields = [("STT / Số phách (tùy chọn)", r.get("stt", ""))]
            for s in secs:
                v = cur_sec.get(s["id"])
                hint = f" ({s['essay_labels']})" if s.get("essay_labels") else ""
                fields.append((f"Tự luận - {s['name']}{hint}", "" if v is None else f"{v:g}"))
            def done(stt_val, *sec_vals):
                new_sec = {}
                total_man = 0.0
                for s, raw in zip(secs, sec_vals):
                    if raw:
                        val = round(answers.num(raw), 3)
                        new_sec[s["id"]] = val
                        total_man += val
                max_man = cfg.get("manual", 0)
                if max_man > 0 and total_man > max_man + 1e-9:
                    raise ValueError(f"Tổng điểm tự luận ({total_man:g}) vượt quá mức tối đa ({max_man:g})")
                r["stt"] = stt_val
                r["hand_sec"] = new_sec
                core.put_results(name, results)
                self.refresh(); self.table.focus(key); self.table.selection_set(key)
            self.form(f"Chấm tay / STT - Bài {key}", fields, done)
            return

        max_man = cfg.get("manual", 0)
        if max_man <= 0:
            m = simpledialog.askstring(
                "Điểm chấm tay",
                "Đợt này chưa đặt điểm chấm tay tối đa (hiện là 0).\n"
                "Nhập mức điểm chấm tay tối đa cho đợt (vd: 3):",
                parent=self,
            )
            if m is None:
                return
            max_man = round(answers.num(m), 3)
            if max_man <= 0:
                raise ValueError("Điểm chấm tay tối đa phải lớn hơn 0")
            cfg["manual"] = max_man
            core.save(cfg, make_pdf=False)
        v = simpledialog.askstring(
            "Điểm chấm tay",
            f"Bài {key} (tối đa {max_man:g}, để trống để xóa):",
            parent=self,
        )
        if v is None:
            return
        if not v.strip():
            results[key]["hand"] = None
        else:
            x = answers.num(v)
            if x > max_man:
                raise ValueError(f"Vượt quá điểm tối đa phần chấm tay ({max_man:g})")
            results[key]["hand"] = x
        core.put_results(name, results); self.refresh(); self.table.focus(key); self.table.selection_set(key)

    def sheet(self):
        open_file(core.folder(self.name()) / "phieu.pdf")

    def scan(self):
        if self._scanning:
            return
        name = self.name()
        files = filedialog.askopenfilenames(filetypes=[("Ảnh/PDF", "*.jpg *.jpeg *.png *.pdf")])
        if not files:
            return
        self._cancel = threading.Event()
        self._set_busy(True, "Đang đếm số trang...")
        self.pbar["value"] = 0
        self.title("Đang chuẩn bị quét... - Chấm thi trắc nghiệm")

        def progress(i, n):
            def update_ui():
                self.pbar["maximum"] = max(n, 1)
                self.pbar["value"] = i
                pct = int(i * 100 / n) if n else 0
                self.title(f"Đang chấm trang {i}/{n} - Chấm thi trắc nghiệm")
                if not self._cancel.is_set():
                    self.status.set(f"Đang chấm trang {i}/{n} ({pct}%)...")
            self.after(0, update_ui)

        def worker():
            err = None
            done, total, cancelled = 0, 0, False
            try:
                done, total, cancelled = core.scan(name, files, progress, cancel=self._cancel)
            except Exception as e:
                err = e
            self.after(0, lambda: self._scan_done(err, done, total, cancelled))

        threading.Thread(target=worker, daemon=True).start()

    def _scan_done(self, err, done, total, cancelled):
        self.title("Chấm thi trắc nghiệm")
        self._cancel = None
        if err:
            self._set_busy(False, "Quét gặp lỗi.")
            self.refresh()
            messagebox.showerror("Lỗi", str(err))
            return
        if cancelled:
            msg = f"Đã dừng quét ({done}/{total} trang đã được lưu)."
        else:
            flagged = sum(1 for r in (core.load(self.pick.get(), "results.json", {}) or {}).values()
                          if r.get("error") or r.get("flags") or r.get("glare"))
            extra = f" ({flagged} bài cần kiểm tra lại)" if flagged else ""
            msg = f"Hoàn tất quét {done}/{total} trang{extra}."
        self._set_busy(False, msg)
        self.refresh()

    def review(self):
        if self._scanning:
            return
        name = self.name()
        if not self.table.focus():
            return
        key = self.table.focus()
        results = core.load(name, "results.json"); r = results[key]
        img = core.folder(name) / "anh" / f"{key}.jpg"
        if img.exists():
            open_file(img)
        if not r["answers"]:
            return
        text = simpledialog.askstring(
            "Sửa bài", "Nhập dạng ô=giá trị, cách nhau bằng dấu cách (vd tn3=B ds1a=Đ SBD0=1)\n"
            "Cần xem: " + ", ".join(r["flags"]), parent=self)
        if text is None:
            return
        for item in text.split():
            k, v = item.split("=", 1)
            if k not in r["answers"]:
                raise ValueError(f"Không có ô {k}")
            r["answers"][k] = v
        r["flags"] = []; r["glare"] = []  # người chấm đã xác nhận
        core.put_results(name, results); self.refresh()

    def export(self):
        name = self.name()
        path = filedialog.asksaveasfilename(defaultextension=".xlsx", initialfile=f"{name}.xlsx")
        if path:
            core.export(name, path)
            self.status.set(f"Đã xuất Excel: {path}")
            messagebox.showinfo("Xuất Excel", f"Đã lưu bảng điểm tại:\n{path}")

if __name__ == "__main__":
    App().mainloop()
