# Điều phối và Giao hàng Shipper (Schema 14 bảng)

Tài khoản shipper đăng nhập và làm việc tại `/giao-hang` (dùng chung khung Tài khoản và thanh bên). Trang `/tai-khoan` hiển thị mục **Đơn giao của tôi** (`ShipperOverview`) với tối đa 3 đơn đang được phân công xử lý. Bấm **Xem tất cả** để mở không gian giao hàng `/giao-hang` hoặc bấm vào từng thẻ đơn để mở hộp thoại xử lý qua `/giao-hang?don=<id>`.

## Quy trình vận hành

1. **Điều phối phân công (`/quan-tri/dieu-phoi`):**
   - Admin hoặc nhân viên (`employee`) vào **Quản trị → Điều phối** để xem danh sách các đơn đang hoạt động (`pending`, `picking`, `shipping`) và danh sách tài khoản `shipper` đang hoạt động.
   - Chọn người giao hàng và lưu phân công (`PUT /api/orders/{id}/assign-shipper`). Có thể đổi hoặc bỏ phân công khi đơn chưa kết thúc.
2. **Shipper nhận đơn và giao hàng (`/giao-hang`):**
   - Shipper xem thống kê nhanh (tổng đơn được giao, đơn chờ lấy hàng, đơn đang giao, tổng tiền cần thu hộ COD), lọc hoặc tìm kiếm theo mã đơn / tên / SĐT / địa chỉ.
   - Mở đơn được phân công để gọi điện nhanh, sao chép SĐT/địa chỉ và cập nhật trạng thái từng bước:
     - Đơn `pending` (Chờ xử lý) → bấm **Nhận đơn & chuẩn bị lấy hàng** để chuyển sang `picking`.
     - Đơn `picking` (Đang chuẩn bị) → bấm **Đã lấy hàng · Bắt đầu giao** để chuyển sang `shipping`.
     - Đơn `shipping` (Đang giao) → chọn kết quả **Giao hàng thành công** (`delivered`) hoặc **Khách hoàn hàng / Giao không thành công** (`returned`), tích xác nhận và lưu.
3. **Hoàn kho và đối soát thanh toán:**
   - Khi đơn chuyển sang `returned` (hoàn hàng), backend tự động hoàn lại tồn kho một lần (`da_hoan_kho = 1`) và tạo phiếu hoàn kho trong `PhieuKho` cùng giao dịch SQL.
   - Với đơn COD đã giao thành công (`delivered`), quản trị viên đối soát tiền mặt thu hộ và xác nhận nhận tiền tại **Quản trị → Thanh toán** (`/quan-tri/thanh-toan`).

## API và Lưu trữ

- `GET /api/orders/staff/dispatch`: trả về danh sách đơn đang xử lý và danh sách shipper hoạt động cho nhân viên/admin.
- `PUT /api/orders/{id}/assign-shipper`: gán hoặc gỡ shipper cho đơn hàng (có kiểm tra `expected_shipper_id` chống ghi đè).
- `GET /api/orders/shipper/my-deliveries`: chỉ trả các đơn đang hoạt động được phân công cho đúng shipper đang đăng nhập.
- `PUT /api/orders/{id}/shipping-status`: cho phép admin, nhân viên và shipper được phân công cập nhật trạng thái giao hàng hợp lệ (`picking`, `shipping`, `delivered`, `returned`).
- `POST /api/orders/{id}/shipper/accept` và `POST /api/orders/{id}/shipper/report`: các endpoint hỗ trợ shipper nhận đơn và báo kết quả giao/hoàn trực tiếp trên trạng thái đơn của schema 14 bảng.
- Ánh xạ phân công `shipper_id` được lưu trực tiếp trong SQL Server trên cột `nha_cung_cap` của phiếu xuất bán hàng (`dbo.PhieuKho` với `loai_bien_dong = 'ban_hang'`) gắn với `ma_don_hang`, không cần thêm bảng hay tệp JSON ngoài SQL.
