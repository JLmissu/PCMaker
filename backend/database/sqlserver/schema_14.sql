SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET ARITHABORT ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET NUMERIC_ROUNDABORT OFF;
SET XACT_ABORT ON;

-- 1. Tai khoan. OTP duoc quan ly trong bo nho backend.
CREATE TABLE dbo.NguoiDung(
 ma BIGINT IDENTITY NOT NULL,
 ho_ten NVARCHAR(200) NOT NULL,
 thu_dien_tu NVARCHAR(254) NOT NULL,
 mat_khau_bam VARCHAR(255) NOT NULL,
 so_dien_thoai NVARCHAR(30) NULL,
 vai_tro VARCHAR(20) NOT NULL CONSTRAINT MacDinh_VaiTro DEFAULT 'khach_hang',
 dang_hoat_dong BIT NOT NULL CONSTRAINT MacDinh_NguoiDungHoatDong DEFAULT 1,
 phien_dang_nhap INT NOT NULL CONSTRAINT MacDinh_PhienDangNhap DEFAULT 0,
 dia_chi_mac_dinh NVARCHAR(MAX) NULL,
 ngay_tao DATETIME2(3) NOT NULL CONSTRAINT MacDinh_NguoiDungNgayTao DEFAULT SYSUTCDATETIME(),
 ngay_cap_nhat DATETIME2(3) NOT NULL CONSTRAINT MacDinh_NguoiDungNgayCapNhat DEFAULT SYSUTCDATETIME(),
 CONSTRAINT KiemTra_VaiTro CHECK(vai_tro IN ('khach_hang','quan_tri','nhan_vien','nguoi_giao_hang')),
 CONSTRAINT KiemTra_DiaChiMacDinh CHECK(dia_chi_mac_dinh IS NULL OR ISJSON(dia_chi_mac_dinh)=1)
);

-- 2. Danh muc luon hoat dong; sap xep va quy tac chon nhieu nam trong backend.
CREATE TABLE dbo.DanhMuc(
 ma BIGINT IDENTITY NOT NULL,
 ten NVARCHAR(200) NOT NULL,
 duong_dan_rut_gon NVARCHAR(150) NOT NULL,
 bieu_tuong NVARCHAR(500) NULL,
 mo_ta NVARCHAR(MAX) NULL,
 loai NVARCHAR(50) NULL,
 dang_hoat_dong BIT NOT NULL CONSTRAINT MacDinh_DanhMucHoatDong DEFAULT 1,
 bat_buoc_trong_cau_hinh BIT NOT NULL CONSTRAINT MacDinh_DanhMucBatBuoc DEFAULT 0,
 mau_thong_so NVARCHAR(MAX) NOT NULL CONSTRAINT MacDinh_MauThongSo DEFAULT N'[]',
 CONSTRAINT KiemTra_DanhMucLuonHoatDong CHECK(dang_hoat_dong=1),
 CONSTRAINT KiemTra_MauThongSo CHECK(ISJSON(mau_thong_so)=1 AND LEFT(LTRIM(mau_thong_so),1)=N'[')
);

