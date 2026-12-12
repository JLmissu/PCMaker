from pydantic import BaseModel,Field
from typing import List,Dict,Any,Optional
class CheckCompatibilityRequest(BaseModel):
    items:List[Dict[str,Any]]
class SaveConfigRequest(BaseModel):
    user_id:Optional[str]="guest"
    config_name:str=Field(min_length=1,max_length=200)
    items:List[Dict[str,Any]]=Field(min_length=1)
    total_price:int=0
