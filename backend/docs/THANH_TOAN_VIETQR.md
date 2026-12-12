# Cấu hình chuyển khoản cho PCMaker

Frontend có đúng hai lựa chọn: tiền mặt khi nhận hàng và chuyển khoản qua QR của PCMaker. Chuyển khoản luôn dùng VietQR theo tổng tiền đơn. Máy hiện tại đã cấu hình Techcombank theo QR do chủ dự án cung cấp ngày 16/10/2026 và bật cả hai phương thức. Số tài khoản và tên người nhận chỉ lưu trong `backend/.env`, không đưa vào mã nguồn hay cấu hình mẫu. QR gốc đã được đọc để đối chiếu BIN và số tài khoản, thay vì chỉ chép chữ trong ảnh.

Điền các biến sau trong `backend/.env`, sau đó khởi động lại backend:

```dotenv
PAYMENT_BANK_BIN=
PAYMENT_BANK_NAME=
PAYMENT_ACCOUNT_NUMBER=
PAYMENT_ACCOUNT_NAME=
```

| Biến | Giá trị cần điền |
|---|---|
| PAYMENT_BANK_BIN | Mã BIN ngân hàng, đúng 6 chữ số |
| PAYMENT_BANK_NAME | Tên ngân hàng để hiển thị |
| PAYMENT_ACCOUNT_NUMBER | Số tài khoản, 6–19 chữ số; giữ nguyên số 0 đầu |
| PAYMENT_ACCOUNT_NAME | Tên chủ tài khoản. Backend bỏ dấu và viết hoa, dài 5–50 ký tự |

QR tự gắn đúng số tiền và nội dung của từng đơn, kể cả phí giao hàng. Cấu hình ảnh QR cố định cũ (`PAYMENT_STATIC_QR_URL`) không còn được sử dụng; một ảnh cố định không đảm bảo số tiền của từng đơn. Thông tin tài khoản ngân hàng đã chụp tại lúc tạo đơn vẫn được giữ nguyên.