-- 3. San pham; lich su gia duoc luu trong mang JSON.
CREATE TABLE dbo.SanPham(
 ma BIGINT IDENTITY NOT NULL,
 ma_danh_muc BIGINT NOT NULL,
 ten NVARCHAR(300) NOT NULL,
 duong_dan_san_pham NVARCHAR(250) NOT NULL,
 ma_hang NVARCHAR(100) NOT NULL,
 thuong_hieu NVARCHAR(100) NOT NULL,
 gia_ban DECIMAL(19,2) NOT NULL,
 so_luong_ton INT NOT NULL CONSTRAINT MacDinh_SanPhamTon DEFAULT 0,
 dang_hoat_dong BIT NOT NULL CONSTRAINT MacDinh_SanPhamHoatDong DEFAULT 1,
 con_hang AS CONVERT(BIT,CASE WHEN so_luong_ton>0 AND dang_hoat_dong=1 THEN 1 ELSE 0 END),
 mo_ta NVARCHAR(MAX) NULL,
 hinh_anh NVARCHAR(MAX) NOT NULL CONSTRAINT MacDinh_AnhSanPham DEFAULT N'[]',
 nguon_gia NVARCHAR(MAX) NOT NULL CONSTRAINT MacDinh_NguonGia DEFAULT N'[]',
 lich_su_gia NVARCHAR(MAX) NOT NULL CONSTRAINT MacDinh_LichSuGia DEFAULT N'[]',
 ngay_tao DATETIME2(3) NOT NULL CONSTRAINT MacDinh_SanPhamNgayTao DEFAULT SYSUTCDATETIME(),
 ngay_cap_nhat DATETIME2(3) NOT NULL CONSTRAINT MacDinh_SanPhamNgayCapNhat DEFAULT SYSUTCDATETIME(),
 CONSTRAINT KiemTra_GiaSanPham CHECK(gia_ban>=0),
 CONSTRAINT KiemTra_TonSanPham CHECK(so_luong_ton>=0),
 CONSTRAINT KiemTra_AnhSanPham CHECK(ISJSON(hinh_anh)=1 AND LEFT(LTRIM(hinh_anh),1)=N'['),
 CONSTRAINT KiemTra_NguonGia CHECK(ISJSON(nguon_gia)=1 AND LEFT(LTRIM(nguon_gia),1)=N'['),
 CONSTRAINT KiemTra_LichSuGia CHECK(ISJSON(lich_su_gia)=1 AND LEFT(LTRIM(lich_su_gia),1)=N'[')
);

-- 4. Thong so van duoc tach de loc va kiem tra tuong thich.
CREATE TABLE dbo.ThongSoSanPham(
 ma_san_pham BIGINT NOT NULL,
 ten_thong_so NVARCHAR(100) NOT NULL,
 gia_tri_thong_so NVARCHAR(MAX) NOT NULL,
 CONSTRAINT KiemTra_GiaTriThongSo CHECK(ISJSON(gia_tri_thong_so)=1)
);

-- 5. Danh gia giu rieng de rang buoc moi nguoi dung chi danh gia mot lan/san pham.
CREATE TABLE dbo.DanhGia(
 ma BIGINT IDENTITY NOT NULL,
 ma_nguoi_dung BIGINT NOT NULL,
 ma_san_pham BIGINT NOT NULL,
 so_sao INT NOT NULL,
 noi_dung_danh_gia NVARCHAR(MAX) NULL,
 ngay_tao DATETIME2(3) NOT NULL CONSTRAINT MacDinh_DanhGiaNgayTao DEFAULT SYSUTCDATETIME(),
 CONSTRAINT KiemTra_SoSao CHECK(so_sao BETWEEN 1 AND 5)
);

-- 6. Gio hang; cac dong hang va nhom PC nam trong JSON.
CREATE TABLE dbo.GioHang(
 ma BIGINT IDENTITY NOT NULL,
 ma_nguoi_dung BIGINT NOT NULL,
 ngay_cap_nhat DATETIME2(3) NOT NULL CONSTRAINT MacDinh_GioHangNgayCapNhat DEFAULT SYSUTCDATETIME(),
 danh_sach_san_pham NVARCHAR(MAX) NOT NULL CONSTRAINT MacDinh_DanhSachSanPhamGioHang DEFAULT N'[]',
 danh_sach_bo_pc NVARCHAR(MAX) NOT NULL CONSTRAINT MacDinh_DanhSachBoPCGioHang DEFAULT N'[]',
 CONSTRAINT KiemTra_DanhSachSanPhamGioHang CHECK(ISJSON(danh_sach_san_pham)=1 AND LEFT(LTRIM(danh_sach_san_pham),1)=N'['),
 CONSTRAINT KiemTra_DanhSachBoPCGioHang CHECK(ISJSON(danh_sach_bo_pc)=1 AND LEFT(LTRIM(danh_sach_bo_pc),1)=N'[')
);

