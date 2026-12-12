"""Gemini selects catalog IDs; the backend verifies and renders the proposal."""
import asyncio
import json
import logging
from fastapi import HTTPException
from google import genai
from google.genai import errors as genai_errors, types
from pydantic import BaseModel,ConfigDict,Field,ValidationError
from app import config
from app.database.connection import db
from app.database.store import store
from app.services.build_candidates import (
    build_candidates,
    classify_workload,
    external_cpu_lacks_store_board,
    find_minimum_compatible_build,
    is_office_or_study_workload,
    minimum_required_budget,
)
from app.services.gemini_router import (
    get_model_chain,
    is_transient_model_error,
    mark_model_healthy,
    mark_model_unavailable,
)

SUGGESTION_TIMEOUT_SECONDS = 180


class SuggestedItem(BaseModel):
    model_config=ConfigDict(extra="forbid")
    product_id:str=Field(pattern=r"^[1-9][0-9]{0,18}$")
    quantity:int=Field(strict=True,ge=1,le=2147483647)
    reason:str=Field(default="",max_length=1000)


class SuggestedBuild(BaseModel):
    model_config=ConfigDict(extra="forbid")
    items:list[SuggestedItem]=Field(default_factory=list,max_length=50)
    candidate_id:str=Field(default="",max_length=50)
    explanation:str=Field(default="",max_length=2000)


class ReplyItemReason(BaseModel):
    model_config=ConfigDict(extra="forbid")
    product_id:str=Field(min_length=1,max_length=64)
    reason:str=Field(default="",max_length=500)


class UserReplyPayload(BaseModel):
    model_config=ConfigDict(extra="forbid")
    explanation:str=Field(default="",max_length=2000)
    item_reasons:list[ReplyItemReason]=Field(default_factory=list,max_length=50)


