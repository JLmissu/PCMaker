"""One background job per database, shared by HTTP, scheduler and CLI."""
import asyncio
import logging
from datetime import datetime, timedelta, timezone
from app import config
from app.database.connection import db
from crawlers.price_updater import PriceCrawlerService, PriceUpdateBusy, acquire_job_lock, release_job_lock

logger = logging.getLogger(__name__)


def now():
    return datetime.now(timezone.utc)


class PriceJobs:
    def __init__(self):
        self.job = None
        self.timer = None
        self.next_run = None
        self.mutex = asyncio.Lock()

    def latest(self):
        with db.session() as s:
            return s.one("SELECT TOP (1) id,started_at,finished_at,status,updated_count,failed_count FROM dbo.ScrapeRuns ORDER BY id DESC")

    def _recover(self):
        try:
            lock = acquire_job_lock()
        except PriceUpdateBusy:
            return
        try:
            with db.session() as s:
                s.execute("UPDATE dbo.ScrapeRuns SET status='failed',finished_at=SYSUTCDATETIME() WHERE status='running'")
        finally:
            release_job_lock(lock)

    def plan(self, latest=None):
        anchor = (latest or {}).get("finished_at") or (latest or {}).get("started_at") or now()
        return anchor + timedelta(hours=config.PRICE_CRAWLER_INTERVAL_HOURS)

    async def startup(self):
        await db.run(self._recover)
        self.next_run = self.plan(await db.run(self.latest))
        if config.PRICE_CRAWLER_ENABLED:
            self.timer = asyncio.create_task(self._schedule())

    async def shutdown(self):
        tasks = [task for task in (self.timer, self.job) if task and not task.done()]
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        self.timer = self.job = None

    async def start(self, scheduled=False):
        async with self.mutex:
            if self.job and not self.job.done():
                raise PriceUpdateBusy("Một phiên cập nhật giá đang chạy.")
            lock = await db.run(acquire_job_lock)
            try:
                latest = await db.run(self.latest)
                if scheduled and latest and self.plan(latest) > now():
                    self.next_run = self.plan(latest)
                    raise PriceUpdateBusy("Chưa đến lịch cập nhật kế tiếp.")
                if not scheduled and latest and (now() - latest["started_at"]).total_seconds() < 30:
                    raise PriceUpdateBusy("Vui lòng chờ 30 giây giữa hai lần cập nhật giá.")
                crawler = PriceCrawlerService()
                run_id = await db.run(crawler._start)
            except BaseException:
                await db.run(release_job_lock,lock)
                raise
            self.job = asyncio.create_task(crawler.run_started(run_id, lock))
            self.job.add_done_callback(self._done)
            self.next_run = now() + timedelta(hours=config.PRICE_CRAWLER_INTERVAL_HOURS)
            return {"run_id": str(run_id), "status": "running"}

    def _done(self, task):
        self.next_run = now() + timedelta(hours=config.PRICE_CRAWLER_INTERVAL_HOURS)
        if not task.cancelled() and task.exception():
            logger.error("Price update failed: %s", type(task.exception()).__name__)

    async def _schedule(self):
        while True:
            try:
                await asyncio.sleep(min(60, max(1, (self.next_run - now()).total_seconds())))
                if now() >= self.next_run:
                    try:
                        await self.start(scheduled=True)
                    except PriceUpdateBusy:
                        latest = await db.run(self.latest)
                        self.next_run = max(self.plan(latest), now() + timedelta(seconds=60))
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.error("Price schedule failed: %s", type(exc).__name__)
                self.next_run = now() + timedelta(minutes=5)

    async def status(self):
        latest = await db.run(self.latest)
        def coverage():
            import json
            from pathlib import Path
            from app.database import embedded
            manifest=json.loads((Path(__file__).parent/"price_sources.json").read_text(encoding="utf-8"))
            verified=0
            unresolved=[]
            with db.session() as s:
                products=s.all("SELECT id,sku,sources_json FROM dbo.Products WHERE is_active=1")
            for product in products:
                sources=[json.loads(r["metadata_json"]) if r.get("metadata_json") else {} for r in embedded.read(product,"sources_json")]
                if any(src.get("verified") for src in sources):
                    verified+=1
                else:
                    item=manifest["products"].get(product["sku"],{})
                    reason=item.get("note") or "Chưa xác minh được model hoặc nguồn không trả giá hợp lệ."
                    unresolved.append({"sku":product["sku"],"reason":reason})
            return {"verified_products":verified,"total_products":len(products),"unresolved":unresolved}
        sources=await db.run(coverage)
        return {"enabled": config.PRICE_CRAWLER_ENABLED,
                **sources,
                "interval_hours": config.PRICE_CRAWLER_INTERVAL_HOURS,
                "max_change_percent": config.PRICE_CRAWLER_MAX_CHANGE_PERCENT,
                "next_run_at": self.next_run if config.PRICE_CRAWLER_ENABLED else None,
                "running": bool(latest and latest["status"] == "running"),
                "last_run_id": str(latest["id"]) if latest else None}


price_jobs = PriceJobs()
