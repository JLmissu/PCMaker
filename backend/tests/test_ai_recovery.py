"""Gemini failure recovery with local HTTP responses; no cloud calls or SQL writes."""
import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest
from unittest.mock import AsyncMock, patch

import httpx
from fastapi import HTTPException
from fastapi.testclient import TestClient
from google import genai
from google.genai import errors

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import config
from app.services.ai_service import GeminiAIService


class AIRecoveryTests(unittest.TestCase):
    def service(self, handler):
        real_client = genai.Client

        def client_factory(**kwargs):
            options = kwargs["http_options"]
            options.client_args = {"transport": httpx.MockTransport(handler)}
            options.retry_options.initial_delay = 0.001
            options.retry_options.max_delay = 0.001
            options.retry_options.jitter = 0
            client = real_client(**kwargs)
            self.addCleanup(client.close)
            return client

        with patch.object(config, "GEMINI_API_KEY", "local-recovery-check-only"), \
             patch("app.services.ai_service.genai.Client", side_effect=client_factory):
            return GeminiAIService()

    def run_once(self, service):
        assessment = {"items": [], "compatibility": {"status": "incomplete", "issues": []}}
        with patch.object(config, "GEMINI_MODELS", ["test-model"]), \
             patch("app.services.ai_service.store.build_parts", return_value=[]), \
             patch("app.services.ai_service.store.ai_inventory", return_value=[]), \
             patch("app.services.ai_service.store.categories", return_value=[]), \
             patch("app.services.ai_service.store.assess_build", return_value=assessment), \
             patch("app.services.ai_service.build_candidates", return_value=[]):
            return asyncio.run(service._suggest_once("test", None, 100000000, ""))

    def test_recovers_when_gemini_returns_503_then_a_valid_response(self):
        requests = []

        def handler(request):
            requests.append(request)
            if len(requests) == 1:
                return httpx.Response(503, json={"error": {"code": 503, "status": "UNAVAILABLE", "message": "busy"}})
            return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": json.dumps({"items": []})}], "role": "model"}, "finishReason": "STOP"}]})

        result = self.run_once(self.service(handler))
        self.assertEqual(result["build"], [])
        self.assertEqual(len(requests), 2)

    def test_does_not_retry_a_permanent_permission_error(self):
        requests = []

        def handler(request):
            requests.append(request)
            return httpx.Response(403, json={"error": {"code": 403, "status": "PERMISSION_DENIED", "message": "denied"}})

        with self.assertRaises(errors.ClientError):
            self.run_once(self.service(handler))
        self.assertEqual(len(requests), 1)

    def test_stops_after_two_unavailable_responses(self):
        requests = []

        def handler(request):
            requests.append(request)
            return httpx.Response(503, json={"error": {"code": 503, "status": "UNAVAILABLE", "message": "busy"}})

        with self.assertRaises(errors.ServerError):
            self.run_once(self.service(handler))
        self.assertEqual(len(requests), 2)

    def test_generation_has_an_overall_deadline(self):
        service = object.__new__(GeminiAIService)

        async def slow_generation(*args):
            await asyncio.sleep(0.05)
            return {"success": True}

        with patch("app.services.ai_service.SUGGESTION_TIMEOUT_SECONDS", 0.01, create=True), \
             patch.object(service, "_suggest_once", side_effect=slow_generation):
            with self.assertRaises(HTTPException) as failure:
                asyncio.run(service.suggest_build("test", budget=100000000))
        self.assertEqual(failure.exception.status_code, 504)

    def test_api_distinguishes_quota_from_provider_unavailability(self):
        from main import app
        client = TestClient(app)
        self.addCleanup(client.close)
        for code, status, expected, message in ((503, "UNAVAILABLE", 503, "quá tải"), (429, "RESOURCE_EXHAUSTED", 429, "hạn mức")):
            with self.subTest(code=code):
                error_class = errors.ServerError if code >= 500 else errors.ClientError
                error = error_class(code, {"error": {"code": code, "status": status, "message": "private-provider-detail"}})
                service = SimpleNamespace(suggest_build=AsyncMock(side_effect=error))
                with patch("app.api.ai_consultant.get_ai_service", return_value=service):
                    response = client.post("/api/ai/suggest", json={"prompt": "test", "budget": 100000000})
                self.assertEqual(response.status_code, expected)
                self.assertIn(message, response.json()["detail"])
                self.assertNotIn("private-provider-detail", response.text)

    def test_low_budget_short_circuits_without_calling_gemini(self):
        requests = []

        def handler(request):
            requests.append(request)
            return httpx.Response(200, json={})

        sample_inventory = [
            {"_id": "1", "category_slug": "cpu", "name": "CPU", "sku": "C1", "best_price": 3000000, "brand": "Intel", "specs": {}, "stock_quantity": 5},
            {"_id": "2", "category_slug": "motherboard", "name": "MB", "sku": "M1", "best_price": 2000000, "brand": "MSI", "specs": {}, "stock_quantity": 5},
            {"_id": "3", "category_slug": "ram", "name": "RAM", "sku": "R1", "best_price": 1000000, "brand": "K", "specs": {}, "stock_quantity": 5},
            {"_id": "4", "category_slug": "gpu", "name": "GPU", "sku": "G1", "best_price": 5000000, "brand": "A", "specs": {}, "stock_quantity": 5},
            {"_id": "5", "category_slug": "ssd", "name": "SSD", "sku": "S1", "best_price": 900000, "brand": "K", "specs": {}, "stock_quantity": 5},
            {"_id": "6", "category_slug": "psu", "name": "PSU", "sku": "P1", "best_price": 900000, "brand": "M", "specs": {}, "stock_quantity": 5},
            {"_id": "7", "category_slug": "case", "name": "Case", "sku": "K1", "best_price": 800000, "brand": "M", "specs": {}, "stock_quantity": 5},
            {"_id": "8", "category_slug": "cooler", "name": "Cooler", "sku": "L1", "best_price": 350000, "brand": "I", "specs": {}, "stock_quantity": 5},
        ]
        cats = [
            {"slug": s, "name": s, "required_in_build": s != "cooler", "allow_multiple": s in {"ram", "ssd"}}
            for s in ("cpu", "motherboard", "ram", "gpu", "ssd", "psu", "case", "cooler")
        ]
        service = self.service(handler)
        with patch.object(config, "GEMINI_MODELS", ["test-model"]), \
             patch("app.services.ai_service.store.build_parts", return_value=[]), \
             patch("app.services.ai_service.store.ai_inventory", side_effect=lambda cat=None, max_price=None: [p for p in sample_inventory if max_price is None or p["best_price"] <= max_price]), \
             patch("app.services.ai_service.store.categories", return_value=cats), \
             patch("app.services.ai_service.build_candidates", return_value=[]):
            result = asyncio.run(service.suggest_build("Chơi game", budget=5000000))
        self.assertFalse(result["success"])
        self.assertTrue(result.get("budget_too_low"))
        self.assertEqual(len(requests), 0)
        self.assertIn("thấp hơn mức tối thiểu", result["explanation"])

    def test_transient_503_falls_back_to_verified_pa01_when_candidates_exist(self):
        def handler(request):
            return httpx.Response(503, json={"error": {"code": 503, "status": "UNAVAILABLE", "message": "busy"}})

        sample_inventory = [
            {"_id": "1", "category_slug": "cpu", "name": "CPU", "sku": "C1", "best_price": 3000000, "brand": "Intel", "specs": {}, "stock_quantity": 5},
        ]
        assessment = {
            "items": [{"product_id": "1", "name": "CPU", "sku": "C1", "category_slug": "cpu", "quantity": 1, "best_price": 3000000, "stock_quantity": 5}],
            "compatibility": {"status": "compatible", "issues": [], "unchecked_checks": []},
        }
        candidates = [{"candidate_id": "PA01", "items": [{"product_id": "1", "quantity": 1}], "total_price": 3000000}]
        service = self.service(handler)
        with patch.object(config, "GEMINI_MODELS", ["test-model"]), \
             patch("app.services.ai_service.store.build_parts", return_value=[]), \
             patch("app.services.ai_service.store.ai_inventory", return_value=sample_inventory), \
             patch("app.services.ai_service.store.categories", return_value=[]), \
             patch("app.services.ai_service.store.assess_build", return_value=assessment), \
             patch("app.services.ai_service.build_candidates", return_value=candidates):
            result = asyncio.run(service._suggest_once("Chơi game", None, 20000000, ""))
        self.assertTrue(result["success"])
        self.assertTrue(result.get("fallback"))
        self.assertEqual(result["candidate_id"], "PA01")
        self.assertEqual(result["total_price"], 3000000)

    def test_503_switches_to_next_model_and_applies_cooldown(self):
        from app.services.gemini_router import clear_model_cooldowns, get_model_chain

        clear_model_cooldowns()
        self.addCleanup(clear_model_cooldowns)
        seen_urls = []

        def handler(request):
            url = str(request.url)
            seen_urls.append(url)
            if "gemini-3.8-flash" in url:
                return httpx.Response(503, json={"error": {"code": 503, "status": "UNAVAILABLE", "message": "busy"}})
            return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": json.dumps({"items": []})}], "role": "model"}, "finishReason": "STOP"}]})

        assessment = {"items": [], "compatibility": {"status": "incomplete", "issues": []}}
        service = self.service(handler)
        with patch.object(config, "GEMINI_MODELS", ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.1-flash-lite"]), \
             patch.object(config, "_INITIAL_GEMINI_MODELS", ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.1-flash-lite"]), \
             patch.object(config, "GEMINI_PART_SEARCH_MODELS", ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.1-flash-lite"]), \
             patch.object(config, "GEMINI_REPLY_MODELS", ["gemini-3.1-flash-lite", "gemini-3.6-flash"]), \
             patch("app.services.ai_service.store.build_parts", return_value=[]), \
             patch("app.services.ai_service.store.ai_inventory", return_value=[]), \
             patch("app.services.ai_service.store.categories", return_value=[]), \
             patch("app.services.ai_service.store.assess_build", return_value=assessment), \
             patch("app.services.ai_service.build_candidates", return_value=[]):
            result = asyncio.run(service._suggest_once("test", None, 100000000, ""))
            self.assertEqual(result["models_used"]["part_search"], "gemini-3.6-flash")
            # Next lookup should put cooling-down 3.8-flash at the end so 3.6-flash runs first!
            self.assertEqual(get_model_chain("search")[0], "gemini-3.6-flash")
            self.assertEqual(get_model_chain("search")[-1], "gemini-3.8-flash")

    def test_role_split_38_searches_parts_and_31_replies_to_user(self):
        from app.services.gemini_router import clear_model_cooldowns

        clear_model_cooldowns()
        self.addCleanup(clear_model_cooldowns)
        called_models = []

        def handler(request):
            url = str(request.url)
            if "gemini-3.8-flash" in url:
                called_models.append("gemini-3.8-flash")
                payload = {"candidate_id": "PA01", "explanation": "Draft from 3.8"}
            elif "gemini-3.1-flash-lite" in url:
                called_models.append("gemini-3.1-flash-lite")
                payload = {
                    "explanation": "Lời tư vấn tự nhiên từ 3.1 Flash Lite cho cấu hình PA01.",
                    "item_reasons": [{"product_id": "1", "reason": "CPU tối ưu ngân sách từ 3.1"}],
                }
            else:
                return httpx.Response(500, json={"error": {"code": 500, "message": "unexpected"}})
            return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": json.dumps(payload)}], "role": "model"}, "finishReason": "STOP"}]})

        sample_inventory = [
            {"_id": "1", "category_slug": "cpu", "name": "CPU i5", "sku": "C1", "best_price": 3000000, "brand": "Intel", "specs": {}, "stock_quantity": 5},
        ]
        assessment = {
            "items": [{"product_id": "1", "name": "CPU i5", "sku": "C1", "category_slug": "cpu", "quantity": 1, "best_price": 3000000, "stock_quantity": 5}],
            "compatibility": {"status": "compatible", "issues": [], "unchecked_checks": []},
        }
        candidates = [{"candidate_id": "PA01", "items": [{"product_id": "1", "quantity": 1}], "total_price": 3000000}]
        service = self.service(handler)
        with patch.object(config, "GEMINI_MODELS", ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.1-flash-lite"]), \
             patch.object(config, "_INITIAL_GEMINI_MODELS", ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.1-flash-lite"]), \
             patch.object(config, "GEMINI_PART_SEARCH_MODELS", ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.1-flash-lite"]), \
             patch.object(config, "GEMINI_REPLY_MODELS", ["gemini-3.1-flash-lite", "gemini-3.6-flash", "gemini-3.8-flash"]), \
             patch("app.services.ai_service.store.build_parts", return_value=[]), \
             patch("app.services.ai_service.store.ai_inventory", return_value=sample_inventory), \
             patch("app.services.ai_service.store.categories", return_value=[]), \
             patch("app.services.ai_service.store.assess_build", return_value=assessment), \
             patch("app.services.ai_service.build_candidates", return_value=candidates):
            result = asyncio.run(service._suggest_once("Chơi game", None, 20000000, ""))

        self.assertEqual(called_models, ["gemini-3.8-flash", "gemini-3.1-flash-lite"])
        self.assertEqual(result["models_used"], {"part_search": "gemini-3.8-flash", "reply": "gemini-3.1-flash-lite"})
        self.assertIn("3.1 Flash Lite", result["explanation"])
        self.assertEqual(result["build"][0]["reason"], "CPU tối ưu ngân sách từ 3.1")

    def test_incompatible_owned_part_and_no_dgpu_warning_and_httpx_fallback(self):
        from app.services.compatibility import DEFAULT_CATEGORIES

        requests = []

        def handler(request):
            requests.append(request)
            raise httpx.ReadTimeout("timed out", request=request)

        # 1. Incompatible owned DDR3 RAM against DDR4-only catalog short-circuits cleanly without calling Gemini
        d4_inv = [
            {"_id": "1", "category_slug": "cpu", "brand": "Intel", "sku": "CPU-13100", "name": "Intel Core i3-13100", "best_price": 3190000, "stock_quantity": 5, "specs": {"socket": "LGA1700", "memory_type": ["DDR4"], "tdp_watt": 60}},
            {"_id": "2", "category_slug": "motherboard", "brand": "MSI", "sku": "MB-H610", "name": "MSI H610M DDR4", "best_price": 1600000, "stock_quantity": 5, "specs": {"socket": "LGA1700", "memory_type": ["DDR4"], "form_factor": "Micro-ATX", "supported_storage_interfaces": ["NVMe", "SATA"]}},
            {"_id": "3", "category_slug": "ram", "brand": "Patriot", "sku": "RAM-16", "name": "RAM 16GB DDR4", "best_price": 1390000, "stock_quantity": 5, "specs": {"memory_type": "DDR4", "capacity_gb": 16}},
            {"_id": "4", "category_slug": "gpu", "brand": "ASRock", "sku": "VGA-6500", "name": "RX 6500 XT", "best_price": 3500000, "stock_quantity": 5, "specs": {"length_mm": 191, "tdp_watt": 107, "recommended_psu_watt": 400}},
            {"_id": "5", "category_slug": "ssd", "brand": "Kingston", "sku": "SSD-500", "name": "SSD 500GB NVMe", "best_price": 1890000, "stock_quantity": 5, "specs": {"interface": "PCIe Gen4 NVMe", "capacity_gb": 500}},
            {"_id": "6", "category_slug": "psu", "brand": "MSI", "sku": "PSU-500", "name": "PSU 500W", "best_price": 790000, "stock_quantity": 5, "specs": {"psu_wattage": 500}},
            {"_id": "7", "category_slug": "case", "brand": "MIK", "sku": "CASE-1", "name": "Case mATX", "best_price": 800000, "stock_quantity": 5, "specs": {"supported_form_factors": ["Micro-ATX"], "max_gpu_length_mm": 300, "max_cooler_height_mm": 160}},
            {"_id": "8", "category_slug": "cooler", "brand": "ID", "sku": "CLR-1", "name": "SE-214-XT", "best_price": 350000, "stock_quantity": 5, "specs": {"height_mm": 150, "supported_sockets": ["LGA1700"]}},
        ]
        owned_d3 = [{"_id": "own_d3", "product_id": "own_d3", "external": True, "owned": True, "category_slug": "ram", "name": "RAM 8GB DDR3", "sku": "EXT-D3", "best_price": 0, "quantity": 1, "specs": {"memory_type": "DDR3", "capacity_gb": 8}}]
        service = self.service(handler)
        with patch.object(config, "GEMINI_MODELS", ["test-model"]), \
             patch("app.services.ai_service.store.build_parts", return_value=owned_d3), \
             patch("app.services.ai_service.store.ai_inventory", side_effect=lambda cat=None, max_price=None: [p for p in d4_inv if max_price is None or p["best_price"] <= max_price]), \
             patch("app.services.ai_service.store.categories", return_value=DEFAULT_CATEGORIES):
            res_incompat = asyncio.run(service.suggest_build("Chơi game", existing_parts=owned_d3, budget=20000000))
        self.assertFalse(res_incompat["success"])
        self.assertTrue(res_incompat.get("owned_part_incompatible"))
        self.assertEqual(len(requests), 0)

        # 2. httpx.ReadTimeout falls back to PA01, AND gaming build without dGPU emits NO_DGPU_IN_BUDGET warning
        igpu_only_items = [
            {**p, "product_id": p["_id"], "quantity": 1}
            for p in d4_inv
            if p["_id"] != "4"
        ]
        assessment = {
            "items": igpu_only_items,
            "compatibility": {"status": "compatible", "issues": [], "unchecked_checks": []},
        }
        with patch.object(config, "GEMINI_MODELS", ["test-model"]), \
             patch("app.services.ai_service.store.build_parts", return_value=[]), \
             patch("app.services.ai_service.store.ai_inventory", side_effect=lambda cat=None, max_price=None: [p for p in d4_inv if max_price is None or p["best_price"] <= max_price]), \
             patch("app.services.ai_service.store.categories", return_value=DEFAULT_CATEGORIES), \
             patch("app.services.ai_service.store.assess_build", return_value=assessment):
            res_no_dgpu = asyncio.run(service._suggest_once("Chơi game (Gaming)", None, 11000000, ""))
        self.assertTrue(res_no_dgpu["success"])
        self.assertTrue(res_no_dgpu.get("fallback"))
        self.assertEqual(res_no_dgpu["compatibility"]["status"], "warning")
        codes = {i["code"] for i in res_no_dgpu["compatibility"]["issues"]}
        self.assertIn("NO_DGPU_IN_BUDGET", codes)


if __name__ == "__main__":
    unittest.main(verbosity=2)
