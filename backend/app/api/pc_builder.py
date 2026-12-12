from fastapi import APIRouter,Depends
from app.api.dependencies import get_current_user
from app.database.store import store
from app.models.pc_config_model import CheckCompatibilityRequest,SaveConfigRequest
router=APIRouter(prefix="/api/builder",tags=["PC Builder"])

@router.post("/check-compatibility")
def check_compatibility(payload:CheckCompatibilityRequest):
    return {"success":True,"data":store.assess_build(payload.items)["compatibility"]}

@router.post("/save-config")
def save_pc_config(payload:SaveConfigRequest,user=Depends(get_current_user)):
    return {"success":True,"config_id":store.save_config(user["user_id"],payload),"message":"Đã lưu cấu hình PC thành công!"}

@router.get("/my-configs")
def get_user_configs(user=Depends(get_current_user)):
    return {"success":True,"data":store.configs(user["user_id"])}
