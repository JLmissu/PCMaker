"""Order lifecycle automation: auto-issue warranty cards on delivery and send Gmail notifications."""
import logging
import smtplib
import threading
from fastapi import HTTPException

from app import config
from app.api.password_reset import send_email
from app.database import pc_groups
from app.services import warranty_policy

logger = logging.getLogger(__name__)


def is_gmail_recipient(email):
    return bool(email and str(email).strip().lower().endswith("@gmail.com"))


def smtp_ready():
    host = (config.SMTP_HOST or "").strip()
    sender = (config.SMTP_FROM or "").strip()
    return bool(host and sender and host.lower() != "smtp.example.com")


def format_vnd(amount):
    return f"{int(amount or 0):,}₫".replace(",", ".")


def auto_issue_order_warranties(s, order, delivered_at=None):
    """Automatically issue warranty cards in dbo.Warranties for every unit in a delivered order."""
    if not order.get("user_id") or order.get("payment_status") == "refunded":
        return []
    from app.database.store import order_unit_code, utcnow

    stamp = delivered_at or order.get("updated_at") or utcnow()
    starts_on = warranty_policy.local_day(stamp)
    items = s.all(
        """SELECT i.id, i.product_id, i.product_name, i.sku, i.quantity, i.pc_group_id, c.slug AS category_slug
           FROM dbo.OrderItems i
           JOIN dbo.Products p ON p.id = i.product_id
           JOIN dbo.Categories c ON c.id = p.category_id
           WHERE i.order_id = ?
           ORDER BY i.id""",
        (order["id"],),
    )
    issued = []
    for item in items:
        try:
            months = warranty_policy.months_for(s, item["product_id"], item["category_slug"])
        except HTTPException:
            months = warranty_policy.DEFAULT_MONTHS.get(item["category_slug"], 12)
        period = warranty_policy.coverage(months, starts_on)
        starts = period["starts_at"].replace(tzinfo=None)
        expires = period["expires_at"].replace(tzinfo=None)
        policy_id = "prebuilt" if item.get("pc_group_id") else "standard"
        notes = warranty_policy.policy_snapshot(
            policy_id,
            months,
            "Cấp tự động khi đơn hàng giao thành công.",
        )
        occupied = set(pc_groups.occupied_units(s, item["id"]).values())
        for unit in range(1, int(item["quantity"]) + 1):
            if unit in occupied:
                existing = s.one(
                    "SELECT id, serial_number, starts_at, expires_at FROM dbo.Warranties WHERE order_item_id=? AND unit_number=?",
                    (item["id"], unit),
                )
                if existing:
                    issued.append({
                        "warranty_id": str(existing["id"]),
                        "product_name": item["product_name"],
                        "sku": item["sku"],
                        "serial_number": existing["serial_number"],
                        "warranty_months": months,
                        "starts_on": period["starts_on"],
                        "expires_on": period["expires_on"],
                        "pc_code": item.get("pc_group_id"),
                    })
                continue
            serial = order_unit_code(item["id"], unit)
            if s.scalar("SELECT COUNT(*) FROM dbo.Warranties WHERE serial_number=?", (serial,)):
                continue
            wid = s.insert(
                "Warranties",
                {
                    "order_item_id": item["id"],
                    "serial_number": serial,
                    "starts_at": starts,
                    "expires_at": expires,
                    "notes": notes,
                    "unit_number": unit,
                    "pc_code": item.get("pc_group_id"),
                },
            )
            issued.append({
                "warranty_id": str(wid),
                "product_name": item["product_name"],
                "sku": item["sku"],
                "serial_number": serial,
                "warranty_months": months,
                "starts_on": period["starts_on"],
                "expires_on": period["expires_on"],
                "pc_code": item.get("pc_group_id"),
            })
    return issued


def _deliver_email_async(recipient, subject, body):
    def _worker():
        try:
            send_email(recipient, subject, body)
        except (OSError, smtplib.SMTPException, ValueError) as exc:
            logger.warning("Không gửi được email đơn hàng tới %s (%s).", recipient, type(exc).__name__)

    threading.Thread(target=_worker, daemon=True).start()


