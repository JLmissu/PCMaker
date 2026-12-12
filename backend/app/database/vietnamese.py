"""Vietnamese physical SQL names and values, with a stable API contract.

Only identifiers and field values are translated. SQL parameters stay bound;
password hashes, addresses on the network, IDs and hardware standards are kept.
"""
import json
import re
import unicodedata

DATABASE_NAME = "QuanLyLinhKienMayTinh"
TABLES = {
 "Users":"NguoiDung", "Categories":"DanhMuc", "Products":"SanPham", "ProductSpecs":"ThongSoSanPham",
 "Carts":"GioHang", "Orders":"DonHang", "OrderItems":"ChiTietDonHang", "PCConfigs":"CauHinhMayTinh",
 "StockDocuments":"PhieuKho", "Reviews":"DanhGia", "Warranties":"BaoHanh", "WarrantyClaims":"YeuCauBaoHanh",
 "AIConversations":"HoiThoaiTuVan", "ScrapeRuns":"LanThuThapGia",
}
COLUMNS = {
 "id":"ma", "full_name":"ho_ten", "email":"thu_dien_tu",
 "password_hash":"mat_khau_bam", "phone_number":"so_dien_thoai", "role":"vai_tro",
 "is_active":"dang_hoat_dong", "default_shipping_address":"dia_chi_mac_dinh",
 "created_at":"ngay_tao", "updated_at":"ngay_cap_nhat", "name":"ten", "slug":"duong_dan_rut_gon",
 "icon":"bieu_tuong", "description":"mo_ta", "type":"loai", "display_order":"thu_tu_hien_thi",
 "required_in_build":"bat_buoc_trong_cau_hinh", "allow_multiple":"cho_phep_nhieu", "category_id":"ma_danh_muc",
 "spec_key":"ten_thong_so", "label":"nhan_hien_thi", "value_type":"kieu_gia_tri",
 "filterable":"cho_phep_loc", "is_compatibility_factor":"anh_huong_tuong_thich",
 "metadata_json":"du_lieu_bo_sung", "sku":"ma_hang", "brand":"thuong_hieu", "best_price":"gia_ban",
 "stock_quantity":"so_luong_ton", "in_stock":"con_hang", "product_id":"ma_san_pham",
 "value_json":"gia_tri_thong_so", "url":"duong_dan", "price":"gia", "source":"nguon",
 "recorded_at":"ngay_ghi_nhan", "is_simulated":"la_mo_phong", "origin":"nguon_nhap",
 "user_id":"ma_nguoi_dung", "cart_id":"ma_gio_hang", "quantity":"so_luong",
 "order_code":"so_don_hang", "subtotal":"tien_hang", "shipping_fee":"phi_van_chuyen",
 "total_amount":"tong_thanh_toan", "payment_method":"phuong_thuc_thanh_toan",
 "payment_status":"trang_thai_thanh_toan", "shipping_provider":"don_vi_van_chuyen",
 "shipping_status":"trang_thai_giao_hang", "tracking_code":"ma_van_don", "stock_released":"da_hoan_kho",
 "order_id":"ma_don_hang", "product_name":"ten_san_pham", "address_line":"dia_chi_chi_tiet",
 "ward":"phuong_xa", "district":"quan_huyen", "province":"tinh_thanh", "amount":"so_tien",
 "status":"trang_thai", "transaction_id":"ma_giao_dich", "paid_at":"ngay_thanh_toan",
 "config_name":"ten_cau_hinh", "total_price":"tong_gia_tri", "compatibility_status":"trang_thai_tuong_thich",
 "config_id":"ma_cau_hinh", "snapshot_json":"du_lieu_tai_thoi_diem_luu", "code":"ma_loi",
 "severity":"muc_do", "message":"noi_dung_thong_bao", "rating":"so_sao", "comment":"noi_dung_danh_gia",
 "order_item_id":"ma_chi_tiet_don_hang", "serial_number":"so_seri", "starts_at":"ngay_bat_dau",
 "expires_at":"ngay_het_han", "notes":"ghi_chu", "warranty_id":"ma_bao_hanh", "resolved_at":"ngay_giai_quyet",
 "title":"tieu_de", "conversation_id":"ma_hoi_thoai", "content":"noi_dung",
 "started_at":"thoi_gian_bat_dau", "finished_at":"thoi_gian_ket_thuc", "updated_count":"so_luong_cap_nhat",
 "failed_count":"so_luong_loi", "run_id":"ma_lan_thu_thap", "source_url":"duong_dan_nguon",
 "executed_at":"thoi_gian_thuc_hien", "version":"phien_ban", "applied_at":"ngay_ap_dung",
 "tag":"nhan_cau_hinh", "tone":"mau_minh_hoa", "image_url":"anh_minh_hoa", "prebuilt_id":"ma_build_san",
 "token_version":"phien_dang_nhap", "token_hash":"ma_bam_khoi_phuc", "used_at":"ngay_su_dung",
 "otp_hash":"ma_bam_otp", "failed_attempts":"so_lan_nhap_sai", "verified_at":"ngay_xac_minh",
 "request_hash":"ma_bam_yeu_cau", "shipper_id":"ma_nguoi_giao_hang", "delivered_at":"ngay_giao_xong",
 "actor_id":"ma_nguoi_thuc_hien", "document_code":"so_phieu", "movement_type":"loai_bien_dong",
 "supplier":"nha_cung_cap", "reference_key":"khoa_tham_chieu", "stock_document_id":"ma_phieu_kho",
 "unit_cost":"gia_von_don_vi", "stock_before":"ton_truoc", "stock_after":"ton_sau",
 "direction":"huong_tien", "entry_category":"nhom_thu_chi", "occurred_at":"ngay_phat_sinh",
 "previous_status":"trang_thai_truoc", "next_status":"trang_thai_sau",
 "transfer_details_json":"chi_tiet_chuyen_khoan",
 "shipper_accepted_at":"ngay_nhan_don", "delivery_report_status":"trang_thai_bao_cao_giao",
 "delivery_report_outcome":"ket_qua_bao_cao_giao", "delivery_report_notes":"ghi_chu_bao_cao_giao",
 "delivery_reported_at":"ngay_bao_cao_giao", "delivery_reviewed_at":"ngay_duyet_bao_cao_giao",
 "delivery_reviewed_by":"ma_nguoi_duyet_giao", "delivery_review_notes":"ghi_chu_duyet_giao",
 "delivery_report_version":"phien_bao_cao_giao",
 "images_json":"hinh_anh_json", "sources_json":"cac_nguon_json",
 "spec_template_json":"mau_thong_so_json", "issues_json":"cac_loi_json",
 "messages_json":"tin_nhan_json", "logs_json":"nhat_ky_json",
 "recipient_full_name":"ten_nguoi_nhan", "recipient_phone_number":"dien_thoai_nguoi_nhan",
 "recipient_address_line":"dia_chi_nguoi_nhan", "recipient_ward":"phuong_xa_nguoi_nhan",
 "recipient_district":"quan_huyen_nguoi_nhan", "recipient_province":"tinh_thanh_nguoi_nhan",
 "claim_images_json":"hinh_anh_loi_json", "claim_history_json":"lich_su_xu_ly_json",
 "processing_notes":"ghi_chu_xu_ly", "resolution_type":"loai_giai_quyet", "resolution_notes":"ket_qua_xu_ly",
 "original_serial_number":"so_seri_tiep_nhan", "replacement_serial_number":"so_seri_thay_the",
 "replacement_stock_document_id":"ma_phieu_xuat_doi",
 "pc_groups_json":"cac_bo_pc_json", "unit_number":"thu_tu_don_vi", "pc_code":"ma_bo_pc",
}
SPECS = {
 "socket":"de_cam", "memory_type":"loai_bo_nho", "tdp_watt":"cong_suat_tdp_w",
 "form_factor":"kich_co", "psu_wattage":"cong_suat_nguon_w", "ram_slots":"so_khe_ram",
 "sticks_per_kit":"so_thanh_moi_bo", "bus_speed_mhz":"toc_do_bus_mhz",
 "max_memory_speed_mhz":"toc_do_bo_nho_toi_da_mhz", "length_mm":"chieu_dai_mm", "height_mm":"chieu_cao_mm",
 "max_gpu_length_mm":"chieu_dai_card_toi_da_mm", "max_cooler_height_mm":"chieu_cao_tan_nhiet_toi_da_mm",
 "supported_sockets":"de_cam_duoc_ho_tro", "supported_form_factors":"kich_co_duoc_ho_tro",
 "supported_cpu_skus":"ma_hang_cpu_duoc_ho_tro", "supported_storage_interfaces":"chuan_luu_tru_duoc_ho_tro",
 "capacity_gb":"dung_luong_gb", "cores":"so_nhan_xu_ly", "threads":"so_luong_luong_xu_ly",
 "interface":"chuan_giao_tiep", "m2_slots":"so_khe_m2", "recommended_psu_watt":"cong_suat_nguon_de_xuat_w",
 "warranty_months":"bao_hanh_thang", "performance_score":"diem_hieu_nang",
}
JSON_KEYS = {**COLUMNS, **SPECS, "_id":"ma_goc", "key":"ten_khoa", "value":"gia_tri",
 "actor_name":"ten_nguoi_thuc_hien", "notification_status":"trang_thai_email", "notification_started_at":"ngay_bat_dau_gui_email",
 "bank_bin":"ma_bin_ngan_hang", "bank_name":"ten_ngan_hang", "account_number":"so_tai_khoan",
 "account_name":"ten_chu_tai_khoan", "static_qr_url":"anh_qr_co_dinh", "payment_reference":"noi_dung_chuyen_khoan",
 "category_slug":"duong_dan_danh_muc",
 "spec_template":"mau_thong_so", "specs":"thong_so", "images":"hinh_anh", "sources":"cac_nguon",
 "price_history":"lich_su_gia", "items":"cac_linh_kien", "issues":"cac_loi", "shipping_address":"dia_chi_giao_hang"}
