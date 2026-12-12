from pydantic import BaseModel,EmailStr,Field
from typing import Optional
from app.models.order_model import ShippingAddress
from app.models.phone_number import OptionalPhoneNumber
class UserRegister(BaseModel):
    full_name:str=Field(min_length=1,max_length=200)
    email:EmailStr=Field(max_length=254)
    password:str=Field(min_length=8)
    phone_number:OptionalPhoneNumber=None
class UserLogin(BaseModel):
    email:EmailStr
    password:str
class UpdateProfileRequest(BaseModel):
    full_name:Optional[str]=Field(None,min_length=1,max_length=200)
    phone_number:OptionalPhoneNumber=None
    default_shipping_address:Optional[ShippingAddress]=None
class ChangePasswordRequest(BaseModel):
    old_password:str
    new_password:str=Field(min_length=8)
