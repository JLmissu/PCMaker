from datetime import date, datetime, timezone
from typing import Literal, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

from app import config
from app.api.dependencies import get_current_user, require_admin
from app.database.connection import db
from app.database import pc_groups
from app.database.store import order_unit_code, resolve, update
from app.services import warranty, warranty_policy

router = APIRouter(prefix="/api/warranties", tags=["Warranties"])
ClaimStatus = Literal["pending", "processing", "resolved", "rejected"]


class CreateWarrantyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    order_code: str = Field(min_length=1, max_length=60)
    product_id: str
    order_item_id: Optional[str] = Field(None, pattern=r"^[1-9][0-9]{0,18}$")
    unit_number: Optional[int] = Field(None, strict=True, ge=1, le=2147483647)
    serial_number: Optional[str] = Field(default=None, min_length=1, max_length=150)
    starts_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    policy_id: Optional[Literal["standard", "prebuilt", "store"]] = None
    expected_warranty_months: Optional[int] = Field(default=None, strict=True, ge=1, le=120)
    notes: Optional[str] = Field(None, max_length=2000)


class CreateClaimRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    description: str = Field(min_length=3, max_length=10000)


class UpdateClaimRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    status: ClaimStatus
    expected_status: ClaimStatus
    expected_history_id: Optional[str] = Field(None, pattern=r"^[a-f0-9]{32}$")
    processing_notes: Optional[str] = Field(None, max_length=2000)
    resolution_type: Optional[Literal["repair", "replacement"]] = None
    resolution_notes: Optional[str] = Field(None, max_length=2000)
    replacement_serial_number: Optional[str] = Field(None, max_length=150)
    defective_received: bool = False


