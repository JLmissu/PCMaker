from pydantic import BaseModel,Field
from typing import Optional
class CreateReviewRequest(BaseModel):
    product_id:str
    rating:int=Field(ge=1,le=5)
    comment:Optional[str]=None
