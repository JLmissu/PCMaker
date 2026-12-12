# PCMaker

Web bán linh kiện máy tính và hỗ trợ cấu hình PC bằng AI. Frontend viết bằng React (Vite), Tailwind CSS và Axios. Backend viết bằng FastAPI, kết nối trực tiếp SQL Server qua `pyodbc` bằng SQL thuần (không dùng SQLAlchemy).

## Yêu cầu môi trường

Để chạy dự án từ mã nguồn trên máy mới, cần cài sẵn:

- Python 3.11 trở lên (đã kiểm thử trên Python 3.14)
- Node.js 22.12 trở lên hoặc 24 LTS (dùng `pnpm` hoặc `npm`)
- Microsoft SQL Server (bản Express hoặc Developer đều dùng được)
- Microsoft ODBC Driver 17 for SQL Server (dùng cho `pyodbc` kết nối SQL Server)

## Hướng dẫn cài đặt và chạy từ đầu

### 1. Tải mã nguồn

```powershell
git clone https://github.com/JLmissu/PCMaker.git
cd PCMaker
```

### 2. Cài backend và tạo file cấu hình `.env`

Tạo môi trường ảo Python và cài thư viện:

```powershell
cd backend
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

Sao chép file mẫu cấu hình thành `backend/.env`:

```powershell
Copy-Item .env.example .env
```

Mở `backend/.env` và chỉnh các biến tối thiểu để chạy được web:

- `SQL_SERVER`: tên instance SQL Server trên máy, ví dụ `localhost`, `localhost\SQLEXPRESS` hoặc `localhost\MSSQLSERVER01`.
- `SQL_DATABASE`: tên database, mặc định là `QuanLyLinhKienMayTinh`.
- `SQL_DRIVER`: mặc định `ODBC Driver 17 for SQL Server`. Nếu máy chỉ có bản 18 thì đổi thành `ODBC Driver 18 for SQL Server`.
- `SQL_TRUSTED_CONNECTION`: để `yes` nếu dùng Windows Authentication. Nếu đăng nhập bằng tài khoản `sa` hoặc SQL Login, đổi thành `no` rồi điền thêm `SQL_USERNAME` và `SQL_PASSWORD`.
- `JWT_SECRET`: đổi thành một chuỗi ngẫu nhiên bất kỳ.

Các nhóm biến còn lại là tùy chọn, có thể để trống khi mới chạy thử:

- `GEMINI_API_KEY`: cần điền khi dùng tính năng AI gợi ý build PC.
- `SMTP_HOST`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM`: cần điền khi muốn gửi email OTP quên mật khẩu thật (Gmail dùng App Password, cổng `587`, `SMTP_TLS=yes`, `SMTP_SSL=no`).
- `PAYMENT_BANK_BIN`, `PAYMENT_BANK_NAME`, `PAYMENT_ACCOUNT_NUMBER`, `PAYMENT_ACCOUNT_NAME`: cần điền khi muốn hiện mã chuyển khoản VietQR; nếu để trống, trang đặt hàng chỉ mở thanh toán tiền mặt (COD).

### 3. Khởi tạo cơ sở dữ liệu SQL Server

Đảm bảo dịch vụ SQL Server đang chạy trên máy, sau đó chọn một trong hai cách dưới đây.

Cách 1: Khởi tạo tự động bằng Python (khuyên dùng). Chạy tại thư mục `backend`:

```powershell
.\venv\Scripts\python.exe init_db.py
.\venv\Scripts\python.exe verify_sqlserver.py
```

Lệnh `init_db.py` tự kiểm tra và tạo database `QuanLyLinhKienMayTinh` nếu chưa có, rồi chạy toàn bộ file [schema_14.sql](backend/database/sqlserver/schema_14.sql) để tạo đủ 14 bảng và các ràng buộc. Lệnh `verify_sqlserver.py` xác nhận lại bảng, khóa ngoại và ràng buộc kiểm tra đã đúng chuẩn.

Cách 2: Tạo thủ công trong SQL Server Management Studio (SSMS). Tạo một database trống tên `QuanLyLinhKienMayTinh`, chọn database đó rồi mở và chạy file `backend/database/sqlserver/schema_14.sql`. Nếu có file `.sql` dữ liệu mẫu xuất từ `export_ssms.py`, mở trực tiếp file đó trong SSMS và bấm F5 (file tự tạo DB nếu chưa có và không ghi đè dữ liệu đã tồn tại).

