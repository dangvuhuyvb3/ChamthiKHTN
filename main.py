import sys, tempfile
from pathlib import Path

def selftest():
    """Kiểm tra tạo phiếu, quét trùng tên, sao lưu/khôi phục và mẫu KHTN giữa kì (Mẫu 1) 3 phân môn."""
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

    # 2. Đợt KHTN giữa kì (Mẫu 1) (tự động nạp sẵn, 2 mặt, 3 phân môn)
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

    # 3. Nhân bản nhiều lớp giữ nguyên đáp án
    kcfg = core.load(khtn.KHTN_NAME)
    kcfg["keys"]["101"] = core.parse_key(kcfg, "ABCD" * 3, "ĐSĐS" * 2, "1;2;3;4;5;6;7;8")
    core.save(kcfg, make_pdf=False)
    cloned = core.clone_config(kcfg, keep_keys=True)
    created = core.save_many(cloned, "KHTN 8A1; KHTN 8A2")
    assert created == ["KHTN 8A1", "KHTN 8A2"]
    assert "101" in core.load("KHTN 8A2")["keys"]
    cloned_empty = core.clone_config(kcfg, keep_keys=False)
    assert cloned_empty["keys"] == {}

    # 4. Đợt KHTN giữa kì (Mẫu 2) — Trả lời ngắn bằng chữ
    assert khtn.KHTN_NAME_2 in core.sessions()
    kd2 = core.folder(khtn.KHTN_NAME_2)
    kdoc2 = pdfium.PdfDocument(str(kd2 / "phieu.pdf"))
    assert len(kdoc2) == 2
    kimg2 = kd2 / "khtn_m2.png"
    kdoc2[0].render(scale=200 / 72).to_pil().save(kimg2)
    kdoc2.close()
    core.scan(khtn.KHTN_NAME_2, [kimg2])
    kres2 = core.load(khtn.KHTN_NAME_2, "results.json")
    assert not kres2["khtn_m2.png"]["error"], kres2
    core.export(khtn.KHTN_NAME_2, kd2 / "khtn_m2_kq.xlsx")

if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    else:
        from chamthi.app import App
        App().mainloop()
