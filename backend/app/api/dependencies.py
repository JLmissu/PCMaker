from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import jwt
from app.config import JWT_SECRET, JWT_ALGORITHM
from app.database.connection import db
from app.database.store import store

security=HTTPBearer(auto_error=False)

async def optional_user(credentials:HTTPAuthorizationCredentials=Depends(security)):
    if credentials is None: return None
    try:
        payload=jwt.decode(credentials.credentials,JWT_SECRET,algorithms=[JWT_ALGORITHM])
        uid=payload["sub"]
    except (jwt.InvalidTokenError,KeyError):
        raise HTTPException(401,"Token không hợp lệ hoặc đã hết hạn!")
    try:
        row=await db.run(store.user,uid,True)
    except HTTPException as exc:
        if exc.status_code in (400,404): raise HTTPException(401,"Tài khoản không còn tồn tại.")
        raise
    if not row["is_active"]: raise HTTPException(401,"Tài khoản đã bị khóa.")
    if payload.get("ver",0) != row.get("token_version",0):
        raise HTTPException(401,"Phiên đăng nhập đã bị thu hồi. Vui lòng đăng nhập lại.")
    return {"user_id":str(row["id"]),"email":row["email"],"role":row["role"]}

async def get_current_user(user=Depends(optional_user)):
    if user is None: raise HTTPException(401,"Chưa cung cấp token xác thực!")
    return user

async def require_admin(user=Depends(get_current_user)):
    if user["role"]!="admin": raise HTTPException(403,"Chỉ Admin mới có quyền truy cập!")
    return user

async def require_staff(user=Depends(get_current_user)):
    if user["role"] not in ("admin","employee"):
        raise HTTPException(403,"Chỉ nhân viên hoặc quản trị được thực hiện thao tác này.")
    return user
