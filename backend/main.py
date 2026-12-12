from contextlib import asynccontextmanager
from hashlib import sha256
from pathlib import Path
import logging
import pyodbc
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from app.database.connection import db
from app import config
from app.api.warranties import router as warranties_router
from app.api.scrape_logs import router as scrape_logs_router
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth import router as auth_router
from app.api.categories import router as categories_router
from app.api.products import router as products_router
from app.api.cart import router as cart_router
from app.api.pc_builder import router as builder_router
from app.api.ai_consultant import router as ai_router
from app.api.orders import router as orders_router
from app.api.payments import router as payments_router
from app.api.admin_analytics import router as analytics_router
from app.api.users import router as users_router
from app.api.reviews import router as reviews_router
from app.api.prebuilts import router as prebuilts_router
from app.api.management import router as management_router
from app.api.password_reset import router as password_reset_router
from fastapi.staticfiles import StaticFiles
from crawlers.price_jobs import price_jobs

# 1. Dinh nghia Metadata chi tiet cho tung nhom API
tags_metadata = [
    {
        "name": "Authentication",
        "description": "Quan ly dang ky, dang nhap va phan quyen JWT nguoi dung.",
    },
    {
        "name": "Categories",
        "description": "Quan ly danh muc linh kien PC (CPU, Mainboard, RAM, GPU, PSU, Case...).",
    },
    {
        "name": "Products",
        "description": "Quan ly kho san pham linh kien, tra cuu chi tiet va cap nhat ton kho Admin.",
    },
    {
        "name": "Shopping Cart",
        "description": "Quan ly gio hang truc tuyen (Them, sua, xoa linh kien).",
    },
    {
        "name": "PC Builder",
        "description": "Hardware Compatibility Engine: Bat loi tuong thich phan cung va Luu cau hinh PC.",
    },
    {
        "name": "AI Consultant",
        "description": "Tro ly ao Google Gemini tu van lap rap PC ket hop SQL Server.",
    },
    {
        "name": "Orders & Shipping",
        "description": "Xu ly dat hang, tu dong tru ton kho, quan ly van don va lich su don hang.",
    },
    {
        "name": "Payments",
        "description": "Mo phong thanh toan do admin xac nhan; chua ket noi cong VNPAY / MoMo that.",
    },
    {
        "name": "Admin Analytics",
        "description": "Bao cao thong ke hieu qua kinh doanh, doanh thu va canh bao hang ton kho.",
    },
    {
        "name": "Users",
        "description": "Quan ly thong tin ca nhan, cap nhat profile va doi mat khau.",
    },
    {
        "name": "Reviews",
        "description": "Danh gia va xep hang san pham (1-5 sao) tu nguoi dung.",
    },
]

# 2. Noi dung gioi thieu he thong dang Markdown Chuyen Nghiep
description_markdown = """
### WebPCMaker - Enterprise E-Commerce & AI Hardware Compatibility System

He thong API backend Thuong mai Dien tu chuyen sau danh cho viec tu van va kinh doanh linh kien may tinh, tich hop tri tue nhan tao **Google Gemini AI** va **Co so du lieu SQL Server**.

---
### Kien Truc He Thong & 5 Tru Cot Bat Buoc
* **Authentication & Security:** Ma hoa mat khau Hash + Token JWT.
* **Hardware Compatibility Engine:** Kiem tra socket CPU - Mainboard, loai & Bus RAM, cong suat PSU, kich thuoc Case/VGA.
* **AI Consultant (Gemini):** Chon linh kien tu kho SQL Server theo nhu cau; backend kiem tra gia, ton kho va tuong thich, yeu cau AI chon lai khi khong hop le.
* **Inventory & Order Management:** Tu dong tru ton kho khi tao don; admin cap nhat trang thai giao hang va ma van don.
* **Business Analytics:** Admin Dashboard thong ke doanh thu real-time va canh bao hang sap het.

---
*Goi y:* Su dung thanh **Search (Filter)** ben duoi de loc nhanh cac API theo tu khoa.
"""

# 3. Khoi tao FastAPI voi giao dien tuy bien cao cap
@asynccontextmanager
async def lifespan(app):
    health = await db.run(db.health)
    if not health["schema_ready"]:
        raise RuntimeError("Apply the 14-table SQL Server schema before starting the API")
    await price_jobs.startup()
    try:
        yield
    finally:
        await price_jobs.shutdown()

app = FastAPI(
    lifespan=lifespan,
    title="WebPCMaker Enterprise E-Commerce API",
    description=description_markdown,
    version="1.0.0",
    openapi_tags=tags_metadata,
    docs_url="/docs",
    redoc_url="/redoc",
    swagger_ui_parameters={
        "deepLinking": True,
        "displayRequestDuration": True,
        "filter": True,
        "syntaxHighlight.theme": "obsidian",
        "defaultModelsExpandDepth": -1
    }
)

# Match the launcher's project identity without exposing an absolute path.
_project_identity = sha256(
    Path(__file__).resolve().parent.as_posix().rstrip('/').lower().encode('utf-8')
).hexdigest()

@app.get('/__pcmaker/server-info', include_in_schema=False)
def server_info():
    return {'app': 'PCMaker', 'project': _project_identity, 'mode': 'backend'}

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials="*" not in config.CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 4. Dang ky day du cac Routers
app.include_router(auth_router)
app.include_router(password_reset_router)
app.include_router(management_router)
config.PRODUCT_MEDIA_DIR.mkdir(parents=True,exist_ok=True)
app.mount("/media/products",StaticFiles(directory=config.PRODUCT_MEDIA_DIR),name="product-media")
config.PREBUILT_MEDIA_DIR.mkdir(parents=True,exist_ok=True)
app.mount("/media/prebuilts",StaticFiles(directory=config.PREBUILT_MEDIA_DIR),name="prebuilt-media")
app.include_router(prebuilts_router)
app.include_router(categories_router)
app.include_router(products_router)
app.include_router(cart_router)
app.include_router(builder_router)
app.include_router(ai_router)
app.include_router(orders_router)
app.include_router(payments_router)
app.include_router(analytics_router)
app.include_router(users_router)
app.include_router(reviews_router)
app.include_router(warranties_router)
app.include_router(scrape_logs_router)

@app.exception_handler(pyodbc.Error)
async def sql_error_handler(request, exc):
    logging.getLogger(__name__).error("SQL Server error: %s", type(exc).__name__)
    if isinstance(exc, pyodbc.IntegrityError):
        return JSONResponse(status_code=409, content={"detail": "Dữ liệu trùng, thiếu liên kết hoặc vi phạm ràng buộc database."})
    if isinstance(exc, pyodbc.DataError):
        return JSONResponse(status_code=400, content={"detail": "Dữ liệu vượt giới hạn cột SQL Server."})
    if isinstance(exc, pyodbc.ProgrammingError):
        return JSONResponse(status_code=500, content={"detail": "Cấu trúc SQL Server chưa phù hợp. Kiểm tra schema và phiên bản backend."})
    return JSONResponse(status_code=503, content={"detail": "Không thể truy cập SQL Server. Kiểm tra dịch vụ và cấu hình kết nối."})

@app.get("/", tags=["System Status"])
def root():
    health=db.health()
    if not health["schema_ready"]:
        return JSONResponse(status_code=503, content={"detail": "Cần database SQL Server có schema 14 bảng."})
    return {"status":"online", "system":"WebPCMaker Enterprise E-Commerce Engine", "database":"SQL Server", "database_name":health["database_name"], "database_connected":True, "swagger_docs":"/docs", "redoc_docs":"/redoc"}