def notify_order_lifecycle(order_doc_data, user_row, stage, warranties=()):
    """Send lifecycle email if customer uses a @gmail.com address and SMTP is configured."""
    if not user_row or not user_row.get("is_active", True):
        return False
    email = (user_row.get("email") or "").strip()
    if not is_gmail_recipient(email) or not smtp_ready():
        return False

    order_code = order_doc_data.get("order_code", "")
    customer_name = user_row.get("full_name") or "Quý khách"
    address = order_doc_data.get("shipping_address") or {}
    address_text = ", ".join(
        part for part in (
            address.get("address_line"),
            address.get("ward"),
            address.get("district"),
            address.get("province"),
        ) if part
    )
    items_lines = [
        f"- {item.get('product_name')} (SKU: {item.get('sku')}) × {item.get('quantity')}: {format_vnd(item.get('price', 0) * item.get('quantity', 1))}"
        for item in (order_doc_data.get("items") or [])
    ]
    discount_line = ""
    if order_doc_data.get("discount_amount", 0) > 0:
        code_label = f" ({order_doc_data.get('voucher_code')})" if order_doc_data.get("voucher_code") else ""
        discount_line = f"Ưu đãi Voucher{code_label}: -{format_vnd(order_doc_data['discount_amount'])}\n"

    if stage == "created":
        subject = f"PCMaker | Xác nhận đặt hàng thành công #{order_code}"
        body = (
            f"Xin chào {customer_name},\n\n"
            f"PCMaker đã tiếp nhận đơn hàng #{order_code} của bạn.\n\n"
            f"CHI TIẾT LINH KIỆN:\n"
            + "\n".join(items_lines)
            + "\n\n"
            f"Tạm tính: {format_vnd(order_doc_data.get('raw_subtotal', order_doc_data.get('subtotal')))}\n"
            + discount_line
            + f"Phí vận chuyển: Miễn phí nội tỉnh (0₫)\n"
            f"Tổng thanh toán: {format_vnd(order_doc_data.get('total_amount'))}\n"
            f"Phương thức thanh toán: {order_doc_data.get('payment_method')}\n"
            f"Người nhận: {address.get('full_name', customer_name)} - {address.get('phone_number', '')}\n"
            f"Địa chỉ giao hàng: {address_text}\n\n"
            "Bạn có thể theo dõi trạng thái đơn hàng hoặc in Phiếu xuất kiêm Bảo hành tại mục Tài khoản > Đơn hàng trên PCMaker."
        )
    elif stage == "shipping":
        subject = f"PCMaker | Đơn hàng #{order_code} đang được giao đến bạn"
        body = (
            f"Xin chào {customer_name},\n\n"
            f"Đơn hàng #{order_code} của bạn đã xuất kho và đang được nhân viên giao hàng vận chuyển tới địa chỉ:\n"
            f"{address.get('full_name', customer_name)} ({address.get('phone_number', '')}) — {address_text}\n\n"
            f"Tổng thanh toán: {format_vnd(order_doc_data.get('total_amount'))} (Miễn phí vận chuyển)\n\n"
            "Vui lòng giữ liên lạc qua điện thoại để nhận linh kiện. Ngay khi giao thành công, thẻ bảo hành điện tử sẽ được kích hoạt tự động."
        )
    elif stage == "delivered":
        subject = f"PCMaker | Giao hàng thành công & Thẻ bảo hành điện tử #{order_code}"
        warranty_lines = []
        for idx, w in enumerate(warranties or [], start=1):
            pc_note = f" | Bộ PC: {w['pc_code']}" if w.get("pc_code") else ""
            warranty_lines.append(
                f"{idx}. {w['product_name']} ({w['sku']})\n"
                f"   - Mã thẻ bảo hành / Serial: {w['serial_number']}{pc_note}\n"
                f"   - Thời hạn bảo hành: {w['warranty_months']} tháng ({w['starts_on']} -> {w['expires_on']})"
            )
        warranty_block = (
            "\n".join(warranty_lines)
            if warranty_lines
            else "Toàn bộ thẻ bảo hành đã được kích hoạt trong mục Tài khoản > Bảo hành."
        )
        body = (
            f"Xin chào {customer_name},\n\n"
            f"Đơn hàng #{order_code} đã được giao thành công. Cảm ơn bạn đã tin tưởng lựa chọn PCMaker!\n\n"
            f"=== DANH SÁCH THẺ BẢO HÀNH ĐIỆN TỬ ĐÃ KÍCH HOẠT ===\n"
            f"{warranty_block}\n\n"
            "Bạn có thể đăng nhập vào PCMaker:\n"
            "- Mở mục 'Tài khoản > Bảo hành' để tra cứu thời hạn và gửi yêu cầu bảo hành trực tuyến.\n"
            "- Mở trang sản phẩm để đánh giá sao và chia sẻ trải nghiệm sử dụng thực tế.\n\n"
            "Trân trọng,\nĐội ngũ PCMaker Hardware & Custom PC"
        )
    else:
        return False

    _deliver_email_async(email, subject, body)
    return True

