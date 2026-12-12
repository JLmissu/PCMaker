# PCMaker

Đây là đồ án web bán linh kiện máy tính và hỗ trợ build PC bằng AI mà mình làm. Phần frontend dùng React (chạy bằng Vite), Tailwind CSS và Axios để gọi API. Phần backend viết bằng FastAPI, kết nối thẳng vào SQL Server qua `pyodbc` bằng SQL thuần (không dùng SQLAlchemy). Giao diện được dựng lại theo mẫu Figma nền tối, chữ sáng, điểm nhấn màu vàng chanh và dùng font Be Vietnam Pro.

## Cấu trúc thư mục

```text
WebPCMaker/
├── README.md                     File hướng dẫn chạy backend và frontend
├── backend/
│   ├── app/                      Code API, model dữ liệu, kết nối DB và logic xử lý
│   ├── crawlers/                 Phần lấy giá linh kiện từ mấy shop bên ngoài
│   ├── database/sqlserver/       File tạo 14 bảng và ghi chú SQL Server
│   ├── docs/                     Tài liệu chi tiết về nghiệp vụ, giao hàng, QR, bảo hành
│   ├── media/                    Ảnh sản phẩm, ảnh PC build sẵn và ảnh bảo hành
│   ├── tests/                    Các file test tự động của backend
│   ├── venv/                     Môi trường Python đã cài sẵn thư viện
│   ├── .env                      File cấu hình chạy thật trên máy mình
│   ├── main.py                   File chính khởi chạy FastAPI
│   └── run_backend.ps1           Script chạy nhanh backend
└── frontend/
    ├── src/                      Các trang web, component, CSS và chỗ gọi Axios
    ├── public/                   Favicon, robots.txt và file ghi nguồn ảnh tham khảo
    ├── scripts/                  Script kiểm tra lại file chạy frontend
    ├── node_modules/             Thư viện frontend đã cài sẵn
    ├── package.json              Danh sách thư viện và lệnh pnpm
    ├── pnpm-lock.yaml            File khóa phiên bản thư viện
    └── run_frontend.ps1          Script chạy dev, build hoặc xem thử bản build
```

## Cách chạy trên máy

Trước khi chạy web thì nhớ mở SQL Server lên trước và kiểm tra thông tin kết nối trong `backend/.env`. Trên máy này đã có sẵn hai thư mục `backend/venv` và `frontend/node_modules`, nên cứ giữ lại để chạy luôn cho đỡ phải cài lại từ đầu.

Mở terminal thứ nhất để chạy backend:

```powershell
Set-Location D:\WebPCMaker\backend
.\run_backend.ps1
```

Chạy xong thì vào [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) để xem danh sách API trên Swagger. Nếu vào đường dẫn `/` thì backend sẽ trả về trạng thái đã kết nối được SQL Server hay chưa.

Mở thêm terminal thứ hai để chạy frontend:

```powershell
Set-Location D:\WebPCMaker\frontend
.\run_frontend.ps1
```

