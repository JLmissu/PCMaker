from fastapi import APIRouter,Depends,HTTPException
from app.api.dependencies import get_current_user,require_admin
from app.database.store import store,resolve
from app.models.payment_model import ConfirmPaymentRequest
from app.services.bank_transfer import payment_options,instructions
from app.database.connection import db
router=APIRouter(prefix="/api/payments",tags=["Payments"])

@router.get("/options")
def available_payment_options():
    return {"data":payment_options()}

@router.get("/order/{order_id}/instructions")
def order_payment_instructions(order_id:str,user=Depends(get_current_user)):
    with db.session() as s:
        order=resolve(s,"Orders",order_id)
        if str(order["user_id"])!=user["user_id"] and user["role"]!="admin":
            raise HTTPException(403,"Không có quyền xem thông tin thanh toán của đơn hàng này.")
        return {"data":instructions(order)}

@router.post("/confirm-callback")
def confirm_payment(payload:ConfirmPaymentRequest,admin=Depends(require_admin)):
    """Manual receipt verification by an admin; QuickLink has no payment webhook."""
    result=store.confirm_payment(payload,int(admin["user_id"]))
    return {"success":True,"message":"Đã ghi nhận tiền sau đối soát thủ công.","data":result}

@router.get("/history")
def get_payment_history(user=Depends(get_current_user)):
    return {"success":True,"data":store.payments(user["user_id"])}

@router.get("/admin/all")
def get_all_payments(admin=Depends(require_admin)):
    return {"success":True,"data":store.payments()}
