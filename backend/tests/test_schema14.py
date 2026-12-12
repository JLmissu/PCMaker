"""Exercise backend reads and writes against a fresh, isolated 14-table database."""
from io import BytesIO
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
TEST_DATABASE = "KiemThuSchema14_" + uuid4().hex[:12]
os.environ["SQL_DATABASE"] = TEST_DATABASE

from app import config
from app.database import prebuilts
from app.database.connection import connect, db
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from init_db import init_database
from main import app

if config.SQL_DATABASE != TEST_DATABASE:
    raise RuntimeError("Run this test in a fresh process with an isolated database.")


def remove_test_database():
    if config.SQL_DATABASE != TEST_DATABASE or not TEST_DATABASE.startswith("KiemThuSchema14_"):
        raise RuntimeError("Refusing to drop a database outside this test run.")
    with connect("master", autocommit=True) as connection:
        if connection.execute("SELECT DB_ID(?)", TEST_DATABASE).fetchval() is not None:
            connection.execute(f"ALTER DATABASE [{TEST_DATABASE}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE")
            connection.execute(f"DROP DATABASE [{TEST_DATABASE}]")


class Schema14Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with connect("master", autocommit=True) as connection:
            if connection.execute("SELECT DB_ID(?)", TEST_DATABASE).fetchval() is not None:
                raise RuntimeError("Refusing to use an existing test database.")
        cls.addClassCleanup(remove_test_database)
        init_database()
        temp = TemporaryDirectory(prefix="PCMakerSchema14_")
        cls.addClassCleanup(temp.cleanup)
        for owner, name, value in (
            (prebuilts, "VISIBILITY_FILE", Path(temp.name) / "visibility.json"),
            (config, "SMTP_HOST", "smtp.example.com"),
            (config, "SMTP_FROM", "pcmaker@example.com"),
            (config, "PRICE_CRAWLER_ENABLED", False),
            (config, "PAYMENT_BANK_BIN", "970415"),
            (config, "PAYMENT_ACCOUNT_NUMBER", "1234567890"),
            (config, "PAYMENT_ACCOUNT_NAME", "PCMAKER TEST"),
        ):
            mocked = patch.object(owner, name, value)
            mocked.start()
            cls.addClassCleanup(mocked.stop)
        cls.client = cls.enterClassContext(TestClient(app))
        cls.headers = {}
        cls.user_ids = {}
        for role in ("admin", "customer", "recovery", "employee", "shipper", "other-shipper"):
            response = cls.client.post("/api/auth/register", json={
                "email": f"{role}@example.com", "full_name": role, "password": "Old-Password-2026",
            })
            if response.status_code != 200:
                raise RuntimeError(response.text)
            data = response.json()
            cls.headers[role] = {"Authorization": "Bearer " + data["access_token"]}
            cls.user_ids[role] = data["user"]["id"]
            if role in {"admin", "employee", "shipper", "other-shipper"}:
                with db.session() as s:
                    s.execute("UPDATE dbo.Users SET role=? WHERE id=?",
                              ("shipper" if role == "other-shipper" else role, int(cls.user_ids[role])))
        cls.call("POST", "/api/categories/admin/create", {"name":"CPU", "slug":"cpu", "required_in_build":True}, "admin")

    @classmethod
    def call(cls, method, path, payload=None, role=None, status=200):
        response = cls.client.request(method, path, json=payload, headers=cls.headers.get(role, {}))
        if response.status_code != status:
            raise AssertionError((method, path, response.status_code, response.text))
        return response.json()

    def test_cart_build_order_payment_warranty_and_stock(self):
        self.assertEqual(self.call("GET", "/")["database_name"], TEST_DATABASE)
        product = self.call("POST", "/api/products/admin/create", {
            "name":"CPU test", "slug":"cpu-test", "sku":"TEST-CPU", "brand":"Test", "category_slug":"cpu",
            "best_price":1000000, "stock_quantity":10, "specs":{"socket":"AM4", "tdp_watt":65},
        }, "admin")["product_id"]
        self.call("PUT", "/api/products/admin/" + product, {"best_price":1100000}, "admin")
        self.assertEqual([p["price"] for p in self.call("GET", "/api/products/cpu-test")["data"]["price_history"]],
                         [1000000, 1100000])
        parts = [{"product_id":product, "quantity":1}]
        self.call("POST", "/api/builder/save-config", {"config_name":"My test", "items":parts}, "customer")
        saved = self.call("GET", "/api/builder/my-configs", role="customer")["data"]
        self.assertEqual(saved[0]["items"][0]["specs"]["socket"], "AM4")

        self.call("POST", "/api/prebuilts/admin/create", {
            "name":"Build test", "slug":"build-test", "tag":"Test", "items":parts,
        }, "admin")
        self.call("POST", "/api/prebuilts/build-test/cart", role="customer")
        self.call("POST", "/api/cart/add", parts[0], "customer")
        cart = self.call("GET", "/api/cart/", role="customer")["data"]
        self.assertEqual(cart["items"][0]["quantity"], 2)
        self.assertEqual({line["kind"] for line in cart["lines"]}, {"prebuilt", "component"})

        address = {"full_name":"Test", "phone_number":"0900000000", "address_line":"So 10",
                   "ward":"Phuong A", "district":"Quan B", "province":"Tinh C"}
        order = self.call("POST", "/api/orders/create-from-cart", {
            "shipping_address":address, "voucher_code":"PCMAKER100K",
        }, "customer")["data"]
        self.assertEqual(order["shipping_fee"], 0)
        self.assertEqual(order["raw_subtotal"], 2200000)
        self.assertEqual(order["discount_amount"], 100000)
        self.assertEqual(order["voucher_code"], "PCMAKER100K")
        self.assertEqual(order["total_amount"], 2100000)
        self.assertEqual(order["shipping_address"]["address_line"], "So 10, Phuong A, Quan B, Tinh C")
        self.assertEqual(len(order["items"]), 2)
        self.assertEqual({line["kind"] for line in order["display_items"]}, {"prebuilt", "component"})
        order_path = "/api/orders/" + order["_id"]
        for state in ("picking", "shipping", "delivered"):
            self.call("PUT", order_path + "/shipping-status", {"shipping_status":state}, "admin")
        delivered_order = self.call("GET", order_path, role="customer")["data"]
        self.assertEqual(len(delivered_order["warranties"]), 2)
        self.call("POST", "/api/reviews/", {"product_id":product, "rating":5, "comment":"Tot"}, "customer")
        product_detail = self.call("GET", "/api/products/cpu-test")["data"]
        self.assertEqual(product_detail["average_rating"], 5.0)
        self.assertEqual(product_detail["review_count"], 1)
        self.call("POST", "/api/payments/confirm-callback", {
            "order_code":order["order_code"], "payment_method":"COD", "confirmed_received":True,
        }, "admin")
        self.assertEqual(self.call("GET", "/api/payments/history", role="customer")["data"][0]["status"], "completed")
        eligible = self.call("GET", "/api/warranties/admin/eligible-items", role="admin")["data"]
        line = next(line for line in eligible if line["pc_code"])
        self.call("POST", "/api/warranties/admin/create", {
            "order_code":order["order_code"], "product_id":product, "order_item_id":str(line["order_item_id"]),
        }, "admin")
        self.assertEqual(next(p["stock_quantity"] for p in self.call("GET", "/api/admin/inventory", role="admin")["data"]["products"] if str(p["id"]) == product), 8)
        for _ in range(2):
            self.call("POST", order_path + "/refund", {"notes":"Refund test"}, "admin")
        inventory = self.call("GET", "/api/admin/inventory", role="admin")["data"]
        self.assertEqual(next(p["stock_quantity"] for p in inventory["products"] if str(p["id"]) == product), 10)
        self.assertEqual(sum(doc["movement_type"] == "restock" for doc in inventory["documents"]), 1)
        self.call("DELETE", "/api/prebuilts/admin/build-test", role="admin")
        self.call("GET", "/api/prebuilts/build-test", status=404)

    def test_bank_transfer_uses_order_fields_and_keeps_receipt_idempotent(self):
        product = self.call("POST", "/api/products/admin/create", {
            "name":"Transfer test","slug":"transfer-test","sku":"TEST-TRANSFER","brand":"Test",
            "category_slug":"cpu","best_price":900000,"stock_quantity":2,
        }, "admin")["product_id"]
        order = self.call("POST", "/api/orders/create", {
            "items":[{"product_id":product,"quantity":1}], "payment_method":"BANK_TRANSFER",
            "shipping_address":{"full_name":"Test","phone_number":"0900000000","address_line":"So 10",
                                "ward":"Phuong A","district":"Quan B","province":"Tinh C"},
        }, "customer")["data"]
        path = f"/api/payments/order/{order['_id']}/instructions"
        instructions = self.call("GET", path, role="customer")["data"]
        self.assertEqual(instructions["payment_reference"], f"PCMK {order['_id']}")
        self.assertTrue(instructions["available"])
        payload = {"order_code":order["order_code"],"payment_method":"BANK_TRANSFER",
                   "transaction_id":"TEST-TRANSFER-REFERENCE","confirmed_received":True}
        first = self.call("POST", "/api/payments/confirm-callback", payload, "admin")["data"]
        self.assertEqual(self.call("POST", "/api/payments/confirm-callback", payload, "admin")["data"], first)
        self.assertFalse(self.call("GET", path, role="customer")["data"]["available"])
        response = self.client.get("/api/admin/finance/export.xlsx", headers=self.headers["admin"])
        self.assertEqual(response.status_code, 200)
        self.assertIn("PCMaker_DoanhThu_", response.headers["Content-Disposition"])
        book = load_workbook(BytesIO(response.content), read_only=True)
        try:
            self.assertEqual(book.sheetnames, ["Doanh thu theo thang", "Giao dich don hang"])
        finally:
            book.close()

    def test_dispatch_is_shared_and_only_the_assigned_shipper_sees_the_order(self):
        product = self.call("POST", "/api/products/admin/create", {
            "name":"Dispatch test","slug":"dispatch-test","sku":"TEST-DISPATCH","brand":"Test",
            "category_slug":"cpu","best_price":100000,"stock_quantity":2,
        }, "admin")["product_id"]
        order = self.call("POST", "/api/orders/create", {
            "items":[{"product_id":product,"quantity":1}],
            "shipping_address":{"full_name":"Test","phone_number":"0900000000","address_line":"So 10",
                                "ward":"Phuong A","district":"Quan B","province":"Tinh C"},
        }, "customer")["data"]
        order_id = order["_id"]
        staff_path = "/api/orders/staff/dispatch"
        shipper_path = "/api/orders/shipper/my-deliveries"
        assignment_path = f"/api/orders/{order_id}/assign-shipper"
        shipper_id = self.user_ids["shipper"]
        second_id = self.user_ids["other-shipper"]

        self.call("GET", staff_path, role="customer", status=403)
        self.assertEqual({s["id"] for s in self.call("GET", staff_path, role="employee")["data"]["shippers"]},
                         {shipper_id, second_id})
        assignment = {"shipper_id":shipper_id, "expected_shipper_id":None}
        self.call("PUT", assignment_path, assignment, "shipper", 403)
        self.call("PUT", assignment_path, {**assignment, "shipper_id":self.user_ids["customer"]}, "employee", 400)
        self.call("PUT", assignment_path, assignment, "employee")
        with db.session() as s:
            saved_shipper = s.scalar("SELECT supplier FROM dbo.StockDocuments WHERE order_id=? AND movement_type='sale'", (int(order_id),))
        self.assertEqual(saved_shipper, shipper_id)
        visible = self.call("GET", shipper_path, role="shipper")["data"]
        self.assertEqual([row["_id"] for row in visible], [order_id])
        self.assertNotIn("transaction_id", visible[0])
        self.assertEqual(self.call("GET", shipper_path, role="other-shipper")["data"], [])
        self.call("PUT", assignment_path, assignment, "employee", 409)
        self.call("PUT", assignment_path, {"shipper_id":second_id, "expected_shipper_id":shipper_id}, "admin")
        self.assertEqual(self.call("GET", shipper_path, role="shipper")["data"], [])
        self.assertEqual(self.call("GET", shipper_path, role="other-shipper")["data"][0]["_id"], order_id)
        self.call("PUT", assignment_path, {"shipper_id":None, "expected_shipper_id":second_id}, "employee")
        self.assertEqual(self.call("GET", shipper_path, role="other-shipper")["data"], [])
        self.call("PUT", assignment_path, assignment, "employee")
        self.call("PUT", f"/api/orders/{order_id}/shipping-status", {"shipping_status":"picking"}, "other-shipper", 403)
        self.call("PUT", f"/api/orders/{order_id}/shipping-status", {"shipping_status":"cancelled"}, "shipper", 403)
        for state in ("picking", "shipping", "delivered"):
            self.call("PUT", f"/api/orders/{order_id}/shipping-status", {"shipping_status":state}, "shipper")
        self.assertEqual(self.call("GET", shipper_path, role="shipper")["data"], [])
        self.call("PUT", assignment_path, assignment, "employee", 409)

    def test_otp_has_two_tries_and_one_use(self):
        from app.api import password_reset

        email = {"email": "recovery@example.com"}
        with patch.object(password_reset, "monotonic", return_value=1000) as clock, \
             patch.object(password_reset.secrets, "randbelow", return_value=123456), \
             patch.object(password_reset, "send_email"):
            challenge = self.call("POST", "/api/auth/forgot-password", email)
            self.assertEqual(challenge["expires_in"], 60)
            body = {**email, "challenge_id":challenge["challenge_id"]}
            for otp in ("000000", "000000", "123456"):
                self.call("POST", "/api/auth/verify-reset-otp", {**body, "otp":otp}, status=400)
            clock.return_value = 1061
            challenge = self.call("POST", "/api/auth/forgot-password", email)
            grant = self.call("POST", "/api/auth/verify-reset-otp", {
                **email, "challenge_id":challenge["challenge_id"], "otp":"123456",
            })
            reset = {"token":grant["reset_token"], "password":"New-Password-2026", "confirm_password":"New-Password-2026"}
            self.call("POST", "/api/auth/reset-password", reset)
            self.call("POST", "/api/auth/reset-password", reset, status=400)
            self.call("GET", "/api/users/profile", role="recovery", status=401)


if __name__ == "__main__":
    unittest.main(verbosity=2)