-- 7. Don hang luu ket qua giao dich va thong tin nhan hang tai thoi diem dat.
CREATE TABLE dbo.DonHang(
 ma BIGINT IDENTITY NOT NULL,
 so_don_hang VARCHAR(60) NOT NULL,
 ma_nguoi_dung BIGINT NULL,
 tien_hang DECIMAL(19,2) NOT NULL,
 phi_van_chuyen DECIMAL(19,2) NOT NULL,
 tong_thanh_toan DECIMAL(19,2) NOT NULL,
 phuong_thuc_thanh_toan VARCHAR(30) NOT NULL,
 trang_thai_thanh_toan VARCHAR(20) NOT NULL CONSTRAINT MacDinh_TrangThaiThanhToan DEFAULT 'cho_xu_ly',
 ma_giao_dich VARCHAR(150) NULL,
 ngay_thanh_toan DATETIME2(3) NULL,
 trang_thai_giao_hang VARCHAR(20) NOT NULL CONSTRAINT MacDinh_TrangThaiGiaoHang DEFAULT 'cho_xu_ly',
 ten_nguoi_nhan NVARCHAR(200) NULL,
 dien_thoai_nguoi_nhan NVARCHAR(30) NULL,
 dia_chi_nguoi_nhan NVARCHAR(500) NULL,
 ngay_tao DATETIME2(3) NOT NULL CONSTRAINT MacDinh_DonHangNgayTao DEFAULT SYSUTCDATETIME(),
 ngay_cap_nhat DATETIME2(3) NOT NULL CONSTRAINT MacDinh_DonHangNgayCapNhat DEFAULT SYSUTCDATETIME(),
 CONSTRAINT KiemTra_TongDonHang CHECK(tong_thanh_toan=tien_hang+phi_van_chuyen),
 CONSTRAINT KiemTra_CachThanhToan CHECK(phuong_thuc_thanh_toan IN ('thanh_toan_khi_nhan_hang','chuyen_khoan','chuyen_khoan_vietqr','thanh_toan_vnpay','vi_momo')),
 CONSTRAINT KiemTra_TrangThaiThanhToan CHECK(trang_thai_thanh_toan IN ('cho_xu_ly','hoan_thanh','da_huy','da_hoan_tien')),
 CONSTRAINT KiemTra_TrangThaiGiaoHang CHECK(trang_thai_giao_hang IN ('cho_xu_ly','dang_chuan_bi','dang_giao','da_giao','da_tra_hang','da_huy')),
 CONSTRAINT KiemTra_DiaChiNhanHang CHECK(
  (ten_nguoi_nhan IS NULL AND dien_thoai_nguoi_nhan IS NULL AND dia_chi_nguoi_nhan IS NULL)
  OR (ten_nguoi_nhan IS NOT NULL AND dien_thoai_nguoi_nhan IS NOT NULL AND dia_chi_nguoi_nhan IS NOT NULL))
);
-- 8. Dong don hang giu snapshot san pham va thong tin nhom PC neu co.
CREATE TABLE dbo.ChiTietDonHang(
 ma BIGINT IDENTITY NOT NULL,
 ma_don_hang BIGINT NOT NULL,
 ma_san_pham BIGINT NOT NULL,
 ten_san_pham NVARCHAR(300) NOT NULL,
 ma_hang NVARCHAR(100) NOT NULL,
 gia DECIMAL(19,2) NOT NULL,
 so_luong INT NOT NULL,
 ma_nhom_pc VARCHAR(100) NULL,
 ten_nhom_pc NVARCHAR(200) NULL,
 so_luong_bo INT NULL,
 CONSTRAINT KiemTra_GiaChiTietDonHang CHECK(gia>=0),
 CONSTRAINT KiemTra_SoLuongChiTietDonHang CHECK(so_luong>0),
 CONSTRAINT KiemTra_NhomPCChiTietDonHang CHECK(
  (ma_nhom_pc IS NULL AND ten_nhom_pc IS NULL AND so_luong_bo IS NULL)
  OR (ma_nhom_pc IS NOT NULL AND ten_nhom_pc IS NOT NULL AND so_luong_bo IS NOT NULL AND so_luong_bo>0))
);

