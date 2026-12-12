from pydantic import BaseModel,Field
from typing import List,Optional
class CartItem(BaseModel):
    product_id:str
    name:str
    sku:str
    price:int
    quantity:int=Field(gt=0)
    category_slug:Optional[str]=""
class AddToCartRequest(BaseModel):
    product_id:str
    quantity:int=Field(1,gt=0,le=2147483647)
class UpdateCartItemRequest(BaseModel):
    product_id:str
    quantity:int=Field(ge=0,le=2147483647)
class CartResponse(BaseModel):
    user_id:str
    items:List[CartItem]
    total_price:int
