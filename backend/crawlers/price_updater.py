"""Verified public-source prices with atomic history/log writes and a SQL job lock."""
import asyncio
import json
import httpx
from urllib.parse import urlsplit
from fastapi import HTTPException
from app import config
from app.database.connection import db, connect
from app.database.store import resolve, update, utcnow
from app.database import embedded
from crawlers.price_reader import from_product_json, from_html, QuoteUnavailable


class PriceUpdateBusy(Exception):
    pass


def acquire_job_lock():
    connection = connect(autocommit=True)
    try:
        result = connection.execute("DECLARE @r INT; EXEC @r=sys.sp_getapplock @Resource=N'PCMaker.PriceCrawler', @LockMode='Exclusive', @LockOwner='Session', @LockTimeout=0; SELECT @r;").fetchval()
        if result < 0:
            raise PriceUpdateBusy("Một phiên cập nhật giá đang chạy.")
        return connection
    except BaseException:
        connection.close()
        raise


def release_job_lock(connection):
    # close() can return the physical SQL session to the ODBC pool. Release the
    # session-owned application lock before returning that session to the pool.
    try:
        connection.execute("EXEC sys.sp_releaseapplock @Resource=N'PCMaker.PriceCrawler', @LockOwner='Session';")
    finally:
        connection.close()


