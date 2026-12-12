import io
import warnings
import zipfile
import uuid
from decimal import Decimal
from uuid import UUID
from datetime import datetime,timedelta,timezone
from typing import Literal,Optional
from fastapi import APIRouter,Depends,HTTPException,UploadFile,File,Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel,Field,EmailStr
from openpyxl import Workbook,load_workbook
from PIL import Image,ImageOps,UnidentifiedImageError
from app.api.dependencies import require_admin,require_staff
from app.api.auth import hash_password
from app.database import operations
from app.database.connection import db
from app.database.store import store,utcnow
from app import config
from app.models.phone_number import OptionalPhoneNumber

router=APIRouter(prefix="/api/admin",tags=["Store Management"])

class StockLine(BaseModel):
    product_id:str=Field(pattern=r"^[1-9][0-9]{0,18}$")
    quantity:int=Field(gt=0,le=2147483647)
    unit_cost:Decimal=Field(default=Decimal(0),ge=0,le=Decimal("99999999999999999.99"),decimal_places=2)

class StockForm(BaseModel):
    request_key:UUID=Field(default_factory=uuid.uuid4)
    movement_type:Literal["receipt","issue"]
    items:list[StockLine]=Field(min_length=1,max_length=250)
    supplier:Optional[str]=Field(None,max_length=200)
    notes:str=Field(min_length=3,max_length=1000)

class PersonForm(BaseModel):
    full_name:str=Field(min_length=1,max_length=200)
    phone_number:OptionalPhoneNumber=None
    role:Literal["customer","employee","shipper","admin"]="customer"
    is_active:bool=True

class PersonCreate(PersonForm):
    email:EmailStr
    password:str=Field(min_length=8,max_length=72)

@router.get("/users")
def users(role:Optional[Literal["customer","employee","shipper","admin"]]=None,search:Optional[str]=Query(None,max_length=200),page:int=Query(1,ge=1,le=100000),admin=Depends(require_admin)):
    return operations.people(role,search,page)

@router.post("/users")
def add_user(payload:PersonCreate,admin=Depends(require_admin)):
    data=payload.model_dump(); data["email"]=str(data["email"]).lower()
    if store.user_by_email(data["email"]): raise HTTPException(409,"Email đã tồn tại.")
    data["password_hash"]=hash_password(data.pop("password"))
    return {"success":True,"id":store.register(data)}

@router.put("/users/{uid}")
def edit_user(uid:str,payload:PersonForm,admin=Depends(require_admin)):
    operations.save_person(uid,payload.model_dump(),admin["user_id"])
    return {"success":True}

@router.get("/inventory")
def inventory(user=Depends(require_staff)):
    return {"data":operations.inventory()}

@router.post("/inventory/documents")
def move_inventory(payload:StockForm,user=Depends(require_staff)):
    return {"success":True,"id":operations.move_inventory(payload,int(user["user_id"]))}

