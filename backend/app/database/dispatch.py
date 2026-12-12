"""Dispatch assignments stored in SQL Server via the order's sale StockDocument (PhieuKho)."""
from fastapi import HTTPException

from app.database.connection import db
from app.database.store import order_doc, resolve

ACTIVE_STATES = ("pending", "picking", "shipping")


def _valid_shipper_id(value):
    text = str(value) if value is not None else ""
    return text if text.isascii() and text.isdigit() else None


def _active_orders(session):
    return session.all("""SELECT id,order_code,shipping_status,created_at,
        recipient_full_name,recipient_address_line FROM dbo.Orders
        WHERE shipping_status IN ('pending','picking','shipping') ORDER BY created_at,id""")


def _assignments(session):
    rows = session.all("""SELECT d.order_id, d.supplier FROM dbo.StockDocuments d
        JOIN dbo.Orders o ON o.id=d.order_id
        WHERE d.movement_type='sale' AND d.supplier IS NOT NULL
        AND o.shipping_status IN ('pending','picking','shipping')""")
    result = {}
    for row in rows:
        shipper_id = _valid_shipper_id(row["supplier"])
        if shipper_id:
            result[str(row["order_id"])] = shipper_id
    return result


def overview():
    with db.session() as s:
        assignments = _assignments(s)
        shippers = s.all("""SELECT id,full_name,phone_number FROM dbo.Users
            WHERE role='shipper' AND is_active=1 ORDER BY full_name,id""")
        orders = [
            {"_id":str(row["id"]), "order_code":row["order_code"], "shipping_status":row["shipping_status"],
             "created_at":row["created_at"], "recipient_name":row["recipient_full_name"],
             "recipient_address":row["recipient_address_line"], "shipper_id":assignments.get(str(row["id"]))}
            for row in _active_orders(s)
        ]
        return {"orders":orders, "shippers":[{**row, "id":str(row["id"])} for row in shippers]}


def assign(order_id, shipper_id, expected_shipper_id):
    with db.session() as s:
        order = resolve(s, "Orders", order_id, True)
        if order["shipping_status"] not in ACTIVE_STATES:
            raise HTTPException(409, "Đơn đã kết thúc và không thể phân công.")
        sale_doc = s.one("""SELECT id, supplier FROM dbo.StockDocuments WITH(UPDLOCK,HOLDLOCK)
            WHERE order_id=? AND movement_type='sale'""", (order["id"],))
        if not sale_doc:
            raise HTTPException(409, "Không tìm thấy phiếu xuất đơn hàng để gán phân công.")
        current_shipper = _valid_shipper_id(sale_doc["supplier"])
        if current_shipper != expected_shipper_id:
            raise HTTPException(409, "Phân công đã thay đổi. Hãy làm mới danh sách rồi thử lại.")
        target_shipper = None
        if shipper_id is not None:
            shipper = resolve(s, "Users", shipper_id, True)
            if shipper["role"] != "shipper" or not shipper["is_active"]:
                raise HTTPException(400, "Hãy chọn tài khoản shipper đang hoạt động.")
            target_shipper = str(shipper["id"])
        s.execute("UPDATE dbo.StockDocuments SET supplier=? WHERE id=?", (target_shipper, sale_doc["id"]))


def is_assigned(order_id, shipper_id):
    with db.session() as s:
        order = resolve(s, "Orders", order_id)
        sale_doc = s.one("""SELECT supplier FROM dbo.StockDocuments
            WHERE order_id=? AND movement_type='sale'""", (order["id"],))
        return bool(sale_doc and _valid_shipper_id(sale_doc["supplier"]) == str(shipper_id))


def my_deliveries(shipper_id):
    with db.session() as s:
        rows = s.all("""SELECT o.* FROM dbo.Orders o
            JOIN dbo.StockDocuments d ON d.order_id=o.id AND d.movement_type='sale'
            WHERE d.supplier=? AND o.shipping_status IN ('pending','picking','shipping')
            ORDER BY o.created_at, o.id""", (str(shipper_id),))
        fields = ("_id", "order_code", "shipping_status", "shipping_address", "created_at",
                  "payment_method", "payment_status", "subtotal", "shipping_fee", "total_amount",
                  "display_items", "items")
        return [
            {key: doc[key] for key in fields}
            for row in rows
            for doc in [order_doc(s, row)]
        ]
