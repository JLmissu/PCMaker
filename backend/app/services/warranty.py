"""Warranty transactions, private evidence and a customer-visible audit trail."""
import io
import json
import logging
import re
import smtplib
import uuid
import warnings
from datetime import datetime, timezone, timedelta

from fastapi import HTTPException
from PIL import Image, ImageOps, UnidentifiedImageError

from app import config
from app.api.password_reset import send_email
from app.database import embedded
from app.database.connection import db
from app.database.operations import stock_document
from app.database.store import document, encode, resolve, update, utcnow

logger = logging.getLogger(__name__)
OPEN_STATUSES = ("pending", "processing")
TRANSITIONS = {"pending": ("processing", "rejected"), "processing": ("processing", "resolved", "rejected"), "resolved": (), "rejected": ()}
STATUS_NAMES = {"pending": "Chờ tiếp nhận", "processing": "Đang kiểm tra / xử lý", "resolved": "Đã hoàn tất", "rejected": "Từ chối"}


def is_internal_code(value):
    return bool(re.fullmatch(r"PCMK-LK-[0-9]{8,}-[0-9]{3,}(?:-R[1-9][0-9]*)?", value or "", re.IGNORECASE))


def context(s, warranty):
    return s.one("""SELECT o.id AS order_id,o.user_id,o.order_code,o.shipping_status,o.payment_status,
        i.product_id,i.product_name,i.sku,u.email,u.full_name,u.is_active
        FROM dbo.OrderItems i JOIN dbo.Orders o ON o.id=i.order_id
        LEFT JOIN dbo.Users u ON u.id=o.user_id WHERE i.id=?""", (warranty["order_item_id"],))


def warranty_for_user(s, identifier, user, lock=False):
    row = resolve(s, "Warranties", identifier)
    info = context(s, row)
    if user["role"] != "admin" and str(info["user_id"]) != user["user_id"]:
        raise HTTPException(403, "Không có quyền truy cập bảo hành này.")
    if lock:
        resolve(s, "Orders", info["order_id"], True)
        row = resolve(s, "Warranties", identifier, True)
        info = context(s, row)
    return row, info


def locked_claim(s, identifier):
    # Every mutation locks the warranty before its claims, including creation.
    initial = resolve(s, "WarrantyClaims", identifier)
    warranty = resolve(s, "Warranties", initial["warranty_id"])
    resolve(s, "Orders", context(s, warranty)["order_id"], True)
    warranty = resolve(s, "Warranties", initial["warranty_id"], True)
    return resolve(s, "WarrantyClaims", identifier, True), warranty, context(s, warranty)


def history(row):
    return json.loads(row.get("claim_history_json") or "[]")


def audit(s, row, previous, next_status, actor, notes, info):
    events = history(row)
    event = {"id": uuid.uuid4().hex, "previous_status": previous, "next_status": next_status,
             "actor_id": int(actor["user_id"]), "actor_name": s.scalar("SELECT full_name FROM dbo.Users WHERE id=?", (int(actor["user_id"]),)),
             "created_at": datetime.now(timezone.utc).isoformat(), "notes": notes,
             "notification_status": "pending" if config.SMTP_HOST and config.SMTP_FROM and info["email"] and info["is_active"] else "not_configured"}
    events.append(event)
    update(s, "WarrantyClaims", row["id"], {"claim_history_json": encode(events)})
    return event["id"]


def claim_doc(row):
    item = document(row)
    item["images"] = json.loads(item.pop("claim_images_json", None) or "[]")
    item["history"] = json.loads(item.pop("claim_history_json", None) or "[]")
    item["allowed_transitions"] = list(TRANSITIONS[row["status"]])
    return item


