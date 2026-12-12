"""Business mutations share the order/product transaction; never commit midway."""
import uuid
from decimal import Decimal
from datetime import timedelta
from fastapi import HTTPException
from app.database.connection import db
from app.database import embedded
from app.database.store import resolve, update, utcnow, user_doc

def stock_document(s,kind,items,actor=None,order=None,notes=None,supplier=None,reference=None):
    did=s.insert("StockDocuments",{"document_code":"KHO-"+uuid.uuid4().hex[:16].upper(),"movement_type":kind,
        "actor_id":actor,"order_id":order,"notes":notes,"supplier":supplier,"reference_key":reference or uuid.uuid4().hex})
    embedded.write(s, did, "movements_json", [{"unit_cost":0, **item} for item in items])
    return did

def sale_stock(s,oid,items,uid,notes=None):
    rows=[]
    for item in items:
        after=s.scalar("SELECT stock_quantity FROM dbo.Products WHERE id=?",(item["product_id"],))
        rows.append({"product_id":item["product_id"],"quantity":-item["quantity"],"stock_before":after+item["quantity"],"stock_after":after})
    stock_document(s,"sale",rows,uid,oid,notes=notes,reference="sale:"+str(oid))

def release_stock(s,order,actor=None):
    if s.scalar("SELECT COUNT(*) FROM dbo.StockDocuments WHERE order_id=? AND movement_type='restock'", (order["id"],)):
        return
    rows=[]
    for item in s.all("SELECT product_id,SUM(CAST(quantity AS bigint)) AS quantity FROM dbo.OrderItems WHERE order_id=? GROUP BY product_id ORDER BY product_id",(order["id"],)):
        p=resolve(s,"Products",item["product_id"],True); after=p["stock_quantity"]+item["quantity"]
        if after>2147483647: raise HTTPException(409,"Hoàn hàng vượt giới hạn tồn kho.")
        update(s,"Products",p["id"],{"stock_quantity":after,"updated_at":utcnow()})
        rows.append({"product_id":p["id"],"quantity":item["quantity"],"stock_before":p["stock_quantity"],"stock_after":after})
    stock_document(s,"restock",rows,actor,order["id"],reference="restock:"+str(order["id"]))

def cancel_order(oid,user):
    with db.session() as s:
        order=resolve(s,"Orders",oid,True)
        if str(order["user_id"])!=user["user_id"]: raise HTTPException(403,"Đây không phải đơn hàng của bạn.")
        if order["shipping_status"] not in ("pending","picking") or order["payment_status"]!="pending":
            raise HTTPException(409,"Chỉ hủy đơn chưa thanh toán và chưa giao cho đơn vị vận chuyển.")
        release_stock(s,order,int(user["user_id"]))
        update(s,"Orders",order["id"],{"shipping_status":"cancelled","payment_status":"cancelled","updated_at":utcnow()})


def refund_order(oid, actor):
    with db.session() as s:
        order = resolve(s, "Orders", oid, True)
        if order["payment_status"] == "refunded":
            return
        if order["payment_status"] != "completed":
            raise HTTPException(409, "Đơn chưa thu tiền; không thể hoàn tiền.")
        release_stock(s, order, actor)
        next_status = "returned" if order["shipping_status"] in ("shipping", "delivered", "returned") else "cancelled"
        update(s, "Orders", order["id"], {"shipping_status":next_status, "payment_status":"refunded", "updated_at":utcnow()})


def stock_rows(document, products):
    return [
        {**line, "name":products.get(line["product_id"], {}).get("name"),
         "sku":products.get(line["product_id"], {}).get("sku")}
        for line in embedded.read(document, "movements_json")
    ]


def inventory():
    with db.session() as s:
        docs=s.all("SELECT TOP(100) d.*,u.full_name FROM dbo.StockDocuments d LEFT JOIN dbo.Users u ON u.id=d.actor_id ORDER BY d.id DESC")
        products = s.all("SELECT id,name,sku,stock_quantity,best_price,is_active FROM dbo.Products ORDER BY id")
        by_id = {row["id"]:row for row in products}
        for doc in docs:
            doc["items"] = stock_rows(doc, by_id)
            doc.pop("movements_json", None)
        return {"documents":docs, "products":products}


