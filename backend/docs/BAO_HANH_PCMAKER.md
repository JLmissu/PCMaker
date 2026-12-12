# Bảo hành PCMaker

## Khách hàng

Mở `/bao-hanh` trong tài khoản để xem thẻ gắn với đơn đã giao, tên sản phẩm, nhóm linh kiện, mã định danh và ngày hiệu lực. Mỗi đơn vị bán được cấp tối đa một thẻ; bộ RAM bán theo mã kit vẫn là một đơn vị bán. Mặc định dùng mã quản lý nội bộ PCMaker; cửa hàng có thể nhập serial nhà sản xuất khi có hàng thực tế. Có thể tìm theo tên, SKU, mã đơn, mã nội bộ hoặc serial và lọc trạng thái yêu cầu.

Ngay khi đơn hàng được tạo, từng đơn vị trong dòng hàng có mã cố định dạng `PCMK-LK-00000125-001`: phần giữa là ID dòng đơn, phần cuối là số thứ tự chiếc trong dòng. Mua hai chiếc cùng SKU có hai mã đuôi `001` và `002`. Chi tiết đơn hiển thị một mã hoặc khoảng mã theo số lượng, không tạo danh sách lớn trong API. Mã được tính từ khóa SQL và số lượng đã chốt, nên các đơn cũ cũng có mã ổn định; hệ thống không tự tạo thêm đơn, thẻ hoặc thời hạn bảo hành.

PC build sẵn hiển thị thành **Bộ PC [tên cấu hình]** trong giỏ, trang thanh toán và chi tiết hóa đơn. Khi đặt đơn, mỗi bộ máy nhận mã chung `PCMK-PC-<ID đơn>-<thứ tự bộ>`. Tất cả linh kiện trong cùng bộ đều hiển thị mã này trên thẻ bảo hành; hai bộ cùng cấu hình nhận hai mã bộ khác nhau. Mở phần chi tiết để xem linh kiện bên trong. Linh kiện mua lẻ cùng model vẫn là mục riêng, không bị gộp nhầm vào bộ.

Các dòng linh kiện bên dưới vẫn phục vụ trừ/hoàn kho và bảo hành theo từng món. Sau khi giao, admin chọn đúng mã bộ và linh kiện để cấp thẻ, tự chọn chính sách PC build sẵn. Mỗi thẻ có thời hạn, trạng thái và lịch sử sửa/đổi riêng; định danh riêng chỉ dùng để phân biệt đơn vị linh kiện khi xử lý. Tìm theo mã bộ PC để lấy các thẻ cùng máy. Tên bộ, thành phần và mã bộ được chốt trong đơn, không thay đổi khi admin sửa hoặc ẩn cấu hình đang bán. Đơn cũ chưa lưu quan hệ với bộ PC giữ nguyên dữ liệu; không tự đoán cấu hình đã bán.

Khi thẻ còn hiệu lực và đơn chưa trả/hoàn tiền, khách gửi mô tả lỗi từ 3 đến 10.000 ký tự, kèm tối đa 4 ảnh JPG/PNG/WebP, mỗi ảnh tối đa 5 MB và 25 megapixel. Ảnh được chuẩn hóa WebP, bỏ metadata, lưu trong `backend/media/warranties`. Ảnh chỉ được trả qua API có đăng nhập và kiểm tra quyền chủ đơn hoặc admin; thư mục này không được mount tĩnh. Khi chuyển máy, chép cả thư mục media cùng database.

Một thẻ chỉ có một yêu cầu đang chờ hoặc đang xử lý. Khách không thể xem hoặc gửi yêu cầu trên thẻ của người khác. Yêu cầu mới sau một lần sửa/đổi đã kết thúc được phép trong thời hạn còn lại; yêu cầu cũ được giữ nguyên.

## Quản trị

Mở `/quan-tri/bao-hanh`. Nút **Cấp bảo hành** tìm mọi linh kiện thuộc đơn đã giao, gồm linh kiện khách mua lẻ và linh kiện trong PC build sẵn; danh sách hiển thị nhóm linh kiện và số thẻ đã cấp so với số lượng mua. Chọn **Dùng mã nội bộ từ đơn hàng (tự động)** để xem mã kế tiếp; backend khóa đơn, kiểm tra số thẻ đã cấp và lấy mã theo số thứ tự còn trống khi lưu. Hai yêu cầu cấp đồng thời không dùng chung một mã. Có thể chọn **Nhập serial nhà sản xuất** khi có serial thật; API cũ truyền `serial_number` vẫn dùng được, bỏ trường này hoặc truyền `null` sẽ dùng mã nội bộ. SQL tiếp tục áp dụng ràng buộc định danh duy nhất. Mã nội bộ không đại diện cho serial nhà sản xuất.