class GeminiAIService:
    def __init__(self):
        if not config.GEMINI_API_KEY:
            raise ValueError("Chưa cấu hình GEMINI_API_KEY trong file .env")
        self.client=genai.Client(api_key=config.GEMINI_API_KEY,http_options=types.HttpOptions(timeout=25000,
            retry_options=types.HttpRetryOptions(attempts=2,initial_delay=1,max_delay=2,jitter=0.5,
                http_status_codes=[408,500,502,503,504])))

    async def _query_database_products(self,category_slug=None,max_price=None):
        products=await db.run(store.ai_inventory,category_slug,max_price)
        fields=("_id","name","sku","best_price","category_slug","brand","specs","stock_quantity")
        return [{key:product[key] for key in fields} for product in products]

    async def suggest_build(self,prompt,existing_parts=None,budget=None,intent_prompt=None,prior_intents=None,current_parts=None):
        try:
            return await asyncio.wait_for(
                self._suggest_attempts(prompt,existing_parts,budget,intent_prompt,prior_intents,current_parts),
                timeout=SUGGESTION_TIMEOUT_SECONDS,
            )
        except TimeoutError:
            raise HTTPException(504,"AI phản hồi quá lâu. Vui lòng thử lại; cấu hình hiện tại vẫn được giữ.") from None

    async def _suggest_attempts(self,prompt,existing_parts,budget,intent_prompt=None,prior_intents=None,current_parts=None):
        feedback=""
        for attempt in range(1,4):
            try:
                result=await self._suggest_once(prompt,existing_parts,budget,feedback,intent_prompt,prior_intents,current_parts)
            except HTTPException as exc:
                if exc.status_code!=502:
                    raise
                feedback=str(exc.detail)
                if attempt==3:
                    raise HTTPException(502,"AI chưa tạo được cấu hình hợp lệ sau 3 lần chọn: "+feedback) from None
            else:
                result["generation_attempts"]=attempt
                if (
                    result["success"]
                    or attempt==3
                    or result.get("budget_too_low")
                    or result.get("owned_part_incompatible")
                    or result.get("no_compatible_build")
                ):
                    return result
                feedback="Cấu hình chưa đầy đủ: "+"; ".join(i["message"] for i in result["compatibility"]["issues"])

    async def _suggest_once(self,prompt,existing_parts,budget,feedback,intent_prompt=None,prior_intents=None,current_parts=None):
        effective_intent=intent_prompt or prompt
        owned=await db.run(store.build_parts,existing_parts or [])
        inventory=await self._query_database_products(max_price=budget)
        categories=await db.run(store.categories)
        preferred_ids=[
            p.get("product_id") or p.get("_id")
            for p in (current_parts or [])
            if not p.get("owned") and not p.get("external") and (p.get("product_id") or p.get("_id"))
        ]
        candidate_kwargs={}
        if preferred_ids:
            candidate_kwargs["preferred_ids"]=preferred_ids
        if prior_intents:
            candidate_kwargs["prior_intents"]=prior_intents
        candidates=await asyncio.to_thread(
            build_candidates,inventory,owned,categories,budget,effective_intent,**candidate_kwargs
        )
        full_inventory=inventory if budget is None else None
        if not candidates:
            floor_kwargs={"allow_igpu_fallback":True}
            if prior_intents:
                floor_kwargs["prior_intents"]=prior_intents
            min_floor,witness=find_minimum_compatible_build(
                inventory,owned,categories,effective_intent,**floor_kwargs
            )
            if min_floor is None:
                if full_inventory is None:
                    full_inventory=await self._query_database_products(max_price=None)
                if full_inventory:
                    min_floor,witness=find_minimum_compatible_build(
                        full_inventory,owned,categories,effective_intent,**floor_kwargs
                    )
            if budget is not None and min_floor is not None and budget<min_floor:
                msg=(
                    f"Ngân sách {budget:,.0f} VND thấp hơn mức tối thiểu có thể dựng cấu hình tương thích từ kho hiện tại "
                    f"(tối thiểu khoảng {min_floor:,.0f} VND). Bạn có thể tăng ngân sách hoặc đánh dấu linh kiện đã có sẵn (0 VND)."
                )
                return {
                    "success":False,
                    "budget_too_low":True,
                    "min_required_budget":min_floor,
                    "suggestion":msg,
                    "build":[],
                    "total_price":0,
                    "budget":budget,
                    "compatibility":{
                        "status":"incomplete",
                        "issues":[{"code":"BUDGET_TOO_LOW","severity":"warning","message":msg}],
                        "unchecked_checks":[],
                    },
                    "explanation":msg,
                    "candidate_id":"",
                }
            if (
                budget is not None
                and min_floor is not None
                and witness is not None
                and all(any(p["_id"]==it["product_id"] for p in inventory) for it in witness["items"])
            ):
                candidates=[{"candidate_id":"PA01",**witness}]
            else:
                if full_inventory is None:
                    full_inventory=await self._query_database_products(max_price=None)
                if full_inventory:
                    if owned:
                        owned_names=", ".join(p.get("name") or p.get("sku") or p.get("category_slug","") for p in owned)
                        msg=(
                            f"Không thể ghép cấu hình tương thích từ kho hiện tại với linh kiện đã có sẵn ({owned_names}). "
                            "Bạn có thể bỏ đánh dấu linh kiện này hoặc đổi sang linh kiện tương thích với kho hiện tại."
                        )
                        return {
                            "success":False,
                            "owned_part_incompatible":True,
                            "suggestion":msg,
                            "build":[],
                            "total_price":0,
                            "budget":budget,
                            "compatibility":{
                                "status":"incomplete",
                                "issues":[{"code":"OWNED_PART_INCOMPATIBLE","severity":"warning","message":msg}],
                                "unchecked_checks":[],
                            },
                            "explanation":msg,
                            "candidate_id":"",
                        }
                    msg="Hiện không thể ghép một cấu hình tương thích hoàn chỉnh từ kho linh kiện còn hàng."
                    return {
                        "success":False,
                        "no_compatible_build":True,
                        "suggestion":msg,
                        "build":[],
                        "total_price":0,
                        "budget":budget,
                        "compatibility":{
                            "status":"incomplete",
                            "issues":[{"code":"NO_COMPATIBLE_BUILD","severity":"warning","message":msg}],
                            "unchecked_checks":[],
                        },
                        "explanation":msg,
                        "candidate_id":"",
                    }
        skip_unavailable_board=external_cpu_lacks_store_board(owned,inventory) and not any(p.get("category_slug")=="motherboard" for p in owned)
        candidates_for_llm=candidates[:12]
        schema=SuggestedBuild.model_json_schema()
        if candidates_for_llm:
            schema["properties"]["candidate_id"]["enum"]=[c["candidate_id"] for c in candidates_for_llm]
            schema["properties"]["candidate_id"].pop("default",None)
            schema["required"]=["candidate_id","explanation"]
        if candidates_for_llm:
            used_ids={item["product_id"] for c in candidates_for_llm for item in c["items"]}
            llm_inventory=[
                {
                    "_id":p["_id"],
                    "name":p["name"],
                    "sku":p["sku"],
                    "best_price":p["best_price"],
                    "category_slug":p["category_slug"],
                    "brand":p["brand"],
                    "specs":{k:v for k,v in (p.get("specs") or {}).items() if k!="warranty_months"},
                }
                for p in inventory
                if p["_id"] in used_ids
            ]
        else:
            llm_inventory=inventory
        system_instruction=(
            "Bạn tư vấn lắp ráp PC cho WebPCMaker. Chỉ chọn từ kho JSON bên dưới, trả JSON theo schema, không lặp lại linh kiện khách đã có. "
            "Viết explanation (và reason ngắn nếu cần) dựa hoàn toàn trên tên/thông số có trong kho, không suy đoán hiệu năng hay FPS chưa có dữ liệu. "
            "Ngân sách là mức tổng cấu hình dự kiến; quantity là số đơn vị bán theo SKU (VD 2x8GB là 1 bộ, chọn quantity=1). "
            "Giữ tương thích chặt chẽ (Socket CPU-Mainboard, chuẩn DDR, chuẩn SSD, kích thước GPU/Vỏ/Tản nhiệt, công suất nguồn) và không trộn DDR4/DDR5. "
            "Nếu khách có CPU ngoài kho socket cũ chưa có Mainboard trong kho thì bỏ qua Mainboard và ghi chú rõ trong explanation. "
            "Khi khách đã có sẵn linh kiện (0 VND), giữ nguyên phần ngân sách tương ứng của món đã có, không dồn sang GPU hay món khác. "
            "Với Gaming/Đồ họa/AI/Game: chọn phương án cân bằng P/P cao nhất (thường PA01, PA02...). "
            "Với Văn phòng/Học tập CNTT-Web-Kinh tế: ưu tiên CPU có iGPU + RAM/SSD hợp lý + Tản nhiệt, không chọn GPU rời. "
            "Nếu không có phương án phù hợp, trả items rỗng và nêu lý do trong explanation.\n"
            "Kho hàng:\n"+json.dumps(llm_inventory,ensure_ascii=False)+
            "\nQuy tắc danh mục:\n"+json.dumps([
                {
                    "slug":c["slug"],
                    "required_in_build":(
                        False
                        if (c["slug"]=="gpu" and is_office_or_study_workload(effective_intent) and not any(p.get("category_slug")=="gpu" for p in owned)) or (c["slug"]=="motherboard" and skip_unavailable_board)
                        else (True if c["slug"]=="cooler" else c["required_in_build"])
                    ),
                    "allow_multiple":c["allow_multiple"],
                }
                for c in categories
            ],ensure_ascii=False))
        user_content=("Yêu cầu: "+prompt+"\nNgân sách cấu hình dự kiến: "+str(budget)+
                      "\nLinh kiện đã có (đã đối chiếu database): "+json.dumps(owned,ensure_ascii=False,default=str))
        if current_parts:
            compact_current=[
                {"product_id":p.get("product_id") or p.get("_id"),"category_slug":p.get("category_slug"),"name":p.get("name")}
                for p in current_parts if not p.get("owned")
            ]
            if compact_current:
                user_content+="\nCấu hình hiện tại khách đang xem (ưu tiên giữ các món phù hợp nếu chỉ chỉnh một phần): "+json.dumps(compact_current,ensure_ascii=False)
        if candidates_for_llm:
            user_content+="\nCác phương án đã được backend kiểm tra giá và tương thích:\n"+json.dumps(candidates_for_llm,ensure_ascii=False)
            user_content+="\nChọn duy nhất candidate_id phù hợp nhất với nhu cầu. Không đổi linh kiện hoặc số lượng của phương án. Viết explanation dựa trên tên/thông số trong kho; items có thể để rỗng."
        if feedback:
            user_content+="\nLần chọn trước chưa hợp lệ. Hãy chọn lại theo kho hiện tại và khắc phục các lỗi sau:\n"+feedback

        def generate_search():
            last_error=None
            for model in get_model_chain("search"):
                try:
                    text=self.client.models.generate_content(model=model,contents=user_content,
                        config=types.GenerateContentConfig(system_instruction=system_instruction,temperature=0.2,
                            response_mime_type="application/json",response_json_schema=schema,max_output_tokens=4096)).text
                    mark_model_healthy(model)
                    return text,model
                except Exception as exc:
                    last_error=exc
                    mark_model_unavailable(model,exc)
                    logging.getLogger(__name__).warning("AI model request failed: model=%s code=%s type=%s",model,getattr(exc,"code",None),type(exc).__name__)
            if last_error:
                raise last_error
            raise RuntimeError("No Gemini model configured")

        used_fallback=False
        search_model_used=""
        try:
            search_coro=asyncio.to_thread(generate_search)
            if candidates:
                raw,search_model_used=await asyncio.wait_for(
                    search_coro,
                    timeout=max(0.05,float(SUGGESTION_TIMEOUT_SECONDS)*0.75),
                )
            else:
                raw,search_model_used=await search_coro
        except Exception as exc:
            if not (candidates and is_transient_model_error(exc)):
                raise
            logging.getLogger(__name__).warning("Gemini transient failure (%s); falling back to %s",type(exc).__name__,candidates[0]["candidate_id"])
            used_fallback=True
            proposal=SuggestedBuild(
                candidate_id=candidates[0]["candidate_id"],
                explanation="Dịch vụ Gemini đang tạm bận; hệ thống tự động chọn phương án cân bằng nhất từ bộ lọc kho đã kiểm tra tương thích và giá.",
            )
        else:
            try:
                proposal=SuggestedBuild.model_validate_json(raw or "")
            except (ValidationError,ValueError,TypeError):
                if candidates:
                    logging.getLogger(__name__).warning("Gemini returned invalid JSON; falling back to %s",candidates[0]["candidate_id"])
                    used_fallback=True
                    proposal=SuggestedBuild(
                        candidate_id=candidates[0]["candidate_id"],
                        explanation="Phản hồi định dạng từ Gemini chưa chuẩn; hệ thống tự động chọn phương án cân bằng nhất từ bộ lọc kho đã kiểm tra tương thích và giá.",
                    )
                else:
                    raise HTTPException(502,"AI trả về cấu hình sai định dạng. Vui lòng thử lại.") from None
        if proposal.candidate_id:
            candidate=next((c for c in candidates if c["candidate_id"]==proposal.candidate_id),None)
            if candidate is None:
                raise HTTPException(502,"AI chọn mã phương án không có trong danh sách đã kiểm tra.")
            reasons={item.product_id:item.reason for item in proposal.items}
            proposal.items=[SuggestedItem(**item,reason=reasons.get(item["product_id"],"")) for item in candidate["items"]]
        permitted={p["_id"] for p in inventory}
        if any(item.product_id not in permitted for item in proposal.items):
            raise HTTPException(502,"AI đề xuất linh kiện ngoài kho hoặc vượt giới hạn giá. Vui lòng thử lại.")
        combined=[
            (
                {
                    "product_id":p["product_id"],
                    "quantity":p["quantity"],
                    "external":True,
                    "category_slug":p["category_slug"],
                    "name":p["name"],
                    "sku":p["sku"],
                    "brand":p.get("brand","Ngoài kho"),
                    "specs":p.get("specs") or {},
                }
                if p.get("external")
                else {"product_id":p["product_id"],"quantity":p["quantity"]}
            )
            for p in owned
        ]+[p.model_dump() for p in proposal.items]
        try:
            assessment=await db.run(store.assess_build,combined)
        except HTTPException as exc:
            if exc.status_code in (400,404):
                raise HTTPException(502,"Linh kiện AI đề xuất không còn hợp lệ trong kho. Vui lòng thử lại.") from None
            raise
        owned_quantities={p["product_id"]:p["quantity"] for p in owned}
        reasons={item.product_id:item.reason.strip() for item in proposal.items}
        build=[]
        total=0
        for part in assessment["items"]:
            existing_quantity=owned_quantities.get(part["product_id"],0)
            purchase_quantity=max(0,part["quantity"]-existing_quantity)
            if purchase_quantity>part["stock_quantity"]:
                raise HTTPException(502,f"{part['name']}: cần mua {purchase_quantity}, vượt tồn kho hiện tại {part['stock_quantity']}.")
            line_total=part["best_price"]*purchase_quantity
            total+=line_total
            item_entry={"product_id":part["product_id"],"name":part["name"],"sku":part["sku"],
                        "category_slug":part["category_slug"],"quantity":part["quantity"],
                        "existing_quantity":existing_quantity,"purchase_quantity":purchase_quantity,
                        "price":part["best_price"],"line_total":line_total,
                        "reason":reasons.get(part["product_id"]) or ("Giữ lại linh kiện khách đã có." if purchase_quantity==0 else "Chọn từ kho hiện tại và đối chiếu với các linh kiện trong cấu hình.")}
            if part.get("external"):
                item_entry["external"]=True
                item_entry["brand"]=part.get("brand","Ngoài kho")
                item_entry["specs"]=part.get("specs") or {}
            build.append(item_entry)
        if budget is not None and total>budget:
            raise HTTPException(502,f"Tổng giá cấu hình {total:,.0f} VND vượt ngân sách {budget:,.0f} VND; cần giảm {total-budget:,.0f} VND.")
        compatibility=assessment["compatibility"]
        if compatibility["status"]=="incompatible":
            errors="; ".join(i["message"] for i in compatibility["issues"] if i["severity"]=="error")
            raise HTTPException(502,"Cấu hình AI đề xuất không tương thích: "+errors)
        workload=classify_workload(effective_intent,prior_prompts=prior_intents)
        if build and workload in {"gaming","graphics_work"} and not any(item["category_slug"]=="gpu" for item in build):
            dgpu_kwargs={"require_dgpu":True}
            if prior_intents:
                dgpu_kwargs["prior_intents"]=prior_intents
            dgpu_floor=minimum_required_budget(inventory,owned,categories,effective_intent,**dgpu_kwargs)
            if dgpu_floor is None and budget is not None:
                if full_inventory is None:
                    full_inventory=await self._query_database_products(max_price=None)
                if full_inventory:
                    dgpu_floor=minimum_required_budget(full_inventory,owned,categories,effective_intent,**dgpu_kwargs)
            warn_msg=(
                "Ngân sách hiện tại chưa đủ để lắp thêm card đồ họa rời (GPU) cho nhu cầu Gaming/Đồ họa; "
                "hệ thống tạm dùng đồ họa tích hợp (iGPU) của CPU."
                +(f" Cần tối thiểu khoảng {dgpu_floor:,.0f} VND để có GPU rời." if dgpu_floor is not None else "")
            )
            compatibility["issues"].append({
                "code":"NO_DGPU_IN_BUDGET",
                "severity":"warning",
                "message":warn_msg,
            })
            if compatibility["status"]=="compatible":
                compatibility["status"]="warning"
        success=compatibility["status"] in {"compatible","warning"}
        explanation_text=proposal.explanation.strip()
        reply_model_used=search_model_used

        # Stage 2: when a dedicated reply model (e.g. gemini-3.1-flash-lite) is configured,
        # let it craft the concise, natural Vietnamese user-facing explanation for the chosen parts.
        reply_models=get_model_chain("reply")
        if not used_fallback and build and reply_models and reply_models[0]!=search_model_used:
            reply_schema=UserReplyPayload.model_json_schema()
            reply_system=(
                "Bạn là chuyên viên tư vấn WebPCMaker viết câu trả lời tiếng Việt tự nhiên, ngắn gọn, dễ hiểu cho khách hàng "
                "dựa ĐÚNG vào cấu hình linh kiện đã được chọn và kiểm tra bên dưới. "
                "Không thay đổi linh kiện, không bịa thông số hay FPS chưa có dữ liệu. "
                "Trả về JSON theo schema gồm explanation (2-4 câu tổng quan về sự cân bằng hiệu năng/giá và độ tương thích) "
                "và item_reasons (mỗi linh kiện 1 câu ngắn gọn nêu lý do phù hợp)."
            )
            compact_build=[
                {
                    "product_id":item["product_id"],
                    "category":item["category_slug"],
                    "name":item["name"],
                    "price":item["price"],
                    "quantity":item["quantity"],
                    "existing_quantity":item["existing_quantity"],
                }
                for item in build
            ]
            reply_prompt=(
                f"Yêu cầu khách hàng: {prompt}\n"
                f"Ngân sách cấu hình dự kiến: {budget}\n"
                f"Tổng tiền mua thêm: {total:,.0f} VND\n"
                f"Linh kiện đã chọn:\n{json.dumps(compact_build,ensure_ascii=False)}\n"
                f"Lưu ý tương thích:\n{json.dumps(compatibility.get('issues') or [],ensure_ascii=False)}"
            )

            def generate_reply():
                last_err=None
                for model in reply_models:
                    try:
                        text=self.client.models.generate_content(
                            model=model,
                            contents=reply_prompt,
                            config=types.GenerateContentConfig(
                                system_instruction=reply_system,
                                temperature=0.3,
                                response_mime_type="application/json",
                                response_json_schema=reply_schema,
                                max_output_tokens=1536,
                            ),
                        ).text
                        mark_model_healthy(model)
                        return text,model
                    except Exception as exc:
                        last_err=exc
                        mark_model_unavailable(model,exc)
                        logging.getLogger(__name__).warning("AI reply model request failed: model=%s code=%s type=%s",model,getattr(exc,"code",None),type(exc).__name__)
                if last_err:
                    raise last_err
                raise RuntimeError("No Gemini reply model configured")

            try:
                reply_raw,chosen_reply_model=await asyncio.to_thread(generate_reply)
                reply_payload=UserReplyPayload.model_validate_json(reply_raw or "")
                if reply_payload.explanation.strip():
                    explanation_text=reply_payload.explanation.strip()
                reason_map={r.product_id:r.reason.strip() for r in reply_payload.item_reasons if r.reason.strip()}
                for item in build:
                    if item["product_id"] in reason_map:
                        item["reason"]=reason_map[item["product_id"]]
                reply_model_used=chosen_reply_model
            except Exception as exc:
                logging.getLogger(__name__).warning("AI reply stage fallback to search explanation: %s",type(exc).__name__)

        lines=["Cấu hình từ kho hiện tại:" if success else "Chưa xác nhận được cấu hình hoàn chỉnh từ kho hiện tại."]
        if explanation_text:
            lines.append(explanation_text)
        for item in build:
            lines.append(f"- {item['name']} ({item['sku']}): {item['quantity']} x {item['price']:,.0f} VND; đã có {item['existing_quantity']}.")
            lines.append("  Lý do: "+item["reason"])
        lines.append(f"Tổng tiền mua thêm: {total:,.0f} VND.")
        lines.extend("- "+issue["message"] for issue in compatibility["issues"])
        unchecked_labels={"CPU_MODEL_SUPPORT":"model CPU theo danh sách hỗ trợ mainboard",
                          "CPU_BIOS_SUPPORT":"phiên bản BIOS hỗ trợ CPU",
                          "SSD_INTERFACE_SUPPORT":"chuẩn kết nối SSD với mainboard"}
        if compatibility.get("unchecked_checks"):
            lines.append("Chưa xác minh: "+"; ".join(unchecked_labels.get(code,code) for code in compatibility["unchecked_checks"])+".")
        return {"success":success,"suggestion":"\n".join(lines),"build":build,"total_price":total,
                "budget":budget,"compatibility":compatibility,"explanation":explanation_text,
                "candidate_id":proposal.candidate_id,
                "models_used":{"part_search":search_model_used,"reply":reply_model_used},
                **({"fallback":True} if used_fallback else {})}
