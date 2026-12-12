"""Email OTP recovery with process-local limits and single-use reset grants."""
import hashlib
import hmac
import logging
import math
import secrets
import smtplib
import ssl
from dataclasses import dataclass
from threading import Lock
from time import monotonic
from email.message import EmailMessage

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field

from app import config
from app.api.auth import hash_password
from app.database.connection import db
from app.database.store import update, utcnow

router = APIRouter(prefix="/api/auth", tags=["Authentication"])
OTP_SECONDS = 60
RESEND_SECONDS = 60
MAX_ATTEMPTS = 2
GENERIC = "Nếu email thuộc tài khoản đang hoạt động, mã OTP 6 số sẽ được gửi tới email đó. Mã có hiệu lực 1 phút."
INVALID_OTP = "Mã OTP không hợp lệ, đã hết hạn hoặc đã bị khóa. Vui lòng yêu cầu mã mới nếu cần."
logger = logging.getLogger(__name__)
MAX_PENDING = 10_000
_state_lock = Lock()
_request_expirations = {}
_challenges = {}
_grants = {}


@dataclass
class Recovery:
    user_id: int
    email_key: str
    token_version: int
    expires_at: float
    otp_hash: str | None
    attempts: int = 0


def purge_expired(now):
    for storage in (_challenges, _grants):
        for key in [key for key, value in storage.items() if value.expires_at <= now]:
            del storage[key]
    for key in [key for key, expires in _request_expirations.items() if expires <= now]:
        del _request_expirations[key]


def request_key(key):
    return hmac.new(config.JWT_SECRET.encode(), key.encode(), hashlib.sha256).hexdigest()



class Forgot(BaseModel):
    email: EmailStr


class VerifyOTP(BaseModel):
    email: EmailStr
    challenge_id: str = Field(min_length=32, max_length=200)
    otp: str = Field(pattern=r"^[0-9]{6}$")


class Reset(BaseModel):
    token: str = Field(min_length=32, max_length=200)
    password: str = Field(min_length=8, max_length=72)
    confirm_password: str = Field(min_length=8, max_length=72)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def otp_digest(challenge, code):
    # Bind the small code space to a random challenge and server-only secret.
    return hmac.new(config.JWT_SECRET.encode(), f"password-otp:{challenge}:{code}".encode(), hashlib.sha256).hexdigest()


def send_email(recipient, subject, content):
    message = EmailMessage()
    message["From"] = config.SMTP_FROM
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(content)
    factory = smtplib.SMTP_SSL if config.SMTP_SSL else smtplib.SMTP
    kwargs = {"timeout": 10}
    if config.SMTP_SSL:
        kwargs["context"] = ssl.create_default_context()
    with factory(config.SMTP_HOST, config.SMTP_PORT, **kwargs) as smtp:
        if config.SMTP_TLS and not config.SMTP_SSL:
            smtp.starttls(context=ssl.create_default_context())
        if config.SMTP_USERNAME:
            smtp.login(config.SMTP_USERNAME, config.SMTP_PASSWORD)
        smtp.send_message(message)
    logger.info("SMTP đã chấp nhận email PCMaker.")


def deliver_reset(email, code, challenge_hash):
    try:
        send_email(email, "PCMaker — Mã OTP đặt lại mật khẩu",
                   f"Mã OTP đặt lại mật khẩu PCMaker của bạn là:\n\n{code}\n\n"
                   "Nhập mã này tại trang Quên mật khẩu đang mở trên PCMaker. "
                   "Mã có hiệu lực 1 phút và chỉ dùng một lần. "
                   "Không chia sẻ mã với người khác. Nếu không yêu cầu, hãy bỏ qua email này.")
    except (OSError, smtplib.SMTPException, ValueError) as exc:
        with _state_lock:
            _challenges.pop(challenge_hash, None)
        logger.error("Không gửi được OTP; kiểm tra SMTP (%s, code=%s).", type(exc).__name__, getattr(exc, "smtp_code", None))


def notify_reset(email):
    try:
        send_email(email, "PCMaker — Mật khẩu đã thay đổi",
                   "Mật khẩu PCMaker của bạn đã được đặt lại. Các phiên đăng nhập cũ đã bị thu hồi.")
    except (OSError, smtplib.SMTPException, ValueError):
        logger.error("Không gửi được thông báo thay đổi mật khẩu.")


