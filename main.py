import sys, tempfile
from pathlib import Path

def selftest():
    """Kiểm tra tạo phiếu, quét trùng tên, sao lưu/khôi phục và mẫu KHTN-thi học kì 3 phân môn."""
    import pypdfium2 as pdfium, openpyxl, docx  # noqa
    from chamthi import core, khtn
    core.ROOT = Path(tempfile.mkdtemp())

    # 1. Đợt chuẩn
    cfg = {**core.DEFAULT, "name": "Thử", "keys": {}}
    core.save(cfg)
    d = core.folder("Thử")
    page = d / "phieu.png"
    pdfium.PdfDocument(str(d / "phieu.pdf"))[0].render(scale=200 / 72).to_pil().save(page)
    core.scan("Thử", [page, d / "phieu.pdf"])
    res = core.load("Thử", "results.json")
    assert set(res) == {"phieu.png", "phieu.pdf"} and not any(r["error"] for r in res.values()), res
    core.export("Thử", d / "kq.xlsx")
    bak = core.ROOT / "thu.zip"
    core.backup("Thử", bak)
    restored = core.restore(bak, new_name="Thử 2")
    assert restored == "Thử 2" and set(core.load("Thử 2", "results.json")) == {"phieu.png", "phieu.pdf"}

    # 2. Đợt KHTN-thi học kì (tự động nạp sẵn, 2 mặt, 3 phân môn)
    core.ensure_builtin_sessions()
    assert khtn.KHTN_NAME in core.sessions()
    kd = core.folder(khtn.KHTN_NAME)
    kdoc = pdfium.PdfDocument(str(kd / "phieu.pdf"))
    assert len(kdoc) == 2
    kimg = kd / "khtn_m1.png"
    kdoc[0].render(scale=200 / 72).to_pil().save(kimg)
    kdoc.close()
    core.scan(khtn.KHTN_NAME, [kimg])
    kres = core.load(khtn.KHTN_NAME, "results.json")
    assert not kres["khtn_m1.png"]["error"], kres
    core.export(khtn.KHTN_NAME, kd / "khtn_kq.xlsx")

if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    else:
        from chamthi.app import App
        App().mainloop()