# SQL column names changed independently of the existing JSON payload keys.
COLUMNS.update({
 "product_slug":"duong_dan_san_pham", "images_json":"hinh_anh", "sources_json":"nguon_gia",
 "spec_template_json":"mau_thong_so", "price_history_json":"lich_su_gia",
 "pc_groups_json":"danh_sach_bo_pc", "cart_items_json":"danh_sach_san_pham",
 "config_kind":"loai_cau_hinh", "components_json":"danh_sach_linh_kien", "issues_json":"danh_sach_loi",
 "movements_json":"danh_sach_bien_dong", "messages_json":"tin_nhan", "logs_json":"nhat_ky",
 "claim_images_json":"hinh_anh_loi", "claim_history_json":"lich_su_xu_ly",
 "pc_group_id":"ma_nhom_pc", "pc_group_name":"ten_nhom_pc", "pc_group_quantity":"so_luong_bo",
})
SLUGS = {"cpu":"bo_vi_xu_ly", "motherboard":"bo_mach_chu", "ram":"bo_nho_ram", "gpu":"card_do_hoa",
 "psu":"bo_nguon", "case":"vo_may", "cooler":"tan_nhiet", "ssd":"o_luu_tru"}
VALUES = {
 "repair":"sua_chua", "replacement":"doi_moi", "sent":"da_gui", "sending":"dang_gui", "not_configured":"chua_cau_hinh",
 "approved":"da_duyet", "accepted":"da_nhan_don", "delivery_reported":"cho_duyet_giao_hang", "delivery_rejected":"bao_cao_bi_tu_choi",
 "customer":"khach_hang", "admin":"quan_tri", "user":"nguoi_dung", "assistant":"tro_ly", "system":"he_thong",
 "employee":"nhan_vien", "shipper":"nguoi_giao_hang", "receipt":"nhap_kho", "issue":"xuat_kho",
 "sale":"ban_hang", "restock":"hoan_kho", "adjustment":"dieu_chinh", "in":"thu", "out":"chi",
 "pending":"cho_xu_ly", "completed":"hoan_thanh", "cancelled":"da_huy", "refunded":"da_hoan_tien",
 "picking":"dang_chuan_bi", "shipping":"dang_giao", "delivered":"da_giao", "returned":"da_tra_hang",
 "active":"con_hieu_luc", "expired":"het_han", "void":"vo_hieu", "processing":"dang_xu_ly",
 "resolved":"da_giai_quyet", "rejected":"tu_choi", "running":"dang_chay", "failed":"that_bai",
 "updated":"da_cap_nhat", "unchanged":"khong_doi", "skipped":"bo_qua", "compatible":"tuong_thich", "incompatible":"khong_tuong_thich",
 "warning":"canh_bao", "incomplete":"chua_day_du", "error":"loi",
 "crawler":"thu_thap_web", "catalog":"du_lieu_hien_tai",
 "COD":"thanh_toan_khi_nhan_hang", "VNPAY":"thanh_toan_vnpay", "MOMO":"vi_momo", "BANK_TRANSFER":"chuyen_khoan",
 "VIETQR":"chuyen_khoan_vietqr",
 "core":"linh_kien_chinh", "string":"chuoi", "number":"so", "array":"danh_sach", "boolean":"luan_ly",
 "purple":"tim", "green":"xanh_la", "blue":"xanh_duong", "orange":"cam",
 "EMPTY_BUILD":"cau_hinh_trong", "SOCKET_MISMATCH":"khong_khop_de_cam", "RAM_TYPE_MISMATCH":"sai_loai_ram",
 "RAM_TYPE_MIXED":"tron_chuan_ram",
 "CPU_MODEL_MISMATCH":"cpu_khong_duoc_main_ho_tro", "CPU_RAM_TYPE_MISMATCH":"ram_khong_duoc_cpu_ho_tro",
 "SSD_INTERFACE_MISMATCH":"chuan_ssd_khong_duoc_ho_tro",
 "RAM_SLOTS_EXCEEDED":"vuot_so_khe_ram", "RAM_BUS_LIMIT":"vuot_toc_do_ram", "GPU_TOO_LONG":"card_do_hoa_qua_dai",
 "COOLER_TOO_TALL":"tan_nhiet_qua_cao", "FORM_FACTOR_MISMATCH":"sai_kich_co",
 "COOLER_SOCKET_MISMATCH":"tan_nhiet_sai_de_cam", "PSU_INSUFFICIENT":"nguon_khong_du_cong_suat",
 "MISSING_REQUIRED_CATEGORY":"thieu_danh_muc_bat_buoc", "CATEGORY_QUANTITY_EXCEEDED":"vuot_so_luong_danh_muc",
 "MISSING_COMPATIBILITY_SPEC":"thieu_thong_so_tuong_thich", "INVALID_SPEC":"thong_so_khong_hop_le",
 "INVALID_QUANTITY":"so_luong_khong_hop_le",
}
ENUM_FIELDS = {"role", "status", "payment_status", "shipping_status", "compatibility_status", "severity", "code", "origin", "payment_method", "type", "value_type", "tone", "movement_type", "direction", "previous_status", "next_status", "delivery_report_status", "delivery_report_outcome"}
ENUM_FIELDS.update({"resolution_type", "notification_status"})
JSON_FIELDS = {"default_shipping_address", "metadata_json", "value_json", "snapshot_json", "transfer_details_json"}
JSON_FIELDS.update({"claim_images_json", "claim_history_json", "pc_groups_json"})
# Owned collection columns are encoded by database.embedded, which preserves
# existing physical entries during appends instead of normalizing them again.
PROTECTED = {"password", "password_hash", "email", "url", "source_url", "icon", "sku", "brand", "serial_number", "transaction_id", "order_code", "tracking_code", "shipping_provider"}
PROTECTED.update({"token_hash", "otp_hash", "request_hash", "reference_key", "document_code"})
PROTECTED.update({"bank_bin", "account_number", "static_qr_url"})
PROTECTED.update({"original_serial_number", "replacement_serial_number"})
PROTECTED.update({"pc_code", "pc_group_id", "recipient_address_line", "recipient_full_name", "comment", "full_name"})
DISPLAY_VALUES = {"Seed Data":"Du lieu mau", "SeedData":"Du lieu mau", "MemoryZone Online":"MemoryZone truc tuyen"}
REVERSE_COLUMNS = {value:key for key,value in COLUMNS.items()}
REVERSE_TABLES = {value:key for key,value in TABLES.items()}
REVERSE_JSON = {value:key for key,value in JSON_KEYS.items()}
REVERSE_VALUES = {value:key for key,value in VALUES.items()}
REVERSE_SLUGS = {value:key for key,value in SLUGS.items()}
REVERSE_SPECS = {value:key for key,value in SPECS.items()}
assert len(REVERSE_COLUMNS)==len(COLUMNS) and len(REVERSE_JSON)==len(JSON_KEYS)