def move_inventory(payload,actor):
    with db.session() as s:
        reference="inventory:"+str(payload.request_key)
        existing=s.one("SELECT id FROM dbo.StockDocuments WITH(UPDLOCK,HOLDLOCK) WHERE reference_key=?",(reference,))
        if existing: return existing["id"]
        seen=set(); rows=[]; total=Decimal(0)
        for item in sorted(payload.items,key=lambda x:int(x.product_id)):
            p=resolve(s,"Products",item.product_id,True)
            if p["id"] in seen: raise HTTPException(400,"Mỗi sản phẩm chỉ được ghi một dòng trong phiếu.")
            seen.add(p["id"])
            delta=item.quantity if payload.movement_type=="receipt" else -item.quantity
            after=p["stock_quantity"]+delta
            if not 0<=after<=2147483647: raise HTTPException(409,"Số lượng xuất vượt tồn kho hoặc nhập vượt giới hạn.")
            update(s,"Products",p["id"],{"stock_quantity":after,"updated_at":utcnow()})
            rows.append({"product_id":p["id"],"quantity":delta,"unit_cost":item.unit_cost,"stock_before":p["stock_quantity"],"stock_after":after})
            total+=item.unit_cost*item.quantity
        if total>Decimal("99999999999999999.99"): raise HTTPException(400,"Giá trị phiếu vượt giới hạn.")
        return stock_document(s,payload.movement_type,rows,actor,notes=payload.notes,supplier=payload.supplier,reference=reference)

def people(role=None,search=None,page=1):
    with db.session() as s:
        where=" WHERE 1=1"; params=[]
        if role: where+=" AND role=?"; params.append(role)
        if search:
            where+=" AND (full_name LIKE ? OR email LIKE ?)"; safe=search.replace("%","[%]").replace("_","[_]").replace("[","[[]"); params += ["%"+safe+"%"]*2
        total=s.scalar("SELECT COUNT(*) FROM dbo.Users"+where,params)
        rows=s.all("SELECT * FROM dbo.Users"+where+" ORDER BY id DESC OFFSET ? ROWS FETCH NEXT 50 ROWS ONLY",(*params,(page-1)*50))
        return {"data":[user_doc(u) for u in rows],"total":total,"page":page}

def save_person(uid,data,actor):
    with db.session() as s:
        # Lock all active admins before the target: concurrent edits cannot remove the last admin.
        s.all("SELECT id FROM dbo.Users WITH(UPDLOCK,HOLDLOCK) WHERE role='admin' AND is_active=1 ORDER BY id")
        u=resolve(s,"Users",uid,True)
        if str(u["id"])==str(actor) and (data.get("role",u["role"])!="admin" or data.get("is_active",True) is False):
            raise HTTPException(409,"Không thể tự khóa hoặc hạ quyền tài khoản quản trị hiện tại.")
        role=data.get("role",u["role"]); active=data.get("is_active",u["is_active"])
        if u["role"]=="admin" and u["is_active"] and (role!="admin" or not active):
            if s.scalar("SELECT COUNT(*) FROM dbo.Users WHERE role='admin' AND is_active=1 AND id<>?",(u["id"],))==0:
                raise HTTPException(409,"Phải giữ ít nhất một quản trị viên đang hoạt động.")
        data["updated_at"]=utcnow()
        if role!=u["role"] or active!=u["is_active"]: data["token_version"]=u["token_version"]+1
        update(s,"Users",u["id"],data)

def finances(year, all_entries=False):
    with db.session() as s:
        orders = s.all("""SELECT id,order_code,total_amount,paid_at,updated_at,payment_status,shipping_status
            FROM dbo.Orders WHERE paid_at IS NOT NULL AND payment_status IN ('completed','refunded')
            AND (YEAR(DATEADD(hour,7,paid_at))=? OR YEAR(DATEADD(hour,7,updated_at))=?)""", (year, year))
    months = [{"month":i,"revenue":0,"cash_in":0,"cash_out":0} for i in range(1,13)]
    entries = []

    def add_entry(order, stamp, direction, category):
        local = stamp + timedelta(hours=7)
        if local.year != year:
            return
        amount = order["total_amount"]
        months[local.month-1]["cash_in" if direction == "in" else "cash_out"] += amount
        entries.append({"id":f"{direction}:{order['id']}", "order_id":order["id"], "occurred_at":stamp,
                        "direction":direction, "amount":amount, "entry_category":category,
                        "notes":order["order_code"]})

    for order in orders:
        add_entry(order, order["paid_at"], "in", "Thu đơn hàng")
        if order["payment_status"] == "refunded":
            add_entry(order, order["updated_at"], "out", "Hoàn tiền đơn hàng")
        elif order["shipping_status"] == "delivered":
            local = max(order["paid_at"], order["updated_at"]) + timedelta(hours=7)
            if local.year == year:
                months[local.month-1]["revenue"] += order["total_amount"]
    for month in months:
        month["net_cash"] = month["cash_in"] - month["cash_out"]
    entries.sort(key=lambda entry:entry["occurred_at"], reverse=True)
    return {"year":year,"months":months,"entries":entries if all_entries else entries[:500],
            "totals":{key:sum(month[key] for month in months) for key in ("revenue","cash_in","cash_out","net_cash")}}
