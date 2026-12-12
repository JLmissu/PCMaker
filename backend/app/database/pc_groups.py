"""PC invoice groups; the existing component rows own prices and stock."""
import json
from collections import Counter
from fastapi import HTTPException
from app.database import embedded


def read(row):
    return json.loads(row.get("pc_groups_json") or "[]")


def cart_quantities(cart):
    return {int(row["product_id"]): row["quantity"] for row in embedded.read(cart, "cart_items_json")}


def set_cart_quantity(quantities, product_id, quantity):
    if quantity:
        quantities[product_id] = quantity
    else:
        quantities.pop(product_id, None)


def write_cart_quantities(session, cart_id, quantities):
    embedded.write(session, cart_id, "cart_items_json", [
        {"product_id": pid, "quantity": count} for pid, count in quantities.items()
    ])


def reserved(groups):
    counts = Counter()
    for group in groups:
        for part in group["items"]:
            counts[int(part["product_id"])] += part["quantity"] * group["quantity"]
    return counts


def cart_lines(items, groups):
    products = {str(p["product_id"]): p for p in items}
    allocated = reserved(groups)
    lines = []
    for group in groups:
        parts = [{**products[str(p["product_id"])], "quantity": p["quantity"]} for p in group["items"]]
        lines.append({"key": group["key"], "kind": "prebuilt", "name": "Bộ PC " + group["name"],
                      "sku": group["slug"], "quantity": group["quantity"], "items": parts,
                      "price": sum(p["price"] * p["quantity"] for p in parts), "images": group.get("images", [])})
    for item in items:
        quantity = item["quantity"] - allocated[int(item["product_id"])]
        if quantity < 0:
            raise HTTPException(409, "Giỏ hàng không khớp cấu hình PC. Hãy xóa và thêm lại bộ PC.")
        if quantity:
            lines.append({**item, "quantity": quantity, "key": item["product_id"], "kind": "component"})
    return lines


def freeze(groups, order_id):
    """Allocate stable unit ranges so two PCs sharing a SKU remain distinct."""
    offsets = Counter()
    result = []
    for group in groups:
        for _ in range(group["quantity"]):
            parts = []
            for part in group["items"]:
                pid = part["product_id"]
                parts.append({**part, "unit_start": offsets[pid] + 1})
                offsets[pid] += part["quantity"]
            result.append({"pc_code": f"PCMK-PC-{order_id:08d}-{len(result) + 1:03d}",
                           "name": group["name"], "slug": group["slug"], "images": group.get("images", []), "items": parts})
    return result


def order_snapshots(items, groups, order_id):
    """Split stock totals into one order line per product and PC group."""
    products = {int(item["product_id"]): item for item in items}
    used = Counter()
    for group in freeze(groups, order_id):
        for part in group["items"]:
            pid = int(part["product_id"])
            used[pid] += part["quantity"]
            if pid not in products or used[pid] > products[pid]["quantity"]:
                raise HTTPException(409, "Giỏ hàng không khớp cấu hình PC.")
            yield {**products[pid], "quantity":part["quantity"], "pc_group_id":group["pc_code"],
                   "pc_group_name":group["name"], "pc_group_quantity":1}
    for pid, item in products.items():
        if item["quantity"] > used[pid]:
            yield {**item, "quantity":item["quantity"] - used[pid]}


def order_lines(items):
    lines = []
    groups = {}
    for item in items:
        group_id = item.get("pc_group_id")
        if not group_id:
            lines.append({**item, "kind": "component"})
            continue
        if group_id not in groups:
            group = {"kind": "prebuilt", "product_name": "Bộ PC " + item["pc_group_name"],
                     "pc_code": group_id, "quantity": item["pc_group_quantity"], "price": 0, "items": [], "images": []}
            groups[group_id] = group
            lines.append(group)
        group = groups[group_id]
        group["items"].append({**item, "pc_code": group_id})
        group["price"] += item["price"] * item["quantity"]
        if item["category_slug"] == "case":
            group["images"] = item["images"]
    return lines


def occupied_units(session, order_item_id):
    rows = session.all("SELECT id,unit_number FROM dbo.Warranties WHERE order_item_id=? ORDER BY id", (order_item_id,))
    legacy = 0
    used = {}
    for row in rows:
        if row["unit_number"] is None:
            legacy += 1
        used[row["id"]] = row["unit_number"] or legacy
    return used


def change_cart_group(user_id, key, quantity):
    from app.database.connection import db
    from app.database.store import resolve, update, encode, utcnow
    with db.session() as s:
        uid = resolve(s, "Users", user_id, True)["id"]
        cart = s.one("SELECT * FROM dbo.Carts WHERE user_id=?", (uid,))
        groups = read(cart or {})
        group = next((g for g in groups if g["key"] == key), None)
        if not group:
            raise HTTPException(404, "Bộ PC không có trong giỏ của bạn.")
        if sum(g["quantity"] for g in groups) - group["quantity"] + quantity > 50:
            raise HTTPException(400, "Giỏ hàng hỗ trợ tối đa 50 bộ PC.")
        lines = cart_quantities(cart)
        for part in sorted(group["items"], key=lambda p: int(p["product_id"])):
            product = resolve(s, "Products", part["product_id"], True)
            current = lines.get(product["id"], 0)
            if current < group["quantity"] * part["quantity"]:
                raise HTTPException(409, "Giỏ hàng không khớp cấu hình PC. Hãy xóa và thêm lại giỏ hàng.")
            count = current + (quantity - group["quantity"]) * part["quantity"]
            if quantity > group["quantity"] and (not product["is_active"] or count > min(product["stock_quantity"], 2147483647)):
                raise HTTPException(409, "Linh kiện không đủ hàng cho số bộ PC trong giỏ.")
            set_cart_quantity(lines, product["id"], count)
        write_cart_quantities(s, cart["id"], lines)
        group["quantity"] = quantity
        update(s, "Carts", cart["id"], {"pc_groups_json": encode([g for g in groups if g["quantity"]]), "updated_at": utcnow()})
