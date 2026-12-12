from fastapi import APIRouter, HTTPException, Depends
from app.api.dependencies import require_admin
from app.database.store import store
from app.models.category_model import CategoryBase
router=APIRouter(prefix="/api/categories",tags=["Categories"])

@router.get("/")
def get_categories():
    return {"success":True,"data":store.categories()}

@router.get("/admin/all")
def get_admin_categories(admin=Depends(require_admin)):
    return {"success":True,"data":store.categories(include_inactive=True)}

@router.get("/{slug}")
def get_category_by_slug(slug:str):
    rows=store.categories(slug)
    if not rows: raise HTTPException(404,"Danh mục không tồn tại!")
    return {"success":True,"data":rows[0]}

@router.post("/admin/create")
def create_category(payload:CategoryBase,admin=Depends(require_admin)):
    return {"success":True,"category_id":store.save_category(payload.model_dump(exclude_none=True)),"message":"Tạo danh mục thành công!"}

@router.put("/admin/{category_id}")
def update_category(category_id:str,payload:CategoryBase,admin=Depends(require_admin)):
    store.save_category(payload.model_dump(exclude_unset=True,exclude_none=True),category_id)
    return {"success":True,"message":"Cập nhật danh mục thành công!"}

@router.delete("/admin/{category_id}")
def delete_category(category_id:str,admin=Depends(require_admin)):
    store.delete_category(category_id)
    return {"success":True,"message":"Đã xóa danh mục!"}