Nếu chuyển cả dữ liệu sản phẩm từ máy khác sang, nhớ sao chép thêm thư mục `backend/media` để ảnh sản phẩm và ảnh bảo hành hiển thị đủ.

### 4. Cài thư viện frontend

Mở thư mục `frontend` và cài gói phụ thuộc:

```powershell
cd ..\frontend
pnpm install --frozen-lockfile
```

Nếu máy chưa cài `pnpm`, bạn có thể chạy `npm install` thay thế.

### 5. Chạy backend và frontend

Mở terminal thứ nhất tại thư mục `backend`:

```powershell
.\run_backend.ps1
```

Nếu PowerShell chặn chạy file `.ps1`, chạy trước lệnh `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` hoặc khởi động trực tiếp bằng uvicorn:

```powershell
.\venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Backend chạy tại [http://127.0.0.1:8000](http://127.0.0.1:8000). Truy cập `/` để xem trạng thái kết nối SQL Server, hoặc mở [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) để xem tài liệu API trên Swagger.

Mở terminal thứ hai tại thư mục `frontend`:

```powershell
.\run_frontend.ps1
```

Hoặc chạy trực tiếp bằng `pnpm dev` (hoặc `npm run dev`). Mở trình duyệt tại [http://127.0.0.1:5173](http://127.0.0.1:5173) để vào trang web.

Hai file `.ps1` tự kiểm tra xem server đã mở chưa để tránh chạy trùng. Nếu cổng `8000` hoặc `5173` đang bị tiến trình khác chiếm, script sẽ báo rõ để bạn tắt trước. Mỗi lần sửa code backend, nhấn Ctrl+C rồi chạy lại terminal backend để nạp thay đổi mới.

Để build bản phát hành ra thư mục `dist` và xem thử ở cổng `4173`:

```powershell
.\run_frontend.ps1 -Build
.\run_frontend.ps1 -Preview
```

### 6. Tạo tài khoản quản trị (Admin)

Hệ thống không tạo mật khẩu admin mặc định trong mã nguồn. Sau khi chạy web:

1. Đăng ký một tài khoản mới trên giao diện `/dang-ky` (hoặc qua `POST /api/auth/register`).
2. Chạy lệnh sau trong thư mục `backend` để cấp quyền quản trị cho email vừa đăng ký:

```powershell
.\venv\Scripts\python.exe manage_admin.py email@example.com
```

3. Đăng nhập lại trên web rồi truy cập `/quan-tri`.

## Xử lý nhanh một số lỗi thường gặp khi setup

- Lỗi `Data source name not found` hoặc không tìm thấy driver: cài Microsoft ODBC Driver 17 for SQL Server, hoặc kiểm tra tên driver trong `SQL_DRIVER` ở `backend/.env`.
- Lỗi không kết nối được SQL Server: mở SQL Server Configuration Manager kiểm tra dịch vụ SQL Server đã chạy chưa, đồng thời đối chiếu lại `SQL_SERVER` với tên instance thực tế trong SSMS.
- Lỗi cổng `8000` hoặc `5173` đang bận: đóng terminal cũ đang chạy server hoặc tắt ứng dụng chiếm cổng trước khi khởi động lại.
- Mở web nhưng không thấy dữ liệu sản phẩm: database mới khởi tạo bằng `init_db.py` chỉ có cấu trúc 14 bảng trống. Đăng nhập quyền admin vào `/quan-tri` để nhập sản phẩm bằng file mẫu Excel, hoặc nạp file `.sql` dữ liệu mẫu đã xuất từ `export_ssms.py`.

## Cấu trúc thư mục

```text
PCMaker/
├── README.md                     Hướng dẫn cài đặt, cấu hình và chạy dự án
├── backend/
│   ├── app/                      API FastAPI, model dữ liệu, kết nối SQL và logic nghiệp vụ
│   ├── crawlers/                 Bộ cập nhật giá linh kiện tham khảo từ các shop
│   ├── database/sqlserver/       File tạo 14 bảng (schema_14.sql)
│   ├── media/                    Ảnh sản phẩm, ảnh bộ PC build sẵn và ảnh bảo hành
│   ├── tests/                    Các file kiểm thử của backend
│   ├── .env.example              Mẫu biến môi trường (sao chép sang .env khi cài đặt)
│   ├── init_db.py                Tạo DB và 14 bảng trên SQL Server
│   ├── verify_sqlserver.py       Kiểm tra bảng, khóa ngoại và ràng buộc
│   ├── export_ssms.py            Xuất cấu trúc và dữ liệu ra file .sql chạy trong SSMS
│   ├── manage_admin.py           Cấp quyền admin cho tài khoản đã đăng ký
│   ├── main.py                   Điểm khởi chạy ứng dụng FastAPI
│   └── run_backend.ps1           Script chạy nhanh backend
└── frontend/
    ├── src/                      Các trang giao diện, component, CSS và module gọi API
    ├── public/                   Favicon, robots.txt và trang ghi nguồn ảnh tham khảo
    ├── scripts/                  Script kiểm tra lại quy trình chạy frontend
    ├── .env.example              Mẫu biến môi trường khi deploy tách domain
    ├── package.json              Danh sách thư viện và lệnh chạy
    ├── pnpm-lock.yaml            File khóa phiên bản thư viện
    └── run_frontend.ps1          Script chạy dev, build và preview
