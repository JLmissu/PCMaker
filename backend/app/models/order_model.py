from pydantic import BaseModel,Field,field_validator
from typing import List,Optional,Literal
from app.models.phone_number import PhoneNumber
class ShippingAddress(BaseModel):
    full_name:str=Field(min_length=1,max_length=200)
    phone_number:PhoneNumber
    address_line:str=Field(min_length=1,max_length=500)
    ward:str=Field(min_length=1,max_length=150)
    district:str=Field(min_length=1,max_length=150)
    province:str=Field(min_length=1,max_length=150)
class OrderItem(BaseModel):
    product_id:str
    product_name:str=""
    sku:str=""
    price:int=0
    quantity:int=Field(gt=0,le=2147483647)
class CreateOrderRequest(BaseModel):
    user_id:Optional[str]="guest"
    items:List[OrderItem]=Field(default_factory=list)
    shipping_address:ShippingAddress
    payment_method:Literal["COD","BANK_TRANSFER"]="COD"
    shipping_provider:str=Field("GHTK",min_length=1,max_length=50)
    voucher_code:Optional[str]=Field(None,max_length=50)
    @field_validator("payment_method",mode="before")
    @classmethod
    def merge_legacy_vietqr(cls,value):
        return "BANK_TRANSFER" if value=="VIETQR" else value
class UpdateShippingStatusRequest(BaseModel):
    shipping_status:Literal["pending","picking","shipping","delivered","returned","cancelled"]
    tracking_code:Optional[str]=Field(None,max_length=100)
    notes:Optional[str]=Field(None,max_length=1000)
