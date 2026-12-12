import json
from fastapi import APIRouter,Depends,HTTPException
from crawlers.price_jobs import price_jobs
from crawlers.price_updater import PriceUpdateBusy
from app.api.dependencies import require_admin
from app.database.connection import db
from app.database.store import document
from app.database import embedded
router=APIRouter(prefix="/api/admin/scrape-logs",tags=["Crawler Logs"])


@router.get("/")
def get_scrape_logs(admin=Depends(require_admin)):
    with db.session() as s:
        result=[]
        for row in s.all("SELECT TOP (50) * FROM dbo.ScrapeRuns ORDER BY id DESC"):
            item=document(row)
            item["logs"]=[document(log) for log in embedded.read(row,"logs_json")]
            for log in item["logs"]:
                detail=json.loads(log.get("metadata_json") or "{}")
                log.update({key:detail.get(key) for key in ("old_price","new_price","source_name","product_name","sku","availability")})
            item["unchanged_count"]=sum(log["status"]=="unchanged" for log in item["logs"])
            item["skipped_count"]=sum(log["status"]=="skipped" for log in item["logs"])
            result.append(item)
    return {"success":True,"data":result}


@router.get("/status")
async def price_status(admin=Depends(require_admin)):
    return {"success":True,"data":await price_jobs.status()}


@router.post("/run",status_code=202)
async def run_prices(admin=Depends(require_admin)):
    try:
        return {"success":True,**await price_jobs.start()}
    except PriceUpdateBusy as exc:
        raise HTTPException(409,str(exc)) from exc
