from pydantic import BaseModel,Field,ConfigDict
from typing import Optional,List,Dict,Any
class SpecDefinition(BaseModel):
    model_config=ConfigDict(extra="allow")
    key:str=Field(min_length=1,max_length=100)
    label:str=Field(min_length=1,max_length=200)
    type:str=Field(min_length=1,max_length=30)
    filterable:bool=False
    is_compatibility_factor:bool=False

class CategoryBase(BaseModel):
    name:str=Field(min_length=1,max_length=200)
    slug:str=Field(min_length=1,max_length=150)
    icon:Optional[str]=Field(None,max_length=500)
    description:Optional[str]=None
    display_order:int=0
    is_active:bool=True
    type:Optional[str]=Field(None,max_length=50)
    required_in_build:bool=False
    allow_multiple:bool=False
    spec_template:Optional[List[SpecDefinition]]=None
class CategoryResponse(CategoryBase):
    id:str
