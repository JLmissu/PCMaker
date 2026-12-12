from typing import Literal
import re
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, HttpUrl, field_validator
from app.api.dependencies import get_current_user, require_admin
from app.database import prebuilts

class ConfigItem(BaseModel):
    product_id: str
    quantity: int = Field(default=1, strict=True, ge=1, le=2147483647)


class PrebuiltRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    slug: str = Field(min_length=1, max_length=150, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    tag: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=2000)
    tone: Literal["purple", "green", "blue", "orange"] = "purple"
    image_url: str | None = Field(default=None, max_length=2048)
    display_order: int = Field(default=0, ge=0, le=2147483647)
    is_active: bool = True
    items: list[ConfigItem] = Field(min_length=1, max_length=50)

    # Keep URLs portable and prevent executable schemes in rendered images.
    @field_validator("image_url")
    @classmethod
    def validate_image(cls, value):
        if value and re.fullmatch(r"/media/prebuilts/[a-z0-9]+(?:-[a-z0-9]+)*-[a-f0-9]{16}\.(?:png|webp|jpg)",value):
            return value
        return str(HttpUrl(value)) if value else None


router = APIRouter(prefix="/api/prebuilts", tags=["PC build sẵn"])

@router.get("/admin/all")
def all_bundles(user=Depends(require_admin)):
    return {"success": True, "data": prebuilts.list_bundles(admin=True)}

@router.post("/admin/create")
def create(payload: PrebuiltRequest, user=Depends(require_admin)):
    return {"success": True, "data": prebuilts.save_bundle(payload)}

@router.put("/admin/{slug}")
def edit(slug: str, payload: PrebuiltRequest, user=Depends(require_admin)):
    return {"success": True, "data": prebuilts.save_bundle(payload, slug)}

@router.delete("/admin/{slug}")
def hide(slug: str, user=Depends(require_admin)):
    prebuilts.hide_bundle(slug)
    return {"success": True}

@router.get("/")
def listing():
    return {"success": True, "data": prebuilts.list_bundles()}

@router.get("/{slug}")
def detail(slug: str):
    return {"success": True, "data": prebuilts.detail_bundle(slug)}

@router.post("/{slug}/cart")
def add_cart(slug: str, user=Depends(get_current_user)):
    return {"success": True, "data": prebuilts.add_bundle_to_cart(user["user_id"], slug)}