-- 9. Cau hinh may tinh gom ca cau hinh nguoi dung va mau build san.
CREATE TABLE dbo.CauHinhMayTinh(
 ma BIGINT IDENTITY NOT NULL,
 loai_cau_hinh VARCHAR(20) NOT NULL CONSTRAINT MacDinh_LoaiCauHinh DEFAULT 'tu_dung',
 ma_nguoi_dung BIGINT NULL,
 ten_cau_hinh NVARCHAR(200) NOT NULL,
 tong_gia_tri DECIMAL(19,2) NOT NULL CONSTRAINT MacDinh_TongGiaTri DEFAULT 0,
 trang_thai_tuong_thich VARCHAR(30) NULL,
 danh_sach_linh_kien NVARCHAR(MAX) NOT NULL CONSTRAINT MacDinh_LinhKienCauHinh DEFAULT N'[]',
 danh_sach_loi NVARCHAR(MAX) NOT NULL CONSTRAINT MacDinh_LoiCauHinh DEFAULT N'[]',
 duong_dan_rut_gon NVARCHAR(150) NULL,
 nhan_cau_hinh NVARCHAR(100) NULL,
 mo_ta NVARCHAR(2000) NULL,
 mau_minh_hoa VARCHAR(20) NULL,
 anh_minh_hoa NVARCHAR(2048) NULL,
 ngay_tao DATETIME2(3) NOT NULL CONSTRAINT MacDinh_CauHinhNgayTao DEFAULT SYSUTCDATETIME(),
 ngay_cap_nhat DATETIME2(3) NOT NULL CONSTRAINT MacDinh_CauHinhNgayCapNhat DEFAULT SYSUTCDATETIME(),
 CONSTRAINT KiemTra_LoaiCauHinh CHECK(loai_cau_hinh IN ('tu_dung','build_san')),
 CONSTRAINT KiemTra_TongGiaTriCauHinh CHECK(tong_gia_tri>=0),
 CONSTRAINT KiemTra_TrangThaiTuongThich CHECK(trang_thai_tuong_thich IS NULL OR trang_thai_tuong_thich IN ('tuong_thich','canh_bao','khong_tuong_thich','chua_day_du')),
 CONSTRAINT KiemTra_LinhKienCauHinh CHECK(ISJSON(danh_sach_linh_kien)=1 AND LEFT(LTRIM(danh_sach_linh_kien),1)=N'['),
 CONSTRAINT KiemTra_LoiCauHinh CHECK(ISJSON(danh_sach_loi)=1 AND LEFT(LTRIM(danh_sach_loi),1)=N'['),
 CONSTRAINT KiemTra_MauMinhHoa CHECK(mau_minh_hoa IS NULL OR mau_minh_hoa IN ('tim','xanh_la','xanh_duong','cam')),
 CONSTRAINT KiemTra_SlugMauBuild CHECK(loai_cau_hinh<>'build_san' OR duong_dan_rut_gon IS NOT NULL)
);

