"""Owned collections stored on their parent; public API shapes stay unchanged.

All read/modify/write operations lock the parent in the caller's transaction.
Existing physical JSON is left untouched when appending, including legacy
metadata and Unicode. Only new entries pass through the Vietnamese codec.
"""
import json
from decimal import Decimal
from datetime import datetime, timezone
from fastapi import HTTPException
from app.database.vietnamese import encode_json, decode_json, encode_value, decode_value

COLLECTIONS = {
    "price_history_json": ("SanPham", "lich_su_gia", "product_id"),
    "components_json": ("CauHinhMayTinh", "danh_sach_linh_kien", "config_id"),
    "movements_json": ("PhieuKho", "danh_sach_bien_dong", "stock_document_id"),
    "cart_items_json": ("GioHang", "danh_sach_san_pham", "cart_id"),
    "images_json": ("SanPham", "hinh_anh", "product_id"),
    "sources_json": ("SanPham", "nguon_gia", "product_id"),
    "spec_template_json": ("DanhMuc", "mau_thong_so", "category_id"),
    "issues_json": ("CauHinhMayTinh", "danh_sach_loi", "config_id"),
    "messages_json": ("HoiThoaiTuVan", "tin_nhan", "conversation_id"),
    "logs_json": ("LanThuThapGia", "nhat_ky", "run_id"),
}
ADDRESS_FIELDS = ("full_name", "phone_number", "address_line", "ward", "district", "province")
PRIVATE_FIELDS = set(COLLECTIONS) | {"pc_groups_json"} | {"recipient_" + field for field in ADDRESS_FIELDS}


def read(row, field):
    entries = decode_json(json.loads(row.get(field) or "[]"))
    for entry in entries:
        for field in ("metadata_json", "snapshot_json"):
            if entry.get(field):
                entry[field] = decode_value(field, entry[field])
        for name in ("created_at", "executed_at", "recorded_at"):
            if isinstance(entry.get(name), str):
                value = datetime.fromisoformat(entry[name])
                entry[name] = value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value
    return entries


def write(session, parent_id, field, entries, *, append=False):
    table, column, foreign_key = COLLECTIONS[field]
    cursor = session.connection.execute(
        f"SELECT [{column}] FROM dbo.[{table}] WITH (UPDLOCK,HOLDLOCK) WHERE ma=?", parent_id)
    row = cursor.fetchone()
    if row is None:
        raise HTTPException(404, "Không tìm thấy dữ liệu.")
    physical = json.loads(row[0]) if append else []
    next_id = max((item["ma"] for item in physical), default=0)
    for entry in entries:
        next_id += 1
        value = {**entry, "id": next_id, foreign_key: int(parent_id)}
        metadata = value.pop("metadata_json", None)
        for key, item in value.items():
            if isinstance(item, Decimal):
                value[key] = int(item) if item == item.to_integral_value() else float(item)
            elif isinstance(item, datetime):
                value[key] = item.isoformat(timespec="milliseconds")
        encoded = encode_json(value)
        if "metadata_json" in entry:
            encoded["du_lieu_bo_sung"] = encode_value("metadata_json", metadata) if metadata else metadata
        physical.append(encoded)
    session.connection.execute(f"UPDATE dbo.[{table}] SET [{column}]=? WHERE ma=?",
                               json.dumps(physical, ensure_ascii=False), parent_id)