```

Các thư mục `backend/venv`, `backend/.env` và `frontend/node_modules` được loại trừ trong `.gitignore` và tự tạo trên máy cục bộ theo các bước ở trên.

## Cấu hình proxy và triển khai

Ở chế độ dev và preview, Vite tự chuyển tiếp các đường dẫn `/api` và `/media` sang backend tại `http://127.0.0.1:8000`, còn `/backend-health` gọi về `/` để kiểm tra SQL Server. Có thể đổi địa chỉ backend tạm thời bằng biến môi trường `PCMAKER_API_TARGET`.

Khi đưa thư mục `dist` lên máy chủ, cần cấu hình reverse proxy cho `/api`, `/media`, `/backend-health` và trỏ các đường dẫn React Router về `index.html`, hoặc khai báo `VITE_API_BASE_URL` theo mẫu `frontend/.env.example` trước khi build. Phía backend cần bổ sung domain frontend vào biến `CORS_ORIGINS` (mặc định mở cho `http://localhost:5173` và `http://127.0.0.1:5173`).

## Các trang trong hệ thống

| Đường dẫn | Chức năng chính |
| --- | --- |
| `/` | Trang chủ hiển thị banner, danh mục linh kiện, bộ PC build sẵn và sản phẩm nổi bật |
| `/linh-kien`, `/san-pham/:slug` | Danh sách linh kiện, tìm kiếm, lọc thông số, so sánh sản phẩm, xem tồn kho, đánh giá và thêm vào giỏ |
| `/pc-build-san`, `/pc-build-san/:slug` | Xem chi tiết từng bộ PC build sẵn, mua nguyên bộ hoặc chuyển sang trang build PC để tùy chỉnh |
| `/build-pc` | Chọn linh kiện thủ công, hỏi AI gợi ý cấu hình, kiểm tra tương thích, tính tổng tiền và tải file TXT |
| `/dang-nhap`, `/dang-ky` | Đăng nhập, đăng ký và quay lại trang đang xem trước đó |
| `/quen-mat-khau`, `/dat-lai-mat-khau` | Gửi mã OTP 6 số qua Gmail SMTP để đặt lại mật khẩu |
| `/gio-hang`, `/dat-hang` | Cập nhật giỏ hàng, nhập địa chỉ nhận hàng và chọn thanh toán COD hoặc chuyển khoản VietQR |
| `/tai-khoan` | Cập nhật hồ sơ, địa chỉ mặc định và đổi mật khẩu |
| `/don-hang`, `/don-hang/:id` | Tra cứu đơn hàng và theo dõi tiến trình giao hàng |
| `/thanh-toan`, `/bao-hanh` | Xem lịch sử thanh toán, thẻ bảo hành điện tử và gửi yêu cầu bảo hành |
| `/cau-hinh-da-luu`, `/lich-su-ai` | Mở lại cấu hình PC đã lưu và xem lại lịch sử tư vấn AI |
| `/quan-tri` | Quản lý sản phẩm, danh mục, PC build sẵn, đơn hàng, điều phối giao hàng, kho, nhập Excel, doanh thu, bảo hành và nhật ký giá |
| `/giao-hang` | Giao diện cho shipper xem đơn được phân công, tiền COD cần thu và cập nhật trạng thái giao |

