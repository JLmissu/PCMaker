"""Public PC bundles reference live inventory; a bundle never duplicates stock."""
import hashlib
import json
import re
import uuid
from pathlib import Path
from threading import Lock
from fastapi import HTTPException
from app.database.connection import db
from app.database import embedded, pc_groups
from app.database.store import cart_doc, category_rules, document, product_doc, resolve, store, update, utcnow
from app.services.compatibility import HardwareCompatibilityChecker


VISIBILITY_FILE = Path(__file__).resolve().parents[2] / ".prebuilt-visibility.json"
_visibility_lock = Lock()


def hidden_bundles():
    try:
        return set(json.loads(VISIBILITY_FILE.read_text(encoding="utf-8")))
    except FileNotFoundError:
        return set()


def set_bundle_visibility(bundle_id, visible):
    with _visibility_lock:
        ids = hidden_bundles()
        if visible:
            ids.discard(bundle_id)
        else:
            ids.add(bundle_id)
        pending = VISIBILITY_FILE.with_suffix(".tmp")
        pending.write_text(json.dumps(sorted(ids)), encoding="utf-8")
        pending.replace(VISIBILITY_FILE)


def illustration_signature(parts):
    """Bind generated artwork to model/spec choices, excluding live prices/stock and non-visual metadata."""
    ignored_specs = {"warranty_months", "performance_score"}
    subject = sorted(
        [
            {
                "sku": p["sku"],
                "name": p["name"],
                "quantity": p["quantity"],
                "specs": {k: v for k, v in (p.get("specs") or {}).items() if k not in ignored_specs},
            }
            for p in parts
        ],
        key=lambda p: p["sku"],
    )
    return hashlib.sha256(json.dumps(subject, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()[:16]


def bundle_images(bundle):
    if bundle.get("image_url"):
        return [bundle["image_url"]]
    return next((part.get("images", []) for part in bundle["items"] if part.get("category_slug") == "case"), [])


def bundle_doc(s, row, visible=None):
    result = document(row)
    if visible is None:
        visible = row["id"] not in hidden_bundles()
    result.update(name=row["config_name"], display_order=row["id"], is_active=visible)
    parts = []
    for item in embedded.read(row, "components_json"):
        product = resolve(s, "Products", item["product_id"])
        category = resolve(s, "Categories", product["category_id"])
        parts.append({**product_doc(s, product, False), "quantity": item["quantity"], "category_active": bool(category["is_active"])})
    categories = category_rules(s)
    compatibility = HardwareCompatibilityChecker.check_build(parts, categories)
    result.update(items=parts, total_price=sum(p["best_price"] * p["quantity"] for p in parts), compatibility=compatibility,
                  available=bool(parts) and result["is_active"] and compatibility["status"] in {"compatible", "warning"}
                  and all(p["is_active"] and p["category_active"] and p["stock_quantity"] >= p["quantity"] for p in parts))
    image=result.get("image_url")
    result["image_kind"]="custom" if image else None
    if image and image.startswith("/media/prebuilts/"):
        expected=f"/media/prebuilts/{row['slug']}-{illustration_signature(parts)}"
        if re.fullmatch(re.escape(expected)+r"\.(?:png|webp|jpg)",image):
            result["image_kind"]="ai"
        else:
            # An admin changed the referenced parts; use the current case photo
            # until a new illustration is prepared for the new configuration.
            result["image_url"]=None
            result["image_kind"]=None
    return result


def get_bundle(s, slug, admin=False, lock=False):
    hint = " WITH (UPDLOCK,HOLDLOCK)" if lock else ""
    row = s.one(f"SELECT * FROM dbo.PCConfigs{hint} WHERE config_kind='build_san' AND slug=?", (slug,))
    if not row or (not admin and row["id"] in hidden_bundles()):
        raise HTTPException(404, "Không tìm thấy cấu hình PC build sẵn.")
    return row


def list_bundles(admin=False):
    with db.session() as s:
        rows = s.all("SELECT * FROM dbo.PCConfigs WHERE config_kind='build_san' ORDER BY id")
        hidden = set() if admin else hidden_bundles()
        return [bundle_doc(s, row) for row in rows if row["id"] not in hidden]


def detail_bundle(slug):
    with db.session() as s:
        return bundle_doc(s, get_bundle(s, slug))


def save_bundle(payload, slug=None):
    with db.session() as s:
        data = payload.model_dump(exclude={"items", "display_order", "is_active"})
        data["config_name"] = data.pop("name")
        data["config_kind"] = "build_san"
        parts = store._build_parts(s, [item.model_dump() for item in payload.items])
        categories = category_rules(s)
        check = HardwareCompatibilityChecker.check_build(parts, categories)
        if check["status"] in {"incompatible", "incomplete"}:
            raise HTTPException(400, "Cấu hình cần đầy đủ linh kiện và tương thích: " + "; ".join(i["message"] for i in check["issues"]))
        if any(not resolve(s, "Categories", p["category_id"])["is_active"] for p in parts):
            raise HTTPException(400, "Danh mục của linh kiện đã ngừng hoạt động.")
        data.update(total_price=sum(p["best_price"] * p["quantity"] for p in parts),
                    compatibility_status=check["status"])
        if slug:
            row = get_bundle(s, slug, admin=True, lock=True)
            bid = row["id"]
            data["updated_at"] = utcnow()
            update(s, "PCConfigs", bid, data)
        else:
            bid = s.insert("PCConfigs", data)
        embedded.write(s, bid, "components_json", [
            {"product_id": int(part["_id"]), "quantity": part["quantity"]} for part in parts
        ])
        embedded.write(s, bid, "issues_json", check["issues"])
        result = bundle_doc(s, resolve(s, "PCConfigs", bid), visible=payload.is_active)
    if (bid not in hidden_bundles()) != payload.is_active:
        set_bundle_visibility(bid, payload.is_active)
    return result


def hide_bundle(slug):
    with db.session() as s:
        row = get_bundle(s, slug, admin=True)
    set_bundle_visibility(row["id"], False)


def add_bundle_to_cart(user_id, slug):
    with db.session() as s:
        uid = resolve(s, "Users", user_id, True)["id"]
        row = get_bundle(s, slug, lock=True)
        selected = sorted(embedded.read(row, "components_json"), key=lambda item: int(item["product_id"]))
        # Match order creation's ascending product locks; no partial cart writes.
        for item in selected:
            resolve(s, "Products", item["product_id"], True)
        bundle = bundle_doc(s, row)
        if not bundle["available"]:
            raise HTTPException(409, "Cấu hình thiếu hàng hoặc chưa xác nhận tương thích. Hãy tùy chỉnh linh kiện.")
        cart = s.one("SELECT * FROM dbo.Carts WHERE user_id=?", (uid,))
        groups = pc_groups.read(cart or {})
        if sum(group["quantity"] for group in groups) >= 50:
            raise HTTPException(400, "Giỏ hàng hỗ trợ tối đa 50 bộ PC.")
        cid = cart["id"] if cart else s.insert("Carts", {"user_id": uid})
        lines = pc_groups.cart_quantities(cart or {})
        for part in bundle["items"]:
            pid = int(part["_id"])
            quantity = part["quantity"] + lines.get(pid, 0)
            if quantity > min(part["stock_quantity"], 2147483647):
                raise HTTPException(409, f"{part['name']} không đủ hàng cho số lượng trong giỏ.")
            lines[pid] = quantity
        pc_groups.write_cart_quantities(s, cid, lines)
        signature = illustration_signature(bundle["items"])
        group = next((g for g in groups if g["slug"] == slug and g["signature"] == signature), None)
        if group:
            if group["quantity"] >= 20:
                raise HTTPException(400, "Mỗi cấu hình hỗ trợ tối đa 20 bộ trong giỏ.")
            group["quantity"] += 1
        else:
            groups.append({"key": uuid.uuid4().hex, "slug": slug, "signature": signature, "name": bundle["name"],
                           "quantity": 1, "images": bundle_images(bundle),
                           "items": [{"product_id": p["_id"], "quantity": p["quantity"]} for p in bundle["items"]]})
        update(s, "Carts", cid, {"updated_at": utcnow(), "pc_groups_json": json.dumps(groups, ensure_ascii=False)})
        return cart_doc(s, uid)
