from pydantic import BaseModel,Field,field_validator
from typing import Optional,Dict,Any,List
import json
import math
import re
from urllib.parse import urlparse
from app.database.vietnamese import REVERSE_SPECS,bo_dau

NUMERIC_SPECS={"tdp_watt","psu_wattage","ram_slots","sticks_per_kit","bus_speed_mhz","max_memory_speed_mhz","length_mm","height_mm","max_gpu_length_mm","max_cooler_height_mm","capacity_gb","cores","threads","m2_slots","recommended_psu_watt","performance_score"}
INTEGER_SPECS={"ram_slots","sticks_per_kit","cores","threads","m2_slots","warranty_months","performance_score"}


def validate_product_specs(value):
    """Validate canonical names before the SQL mapper translates keys."""
    if value is None:
        return value
    if not isinstance(value,dict):
        raise ValueError("Thông số cần là một đối tượng JSON.")
    normalized={}
    for key,item in value.items():
        if not isinstance(key,str) or not key.strip() or len(key)>100:
            raise ValueError("Tên thông số cần từ 1 đến 100 ký tự.")
        key=REVERSE_SPECS.get(bo_dau(key),bo_dau(key))
        if key in normalized:
            raise ValueError(f"Thông số {key} bị trùng tên hoặc bí danh.")
        if key in NUMERIC_SPECS:
            if type(item) not in (int,float) or not 0<=item<=2147483647 or not math.isfinite(item):
                raise ValueError(f"{key} cần là số hữu hạn không âm trong giới hạn cho phép.")
        if key in INTEGER_SPECS and (type(item) is not int or item<1):
            raise ValueError(f"{key} cần là số nguyên dương.")
        if key=="warranty_months" and item>120:
            raise ValueError("Thời hạn bảo hành cần từ 1 đến 120 tháng.")
        if key=="performance_score" and item>100:
            raise ValueError("Điểm hiệu năng cần từ 1 đến 100.")
        if key in {"socket","form_factor","interface"} and (not isinstance(item,str) or not item.strip()):
            raise ValueError(f"{key} cần là chuỗi không trống.")
        if key in {"supported_sockets","supported_form_factors","supported_cpu_skus","supported_storage_interfaces"} and (not isinstance(item,list) or not item or any(not isinstance(v,str) or not v.strip() for v in item)):
            raise ValueError(f"{key} cần là danh sách chuỗi không trống.")
        if key=="memory_type" and not (isinstance(item,str) and item.strip() or isinstance(item,list) and item and all(isinstance(v,str) and v.strip() for v in item)):
            raise ValueError("memory_type cần là chuỗi hoặc danh sách chuỗi không trống.")
        normalized[key]=item
    json.dumps(normalized,allow_nan=False)
    return normalized

class SpecsModel(BaseModel):
    socket:Optional[str]=None
    memory_type:Optional[Any]=None
    tdp_watt:Optional[int]=None
    form_factor:Optional[str]=None
    psu_wattage:Optional[int]=None

class ProductValidation(BaseModel):
    @field_validator("specs",check_fields=False)
    @classmethod
    def validate_specs(cls,value):
        return validate_product_specs(value)

    @field_validator("images",check_fields=False)
    @classmethod
    def validate_images(cls,value):
        if value and (len(value)>12 or any(not url or len(url)>2048 for url in value)):
            raise ValueError("URL ảnh cần từ 1 đến 2048 ký tự.")
        for url in value or []:
            parsed=urlparse(url)
            if not (parsed.scheme in ("https","http") and parsed.netloc and not parsed.username and not parsed.password) and not re.fullmatch(r"/media/products/[a-f0-9]{32}\.webp",url):
                raise ValueError("Ảnh cần URL HTTP/HTTPS hoặc ảnh được tải lên PCMaker.")
        return value

class ProductBase(ProductValidation):
    name:str=Field(min_length=1,max_length=300)
    slug:str=Field(min_length=1,max_length=250)
    category_slug:str=Field(min_length=1,max_length=150)
    sku:str=Field(min_length=1,max_length=100)
    brand:str=Field(min_length=1,max_length=100)
    best_price:int=Field(ge=0,le=99999999999999999)
    stock_quantity:int=Field(0,ge=0,le=2147483647)
    specs:Optional[Dict[str,Any]]=None
    images:List[str]=Field(default_factory=list)
    description:Optional[str]=None

class CreateProductRequest(ProductBase):
    pass

class UpdateStockRequest(BaseModel):
    stock_quantity:int=Field(ge=0,le=2147483647)

class UpdateProductRequest(ProductValidation):
    name:Optional[str]=Field(None,min_length=1,max_length=300)
    best_price:Optional[int]=Field(None,ge=0,le=99999999999999999)
    stock_quantity:Optional[int]=Field(None,ge=0,le=2147483647)
    specs:Optional[Dict[str,Any]]=None
    images:Optional[List[str]]=None
    description:Optional[str]=None
    brand:Optional[str]=Field(None,min_length=1,max_length=100)
