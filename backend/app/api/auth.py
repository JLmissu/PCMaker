from datetime import datetime, timedelta, timezone
import bcrypt
import jwt
from fastapi import APIRouter, HTTPException
from app.models.user_model import UserRegister, UserLogin
from app.database.store import store
from app.config import JWT_SECRET, JWT_ALGORITHM, JWT_EXPIRE_DAYS

router=APIRouter(prefix="/api/auth",tags=["Authentication"])

def hash_password(password):
    encoded=password.encode("utf-8")
    if not 8<=len(encoded)<=72:
        raise HTTPException(400,"Mật khẩu cần từ 8 đến 72 byte UTF-8.")
    return bcrypt.hashpw(encoded,bcrypt.gensalt()).decode("ascii")

def verify_password(password,hashed):
    try:
        return bcrypt.checkpw(password.encode("utf-8"),hashed.encode("ascii"))
    except (ValueError,UnicodeError):
        return False

def create_access_token(data):
    return jwt.encode({**data,"exp":datetime.now(timezone.utc)+timedelta(days=JWT_EXPIRE_DAYS)},JWT_SECRET,algorithm=JWT_ALGORITHM)

@router.post("/register")
def register(payload:UserRegister):
    if store.user_by_email(payload.email):
        raise HTTPException(400,"Email này đã được đăng ký!")
    data=payload.model_dump(); data["password_hash"]=hash_password(data.pop("password"))
    uid=store.register(data)
    token=create_access_token({"sub":uid,"email":payload.email.lower(),"role":"customer"})
    return {"success":True,"access_token":token,"user":{"id":uid,"full_name":payload.full_name,"email":payload.email.lower(),"role":"customer"}}

@router.post("/login")
def login(payload:UserLogin):
    user=store.user_by_email(payload.email)
    if not user or not user["is_active"] or not verify_password(payload.password,user["password_hash"]):
        raise HTTPException(401,"Email hoặc mật khẩu không chính xác!")
    uid=str(user["id"])
    token=create_access_token({"sub":uid,"email":user["email"],"role":user["role"],"ver":user.get("token_version",0)})
    return {"success":True,"access_token":token,"user":{"id":uid,"full_name":user["full_name"],"email":user["email"],"role":user["role"]}}