def bo_dau(text):
    text=text.replace("Đ","D").replace("đ","d")
    return "".join(char for char in unicodedata.normalize("NFD",text) if not unicodedata.combining(char))


def logical_column(name):
    return "slug" if name == "duong_dan_san_pham" else REVERSE_COLUMNS.get(name,name)


def physical_table(name):
    return TABLES.get(name,name)


def encode_json(value, field=""):
    if isinstance(value,dict):
        return {JSON_KEYS.get(key,key):encode_json(item,key) for key,item in value.items()}
    if isinstance(value,list): return [encode_json(item,field) for item in value]
    return encode_value(field,value,json_field=True)


def decode_json(value, field=""):
    if isinstance(value,dict):
        return {REVERSE_JSON.get(key,key):decode_json(item,REVERSE_JSON.get(key,key)) for key,item in value.items()}
    if isinstance(value,list): return [decode_json(item,field) for item in value]
    return decode_value(field,value,json_field=True)


def normalize_document(value):
    return decode_json(encode_json(value))


def encode_value(field,value,json_field=False):
    field=logical_column(field)
    if not isinstance(value,str): return value
    if field in PROTECTED or field.endswith("_id") or field=="id": return value
    if field in JSON_FIELDS and not json_field:
        return json.dumps(encode_json(json.loads(value)),ensure_ascii=False)
    if field in ENUM_FIELDS: return VALUES.get(value,bo_dau(value))
    if field in {"slug","product_slug","category_slug"}: return SLUGS.get(value,bo_dau(value))
    if field in {"spec_key","key"}: return SPECS.get(value,bo_dau(value))
    if field in {"name","source"}:
        value=bo_dau(DISPLAY_VALUES.get(value,value))
        if field=="name" and value.startswith("RAM "): value="Bo nho "+value
        if field=="name" and value.startswith("Vo Case "): value="Vo may "+value[len("Vo Case "):]
        return value
    return bo_dau(value)