@router.get("/admin/eligible-items")
def eligible_items(search: str = Query("", max_length=150), page: int = Query(1, ge=1, le=100000), admin=Depends(require_admin)):
    escaped = search.strip().replace("[", "[[]").replace("%", "[%]").replace("_", "[_]")
    where = " WHERE o.shipping_status='delivered' AND o.payment_status<>'refunded' AND o.user_id IS NOT NULL"
    params = ()
    if escaped:
        where += """ AND (o.order_code LIKE ? OR i.product_name LIKE ? OR i.sku LIKE ? OR i.pc_group_id LIKE ?)"""
        params = ("%" + escaped + "%",) * 4
    joins = " FROM dbo.OrderItems i JOIN dbo.Orders o ON o.id=i.order_id JOIN dbo.Products p ON p.id=i.product_id JOIN dbo.Categories cat ON cat.id=p.category_id"
    with db.session() as s:
        rows = s.all("""SELECT i.id,i.product_id,i.product_name,i.sku,i.quantity,o.order_code,o.updated_at AS delivered_at,i.pc_group_id,i.pc_group_name,
            cat.name AS category_name,cat.slug AS category_slug,
            (SELECT COUNT(*) FROM dbo.Warranties w WHERE w.order_item_id=i.id) AS issued_count""" + joins + where +
                     " ORDER BY o.id DESC,i.id OFFSET ? ROWS FETCH NEXT 20 ROWS ONLY", (*params, (page - 1) * 20))
        total = s.scalar("SELECT COUNT(*)" + joins + where, params)
        entries = []
        for row in rows:
            row["warranty_months"] = warranty_policy.months_for(s, row["product_id"], row["category_slug"])
            row["suggested_starts_on"] = warranty_policy.local_day(row["delivered_at"]).isoformat()
            occupied = set(pc_groups.occupied_units(s, row["id"]).values())
            next_unit = 1
            while next_unit in occupied:
                next_unit += 1
            next_unit = next_unit if next_unit <= row["quantity"] else None
            entries.append({**row, "pc_code":row["pc_group_id"], "pc_name":row["pc_group_name"],
                            "unit_start":1, "id":f"{row['id']}:1", "order_item_id":row["id"],
                            "issued_count":len(occupied), "next_unit_number":next_unit,
                            "next_internal_code":order_unit_code(row["id"], next_unit) if next_unit else None})
    return {"data": entries, "page": page, "pages": max(1, (total + 19) // 20), "total": total}


@router.get("/admin/policies")
def policies(admin=Depends(require_admin)):
    return {"data": list(warranty_policy.POLICIES.values()), "default_policy_id": "standard"}


@router.get("/admin/coverage-preview")
def coverage_preview(product_id: str, starts_on: Optional[date] = None, admin=Depends(require_admin)):
    with db.session() as s:
        product = resolve(s, "Products", product_id)
        months = warranty_policy.months_for(s, product["id"])
    return warranty_policy.coverage(months, starts_on or warranty_policy.local_day())


@router.post("/admin/create")
def create_warranty(payload: CreateWarrantyRequest, admin=Depends(require_admin)):
    with db.session() as s:
        order = s.one("SELECT * FROM dbo.Orders WITH(UPDLOCK,HOLDLOCK) WHERE order_code=?", (payload.order_code,))
        if not order:
            raise HTTPException(404, "Đơn hàng không tồn tại.")
        if order["shipping_status"] != "delivered" or order["payment_status"] == "refunded" or not order["user_id"]:
            raise HTTPException(400, "Chỉ cấp bảo hành cho đơn đã giao, có tài khoản khách và chưa hoàn tiền.")
        pid = resolve(s, "Products", payload.product_id, True)["id"]
        items = s.all("SELECT id,quantity,pc_group_id FROM dbo.OrderItems WHERE order_id=? AND product_id=? ORDER BY id",
                      (order["id"], pid))
        if payload.order_item_id is not None:
            items = [line for line in items if line["id"] == int(payload.order_item_id)]
        if not items:
            raise HTTPException(400, "Dòng linh kiện không thuộc đơn hàng đã chọn.")
        if len(items) > 1:
            raise HTTPException(400, "Hãy chọn dòng linh kiện thuộc bộ PC hoặc dòng mua lẻ.")
        item = items[0]
        if payload.policy_id is not None or payload.expires_at is None:
            months = warranty_policy.months_for(s, pid)
            if payload.expected_warranty_months is not None and payload.expected_warranty_months != months:
                raise HTTPException(409, "Thời hạn bảo hành đã thay đổi. Hãy chọn lại linh kiện để tính lại ngày hết hạn.")
            period = warranty_policy.coverage(months, warranty_policy.local_day(payload.starts_at or order["updated_at"]))
            starts, expires = period["starts_at"].replace(tzinfo=None), period["expires_at"].replace(tzinfo=None)
            notes = warranty_policy.policy_snapshot(payload.policy_id or "standard", months, payload.notes)
        else:
            starts = payload.starts_at or order["updated_at"] or warranty_policy.coverage(1, warranty_policy.local_day())["starts_at"]
            starts = starts.astimezone(timezone.utc).replace(tzinfo=None) if starts.tzinfo else starts
            expires = payload.expires_at.astimezone(timezone.utc).replace(tzinfo=None) if payload.expires_at.tzinfo else payload.expires_at
            notes = payload.notes
        if expires <= starts:
            raise HTTPException(400, "Ngày hết hạn phải sau ngày bắt đầu.")
        occupied = set(pc_groups.occupied_units(s, item["id"]).values())
        unit = payload.unit_number
        if unit is None:
            unit = 1
            while unit in occupied:
                unit += 1
        if unit > item["quantity"] or unit in occupied:
            target_unit = payload.unit_number or 1
            existing = s.one(
                "SELECT * FROM dbo.Warranties WITH(UPDLOCK,HOLDLOCK) WHERE order_item_id=? AND unit_number=?",
                (item["id"], target_unit),
            )
            default_code = order_unit_code(item["id"], target_unit)
            if existing and existing["serial_number"] == default_code:
                serial = payload.serial_number or existing["serial_number"]
                if serial != existing["serial_number"] and s.scalar(
                    "SELECT COUNT(*) FROM dbo.Warranties WHERE serial_number=? AND id<>?",
                    (serial, existing["id"]),
                ):
                    raise HTTPException(409, "Mã định danh đã được cấp bảo hành.")
                update(
                    s,
                    "Warranties",
                    existing["id"],
                    {"serial_number": serial, "starts_at": starts, "expires_at": expires, "notes": notes},
                )
                return {
                    "success": True,
                    "warranty_id": str(existing["id"]),
                    "serial_number": serial,
                    "starts_at": starts.replace(tzinfo=timezone.utc),
                    "expires_at": expires.replace(tzinfo=timezone.utc),
                }
            raise HTTPException(409, "Đã cấp đủ số thẻ bảo hành cho sản phẩm trong đơn.")
        serial = payload.serial_number or order_unit_code(item["id"], unit)
        if s.scalar("SELECT COUNT(*) FROM dbo.Warranties WHERE serial_number=?", (serial,)):
            raise HTTPException(409, "Mã định danh đã được cấp bảo hành.")
        wid = s.insert("Warranties", {"order_item_id": item["id"], "serial_number": serial,
                       "starts_at": starts, "expires_at": expires, "notes": notes, "unit_number": unit,
                       "pc_code": item["pc_group_id"]})
    return {"success": True, "warranty_id": str(wid), "serial_number": serial,
            "starts_at": starts.replace(tzinfo=timezone.utc), "expires_at": expires.replace(tzinfo=timezone.utc)}


@router.get("/my-warranties")
def get_warranties(page: int = Query(1, ge=1, le=100000), limit: int = Query(20, ge=1, le=100),
                   search: str = Query("", max_length=150), status: Optional[ClaimStatus] = None, user=Depends(get_current_user)):
    return warranty.list_warranties(user, page, limit, search, status)


@router.post("/{warranty_id}/claims")
def create_claim(warranty_id: str, payload: CreateClaimRequest, tasks: BackgroundTasks, user=Depends(get_current_user)):
    cid, event = warranty.create_claim(warranty_id, payload.description, user)
    tasks.add_task(warranty.deliver_notification, cid, event)
    return {"success": True, "claim_id": str(cid)}


@router.post("/{warranty_id}/claims/with-images")
async def create_claim_with_images(warranty_id: str, tasks: BackgroundTasks,
                                  description: str = Form(..., min_length=3, max_length=10000),
                                  files: list[UploadFile] = File(default=[]), user=Depends(get_current_user)):
    try:
        if not 3 <= len(description.strip()) <= 10000:
            raise HTTPException(400, "Mô tả lỗi cần ít nhất 3 ký tự.")
        if len(files) > 4:
            raise HTTPException(400, "Mỗi yêu cầu được đính kèm tối đa 4 ảnh.")
        with db.session() as s:
            warranty.warranty_for_user(s, warranty_id, user)
        pictures = []
        for file in files:
            data = await file.read(5 * 1024 * 1024 + 1)
            if not data or len(data) > 5 * 1024 * 1024:
                raise HTTPException(400, "Mỗi ảnh cần có dung lượng từ 1 byte đến 5 MB.")
            pictures.append(await db.run(warranty.sanitize_picture, data))
        cid, event = await db.run(warranty.create_claim, warranty_id, description, user, pictures)
    finally:
        for file in files:
            await file.close()
    tasks.add_task(warranty.deliver_notification, cid, event)
    return {"success": True, "claim_id": str(cid)}


@router.get("/claims/{claim_id}/images/{filename}")
def claim_image(claim_id: str, filename: str, user=Depends(get_current_user)):
    path = warranty.evidence_path(claim_id, filename, user)
    return FileResponse(path, media_type="image/webp", headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


@router.put("/admin/claims/{claim_id}")
def update_claim(claim_id: str, payload: UpdateClaimRequest, tasks: BackgroundTasks, admin=Depends(require_admin)):
    cid, event = warranty.update_claim(claim_id, payload, admin)
    tasks.add_task(warranty.deliver_notification, cid, event)
    return {"success": True}


@router.post("/admin/claims/{claim_id}/notify")
def retry_notification(claim_id: str, tasks: BackgroundTasks, admin=Depends(require_admin)):
    if not config.SMTP_HOST or not config.SMTP_FROM:
        raise HTTPException(503, "Chưa cấu hình SMTP để gửi thông báo bảo hành.")
    with db.session() as s:
        row = resolve(s, "WarrantyClaims", claim_id)
        events = warranty.history(row)
        if not events:
            raise HTTPException(400, "Yêu cầu cũ chưa có lịch sử thông báo.")
        event = events[-1]
        if event["notification_status"] == "sent":
            raise HTTPException(409, "Thông báo mới nhất đã được gửi.")
    tasks.add_task(warranty.deliver_notification, row["id"], event["id"])
    return {"success": True, "message": "Đã yêu cầu gửi lại thông báo mới nhất."}
