# Nghiệp vụ và Thiết kế Schema 14 bảng PCMaker

Frontend: React, Vite và Axios. Backend: FastAPI, pyodbc, SQL Server; không sử dụng SQLAlchemy. Database vật lý dùng tiếng Việt không dấu với **14 bảng** (`schema_14.sql`); API giữ tên trường và enum hiện có.

## Sử dụng trên giao diện

| Chức năng | Đường dẫn |
|---|---|
| Đăng nhập / đăng ký riêng | `/dang-nhap`, `/dang-ky` |
| Quên / đặt lại mật khẩu | `/quen-mat-khau` (`/dat-lai-mat-khau` tự chuyển hướng về `/quen-mat-khau`) |
| Nhập xuất kho, xem trước Excel | `/quan-tri/kho` |
| Báo cáo doanh thu từng tháng và xuất Excel | `/quan-tri/doanh-thu` |
| Khách hàng, nhân viên, shipper | `/quan-tri/nguoi-dung` |
| Xử lý trạng thái đơn hàng và hoàn tiền | `/quan-tri/don-hang` |
| Điều phối phân công shipper | `/quan-tri/dieu-phoi` |
| Không gian giao hàng của shipper | `/giao-hang` |
| Tải ảnh theo mã linh kiện | `/quan-tri/san-pham` → Sửa → Tải ảnh từ máy → Lưu sản phẩm |

Quản trị (`admin`) có toàn bộ quyền quản lý. Nhân viên (`employee`) được xử lý đơn hàng (`/quan-tri/don-hang`), điều phối giao hàng (`/quan-tri/dieu-phoi`) và lập phiếu kho (`/quan-tri/kho`); không được xác nhận hoàn tiền, quản lý tài khoản hoặc xem báo cáo doanh thu. Shipper (`shipper`) chỉ xem và cập nhật trạng thái các đơn được phân công tại `/giao-hang`. Khách hàng (`customer`) chỉ hủy đơn của mình khi đơn chưa thanh toán và đang ở trạng thái chờ xử lý / đang chuẩn bị. Backend kiểm tra quyền độc lập với giao diện.

Đơn mới lấy giá và tồn kho từ SQL, bỏ qua giá do client gửi. Tạo đơn, trừ kho và lập phiếu xuất kho (`PhieuKho`) diễn ra trong cùng giao dịch SQL. Hủy đơn và hoàn hàng trả tồn kho đúng một lần (`da_hoan_kho = 1`); đơn đã thu tiền cần quản trị xác nhận hoàn tiền. COD và chuyển khoản VietQR đều cần quản trị đối soát và xác nhận thực nhận tiền ở trang Thanh toán (`/quan-tri/thanh-toan`).

Nhân viên hoặc quản trị phân công shipper tại `/quan-tri/dieu-phoi` cho các đơn đang xử lý (`pending`, `picking`, `shipping`). Shipper đăng nhập vào `/giao-hang` để nhận đơn (`picking`), bắt đầu giao (`shipping`) và xác nhận đã giao (`delivered`) hoặc khách hoàn hàng (`returned`).

## Kho và Excel

Phiếu nhập (`nhap_kho`) cộng tồn; phiếu xuất ngoài đơn bán (`xuat_kho`) trừ tồn; phiếu xuất đơn bán (`xuat_don_hang`), xuất đổi bảo hành (`xuat_doi_bao_hanh`) và hoàn kho (`hoan_kho`) được hệ thống tự ghi vào `PhieuKho` (chi tiết dòng biến động lưu trong cột JSON `danh_sach_bien_dong`). Nhập sản phẩm số lượng lớn thực hiện tại **Quản trị → Sản phẩm → Nhập từ Excel**.

Xuất Excel kho gồm tồn kho hiện tại, toàn bộ biến động và sheet `Mau nhap`. Điền `ma_hang`, `so_luong`, `gia_nhap` trong sheet mẫu, tải lên để xem trước, chọn loại phiếu và ghi lý do, rồi lưu phiếu. File tối đa 250 dòng; từ chối công thức, SKU sai, dòng trùng, số lượng không hợp lệ. Các dòng được ghi trong một giao dịch: một dòng lỗi sẽ hoàn tác cả phiếu. Client gửi `request_key` (UUID) để tránh ghi lặp khi bấm gửi lại.

## Doanh thu và đối soát thanh toán

Hệ thống tổng hợp tài chính trực tiếp từ bảng `DonHang` (không dùng bảng sổ quỹ hay phiếu thu/chi thủ công). Doanh thu ghi nhận khi đơn đã giao (`da_giao`) và đã thanh toán (`da_thanh_toan`), tính vào tháng của thời điểm muộn hơn giữa ngày tạo/thanh toán/cập nhật; bao gồm cả phí giao hàng. Các đơn đã hoàn tiền (`da_hoan_tien`) được thống kê riêng ở cột Tiền đã hoàn (`cash_out`) và loại khỏi doanh thu ròng. Báo cáo chia theo 12 tháng trong năm (múi giờ UTC+7) và hỗ trợ xuất file `PCMaker_DoanhThu_<nam>.xlsx`.

