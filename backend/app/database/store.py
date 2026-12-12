"""Parameterized SQL repositories using SQL Server identity keys."""
import json
import uuid
from datetime import datetime, timezone
from fastapi import HTTPException
from app.database.connection import db
from app.database import embedded, pc_groups


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def encode(value):
    return json.dumps(value, ensure_ascii=False, default=str)


def public_id(row):
    return str(row["id"])


def order_unit_code(order_item_id, unit_number):
    """Stable internal reference for each unit sold on an immutable order line."""
    return f"PCMK-LK-{int(order_item_id):08d}-{int(unit_number):03d}"


def document(row):
    result = dict(row)
    result["_id"] = public_id(row)
    result.pop("id", None)
    for key in embedded.PRIVATE_FIELDS:
        result.pop(key, None)
    return result


def resolve(s, table, identifier, lock=False):
    value = str(identifier)
    hint = " WITH (UPDLOCK,HOLDLOCK)" if lock else ""
    if 1 <= len(value) <= 19 and value.isascii() and value.isdigit() and 0 < int(value) <= 9223372036854775807:
        row = s.one(f"SELECT * FROM dbo.[{table}]{hint} WHERE id=?", (int(value),))
    else:
        raise HTTPException(400, "ID phải là khóa số nguyên dương của SQL Server.")
    if not row:
        raise HTTPException(404, "Không tìm thấy dữ liệu.")
    return row


def update(s, table, identifier, values):
    if values:
        assignments = ",".join(f"[{key}]=?" for key in values)
        s.execute(f"UPDATE dbo.[{table}] SET {assignments} WHERE id=?", (*values.values(), identifier))


def category_rules(s):
    rows = s.all("SELECT slug,name,required_in_build FROM dbo.Categories ORDER BY id")
    return [{**row, "allow_multiple": row["slug"] in {"ram", "ssd"}} for row in rows]


def category_doc(s, row):
    result = document(row)
    result.update(display_order=row["id"], allow_multiple=row["slug"] in {"ram", "ssd"})
    result["spec_template"] = [json.loads(r["metadata_json"]) for r in embedded.read(row,"spec_template_json")]
    return result


def product_doc(s, row, history=True, *, specs_map=None, review_map=None):
    result = document(row)
    result["in_stock"] = bool(row["in_stock"])
    if "category_slug" not in result:
        result["category_slug"] = s.scalar("SELECT slug FROM dbo.Categories WHERE id=?", (row["category_id"],))
    pid = row["id"]
    if specs_map is not None:
        result["specs"] = dict(specs_map.get(pid, {}))
    else:
        result["specs"] = {r["spec_key"]: json.loads(r["value_json"])["value"] for r in s.all(
            "SELECT spec_key,value_json FROM dbo.ProductSpecs WHERE product_id=?", (pid,))}
    result["images"] = [r["url"] for r in embedded.read(row,"images_json")]
    result["sources"] = [json.loads(r["metadata_json"]) if r["metadata_json"] else {"name":r["name"], "url":r["url"]}
                         for r in embedded.read(row,"sources_json")]
    if history:
        result["price_history"] = [
            {key: entry[key] for key in ("price", "source", "recorded_at", "is_simulated")}
            for entry in sorted(embedded.read(row, "price_history_json"), key=lambda r: (r["recorded_at"], r["id"]))
        ]
    if review_map is not None:
        review_stats = review_map.get(pid) or {"average_rating": 0, "total_reviews": 0}
    else:
        review_stats = s.one(
            "SELECT COALESCE(AVG(CAST(rating AS FLOAT)),0) AS average_rating,COUNT(*) AS total_reviews FROM dbo.Reviews WHERE product_id=?",
            (pid,),
        )
    result["average_rating"] = round(float(review_stats["average_rating"] or 0), 1)
    result["review_count"] = int(review_stats["total_reviews"] or 0)
    return result


def product_docs(s, rows, history=True):
    """Batch-hydrate product rows with 2 SQL queries (ProductSpecs + Reviews) instead of 2*N."""
    if not rows:
        return []
    pids = [int(row["id"]) for row in rows]
    placeholders = ",".join("?" for _ in pids)
    specs_map = {}
    for r in s.all(f"SELECT product_id,spec_key,value_json FROM dbo.ProductSpecs WHERE product_id IN ({placeholders})", tuple(pids)):
        specs_map.setdefault(r["product_id"], {})[r["spec_key"]] = json.loads(r["value_json"])["value"]
    review_map = {
        r["product_id"]: r
        for r in s.all(
            f"SELECT product_id,COALESCE(AVG(CAST(rating AS FLOAT)),0) AS average_rating,COUNT(*) AS total_reviews FROM dbo.Reviews WHERE product_id IN ({placeholders}) GROUP BY product_id",
            tuple(pids),
        )
    }
    return [product_doc(s, row, history, specs_map=specs_map, review_map=review_map) for row in rows]


def replace_specs(s, pid, specs):
    s.execute("DELETE FROM dbo.ProductSpecs WHERE product_id=?", (pid,))
    for key, value in (specs or {}).items():
        s.execute("INSERT dbo.ProductSpecs(product_id,spec_key,value_json) VALUES(?,?,?)", (pid, key, encode({"value":value})))