### Thời hạn và chính sách khi cấp thẻ

Thông số `warranty_months` (vật lý: `bao_hanh_thang`) trong `ThongSoSanPham` lưu thời hạn riêng của từng sản phẩm, cho phép 1–120 tháng và chỉnh được trong form sản phẩm. Danh mục hiện tại được bổ sung mức mẫu của **đồ án PCMaker**: CPU, mainboard, RAM, GPU, SSD và nguồn 36 tháng; case và tản nhiệt 12 tháng. Đây là chính sách mẫu của cửa hàng, không phải cam kết bảo hành của nhà sản xuất. Các thời hạn đã cấu hình riêng được giữ nguyên. Sản phẩm mới để trống thời hạn sẽ dùng mức mặc định theo nhóm này khi cấp thẻ.

Khi chọn linh kiện, form tự điền thời hạn và ngày bắt đầu theo ngày giao hàng (giờ Việt Nam). Ngày hết hạn chỉ đọc, do backend tính theo tháng lịch và hiệu lực tới 23:59:59 ngày cuối. Ví dụ bắt đầu 16/10/2026, thời hạn 12 tháng thì hết hạn 15/10/2027; bắt đầu 29/02/2024, thời hạn 12 tháng thì hết hạn 28/02/2025. Đổi ngày bắt đầu sẽ tính lại. Nếu thời hạn sản phẩm đổi sau khi mở form, backend trả 409 và yêu cầu chọn lại linh kiện.

Box **Chính sách bảo hành** cho chọn linh kiện tiêu chuẩn, linh kiện trong PC build sẵn hoặc hỗ trợ tại cửa hàng; nội dung điều khoản hiển thị ngay dưới lựa chọn. **Ghi chú bổ sung** là ô riêng, không bắt buộc. Khi cấp thẻ, backend tự tính lại ngày hết hạn, chốt nội dung chính sách, số tháng và ghi chú vào trường ghi chú hiện có của thẻ. Thay đổi thời hạn sản phẩm hoặc danh mục chính sách sau này không làm đổi thẻ cũ.

API admin `GET /api/warranties/admin/policies` trả danh mục chính sách; `GET /api/warranties/admin/coverage-preview?product_id=...&starts_on=YYYY-MM-DD` trả thời hạn và ngày hiệu lực. Form cấp thẻ gửi `policy_id`, `starts_at` và `expected_warranty_months`, không gửi ngày hết hạn. API cũ gửi ngày hết hạn mà không có `policy_id` vẫn được hỗ trợ cho công cụ quản trị cũ.

Luồng yêu cầu:

- Chờ tiếp nhận → Đang kiểm tra / xử lý: bắt buộc ghi thông tin tiếp nhận.
- Đang xử lý → Đang xử lý: bổ sung tiến độ, giữ lịch sử trước đó.
- Đang xử lý → Hoàn tất: chọn sửa chữa hoặc đổi mới, bắt buộc ghi kết quả.
- Chờ tiếp nhận / Đang xử lý → Từ chối: bắt buộc ghi lý do.
- Hoàn tất / Từ chối: chỉ xem lại, không mở lại hay sửa đè kết quả. Khách có thể gửi yêu cầu mới nếu còn đủ điều kiện.

Mỗi bước lưu người thực hiện, thời điểm UTC, trạng thái trước/sau và nội dung; frontend hiển thị theo giờ Việt Nam. Form gửi trạng thái và mã sự kiện cuối đã đọc; thao tác từ màn hình cũ bị từ chối bằng 409. Hồ sơ có trước bản mở rộng không được tự dựng lịch sử giả.

## Đổi mới và kho

Chỉ đổi **một đơn vị cùng mã sản phẩm đã mua**. Admin xác nhận đã nhận hàng lỗi và đối chiếu mã định danh. Nếu thẻ dùng mã nội bộ, hệ thống tự thêm hậu tố `-R1`, `-R2`… theo số lần đổi đã hoàn tất; mã tiếp nhận cũ vẫn được giữ trong hồ sơ. Thẻ dùng serial nhà sản xuất vẫn yêu cầu serial mới khác serial hiện tại và các serial đã tiếp nhận trên thẻ. Backend kiểm tra tồn kho, khóa đơn → thẻ → yêu cầu → sản phẩm, giảm tồn một đơn vị và ghi `PhieuKho` loại xuất cùng `ChiTietPhieuKho` số lượng -1. Tham chiếu phiếu là `warranty:<ma_yeu_cau>`.

