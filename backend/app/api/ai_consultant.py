from collections import defaultdict
import time
from typing import Optional,List,Dict,Any
from fastapi import APIRouter,HTTPException,Depends,UploadFile,File,Request
from pydantic import BaseModel,Field
from google.genai import errors
from app import config
from app.services.ai_service import GeminiAIService
from app.services.vision_service import VisionRecognitionService, MAX_IMAGE_UPLOAD_BYTES
from app.api.dependencies import optional_user,get_current_user
from app.database.connection import db
from app.database.store import store
router=APIRouter(prefix="/api/ai",tags=["AI Consultant"])
_ai_service=None
_vision_service=None
_rate_windows={"suggest":defaultdict(list),"vision":defaultdict(list)}
_last_rate_prune=0.0
_TRUSTED_PROXY_HOSTS={"127.0.0.1","::1"}

def _client_rate_key(request:Request,user):
    if user:
        return f"u:{user['user_id']}"
    client_host=request.client.host if request.client else "unknown"
    if config.TRUST_PROXY_HEADERS and client_host in _TRUSTED_PROXY_HOSTS:
        forwarded=(request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
        if forwarded:
            return f"ip:{forwarded}"
    return f"ip:{client_host}"

def _enforce_rate_limit(bucket:str,key:str,limit:int,detail:str,window_seconds:float=60.0):
    global _last_rate_prune
    now=time.monotonic()
    store_map=_rate_windows[bucket]
    if now-_last_rate_prune>window_seconds:
        _last_rate_prune=now
        for b_map in _rate_windows.values():
            stale=[k for k,stamps in b_map.items() if not stamps or now-stamps[-1]>=window_seconds]
            for k in stale:
                b_map.pop(k,None)
    recent=[ts for ts in store_map.get(key,()) if now-ts<window_seconds]
    if len(recent)>=limit:
        store_map[key]=recent
        raise HTTPException(429,detail)
    recent.append(now)
    store_map[key]=recent

def get_ai_service():
    global _ai_service
    if _ai_service is None: _ai_service=GeminiAIService()
    return _ai_service

def get_vision_service():
    global _vision_service
    if _vision_service is None: _vision_service=VisionRecognitionService()
    return _vision_service

class AIConsultRequest(BaseModel):
    prompt:str=Field(min_length=1,max_length=10000)
    budget:Optional[int]=Field(None,gt=0,le=99999999999999999)
    existing_parts:Optional[List[Dict[str,Any]]]=Field(None,max_length=50)
    current_parts:Optional[List[Dict[str,Any]]]=Field(None,max_length=50)
    conversation_id:Optional[str]=Field(None,max_length=19,pattern=r"^[1-9][0-9]*$")

@router.post("/suggest")
async def suggest_pc_build(request:Request,payload:AIConsultRequest,user=Depends(optional_user)):
    _enforce_rate_limit(
        "suggest",
        _client_rate_key(request,user),
        limit=20,
        detail="Bạn đang gửi yêu cầu tư vấn quá nhanh. Vui lòng chờ 1 phút rồi thử lại.",
    )
    prompt=payload.prompt
    prior_intents=None
    if payload.conversation_id:
        if user is None: raise HTTPException(401,"Cần đăng nhập để tiếp tục hội thoại.")
        history=await db.run(store.conversations,user["user_id"])
        conversation=next((c for c in history if c["_id"]==payload.conversation_id),None)
        if conversation is None: raise HTTPException(404,"Không tìm thấy hội thoại của bạn.")
        prior_intents=[m["content"] for m in conversation["messages"] if m.get("role")=="user"][-6:]
        context="\n".join(m["role"]+": "+m["content"] for m in conversation["messages"][-20:])
        prompt="Lịch sử trao đổi:\n"+context[-24000:]+"\nYêu cầu tiếp theo:\n"+payload.prompt
    try:
        suggest_kwargs={}
        if prior_intents:
            suggest_kwargs["prior_intents"]=prior_intents
        if payload.current_parts:
            suggest_kwargs["current_parts"]=payload.current_parts
        result=await get_ai_service().suggest_build(
            prompt=prompt,
            existing_parts=payload.existing_parts,
            budget=payload.budget,
            intent_prompt=payload.prompt,
            **suggest_kwargs,
        )
    except HTTPException:
        raise
    except errors.APIError as exc:
        if exc.code == 429:
            raise HTTPException(429,"Dịch vụ AI đã vượt hạn mức. Vui lòng thử lại sau.") from None
        if exc.code and exc.code >= 500:
            raise HTTPException(503,"Dịch vụ Gemini đang tạm thời quá tải hoặc gián đoạn. Vui lòng thử lại sau; cấu hình hiện tại vẫn được giữ.") from None
        raise HTTPException(503,"Dịch vụ AI chưa được cấu hình hợp lệ. Vui lòng liên hệ quản trị cửa hàng.") from None
    except Exception:
        raise HTTPException(503,"Dịch vụ AI hiện chưa sẵn sàng. Kiểm tra cấu hình Gemini và thử lại.")
    if user:
        result["conversation_id"]=await db.run(store.save_conversation,user["user_id"],payload.prompt,result["suggestion"],payload.conversation_id)
    return result

@router.get("/conversations")
def get_conversations(user=Depends(get_current_user)):
    return {"success":True,"data":store.conversations(user["user_id"])}

@router.post("/recognize-image")
async def recognize_component_image(request:Request,file:UploadFile=File(...),user=Depends(optional_user)):
    _enforce_rate_limit(
        "vision",
        _client_rate_key(request,user),
        limit=12,
        detail="Bạn đang gửi ảnh quá nhanh. Vui lòng chờ 1 phút rồi thử lại.",
    )
    try:
        raw_bytes=await file.read(MAX_IMAGE_UPLOAD_BYTES+1)
    finally:
        await file.close()
    if len(raw_bytes)>MAX_IMAGE_UPLOAD_BYTES:
        raise HTTPException(400,"Ảnh tải lên vượt quá giới hạn 5 MB.")
    try:
        data=await get_vision_service().recognize_and_match(raw_bytes)
    except HTTPException:
        raise
    except errors.APIError as exc:
        if exc.code == 429:
            raise HTTPException(429,"Dịch vụ AI nhận diện ảnh đã vượt hạn mức. Vui lòng thử lại sau.") from None
        if exc.code and exc.code >= 500:
            raise HTTPException(503,"Dịch vụ Gemini Vision đang tạm thời quá tải. Vui lòng thử lại sau.") from None
        raise HTTPException(503,"Dịch vụ AI nhận diện ảnh chưa được cấu hình hợp lệ.") from None
    except Exception:
        raise HTTPException(503,"Dịch vụ AI nhận diện ảnh hiện chưa sẵn sàng. Kiểm tra cấu hình Gemini và thử lại.")
    return {"success":True,"data":data}