-- 10. Phieu kho; cac bien dong san pham nam trong JSON.
CREATE TABLE dbo.PhieuKho(
 ma BIGINT IDENTITY NOT NULL,
 so_phieu VARCHAR(80) NOT NULL,
 loai_bien_dong VARCHAR(30) NOT NULL,
 ma_nguoi_thuc_hien BIGINT NULL,
 ma_don_hang BIGINT NULL,
 nha_cung_cap NVARCHAR(200) NULL,
 ghi_chu NVARCHAR(1000) NULL,
 khoa_tham_chieu VARCHAR(150) NOT NULL,
 danh_sach_bien_dong NVARCHAR(MAX) NOT NULL CONSTRAINT MacDinh_BienDongKho DEFAULT N'[]',
 ngay_tao DATETIME2(3) NOT NULL CONSTRAINT MacDinh_PhieuKhoNgayTao DEFAULT SYSUTCDATETIME(),
 CONSTRAINT KiemTra_LoaiBienDong CHECK(loai_bien_dong IN ('nhap_kho','xuat_kho','ban_hang','hoan_kho','dieu_chinh')),
 CONSTRAINT KiemTra_BienDongKho CHECK(ISJSON(danh_sach_bien_dong)=1 AND LEFT(LTRIM(danh_sach_bien_dong),1)=N'[')
);

-- 11. Bao hanh.
CREATE TABLE dbo.BaoHanh(
 ma BIGINT IDENTITY NOT NULL,
 ma_chi_tiet_don_hang BIGINT NOT NULL,
 so_seri NVARCHAR(150) NOT NULL,
 ngay_bat_dau DATETIME2(3) NOT NULL,
 ngay_het_han DATETIME2(3) NOT NULL,
 trang_thai VARCHAR(20) NOT NULL CONSTRAINT MacDinh_TrangThaiBaoHanh DEFAULT 'con_hieu_luc',
 ghi_chu NVARCHAR(MAX) NULL,
 thu_tu_don_vi INT NULL,
 ma_bo_pc VARCHAR(100) NULL,
 CONSTRAINT KiemTra_TrangThaiBaoHanh CHECK(trang_thai IN ('con_hieu_luc','het_han','vo_hieu')),
 CONSTRAINT KiemTra_NgayBaoHanh CHECK(ngay_het_han>ngay_bat_dau),
 CONSTRAINT KiemTra_ThuTuDonVi CHECK(thu_tu_don_vi IS NULL OR thu_tu_don_vi>0)
);


-- 12. Yeu cau bao hanh; quy trinh xu ly va lich su giu bang rieng.
CREATE TABLE dbo.YeuCauBaoHanh(
 ma BIGINT IDENTITY NOT NULL,
 ma_bao_hanh BIGINT NOT NULL,
 mo_ta NVARCHAR(MAX) NOT NULL,
 trang_thai VARCHAR(30) NOT NULL CONSTRAINT MacDinh_TrangThaiYeuCauBaoHanh DEFAULT 'cho_xu_ly',
 ngay_tao DATETIME2(3) NOT NULL CONSTRAINT MacDinh_YeuCauBaoHanhNgayTao DEFAULT SYSUTCDATETIME(),
 ngay_giai_quyet DATETIME2(3) NULL,
 hinh_anh_loi NVARCHAR(MAX) NOT NULL CONSTRAINT MacDinh_AnhLoiBaoHanh DEFAULT N'[]',
 lich_su_xu_ly NVARCHAR(MAX) NOT NULL CONSTRAINT MacDinh_LichSuXuLyBaoHanh DEFAULT N'[]',
 ghi_chu_xu_ly NVARCHAR(2000) NULL,
 loai_giai_quyet VARCHAR(20) NULL,
 ket_qua_xu_ly NVARCHAR(2000) NULL,
 so_seri_tiep_nhan NVARCHAR(150) NULL,
 so_seri_thay_the NVARCHAR(150) NULL,
 ma_phieu_xuat_doi BIGINT NULL,
 CONSTRAINT KiemTra_TrangThaiYeuCauBaoHanh CHECK(trang_thai IN ('cho_xu_ly','dang_xu_ly','da_giai_quyet','tu_choi')),
 CONSTRAINT KiemTra_AnhLoiBaoHanh CHECK(ISJSON(hinh_anh_loi)=1 AND LEFT(LTRIM(hinh_anh_loi),1)=N'['),
 CONSTRAINT KiemTra_LichSuXuLyBaoHanh CHECK(ISJSON(lich_su_xu_ly)=1 AND LEFT(LTRIM(lich_su_xu_ly),1)=N'['),
 CONSTRAINT KiemTra_LoaiGiaiQuyet CHECK(loai_giai_quyet IS NULL OR loai_giai_quyet IN ('sua_chua','doi_moi'))
);