def decode_value(field,value,json_field=False):
    field=logical_column(field)
    if not isinstance(value,str): return value
    if field in JSON_FIELDS and not json_field:
        return json.dumps(decode_json(json.loads(value)),ensure_ascii=False)
    if field in ENUM_FIELDS: return REVERSE_VALUES.get(value,value)
    if field in {"slug","product_slug","category_slug"}: return REVERSE_SLUGS.get(value,value)
    if field in {"spec_key","key"}: return REVERSE_SPECS.get(value,value)
    return value


TOKEN = re.compile(r"--[^\n]*|/\*[\s\S]*?\*/|N?'(?:''|[^'])*'|\[[^\]]*\]|@[A-Za-z_][A-Za-z0-9_]*|[A-Za-z_][A-Za-z0-9_]*|[^\s]",re.IGNORECASE)


def _field_context(tokens):
    """Identify bound values by INSERT columns or the preceding SQL expression."""
    contexts={}
    upper=[t.upper() for t in tokens]
    # Session inserts use simple VALUES(?,?,...). Export literals use the same layout.
    for index,token in enumerate(upper):
        if token!="VALUES": continue
        start=next((j for j in range(index-1,-1,-1) if upper[j]=="INSERT"),None)
        if start is None: continue
        opening=next((j for j in range(start,index) if tokens[j]=="("),None)
        if opening is None: continue
        closing=next(j for j in range(opening+1,index) if tokens[j]==")")
        columns=[logical_column(tokens[j].strip("[]")) for j in range(opening+1,closing) if tokens[j]!=","]
        position=0; depth=0
        for j in range(index+1,len(tokens)):
            if tokens[j]=="(": depth+=1
            elif tokens[j]==")":
                depth-=1
                if depth==0: break
            elif tokens[j]=="," and depth==1: position+=1
            elif (tokens[j]=="?" or tokens[j].startswith(("'","N'","n'"))) and position<len(columns):
                contexts[j]=columns[position]
    known=set(COLUMNS)|set(REVERSE_COLUMNS)|{"category_slug"}
    for index,token in enumerate(tokens):
        if index in contexts or not (token=="?" or token.startswith(("'","N'","n'"))): continue
        for j in range(index-1,max(-1,index-35),-1):
            candidate=tokens[j].strip("[]")
            if candidate in known:
                contexts[index]=logical_column(candidate); break
            if tokens[j] in (";",) or upper[j] in {"SELECT","FROM","JOIN","VALUES"}: break
    return contexts


