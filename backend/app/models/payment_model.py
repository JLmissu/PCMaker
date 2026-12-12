from pydantic import BaseModel,Field,field_validator
from typing import Literal
class ConfirmPaymentRequest(BaseModel):
    order_code:str=Field(min_length=1,max_length=60)
    transaction_id:str|None=Field(default=None,min_length=1,max_length=150)
    payment_method:Literal["COD","BANK_TRANSFER","VIETQR","VNPAY","MOMO"]
    confirmed_received:bool=Field(default=False,strict=True)

    @field_validator("transaction_id",mode="before")
    @classmethod
    def normalize_transaction(cls,value):
        return (value.strip() or None) if isinstance(value,str) else value
