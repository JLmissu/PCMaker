"""PCMaker project policies and calendar-based warranty coverage."""
import calendar
import json
from datetime import datetime, time, timedelta, timezone

from fastapi import HTTPException

VIETNAM = timezone(timedelta(hours=7))
DEFAULT_MONTHS = {"cpu": 36, "motherboard": 36, "ram": 36, "gpu": 36,
                  "ssd": 36, "psu": 36, "case": 12, "cooler": 12}
POLICIES = {
    "standard": {
        "id": "standard", "name": "Bảo hành linh kiện tiêu chuẩn",
        "description": "Áp dụng cho linh kiện mua lẻ tại PCMaker.",
        "terms": ["Tiếp nhận lỗi kỹ thuật phát sinh trong điều kiện sử dụng thông thường.",
                  "Kiểm tra, sửa chữa hoặc đổi linh kiện cùng mã khi đáp ứng điều kiện bảo hành.",
                  "Không áp dụng cho hư hỏng do rơi vỡ, chất lỏng hoặc tự ý can thiệp."]},
    "prebuilt": {
        "id": "prebuilt", "name": "Bảo hành linh kiện trong PC build sẵn",
        "description": "Tiếp nhận bộ máy và theo dõi bảo hành riêng từng linh kiện.",
        "terms": ["Kiểm tra bộ máy để xác định linh kiện gặp lỗi.",
                  "Mỗi linh kiện được đối chiếu bằng mã nội bộ và thời hạn riêng trên thẻ.",
                  "Sửa chữa hoặc đổi linh kiện cùng mã khi đủ điều kiện; giữ nguyên ngày hết hạn."]},
    "store": {
        "id": "store", "name": "Hỗ trợ kiểm tra và bảo hành tại PCMaker",
        "description": "Theo dõi việc bàn giao và xử lý linh kiện tại cửa hàng.",
        "terms": ["Ghi nhận tình trạng linh kiện khi bàn giao và kết quả kiểm tra kỹ thuật.",
                  "Sửa chữa hoặc đổi cùng mã khi đủ điều kiện theo kết luận kỹ thuật.",
                  "Khách hàng sao lưu dữ liệu trước khi bàn giao linh kiện lưu trữ."]},
}


def local_day(value=None):
    value = value or datetime.now(timezone.utc)
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(VIETNAM).date()


def months_for(session, product_id, category_slug=None):
    value = session.scalar("SELECT value_json FROM dbo.ProductSpecs WHERE product_id=? AND spec_key='warranty_months'", (product_id,))
    if value:
        months = json.loads(value).get("value")
    else:
        if category_slug is None:
            category_slug = session.scalar("SELECT c.slug FROM dbo.Products p JOIN dbo.Categories c ON c.id=p.category_id WHERE p.id=?", (product_id,))
        months = DEFAULT_MONTHS.get(category_slug)
    if type(months) is not int or not 1 <= months <= 120:
        raise HTTPException(409, "Linh kiện chưa có thời hạn bảo hành hợp lệ. Cập nhật trong quản lý sản phẩm.")
    return months


def coverage(months, starts_on):
    try:
        absolute_month = starts_on.year * 12 + starts_on.month - 1 + months
        year, month = divmod(absolute_month, 12)
        month += 1
        last_day = calendar.monthrange(year, month)[1]
        anniversary = starts_on.replace(year=year, month=month, day=min(starts_on.day, last_day))
        # Include the last day of a shorter month (Jan 31 / Feb 29 cases).
        expires_on = anniversary if starts_on.day > last_day else anniversary - timedelta(days=1)
        starts = datetime.combine(starts_on, time.min, VIETNAM).astimezone(timezone.utc)
        expires = datetime.combine(expires_on, time(23, 59, 59), VIETNAM).astimezone(timezone.utc)
    except (ValueError, OverflowError):
        raise HTTPException(400, "Ngày bắt đầu vượt phạm vi tính thời hạn bảo hành.")
    return {"warranty_months": months, "starts_on": starts_on.isoformat(), "expires_on": expires_on.isoformat(),
            "starts_at": starts, "expires_at": expires}


def policy_snapshot(policy_id, months, notes=None):
    policy = POLICIES[policy_id]
    lines = ["Chính sách: " + policy["name"], f"Thời hạn bảo hành: {months} tháng.",
             *["- " + term for term in policy["terms"]]]
    if notes:
        lines.extend(["", "Ghi chú bổ sung: " + notes])
    return "\n".join(lines)


def fill_missing_terms(session):
    """Idempotent catalog backfill; keep all explicitly configured periods."""
    rows = session.all("""SELECT p.id,c.slug AS category_slug FROM dbo.Products p WITH(UPDLOCK,HOLDLOCK)
        JOIN dbo.Categories c ON c.id=p.category_id WHERE NOT EXISTS
        (SELECT 1 FROM dbo.ProductSpecs sp WHERE sp.product_id=p.id AND sp.spec_key='warranty_months')
        ORDER BY p.id""")
    changed = 0
    for row in rows:
        months = DEFAULT_MONTHS.get(row["category_slug"])
        if months:
            session.execute("INSERT dbo.ProductSpecs(product_id,spec_key,value_json) VALUES(?,?,?)",
                            (row["id"], "warranty_months", json.dumps({"value": months})))
            changed += 1
    return changed
