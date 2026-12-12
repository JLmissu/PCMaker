"""Excel API/SQL checks exclusively against a disposable database."""
import io
import json
import os
from pathlib import Path
import re
import sys
import unittest
import uuid
import zipfile
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
TARGET="KiemThuExcel_"+uuid.uuid4().hex[:12]
os.environ["SQL_DATABASE"]=TARGET
from app import config
from app.database.connection import connect,db
from app.database import embedded
from app.database.store import store
from app.services import product_excel as excel
from init_db import init_database
from sql_data import capture,fingerprint
from fastapi.testclient import TestClient
from main import app
from openpyxl import Workbook,load_workbook

if config.SQL_DATABASE!=TARGET:raise RuntimeError("Refusing to access a non-test database")


def workbook(rows,detail=None,headers=excel.HEADERS,offset=0):
    book=Workbook();sheet=book.active;sheet.title="San pham"
    for _ in range(offset):sheet.append(["Catalog snapshot"])
    sheet.append(headers)
    for row in rows:sheet.append(row)
    if detail is not None:
        sheet=book.create_sheet("Thong so");sheet.append(["ma_hang","thong_so","gia_tri","kieu_gia_tri"])
        for row in detail:sheet.append(row)
    output=io.BytesIO();book.save(output);book.close();return output.getvalue()


def row(sku,stock=0,slug=None,price=899000):
    return [sku,"RAM Excel "+sku,"ram","Kingston",price,stock,slug,None,
            "https://example.com/ram-front.webp","https://example.com/ram-back.webp",None]


def _remove_excel_test_db():
    if not re.fullmatch(r"KiemThuExcel_[a-f0-9]{12}",TARGET) or config.SQL_DATABASE!=TARGET:
        raise RuntimeError("Unsafe cleanup")
    with connect("master",autocommit=True) as c:
        if c.execute("SELECT DB_ID(?)",TARGET).fetchval() is not None:
            c.execute(f"ALTER DATABASE [{TARGET}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE")
            c.execute(f"DROP DATABASE [{TARGET}]")


class ProductExcelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with connect("master",autocommit=True) as c:
            if c.execute("SELECT DB_ID(?)",TARGET).fetchval() is None:
                c.execute(f"CREATE DATABASE [{TARGET}]")
                cls.addClassCleanup(_remove_excel_test_db)
                init_database()
                store.save_category({"name":"CPU","slug":"cpu"})
                store.save_category({"name":"RAM","slug":"ram"})
                store.save_product({"name":"CPU fixture","slug":"cpu-fixture","sku":"CPU-FIXTURE",
                                    "brand":"Test","category_slug":"cpu","best_price":500000,"stock_quantity":5})
        cls.client=cls.enterClassContext(TestClient(app))
        cls.headers={}
        for role in ("admin","customer","shipper"):
            response=cls.client.post("/api/auth/register",json={"full_name":"Excel test","email":role+"@excel.example.com","password":"Excel-test-only-2026"})
            if response.status_code!=200:raise RuntimeError("Test registration failed")
            data=response.json();cls.headers[role]={"Authorization":"Bearer "+data["access_token"]}
            if role!="customer":
                with db.session() as s:s.execute("UPDATE dbo.Users SET role=? WHERE id=?",(role,int(data["user"]["id"])))
        with db.session() as s:cls.actor=s.scalar("SELECT id FROM dbo.Users WHERE role='admin'")

    def preview(self,data,role="admin",status=200):
        response=self.client.post("/api/products/admin/import-preview",files={"file":("test.xlsx",data)},headers=self.headers.get(role,{}))
        self.assertEqual(response.status_code,status,response.text)
        return response.json().get("data")

    def commit(self,data,digest,status=200):
        response=self.client.post("/api/products/admin/import-excel",files={"file":("test.xlsx",data)},data={"digest":digest},headers=self.headers["admin"])
        self.assertEqual(response.status_code,status,response.text)
        return response.json().get("data")

    def test_01_permissions_and_template(self):
        data=workbook([row("EXCEL-PERM")])
        self.preview(data,None,401)
        for role in ("customer","shipper"):
            self.preview(data,role,403)
            self.assertEqual(self.client.get("/api/products/admin/import-template.xlsx",headers=self.headers[role]).status_code,403)
            self.assertEqual(self.client.post("/api/products/admin/import-excel",files={"file":("test.xlsx",data)},data={"digest":"0"*64},headers=self.headers[role]).status_code,403)
        response=self.client.get("/api/products/admin/import-template.xlsx",headers=self.headers["admin"])
        self.assertEqual(response.status_code,200)
        book=load_workbook(io.BytesIO(response.content))
        self.assertEqual(book.sheetnames,["San pham","Thong so","Huong dan"])
        self.assertEqual([c.value for c in book["San pham"][1]],excel.HEADERS)
        self.assertEqual(len(book["San pham"].data_validations.dataValidation),1)
        book.close()

    def test_02_atomic_create_stock_specs_idempotent(self):
        before=fingerprint(capture())
        data=workbook([row("EXCEL-ATOMIC-A",stock=3),row("EXCEL-ATOMIC-B")],
            [["EXCEL-ATOMIC-A","memory_type","DDR4","chuoi"],["EXCEL-ATOMIC-A","bus_speed_mhz",3200,"so"]])
        preview=self.preview(data)
        self.assertTrue(preview["can_import"])
        self.assertEqual(preview["counts"],{"new":2,"skipped":0,"error":0})
        self.assertEqual(fingerprint(capture()),before,"Preview must never write")
        original=excel.replace_specs
        calls=[]
        def late_failure(*args):
            calls.append(1)
            if len(calls)==2:raise RuntimeError("test late transaction failure")
            return original(*args)
        with patch.object(excel,"replace_specs",side_effect=late_failure):
            with self.assertRaises(RuntimeError):excel.commit(data,preview["digest"],self.actor)
        self.assertEqual(fingerprint(capture()),before,"Every row must roll back on late failure")
        result=self.commit(data,preview["digest"])
        self.assertEqual(result["created"],2)
        with db.session() as s:
            p=s.one("SELECT * FROM dbo.Products WHERE sku='EXCEL-ATOMIC-A'")
            self.assertEqual(p["stock_quantity"],3)
            self.assertEqual(len(embedded.read(p, "price_history_json")), 1)
            movements = [item for doc in s.all("SELECT * FROM dbo.StockDocuments")
                         for item in embedded.read(doc, "movements_json") if item["product_id"] == p["id"]]
            self.assertEqual([(item["stock_before"], item["stock_after"], item["quantity"]) for item in movements],
                             [(0, 3, 3)])
        product=store.product(p["slug"])
        self.assertEqual(product["specs"],{"memory_type":"DDR4","bus_speed_mhz":3200})
        self.assertEqual(len(product["images"]),2)
        after=fingerprint(capture())
        for table in before:
            if table not in ("SanPham","ThongSoSanPham","PhieuKho"):
                self.assertEqual(before[table],after[table],table)
        again=self.commit(data,preview["digest"])
        self.assertEqual((again["created"],again["skipped"]),(0,2))
        self.assertEqual(fingerprint(capture()),after)

    def test_03_invalid_file_rows_and_conflicts(self):
        before=fingerprint(capture())
        for bad in (row("EXCEL-NEG",price=-1),row("EXCEL-FLOAT",price=12.3),row("EXCEL-FORMULA",price="=1+2"),row("EXCEL-STOCK",stock=2147483648)):
            data=workbook([row("EXCEL-GOOD"),bad]);preview=self.preview(data)
            self.assertFalse(preview["can_import"])
            self.assertTrue(preview["errors"])
            self.commit(data,preview["digest"],409)
        duplicate=self.preview(workbook([row("EXCEL-DUP"),row("excel-dup")]))
        self.assertFalse(duplicate["can_import"])
        unknown=row("EXCEL-CATEGORY");unknown[2]="not-a-category"
        self.assertFalse(self.preview(workbook([unknown]))["can_import"])
        old=store.products(in_stock_only=False,limit=1)["data"][0]
        self.assertFalse(self.preview(workbook([row("EXCEL-SLUG",slug=old["slug"])]))["can_import"])
        data=workbook([row("EXCEL-HASH")]);preview=self.preview(data)
        self.commit(data,"0"*64,409)
        self.preview(workbook([row("EXCEL-LIMIT-"+str(i)) for i in range(501)]),status=400)
        self.preview(b"not an xlsx",status=400)
        self.assertEqual(fingerprint(capture()),before)

    def test_04_existing_catalog_export_and_combined_specs(self):
        existing=store.products(in_stock_only=False,limit=1)["data"][0]
        data=workbook([[existing["sku"],existing["name"],"CPU",existing["brand"],123,999]],
            headers=["Mã sản phẩm","Tên sản phẩm","Danh mục","Thương hiệu","Giá bán (VND)","Tồn kho"],offset=7)
        before=fingerprint(capture())
        preview=self.preview(data)
        self.assertEqual(preview["counts"]["skipped"],1)
        self.assertFalse(preview["can_import"])
        self.commit(data,preview["digest"])
        self.assertEqual(fingerprint(capture()),before)
        new=row("EXCEL-SPECS");new[10]='{"memory_type":"DDR4"}'
        duplicate=workbook([new],[["EXCEL-SPECS","memory_type","DDR5","chuoi"]])
        self.assertFalse(self.preview(duplicate)["can_import"])

    def test_05_import_100_rows_and_recheck_races(self):
        before=capture()
        data=workbook([row("EXCEL-BULK-"+str(i),price="899.000") for i in range(100)])
        preview=self.preview(data)
        self.assertEqual(preview["counts"]["new"],100)
        result=self.commit(data,preview["digest"])
        self.assertEqual(result["created"],100)
        after=capture()
        self.assertEqual(len(after["SanPham"]["rows"]),len(before["SanPham"]["rows"])+100)
        def history_count(snapshot):
            return sum(len(json.loads(row["lich_su_gia"])) for row in snapshot["SanPham"]["rows"])
        self.assertEqual(history_count(after), history_count(before) + 100)
        old_ids={r["ma"] for r in before["SanPham"]["rows"]}
        self.assertCountEqual([r for r in after["SanPham"]["rows"] if r["ma"] in old_ids],before["SanPham"]["rows"])
        data=workbook([row("EXCEL-RACE-1",slug="excel-race"),row("EXCEL-RACE-2")])
        preview=self.preview(data)
        store.save_product({"sku":"EXCEL-RACE-OTHER","name":"Race fixture","slug":"excel-race","brand":"Test","category_slug":"ram","best_price":1,"stock_quantity":0})
        before_conflict=fingerprint(capture())
        self.commit(data,preview["digest"],409)
        self.assertEqual(fingerprint(capture()),before_conflict)

    def test_06_export_without_worksheet_dimensions(self):
        self.assertIs(excel.spec_value("rgb",False,"luan_ly"),False)
        self.assertIs(excel.spec_value("rgb",0,"luan_ly"),False)
        raw=workbook([row("EXCEL-NO-DIM")],[["EXCEL-NO-DIM","memory_type","DDR4","chuoi"]],offset=7)
        output=io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(raw)) as source,zipfile.ZipFile(output,"w",zipfile.ZIP_DEFLATED) as target:
            for name in source.namelist():
                content=source.read(name)
                if name.startswith("xl/worksheets/sheet"):
                    content=re.sub(rb'<dimension\b[^>]*/>',b'',content)
                target.writestr(name,content)
        preview=self.preview(output.getvalue())
        self.assertTrue(preview["can_import"])
        self.assertEqual(preview["counts"]["new"],1)


if __name__=="__main__":
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(ProductExcelTests))
    sys.exit(0 if result and result.wasSuccessful() else 1)