-- 13. Hoi thoai tu van; tin nhan duoc luu trong JSON.
CREATE TABLE dbo.HoiThoaiTuVan(
 ma BIGINT IDENTITY NOT NULL,
 ma_nguoi_dung BIGINT NULL,
 tieu_de NVARCHAR(200) NOT NULL,
 tin_nhan NVARCHAR(MAX) NOT NULL CONSTRAINT MacDinh_TinNhanTuVan DEFAULT N'[]',
 ngay_tao DATETIME2(3) NOT NULL CONSTRAINT MacDinh_HoiThoaiNgayTao DEFAULT SYSUTCDATETIME(),
 ngay_cap_nhat DATETIME2(3) NOT NULL CONSTRAINT MacDinh_HoiThoaiNgayCapNhat DEFAULT SYSUTCDATETIME(),
 CONSTRAINT KiemTra_TinNhanTuVan CHECK(ISJSON(tin_nhan)=1 AND LEFT(LTRIM(tin_nhan),1)=N'[')
);

-- 14. Lan thu thap gia; log chi tiet duoc luu trong JSON.
CREATE TABLE dbo.LanThuThapGia(
 ma BIGINT IDENTITY NOT NULL,
 thoi_gian_bat_dau DATETIME2(3) NOT NULL CONSTRAINT MacDinh_LanThuThapBatDau DEFAULT SYSUTCDATETIME(),
 thoi_gian_ket_thuc DATETIME2(3) NULL,
 trang_thai VARCHAR(20) NOT NULL CONSTRAINT MacDinh_TrangThaiThuThap DEFAULT 'dang_chay',
 so_luong_cap_nhat INT NOT NULL CONSTRAINT MacDinh_SoLuongCapNhat DEFAULT 0,
 so_luong_loi INT NOT NULL CONSTRAINT MacDinh_SoLuongLoi DEFAULT 0,
 nhat_ky NVARCHAR(MAX) NOT NULL CONSTRAINT MacDinh_NhatKyThuThap DEFAULT N'[]',
 CONSTRAINT KiemTra_TrangThaiThuThap CHECK(trang_thai IN ('dang_chay','hoan_thanh','that_bai')),
 CONSTRAINT KiemTra_SoLuongThuThap CHECK(so_luong_cap_nhat>=0 AND so_luong_loi>=0),
 CONSTRAINT KiemTra_NhatKyThuThap CHECK(ISJSON(nhat_ky)=1 AND LEFT(LTRIM(nhat_ky),1)=N'[')
);