class PriceCrawlerService:
    def __init__(self):
        self.headers = {"User-Agent": "PCMaker/1.0 (public product price reader)", "Accept": "application/json,text/html"}
        self.source_context = {}
        self.last_error = None
        self.last_quote = None

    async def fetch_online_price(self, product_url, sku=None):
        self.last_error = None
        self.last_quote = None
        try:
            parsed = urlsplit(product_url) if isinstance(product_url, str) else None
            if not parsed or parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.port not in (None, 443):
                raise ValueError("Nguồn phải là URL HTTPS hợp lệ.")
            source = {**self.source_context, **({"sku": sku} if sku else {})}
            if source.get("verified") and parsed.hostname not in config.PRICE_CRAWLER_HOSTS:
                raise ValueError("Tên miền nguồn chưa được cho phép.")
            clean = product_url.split("?")[0].rstrip("/")
            endpoint = clean if clean.endswith(".json") or source.get("format") == "jsonld" else clean + ".json"
            async with httpx.AsyncClient(timeout=config.PRICE_CRAWLER_TIMEOUT, follow_redirects=False) as client:
                # Validate each redirect before sending a request to its destination.
                for _ in range(4):
                    response = await client.get(endpoint, headers=self.headers)
                    if response.status_code not in (301, 302, 303, 307, 308):
                        break
                    target = str(response.url.join(response.headers.get("location", "")))
                    destination = urlsplit(target)
                    if destination.scheme != "https" or destination.hostname != parsed.hostname or destination.path in ("", "/") or destination.username or destination.password or destination.port not in (None, 443):
                        raise ValueError("Nguồn chuyển sang trang chủ hoặc địa chỉ không đúng sản phẩm.")
                    endpoint = target
                response.raise_for_status()
                if source.get("format") == "jsonld":
                    quote = from_html(response.text, source)
                else:
                    quote = from_product_json(response.json(), source)
                self.last_quote = quote
                return {"price": quote["price"]}
        except (httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError) as exc:
            if isinstance(exc, QuoteUnavailable):
                self.last_quote = exc.identity
            self.last_error = str(exc) if isinstance(exc, ValueError) else "Không đọc được nguồn: " + type(exc).__name__
            return None

    def _start(self):
        with db.session() as s:
            return s.insert("ScrapeRuns", {})

    def _products(self):
        from app.database.store import product_doc
        with db.session() as s:
            return [product_doc(s, p, False) for p in s.all("SELECT * FROM dbo.Products WHERE is_active=1 ORDER BY id")]

    def _record(self, run_id, product, url, data, source):
        with db.session() as s:
            row = resolve(s, "Products", product["_id"], True)
            status = "failed"
            old_price = row["best_price"]
            message = self.last_error or "Không lấy được giá hợp lệ; giữ nguyên giá và tồn kho."
            if data and row["is_active"]:
                if "best_price" in product and old_price != product["best_price"]:
                    status, message = "skipped", "Giá đã được thay đổi trong lúc lấy dữ liệu; giữ giá mới nhất trong kho."
                elif old_price == data["price"]:
                    status, message = "unchanged", "Giá nguồn bằng giá hiện tại."
                elif old_price > 0 and config.PRICE_CRAWLER_MAX_CHANGE_PERCENT > 0 and abs(data["price"] - old_price) * 100 / old_price > config.PRICE_CRAWLER_MAX_CHANGE_PERCENT:
                    status, message = "skipped", "Biến động giá vượt ngưỡng tự động; admin cần đối chiếu trước khi sửa giá."
                else:
                    update(s, "Products", row["id"], {"best_price": data["price"], "updated_at": utcnow()})
                    embedded.write(s, row["id"], "price_history_json", [{"price": data["price"], "recorded_at": utcnow(), "source": source, "origin": "crawler", "is_simulated": False}], append=True)
                    status, message = "updated", "Đã cập nhật giá từ đúng sản phẩm nguồn."
            detail = {"old_price": str(old_price), "new_price": data["price"] if data else None,
                      "source_name": source, "product_name": row["name"], "sku": row["sku"],
                      "availability": (self.last_quote or {}).get("availability")}
            embedded.write(s, run_id, "logs_json", [{"product_id": row["id"], "source_url": url,
                "status": status, "message": message, "executed_at": utcnow(),
                "metadata_json": json.dumps(detail, ensure_ascii=False)}], append=True)
            return status

    def _finish(self, run_id, updated, failed, status):
        with db.session() as s:
            update(s, "ScrapeRuns", run_id, {"finished_at": utcnow(), "updated_count": updated, "failed_count": failed, "status": status})

    async def run_started(self, run_id, lock):
        updated = failed = unchanged = skipped = 0
        try:
            for product in await db.run(self._products):
                source, url, data = {}, None, None
                self.last_quote = None
                errors = []
                for candidate in product.get("sources") or []:
                    if not isinstance(candidate, dict) or not candidate.get("url"):
                        continue
                    source = candidate
                    url = source["url"]
                    if not source.get("verified"):
                        errors.append("Nguồn chưa được đối chiếu đúng model.")
                        continue
                    self.source_context = source
                    data = await self.fetch_online_price(url, sku=source.get("sku"))
                    if data:
                        break
                    errors.append(self.last_error or "Nguồn không trả giá hợp lệ.")
                    await asyncio.sleep(config.PRICE_CRAWLER_REQUEST_DELAY)
                self.last_error = "; ".join(errors) if errors and not data else None
                if not url:
                    self.last_error = "Chưa có nguồn giá đã xác minh cho linh kiện này."
                try:
                    status = await db.run(self._record, run_id, product, url, data, source.get("name", "Online"))
                except HTTPException as exc:
                    if exc.status_code != 404:
                        raise
                    failed += 1
                    continue
                updated += status == "updated"
                unchanged += status == "unchanged"
                skipped += status == "skipped"
                failed += status == "failed"
                await asyncio.sleep(config.PRICE_CRAWLER_REQUEST_DELAY)
            await db.run(self._finish, run_id, updated, failed + skipped, "failed" if failed and not (updated or unchanged or skipped) else "completed")
            return {"run_id": str(run_id), "updated_count": updated, "failed_count": failed,
                    "unchanged_count": unchanged, "skipped_count": skipped}
        except BaseException:
            await db.run(self._finish, run_id, updated, failed + skipped, "failed")
            raise
        finally:
            await db.run(release_job_lock,lock)

    async def update_all_product_prices(self):
        lock = await db.run(acquire_job_lock)
        try:
            run_id = await db.run(self._start)
        except BaseException:
            await db.run(release_job_lock,lock)
            raise
        return await self.run_started(run_id, lock)


if __name__ == "__main__":
    import json
    print(json.dumps(asyncio.run(PriceCrawlerService().update_all_product_prices()), ensure_ascii=False))
