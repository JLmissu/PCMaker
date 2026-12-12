from fastapi import APIRouter, Depends
from app.api.dependencies import get_current_user
from app.database.store import store
from app.models.cart_model import AddToCartRequest, UpdateCartItemRequest
from pydantic import BaseModel, Field
from app.database.pc_groups import change_cart_group
router=APIRouter(prefix="/api/cart",tags=["Shopping Cart"])

class BundleQuantity(BaseModel):
    quantity: int = Field(strict=True, ge=1, le=20)

@router.put("/bundles/{key}")
def update_bundle(key: str, payload: BundleQuantity, user=Depends(get_current_user)):
    change_cart_group(user["user_id"], key, payload.quantity)
    return {"success": True}

@router.delete("/bundles/{key}")
def remove_bundle(key: str, user=Depends(get_current_user)):
    change_cart_group(user["user_id"], key, 0)
    return {"success": True}

@router.get("/")
def get_cart(user=Depends(get_current_user)):
    return {"success":True,"data":store.cart(user["user_id"])}

@router.post("/add")
def add_to_cart(payload:AddToCartRequest,user=Depends(get_current_user)):
    store.change_cart(user["user_id"],payload.product_id,payload.quantity,"add")
    return {"success":True,"message":"Đã thêm sản phẩm vào giỏ hàng!"}

@router.put("/update")
def update_cart_item(payload:UpdateCartItemRequest,user=Depends(get_current_user)):
    store.change_cart(user["user_id"],payload.product_id,payload.quantity,"update")
    return {"success":True,"message":"Đã cập nhật giỏ hàng!"}

@router.delete("/remove/{product_id}")
def remove_from_cart(product_id:str,user=Depends(get_current_user)):
    store.change_cart(user["user_id"],product_id,mode="remove")
    return {"success":True,"message":"Đã xóa sản phẩm khỏi giỏ hàng!"}

@router.delete("/clear")
def clear_cart(user=Depends(get_current_user)):
    store.change_cart(user["user_id"],mode="clear")
    return {"success":True,"message":"Đã xóa toàn bộ giỏ hàng!"}