def translate_sql(sql,params=()):
    matches=list(TOKEN.finditer(sql)); tokens=[m.group() for m in matches]
    contexts=_field_context(tokens)
    business=bool(re.search(r"\bdbo\s*\.",sql,re.IGNORECASE))
    output=[]; last=0; bound=[]; parameter=0
    for index,match in enumerate(matches):
        token=match.group(); result=token
        if token=="?":
            if parameter<len(params):
                bound.append(encode_value(contexts.get(index,""),params[parameter])); parameter+=1
        elif token.startswith(("'","N'","n'")):
            prefix="N" if token[0].lower()=="n" else ""
            value=token[len(prefix)+1:-1].replace("''", "'")
            if value.startswith("dbo."):
                value="dbo."+physical_table(value[4:])
            elif index in contexts:
                value=encode_value(contexts[index],value)
            result=prefix+"'"+value.replace("'","''")+"'"
        elif not token.startswith(("@","--","/*")):
            name=token.strip("[]")
            translated=TABLES.get(name,COLUMNS.get(name,name) if business else name)
            result="["+translated+"]" if token.startswith("[") else translated
        output.append(sql[last:match.start()]+result); last=match.end()
    output.append(sql[last:])
    if parameter!=len(params): raise ValueError("SQL parameter count mismatch")
    return "".join(output),tuple(bound)
