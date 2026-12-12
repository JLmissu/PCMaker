from fastapi import APIRouter, Depends, HTTPException, Query
from app.api.dependencies import get_current_user,require_admin,require_staff
from app.database import dispatch, operations
from pydantic import BaseModel,Field
from typing import Literal, Optional
from app.database.store import store
from app.models.order_model import CreateOrderRequest,UpdateShippingStatusRequest
from app.services import vouchers
router=APIRouter(prefix="/api/orders",tags=["Orders & Shipping"])

class VoucherPreviewPayload(BaseModel):
    voucher_code: Optional[str] = Field(None, max_length=50)
    raw_subtotal: int = Field(ge=0, le=999999999999)
    item_count: int = Field(default=1, ge=0, le=10000)
    has_prebuilt_group: bool = False

@router.get("/vouchers/available")
def get_available_vouchers(
    raw_subtotal: int = Query(0, ge=0, le=999999999999),
    item_count: int = Query(1, ge=0, le=10000),
    has_prebuilt_group: bool = Query(False),
):
    dummy_items = [{"quantity": 1} for _ in range(max(0, min(item_count, 50)))]
    return {
        "success": True,
        "data": vouchers.list_available_vouchers(
            raw_subtotal=raw_subtotal,
            items=dummy_items,
            has_prebuilt_group=has_prebuilt_group,
        ),
    }

@router.post("/vouchers/preview")
def preview_voucher(payload: VoucherPreviewPayload):
    dummy_items = [{"quantity": 1} for _ in range(max(0, min(payload.item_count, 50)))]
    result = vouchers.evaluate_voucher(
        payload.voucher_code,
        raw_subtotal=payload.raw_subtotal,
        items=dummy_items,
        has_prebuilt_group=payload.has_prebuilt_group,
        raise_on_invalid=True,
    )
    return {"success": True, "data": result}

@router.post("/create")
def create_order(payload:CreateOrderRequest,user=Depends(get_current_user)):
    return {"success":True,"data":store.create_order(payload,user["user_id"])}

@router.post("/create-from-cart")
def create_order_from_cart(payload:CreateOrderRequest,user=Depends(get_current_user)):
    return {"success":True,"data":store.create_order(payload,user["user_id"],from_cart=True)}

@router.get("/user/my-orders")
def get_my_orders(user=Depends(get_current_user)):
    return {"success":True,"data":store.orders(user_id=user["user_id"])}

@router.get("/admin/all")
def get_all_orders_admin(admin=Depends(require_staff)):
    return {"success":True,"data":store.orders()}

@router.get("/{order_id}")
def get_order_detail(order_id:str,user=Depends(get_current_user)):
    order=store.orders(identifier=order_id)
    is_assigned_shipper = user["role"] == "shipper" and dispatch.is_assigned(order["_id"], user["user_id"])
    if order["user_id"]!=user["user_id"] and user["role"] not in ("admin","employee") and not is_assigned_shipper:
        raise HTTPException(403,"Không có quyền xem đơn hàng này!")
    return {"success":True,"data":order}

@router.put("/{order_id}/shipping-status")
def update_shipping(order_id:str,payload:UpdateShippingStatusRequest,user=Depends(get_current_user)):
    if user["role"] not in ("admin","employee","shipper"): raise HTTPException(403,"Không có quyền cập nhật giao hàng.")
    store.shipping(order_id,payload,user)
    return {"success":True,"message":"Cập nhật trạng thái giao hàng thành công!"}

class Assignment(BaseModel):
    shipper_id: str | None = Field(pattern=r"^[1-9][0-9]{0,18}$")
    expected_shipper_id: str | None = Field(pattern=r"^[1-9][0-9]{0,18}$")

class Refund(BaseModel):
    notes:str=Field(min_length=3,max_length=1000)

class DeliveryReport(BaseModel):
    outcome:Literal["delivered","returned"]
    notes:str=Field("",max_length=1000)

@router.post("/{order_id}/shipper/accept")
def accept_delivery(order_id:str,user=Depends(get_current_user)):
    if user["role"] != "shipper":
        raise HTTPException(403, "Chức năng này dành cho shipper.")
    order = store.orders(identifier=order_id)
    next_status = "picking" if order["shipping_status"] == "pending" else "shipping"
    store.shipping(order_id, UpdateShippingStatusRequest(shipping_status=next_status), user)
    return {"success":True,"shipping_status":next_status,"message":"Đã nhận giao đơn hàng!"}

@router.post("/{order_id}/shipper/report")
def report_delivery(order_id:str,payload:DeliveryReport,user=Depends(get_current_user)):
    if user["role"] != "shipper":
        raise HTTPException(403, "Chức năng này dành cho shipper.")
    store.shipping(order_id, UpdateShippingStatusRequest(shipping_status=payload.outcome), user)
    return {"success":True,"shipping_status":payload.outcome,"message":"Đã cập nhật kết quả giao hàng!"}

@router.get("/staff/dispatch")
def dispatch_overview(user=Depends(require_staff)):
    return {"data":dispatch.overview()}

@router.get("/shipper/my-deliveries")
def my_deliveries(user=Depends(get_current_user)):
    if user["role"]!="shipper": raise HTTPException(403,"Trang này dành cho shipper.")
    return {"data":dispatch.my_deliveries(user["user_id"])}

@router.put("/{order_id}/assign-shipper")
def assign(order_id:str,payload:Assignment,user=Depends(require_staff)):
    dispatch.assign(order_id, payload.shipper_id, payload.expected_shipper_id)
    return {"success":True}

@router.post("/{order_id}/cancel")
def cancel(order_id:str,user=Depends(get_current_user)):
    operations.cancel_order(order_id,user)
    return {"success":True}

@router.post("/{order_id}/refund")
def refund(order_id:str,payload:Refund,user=Depends(require_admin)):
    operations.refund_order(order_id,int(user["user_id"]))
    return {"success":True}