def workbook_response(sheets,filename):
    from openpyxl.styles import Alignment,Border,Font,PatternFill,Side
    thin=Side(style="thin",color="CBD5E1")
    accent_bottom=Side(style="medium",color="D5E65A")
    cell_border=Border(left=thin,right=thin,top=thin,bottom=thin)
    head_border=Border(left=thin,right=thin,top=thin,bottom=accent_bottom)
    book=Workbook(); book.remove(book.active)
    for title,headings,rows in sheets:
        sheet=book.create_sheet(title); sheet.append(headings); sheet.freeze_panes="A2"
        sheet.row_dimensions[1].height=28
        for cell in sheet[1]:
            cell.font=Font(name="Segoe UI",size=10.5,bold=True,color="FFFFFF")
            cell.fill=PatternFill("solid",fgColor="0F172A")
            cell.alignment=Alignment(horizontal="center",vertical="center")
            cell.border=head_border
        for r_idx,row in enumerate(rows,2):
            sheet.append([v.replace(tzinfo=None) if hasattr(v,"tzinfo") and v.tzinfo else v for v in row])
            sheet.row_dimensions[r_idx].height=22
            bg=PatternFill("solid",fgColor="F8FAFC" if r_idx%2==0 else "FFFFFF")
            for cell,value in zip(sheet[sheet.max_row],row):
                if isinstance(value,str): cell.data_type="s"
                cell.font=Font(name="Segoe UI",size=10,color="0F172A")
                cell.fill=bg
                cell.border=cell_border
                if isinstance(value,(int,float,Decimal)) and not isinstance(value,bool):
                    cell.number_format="#,##0"
                    cell.alignment=Alignment(horizontal="right",vertical="center")
                else:
                    cell.alignment=Alignment(horizontal="left",vertical="center")
        sheet.auto_filter.ref=sheet.dimensions
        for column in sheet.columns:
            sheet.column_dimensions[column[0].column_letter].width=min(55,max(16,max(len(str(c.value or "")) for c in column)+4))
    output=io.BytesIO(); book.save(output); output.seek(0)
    return StreamingResponse(output,media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",headers={"Content-Disposition":f'attachment; filename="{filename}"',"Cache-Control":"no-store"})

@router.get("/inventory/export.xlsx")
def export_stock(user=Depends(require_staff)):
    from app.services.excel_templates import build_inventory_export_workbook
    with db.session() as s:
        products=s.all("SELECT sku,name,stock_quantity,best_price FROM dbo.Products ORDER BY id")
        docs = s.all("SELECT * FROM dbo.StockDocuments ORDER BY id")
        product_map = {row["id"]:row for row in s.all("SELECT id,sku,name FROM dbo.Products")}
        movements = [[doc["document_code"], doc["movement_type"], doc["created_at"], doc["notes"],
                      item["sku"], item["name"], item["quantity"], item["unit_cost"], item["stock_before"], item["stock_after"]]
                     for doc in docs for item in operations.stock_rows(doc, product_map)]
    return build_inventory_export_workbook(products, movements, template_only=False)

@router.get("/inventory/template.xlsx")
def export_stock_template(user=Depends(require_staff)):
    from app.services.excel_templates import build_inventory_export_workbook
    with db.session() as s:
        products=s.all("SELECT sku,name,stock_quantity,best_price FROM dbo.Products WHERE is_active=1 ORDER BY id")
    return build_inventory_export_workbook(products, [], template_only=True)

async def bounded_file(file,limit):
    data=await file.read(limit+1)
    await file.close()
    if not data or len(data)>limit: raise HTTPException(400,"File trống hoặc vượt giới hạn kích thước.")
    return data

@router.post("/inventory/import-preview")
async def preview_stock(file:UploadFile=File(...),user=Depends(require_staff)):
    from app.services.excel_templates import parse_stock_import_workbook
    data=await bounded_file(file,2*1024*1024)
    with db.session() as s:
        rows=parse_stock_import_workbook(data,s,StockLine)
    return {"data":rows,"message":"Chỉ xem trước; chưa cập nhật tồn kho."}

@router.get("/finance")
def finance(year:Optional[int]=Query(None,ge=2000,le=2100),admin=Depends(require_admin)):
    year=year or (datetime.now(timezone.utc)+timedelta(hours=7)).year
    return {"data":operations.finances(year)}


@router.get("/finance/export.xlsx")
def finance_export(year:Optional[int]=Query(None,ge=2000,le=2100),admin=Depends(require_admin)):
    year=year or (datetime.now(timezone.utc)+timedelta(hours=7)).year
    data=operations.finances(year,all_entries=True)
    return workbook_response([
        ("Doanh thu theo thang", ["thang","doanh_thu","tien_don_da_thu","tien_da_hoan"],
         [[m[k] for k in ("month","revenue","cash_in","cash_out")] for m in data["months"]]),
        ("Giao dich don hang", ["ngay","don_hang","loai_giao_dich","so_tien"],
         [[e[k] for k in ("occurred_at","notes","entry_category","amount")] for e in data["entries"]]),
    ], f"PCMaker_DoanhThu_{year}.xlsx")

@router.post("/product-images")
async def upload_image(file:UploadFile=File(...),admin=Depends(require_admin)):
    data=await bounded_file(file,5*1024*1024)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error",Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as source:
                if source.format not in ("JPEG","PNG","WEBP") or source.width*source.height>25000000: raise ValueError()
                source.load(); img=ImageOps.exif_transpose(source).convert("RGB"); img.thumbnail((1600,1600))
                output=io.BytesIO(); img.save(output,"WEBP",quality=88)
    except (UnidentifiedImageError,OSError,ValueError,Image.DecompressionBombError,Image.DecompressionBombWarning):
        raise HTTPException(400,"Ảnh không hợp lệ. Chọn JPG, PNG hoặc WebP, tối đa 5 MB và 25 megapixel.")
    config.PRODUCT_MEDIA_DIR.mkdir(parents=True,exist_ok=True)
    filename=uuid.uuid4().hex+".webp"
    (config.PRODUCT_MEDIA_DIR/filename).write_bytes(output.getvalue())
    return {"success":True,"url":"/media/products/"+filename}
