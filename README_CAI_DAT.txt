HƯỚNG DẪN CÀI ĐẶT PHẦN MỀM CHẤM THI TRÊN NHIỀU MÁY TÍNH (WINDOWS 10/11 64-BIT)
=============================================================================

CÁCH 1: TẠO FILE CÀI ĐẶT ĐỘC LẬP "ChamThi-Setup.exe" (KHUYẾN NGHỊ CHO NHIỀU PC / KHÔNG CẦN MẠNG)
- Máy đích KHÔNG cần cài Python, KHÔNG cần Internet, chỉ cần nhấp đúp ChamThi-Setup.exe -> Tiếp tục -> Cài đặt.
- Cách tạo file ChamThi-Setup.exe (chỉ làm 1 lần duy nhất):
  + Cách 1A (Dùng GitHub Actions - không cần cài gì trên máy mình):
    1. Đưa bộ mã nguồn lên repository GitHub.
    2. Vào tab Actions -> chọn workflow "exe.yml" -> bấm "Run workflow".
    3. Chờ ~3 phút rồi tải artifact "ChamThi-Setup" (chứa file ChamThi-Setup.exe)
       hoặc "ChamThi-Portable" (bản chạy thẳng từ USB không cần cài).
  + Cách 1B (Tự build trên 1 máy Windows có Python):
    1. Giải nén thư mục mã nguồn.
    2. Chạy file "build_setup.bat" (tự đóng gói PyInstaller + biên dịch Inno Setup 6).
    3. Lấy file cài đặt tại: dist\ChamThi-Setup.exe -> chép ra USB để cài cho mọi máy khác.

CÁCH 2: CÀI ĐẶT NHANH NGAY BÂY GIỜ BẰNG "CaiDat_ChamThi.bat" (MÁY ĐÍCH CÓ MẠNG)
1. Giải nén file ChamThi-v8.zip.
2. Nhấp đúp file "CaiDat_ChamThi.bat".
3. Kịch bản tự kiểm tra/cài Python 3.12, cài thư viện, kiểm thử và tạo biểu tượng ngoài Desktop.
4. Khi cần gỡ bỏ, mở Start Menu -> "Chấm thi trắc nghiệm" -> "Gỡ cài đặt Chấm thi"
   (dữ liệu đợt chấm trong %USERPROFILE%\ChamThi vẫn được giữ nguyên an toàn).

CHUYỂN DỮ LIỆU ĐỢT CHẤM GIỮA CÁC MÁY TÍNH
- Dùng nút "Sao lưu (.zip)" trên máy cũ và "Khôi phục (.zip)" trên máy mới.