## Email khôi phục mật khẩu (OTP)

PCMaker gửi mã OTP qua SMTP được cấu hình trong `backend/.env` (mẫu tại `backend/.env.example`):

```dotenv
SMTP_HOST=
SMTP_PORT=587
SMTP_USERNAME=
SMTP_PASSWORD=
SMTP_FROM_EMAIL=
SMTP_USE_TLS=true
SMTP_USE_SSL=false
```

- OTP gồm đúng 6 chữ số, có hiệu lực **60 giây** (`OTP_SECONDS = 60`), tối đa **2 lần nhập sai** (`MAX_ATTEMPTS = 2`).
- Trạng thái thử thách OTP (`_challenges`) và phiên đặt lại mật khẩu (`_grants`) được băm SHA-256 và lưu trong bộ nhớ tiến trình backend (không dùng bảng SQL riêng).
- Gửi lại mã sau mỗi 60 giây/email (tối thiểu 10 giây/IP), trả HTTP `429` kèm header `Retry-After`.
- Khi đổi mật khẩu thành công, mật khẩu mới được băm `bcrypt` và cột `phien_ban_phien` (`session_version`) trên bảng `NguoiDung` tăng thêm 1 để thu hồi toàn bộ JWT cũ.

## Ảnh linh kiện

Admin tải JPG/PNG/WebP tối đa 5 MB, 25 megapixel. Backend kiểm tra nội dung bằng Pillow, chuẩn hóa WebP tối đa 1600px, bỏ metadata và lưu tại `backend/media/uploads/products` (hoặc bộ ảnh gốc tại `backend/media/products`). Cột JSON `SanPham.hinh_anh` lưu mảng đường dẫn ảnh theo sản phẩm.

## Danh sách 14 bảng trong `schema_14.sql`

1. `dbo.NguoiDung`: Tài khoản khách hàng, nhân viên, shipper, quản trị và địa chỉ nhận hàng mặc định.
2. `dbo.DanhMuc`: Danh mục linh kiện và mẫu thông số kỹ thuật (`mau_thong_so` JSON).
3. `dbo.SanPham`: Linh kiện, giá bán, tồn kho, danh sách ảnh (`hinh_anh` JSON), nguồn giá (`nguon_gia` JSON) và lịch sử giá (`lich_su_gia` JSON).
4. `dbo.ThongSoSanPham`: Các cặp khóa–giá trị thông số kỹ thuật phục vụ lọc và kiểm tra tương thích.
5. `dbo.DanhGia`: Đánh giá sao (1–5) và nhận xét của khách hàng theo sản phẩm.
6. `dbo.GioHang`: Giỏ hàng của người dùng gồm linh kiện lẻ (`danh_sach_san_pham` JSON) và bộ PC (`danh_sach_bo_pc` JSON).
7. `dbo.DonHang`: Đơn hàng, địa chỉ người nhận, trạng thái giao hàng, phương thức/trạng thái thanh toán, mã giao dịch và hoàn tiền.
8. `dbo.ChiTietDonHang`: Các dòng linh kiện trong đơn hàng và thông tin nhóm bộ PC (`ma_nhom_pc`, `ten_nhom_pc`, `so_luong_bo_pc`).
9. `dbo.CauHinhMayTinh`: Cấu hình PC đã lưu của khách hàng và cấu hình PC build sẵn của cửa hàng (`danh_sach_linh_kien`, `danh_sach_loi` JSON).
10. `dbo.PhieuKho`: Chứng từ nhập kho, xuất kho, xuất đơn bán, xuất đổi bảo hành, hoàn kho (`danh_sach_bien_dong` JSON).
11. `dbo.BaoHanh`: Thẻ bảo hành cấp cho từng chiếc linh kiện đã giao theo mã nội bộ hoặc serial nhà sản xuất.
12. `dbo.YeuCauBaoHanh`: Yêu cầu bảo hành, kết quả xử lý, ảnh lỗi (`hinh_anh_loi` JSON) và lịch sử xử lý (`lich_su_xu_ly` JSON).
13. `dbo.HoiThoaiTuVan`: Lịch sử hội thoại tư vấn cấu hình với AI (`tin_nhan` JSON).
14. `dbo.LanThuThapGia`: Nhật ký các phiên thu thập và cập nhật giá tự động (`nhat_ky` JSON).

## Kiểm thử

```powershell
Set-Location D:\WebPCMaker\backend
.\venv\Scripts\python.exe init_db.py
.\venv\Scripts\python.exe tests/test_helpers.py
.\venv\Scripts\python.exe tests/test_schema14.py
.\venv\Scripts\python.exe tests/test_product_excel.py
.\venv\Scripts\python.exe tests/test_price_reader.py
```
