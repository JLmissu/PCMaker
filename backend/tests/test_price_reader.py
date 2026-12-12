import asyncio
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch, AsyncMock
import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from crawlers.price_reader import from_html, from_product_json, key, price
from crawlers.price_updater import PriceCrawlerService
from crawlers.price_jobs import PriceJobs, now
from datetime import timedelta


class PriceReaderTests(unittest.TestCase):
    def product(self, **changes):
        return {"@type":"Product","name":"RAM Kingston Fury Beast 2x8GB DDR4 3200","sku":"KF432-KIT",
                "offers":{"@type":"Offer","priceCurrency":"VND","price":"1999000",
                          "priceSpecification":{"price":"2599000"}},**changes}

    def html(self, product):
        return '<script type="application/ld+json">'+json.dumps(product)+'</script>'

    def test_sale_price_is_not_list_price(self):
        self.assertEqual(from_html(self.html(self.product()),{})["price"],1999000)

    def test_wrong_currency_aggregate_contact_and_used_are_rejected(self):
        for offer in ({"@type":"Offer","priceCurrency":"USD","price":100},
                      {"@type":"AggregateOffer","priceCurrency":"VND","lowPrice":100},
                      {"@type":"Offer","priceCurrency":"VND","price":0},
                      {"@type":"Offer","priceCurrency":"VND","price":100,"itemCondition":"https://schema.org/UsedCondition"}):
            with self.subTest(offer=offer),self.assertRaises(ValueError):
                from_html(self.html(self.product(offers=offer)),{})

    def test_sku_and_title_pin_reject_other_capacity(self):
        product=self.product()
        self.assertEqual(from_html(self.html(product),{"sku":product["sku"],"product_name":product["name"]})["price"],1999000)
        for source in ({"sku":"OTHER"},{"product_name":"RAM Kingston Fury Beast 1x8GB DDR4 3200"}):
            with self.subTest(source=source),self.assertRaises(ValueError):
                from_html(self.html(product),source)

    def test_related_products_do_not_supply_the_price(self):
        document={"@type":"ItemList","itemListElement":[self.product()]}
        with self.assertRaises(ValueError):from_html(self.html(document),{})
        with self.assertRaises(ValueError):from_html(self.html([self.product(),self.product(sku="OTHER")]),{})

    def test_json_sku_and_id_resolve_one_variant(self):
        payload={"product":{"id":10,"name":"CPU Test","variants":[{"sku":"A","price":100},{"sku":"B","price":200}]}}
        self.assertEqual(from_product_json(payload,{"sku":"B","product_id":10})["price"],200)
        for source in ({},{"sku":"A","product_id":11}):
            with self.assertRaises(ValueError):from_product_json(payload,source)

    def test_invalid_numbers_never_become_prices(self):
        for amount in (0,-1,True,"NaN","Infinity","123.45",10**30,None):
            with self.subTest(amount=amount),self.assertRaises(ValueError):price(amount)
        self.assertEqual(price("123456.00"),123456)

    def test_vietnamese_identity_survives_storage_normalization(self):
        self.assertEqual(key("Vỏ Case MIK LV07 – Màu Đen"),key("Vo Case MIK LV07 - Mau Den"))

    def test_network_redirect_to_home_or_other_host_is_not_followed(self):
        for target in ("/","https://127.0.0.1/private","https://hacom.vn/product","http://memoryzone.com.vn/product"):
            calls=[]
            def reply(request):
                calls.append(str(request.url))
                return httpx.Response(302,headers={"location":target})
            client=httpx.AsyncClient(transport=httpx.MockTransport(reply))
            with patch("crawlers.price_updater.httpx.AsyncClient",return_value=client):
                self.assertIsNone(asyncio.run(PriceCrawlerService().fetch_online_price("https://memoryzone.com.vn/product")))
            self.assertEqual(len(calls),1)

    def test_verified_source_rejects_private_hosts_before_http(self):
        service=PriceCrawlerService();service.source_context={"verified":True}
        with patch("crawlers.price_updater.httpx.AsyncClient") as client:
            self.assertIsNone(asyncio.run(service.fetch_online_price("https://127.0.0.1/product")))
            client.assert_not_called()


class PriceScheduleTests(unittest.IsolatedAsyncioTestCase):
    async def test_timer_starts_a_due_job_and_shutdown_cancels_timer(self):
        jobs=PriceJobs()
        jobs.next_run=now()-timedelta(seconds=1)
        started=asyncio.Event()
        async def start(scheduled=False):
            self.assertTrue(scheduled)
            jobs.next_run=now()+timedelta(hours=6)
            started.set()
        jobs.start=AsyncMock(side_effect=start)
        jobs.timer=asyncio.create_task(jobs._schedule())
        try:
            await asyncio.wait_for(started.wait(),timeout=3)
            jobs.start.assert_awaited_once_with(scheduled=True)
        finally:await jobs.shutdown()
        self.assertIsNone(jobs.timer)

    async def test_disabled_schedule_does_not_create_timer(self):
        jobs=PriceJobs()
        with patch("app.config.PRICE_CRAWLER_ENABLED",False),patch("crawlers.price_jobs.db.run",new=AsyncMock(side_effect=[None,None])):
            await jobs.startup()
        self.assertIsNone(jobs.timer)
        await jobs.shutdown()


if __name__=="__main__":unittest.main(verbosity=2)