def replace_images(s, pid, images):
    embedded.write(s,pid,"images_json",[{"url":url,"display_order":position} for position,url in enumerate(images or [])])


def replace_category_specs(s, cid, definitions):
    from app.database.vietnamese import encode_value
    keys=[encode_value("spec_key",item["key"]).casefold().rstrip() for item in definitions]
    if len(keys)!=len(set(keys)):
        raise HTTPException(409,"Thông số danh mục không được trùng khóa.")
    embedded.write(s,cid,"spec_template_json",[{"spec_key":item["key"], "label":item["label"],
          "value_type":item["type"], "filterable":item.get("filterable",False),
          "is_compatibility_factor":item.get("is_compatibility_factor",False), "display_order":position, "metadata_json":encode(item)}
          for position,item in enumerate(definitions)])


def user_doc(row):
    result = document(row)
    result.pop("password_hash", None)
    result.pop("token_version", None)
    if result.get("default_shipping_address"):
        result["default_shipping_address"] = json.loads(result["default_shipping_address"])
    return result


def cart_doc(s, uid):
    cart = s.one("SELECT * FROM dbo.Carts WHERE user_id=?", (uid,))
    result = document(cart) if cart else {}
    result["user_id"] = str(uid)
    items = []
    for line in embedded.read(cart or {}, "cart_items_json"):
        product = s.one("""SELECT p.id,p.name,p.sku,p.best_price AS price,c.slug AS category_slug
            FROM dbo.Products p JOIN dbo.Categories c ON c.id=p.category_id WHERE p.id=?""", (line["product_id"],))
        if product is None:
            raise HTTPException(409, "Giỏ hàng chứa linh kiện không còn tồn tại.")
        pid = product.pop("id")
        items.append({**product, "product_id": str(pid), "quantity": line["quantity"]})
    result["items"] = items
    result["total_price"] = sum(i["price"] * i["quantity"] for i in items)
    result["lines"] = pc_groups.cart_lines(items, pc_groups.read(cart or {}))
    return result


def order_doc(s, row):
    result = document(row)
    result["user_id"] = str(row["user_id"]) if row["user_id"] is not None else "guest"
    result["items"] = s.all("""SELECT p.id,p.images_json,c.slug AS category_slug,
        i.id AS order_item_id,i.product_name,i.sku,i.price,i.quantity,
        i.pc_group_id,i.pc_group_name,i.pc_group_quantity
        FROM dbo.OrderItems i JOIN dbo.Products p ON p.id=i.product_id
        JOIN dbo.Categories c ON c.id=p.category_id WHERE i.order_id=? ORDER BY i.id""", (row["id"],))
    for item in result["items"]:
        item["product_id"] = public_id(item); item.pop("id")
        item["internal_code_start"] = order_unit_code(item["order_item_id"], 1)
        item["internal_code_end"] = order_unit_code(item["order_item_id"], item["quantity"])
        item["images"] = [image["url"] for image in embedded.read(item,"images_json") if image.get("url")]
        item.pop("images_json",None)
    result["shipping_address"] = (
        {"full_name": row["recipient_full_name"], "phone_number": row["recipient_phone_number"],
         "address_line": row["recipient_address_line"], "ward": "", "district": "", "province": ""}
        if row.get("recipient_full_name") is not None else None
    )
    result["display_items"] = pc_groups.order_lines(result["items"])
    from app.services import vouchers
    raw_subtotal = sum(int(item["price"]) * int(item["quantity"]) for item in result["items"])
    sale_notes = s.scalar("SELECT notes FROM dbo.StockDocuments WHERE order_id=? AND movement_type='sale'", (row["id"],))
    voucher_meta = vouchers.decode_sale_note(sale_notes)
    result["raw_subtotal"] = voucher_meta["raw_subtotal"] if voucher_meta else raw_subtotal
    result["discount_amount"] = voucher_meta["discount_amount"] if voucher_meta else max(0, int(raw_subtotal - row["subtotal"]))
    result["voucher_code"] = voucher_meta["voucher_code"] if voucher_meta else None
    warranties = s.all(
        """SELECT w.id,w.order_item_id,w.serial_number,w.starts_at,w.expires_at,
           w.status,w.unit_number,w.pc_code,i.product_name,i.sku
           FROM dbo.Warranties w JOIN dbo.OrderItems i ON i.id=w.order_item_id
           WHERE i.order_id=? ORDER BY w.id""",
        (row["id"],),
    )
    for w in warranties:
        w["warranty_id"] = str(w.pop("id"))
        w["order_item_id"] = str(w["order_item_id"])
    result["warranties"] = warranties
    result["shipper"] = None
    result["shipping_history"] = []
    result["delivered_at"] = row["updated_at"] if row["shipping_status"] == "delivered" else None
    return result


VALID_STATUS_TRANSITIONS = {"pending":["picking","cancelled"], "picking":["shipping","cancelled"],
    "shipping":["delivered","returned"], "delivered":[], "returned":[], "cancelled":[]}

def order_payment(order):
    return {
        **order, "order_id": order["id"], "amount": order["total_amount"],
        "status": order["payment_status"],
    }


def payment_receipt_code(payment):
    """Stable internal receipt identifier; never represents a bank-issued ID."""
    return f"PCMK-PT-{payment['id']:06d}"