Token JWT được lưu trong `sessionStorage` (hết phiên khi đóng tab). Cấu hình PC đang chọn dở và chế độ sáng/tối lưu trong `localStorage`. Khi tải trang, frontend gọi `/api/users/profile` để xác thực phiên và tự chuyển về màn hình đăng nhập nếu nhận mã 401. Mọi API quản trị đều được kiểm tra quyền lại ở phía backend.

## Các nghiệp vụ chính

### Phân quyền người dùng

Hệ thống có 4 vai trò kiểm tra độc lập ở backend:

- Quản trị viên (`admin`): quản lý toàn bộ sản phẩm, danh mục, kho, đơn hàng, điều phối, đối soát thanh toán, hoàn tiền, bảo hành, tài khoản và báo cáo doanh thu.
- Nhân viên (`employee`): xử lý đơn hàng tại `/quan-tri/don-hang`, điều phối shipper tại `/quan-tri/dieu-phoi` và lập phiếu kho tại `/quan-tri/kho`; không được xác nhận hoàn tiền, quản lý tài khoản hoặc xem doanh thu.
- Nhân viên giao hàng (`shipper`): chỉ xem và cập nhật trạng thái các đơn được phân công tại `/giao-hang`.
- Khách hàng (`customer`): mua sắm, dựng PC, theo dõi đơn, gửi bảo hành và tự hủy đơn khi đơn chưa thanh toán ở trạng thái chờ xử lý hoặc đang chuẩn bị.

### Nhập sản phẩm và kho bằng Excel

Admin vào `/quan-tri`, chọn Sản phẩm rồi chọn Nhập từ Excel để thêm nhiều linh kiện cùng lúc. Tải file mẫu `.xlsx`, điền dữ liệu vào sheet `San pham`, tải lên xem trước rồi mới xác nhận lưu. Mỗi file giới hạn tối đa 500 dòng và dung lượng tối đa 5 MB.

Các cột bắt buộc gồm `ma_hang`, `ten_san_pham`, `danh_muc`, `thuong_hieu` và `gia_ban` (số nguyên VND; bỏ trống tồn kho sẽ mặc định là 0). Cột ảnh là `anh_1`, `anh_2`. Thông số kỹ thuật có thể điền dạng JSON hoặc nhập ở sheet `Thong so`, và không nhập công thức Excel trong ô dữ liệu.

Mã hàng đã tồn tại trong cơ sở dữ liệu sẽ được bỏ qua để tránh ghi đè. Nếu có dòng lỗi (trùng mã, sai danh mục, sai kiểu dữ liệu), backend trả về chi tiết từng dòng và chưa lưu vào DB. Sản phẩm nhập mới có tồn kho lớn hơn 0 sẽ tự sinh phiếu điều chỉnh kho ban đầu. Ba endpoint xử lý luồng này là `GET /api/products/admin/import-template.xlsx`, `POST /api/products/admin/import-preview` và `POST /api/products/admin/import-excel` (kèm mã `digest` từ bước xem trước).

Với nghiệp vụ nhập xuất kho tại `/quan-tri/kho`, có thể xuất file Excel tồn kho hiện tại kèm sheet `Mau nhap` (`ma_hang`, `so_luong`, `gia_nhap`), tải lên xem trước tối đa 250 dòng rồi xác nhận ghi trong một giao dịch duy nhất (một dòng lỗi sẽ hoàn tác cả phiếu). Client gửi kèm `request_key` (UUID) để tránh ghi lặp khi bấm gửi nhiều lần.

### AI tư vấn build PC và kiểm tra tương thích

Khi người dùng gửi yêu cầu qua `/api/ai/suggest`, backend lọc trước tối đa 24 bộ cấu hình hợp lệ từ các linh kiện đang có sẵn trong SQL Server (trong giới hạn 5.000 bước duyệt), sau đó gửi danh sách ứng viên cho Gemini chọn `candidate_id` phù hợp và giải thích. Cách làm này tránh việc AI gợi ý linh kiện không có trong cửa hàng, nhưng có thể chưa phải phương án tối ưu tuyệt đối trên toàn bộ kho hàng. Nếu người dùng khai báo linh kiện đã có sẵn (`existing_parts`), ngân sách chỉ tính cho phần cần mua thêm.

