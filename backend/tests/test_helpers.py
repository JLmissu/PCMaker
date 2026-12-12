"""Pure checks for SQL transport, hardware rules and test isolation."""
from pathlib import Path
import subprocess
import sys
import unittest
from decimal import Decimal
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.models.product_model import validate_product_specs
from app.services.compatibility import HardwareCompatibilityChecker
from sql_data import database_batches,literal,split_batches


class BackendHelperTests(unittest.TestCase):
    def test_catalog_queries_use_the_14_table_columns(self):
        from app.database.vietnamese import translate_sql, logical_column
        sql, params = translate_sql(
            "SELECT images_json FROM dbo.Products WHERE product_slug=?", ("cpu-model",))
        self.assertEqual(sql, "SELECT hinh_anh FROM dbo.SanPham WHERE duong_dan_san_pham=?")
        self.assertEqual(params, ("cpu-model",))
        self.assertEqual(logical_column("duong_dan_san_pham"), "slug")

    def test_go_in_strings_identifiers_and_nested_comments_is_not_a_separator(self):
        batch="SELECT N'first\nGO\nsecond''quoted', [first\nGO\nsecond], \"first\nGO\nsecond\";\n/* outer\n/* nested */\nGO\n*/\n"
        self.assertEqual(list(split_batches(batch+"GO -- end\nSELECT 2;\nGO 2\n")),[batch,"SELECT 2;\n","SELECT 2;\n"])

    def test_retarget_requires_known_header_and_keeps_literal_data(self):
        script=("-- Database QuanLyLinhKienMayTinh\nUSE [master];\nGO\n"
                "IF DB_ID(N'QuanLyLinhKienMayTinh') IS NULL EXEC(N'CREATE DATABASE [QuanLyLinhKienMayTinh]');\nGO\n"
                "USE [QuanLyLinhKienMayTinh];\nGO\nSELECT N'QuanLyLinhKienMayTinh';\nGO\n")
        result=database_batches(script,"KiemThuTransport")
        self.assertIn("[KiemThuTransport]",result[2])
        self.assertEqual(result[3],"SELECT N'QuanLyLinhKienMayTinh';\n")
        for bad in ("USE [some_other_database];",script.replace("USE [master]","USE [Other]")):
            with self.assertRaises(ValueError):
                database_batches(bad,"KiemThuTransport")
        with self.assertRaises(ValueError):
            database_batches(script,"bad];DROP DATABASE x--")

    def test_specs_reject_nan_infinity_alias_collisions_and_wrong_types(self):
        for specs in ({"cong_suat_tdp_w":float("nan")},{"tdp_watt":float("inf")},
                      {"tdp_watt":65,"cong_suat_tdp_w":65},{"loai_bo_nho":3},
                      {"unknown":float("nan")},{"de_cam_duoc_ho_tro":[]},
                      {"so_thanh_moi_bo":1.5}):
            with self.subTest(specs=specs),self.assertRaises(ValueError):
                validate_product_specs(specs)
        self.assertEqual(validate_product_specs({"cong_suat_tdp_w":65,"de_cam":"AM4"}),{"tdp_watt":65,"socket":"AM4"})

    def test_legacy_invalid_specs_report_error_instead_of_crashing(self):
        for specs in ({"tdp_watt":"invalid"},{"socket":[]},{"memory_type":123}):
            result=HardwareCompatibilityChecker.check_build([{"category_slug":"cpu","specs":specs}])
            self.assertEqual(result["status"],"incompatible")
            self.assertIn("INVALID_SPEC",[i["code"] for i in result["issues"]])

    def test_category_rules_and_physical_fit_are_enforced(self):
        categories=[{"slug":"cpu","required_in_build":True,"allow_multiple":False}]
        cpu={"category_slug":"cpu","quantity":1,"specs":{"socket":"AM4","tdp_watt":65}}
        self.assertEqual(HardwareCompatibilityChecker.check_build([cpu],categories)["status"],"compatible")
        self.assertEqual(HardwareCompatibilityChecker.check_build([{**cpu,"quantity":2}],categories)["status"],"incompatible")
        cooler={"category_slug":"cooler","specs":{"height_mm":180,"supported_sockets":["AM4"]}}
        case={"category_slug":"case","specs":{"max_cooler_height_mm":170}}
        result=HardwareCompatibilityChecker.check_build([cpu,cooler,case],categories)
        self.assertEqual(result["status"],"incompatible")
        self.assertIn("COOLER_TOO_TALL",[i["code"] for i in result["issues"] if i["severity"]=="error"])

    def test_ram_does_not_require_stick_counts_or_enforce_slot_counts(self):
        categories=[{"slug":"motherboard","required_in_build":True,"allow_multiple":False},
                    {"slug":"ram","required_in_build":True,"allow_multiple":True}]
        for board_specs,ram_specs in (
            ({"memory_type":["DDR4"]},{"memory_type":"ddr4"}),
            ({"memory_type":"DDR4","ram_slots":1},{"memory_type":"DDR4","sticks_per_kit":2}),
        ):
            with self.subTest(board_specs=board_specs,ram_specs=ram_specs):
                result=HardwareCompatibilityChecker.check_build([
                    {"category_slug":"motherboard","specs":board_specs},
                    {"category_slug":"ram","quantity":2,"specs":ram_specs},
                ],categories)
                self.assertEqual(result["status"],"compatible")
                self.assertEqual(result["issues"],[])

    def test_ram_still_checks_memory_type_and_warns_about_bus_speed(self):
        categories=[{"slug":"motherboard","required_in_build":True,"allow_multiple":False},
                    {"slug":"ram","required_in_build":True,"allow_multiple":True}]
        board={"category_slug":"motherboard","specs":{"memory_type":["DDR4"],"max_memory_speed_mhz":3200}}
        ram={"category_slug":"ram","specs":{"memory_type":"DDR4","bus_speed_mhz":3200}}
        cases=[
            ([board,{**ram,"specs":{"memory_type":"DDR5"}}],"incompatible","RAM_TYPE_MISMATCH"),
            ([board,{**ram,"specs":{"memory_type":"DDR4","bus_speed_mhz":3600}}],"warning","RAM_BUS_LIMIT"),
            ([board,{**ram,"specs":{}}],"incomplete","MISSING_COMPATIBILITY_SPEC"),
            ([{**board,"specs":{}},ram],"incomplete","MISSING_COMPATIBILITY_SPEC"),
            ([board,ram,{**ram,"specs":{"memory_type":"DDR5"}}],"incompatible","RAM_TYPE_MISMATCH"),
        ]
        for items,status,code in cases:
            with self.subTest(status=status,code=code,items=items):
                result=HardwareCompatibilityChecker.check_build(items,categories)
                self.assertEqual(result["status"],status)
                self.assertIn(code,[i["code"] for i in result["issues"]])
                self.assertNotIn("RAM_SLOTS_EXCEEDED",[i["code"] for i in result["issues"]])

    def test_ram_uses_one_memory_standard_even_on_a_dual_standard_mainboard(self):
        categories=[{"slug":"motherboard","required_in_build":True,"allow_multiple":False},
                    {"slug":"ram","required_in_build":True,"allow_multiple":True}]
        board={"category_slug":"motherboard","specs":{"memory_type":["DDR4","DDR5"]}}
        for selected in ("DDR4","DDR5"):
            items=[board,{"category_slug":"ram","quantity":2,"specs":{"memory_type":selected}},
                   {"category_slug":"ram","specs":{"memory_type":selected.lower()}}]
            self.assertEqual(HardwareCompatibilityChecker.check_build(items,categories)["status"],"compatible")
        mixed=[{"category_slug":"ram","specs":{"memory_type":"DDR4"}},
               {"category_slug":"ram","specs":{"memory_type":"ddr5"}}]
        for items in ([board]+mixed,mixed,[board,{"category_slug":"ram","specs":{"memory_type":["DDR4","DDR5"]}}]):
            with self.subTest(items=items):
                result=HardwareCompatibilityChecker.check_build(items,categories)
                self.assertEqual(result["status"],"incompatible")
                self.assertIn("RAM_TYPE_MIXED",[i["code"] for i in result["issues"] if i["severity"]=="error"])

    def test_test_runners_refuse_preloaded_production_configuration(self):
        backend=Path(__file__).resolve().parents[1]
        for name,expected in (
            ("test_schema14.py","Run this test in a fresh process"),
            ("test_product_excel.py","Refusing to access a non-test database"),
        ):
            script=("from app import config; config.SQL_DATABASE='QuanLyLinhKienMayTinh'; "
                    "import runpy; runpy.run_path("+repr(str(backend/"tests"/name))+",run_name='__main__')")
            result=subprocess.run([sys.executable,"-c",script],cwd=backend,capture_output=True,text=True)
            self.assertNotEqual(result.returncode,0)
            self.assertIn(expected,result.stderr)

    def test_sql_number_literals_are_finite(self):
        for value in (float("nan"),float("inf"),Decimal("Infinity")):
            with self.assertRaises(ValueError):
                literal(value)

    def test_recommendation_schema_is_supported_by_installed_gemini_sdk(self):
        from google import genai
        from google.genai import _transformers
        from app.services.ai_service import SuggestedBuild
        client=genai.Client(api_key="local-schema-check-only")
        try:
            schema=_transformers.t_schema(client,SuggestedBuild)
            self.assertEqual(schema.type.value,"OBJECT")
        finally:
            client.close()

    def test_ai_wire_request_uses_json_schema_instead_of_unsupported_response_schema(self):
        import asyncio
        import json
        from google import genai
        from google.genai import types
        from app.services.ai_service import GeminiAIService
        client=genai.Client(api_key="local-wire-schema-check-only")
        self.addCleanup(client.close)
        service=object.__new__(GeminiAIService)
        service.client=client
        requests=[]
        def request(http_method,path,request_dict,http_options=None):
            requests.append(request_dict)
            return types.HttpResponse(body=json.dumps({"candidates":[{"content":{"parts":[{"text":"{\"items\":[]}"}],"role":"model"},"finishReason":"STOP"}]}))
        assessment={"items":[],"compatibility":{"status":"incomplete","issues":[]}}
        with patch.object(client._api_client,"request",side_effect=request),\
             patch("app.services.ai_service.store.build_parts",return_value=[]),\
             patch("app.services.ai_service.store.ai_inventory",return_value=[]),\
             patch("app.services.ai_service.store.categories",return_value=[]),\
             patch("app.services.ai_service.store.assess_build",return_value=assessment):
            asyncio.run(service._suggest_once("test",None,None,""))
        wire=requests[0]["generationConfig"]
        self.assertIn("responseJsonSchema",wire)
        self.assertNotIn("responseSchema",wire)
        self.assertFalse(wire["responseJsonSchema"]["additionalProperties"])

    def test_cors_accepts_local_frontend_and_rejects_unknown_origin(self):
        from fastapi.testclient import TestClient
        from main import app
        client=TestClient(app)
        for origin,status in (("http://127.0.0.1:5173",200),("https://unconfigured.example",400)):
            response=client.options("/api/products/",headers={"Origin":origin,"Access-Control-Request-Method":"GET"})
            self.assertEqual(response.status_code,status)
            if status==200:
                self.assertEqual(response.headers["access-control-allow-origin"],origin)
            else:
                self.assertNotIn("access-control-allow-origin",response.headers)
        client.close()

    def test_catalog_filters_reject_values_outside_sql_limits_before_querying(self):
        from fastapi.testclient import TestClient
        from main import app
        client=TestClient(app,raise_server_exceptions=False)
        self.addCleanup(client.close)
        for query in ("min_price="+str(10**50),"max_price="+str(10**50),"page="+str(10**50)):
            with self.subTest(query=query),patch("app.api.products.store.products",return_value={}) as products:
                response=client.get("/api/products/?"+query)
                self.assertEqual(response.status_code,422)
                products.assert_not_called()

    def test_cpu_ram_and_declared_mainboard_cpu_storage_support(self):
        categories=[]
        cpu={"sku":"CPU-A","category_slug":"cpu","specs":{"socket":"AM4","tdp_watt":65,"memory_type":"DDR4"}}
        board={"category_slug":"motherboard","specs":{"socket":"AM4","memory_type":["DDR4","DDR5"],
               "supported_cpu_skus":["CPU-B"],"supported_storage_interfaces":["NVMe"]}}
        ram={"category_slug":"ram","specs":{"memory_type":"DDR5"}}
        ssd={"category_slug":"ssd","specs":{"interface":"SATA"}}
        result=HardwareCompatibilityChecker.check_build([cpu,board,ram,ssd],categories)
        self.assertEqual(result["status"],"incompatible")
        self.assertTrue({"CPU_MODEL_MISMATCH","CPU_RAM_TYPE_MISMATCH","SSD_INTERFACE_MISMATCH"}.issubset({i["code"] for i in result["issues"]}))
        board["specs"]["supported_cpu_skus"]=["cpu-a"]
        ram["specs"]["memory_type"]="DDR4"
        ssd["specs"]["interface"]="PCIe Gen4"
        result=HardwareCompatibilityChecker.check_build([cpu,board,ram,ssd],categories)
        self.assertEqual(result["status"],"compatible")
        self.assertIn("CPU_BIOS_SUPPORT",result["unchecked_checks"])

    def test_crawler_does_not_choose_an_ambiguous_variant_or_invalid_price(self):
        import asyncio
        import httpx
        from crawlers.price_updater import PriceCrawlerService
        for url in (None,123,"http://shop.example/product","https://[bad]"):
            with self.subTest(url=url):
                self.assertIsNone(asyncio.run(PriceCrawlerService().fetch_online_price(url)))
        payload={"product":{"variants":[{"sku":"other","price":"200000"},{"sku":"wanted","price":"123456.00"}]}}
        client=httpx.AsyncClient(transport=httpx.MockTransport(lambda request:httpx.Response(200,json=payload)))
        with patch("crawlers.price_updater.httpx.AsyncClient",return_value=client):
            self.assertIsNone(asyncio.run(PriceCrawlerService().fetch_online_price("https://shop.example/products/test")))
        for price,expected in (("123456.00",{"price":123456}),("NaN",None),("Infinity",None),(str(10**50),None)):
            payload={"product":{"variants":[{"sku":"other","price":"200000"},{"sku":"wanted","price":price}]}}
            client=httpx.AsyncClient(transport=httpx.MockTransport(lambda request:httpx.Response(200,json=payload)))
            with patch("crawlers.price_updater.httpx.AsyncClient",return_value=client):
                self.assertEqual(asyncio.run(PriceCrawlerService().fetch_online_price("https://shop.example/products/test",sku="wanted")),expected)

    def test_custom_export_does_not_overwrite_the_default_manifest(self):
        import export_ssms
        schema=(export_ssms.SQL_DIRECTORY/"schema_14.sql").read_text(encoding="utf-8")
        with TemporaryDirectory(prefix="kiemthu_export_",dir=Path(__file__).resolve().parent) as directory:
            root=Path(directory)
            (root/"schema_14.sql").write_text(schema,encoding="utf-8")
            manifest=root/"ssms_export_14_manifest.json"
            manifest.write_text("preserve-default-manifest",encoding="utf-8")
            with patch.object(export_ssms,"SQL_DIRECTORY",root),patch.object(export_ssms,"capture",return_value={}):
                export_ssms.export(root/"custom.sql")
            self.assertEqual(manifest.read_text(encoding="utf-8"),"preserve-default-manifest")
            self.assertTrue((root/"custom_manifest.json").is_file())

    def test_igpu_office_builds_make_discrete_gpu_optional_and_keep_parts_linked(self):
        from app.services.compatibility import cpu_has_igpu
        from app.services.build_candidates import build_candidates, classify_workload
        self.assertEqual(classify_workload("Học tập mảng Công nghệ thông tin (IT), lập trình phần mềm"),"study_it_code")
        self.assertEqual(classify_workload("Học tập mảng Kinh tế, Ngoại ngữ, đại cương"),"office_general")
        self.assertEqual(classify_workload("Thiết kế đồ họa, dựng video và render 3D"),"graphics_work")
        self.assertEqual(classify_workload("Chơi game (Gaming)"),"gaming")
        cpu_igpu={"_id":"1","sku":"CPU-INTEL-I3-13100","name":"CPU Intel Core i3-13100","category_slug":"cpu",
                  "best_price":3190000,"specs":{"socket":"LGA1700","tdp_watt":60,"memory_type":["DDR4","DDR5"]}}
        cpu_no_igpu={"_id":"2","sku":"CPU-INTEL-12100F","name":"CPU Intel Core i3-12100F","category_slug":"cpu",
                     "best_price":1750000,"specs":{"socket":"LGA1700","tdp_watt":58,"memory_type":["DDR4","DDR5"]}}
        self.assertTrue(cpu_has_igpu(cpu_igpu))
        self.assertFalse(cpu_has_igpu(cpu_no_igpu))

        board={"_id":"3","sku":"MB-B760M","name":"Mainboard B760M DDR4","category_slug":"motherboard",
               "best_price":2100000,"specs":{"socket":"LGA1700","form_factor":"Micro-ATX","memory_type":["DDR4"]}}
        board_am5={"_id":"4","sku":"MB-B650M","name":"Mainboard B650M DDR5","category_slug":"motherboard",
                   "best_price":2990000,"specs":{"socket":"AM5","form_factor":"Micro-ATX","memory_type":["DDR5"]}}
        ram={"_id":"5","sku":"RAM-D4","name":"RAM 16GB DDR4","category_slug":"ram",
             "best_price":930000,"specs":{"memory_type":"DDR4","capacity_gb":16}}
        gpu={"_id":"6","sku":"VGA-RX6600","name":"RX 6600","category_slug":"gpu",
             "best_price":5290000,"specs":{"tdp_watt":132,"recommended_psu_watt":500,"length_mm":240}}
        ssd={"_id":"7","sku":"SSD-NV2","name":"SSD 500GB","category_slug":"ssd",
             "best_price":899000,"specs":{"capacity_gb":500,"interface":"PCIe Gen4"}}
        psu={"_id":"8","sku":"PSU-550W","name":"PSU 550W","category_slug":"psu",
             "best_price":890000,"specs":{"psu_wattage":550}}
        case={"_id":"9","sku":"CASE-MATX","name":"Case mATX","category_slug":"case",
              "best_price":800000,"specs":{"supported_form_factors":["Micro-ATX"],"max_gpu_length_mm":300,"max_cooler_height_mm":160}}

        res_igpu=HardwareCompatibilityChecker.check_build([cpu_igpu,board,ram,ssd,psu,case])
        self.assertEqual(res_igpu["status"],"compatible")
        self.assertTrue(res_igpu["cpu_has_igpu"])

        res_f=HardwareCompatibilityChecker.check_build([cpu_no_igpu,board,ram,ssd,psu,case])
        self.assertEqual(res_f["status"],"incomplete")
        self.assertIn("MISSING_REQUIRED_CATEGORY",[i["code"] for i in res_f["issues"]])

        categories=[
            {"slug":s,"name":s,"required_in_build":s!="cooler","allow_multiple":s in {"ram","ssd"}}
            for s in ("cpu","motherboard","ram","gpu","ssd","psu","case")
        ]
        cands=build_candidates([cpu_igpu,cpu_no_igpu,board,board_am5,ram,gpu,ssd,psu,case],[],categories,15000000,"Làm việc văn phòng")
        self.assertTrue(len(cands)>=1)
        top_ids={i["product_id"] for i in cands[0]["items"]}
        self.assertIn("1",top_ids)
        self.assertIn("3",top_ids)
        self.assertNotIn("4",top_ids)
        self.assertNotIn("6",top_ids)

        gaming_cands=build_candidates([cpu_igpu,cpu_no_igpu,board,board_am5,ram,gpu,ssd,psu,case],[],categories,15000000,"Chơi game (Gaming)")
        self.assertTrue(len(gaming_cands)>=1)
        gaming_top_ids={i["product_id"] for i in gaming_cands[0]["items"]}
        self.assertIn("6",gaming_top_ids)
        self.assertIn("3",gaming_top_ids)
        self.assertNotIn("4",gaming_top_ids)

    def test_vision_image_resize_cache_and_catalog_matching(self):
        import asyncio
        import io
        from fastapi import HTTPException
        from PIL import Image
        from app.services.vision_service import (
            VisionComponentResult,
            VisionRecognitionService,
            _VISION_CACHE,
            match_catalog_products,
            prepare_vision_image,
        )

        # 1. Oversized image is resized to <= VISION_MAX_DIMENSION (1024px) and normalized to WebP
        from app.services.vision_service import VISION_MAX_DIMENSION
        buf=io.BytesIO()
        Image.new("RGB",(2000,1500),(30,40,50)).save(buf,format="PNG")
        webp_bytes,digest,dims=prepare_vision_image(buf.getvalue())
        self.assertLessEqual(max(dims),VISION_MAX_DIMENSION)
        self.assertEqual(len(digest),64)
        self.assertTrue(len(webp_bytes)>0)

        with self.assertRaises(HTTPException) as bad:
            prepare_vision_image(b"not-a-valid-image")
        self.assertEqual(bad.exception.status_code,400)

        # 2. Local zero-token catalog matching ranks exact model + category first
        catalog=[
            {"_id":"10","category_slug":"gpu","brand":"MSI","sku":"VGA-MSI-3060-12G","name":"Card man hinh MSI GeForce RTX 3060 Ventus 2X 12G OC","best_price":10500000,"stock_quantity":10,"specs":{}},
            {"_id":"11","category_slug":"cpu","brand":"Intel","sku":"CPU-INTEL-12400F","name":"Intel Core i5-12400F","best_price":3890000,"stock_quantity":20,"specs":{}},
        ]
        rec={"is_pc_component":True,"category_slug":"gpu","brand":"MSI","model_name":"RTX 3060 Ventus 2X","keywords":["RTX 3060","12G"],"confidence":0.95,"summary":"Card MSI RTX 3060."}
        matches=match_catalog_products(rec,catalog)
        self.assertEqual(len(matches),1)
        self.assertEqual(matches[0]["_id"],"10")

        # 3. SHA-256 cache serves repeated image with 0 tokens without calling Gemini twice
        _VISION_CACHE.clear()
        service=object.__new__(VisionRecognitionService)
        calls=[]
        def fake_gemini(_webp):
            calls.append(1)
            return VisionComponentResult(**rec),{"prompt_tokens":310,"output_tokens":55,"total_tokens":365,"model":"test-vision"}

        with patch.object(service,"_call_gemini_vision",side_effect=fake_gemini),\
             patch("app.services.vision_service.store.products",return_value={"data":catalog}):
            first=asyncio.run(service.recognize_and_match(buf.getvalue()))
            second=asyncio.run(service.recognize_and_match(buf.getvalue()))
        self.assertEqual(len(calls),1)
        self.assertFalse(first["meta"]["cached"])
        self.assertEqual(first["meta"]["tokens_used"],365)
        self.assertTrue(second["meta"]["cached"])
        self.assertEqual(second["meta"]["tokens_used"],0)
        self.assertEqual(second["matches"][0]["_id"],"10")

        # 4. Out-of-catalog desktop CPU returns compatible Mainboard/RAM/Cooler companions & external_owned_part
        from app.services.vision_service import find_compatible_companions
        ext_catalog=[
            {"_id":"20","category_slug":"motherboard","brand":"MSI","sku":"MB-B760","name":"MSI B760M DDR4","best_price":2100000,"stock_quantity":5,"specs":{"socket":"LGA1700","memory_type":["DDR4"],"form_factor":"Micro-ATX"}},
            {"_id":"21","category_slug":"ram","brand":"Kingston","sku":"RAM-D4","name":"RAM 16GB DDR4","best_price":930000,"stock_quantity":10,"specs":{"memory_type":"DDR4","capacity_gb":16}},
            {"_id":"22","category_slug":"cooler","brand":"ID","sku":"COOL-1","name":"SE-214-XT","best_price":350000,"stock_quantity":10,"specs":{"supported_sockets":["LGA1700","AM4"],"height_mm":150}},
        ]
        ext_rec={"is_pc_component":True,"is_desktop_pc":True,"category_slug":"cpu","brand":"Intel","model_name":"Intel Core i5-12600K","socket":"LGA1700","memory_type":["DDR4","DDR5"],"tdp_watt":125,"has_igpu":True,"keywords":["i5-12600K"]}
        comp=find_compatible_companions(ext_rec,ext_catalog,"deadbeef123456")
        self.assertTrue(comp["socket_supported"])
        self.assertIsNotNone(comp["external_owned_part"])
        self.assertTrue(comp["external_owned_part"]["external"])
        self.assertEqual(comp["external_owned_part"]["specs"]["socket"],"LGA1700")
        self.assertEqual(len(comp["compatible_companions"]["motherboards"]),1)
        self.assertEqual(len(comp["compatible_companions"]["rams"]),1)
        self.assertEqual(len(comp["compatible_companions"]["coolers"]),1)

        # 5. Out-of-catalog legacy-socket desktop CPU (e.g. Core i9-9900K, LGA1151) STILL returns external_owned_part
        #    and compatible DDR4 RAM + LGA1151 coolers, and build_candidates builds valid remaining parts within budget
        #    keeping GPU near ~30% of budget and preserving owned/skipped component budget share (NOT dumping into GPU).
        ext_catalog_legacy = ext_catalog + [
            {"_id":"23","category_slug":"cooler","brand":"ID","sku":"COOL-1151","name":"SE-214-XT","best_price":350000,"stock_quantity":10,"specs":{"supported_sockets":["LGA1700","LGA1151","AM4"],"height_mm":150}},
            {"_id":"24","category_slug":"gpu","brand":"ASUS","sku":"VGA-RX6600","name":"ASUS Dual Radeon RX 6600 8GB","best_price":5290000,"stock_quantity":5,"specs":{"tdp_watt":132,"recommended_psu_watt":500,"length_mm":240}},
            {"_id":"28","category_slug":"gpu","brand":"MSI","sku":"VGA-5060TI","name":"MSI GeForce RTX 5060 Ti 8GB","best_price":10550000,"stock_quantity":5,"specs":{"tdp_watt":180,"recommended_psu_watt":550,"length_mm":227}},
            {"_id":"25","category_slug":"ssd","brand":"Kingston","sku":"SSD-500","name":"SSD 500GB NVMe","best_price":900000,"stock_quantity":10,"specs":{"capacity_gb":500,"interface":"PCIe Gen4"}},
            {"_id":"26","category_slug":"psu","brand":"Corsair","sku":"PSU-550","name":"PSU 550W","best_price":1100000,"stock_quantity":10,"specs":{"psu_wattage":550}},
            {"_id":"27","category_slug":"case","brand":"Xigmatek","sku":"CASE-1","name":"Case ATX","best_price":900000,"stock_quantity":10,"specs":{"supported_form_factors":["ATX","Micro-ATX"],"max_gpu_length_mm":320,"max_cooler_height_mm":160}},
        ]
        legacy_rec={"is_pc_component":True,"is_desktop_pc":True,"category_slug":"cpu","brand":"Intel","model_name":"Core i9-9900K","keywords":["Intel","i9-9900K","CPU","Desktop"]}
        legacy_comp=find_compatible_companions(legacy_rec,ext_catalog_legacy,"cafe1234567890")
        self.assertFalse(legacy_comp["socket_supported"])
        ext_i9=legacy_comp["external_owned_part"]
        self.assertIsNotNone(ext_i9)
        self.assertEqual(ext_i9["specs"]["socket"],"LGA1151")
        self.assertEqual(ext_i9["specs"]["memory_type"],["DDR4"])
        self.assertEqual(ext_i9["specs"]["tdp_watt"],95)
        self.assertTrue(ext_i9["specs"]["has_igpu"])
        self.assertEqual(len(legacy_comp["compatible_companions"]["motherboards"]),0)
        self.assertEqual(len(legacy_comp["compatible_companions"]["rams"]),1)
        self.assertEqual(len(legacy_comp["compatible_companions"]["coolers"]),1)

        from app.services.build_candidates import build_candidates
        categories=[
            {"slug":s,"name":s,"required_in_build":s!="cooler","allow_multiple":s in {"ram","ssd"}}
            for s in ("cpu","motherboard","ram","gpu","ssd","psu","case","cooler")
        ]
        legacy_gaming=build_candidates(ext_catalog_legacy,[ext_i9],categories,15000000,"Chơi game (Gaming)")
        self.assertTrue(len(legacy_gaming)>=1)
        lg_ids={i["product_id"] for i in legacy_gaming[0]["items"]}
        self.assertIn("21",lg_ids)     # DDR4 RAM
        self.assertIn("24",lg_ids)     # Balanced ~30-35% GPU (RX 6600)
        self.assertNotIn("28",lg_ids)  # Must NOT dump owned CPU/board share into 10.55M RTX 5060 Ti
        self.assertIn("23",lg_ids)     # LGA1151 Cooler
        self.assertNotIn("20",lg_ids)  # No incompatible LGA1700 motherboard
        self.assertLessEqual(legacy_gaming[0]["total_price"],10200000)

        # 6. Non-CPU desktop component (GPU) also builds an external_owned_part; mobile/laptop chip does not
        gpu_comp=find_compatible_companions({"is_pc_component":True,"is_desktop_pc":True,"category_slug":"gpu","brand":"NVIDIA","model_name":"RTX 4070","keywords":["RTX 4070"]},ext_catalog_legacy,"abcd1234567890")
        self.assertIsNotNone(gpu_comp["external_owned_part"])
        self.assertEqual(gpu_comp["external_owned_part"]["category_slug"],"gpu")
        self.assertEqual(gpu_comp["external_owned_part"]["specs"]["tdp_watt"],200)

        mobile_comp=find_compatible_companions({"is_pc_component":True,"is_desktop_pc":False,"category_slug":"cpu","brand":"AMD","model_name":"Ryzen Mobile Processor","keywords":["Ryzen","mobile"]},ext_catalog_legacy,"mob1234567890")
        self.assertIsNone(mobile_comp["external_owned_part"])

        # 7. Empty memory_type RAM must NOT falsely match, and GPU companions return compatible PSU/Case
        ram_missing_mem={"_id":"99","category_slug":"ram","brand":"NoSpec","sku":"RAM-EMPTY","name":"RAM Unknown","best_price":500000,"stock_quantity":5,"specs":{}}
        comp_strict=find_compatible_companions(legacy_rec,ext_catalog_legacy+[ram_missing_mem],"cafe1234567890")
        self.assertNotIn("99",[r["_id"] for r in comp_strict["compatible_companions"]["rams"]])
        self.assertTrue(len(gpu_comp["compatible_companions"]["psus"])>=1)
        self.assertTrue(len(gpu_comp["compatible_companions"]["cases"])>=1)

    def test_igpu_edge_cases_workload_negation_rate_limit_and_excel_dropdown(self):
        import asyncio
        import io
        from fastapi import HTTPException
        from openpyxl import load_workbook
        from app.api.ai_consultant import _enforce_rate_limit, _rate_windows
        from app.services.build_candidates import classify_workload
        from app.services.compatibility import cpu_has_igpu
        from app.services.excel_templates import build_inventory_export_workbook

        # LGA1151 / LGA1150 & AMD GT APU iGPU detection synced with frontend
        self.assertTrue(cpu_has_igpu({"sku": "EXT", "name": "Intel Pentium G5400", "specs": {"socket": "LGA1151"}}))
        self.assertTrue(cpu_has_igpu({"sku": "EXT", "name": "Intel Core i7-4790K", "specs": {"socket": "LGA1150"}}))
        self.assertTrue(cpu_has_igpu({"sku": "EXT", "name": "AMD Ryzen 5 5600GT", "specs": {"socket": "AM4"}}))
        self.assertFalse(cpu_has_igpu({"sku": "EXT", "name": "Intel Core i5-12400F", "specs": {"socket": "LGA1700"}}))

        # Workload negation ("không chơi game") must not route to gaming
        self.assertEqual(classify_workload("Học lập trình web không chơi game, dùng Docker"), "study_it_code")
        self.assertEqual(classify_workload("Làm việc văn phòng không cần card rời"), "office_general")

        # Rate limiter enforces cap and prunes stale keys
        _rate_windows["suggest"].clear()
        _rate_windows["suggest"]["ip:stale"] = [0.0]
        for _ in range(3):
            _enforce_rate_limit("suggest", "ip:active", limit=3, detail="limit")
        with self.assertRaises(HTTPException) as limited:
            _enforce_rate_limit("suggest", "ip:active", limit=3, detail="limit")
        self.assertEqual(limited.exception.status_code, 429)
        _rate_windows["suggest"].clear()

        # Excel template dropdown points strictly to data rows (A9:A{8+N}) excluding A8 header
        sample_products = [
            {"sku": "SKU-01", "name": "Part 1", "stock_quantity": 5, "best_price": 1000000},
            {"sku": "SKU-02", "name": "Part 2", "stock_quantity": 2, "best_price": 2000000},
            {"sku": "SKU-03", "name": "Part 3", "stock_quantity": 0, "best_price": 3000000},
        ]
        resp = build_inventory_export_workbook(sample_products, [], template_only=True)

        async def collect(streaming):
            chunks = []
            async for part in streaming.body_iterator:
                chunks.append(part)
            return b"".join(chunks)

        wb = load_workbook(io.BytesIO(asyncio.run(collect(resp))))
        try:
            self.assertEqual(wb["Ton kho"]["A8"].value, "ma_hang")
            self.assertEqual(wb["Ton kho"]["A9"].value, "SKU-01")
            self.assertEqual(wb["Ton kho"]["A11"].value, "SKU-03")
            formulas = [dv.formula1 for dv in wb["Mau nhap"].data_validations.dataValidation]
            self.assertEqual(formulas, ["'Ton kho'!$A$9:$A$11"])
        finally:
            wb.close()

    def test_ai_build_logic_fixes_slots_owned_non_igpu_preferences_and_budget_floor(self):
        from app.services.build_candidates import (
            build_candidates,
            extract_preferences,
            minimum_required_budget,
        )
        from app.services.compatibility import DEFAULT_CATEGORIES, HardwareCompatibilityChecker

        # 1. M.2 slots compatibility check (while keeping RAM slot count unrestricted per spec)
        board_2ram_1m2 = {
            "_id": "m1", "category_slug": "motherboard", "sku": "MB-H610", "name": "MSI PRO H610M-E DDR4",
            "best_price": 1600000, "quantity": 1,
            "specs": {"socket": "LGA1700", "memory_type": ["DDR4"], "form_factor": "Micro-ATX",
                      "supported_storage_interfaces": ["NVMe", "SATA"], "ram_slots": 2, "m2_slots": 1},
        }
        ssd_nvme_2 = {
            "_id": "s1", "category_slug": "ssd", "sku": "SSD-M2", "name": "SSD NVMe 500GB M.2",
            "best_price": 900000, "quantity": 2, "specs": {"interface": "PCIe Gen4 NVMe", "form_factor": "M.2", "capacity_gb": 500},
        }
        slot_check = HardwareCompatibilityChecker.check_build([board_2ram_1m2, ssd_nvme_2], [])
        slot_codes = {i["code"] for i in slot_check["issues"]}
        self.assertIn("M2_SLOTS_EXCEEDED", slot_codes)

        # 2. extract_preferences parses brands, RAM/SSD capacity, white/black case, AIO; ignores "16GB-32GB" range
        prefs = extract_preferences("Muốn CPU AMD Ryzen, card NVIDIA RTX, RAM 32GB, SSD 1TB, case màu trắng, tản nước AIO")
        self.assertEqual(prefs["cpu_brand"], "amd")
        self.assertEqual(prefs["gpu_brand"], "nvidia")
        self.assertEqual(prefs["min_ram_gb"], 32)
        self.assertEqual(prefs["min_ssd_gb"], 1000)
        self.assertEqual(prefs["case_color"], "white")
        self.assertTrue(prefs["prefer_aio"])
        range_prefs = extract_preferences("Học lập trình ưu tiên RAM 16GB-32GB và SSD NVMe")
        self.assertIsNone(range_prefs["min_ram_gb"])

        # 3. Owned non-iGPU CPU (i5-12400F) + office/study prompt MUST still pair a discrete GPU
        mini_inv = [
            {"_id": "c_igpu", "category_slug": "cpu", "brand": "Intel", "sku": "CPU-13100", "name": "Intel Core i3-13100", "best_price": 3000000, "stock_quantity": 5, "specs": {"socket": "LGA1700", "memory_type": ["DDR4"], "tdp_watt": 60, "threads": 8}},
            {"_id": "c_amd", "category_slug": "cpu", "brand": "AMD", "sku": "CPU-5600G", "name": "AMD Ryzen 5 5600G", "best_price": 3100000, "stock_quantity": 5, "specs": {"socket": "AM4", "memory_type": ["DDR4"], "tdp_watt": 65, "threads": 12}},
            {"_id": "mb_i", "category_slug": "motherboard", "brand": "MSI", "sku": "MB-B760", "name": "MSI B760M DDR4", "best_price": 2100000, "stock_quantity": 5, "specs": {"socket": "LGA1700", "memory_type": ["DDR4"], "form_factor": "Micro-ATX", "supported_storage_interfaces": ["NVMe", "SATA"], "ram_slots": 2, "m2_slots": 1}},
            {"_id": "mb_a", "category_slug": "motherboard", "brand": "ASUS", "sku": "MB-B550", "name": "ASUS B550M DDR4", "best_price": 2300000, "stock_quantity": 5, "specs": {"socket": "AM4", "memory_type": ["DDR4"], "form_factor": "Micro-ATX", "supported_storage_interfaces": ["NVMe", "SATA"], "ram_slots": 4, "m2_slots": 2}},
            {"_id": "ram16", "category_slug": "ram", "brand": "Kingston", "sku": "RAM-16", "name": "RAM 16GB (2x8GB) DDR4", "best_price": 930000, "stock_quantity": 5, "specs": {"memory_type": "DDR4", "capacity_gb": 16}},
            {"_id": "ram32", "category_slug": "ram", "brand": "Corsair", "sku": "RAM-32", "name": "RAM 32GB (2x16GB) DDR4", "best_price": 1800000, "stock_quantity": 5, "specs": {"memory_type": "DDR4", "capacity_gb": 32}},
            {"_id": "gpu_nv", "category_slug": "gpu", "brand": "Palit", "sku": "GPU-4060", "name": "VGA Palit GeForce RTX 4060 8GB", "best_price": 7500000, "stock_quantity": 5, "specs": {"length_mm": 250, "tdp_watt": 115, "recommended_psu_watt": 550}},
            {"_id": "gpu_amd", "category_slug": "gpu", "brand": "ASUS", "sku": "GPU-6600", "name": "VGA ASUS Radeon RX 6600 8GB", "best_price": 5200000, "stock_quantity": 5, "specs": {"length_mm": 243, "tdp_watt": 132, "recommended_psu_watt": 500}},
            {"_id": "ssd500", "category_slug": "ssd", "brand": "Kingston", "sku": "SSD-500", "name": "SSD 500GB NVMe", "best_price": 900000, "stock_quantity": 5, "specs": {"interface": "PCIe Gen4 NVMe", "form_factor": "M.2", "capacity_gb": 500}},
            {"_id": "ssd1t", "category_slug": "ssd", "brand": "Samsung", "sku": "SSD-1TB", "name": "SSD 1TB NVMe", "best_price": 2500000, "stock_quantity": 5, "specs": {"interface": "PCIe Gen4 NVMe", "form_factor": "M.2", "capacity_gb": 1000}},
            {"_id": "psu1", "category_slug": "psu", "brand": "MSI", "sku": "PSU-650", "name": "PSU 650W", "best_price": 1100000, "stock_quantity": 5, "specs": {"psu_wattage": 650}},
            {"_id": "case_bk", "category_slug": "case", "brand": "MIK", "sku": "CASE-BK", "name": "Case MIK Black", "best_price": 800000, "stock_quantity": 5, "specs": {"supported_form_factors": ["ATX", "Micro-ATX"], "max_gpu_length_mm": 350, "max_cooler_height_mm": 165}},
            {"_id": "case_wh", "category_slug": "case", "brand": "ASUS", "sku": "CASE-WH", "name": "Case ASUS White", "best_price": 1400000, "stock_quantity": 5, "specs": {"supported_form_factors": ["ATX", "Micro-ATX"], "max_gpu_length_mm": 350, "max_cooler_height_mm": 165}},
            {"_id": "clr1", "category_slug": "cooler", "brand": "ID-Cooling", "sku": "CLR-214", "name": "Tan nhiet khi SE-214", "best_price": 350000, "stock_quantity": 5, "specs": {"height_mm": 150, "supported_sockets": ["LGA1700", "AM4"]}},
        ]
        owned_f_cpu = [{"_id": "own_f", "category_slug": "cpu", "sku": "CPU-12400F", "name": "Intel Core i5-12400F", "best_price": 0, "quantity": 1, "specs": {"socket": "LGA1700", "memory_type": ["DDR4"], "tdp_watt": 65, "threads": 12}}]
        cands_f = build_candidates(mini_inv, owned_f_cpu, DEFAULT_CATEGORIES, 18000000, "Học tập mảng IT lập trình web")
        self.assertTrue(len(cands_f) >= 1)
        self.assertTrue(any(i["product_id"] in {"gpu_nv", "gpu_amd"} for i in cands_f[0]["items"]))

        # 4. Owned GPU + office prompt preserves GPU budget share (does NOT dump 30% into CPU/others)
        owned_gpu = [{"_id": "own_g", "category_slug": "gpu", "sku": "GPU-4070", "name": "RTX 4070", "best_price": 0, "quantity": 1, "specs": {"length_mm": 260, "tdp_watt": 200, "recommended_psu_watt": 650}}]
        cands_own_gpu = build_candidates(mini_inv, owned_gpu, DEFAULT_CATEGORIES, 15000000, "Làm việc văn phòng")
        self.assertTrue(len(cands_own_gpu) >= 1)
        self.assertLessEqual(cands_own_gpu[0]["total_price"], int(15000000 * 0.70 * 1.06) + 1)

        # 5. User preferences surface AMD CPU + RAM 32GB + White case at PA01
        cands_pref = build_candidates(mini_inv, [], DEFAULT_CATEGORIES, 20000000, "Học tập IT, muốn CPU AMD, RAM 32GB, case màu trắng")
        self.assertTrue(len(cands_pref) >= 1)
        pa01_ids = {i["product_id"] for i in cands_pref[0]["items"]}
        self.assertIn("c_amd", pa01_ids)
        self.assertIn("ram32", pa01_ids)
        self.assertIn("case_wh", pa01_ids)

        # 6. minimum_required_budget returns accurate store floor
        floor_gaming = minimum_required_budget(mini_inv, [], DEFAULT_CATEGORIES, "Chơi game")
        self.assertEqual(floor_gaming, 3000000 + 2100000 + 930000 + 5200000 + 900000 + 1100000 + 800000 + 350000)

    def test_soft_rules_performance_score_pp_and_wifi_preference(self):
        from app.services.build_candidates import build_candidates, extract_preferences
        from app.services.compatibility import DEFAULT_CATEGORIES, HardwareCompatibilityChecker

        # 1. Soft rules emit warnings (not errors) for bottleneck, weak VRM board, and cheap cooler on hot CPU
        hot_cpu = {
            "_id": "c1", "category_slug": "cpu", "sku": "CPU-14700K", "name": "Intel Core i7-14700K",
            "best_price": 10900000, "quantity": 1,
            "specs": {"socket": "LGA1700", "memory_type": ["DDR4"], "tdp_watt": 125, "performance_score": 92},
        }
        weak_board = {
            "_id": "m1", "category_slug": "motherboard", "sku": "MB-H610M-E", "name": "MSI PRO H610M-E DDR4",
            "best_price": 1600000, "quantity": 1,
            "specs": {"socket": "LGA1700", "memory_type": ["DDR4"], "form_factor": "Micro-ATX", "supported_storage_interfaces": ["NVMe", "SATA"]},
        }
        weak_gpu = {
            "_id": "g1", "category_slug": "gpu", "sku": "VGA-6500XT", "name": "RX 6500 XT",
            "best_price": 3500000, "quantity": 1,
            "specs": {"length_mm": 191, "tdp_watt": 107, "recommended_psu_watt": 400, "performance_score": 22},
        }
        cheap_cooler = {
            "_id": "l1", "category_slug": "cooler", "sku": "CLR-214", "name": "Tan nhiet khi SE-214",
            "best_price": 350000, "quantity": 1,
            "specs": {"height_mm": 150, "supported_sockets": ["LGA1700"]},
        }
        soft = HardwareCompatibilityChecker.check_build([hot_cpu, weak_board, weak_gpu, cheap_cooler], [])
        self.assertEqual(soft["status"], "warning")
        codes = {i["code"] for i in soft["issues"]}
        self.assertIn("CPU_GPU_BOTTLENECK", codes)
        self.assertIn("BOARD_VRM_WEAK_FOR_CPU", codes)
        self.assertIn("COOLER_UNDERPOWERED_FOR_CPU", codes)

        # 2. P/P ranking picks higher performance_score GPU & CPU over overpriced legacy parts, plus WiFi preference
        self.assertTrue(extract_preferences("Build PC 25 triệu chơi game cần main có WiFi")["need_wifi"])
        inv = [
            {"_id": "c_old", "category_slug": "cpu", "brand": "Intel", "sku": "CPU-12400F", "name": "Intel Core i5-12400F", "best_price": 3890000, "stock_quantity": 5, "specs": {"socket": "LGA1700", "memory_type": ["DDR4"], "tdp_watt": 65, "threads": 12, "performance_score": 52}},
            {"_id": "c_new", "category_slug": "cpu", "brand": "Intel", "sku": "CPU-13400F", "name": "Intel Core i5-13400F", "best_price": 3290000, "stock_quantity": 5, "specs": {"socket": "LGA1700", "memory_type": ["DDR4"], "tdp_watt": 65, "threads": 16, "performance_score": 63}},
            {"_id": "mb_nowf", "category_slug": "motherboard", "brand": "MSI", "sku": "MB-B760M-E", "name": "MSI PRO B760M-E DDR4", "best_price": 2100000, "stock_quantity": 5, "specs": {"socket": "LGA1700", "memory_type": ["DDR4"], "form_factor": "Micro-ATX", "supported_storage_interfaces": ["NVMe", "SATA"]}},
            {"_id": "mb_wf", "category_slug": "motherboard", "brand": "Gigabyte", "sku": "MB-B760M-WF", "name": "Gigabyte B760M GAMING WIFI PLUS DDR4", "best_price": 2890000, "stock_quantity": 5, "specs": {"socket": "LGA1700", "memory_type": ["DDR4"], "form_factor": "Micro-ATX", "supported_storage_interfaces": ["NVMe", "SATA"]}},
            {"_id": "ram", "category_slug": "ram", "brand": "Kingston", "sku": "RAM-16", "name": "RAM 16GB DDR4", "best_price": 930000, "stock_quantity": 5, "specs": {"memory_type": "DDR4", "capacity_gb": 16}},
            {"_id": "g_old", "category_slug": "gpu", "brand": "MSI", "sku": "VGA-3060", "name": "MSI RTX 3060 12GB", "best_price": 10500000, "stock_quantity": 5, "specs": {"length_mm": 235, "tdp_watt": 170, "recommended_psu_watt": 550, "performance_score": 45}},
            {"_id": "g_new", "category_slug": "gpu", "brand": "MSI", "sku": "VGA-5060TI", "name": "MSI RTX 5060 Ti 8GB", "best_price": 10550000, "stock_quantity": 5, "specs": {"length_mm": 227, "tdp_watt": 180, "recommended_psu_watt": 600, "performance_score": 70}},
            {"_id": "ssd", "category_slug": "ssd", "brand": "Kingston", "sku": "SSD-500", "name": "SSD 500GB NVMe", "best_price": 900000, "stock_quantity": 5, "specs": {"interface": "PCIe Gen4 NVMe", "capacity_gb": 500}},
            {"_id": "psu", "category_slug": "psu", "brand": "MSI", "sku": "PSU-650", "name": "PSU 650W", "best_price": 1100000, "stock_quantity": 5, "specs": {"psu_wattage": 650}},
            {"_id": "case", "category_slug": "case", "brand": "MIK", "sku": "CASE-1", "name": "Case MIK", "best_price": 800000, "stock_quantity": 5, "specs": {"supported_form_factors": ["Micro-ATX"], "max_gpu_length_mm": 350, "max_cooler_height_mm": 165}},
            {"_id": "clr", "category_slug": "cooler", "brand": "ID", "sku": "CLR-1", "name": "Cooler 214", "best_price": 350000, "stock_quantity": 5, "specs": {"height_mm": 150, "supported_sockets": ["LGA1700"]}},
        ]
        cands = build_candidates(inv, [], DEFAULT_CATEGORIES, 30000000, "Chơi game, cần main có WiFi")
        self.assertTrue(len(cands) >= 1)
        pa01 = {i["product_id"] for i in cands[0]["items"]}
        self.assertIn("c_new", pa01)
        self.assertIn("g_new", pa01)
        self.assertIn("mb_wf", pa01)

    def test_vision_strict_gpu_and_ram_conflict_matching(self):
        from app.services.vision_service import match_catalog_products

        catalog = [
            {"_id": "g3060", "category_slug": "gpu", "brand": "MSI", "sku": "VGA-MSI-3060-12G", "name": "Card man hinh MSI GeForce RTX 3060 Ventus 2X 12G OC", "best_price": 10500000, "stock_quantity": 5, "specs": {}},
            {"_id": "g5070", "category_slug": "gpu", "brand": "ASUS", "sku": "VGA-ASUS-T1-RTX5070-O12G-GAMING", "name": "VGA ASUS T1 GeForce RTX 5070 12GB GDDR7 OC Edition", "best_price": 29990000, "stock_quantity": 5, "specs": {}},
            {"_id": "g5070ti", "category_slug": "gpu", "brand": "MSI", "sku": "VGA-MSI-G507T-16FEC", "name": "VGA MSI GeForce RTX 5070 Ti 16G FRIEREN EDITION OC 16GB GDDR7", "best_price": 40990000, "stock_quantity": 5, "specs": {}},
            {"_id": "rd3", "category_slug": "ram", "brand": "OCPC", "sku": "RAM-OCPC-8G-D3-1600", "name": "RAM PC OCPC VS 8GB (1x8GB) DDR3 1600MHz", "best_price": 590000, "stock_quantity": 5, "specs": {"memory_type": "DDR3", "capacity_gb": 8, "bus_speed_mhz": 1600}},
            {"_id": "rd4", "category_slug": "ram", "brand": "Kingston", "sku": "RAM-KNG-16G-D4-3200", "name": "Bo nho RAM Kingston Fury Beast 16GB (2x8GB) DDR4 3200MHz", "best_price": 3580000, "stock_quantity": 5, "specs": {"memory_type": "DDR4", "capacity_gb": 16, "bus_speed_mhz": 3200}},
            {"_id": "rd5", "category_slug": "ram", "brand": "Kingston", "sku": "RAM-KNG-32G-D5-5600", "name": "Bo nho RAM Kingston Fury Beast 32GB (2x16GB) DDR5 5600MHz", "best_price": 11690000, "stock_quantity": 5, "specs": {"memory_type": "DDR5", "capacity_gb": 32, "bus_speed_mhz": 5600}},
        ]

        # MSI RTX 5070 photo MUST match ASUS RTX 5070 (same chip!) and MUST NEVER return MSI RTX 3060!
        rec_5070 = {"is_pc_component": True, "category_slug": "gpu", "brand": "MSI", "model_name": "MSI GeForce RTX 5070 12GB", "keywords": ["RTX 5070", "12GB", "GDDR7"]}
        m_5070 = match_catalog_products(rec_5070, catalog)
        self.assertTrue(len(m_5070) >= 1)
        self.assertEqual(m_5070[0]["_id"], "g5070")
        self.assertNotIn("g3060", [m["_id"] for m in m_5070])

        # Kingston Fury Beast 32GB DDR5 5600MHz photo MUST match rd5 and NEVER return DDR3/DDR4!
        rec_ram_d5 = {"is_pc_component": True, "category_slug": "ram", "brand": "Kingston", "model_name": "Kingston Fury Beast 32GB (2x16GB) DDR5 5600MHz", "memory_type": ["DDR5"], "keywords": ["Kingston", "Fury Beast", "32GB", "DDR5", "5600MHz"]}
        m_ram_d5 = match_catalog_products(rec_ram_d5, catalog)
        self.assertEqual([m["_id"] for m in m_ram_d5], ["rd5"])

        # Kingston Fury Beast 16GB DDR4 3200MHz photo MUST match rd4 and NEVER return DDR3/DDR5!
        rec_ram_d4 = {"is_pc_component": True, "category_slug": "ram", "brand": "Kingston", "model_name": "Kingston Fury Beast 16GB DDR4 3200MHz", "memory_type": ["DDR4"], "keywords": ["Kingston", "Fury Beast", "16GB", "DDR4", "3200MHz"]}
        m_ram_d4 = match_catalog_products(rec_ram_d4, catalog)
        self.assertEqual([m["_id"] for m in m_ram_d4], ["rd4"])

        # Blurry, non-PC, or low-confidence images must be flagged unrecognized so UI asks for a clearer photo.
        from app.services.vision_service import assess_recognition_quality
        self.assertEqual(
            assess_recognition_quality({"is_pc_component": False, "confidence": 0.9}, [], False),
            (True, "not_pc_component"),
        )
        self.assertEqual(
            assess_recognition_quality({"is_pc_component": True, "is_blurry": True, "category_slug": "gpu", "confidence": 0.45, "summary": "Ảnh bị mờ nhòe"}, [], False),
            (True, "too_blurry"),
        )
        self.assertEqual(
            assess_recognition_quality({"is_pc_component": True, "is_blurry": False, "category_slug": "ram", "confidence": 0.35}, [], False),
            (True, "low_confidence"),
        )
        self.assertEqual(
            assess_recognition_quality({"is_pc_component": True, "is_blurry": False, "category_slug": "gpu", "brand": "ASUS", "model_name": "ASUS RTX 5070", "confidence": 0.95}, m_5070, True),
            (False, ""),
        )

    def test_prebuilt_illustration_signature_ignores_non_visual_metadata(self):
        from app.database.prebuilts import illustration_signature

        base_parts = [
            {"sku": "CPU-1", "name": "Intel i5-13400F", "quantity": 1, "specs": {"socket": "LGA1700", "tdp_watt": 65}},
            {"sku": "GPU-1", "name": "RTX 4060", "quantity": 1, "specs": {"tdp_watt": 115, "length_mm": 192}},
        ]
        with_meta = [
            {"sku": "CPU-1", "name": "Intel i5-13400F", "quantity": 1, "specs": {"socket": "LGA1700", "tdp_watt": 65, "warranty_months": 36, "performance_score": 68}},
            {"sku": "GPU-1", "name": "RTX 4060", "quantity": 1, "specs": {"tdp_watt": 115, "length_mm": 192, "performance_score": 52}},
        ]
        changed_part = [
            {"sku": "CPU-1", "name": "Intel i5-13400F", "quantity": 1, "specs": {"socket": "LGA1700", "tdp_watt": 65}},
            {"sku": "GPU-2", "name": "RTX 5070", "quantity": 1, "specs": {"tdp_watt": 250, "length_mm": 280}},
        ]
        self.assertEqual(illustration_signature(base_parts), illustration_signature(with_meta))
        self.assertNotEqual(illustration_signature(base_parts), illustration_signature(changed_part))

    def test_audit_fixes_budget_floor_owned_multi_and_prompt_parsing(self):
        from types import SimpleNamespace
        from app import config
        from app.api.ai_consultant import _client_rate_key
        from app.services.build_candidates import (
            _matches_preference,
            build_candidates,
            classify_workload,
            extract_preferences,
            minimum_required_budget,
        )
        from app.services.compatibility import DEFAULT_CATEGORIES

        # 1. Compatibility-aware minimum_required_budget ignores incompatible cheaper parts (DDR3 board/RAM, non-iGPU CPU for office)
        inv = [
            {"_id": "c_f", "category_slug": "cpu", "brand": "Intel", "sku": "CPU-12100F", "name": "Intel Core i3-12100F", "best_price": 1750000, "stock_quantity": 5, "specs": {"socket": "LGA1700", "memory_type": ["DDR4"], "tdp_watt": 58}},
            {"_id": "c_igpu", "category_slug": "cpu", "brand": "Intel", "sku": "CPU-13100", "name": "Intel Core i3-13100", "best_price": 3190000, "stock_quantity": 5, "specs": {"socket": "LGA1700", "memory_type": ["DDR4"], "tdp_watt": 60}},
            {"_id": "mb_d3", "category_slug": "motherboard", "brand": "Asrock", "sku": "MB-H81", "name": "Mainboard H81 DDR3", "best_price": 390000, "stock_quantity": 5, "specs": {"socket": "LGA1150", "memory_type": ["DDR3"], "form_factor": "Micro-ATX", "supported_storage_interfaces": ["SATA"]}},
            {"_id": "mb_d4", "category_slug": "motherboard", "brand": "MSI", "sku": "MB-H610", "name": "Mainboard H610M DDR4", "best_price": 1600000, "stock_quantity": 5, "specs": {"socket": "LGA1700", "memory_type": ["DDR4"], "form_factor": "Micro-ATX", "supported_storage_interfaces": ["NVMe", "SATA"]}},
            {"_id": "ram_d3", "category_slug": "ram", "brand": "OCPC", "sku": "RAM-D3", "name": "RAM 8GB DDR3", "best_price": 590000, "stock_quantity": 5, "specs": {"memory_type": "DDR3", "capacity_gb": 8}},
            {"_id": "ram_d4", "category_slug": "ram", "brand": "Patriot", "sku": "RAM-16", "name": "RAM 16GB DDR4", "best_price": 1390000, "stock_quantity": 5, "specs": {"memory_type": "DDR4", "capacity_gb": 16}},
            {"_id": "ram_d4_b", "category_slug": "ram", "brand": "Kingston", "sku": "RAM-16B", "name": "RAM Kingston 16GB DDR4", "best_price": 1990000, "stock_quantity": 5, "specs": {"memory_type": "DDR4", "capacity_gb": 16}},
            {"_id": "gpu1", "category_slug": "gpu", "brand": "ASRock", "sku": "VGA-6500", "name": "RX 6500 XT", "best_price": 3500000, "stock_quantity": 5, "specs": {"length_mm": 191, "tdp_watt": 107, "recommended_psu_watt": 400}},
            {"_id": "ssd1", "category_slug": "ssd", "brand": "Kingston", "sku": "SSD-500", "name": "SSD 500GB NVMe", "best_price": 1890000, "stock_quantity": 5, "specs": {"interface": "PCIe Gen4 NVMe", "capacity_gb": 500}},
            {"_id": "psu1", "category_slug": "psu", "brand": "Xigmatek", "sku": "PSU-500", "name": "PSU 500W", "best_price": 790000, "stock_quantity": 5, "specs": {"psu_wattage": 500}},
            {"_id": "case1", "category_slug": "case", "brand": "Gamdias", "sku": "CASE-1", "name": "Case mATX", "best_price": 800000, "stock_quantity": 5, "specs": {"supported_form_factors": ["Micro-ATX"], "max_gpu_length_mm": 300, "max_cooler_height_mm": 160}},
            {"_id": "clr1", "category_slug": "cooler", "brand": "ID", "sku": "CLR-1", "name": "SE-214-XT", "best_price": 350000, "stock_quantity": 5, "specs": {"height_mm": 150, "supported_sockets": ["LGA1700"]}},
        ]
        office_floor = minimum_required_budget(inv, [], DEFAULT_CATEGORIES, "Làm việc văn phòng")
        self.assertEqual(office_floor, 3190000 + 1600000 + 1390000 + 1890000 + 790000 + 800000 + 350000)
        gaming_floor = minimum_required_budget(inv, [], DEFAULT_CATEGORIES, "Chơi game (Gaming)")
        self.assertEqual(gaming_floor, 1750000 + 1600000 + 1390000 + 3500000 + 1890000 + 790000 + 800000 + 350000)
        # Incompatible owned DDR3 RAM yields None instead of bogus floor
        owned_d3 = [{"_id": "ram_d3", "product_id": "ram_d3", "category_slug": "ram", "sku": "RAM-D3", "name": "RAM 8GB DDR3", "best_price": 0, "quantity": 1, "specs": {"memory_type": "DDR3", "capacity_gb": 8}}]
        self.assertIsNone(minimum_required_budget(inv, owned_d3, DEFAULT_CATEGORIES, "Chơi game"))

        # 2. Owned RAM/SSD (allow_multiple) does not re-buy same SKU or redundant stick when satisfied
        owned_d4 = [{"_id": "ram_d4", "product_id": "ram_d4", "category_slug": "ram", "sku": "RAM-16", "name": "RAM 16GB DDR4", "best_price": 0, "quantity": 1, "specs": {"memory_type": "DDR4", "capacity_gb": 16}}]
        cands_owned_ram = build_candidates(inv, owned_d4, DEFAULT_CATEGORIES, 20000000, "Chơi game")
        self.assertTrue(len(cands_owned_ram) >= 1)
        for cand in cands_owned_ram:
            bought_cats = {next(x for x in inv if x["_id"] == it["product_id"])["category_slug"] for it in cand["items"]}
            self.assertNotIn("ram", bought_cats)
        # Even when user explicitly asks for 32GB while owning 16GB, same product_id is never duplicated
        cands_upgrade_ram = build_candidates(inv, owned_d4, DEFAULT_CATEGORIES, 20000000, "Chơi game, RAM 32GB")
        self.assertTrue(len(cands_upgrade_ram) >= 1)
        for cand in cands_upgrade_ram:
            self.assertNotIn("ram_d4", [it["product_id"] for it in cand["items"]])

        # 3. Workload classification avoids substring collisions ("video"/"slide" vs "ide", "x3d" vs "3d")
        self.assertEqual(classify_workload("máy edit video 4K"), "graphics_work")
        self.assertEqual(classify_workload("làm slide thuyết trình, văn phòng"), "office_general")
        self.assertEqual(classify_workload("cpu x3d chơi game"), "gaming")
        self.assertEqual(classify_workload("build PC đồ họa 3D không chơi game"), "graphics_work")
        self.assertEqual(classify_workload("học lập trình, chạy IDE nặng"), "study_it_code")
        self.assertEqual(classify_workload("tăng RAM lên 32GB", prior_prompts=["Làm việc văn phòng"]), "office_general")

        # 4. Preference extraction avoids false positives ("đến", "trang bị", negation, "card intel arc") and preserves multi-turn prefs
        self.assertIsNone(extract_preferences("tổng ngân sách đến 20 triệu")["case_color"])
        p_wifi = extract_preferences("máy trang bị wifi tốt")
        self.assertIsNone(p_wifi["case_color"])
        self.assertTrue(p_wifi["need_wifi"])
        self.assertIsNone(extract_preferences("case không màu trắng")["case_color"])
        self.assertIsNone(extract_preferences("cần card intel arc")["cpu_brand"])
        p_white = extract_preferences("Chơi game\nmáy trắng, cpu amd, rtx")
        self.assertEqual((p_white["case_color"], p_white["cpu_brand"], p_white["gpu_brand"]), ("white", "amd", "nvidia"))
        p_multi = extract_preferences("tăng RAM lên 32GB", prior_prompts=["Chơi game, case màu trắng, cần WiFi"])
        self.assertEqual(p_multi["case_color"], "white")
        self.assertTrue(p_multi["need_wifi"])
        self.assertEqual(p_multi["min_ram_gb"], 32)
        p_override = extract_preferences("không cần wifi, case màu đen", prior_prompts=["case màu trắng, cần WiFi"])
        self.assertEqual(p_override["case_color"], "black")
        self.assertFalse(p_override["need_wifi"])

        self.assertTrue(_matches_preference("motherboard", {"brand": "MSI", "sku": "MB-MSI-PRO-B840M-P-WIFI6E", "name": "Mainboard MSI PRO B840M-P WIFI6E DDR5", "specs": {}}, {"need_wifi": True}))
        self.assertTrue(_matches_preference("case", {"brand": "Montech", "sku": "CASE-MONTECH-CAAIR903BASEWHMT", "name": "Montech Air 903 Base", "specs": {}}, {"case_color": "white"}))

        # 5. Rate-limit key ignores X-Forwarded-For unless TRUST_PROXY_HEADERS is explicitly enabled from trusted loopback
        req = SimpleNamespace(client=SimpleNamespace(host="127.0.0.1"), headers={"x-forwarded-for": "1.2.3.4"})
        with patch.object(config, "TRUST_PROXY_HEADERS", False):
            self.assertEqual(_client_rate_key(req, None), "ip:127.0.0.1")
        with patch.object(config, "TRUST_PROXY_HEADERS", True):
            self.assertEqual(_client_rate_key(req, None), "ip:1.2.3.4")


if __name__=="__main__":
    unittest.main(verbosity=2)