def payment_confirmation_block_reason(order,payment):
    if order["shipping_status"] in ("cancelled","returned") or order["payment_status"] in ("cancelled","refunded"):
        return "Đơn hàng không còn nhận thanh toán."
    if payment["status"]!="pending" or order["payment_status"]!="pending":
        return "Đơn hàng không còn chờ thanh toán."
    if payment["amount"]!=order["total_amount"]:
        return "Số tiền thanh toán không khớp tổng tiền đơn hàng."
    if payment["payment_method"]=="COD":
        if order["shipping_status"]!="delivered":
            return "COD chỉ được ghi nhận tiền sau khi đơn đã giao thành công và đã đối soát tiền thu."
    return None


def payment_confirmation_result(payment):
    return {"receipt_code":payment_receipt_code(payment),"transaction_id":payment["transaction_id"],
            "confirmation_type":"manual","order_id":str(payment["order_id"]),"payment_status":payment["status"]}


def transition_shipping(s, order, payload, actor_id=None):
    if payload.shipping_status not in VALID_STATUS_TRANSITIONS[order["shipping_status"]]:
        raise HTTPException(400, "Chuyển trạng thái giao hàng không hợp lệ.")
    now = utcnow()
    changes = {"shipping_status": payload.shipping_status, "updated_at": now}
    if payload.shipping_status in ("cancelled", "returned"):
        if order["payment_status"] == "completed" and payload.shipping_status == "cancelled":
            raise HTTPException(409, "Đơn đã thanh toán cần quy trình hoàn tiền trước khi hủy.")
        from app.database.operations import release_stock
        release_stock(s, order, actor_id)
        if order["payment_status"] == "pending":
            changes["payment_status"] = "cancelled"
    update(s, "Orders", order["id"], changes)
    issued_warranties = []
    if payload.shipping_status == "delivered":
        from app.services.order_lifecycle import auto_issue_order_warranties
        updated_order = resolve(s, "Orders", order["id"])
        issued_warranties = auto_issue_order_warranties(s, updated_order, now)
    if payload.shipping_status in ("shipping", "delivered") and order.get("user_id"):
        from app.services.order_lifecycle import notify_order_lifecycle
        user_row = s.one("SELECT * FROM dbo.Users WHERE id=?", (order["user_id"],))
        doc = order_doc(s, resolve(s, "Orders", order["id"]))
        notify_order_lifecycle(doc, user_row, payload.shipping_status, warranties=issued_warranties)


