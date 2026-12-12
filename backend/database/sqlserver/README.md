# Database SQL Server

PCMaker dùng `QuanLyLinhKienMayTinh` trên `localhost\MSSQLSERVER01`. Backend kết nối qua pyodbc và đọc cấu hình từ `backend/.env`.

## Tạo cấu trúc và nhập dữ liệu

- `schema_14.sql` là cấu trúc 14 bảng mà `init_db.py` dùng để tạo bảng trong database trống. Khi chạy trực tiếp trong SSMS, chọn database đích trước.
- Bản SQL tạo database cho SSMS và file nhập dữ liệu đã xuất là hai file riêng. Chạy file tạo cấu trúc trước, rồi chạy file nhập trên database đích trống.
- Với database đã nạp, chạy `verify_sqlserver.py` để kiểm tra bảng và ràng buộc. Tài khoản và dữ liệu đơn hàng nằm trong SQL Server. Sao chép riêng thư mục `backend/media` khi chuyển máy.

```powershell
Set-Location D:\WebPCMaker\backend
.\venv\Scripts\python.exe init_db.py
.\venv\Scripts\python.exe verify_sqlserver.py
.\run_backend.ps1
```

## Xuất dữ liệu

Chạy `.\venv\Scripts\python.exe export_ssms.py` để xuất cấu trúc cùng dữ liệu từ database đang cấu hình. Có thể dùng `--output` để chọn nơi lưu, hoặc `--catalog-only` để chỉ lấy danh mục linh kiện. Bản xuất đầy đủ có thông tin tài khoản và đơn hàng, nên lưu ngoài mã nguồn.

## Kiểm thử

Chạy `tests\test_helpers.py`, `tests\test_schema14.py`, `tests\test_product_excel.py` và `tests\test_price_reader.py` bằng các tiến trình Python riêng. Các bộ kiểm thử SQL tạo database tạm 14 bảng riêng từ `schema_14.sql` và tự dọn sau khi chạy xong.