Tra BIN tại [API danh sách ngân hàng của VietQR.io](https://www.vietqr.io/en/danh-sach-api/api-danh-sach-ma-ngan-hang/), hoặc xem JSON công khai tại [Danh sách ngân hàng](https://api.vietqr.io/v2/banks).

## Tích hợp đã chọn

PCMaker dùng [VietQR QuickLink](https://www.vietqr.io/qr-dong), không cần API key:

```text
https://img.vietqr.io/image/{BIN}-{soTaiKhoan}-compact2.svg?accountName=...&amount=...&addInfo=...
```

Theo [thông báo ngày 14/10/2026 của VietQR.io](https://www.vietqr.io/thong-bao-cap-nhat), API Generate sẽ dừng ngày 01/01/2027; QuickLink tiếp tục hoạt động và khuyến nghị SVG. Vì vậy không tích hợp `v2/generate`. Kiểm tra thực tế ngày 15/10/2026: URL `.svg` trả HTTP 200 với ảnh PNG, trình duyệt vẫn hiển thị QR; kiểu ảnh do dịch vụ quyết định.

QuickLink lấy BIN, tài khoản, tên hiển thị, số tiền và nội dung khi trình duyệt tải ảnh. Không gửi email, địa chỉ, tên khách hàng, danh sách linh kiện hay khóa API. Không có webhook báo nhận tiền từ QuickLink.

## Nghiệp vụ và bảo toàn dữ liệu

- `GET /api/payments/options`: hai lựa chọn và khả năng sử dụng theo cấu hình hiện tại.
- `GET /api/payments/order/{id}/instructions`: chỉ chủ đơn hoặc admin được xem.
- Tổng tiền = giá linh kiện từ SQL × số lượng + phí giao hàng của đơn. Không dùng giá khách gửi. VietQR hỗ trợ số tiền nguyên dương tối đa 13 chữ số; đơn vượt giới hạn hoặc thiếu cấu hình được từ chối, hoàn tác tồn kho và các dòng đơn.
- Nội dung chuyển khoản là `PCMK <ID đơn>`. Tất cả đơn chuyển khoản đều điền sẵn số tiền và nội dung qua VietQR, không có lựa chọn VietQR riêng. API chấp nhận mã `VIETQR` như bí danh của `BANK_TRANSFER` khi tạo đơn mới.
- Schema 14 bảng lưu phương thức, trạng thái thanh toán, mã giao dịch (`ma_giao_dich`) và thời điểm thanh toán (`ngay_thanh_toan`) trực tiếp trên bảng `DonHang`; hướng dẫn chuyển khoản đọc cấu hình ngân hàng hiện tại từ `backend/.env`.
- Chỉ admin xác nhận đã nhận tiền sau đối soát; xác nhận lặp không thu tiền hai lần. QR ngừng hiển thị sau thanh toán, hủy hoặc trả hàng.
- Mỗi đơn hàng có mã phiếu thu nội bộ ổn định `PCMK-PT-<ID đơn 6 chữ số>`, tự hiển thị trước khi xác nhận. Đây không phải mã giao dịch do ngân hàng cấp. Khi xác nhận, `transaction_id` là mã ngân hàng/tham chiếu do admin cung cấp nếu có; để trống thì dùng mã phiếu thu nội bộ. Không điền giả mã ngân hàng hoặc dùng nội dung `PCMK <mã đơn>` thay cho mã ngân hàng.
- `POST /api/payments/confirm-callback` yêu cầu admin gửi `confirmed_received: true` sau khi tự đối soát nhận đủ tiền; `transaction_id` không bắt buộc. Backend kiểm tra số tiền khớp tổng đơn, phương thức và trạng thái hiện tại. COD chỉ được ghi nhận khi đơn đã giao thành công (`delivered`). Chuyển khoản có thể xác nhận trước khi giao sau khi đã nhận tiền.
- Xác nhận cập nhật trạng thái thanh toán (`da_thanh_toan`), `ma_giao_dich` và `ngay_thanh_toan` trên bảng `DonHang`. Báo cáo doanh thu tại `/quan-tri/doanh-thu` tổng hợp trực tiếp từ `DonHang`. Hai yêu cầu đồng thời hoặc gửi lại cùng dữ liệu không ghi trùng.
- Trang admin tách cột giao hàng/thanh toán, hiện nội dung chuyển khoản và mã phiếu thu, cho nhập mã ngân hàng nếu có, yêu cầu tích xác nhận đã đối soát. Đơn đã thu hiện “Đã ghi nhận”; COD chưa đủ điều kiện hiện lý do thay vì nút xác nhận. Dữ liệu cập nhật khi quay lại tab và mỗi 30 giây.
- VNPAY/MoMo giữ cho lịch sử cũ; không nhận đơn mới bằng hai phương thức đó.

Đã kiểm tra hai phương thức, tổng tiền gồm vận chuyển, QR theo từng đơn, quyền xem và không tự xác nhận nhận tiền. Các ca nghiệp vụ chạy trên database kiểm thử riêng; không tạo đơn hoặc chuyển tiền thử trong database thật. Chưa kiểm tra nhận tiền thực. Trang đặt hàng tải lại trạng thái phương thức thanh toán khi quay lại tab để nhận cấu hình ngân hàng mới mà không xóa địa chỉ đang nhập.

## Thông tin nhận hàng mới nhất

Trang đặt hàng đọc `/users/profile` khi mở, khi quay lại tab và sau khi hồ sơ được cập nhật trong ứng dụng. Ưu tiên địa chỉ nhận hàng mặc định; nếu chưa có, lấy tên và số điện thoại trong hồ sơ. Trường khách tự sửa cho đơn hiện tại được giữ khi tải lại hồ sơ ở nền. Nút “Dùng thông tin đã lưu” bỏ thay đổi riêng và lấy lại thông tin tài khoản.