-- Tat ca bang da duoc tao. Them khoa va rang buoc lien ket sau.
ALTER TABLE dbo.NguoiDung ADD CONSTRAINT PK_NguoiDung PRIMARY KEY(ma);
ALTER TABLE dbo.NguoiDung ADD CONSTRAINT UQ_NguoiDung_ThuDienTu UNIQUE(thu_dien_tu);
ALTER TABLE dbo.DanhMuc ADD CONSTRAINT PK_DanhMuc PRIMARY KEY(ma);
ALTER TABLE dbo.DanhMuc ADD CONSTRAINT UQ_DanhMuc_Slug UNIQUE(duong_dan_rut_gon);
ALTER TABLE dbo.SanPham ADD CONSTRAINT PK_SanPham PRIMARY KEY(ma);
ALTER TABLE dbo.SanPham ADD CONSTRAINT UQ_SanPham_Slug UNIQUE(duong_dan_san_pham);
ALTER TABLE dbo.SanPham ADD CONSTRAINT UQ_SanPham_MaHang UNIQUE(ma_hang);
ALTER TABLE dbo.SanPham ADD CONSTRAINT FK_SanPham_DanhMuc FOREIGN KEY(ma_danh_muc) REFERENCES dbo.DanhMuc(ma);
ALTER TABLE dbo.ThongSoSanPham ADD CONSTRAINT PK_ThongSoSanPham PRIMARY KEY(ma_san_pham,ten_thong_so);
ALTER TABLE dbo.ThongSoSanPham ADD CONSTRAINT FK_ThongSoSanPham_SanPham FOREIGN KEY(ma_san_pham) REFERENCES dbo.SanPham(ma) ON DELETE CASCADE;
ALTER TABLE dbo.GioHang ADD CONSTRAINT PK_GioHang PRIMARY KEY(ma);
ALTER TABLE dbo.GioHang ADD CONSTRAINT UQ_GioHang_NguoiDung UNIQUE(ma_nguoi_dung);
ALTER TABLE dbo.GioHang ADD CONSTRAINT FK_GioHang_NguoiDung FOREIGN KEY(ma_nguoi_dung) REFERENCES dbo.NguoiDung(ma);
ALTER TABLE dbo.DonHang ADD CONSTRAINT PK_DonHang PRIMARY KEY(ma);
ALTER TABLE dbo.DonHang ADD CONSTRAINT UQ_DonHang_SoDonHang UNIQUE(so_don_hang);
ALTER TABLE dbo.DonHang ADD CONSTRAINT FK_DonHang_NguoiDung FOREIGN KEY(ma_nguoi_dung) REFERENCES dbo.NguoiDung(ma);
ALTER TABLE dbo.ChiTietDonHang ADD CONSTRAINT PK_ChiTietDonHang PRIMARY KEY(ma);
ALTER TABLE dbo.ChiTietDonHang ADD CONSTRAINT UQ_ChiTietDonHang_DonSanPhamNhom UNIQUE(ma_don_hang,ma_san_pham,ma_nhom_pc);
ALTER TABLE dbo.ChiTietDonHang ADD CONSTRAINT FK_ChiTietDonHang_DonHang FOREIGN KEY(ma_don_hang) REFERENCES dbo.DonHang(ma) ON DELETE CASCADE;
ALTER TABLE dbo.ChiTietDonHang ADD CONSTRAINT FK_ChiTietDonHang_SanPham FOREIGN KEY(ma_san_pham) REFERENCES dbo.SanPham(ma);
ALTER TABLE dbo.CauHinhMayTinh ADD CONSTRAINT PK_CauHinhMayTinh PRIMARY KEY(ma);
ALTER TABLE dbo.CauHinhMayTinh ADD CONSTRAINT FK_CauHinhMayTinh_NguoiDung FOREIGN KEY(ma_nguoi_dung) REFERENCES dbo.NguoiDung(ma);
ALTER TABLE dbo.PhieuKho ADD CONSTRAINT PK_PhieuKho PRIMARY KEY(ma);
ALTER TABLE dbo.PhieuKho ADD CONSTRAINT UQ_PhieuKho_SoPhieu UNIQUE(so_phieu);
ALTER TABLE dbo.PhieuKho ADD CONSTRAINT UQ_PhieuKho_KhoaThamChieu UNIQUE(khoa_tham_chieu);
ALTER TABLE dbo.PhieuKho ADD CONSTRAINT FK_PhieuKho_NguoiThucHien FOREIGN KEY(ma_nguoi_thuc_hien) REFERENCES dbo.NguoiDung(ma);
ALTER TABLE dbo.PhieuKho ADD CONSTRAINT FK_PhieuKho_DonHang FOREIGN KEY(ma_don_hang) REFERENCES dbo.DonHang(ma);
ALTER TABLE dbo.BaoHanh ADD CONSTRAINT PK_BaoHanh PRIMARY KEY(ma);
ALTER TABLE dbo.BaoHanh ADD CONSTRAINT UQ_BaoHanh_SoSeri UNIQUE(so_seri);
ALTER TABLE dbo.BaoHanh ADD CONSTRAINT FK_BaoHanh_ChiTietDonHang FOREIGN KEY(ma_chi_tiet_don_hang) REFERENCES dbo.ChiTietDonHang(ma);
ALTER TABLE dbo.YeuCauBaoHanh ADD CONSTRAINT PK_YeuCauBaoHanh PRIMARY KEY(ma);
ALTER TABLE dbo.YeuCauBaoHanh ADD CONSTRAINT FK_YeuCauBaoHanh_BaoHanh FOREIGN KEY(ma_bao_hanh) REFERENCES dbo.BaoHanh(ma);
ALTER TABLE dbo.YeuCauBaoHanh ADD CONSTRAINT FK_YeuCauBaoHanh_PhieuKho FOREIGN KEY(ma_phieu_xuat_doi) REFERENCES dbo.PhieuKho(ma);
ALTER TABLE dbo.DanhGia ADD CONSTRAINT PK_DanhGia PRIMARY KEY(ma);
ALTER TABLE dbo.DanhGia ADD CONSTRAINT UQ_DanhGia_NguoiDungSanPham UNIQUE(ma_nguoi_dung,ma_san_pham);
ALTER TABLE dbo.DanhGia ADD CONSTRAINT FK_DanhGia_NguoiDung FOREIGN KEY(ma_nguoi_dung) REFERENCES dbo.NguoiDung(ma);
ALTER TABLE dbo.DanhGia ADD CONSTRAINT FK_DanhGia_SanPham FOREIGN KEY(ma_san_pham) REFERENCES dbo.SanPham(ma);
ALTER TABLE dbo.HoiThoaiTuVan ADD CONSTRAINT PK_HoiThoaiTuVan PRIMARY KEY(ma);
ALTER TABLE dbo.HoiThoaiTuVan ADD CONSTRAINT FK_HoiThoaiTuVan_NguoiDung FOREIGN KEY(ma_nguoi_dung) REFERENCES dbo.NguoiDung(ma);
ALTER TABLE dbo.LanThuThapGia ADD CONSTRAINT PK_LanThuThapGia PRIMARY KEY(ma);