Lúc này mở trình duyệt vào [http://127.0.0.1:5173](http://127.0.0.1:5173) là thấy giao diện web. Nếu sang máy khác hoặc lỡ xóa `node_modules`, vào thư mục `frontend` rồi chạy `pnpm install --frozen-lockfile` để cài lại thư viện.

Hai file `.ps1` có kiểm tra sẵn xem server đã mở chưa, nếu lỡ chạy lại lần nữa thì nó chỉ báo server đang mở rồi thoát. Trường hợp cổng 8000 hoặc 5173 bị chương trình khác chiếm thì script cũng báo để mình tắt bớt. Mỗi lần sửa code backend xong nhớ bấm Ctrl+C ở terminal backend rồi chạy lại để nhận code mới.

Khi muốn build ra thư mục `dist` và xem thử bản build:

```powershell
Set-Location D:\WebPCMaker\frontend
.\run_frontend.ps1 -Build
.\run_frontend.ps1 -Preview
```

Bản preview chạy ở [http://127.0.0.1:4173](http://127.0.0.1:4173). Ai quen gõ trực tiếp thì cũng có thể dùng `pnpm dev`, `pnpm lint`, `pnpm build` hoặc `pnpm preview` như bình thường.

## Cấu hình và kết nối

Mẫu biến môi trường nằm trong `backend/.env.example`, gồm cấu hình SQL Server, chuỗi bí mật JWT, khóa API Gemini, Gmail SMTP để gửi OTP và thông tin tài khoản ngân hàng tạo mã QR. Giá trị thật mình điền ở `backend/.env`, còn bên frontend không chứa mật khẩu DB hay API key gì cả.

Khi chạy bằng Vite (cả dev lẫn preview), mấy đường dẫn `/api` và `/media` sẽ được chuyển tiếp thẳng sang backend ở `http://127.0.0.1:8000`, còn `/backend-health` trỏ tới `/` để kiểm tra SQL. Lúc test có thể đổi địa chỉ backend tạm bằng biến `PCMAKER_API_TARGET`.

Nếu đem thư mục `dist` lên host thì cần cấu hình proxy cho `/api`, `/media`, `/backend-health` và trỏ các đường dẫn React Router về `index.html`, hoặc khai báo `VITE_API_BASE_URL` theo file `frontend/.env.example` trước khi build. Bên backend cũng nhớ thêm domain frontend vào `CORS_ORIGINS` (mặc định đang mở cho `http://localhost:5173` và `http://127.0.0.1:5173`).

## Các trang trong web

| Đường dẫn                              | Trang này dùng để làm gì                                                                                                        |
| -------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| `/`                                    | Trang chủ có banner, danh mục linh kiện, mấy bộ PC build sẵn và sản phẩm nổi bật                                                |
| `/linh-kien`, `/san-pham/:slug`        | Xem danh sách linh kiện, tìm kiếm, lọc thông số, xem ảnh, tồn kho, đánh giá và thêm vào giỏ                                     |
| `/pc-build-san`, `/pc-build-san/:slug` | Xem chi tiết từng bộ PC build sẵn, mua nguyên bộ hoặc đẩy qua trang build PC để chỉnh tiếp                                      |
| `/build-pc`                            | Tự chọn linh kiện, hỏi AI gợi ý cấu hình, xem tổng tiền, kiểm tra tương thích và tải file TXT                                   |
| `/dang-nhap`, `/dang-ky`               | Đăng nhập và tạo tài khoản mới, đăng nhập xong sẽ quay lại đúng trang đang xem dở                                               |
| `/quen-mat-khau`, `/dat-lai-mat-khau`  | Gửi mã OTP 6 số qua Gmail rồi đặt lại mật khẩu                                                                                  |
| `/gio-hang`, `/dat-hang`               | Sửa số lượng trong giỏ, nhập địa chỉ nhận hàng và chọn thanh toán COD hoặc quét QR                                              |
| `/tai-khoan`                           | Sửa thông tin cá nhân, địa chỉ mặc định và đổi mật khẩu                                                                         |
| `/don-hang`, `/don-hang/:id`           | Xem đơn hàng đã đặt và theo dõi quá trình giao hàng                                                                             |
| `/thanh-toan`, `/bao-hanh`             | Xem lịch sử thanh toán, thẻ bảo hành và gửi yêu cầu bảo hành                                                                    |
| `/cau-hinh-da-luu`, `/lich-su-ai`      | Mở lại các cấu hình PC đã lưu và xem lại mấy đoạn chat cũ với AI                                                                |
| `/quan-tri`                            | Trang quản trị cho admin/nhân viên: sản phẩm, danh mục, PC build sẵn, đơn hàng, điều phối, kho, Excel, doanh thu, bảo hành, giá |
| `/giao-hang`                           | Trang riêng cho shipper: xem đơn được giao, tiền COD cần thu và bấm cập nhật trạng thái giao hàng                               |

Tất cả trang đều lấy dữ liệu từ API và có xử lý lúc đang tải, lúc trống hoặc bị lỗi. Token đăng nhập JWT mình lưu trong `sessionStorage` (đóng tab là hết phiên), còn cấu hình PC đang chọn dở với giao diện sáng/tối thì lưu trong `localStorage`. Khi mở web, frontend gọi `/api/users/profile` để kiểm tra phiên; nếu API trả lỗi 401 thì yêu cầu đăng nhập lại. Ngoài việc ẩn mấy nút quản trị trên giao diện, backend vẫn kiểm tra lại quyền ở từng API.

## Nhập nhiều sản phẩm bằng Excel

Nếu cần thêm nhiều linh kiện cùng lúc, đăng nhập tài khoản admin rồi vào mục Quản trị, mở Sản phẩm và chọn Nhập từ Excel. Tải file mẫu `.xlsx` về, điền dữ liệu vào sheet `San pham`, tải lên xem trước rồi mới bấm xác nhận lưu. Mỗi file giới hạn tối đa 500 dòng và nặng không quá 5 MB.

Các cột bắt buộc phải điền gồm `ma_hang`, `ten_san_pham`, `danh_muc`, `thuong_hieu` và `gia_ban` (giá nhập số nguyên VND, tồn kho bỏ trống sẽ tự tính là 0). Cột ảnh là `anh_1`, `anh_2`. Phần thông số kỹ thuật có thể điền chuỗi JSON hoặc nhập bên sheet `Thong so`, và không nhập công thức Excel vào ô dữ liệu.

Mã hàng nào đã có sẵn trong DB thì hệ thống bỏ qua để không ghi đè dữ liệu cũ. Nếu file có dòng lỗi (trùng mã, sai danh mục, sai kiểu thông số) thì backend báo rõ từng dòng và chưa lưu gì cả. Khi xác nhận lưu thành công, những sản phẩm có tồn kho ban đầu lớn hơn 0 sẽ tự tạo thêm phiếu điều chỉnh kho; còn nhập/xuất hàng về sau thì thao tác trong mục kho.

Ba endpoint của chức năng này là `GET /api/products/admin/import-template.xlsx`, `POST /api/products/admin/import-preview` và `POST /api/products/admin/import-excel` (khi xác nhận sẽ gửi kèm mã `digest` lấy từ bước xem trước).

## AI tư vấn build PC và kiểm tra tương thích

Khi người dùng gửi yêu cầu build PC, frontend gọi `/api/ai/suggest`. Thay vì để AI tự bịa tên linh kiện ngoài thị trường, backend sẽ lọc trước tối đa 24 bộ cấu hình hợp lệ từ các sản phẩm đang có trong SQL Server (tìm trong giới hạn 5.000 bước), rồi đưa danh sách đó cho Gemini chọn `candidate_id` phù hợp nhất và viết giải thích. Cách này giúp AI không tư vấn nhầm hàng không có trong shop, nhưng cũng có hạn chế là chưa chắc tìm ra cấu hình tốt nhất tuyệt đối trong cả kho. Nếu người dùng đã có sẵn vài món (`existing_parts`), ngân sách sẽ chỉ tính cho những linh kiện cần mua thêm.

Cần điền `GEMINI_API_KEY` trong `backend/.env` thì AI mới chạy thật được, thứ tự model dự phòng chỉnh ở biến `GEMINI_MODELS`. Nếu Gemini trả sai định dạng JSON hoặc vi phạm quy tắc giá/tồn kho, backend sẽ gửi lại lỗi để AI chọn lại tối đa 3 lần; hết 3 lần vẫn lỗi thì trả mã 502. Khi gặp lỗi tạm thời như 408, 500, 502, 503, 504, backend thử lại tối đa 2 lần rồi mới đổi sang model kế tiếp. Toàn bộ thời gian chờ phía backend giới hạn 180 giây, còn frontend chờ tối đa 200 giây (có nút "Dừng chờ kết quả" để người dùng hủy chờ và giữ nguyên cấu hình đang chọn).

Về kiểm tra tương thích, mỗi cấu hình chỉ được dùng một chuẩn RAM DDR (trộn DDR4 với DDR5 sẽ bị chặn bằng mã lỗi `RAM_TYPE_MIXED`). Hệ thống đối chiếu socket CPU với mainboard, chuẩn RAM, bus RAM, kích thước case, công suất nguồn, tản nhiệt và các thông số đã nhập như `supported_cpu_skus` hay `supported_storage_interfaces`. Riêng những phần chưa có đủ dữ liệu để kiểm tra (ví dụ phiên bản BIOS) thì hệ thống liệt kê trong `compatibility.unchecked_checks` để người mua tự lưu ý, tránh việc web tự đoán sai thông số.

## Database, PC build sẵn và cập nhật giá

Backend dùng database SQL Server tên `QuanLyLinhKienMayTinh` trên `localhost\MSSQLSERVER01` với 14 bảng. Tên bảng và cột trong SQL được đặt bằng tiếng Việt và ánh xạ sang tên trường tiếng Anh của API trong file `backend/app/database/vietnamese.py`.

File [schema_14.sql](backend/database/sqlserver/schema_14.sql) dùng để tạo 14 bảng trên một database trống. Mấy file script còn giữ lại trong thư mục `backend/`:

| File script           | Công dụng                                                          |
| --------------------- | ------------------------------------------------------------------ |
| `init_db.py`          | Chạy file `schema_14.sql` để tạo cấu trúc bảng trên DB trống       |
| `verify_sqlserver.py` | Kiểm tra lại xem DB hiện tại có đủ 14 bảng, khóa ngoại và ràng buộc chưa |
| `export_ssms.py`      | Xuất toàn bộ DB (hoặc thêm `--catalog-only` để chỉ xuất sản phẩm) ra file `.sql` chạy trong SSMS |
| `sql_data.py`         | Chứa mấy hàm phụ trợ để xuất và khôi phục dữ liệu cho script và test |
| `manage_admin.py`     | Cấp quyền admin cho một email đã đăng ký (vd: `manage_admin.py email@example.com`) |

Danh sách bộ PC build sẵn và cấu hình người dùng tự lưu đều nằm chung trong bảng `CauHinhMayTinh`. Giá và tồn kho của bộ PC build sẵn được tính trực tiếp từ giá từng linh kiện hiện tại. Nếu admin bấm ẩn bộ PC nào thì trạng thái ẩn lưu tạm ở file `backend/.prebuilt-visibility.json`. Tám bộ PC build sẵn có sẵn ảnh minh họa bằng AI nằm trong `backend/media/prebuilts` (nguồn và prompt ghi ở `backend/database/prebuilt_illustrations.json`). Khi đổi linh kiện bên trong cấu hình, web tự bỏ ảnh AI cũ và quay về dùng ảnh vỏ case để khỏi bị lệch hình; còn đổi giá hoặc tồn kho thì ảnh vẫn giữ nguyên.

Về cập nhật giá, crawler đọc dữ liệu JSON/JSON-LD từ các link cửa hàng đã lưu sẵn trong `backend/crawlers/price_sources.json` (như MemoryZone, HACOM, GEARVN...). Crawler chỉ lấy giá khi khớp đúng model/SKU và bỏ qua giá trả góp, giá gạch ngang hay giá "liên hệ". Admin có thể vào Quản trị, mở Nhật ký giá rồi bấm Cập nhật giá ngay, hoặc để lịch tự chạy nền mỗi 6 tiếng theo cấu hình trong `backend/.env` (`PRICE_CRAWLER_ENABLED=yes`, `PRICE_CRAWLER_INTERVAL_HOURS=6`, `PRICE_CRAWLER_TIMEOUT=15`, `PRICE_CRAWLER_MAX_CHANGE_PERCENT=50`). Mình có dùng khóa `sp_getapplock` trong SQL để tránh bị chạy trùng hai phiên cùng lúc, và nếu giá mới chênh quá 50% thì chỉ ghi log chờ admin xem lại, tạm giữ nguyên giá bán cũ. Crawler chỉ cập nhật giá, không đụng tới số lượng tồn kho.

## Đặt hàng, giao hàng, thanh toán và quên mật khẩu

Lúc khách đặt hàng, backend lấy giá và tồn kho trực tiếp từ SQL rồi trừ tồn, tạo đơn, tạo chi tiết đơn và phiếu kho trong cùng một giao dịch. Nếu hủy đơn hoặc trả hàng thì tồn kho được cộng lại đúng một lần. Địa chỉ giao hàng được chụp lại vào đơn lúc đặt nên sau này khách có đổi địa chỉ trong hồ sơ thì đơn cũ vẫn không bị thay đổi. Số điện thoại yêu cầu nhập đúng 10 chữ số bắt đầu bằng số 0.

Luồng giao hàng chia vai trò khá rõ: admin hoặc nhân viên duyệt đơn ở `/quan-tri/don-hang` và phân shipper ở `/quan-tri/dieu-phoi` (mã shipper được lưu trên phiếu xuất bán trong bảng `PhieuKho`). Shipper vào `/giao-hang` chỉ thấy đơn của mình và bấm chuyển lần lượt từ `pending` sang `picking`, `shipping`, rồi `delivered` hoặc `returned`. Phần doanh thu ở `/quan-tri/doanh-thu` tính trực tiếp từ bảng `DonHang`, có lọc theo năm và xuất ra file Excel.

Thanh toán hiện hỗ trợ tiền mặt (COD) và chuyển khoản bằng mã VietQR QuickLink tự điền sẵn số tiền kèm nội dung `PCMK <ID đơn>`. Thông tin ngân hàng cấu hình bằng `PAYMENT_BANK_BIN`, `PAYMENT_BANK_NAME`, `PAYMENT_ACCOUNT_NUMBER`, `PAYMENT_ACCOUNT_NAME` trong `backend/.env`; nếu để trống thì web chỉ hiện COD. Đồ án mình chưa làm webhook ngân hàng tự động báo tiền về, nên admin vẫn vào xác nhận thủ công sau khi đối soát (và COD chỉ bấm thu tiền được sau khi shipper báo đã giao xong).

Chức năng quên mật khẩu gửi mã OTP 6 số qua Gmail SMTP qua 3 API: `POST /api/auth/forgot-password`, `POST /api/auth/verify-reset-otp` và `POST /api/auth/reset-password`. Mã OTP có hạn 60 giây, nhập sai tối đa 2 lần. Phần này mình lưu mã OTP đã băm SHA-256 trong RAM của backend (không tạo thêm bảng SQL), nên nếu tắt mở lại backend là mã cũ sẽ hết hiệu lực. Sau khi đổi mật khẩu thành công, mật khẩu mới được băm bằng bcrypt và các token đăng nhập cũ bị hủy để bắt đăng nhập lại. Để gửi được mail thật cần điền `SMTP_HOST=smtp.gmail.com`, `SMTP_PORT=587`, `SMTP_TLS=yes`, `SMTP_SSL=no`, `SMTP_USERNAME`, `SMTP_FROM` và mật khẩu ứng dụng Gmail vào `SMTP_PASSWORD` rồi khởi động lại backend.

Mình có ghi kỹ hơn về từng luồng trong mấy file tài liệu riêng: [nghiệp vụ 14 bảng và kho/Excel/doanh thu](backend/docs/NGHIEP_VU_PCMAKER.md), [giao hàng](backend/docs/GIAO_HANG_PCMAKER.md) và [cấu hình ngân hàng và QR](backend/docs/THANH_TOAN_VIETQR.md).

## Giao diện, ảnh và bảo hành

Ảnh sản phẩm do admin tải lên được backend kiểm tra định dạng (JPG/PNG/WebP), chuyển về WebP và lưu trong `backend/media/products`, truy cập qua `/media/products`. File `backend/media/product-images.json` lưu thông tin nguồn ảnh ban đầu. Một số ảnh minh họa khác của giao diện có ghi nguồn ở [image-credits.html](frontend/public/image-credits.html). Nếu mang project sang máy khác thì nhớ chép luôn thư mục `backend/media` đi kèm database để ảnh không bị lỗi mất hình.

Bên frontend mình vẫn giữ các file CSS chính (`frontend/src/index.css`, `frontend/src/functional.css`, `frontend/src/storefront.css`, `frontend/src/refresh.css`) vì tất cả đang được import trong `frontend/src/main.jsx`. Thanh menu dùng `StorefrontNav.jsx` hỗ trợ rê chuột trên máy tính và chạm mở danh sách trên điện thoại. Ở trang build PC, ô ngân sách nhận số nguyên từ 1 đến 1 tỷ đồng và có sẵn nút gợi ý nhanh mốc 100 triệu.

Về bảo hành, mỗi chiếc linh kiện trong đơn (kể cả linh kiện lẻ lẫn linh kiện nằm trong bộ PC build sẵn) đều có mã nội bộ dạng `PCMK-LK-<ID dòng đơn>-<số thứ tự>`, còn nguyên bộ PC build sẵn có mã nhóm `PCMK-PC-<ID đơn>-<thứ tự bộ>` để dễ tra cứu. Khách theo dõi và gửi yêu cầu bảo hành ở `/bao-hanh`, còn admin xử lý ở `/quan-tri/bao-hanh`. Thời hạn bảo hành từng món nhập ở ô "Bảo hành (tháng)" trong quản trị (mẫu mình đang để 36 tháng cho CPU, mainboard, RAM, GPU, SSD, nguồn và 12 tháng cho case, tản nhiệt). Nếu đổi mới linh kiện thì mã nội bộ thêm đuôi `R1`, `R2` và trừ 1 sản phẩm tồn kho bán ra. Yêu cầu và lịch sử bảo hành lưu trong bảng `YeuCauBaoHanh`, ảnh lỗi khách gửi nằm ở `backend/media/warranties`. Chi tiết hơn xem thêm ở [Bảo hành PCMaker](backend/docs/BAO_HANH_PCMAKER.md).

## Chạy kiểm thử

Chạy mấy file test backend (nên chạy từng lệnh riêng vì các file test SQL sẽ tự tạo một DB tạm để test rồi tự xóa sau khi chạy xong):

```powershell
Set-Location D:\WebPCMaker\backend
.\venv\Scripts\python.exe tests\test_helpers.py
.\venv\Scripts\python.exe tests\test_schema14.py
.\venv\Scripts\python.exe tests\test_product_excel.py
.\venv\Scripts\python.exe tests\test_price_reader.py
.\venv\Scripts\python.exe -m pip check
```

Nếu đã bật cả backend lẫn frontend thì có thể chạy thêm 2 script này để kiểm tra lỗi mở trùng server:

```powershell
Set-Location D:\WebPCMaker\backend
.\tests\test_run_backend.ps1
Set-Location D:\WebPCMaker\frontend
.\scripts\test_run_frontend.ps1
```
