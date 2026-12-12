from fastapi import APIRouter,Depends
from app.api.dependencies import get_current_user,optional_user
from app.database.store import store
from app.models.review_model import CreateReviewRequest
router=APIRouter(prefix="/api/reviews",tags=["Reviews"])

@router.post("/")
def create_review(payload:CreateReviewRequest,user=Depends(get_current_user)):
    return {"success":True,"review_id":store.create_review(user["user_id"],payload),"message":"Đánh giá thành công!"}

@router.get("/product/{product_id}")
def get_product_reviews(product_id:str,user=Depends(optional_user)):
    return store.reviews(product_id,user_id=user["user_id"] if user else None)

@router.delete("/{review_id}")
def delete_review(review_id:str,user=Depends(get_current_user)):
    store.delete_review(review_id,user)
    return {"success":True,"message":"Đã xóa đánh giá!"}
