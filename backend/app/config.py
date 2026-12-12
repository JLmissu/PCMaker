import os
from dotenv import load_dotenv

from pathlib import Path

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

SQL_SERVER = os.getenv("SQL_SERVER", "localhost")
SQL_DATABASE = os.getenv("SQL_DATABASE", "QuanLyLinhKienMayTinh")
SQL_DRIVER = os.getenv("SQL_DRIVER", "ODBC Driver 17 for SQL Server")
SQL_TRUSTED_CONNECTION = os.getenv("SQL_TRUSTED_CONNECTION", "yes").lower() == "yes"
SQL_USERNAME = os.getenv("SQL_USERNAME", "")
SQL_PASSWORD = os.getenv("SQL_PASSWORD", "")
SQL_ENCRYPT = os.getenv("SQL_ENCRYPT", "yes")
SQL_TRUST_SERVER_CERTIFICATE = os.getenv("SQL_TRUST_SERVER_CERTIFICATE", "yes")
SQL_TIMEOUT = int(os.getenv("SQL_TIMEOUT", "10"))
def _parse_model_list(raw: str) -> list[str]:
    return [model.strip() for model in (raw or "").split(",") if model.strip()]


GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODELS = _parse_model_list(os.getenv("GEMINI_MODELS", "gemini-3.8-flash,gemini-3.1-flash-lite,gemini-2.5-flash"))
_INITIAL_GEMINI_MODELS = list(GEMINI_MODELS)
GEMINI_PART_SEARCH_MODELS = _parse_model_list(os.getenv("GEMINI_PART_SEARCH_MODELS", "")) or list(GEMINI_MODELS)
GEMINI_REPLY_MODELS = _parse_model_list(os.getenv("GEMINI_REPLY_MODELS", "")) or list(GEMINI_MODELS)
GEMINI_503_COOLDOWN_SECONDS = max(0, int(os.getenv("GEMINI_503_COOLDOWN_SECONDS", "300")))
CORS_ORIGINS = [origin.strip() for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if origin.strip()]
TRUST_PROXY_HEADERS = os.getenv("TRUST_PROXY_HEADERS", "no").lower() == "yes"
JWT_SECRET = os.getenv("JWT_SECRET", "")
if len(JWT_SECRET.encode("utf-8")) < 32:
    raise RuntimeError("JWT_SECRET must contain at least 32 bytes; configure backend/.env")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_DAYS = 7
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USERNAME = os.getenv("SMTP_USERNAME", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM = os.getenv("SMTP_FROM", "")
SMTP_TLS = os.getenv("SMTP_TLS", "yes").lower() == "yes"
SMTP_SSL = os.getenv("SMTP_SSL", "no").lower() == "yes"
PUBLIC_FRONTEND_URL = os.getenv("PUBLIC_FRONTEND_URL", "http://127.0.0.1:5173").rstrip("/")
PRODUCT_MEDIA_DIR = Path(__file__).resolve().parents[1] / "media" / "products"
PREBUILT_MEDIA_DIR = Path(__file__).resolve().parents[1] / "media" / "prebuilts"
WARRANTY_MEDIA_DIR = Path(__file__).resolve().parents[1] / "media" / "warranties"
PAYMENT_BANK_BIN = os.getenv("PAYMENT_BANK_BIN", "")
PAYMENT_BANK_NAME = os.getenv("PAYMENT_BANK_NAME", "")
PAYMENT_ACCOUNT_NUMBER = os.getenv("PAYMENT_ACCOUNT_NUMBER", "")
PAYMENT_ACCOUNT_NAME = os.getenv("PAYMENT_ACCOUNT_NAME", "")
PAYMENT_STATIC_QR_URL = os.getenv("PAYMENT_STATIC_QR_URL", "")

# Background price updates run only while this backend is online.
PRICE_CRAWLER_ENABLED = os.getenv("PRICE_CRAWLER_ENABLED", "no").lower() == "yes"
PRICE_CRAWLER_INTERVAL_HOURS = max(1, min(168, int(os.getenv("PRICE_CRAWLER_INTERVAL_HOURS", "6"))))
PRICE_CRAWLER_TIMEOUT = max(3, min(60, int(os.getenv("PRICE_CRAWLER_TIMEOUT", "15"))))
PRICE_CRAWLER_REQUEST_DELAY = 0.3
PRICE_CRAWLER_MAX_CHANGE_PERCENT = max(0, int(os.getenv("PRICE_CRAWLER_MAX_CHANGE_PERCENT", "50")))
PRICE_CRAWLER_HOSTS = {
    "memoryzone.com.vn",
    "hacom.vn",
    "gearvn.com",
    "nguyencongpc.vn",
    "tinhocngoisao.com",
    "songphuong.vn",
    "vitinhtruongthinh.com",
    "skycomputer.vn",
}