Thứ tự model dự phòng cấu hình qua biến `GEMINI_MODELS` trong `backend/.env`. Nếu phản hồi từ Gemini sai cấu trúc JSON hoặc vi phạm ràng buộc giá/tồn kho, backend gửi lỗi yêu cầu chọn lại tối đa 3 lần trước khi trả mã 502. Với các lỗi tạm thời (408, 500, 502, 503, 504), backend thử lại tối đa 2 lần rồi chuyển sang model kế tiếp. Thời gian chờ phía backend giới hạn 180 giây, frontend giới hạn 200 giây kèm nút "Dừng chờ kết quả".

Bộ kiểm tra tương thích yêu cầu mỗi cấu hình chỉ dùng một chuẩn RAM DDR (trộn DDR4 và DDR5 bị chặn bằng mã `RAM_TYPE_MIXED`). Hệ thống đối chiếu socket CPU với mainboard, chuẩn và bus RAM, kích thước case, công suất nguồn, tản nhiệt và các trường dữ liệu đã nhập như `supported_cpu_skus`, `supported_storage_interfaces`. Những mục chưa đủ dữ liệu kiểm chứng (chẳng hạn phiên bản BIOS) được liệt kê trong `compatibility.unchecked_checks` để người mua tự kiểm tra.

### Database 14 bảng, PC build sẵn và cập nhật giá

Cơ sở dữ liệu SQL Server `QuanLyLinhKienMayTinh` gồm 14 bảng đặt tên tiếng Việt không dấu, ánh xạ sang tên trường API tiếng Anh trong `backend/app/database/vietnamese.py`.

| STT | Bảng trong `schema_14.sql` | Vai trò |
| --- | --- | --- |
| 1 | `dbo.NguoiDung` | Tài khoản khách hàng, nhân viên, shipper, admin và địa chỉ mặc định |
| 2 | `dbo.DanhMuc` | 8 nhóm linh kiện và mẫu thông số kỹ thuật (`mau_thong_so` JSON) |
| 3 | `dbo.SanPham` | Linh kiện, giá bán, tồn kho, ảnh (`hinh_anh`), nguồn giá và lịch sử giá |
| 4 | `dbo.ThongSoSanPham` | Các cặp khóa và giá trị thông số phục vụ lọc và kiểm tra tương thích |
| 5 | `dbo.DanhGia` | Đánh giá 1 đến 5 sao và nhận xét của khách hàng theo sản phẩm |
| 6 | `dbo.GioHang` | Giỏ hàng gồm linh kiện lẻ và bộ PC dựng sẵn (JSON) |
| 7 | `dbo.DonHang` | Đơn hàng, địa chỉ giao, trạng thái giao, thanh toán, mã giao dịch và hoàn tiền |
| 8 | `dbo.ChiTietDonHang` | Các dòng linh kiện trong đơn và thông tin nhóm bộ PC |
| 9 | `dbo.CauHinhMayTinh` | Cấu hình PC khách tự lưu và bộ PC build sẵn của cửa hàng |
| 10 | `dbo.PhieuKho` | Chứng từ nhập kho, xuất kho, xuất bán, xuất đổi bảo hành và hoàn kho |
| 11 | `dbo.BaoHanh` | Thẻ bảo hành cấp cho từng chiếc linh kiện đã giao |
| 12 | `dbo.YeuCauBaoHanh` | Yêu cầu bảo hành, kết quả xử lý, ảnh lỗi và lịch sử xử lý |
| 13 | `dbo.HoiThoaiTuVan` | Lịch sử hội thoại tư vấn cấu hình PC với AI |
| 14 | `dbo.LanThuThapGia` | Nhật ký các đợt cập nhật giá tham khảo từ các shop |

Các script hỗ trợ DB trong `backend/`:

| Script trong `backend/` | Công dụng |
| --- | --- |
| `init_db.py` | Tạo database (nếu chưa có) và chạy `schema_14.sql` trên DB trống |
| `verify_sqlserver.py` | Kiểm tra đủ 14 bảng, khóa ngoại và ràng buộc |
| `export_ssms.py` | Xuất toàn bộ DB (hoặc thêm `--catalog-only` để chỉ xuất danh mục và sản phẩm) ra file `.sql` chạy trong SSMS |
| `sql_data.py` | Hàm phụ trợ xuất và khôi phục dữ liệu dùng cho script và test |
| `manage_admin.py` | Cấp quyền admin cho email đã đăng ký |

