from fastapi import APIRouter, Depends, HTTPException
from app.api.dependencies import get_current_user
from app.database.store import store,resolve,update,utcnow
from app.database.connection import db
from app.models.user_model import UpdateProfileRequest,ChangePasswordRequest
from app.api.auth import hash_password,verify_password
router=APIRouter(prefix="/api/users",tags=["Users"])

@router.get("/profile")
def get_profile(user=Depends(get_current_user)):
    return {"success":True,"data":store.user(user["user_id"])}

@router.put("/profile")
def update_profile(payload:UpdateProfileRequest,user=Depends(get_current_user)):
    values=payload.model_dump(exclude_unset=True)
    if not values: raise HTTPException(400,"Không có dữ liệu cập nhật!")
    values={k:v for k,v in values.items() if v is not None or k in ("phone_number","default_shipping_address")}
    store.update_user(user["user_id"],values)
    return {"success":True,"message":"Cập nhật thông tin thành công!"}

@router.put("/change-password")
def change_password(payload:ChangePasswordRequest,user=Depends(get_current_user)):
    new_hash=hash_password(payload.new_password)
    with db.session() as s:
        row=resolve(s,"Users",user["user_id"],True)
        if not verify_password(payload.old_password,row["password_hash"]): raise HTTPException(400,"Mật khẩu cũ không đúng!")
        update(s,"Users",row["id"],{"password_hash":new_hash,"token_version":row["token_version"]+1,"updated_at":utcnow()})
    return {"success":True,"message":"Đổi mật khẩu thành công!"}