@router.post("/forgot-password")
def forgot(payload: Forgot, request: Request, tasks: BackgroundTasks):
    if not config.SMTP_HOST or not config.SMTP_FROM:
        raise HTTPException(503, "Chức năng gửi email chưa được cấu hình. Vui lòng liên hệ quản trị PCMaker.")
    email = str(payload.email).lower()
    email_key = request_key("email:" + email)
    ip_key = request_key("ip:" + (request.client.host if request.client else "unknown"))
    challenge = secrets.token_urlsafe(48)
    challenge_hash = digest(challenge)
    with _state_lock:
        now = monotonic()
        purge_expired(now)
        wait = math.ceil(max(_request_expirations.get(email_key, now), _request_expirations.get(ip_key, now)) - now)
        if wait > 0:
            raise HTTPException(429, f"Vui lòng chờ {wait} giây trước khi gửi lại mã OTP.", headers={"Retry-After": str(wait)})
        if len(_request_expirations) + 2 > MAX_PENDING:
            raise HTTPException(429, "Quá nhiều yêu cầu đặt lại mật khẩu. Vui lòng thử lại sau.", headers={"Retry-After": "60"})
        _request_expirations[email_key] = now + RESEND_SECONDS
        _request_expirations[ip_key] = now + 10
        with db.session() as s:
            user = s.one("SELECT id,token_version FROM dbo.Users WHERE email=? AND is_active=1", (email,))
        if user:
            for storage in (_challenges, _grants):
                for key in [key for key, value in storage.items() if value.user_id == user["id"]]:
                    del storage[key]
            code = f"{secrets.randbelow(1000000):06d}"
            _challenges[challenge_hash] = Recovery(
                user["id"], email_key, user["token_version"], monotonic() + OTP_SECONDS, otp_digest(challenge, code)
            )
            tasks.add_task(deliver_reset, email, code, challenge_hash)
    return {"success": True, "message": GENERIC, "challenge_id": challenge,
            "expires_in": OTP_SECONDS, "retry_after": RESEND_SECONDS}


@router.post("/verify-reset-otp")
def verify_otp(payload: VerifyOTP):
    challenge_hash = digest(payload.challenge_id)
    email_key = request_key("email:" + str(payload.email).lower())
    with _state_lock:
        now = monotonic()
        purge_expired(now)
        challenge = _challenges.get(challenge_hash)
        if not challenge:
            raise HTTPException(400, INVALID_OTP)
        expected = otp_digest(payload.challenge_id, payload.otp)
        if not (hmac.compare_digest(challenge.email_key, email_key)
                and hmac.compare_digest(challenge.otp_hash, expected)):
            challenge.attempts += 1
            if challenge.attempts >= MAX_ATTEMPTS:
                del _challenges[challenge_hash]
            raise HTTPException(400, INVALID_OTP)
        del _challenges[challenge_hash]
        grant = secrets.token_urlsafe(48)
        _grants[digest(grant)] = Recovery(challenge.user_id, challenge.email_key, challenge.token_version, now + OTP_SECONDS, None)
    return {"success": True, "reset_token": grant, "expires_in": OTP_SECONDS,
            "message": "Đã xác minh email. Bạn có thể đặt mật khẩu mới."}


@router.post("/reset-password")
def reset(payload: Reset, tasks: BackgroundTasks):
    if payload.password != payload.confirm_password:
        raise HTTPException(400, "Mật khẩu nhập lại không khớp.")
    token_hash = digest(payload.token)
    invalid = "Phiên đặt mật khẩu không hợp lệ hoặc đã hết hạn. Vui lòng yêu cầu OTP mới."
    with _state_lock:
        purge_expired(monotonic())
        grant = _grants.get(token_hash)
        if not grant:
            raise HTTPException(400, invalid)
        with db.session() as s:
            user = s.one("SELECT id,email,is_active,token_version FROM dbo.Users WITH(UPDLOCK,HOLDLOCK) WHERE id=?", (grant.user_id,))
            if (not user or not user["is_active"] or user["token_version"] != grant.token_version
                    or not hmac.compare_digest(grant.email_key, request_key("email:" + user["email"].lower()))):
                del _grants[token_hash]
                raise HTTPException(400, invalid)
            password_hash = hash_password(payload.password)
            if grant.expires_at <= monotonic():
                del _grants[token_hash]
                raise HTTPException(400, invalid)
            update(s, "Users", user["id"], {"password_hash":password_hash,
                  "token_version":user["token_version"] + 1, "updated_at":utcnow()})
        del _grants[token_hash]
        tasks.add_task(notify_reset, user["email"])
    return {"success": True, "message": "Mật khẩu đã được thay đổi. Vui lòng đăng nhập lại."}