Giá và tồn kho của các bộ PC build sẵn được tính trực tiếp từ từng linh kiện thành phần. Trạng thái ẩn bộ PC của admin lưu tạm tại `backend/.prebuilt-visibility.json`. Tám bộ PC build sẵn có ảnh minh họa ở `backend/media/prebuilts` (nguồn và prompt ghi tại `backend/database/prebuilt_illustrations.json`). Khi đổi linh kiện trong bộ PC, web tự bỏ ảnh minh họa cũ và dùng lại ảnh vỏ case.

Bộ cập nhật giá đọc dữ liệu JSON/JSON-LD từ các đường dẫn cửa hàng trong `backend/crawlers/price_sources.json` (MemoryZone, HACOM, GEARVN...), chỉ lấy giá khi khớp model/SKU và bỏ qua giá trả góp, giá gạch ngang hoặc giá "liên hệ". Admin có thể chạy thủ công trong mục Nhật ký giá hoặc bật lịch chạy nền mỗi 6 giờ qua `backend/.env` (`PRICE_CRAWLER_ENABLED=yes`, `PRICE_CRAWLER_INTERVAL_HOURS=6`, `PRICE_CRAWLER_TIMEOUT=15`, `PRICE_CRAWLER_MAX_CHANGE_PERCENT=50`). Hệ thống dùng `sp_getapplock` để tránh chạy trùng hai phiên cùng lúc. Nếu giá mới lệch quá 50%, crawler chỉ ghi log chờ admin duyệt và giữ nguyên giá hiện tại. Crawler không thay đổi tồn kho.

### Đặt hàng, giao hàng, thanh toán VietQR và quên mật khẩu

Khi tạo đơn hàng, backend đọc giá và tồn kho trực tiếp từ SQL Server rồi trừ tồn, tạo đơn, tạo chi tiết đơn và lập phiếu xuất bán (`PhieuKho`) trong cùng một giao dịch. Nếu hủy đơn hoặc trả hàng, tồn kho được hoàn lại đúng một lần (`da_hoan_kho = 1`). Địa chỉ giao hàng được chụp cố định theo đơn tại thời điểm đặt. Số điện thoại yêu cầu đúng 10 chữ số và bắt đầu bằng số 0.

Admin hoặc nhân viên duyệt đơn tại `/quan-tri/don-hang` và gán shipper tại `/quan-tri/dieu-phoi` (`PUT /api/orders/{id}/assign-shipper`; mã shipper lưu trên cột `nha_cung_cap` của phiếu xuất bán trong `PhieuKho`). Shipper vào `/giao-hang` chỉ thấy các đơn được phân công và cập nhật lần lượt trạng thái `pending`, `picking`, `shipping`, rồi `delivered` hoặc `returned` (`PUT /api/orders/{id}/shipping-status`). Báo cáo doanh thu ở `/quan-tri/doanh-thu` tổng hợp từ các đơn đã giao và đã thanh toán trong `DonHang` (tách riêng các đơn đã hoàn tiền), hỗ trợ lọc theo 12 tháng trong năm và xuất file `PCMaker_DoanhThu_<nam>.xlsx`.