Phiếu xuất, mã định danh mới, kết quả và lịch sử cùng một giao dịch SQL. Lỗi ở bất kỳ bước nào hoàn tác toàn bộ; gửi lặp không xuất kho lần hai. Không cộng hàng lỗi vào kho bán, không tạo doanh thu hay khoản chi giả. Hồ sơ giữ mã tiếp nhận và phiếu đổi; thẻ dùng mã mới nhưng giữ nguyên ngày hết hạn. Đổi sang model khác, gia hạn riêng, thu hồi/hoàn trả nhà cung cấp và shipper nhận/trả bảo hành chưa thuộc luồng này.

## Email

Dùng cấu hình Gmail SMTP sẵn có trong `.env`, không có API key hoặc mật khẩu ở frontend. Sau khi giao dịch SQL thành công, tác vụ nền gửi thông báo tới email chủ đơn khi khách gửi yêu cầu hoặc admin cập nhật bước xử lý. Email chứa mã yêu cầu, đơn, sản phẩm, trạng thái và nội dung bước đó.

Trạng thái gửi được lưu tại sự kiện: chờ gửi, đang gửi, đã gửi, thất bại hoặc chưa cấu hình. SMTP lỗi không làm mất yêu cầu hay chạy lại phiếu kho. Admin xem trạng thái trong lịch sử và bấm **Gửi lại thông báo** cho bước mới nhất. Gửi thành công không có nghĩa email đã vào Inbox; cần kiểm tra cả Spam. Chưa có hàng đợi email tự thử lại khi tiến trình tắt; admin chủ động gửi lại nếu cần.

## SQL và kiểm thử

Schema 14 bảng lưu yêu cầu, ảnh và lịch sử xử lý trong `YeuCauBaoHanh`. Ảnh thực tế nằm trong `backend/media/warranties`.

Mã nội bộ dùng trường `serial_number` hiện có (`BaoHanh.so_seri`); thời hạn dùng `ThongSoSanPham`, nội dung chính sách dùng ghi chú thẻ. Các mã `internal_code_start`/`internal_code_end` trả trong chi tiết đơn được tính từ ID dòng và số lượng, không sửa dữ liệu đơn cũ.

Schema 14 bảng lưu nhóm PC trên `ChiTietDonHang` và mã bộ, thứ tự đơn vị trên `BaoHanh`. Chỉ mục duy nhất ngăn cấp trùng đơn vị.

API giỏ giữ `items` là các linh kiện để tương thích và thêm `lines` để hiển thị theo bộ. API đơn giữ `items`, thêm `display_items` theo hóa đơn. `PUT /api/cart/bundles/{key}` nhận số bộ từ 1–20, `DELETE` cùng đường dẫn xóa cả bộ; các thao tác mua lẻ chỉ đổi phần mua lẻ. Giỏ hỗ trợ tối đa 50 bộ PC. Cấp thẻ gửi thêm `order_item_id` và `unit_number` từ mục đủ điều kiện, backend xác nhận quyền, đơn, phạm vi và mã bộ; frontend không được tự đặt mã bộ.

Sau khi khôi phục dữ liệu danh mục cũ, có thể bổ sung thời hạn còn thiếu bằng lệnh sau trong thư mục `backend` (dùng môi trường Python của dự án). Lệnh lặp an toàn, chỉ thêm thông số còn thiếu, không sửa thời hạn riêng:

```powershell
@'
from app.database.connection import db
from app.services.warranty_policy import fill_missing_terms
with db.session() as session:
    changed = fill_missing_terms(session)
print(f"Đã bổ sung {changed} thời hạn")
'@ | .\venv\Scripts\python.exe -
```

`tests/warranty_cases.py` được tích hợp vào bộ SQL tạm: điều kiện thời hạn, phân quyền, yêu cầu trùng, chuyển trạng thái, cạnh tranh đồng thời, tồn kho, serial, ảnh riêng tư, SMTP lỗi/gửi lại, tính ngày cuối tháng/năm nhuận, chốt chính sách và bổ sung thời hạn lặp an toàn. Không sửa đơn thật hoặc gửi email ra ngoài trong các kiểm thử tự động.