def list_warranties(user, page, limit, search, status):
    with db.session() as s:
        where, params = ["1=1"], []
        if user["role"] != "admin":
            where.append("o.user_id=?"); params.append(int(user["user_id"]))
        if search:
            escaped = search.strip().replace("[", "[[]").replace("%", "[%]").replace("_", "[_]")
            where.append("(w.serial_number LIKE ? OR o.order_code LIKE ? OR i.product_name LIKE ? OR i.sku LIKE ? OR w.pc_code LIKE ?)")
            params.extend(["%" + escaped + "%"] * 5)
        if status:
            where.append("EXISTS(SELECT 1 FROM dbo.WarrantyClaims c WHERE c.warranty_id=w.id AND c.status=?)")
            params.append(status)
        joins = " FROM dbo.Warranties w JOIN dbo.OrderItems i ON i.id=w.order_item_id JOIN dbo.Orders o ON o.id=i.order_id JOIN dbo.Products p ON p.id=i.product_id JOIN dbo.Categories cat ON cat.id=p.category_id"
        clause = " WHERE " + " AND ".join(where)
        total = s.scalar("SELECT COUNT(*)" + joins + clause, params)
        rows = s.all("SELECT w.*,o.order_code,i.product_name,i.sku,i.product_id,cat.name AS category_name,cat.slug AS category_slug" + joins + clause +
                     " ORDER BY w.id DESC OFFSET ? ROWS FETCH NEXT ? ROWS ONLY", (*params, (page - 1) * limit, limit))
        result = []
        now = utcnow()
        for row in rows:
            item = document(row)
            product = resolve(s, "Products", row["product_id"])
            item["images"] = [entry["url"] for entry in embedded.read(product, "images_json")]
            item["is_expired"] = row["expires_at"].replace(tzinfo=None) <= now
            item["has_started"] = row["starts_at"].replace(tzinfo=None) <= now
            info = context(s, row)
            item["can_claim"] = (row["status"] == "active" and item["has_started"] and not item["is_expired"]
                                 and info["shipping_status"] == "delivered" and info["payment_status"] != "refunded")
            item["claims"] = [claim_doc(c) for c in s.all("SELECT * FROM dbo.WarrantyClaims WHERE warranty_id=? ORDER BY id DESC", (row["id"],))]
            item["has_open_claim"] = any(c["status"] in OPEN_STATUSES for c in item["claims"])
            if user["role"] == "admin":
                item["customer_name"] = info["full_name"]
                item["customer_email"] = info["email"]
            result.append(item)
    return {"success": True, "data": result, "total": total, "page": page, "pages": max(1, (total + limit - 1) // limit)}


def create_claim(identifier, description, user, pictures=()):
    written = []
    try:
        with db.session() as s:
            warranty, info = warranty_for_user(s, identifier, user, True)
            now = utcnow()
            if (warranty["status"] != "active" or not warranty["starts_at"].replace(tzinfo=None) <= now < warranty["expires_at"].replace(tzinfo=None)
                    or info["shipping_status"] != "delivered" or info["payment_status"] == "refunded"):
                raise HTTPException(400, "Bảo hành chưa có hiệu lực, đã hết hạn hoặc đơn hàng không còn đủ điều kiện.")
            if s.scalar("SELECT COUNT(*) FROM dbo.WarrantyClaims WHERE warranty_id=? AND status IN ('pending','processing')", (warranty["id"],)):
                raise HTTPException(409, "Sản phẩm đã có yêu cầu bảo hành đang xử lý. Vui lòng theo dõi yêu cầu đó.")
            images = []
            for data in pictures:
                key = uuid.uuid4().hex + ".webp"
                config.WARRANTY_MEDIA_DIR.mkdir(parents=True, exist_ok=True)
                path = config.WARRANTY_MEDIA_DIR / key
                written.append(path)
                path.write_bytes(data)
                images.append(key)
            cid = s.insert("WarrantyClaims", {"warranty_id": warranty["id"], "description": description.strip(),
                           "original_serial_number": warranty["serial_number"], "claim_images_json": encode(images)})
            event_id = audit(s, resolve(s, "WarrantyClaims", cid), None, "pending", user, "Đã gửi yêu cầu bảo hành: " + description.strip(), info)
        return cid, event_id
    except BaseException:
        for path in written:
            path.unlink(missing_ok=True)
        raise


def sanitize_picture(data):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as image:
                if image.format not in ("JPEG", "PNG", "WEBP") or image.width * image.height > 25000000:
                    raise ValueError()
                image.load()
                clean = ImageOps.exif_transpose(image).convert("RGB")
                clean.thumbnail((1600, 1600))
                output = io.BytesIO(); clean.save(output, "WEBP", quality=88)
                return output.getvalue()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise HTTPException(400, "Ảnh lỗi cần là JPG, PNG hoặc WebP hợp lệ, tối đa 5 MB và 25 megapixel.")


def update_claim(identifier, payload, actor):
    with db.session() as s:
        row, warranty, info = locked_claim(s, identifier)
        if payload.expected_status != row["status"]:
            raise HTTPException(409, "Yêu cầu đã được cập nhật. Hãy làm mới trước khi xử lý.")
        events = history(row)
        if payload.expected_history_id != (events[-1]["id"] if events else None):
            raise HTTPException(409, "Lịch sử xử lý đã thay đổi. Hãy làm mới yêu cầu.")
        if payload.status not in TRANSITIONS[row["status"]]:
            raise HTTPException(409, "Chuyển trạng thái bảo hành không hợp lệ. Yêu cầu đã kết thúc không thể sửa lại.")
        if payload.status == "resolved" and not payload.resolution_type:
            raise HTTPException(400, "Chọn kết quả sửa chữa hoặc đổi mới.")
        if payload.status in ("resolved", "rejected") and len((payload.resolution_notes or "").strip()) < 3:
            raise HTTPException(400, "Nhập kết quả xử lý hoặc lý do từ chối (ít nhất 3 ký tự).")
        if payload.status == "processing" and len((payload.processing_notes or "").strip()) < 3:
            raise HTTPException(400, "Ghi rõ thông tin tiếp nhận hoặc tiến độ xử lý.")
        if payload.status != "resolved" and payload.resolution_type:
            raise HTTPException(400, "Chỉ ghi hình thức giải quyết khi hoàn tất.")
        changes = {"status": payload.status, "processing_notes": (payload.processing_notes or "").strip() or row.get("processing_notes"),
                   "resolved_at": utcnow() if payload.status in ("resolved", "rejected") else None}
        notes = (payload.resolution_notes if payload.status in ("resolved", "rejected") else payload.processing_notes).strip()
        if payload.status in ("resolved", "rejected"):
            changes.update(resolution_type=payload.resolution_type, resolution_notes=notes)
        replacement = payload.status == "resolved" and payload.resolution_type == "replacement"
        if payload.replacement_serial_number and not replacement:
            raise HTTPException(400, "Serial thay thế chỉ dùng cho kết quả đổi mới.")
        if replacement:
            serial = (payload.replacement_serial_number or "").strip()
            if not payload.defective_received:
                raise HTTPException(400, "Xác nhận đã nhận lại hàng lỗi trước khi xuất đổi mới.")
            if not serial and is_internal_code(warranty["serial_number"]):
                root = re.sub(r"-R[0-9]+$", "", warranty["serial_number"], flags=re.IGNORECASE)
                replacements = s.scalar("SELECT COUNT(*) FROM dbo.WarrantyClaims WHERE warranty_id=? AND status='resolved' AND resolution_type='replacement'", (warranty["id"],))
                serial = f"{root}-R{replacements + 1}"
            if not serial or serial.casefold() == warranty["serial_number"].casefold():
                raise HTTPException(400, "Cần mã định danh mới khác mã đang bảo hành.")
            previous_serials = s.all("SELECT original_serial_number FROM dbo.WarrantyClaims WHERE warranty_id=?", (warranty["id"],))
            if any((r["original_serial_number"] or "").casefold() == serial.casefold() for r in previous_serials):
                raise HTTPException(409, "Serial này đã được tiếp nhận bảo hành; hãy chọn sản phẩm thay thế khác.")
            if s.scalar("SELECT COUNT(*) FROM dbo.Warranties WHERE serial_number=?", (serial,)):
                raise HTTPException(409, "Serial thay thế đã được cấp bảo hành.")
            product = resolve(s, "Products", info["product_id"], True)
            if not product["is_active"] or product["stock_quantity"] < 1:
                raise HTTPException(409, "Sản phẩm cùng mã hàng không còn đủ tồn kho để đổi mới.")
            if info["shipping_status"] != "delivered" or info["payment_status"] == "refunded":
                raise HTTPException(409, "Đơn hàng đã trả hoặc hoàn tiền; không thể xuất đổi bảo hành.")
            after = product["stock_quantity"] - 1
            update(s, "Products", product["id"], {"stock_quantity": after, "updated_at": utcnow()})
            did = stock_document(s, "issue", [{"product_id": product["id"], "quantity": -1,
                                "stock_before": product["stock_quantity"], "stock_after": after}],
                                 int(actor["user_id"]), info["order_id"],
                                 notes=f"Đổi bảo hành BH-{row['id']}; đã nhận hàng lỗi {warranty['serial_number']}; mã định danh mới {serial}. Hàng lỗi không nhập kho bán.",
                                 reference="warranty:" + str(row["id"]))
            update(s, "Warranties", warranty["id"], {"serial_number": serial})
            changes.update(replacement_serial_number=serial, replacement_stock_document_id=did)
            notes = "Đổi mới cùng mã hàng. " + notes
        update(s, "WarrantyClaims", row["id"], changes)
        event_id = audit(s, row, row["status"], payload.status, actor, notes, info)
    return row["id"], event_id


def deliver_notification(identifier, event_id):
    """SMTP failure never rolls back a warranty or repeats its stock movement."""
    with db.session() as s:
        row, warranty, info = locked_claim(s, identifier)
        events = history(row)
        entry = next((e for e in events if e["id"] == event_id), None)
        if not entry or entry["notification_status"] == "sent":
            return
        if entry["notification_status"] == "sending":
            started = datetime.fromisoformat(entry["notification_started_at"])
            if datetime.now(timezone.utc) - started < timedelta(minutes=2):
                return
        if not config.SMTP_HOST or not config.SMTP_FROM or not info["email"] or not info["is_active"]:
            entry["notification_status"] = "not_configured"
            update(s, "WarrantyClaims", row["id"], {"claim_history_json": encode(events)})
            return
        entry["notification_status"] = "sending"
        entry["notification_started_at"] = datetime.now(timezone.utc).isoformat()
        update(s, "WarrantyClaims", row["id"], {"claim_history_json": encode(events)})
        content = (f"Yêu cầu bảo hành BH-{row['id']}\nĐơn hàng: {info['order_code']}\nSản phẩm: {info['product_name']}\n"
                   f"Mã nội bộ / serial tiếp nhận: {row.get('original_serial_number') or warranty['serial_number']}\n"
                   f"Trạng thái tại {entry['created_at']}: {STATUS_NAMES[entry['next_status']]}\n{entry['notes']}\n\n"
                   "Đăng nhập PCMaker, mở Tài khoản > Bảo hành để xem ảnh và toàn bộ lịch sử xử lý.")
    state = "sent"
    try:
        send_email(info["email"], f"PCMaker | Bảo hành BH-{row['id']} | {STATUS_NAMES[entry['next_status']]}", content)
    except (OSError, smtplib.SMTPException, ValueError) as exc:
        state = "failed"
        logger.error("Không gửi được thông báo bảo hành (%s).", type(exc).__name__)
    with db.session() as s:
        current, _, _ = locked_claim(s, identifier)
        events = history(current)
        entry = next((e for e in events if e["id"] == event_id), None)
        if entry:
            entry["notification_status"] = state
            update(s, "WarrantyClaims", current["id"], {"claim_history_json": encode(events)})


def evidence_path(identifier, filename, user):
    if not re.fullmatch(r"[a-f0-9]{32}\.webp", filename):
        raise HTTPException(404, "Không tìm thấy ảnh.")
    with db.session() as s:
        row = resolve(s, "WarrantyClaims", identifier)
        warranty_for_user(s, row["warranty_id"], user)
        if filename not in json.loads(row.get("claim_images_json") or "[]"):
            raise HTTPException(404, "Không tìm thấy ảnh.")
    path = config.WARRANTY_MEDIA_DIR / filename
    if not path.is_file():
        raise HTTPException(404, "Ảnh không còn trên máy chủ.")
    return path