class Store:
    def categories(self, slug=None, include_inactive=False):
        with db.session() as s:
            rows = s.all("SELECT * FROM dbo.Categories WHERE slug=?", (slug,)) if slug else s.all("SELECT * FROM dbo.Categories" + ("" if include_inactive else " WHERE is_active=1") + " ORDER BY id")
            return [category_doc(s, row) for row in rows]

    def save_category(self, data, identifier=None):
        with db.session() as s:
            definitions = data.pop("spec_template", None)
            data.pop("display_order", None)
            data.pop("allow_multiple", None)
            data.pop("is_active", None)
            if identifier:
                row = resolve(s,"Categories",identifier,True); cid = row["id"]
                update(s,"Categories",cid,data)
            else:
                cid = s.insert("Categories",data)
            if definitions is not None:
                replace_category_specs(s,cid,definitions)
            return str(cid)

    def delete_category(self, identifier):
        with db.session() as s:
            row = resolve(s,"Categories",identifier,True)
            if s.scalar("SELECT COUNT(*) FROM dbo.Products WHERE category_id=?", (row["id"],)):
                raise HTTPException(409,"Danh mục còn sản phẩm; hãy chuyển sản phẩm sang danh mục khác trước.")
            s.execute("DELETE FROM dbo.Categories WHERE id=?", (row["id"],))

    def products(self, category_slug=None, brand=None, in_stock_only=True, search=None, min_price=None, max_price=None,
                 sort_by=None, page=1, limit=20, history=True):
        where = ["p.is_active=1"]; params=[]
        for expression,value in [("c.slug=?",category_slug),("p.brand=?",brand),("p.best_price>=?",min_price),("p.best_price<=?",max_price)]:
            if value is not None:
                where.append(expression); params.append(value)
        if in_stock_only:
            where.append("p.stock_quantity>0")
        if search:
            escaped = search.replace("[","[[]").replace("%","[%]").replace("_","[_]")
            where.append("(p.name LIKE ? OR p.brand LIKE ? OR p.sku LIKE ?)"); params.extend(["%"+escaped+"%"]*3)
        sorting = {"price_asc":"p.best_price ASC", "price_desc":"p.best_price DESC", "name_asc":"p.name ASC", "name_desc":"p.name DESC"}.get(sort_by,"p.best_price ASC")
        base = " FROM dbo.Products p JOIN dbo.Categories c ON c.id=p.category_id WHERE "+" AND ".join(where)
        with db.session() as s:
            total = s.scalar("SELECT COUNT(*)"+base, params)
            rows = s.all("SELECT p.*,c.slug AS category_slug"+base+f" ORDER BY {sorting},p.id OFFSET ? ROWS FETCH NEXT ? ROWS ONLY", (*params,(page-1)*limit,limit))
            return {"success":True,"data":product_docs(s,rows,history), "total":total,"page":page,"pages":(total+limit-1)//limit}

    def product(self, slug):
        with db.session() as s:
            row = s.one("SELECT * FROM dbo.Products WHERE product_slug=? AND is_active=1", (slug,))
            if not row: raise HTTPException(404,"Sản phẩm không tồn tại!")
            return product_doc(s,row)

    def save_product(self, data, identifier=None, actor_id=None):
        with db.session() as s:
            specs = data.pop("specs", None); images = data.pop("images",None)
            if "slug" in data:
                data["product_slug"] = data.pop("slug")
            if "category_slug" in data:
                category = s.one("SELECT id FROM dbo.Categories WHERE slug=? AND is_active=1", (data.pop("category_slug"),))
                if not category: raise HTTPException(400,"Danh mục không tồn tại hoặc đã tắt.")
                data["category_id"] = category["id"]
            if identifier:
                row = resolve(s,"Products",identifier,True); pid=row["id"]
                price_changed = "best_price" in data and data["best_price"] != row["best_price"]
                if "stock_quantity" in data and data["stock_quantity"]!=row["stock_quantity"]:
                    from app.database.operations import stock_document
                    stock_document(s,"adjustment",[{"product_id":pid,"quantity":data["stock_quantity"]-row["stock_quantity"],
                        "stock_before":row["stock_quantity"],"stock_after":data["stock_quantity"]}],actor_id,notes="Điều chỉnh tồn kho trong quản lý sản phẩm.")
                data["updated_at"] = utcnow(); update(s,"Products",pid,data)
            else:
                pid = s.insert("Products",data)
                price_changed = True
            if price_changed:
                embedded.write(s, pid, "price_history_json", [{"price":data["best_price"],
                    "recorded_at":utcnow(), "source":"Quan tri", "origin":"admin", "is_simulated":False}], append=True)
            if specs is not None: replace_specs(s,pid,specs)
            if images is not None: replace_images(s,pid,images)
            return str(pid)

    def delete_product(self, identifier):
        with db.session() as s:
            row=resolve(s,"Products",identifier,True)
            update(s,"Products",row["id"],{"is_active":False,"updated_at":utcnow()})

    def user_by_email(self, email):
        with db.session() as s:
            return s.one("SELECT * FROM dbo.Users WHERE email=?", (email.lower(),))

    def register(self, data):
        with db.session() as s:
            data["email"] = data["email"].lower()
            return str(s.insert("Users",data))

    def user(self, identifier, include_password=False):
        with db.session() as s:
            row=resolve(s,"Users",identifier)
            return row if include_password else user_doc(row)

    def update_user(self, identifier, data):
        with db.session() as s:
            row=resolve(s,"Users",identifier,True)
            if "default_shipping_address" in data and data["default_shipping_address"] is not None:
                data["default_shipping_address"] = encode(data["default_shipping_address"])
            data["updated_at"]=utcnow(); update(s,"Users",row["id"],data)

    def cart(self, identifier):
        with db.session() as s:
            uid=resolve(s,"Users",identifier)["id"]
            return cart_doc(s,uid)

    def change_cart(self, user_id, product_id=None, quantity=0, mode="add"):
        with db.session() as s:
            uid=resolve(s,"Users",user_id,True)["id"]
            cart=s.one("SELECT * FROM dbo.Carts WHERE user_id=?", (uid,))
            if mode=="clear":
                if cart: s.execute("DELETE FROM dbo.Carts WHERE id=?", (cart["id"],))
                return
            product=resolve(s,"Products",product_id,True)
            if mode=="add" and quantity<=0: raise HTTPException(400,"Số lượng phải lớn hơn 0.")
            if not cart:
                if mode!="add": raise HTTPException(404,"Giỏ hàng không tồn tại!")
                cart={"id":s.insert("Carts",{"user_id":uid})}
            lines = pc_groups.cart_quantities(cart)
            pid = product["id"]
            current = lines.get(pid, 0)
            grouped_quantity = pc_groups.reserved(pc_groups.read(cart))[pid]
            if mode == "remove" or (mode == "update" and quantity == 0):
                pc_groups.set_cart_quantity(lines, pid, grouped_quantity)
            else:
                if mode == "update" and current <= grouped_quantity:
                    raise HTTPException(404, "Linh kiện mua lẻ không có trong giỏ hàng!")
                new_quantity = quantity + (current if mode == "add" else grouped_quantity)
                if not 0 < new_quantity <= 2147483647 or not product["is_active"] or product["stock_quantity"] < new_quantity:
                    raise HTTPException(400, "Số lượng không hợp lệ hoặc vượt tồn kho.")
                pc_groups.set_cart_quantity(lines, pid, new_quantity)
            pc_groups.write_cart_quantities(s, cart["id"], lines)
            update(s,"Carts",cart["id"],{"updated_at":utcnow()})

    def create_order(self, payload, user_id, from_cart=False):
        from app.services.bank_transfer import merchant_details,transfer_snapshot
        merchant=merchant_details() if payload.payment_method in ("BANK_TRANSFER","VIETQR") else None
        address = payload.shipping_address
        address_line = ", ".join((address.address_line, address.ward, address.district, address.province))
        if len(address_line.encode("utf-16-le")) // 2 > 500:
            raise HTTPException(422, "Địa chỉ giao hàng đầy đủ tối đa 500 ký tự.")
        with db.session() as s:
            uid=resolve(s,"Users",user_id,True)["id"]
            groups = pc_groups.read(s.one("SELECT * FROM dbo.Carts WHERE user_id=?", (uid,)) or {}) if from_cart else []
            items=cart_doc(s,uid)["items"] if from_cart else [i.model_dump() for i in payload.items]
            if not items: raise HTTPException(400,"Không thể đặt đơn hàng trống.")
            quantities={}
            for item in items:
                product=resolve(s,"Products",item["product_id"])
                if item["quantity"]<=0: raise HTTPException(400,"Số lượng phải lớn hơn 0.")
                quantities[product["id"]]=quantities.get(product["id"],0)+item["quantity"]
            snapshots=[]; subtotal=0
            for pid,quantity in sorted(quantities.items()):
                product=resolve(s,"Products",pid,True)
                if not product["is_active"] or product["stock_quantity"]<quantity:
                    raise HTTPException(400,f"Sản phẩm {product['name']} không đủ tồn kho.")
                update(s,"Products",pid,{"stock_quantity":product["stock_quantity"]-quantity,"updated_at":utcnow()})
                snapshots.append({"product_id":pid,"product_name":product["name"],"sku":product["sku"],"price":product["best_price"],"quantity":quantity})
                subtotal+=product["best_price"]*quantity
            from app.services import vouchers
            from app.services.order_lifecycle import notify_order_lifecycle
            raw_subtotal = subtotal
            voucher_info = vouchers.evaluate_voucher(
                getattr(payload, "voucher_code", None),
                raw_subtotal=raw_subtotal,
                items=snapshots,
                has_prebuilt_group=bool(groups),
                raise_on_invalid=True,
            )
            final_subtotal = voucher_info["final_subtotal"]
            shipping_fee = 0
            total_amount = final_subtotal + shipping_fee
            code="ORD-"+utcnow().strftime("%Y%m%d%H%M%S")+"-"+uuid.uuid4().hex[:12].upper()
            oid=s.insert("Orders",{"order_code":code,"user_id":uid,"subtotal":final_subtotal,"shipping_fee":shipping_fee,
                "total_amount":total_amount,"payment_method":payload.payment_method,
                "recipient_full_name":address.full_name,"recipient_phone_number":address.phone_number,
                "recipient_address_line":address_line})
            if merchant:
                transfer_snapshot(payload.payment_method, oid, total_amount, merchant)
            for item in pc_groups.order_snapshots(snapshots, groups, oid):
                s.insert("OrderItems", {"order_id":oid, **item})
            from app.database.operations import sale_stock
            sale_note = vouchers.encode_sale_note(
                voucher_info["voucher_code"],
                voucher_info["discount_amount"],
                raw_subtotal,
            )
            sale_stock(s,oid,snapshots,uid,notes=sale_note)
            if from_cart:
                s.execute("DELETE FROM dbo.Carts WHERE user_id=?", (uid,))
            user_row = s.one("SELECT * FROM dbo.Users WHERE id=?", (uid,))
            result_doc = order_doc(s,resolve(s,"Orders",oid))
            notify_order_lifecycle(result_doc, user_row, "created")
            return result_doc

    def orders(self, user_id=None, identifier=None):
        with db.session() as s:
            if identifier: return order_doc(s,resolve(s,"Orders",identifier))
            if user_id:
                uid=resolve(s,"Users",user_id)["id"]
                rows=s.all("SELECT TOP (50) * FROM dbo.Orders WHERE user_id=? ORDER BY created_at DESC,id DESC", (uid,))
            else: rows=s.all("SELECT TOP (100) * FROM dbo.Orders ORDER BY created_at DESC,id DESC")
            return [order_doc(s,row) for row in rows]

    def shipping(self, identifier, payload, actor=None):
        with db.session() as s:
            order=resolve(s,"Orders",identifier,True)
            if actor and actor["role"] == "shipper":
                from app.database import dispatch
                if not dispatch.is_assigned(order["id"], actor["user_id"]):
                    raise HTTPException(403, "Đơn hàng này không thuộc phân công của bạn.")
                if payload.shipping_status not in ("picking", "shipping", "delivered", "returned"):
                    raise HTTPException(403, "Shipper không có quyền chuyển đơn sang trạng thái này.")
            transition_shipping(s,order,payload,int(actor["user_id"]) if actor else None)

    def confirm_payment(self, payload, actor_id):
        if not payload.confirmed_received:
            raise HTTPException(400,"Hãy xác nhận đã đối soát và nhận đủ tiền của đơn hàng.")
        with db.session() as s:
            order=s.one("SELECT * FROM dbo.Orders WITH(UPDLOCK,HOLDLOCK) WHERE order_code=?", (payload.order_code,))
            if not order: raise HTTPException(404,"Không tìm thấy đơn hàng!")
            if order["shipping_status"] in ("cancelled","returned") or order["payment_status"] in ("cancelled","refunded"):
                raise HTTPException(409,"Đơn hàng không còn nhận thanh toán.")
            payment = order_payment(order)
            if payload.payment_method!=payment["payment_method"]: raise HTTPException(400,"Phương thức thanh toán không khớp đơn hàng.")
            receipt=payment_receipt_code(payment)
            transaction=payload.transaction_id or receipt
            if payment["status"]=="completed":
                if not payload.transaction_id or payment["transaction_id"] == transaction: return payment_confirmation_result(payment)
                raise HTTPException(409,"Đơn hàng đã thanh toán bằng giao dịch khác.")
            reason=payment_confirmation_block_reason(order,payment)
            if reason:raise HTTPException(409,reason)
            if payment["payment_method"]!="COD" and payload.transaction_id and transaction in {receipt,order["order_code"],f"PCMK {order['id']}"}:
                raise HTTPException(400,"Mã phiếu thu và nội dung chuyển khoản không phải mã giao dịch ngân hàng. Nếu không có mã ngân hàng, hãy để trống.")
            now = utcnow()
            update(s, "Orders", order["id"], {"payment_status":"completed", "transaction_id":transaction,
                                             "paid_at":now, "updated_at":now})
            return payment_confirmation_result({**payment, "status":"completed", "transaction_id":transaction})

    def payments(self, user_id=None):
        with db.session() as s:
            sql = "SELECT TOP (200) * FROM dbo.Orders"
            params = ()
            if user_id:
                sql += " WHERE user_id=?"
                params = (resolve(s, "Users", user_id)["id"],)
            result = []
            for order in s.all(sql + " ORDER BY created_at DESC,id DESC", params):
                payment = order_payment(order)
                reason = payment_confirmation_block_reason(order, payment)
                item = {key: payment[key] for key in (
                    "order_code", "amount", "total_amount", "payment_method", "status", "shipping_status",
                    "payment_status", "transaction_id", "paid_at", "created_at",
                )}
                item.update(_id=str(order["id"]), order_id=str(order["id"]),
                            user_id=str(order["user_id"]) if order["user_id"] else "guest",
                            receipt_code=payment_receipt_code(payment),
                            payment_reference=f"PCMK {order['id']}" if order["payment_method"] in {"BANK_TRANSFER","VIETQR"} else None,
                            can_confirm=reason is None, confirmation_block_reason=reason)
                result.append(item)
            return result

    def build_parts(self, items):
        with db.session() as s:
            return self._build_parts(s,items)

    def _apply_external_cpu_board_rule(self, s, parts, categories):
        ext_cpu = next((p for p in parts if p.get("category_slug") == "cpu" and p.get("external")), None)
        has_board = any(p.get("category_slug") == "motherboard" for p in parts)
        if not ext_cpu or has_board:
            return categories, None
        cpu_socket = str((ext_cpu.get("specs") or {}).get("socket") or "").strip().upper()
        if not cpu_socket:
            return categories, None
        board_rows = s.all(
            "SELECT p.*, c.slug AS category_slug FROM dbo.Products p "
            "JOIN dbo.Categories c ON c.id=p.category_id "
            "WHERE c.slug='motherboard' AND p.is_active=1 AND p.stock_quantity>0"
        )
        has_matching_store_board = any(
            str((doc.get("specs") or {}).get("socket") or "").strip().upper() == cpu_socket
            for doc in product_docs(s, board_rows, False)
        )
        if has_matching_store_board:
            return categories, None
        adjusted = [
            ({**cat, "required_in_build": False} if cat["slug"] == "motherboard" else cat)
            for cat in categories
        ]
        return adjusted, {"cpu_name": ext_cpu.get("name", "CPU đã có sẵn"), "socket": cpu_socket}

    def assess_build(self, items):
        from app.services.compatibility import HardwareCompatibilityChecker
        with db.session() as s:
            parts = self._build_parts(s, items)
            categories = category_rules(s)
            effective_categories, unavailable_board = self._apply_external_cpu_board_rule(s, parts, categories)
            compatibility = HardwareCompatibilityChecker.check_build(parts, effective_categories)
            if unavailable_board:
                compatibility["issues"].append({
                    "code": "EXTERNAL_CPU_BOARD_NOT_IN_STOCK",
                    "severity": "warning",
                    "message": (
                        f"Kho PCMaker hiện chưa kinh doanh Mainboard Socket {unavailable_board['socket']} "
                        f"cho {unavailable_board['cpu_name']}. Các linh kiện còn lại vẫn được kiểm tra tương thích đầy đủ; "
                        f"bạn cần dùng hoặc mua riêng Mainboard Socket {unavailable_board['socket']}."
                    ),
                })
                if compatibility["status"] == "compatible":
                    compatibility["status"] = "warning"
            return {"items":parts, "total_price":sum(p["best_price"]*p["quantity"] for p in parts),
                "compatibility":compatibility}

    def _build_parts(self,s,items):
        from app.models.product_model import validate_product_specs
        parts={}
        for item in items:
            identifier=item.get("product_id") or item.get("_id") or item.get("id")
            if identifier is None: raise HTTPException(400,"Mỗi linh kiện cần có product_id.")
            quantity=item.get("quantity",1)
            if type(quantity) is not int or not 0 < quantity <= 2147483647: raise HTTPException(400,"Số lượng linh kiện phải là số nguyên dương trong giới hạn SQL Server.")
            if item.get("external") and isinstance(identifier, str) and identifier.startswith("ext-"):
                cat_slug=str(item.get("category_slug") or "").strip().lower()
                if cat_slug not in {"cpu","motherboard","ram","gpu","ssd","psu","case","cooler"}:
                    raise HTTPException(400,"Danh mục linh kiện ngoài kho không hợp lệ.")
                try:
                    specs=validate_product_specs(item.get("specs") or {})
                except (ValueError,TypeError,OverflowError) as exc:
                    raise HTTPException(400,f"Thông số linh kiện ngoài kho không hợp lệ: {exc}") from None
                ext_key=f"ext:{identifier}"
                if ext_key not in parts:
                    parts[ext_key]={
                        "_id":identifier,
                        "product_id":identifier,
                        "external":True,
                        "owned":True,
                        "category_slug":cat_slug,
                        "name":str(item.get("name") or f"Linh kiện {cat_slug}")[:200],
                        "sku":str(item.get("sku") or identifier)[:100],
                        "brand":str(item.get("brand") or "Ngoài kho")[:100],
                        "best_price":0,
                        "stock_quantity":quantity,
                        "is_active":True,
                        "specs":specs,
                        "images":[],
                        "quantity":0,
                    }
                parts[ext_key]["quantity"]+=quantity
                continue
            row=resolve(s,"Products",identifier)
            if not row["is_active"]: raise HTTPException(400,"Linh kiện đã ngừng kinh doanh.")
            pid=row["id"]
            if pid not in parts: parts[pid]={**product_doc(s,row,False),"product_id":public_id(row),"quantity":0,"owned":bool(item.get("owned"))}
            elif item.get("owned"): parts[pid]["owned"]=True
            parts[pid]["quantity"]+=quantity
            if parts[pid]["quantity"] > 2147483647: raise HTTPException(400,"Tổng số lượng linh kiện vượt giới hạn SQL Server.")
        return list(parts.values())

    def save_config(self,user_id,payload):
        from app.services.compatibility import HardwareCompatibilityChecker
        with db.session() as s:
            uid=resolve(s,"Users",user_id)["id"]; parts=self._build_parts(s,payload.items)
            if not parts: raise HTTPException(400,"Không thể lưu cấu hình trống.")
            categories=category_rules(s)
            effective_categories, unavailable_board = self._apply_external_cpu_board_rule(s, parts, categories)
            compatibility=HardwareCompatibilityChecker.check_build(parts,effective_categories)
            if unavailable_board:
                compatibility["issues"].append({
                    "code": "EXTERNAL_CPU_BOARD_NOT_IN_STOCK",
                    "severity": "warning",
                    "message": (
                        f"Kho PCMaker hiện chưa kinh doanh Mainboard Socket {unavailable_board['socket']} "
                        f"cho {unavailable_board['cpu_name']}. Bạn cần dùng hoặc mua riêng Mainboard Socket {unavailable_board['socket']}."
                    ),
                })
                if compatibility["status"] == "compatible":
                    compatibility["status"] = "warning"
            buy_total=sum(p["best_price"]*p["quantity"] for p in parts if not p.get("owned") and not p.get("external"))
            cid=s.insert("PCConfigs",{"user_id":uid,"config_name":payload.config_name,"config_kind":"tu_dung",
                "total_price":buy_total,"compatibility_status":compatibility["status"]})
            embedded.write(s, cid, "components_json", [
                {"product_id": part["product_id"] if part.get("external") else int(part["product_id"]),
                 "quantity": part["quantity"],
                 "price": 0 if (part.get("owned") or part.get("external")) else part["best_price"],
                 "snapshot_json": encode(part)}
                for part in parts
            ])
            embedded.write(s,cid,"issues_json",compatibility["issues"])
            return str(cid)

    def configs(self,user_id):
        from app.services.compatibility import HardwareCompatibilityChecker
        with db.session() as s:
            uid=resolve(s,"Users",user_id)["id"]; result=[]
            for row in s.all("SELECT TOP (50) * FROM dbo.PCConfigs WHERE user_id=? AND config_kind='tu_dung' ORDER BY created_at DESC,id DESC", (uid,)):
                item=document(row); item["user_id"]=str(uid)
                item["items"]=[json.loads(r["snapshot_json"]) for r in embedded.read(row, "components_json")]
                item["unchecked_checks"]=HardwareCompatibilityChecker.check_build(item["items"],[])["unchecked_checks"]
                item["issues"]=[{key:entry[key] for key in ("code","severity","message")} for entry in embedded.read(row,"issues_json")]
                result.append(item)
            return result

    def create_review(self,user_id,payload):
        with db.session() as s:
            uid=resolve(s,"Users",user_id)["id"]; pid=resolve(s,"Products",payload.product_id)["id"]
            purchased=s.scalar("""SELECT COUNT(*) FROM dbo.OrderItems i JOIN dbo.Orders o ON o.id=i.order_id
                WHERE o.user_id=? AND i.product_id=? AND o.shipping_status='delivered'""", (uid,pid))
            if not purchased: raise HTTPException(403,"Chỉ đánh giá sản phẩm đã mua và nhận hàng.")
            existing=s.scalar("SELECT COUNT(*) FROM dbo.Reviews WHERE user_id=? AND product_id=?", (uid,pid))
            if existing: raise HTTPException(409,"Bạn đã đánh giá sản phẩm này rồi. Xóa đánh giá cũ nếu muốn viết lại.")
            return str(s.insert("Reviews",{"user_id":uid,"product_id":pid,"rating":payload.rating,"comment":payload.comment}))

    def reviews(self,product_id,user_id=None):
        with db.session() as s:
            pid=resolve(s,"Products",product_id)["id"]
            rows=s.all("SELECT TOP (50) r.*,u.full_name FROM dbo.Reviews r JOIN dbo.Users u ON u.id=r.user_id WHERE r.product_id=? ORDER BY r.created_at DESC,r.id DESC", (pid,))
            stats=s.one("SELECT COALESCE(AVG(CAST(rating AS FLOAT)),0) AS average_rating,COUNT(*) AS total_reviews FROM dbo.Reviews WHERE product_id=?", (pid,))
            breakdown_rows=s.all("SELECT rating,COUNT(*) AS count FROM dbo.Reviews WHERE product_id=? GROUP BY rating", (pid,))
            breakdown={str(star):0 for star in range(1,6)}
            for r in breakdown_rows:
                breakdown[str(r["rating"])]=int(r["count"])
            data=[]
            for row in rows:
                item=document(row); item["user_id"]=str(row["user_id"]); item["product_id"]=str(product_id)
                item["verified_purchase"]=True
                data.append(item)
            can_review=False
            already_reviewed=False
            if user_id:
                try:
                    uid=resolve(s,"Users",user_id)["id"]
                    already_reviewed=bool(s.scalar("SELECT COUNT(*) FROM dbo.Reviews WHERE user_id=? AND product_id=?", (uid,pid)))
                    purchased=bool(s.scalar("""SELECT COUNT(*) FROM dbo.OrderItems i JOIN dbo.Orders o ON o.id=i.order_id
                        WHERE o.user_id=? AND i.product_id=? AND o.shipping_status='delivered'""", (uid,pid)))
                    can_review=purchased and not already_reviewed
                except HTTPException:
                    pass
            return {
                "success":True,
                "data":data,
                "average_rating":round(stats["average_rating"],1),
                "total_reviews":stats["total_reviews"],
                "rating_breakdown":breakdown,
                "can_review":can_review,
                "already_reviewed":already_reviewed,
            }

    def delete_review(self,identifier,user):
        with db.session() as s:
            row=resolve(s,"Reviews",identifier,True)
            if str(row["user_id"])!=user["user_id"] and user["role"]!="admin": raise HTTPException(403,"Không có quyền xóa đánh giá.")
            s.execute("DELETE FROM dbo.Reviews WHERE id=?", (row["id"],))

    def analytics(self):
        with db.session() as s:
            revenue=s.one("SELECT COALESCE(SUM(total_amount),0) AS total_revenue,COUNT(*) AS successful_orders FROM dbo.Orders WHERE shipping_status='delivered' AND payment_status='completed'")
            counts=s.one("SELECT COUNT(*) AS total_products,SUM(CASE WHEN stock_quantity<5 THEN 1 ELSE 0 END) AS low_stock_alerts FROM dbo.Products WHERE is_active=1")
            counts["low_stock_alerts"]=counts["low_stock_alerts"] or 0
            return {**revenue,**counts,"total_users":s.scalar("SELECT COUNT(*) FROM dbo.Users"),
                "shipping_status_breakdown":{r["shipping_status"]:r["count"] for r in s.all("SELECT shipping_status,COUNT(*) AS count FROM dbo.Orders GROUP BY shipping_status")}}

    def low_stock(self):
        with db.session() as s:
            return [document(row) for row in s.all("SELECT TOP (50) id,name,sku,stock_quantity,best_price,brand FROM dbo.Products WHERE stock_quantity<5 AND is_active=1 ORDER BY stock_quantity,id")]

    def ai_inventory(self,category_slug=None,max_price=None):
        where=["p.is_active=1","p.stock_quantity>0","c.is_active=1"]
        params=[]
        if category_slug is not None:
            where.append("c.slug=?"); params.append(category_slug)
        if max_price is not None:
            where.append("p.best_price<=?"); params.append(max_price)
        with db.session() as s:
            rows=s.all("SELECT p.*,c.slug AS category_slug FROM dbo.Products p JOIN dbo.Categories c ON c.id=p.category_id WHERE "+
                       " AND ".join(where)+" ORDER BY c.id,p.best_price,p.id",params)
            return product_docs(s,rows,False)

    def save_conversation(self,user_id,prompt,response,conversation_id=None):
        with db.session() as s:
            uid=resolve(s,"Users",user_id)["id"]
            if conversation_id:
                row=resolve(s,"AIConversations",conversation_id,True)
                if row["user_id"]!=uid: raise HTTPException(403,"Không có quyền truy cập hội thoại.")
                cid=row["id"]; update(s,"AIConversations",cid,{"updated_at":utcnow()})
            else: cid=s.insert("AIConversations",{"user_id":uid,"title":prompt[:200]})
            embedded.write(s,cid,"messages_json",[{"role":role,"content":content,"created_at":utcnow()}
                for role,content in [("user",prompt),("assistant",response)]],append=True)
            return str(cid)

    def conversations(self,user_id):
        with db.session() as s:
            uid=resolve(s,"Users",user_id)["id"]; result=[]
            for row in s.all("SELECT TOP (50) * FROM dbo.AIConversations WHERE user_id=? ORDER BY updated_at DESC,id DESC", (uid,)):
                item=document(row); item["messages"]=[{key:entry[key] for key in ("role","content","created_at")}
                    for entry in embedded.read(row,"messages_json")]; result.append(item)
            return result


store=Store()