-- Chi muc bo sung: tat ca nam sau cac CREATE TABLE.
CREATE INDEX ChiMuc_SanPham_DanhMucGia ON dbo.SanPham(ma_danh_muc,gia_ban) INCLUDE(so_luong_ton,dang_hoat_dong);
CREATE INDEX ChiMuc_DonHang_NguoiDungNgayTao ON dbo.DonHang(ma_nguoi_dung,ngay_tao DESC) INCLUDE(trang_thai_giao_hang,trang_thai_thanh_toan,tong_thanh_toan);
CREATE UNIQUE INDEX DuyNhat_DonHang_MaGiaoDich ON dbo.DonHang(ma_giao_dich) WHERE ma_giao_dich IS NOT NULL;
CREATE UNIQUE INDEX DuyNhat_CauHinhMayTinh_Slug ON dbo.CauHinhMayTinh(duong_dan_rut_gon) WHERE duong_dan_rut_gon IS NOT NULL;
CREATE UNIQUE INDEX ChiMuc_BaoHanh_DonVi ON dbo.BaoHanh(ma_chi_tiet_don_hang,thu_tu_don_vi) WHERE thu_tu_don_vi IS NOT NULL;
CREATE INDEX ChiMuc_YeuCauBaoHanh_TrangThai ON dbo.YeuCauBaoHanh(ma_bao_hanh,trang_thai);
CREATE INDEX ChiMuc_DanhGia_SanPham ON dbo.DanhGia(ma_san_pham,ngay_tao DESC);
CREATE INDEX ChiMuc_HoiThoaiTuVan_NguoiDung ON dbo.HoiThoaiTuVan(ma_nguoi_dung,ngay_tao DESC);