Thanh toán hỗ trợ COD và chuyển khoản qua [VietQR QuickLink](https://www.vietqr.io/qr-dong) (không cần API key), tự điền số tiền kèm nội dung `PCMK <ID đơn>`. Để bật chuyển khoản, điền 4 biến trong `backend/.env` rồi khởi động lại backend: `PAYMENT_BANK_BIN` (mã BIN đúng 6 chữ số, tra tại [api.vietqr.io/v2/banks](https://api.vietqr.io/v2/banks)), `PAYMENT_BANK_NAME`, `PAYMENT_ACCOUNT_NUMBER` (6 đến 19 chữ số, giữ số 0 đầu) và `PAYMENT_ACCOUNT_NAME` (5 đến 50 ký tự, backend tự bỏ dấu và viết hoa). Mỗi đơn có mã phiếu thu nội bộ `PCMK-PT-<ID đơn 6 chữ số>`. Hiện chưa tích hợp webhook ngân hàng tự động nên admin xác nhận nhận tiền thủ công tại `/quan-tri/thanh-toan` sau khi đối soát, còn đơn COD chỉ xác nhận thu tiền sau khi shipper báo giao thành công.

Luồng quên mật khẩu gửi OTP 6 số qua Gmail SMTP với 3 API: `POST /api/auth/forgot-password`, `POST /api/auth/verify-reset-otp` và `POST /api/auth/reset-password`. Mã OTP có hiệu lực 60 giây, cho phép nhập sai tối đa 2 lần, giới hạn gửi lại mỗi 60 giây theo email (hoặc 10 giây theo IP, trả mã 429) và được lưu dạng băm SHA-256 trong RAM của backend (khởi động lại backend sẽ hủy các mã cũ). Khi đổi mật khẩu thành công, mật khẩu mới được băm bằng bcrypt và toàn bộ token đăng nhập trước đó bị thu hồi.

### Ảnh sản phẩm và bảo hành

Ảnh sản phẩm do admin tải lên (JPG, PNG, WebP, tối đa 5 MB) được kiểm tra bằng Pillow, chuyển sang WebP và lưu tại `backend/media/products` (phục vụ qua `/media/products`). Nguồn ảnh sản phẩm ghi ở `backend/media/product-images.json`, còn ảnh minh họa giao diện ghi ở [image-credits.html](frontend/public/image-credits.html).

Mỗi chiếc linh kiện trong đơn hàng có mã bảo hành nội bộ cố định dạng `PCMK-LK-<ID dòng đơn>-<số thứ tự>`, còn bộ PC build sẵn có mã nhóm `PCMK-PC-<ID đơn>-<thứ tự bộ>` (admin cũng có thể nhập serial nhà sản xuất khi cấp thẻ). Khách theo dõi thẻ và gửi yêu cầu tại `/bao-hanh` (kèm tối đa 4 ảnh lỗi, mỗi ảnh tối đa 5 MB, lưu riêng tại `backend/media/warranties` và chỉ truy cập qua API có xác thực chủ đơn hoặc admin). Admin xử lý tại `/quan-tri/bao-hanh` theo các bước: Chờ tiếp nhận, Đang xử lý, rồi Hoàn tất (sửa chữa hoặc đổi mới) hoặc Từ chối.

Thời hạn bảo hành nhập theo tháng cho từng sản phẩm từ 1 đến 120 tháng (mức mặc định theo nhóm của đồ án là 36 tháng cho CPU, mainboard, RAM, GPU, SSD, nguồn và 12 tháng cho case, tản nhiệt). Khi đổi mới linh kiện, mã nội bộ gắn thêm hậu tố `-R1`, `-R2` và tự lập phiếu xuất kho trừ 1 đơn vị tồn với tham chiếu `warranty:<ma_yeu_cau>` trong cùng giao dịch SQL. Nếu khôi phục dữ liệu danh mục cũ còn thiếu thời hạn bảo hành, có thể chạy lệnh sau trong thư mục `backend` để điền mức mặc định cho các sản phẩm chưa khai báo:

```powershell
@'
from app.database.connection import db
from app.services.warranty_policy import fill_missing_terms
with db.session() as session:
    changed = fill_missing_terms(session)
print(f"Da bo sung {changed} thoi han")
'@ | .\venv\Scripts\python.exe -
```

## Chạy kiểm thử

Chạy từng file kiểm thử backend bằng tiến trình riêng (các file kiểm thử SQL tự tạo một DB tạm rồi xóa sau khi xong):

```powershell
cd backend
.\venv\Scripts\python.exe tests\test_helpers.py
.\venv\Scripts\python.exe tests\test_schema14.py
.\venv\Scripts\python.exe tests\test_product_excel.py
.\venv\Scripts\python.exe tests\test_price_reader.py
.\venv\Scripts\python.exe tests\test_ai_recovery.py
.\venv\Scripts\python.exe -m pip check
```

Khi đã bật cả backend và frontend, có thể chạy thêm hai script kiểm tra trường hợp mở trùng server:

```powershell
cd backend
.\tests\test_run_backend.ps1
cd ..\frontend
.\scripts\test_run_frontend.ps1
```
