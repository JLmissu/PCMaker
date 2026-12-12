from fastapi import APIRouter,Depends
from app.api.dependencies import require_admin
from app.database.store import store
router=APIRouter(prefix="/api/admin/analytics",tags=["Admin Analytics"])

@router.get("/dashboard-summary")
def get_dashboard_summary(admin=Depends(require_admin)):
    return {"success":True,"data":store.analytics()}

@router.get("/low-stock-items")
def get_low_stock_items(admin=Depends(require_admin)):
    return {"success":True,"data":store.low_stock()}
