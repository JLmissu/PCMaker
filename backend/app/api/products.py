from typing import Optional
import io
from fastapi import APIRouter, Depends, Query, UploadFile, File, Form, HTTPException
from fastapi.responses import StreamingResponse
from app.api.dependencies import require_admin
from app.database.store import store
from app.models.product_model import CreateProductRequest, UpdateProductRequest, UpdateStockRequest
router=APIRouter(prefix="/api/products",tags=["Products"])


@router.get("/admin/import-template.xlsx")
def import_template(admin=Depends(require_admin)):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.worksheet.datavalidation import DataValidation
    from app.services.product_excel import HEADERS
    thin = Side(style="thin", color="CBD5E1")
    accent_bottom = Side(style="medium", color="D5E65A")
    cell_border = Border(left=thin, right=thin, top=thin, bottom=thin)
    head_border = Border(left=thin, right=thin, top=thin, bottom=accent_bottom)

    book=Workbook(); sheet=book.active; sheet.title="San pham"
    sheet.append(HEADERS)
    specs=book.create_sheet("Thong so"); specs.append(["ma_hang","thong_so","gia_tri","kieu_gia_tri"])
    guide=book.create_sheet("Huong dan")
    for row in [
        ["PCMAKER ENTERPRISE — HƯỚNG DẪN NHẬP SẢN PHẨM BẰNG EXCEL","Quy chuẩn dữ liệu"],
        ["Giới hạn tệp","Tối đa 500 sản phẩm / file .xlsx, dung lượng tối đa 5 MB."],
        ["Cột bắt buộc (Sheet San pham)","ma_hang, ten_san_pham, danh_muc, thuong_hieu, gia_ban."],
        ["Tồn kho đầu kỳ (ton_kho)","Để trống = 0. Chỉ nhập tồn đầu kỳ; nhập hàng về sau dùng phiếu nhập kho."],
        ["Xử lý trùng mã (ma_hang)","Mã đã tồn tại sẽ được bỏ qua, kể cả mã ngừng bán; không ghi đè giá hoặc tồn của mã cũ."],
        ["Định dạng giá bán (gia_ban)","Số nguyên VNĐ (ví dụ: 2590000). Tuyệt đối không dùng công thức Excel."],
        ["Đường dẫn (duong_dan_rut_gon)","Để trống hệ thống sẽ tự sinh slug chuẩn từ tên sản phẩm và mã hàng."],
        ["Hình ảnh (anh_1, anh_2)","URL http/https hoặc đường dẫn /media/products/...webp của PCMaker."],
        ["Thông số kỹ thuật","Điền JSON tại cột thong_so_json hoặc tách dòng bên sheet 'Thong so' (không lặp cùng một khóa)."],
        ["Ví dụ thông số đơn","memory_type = DDR4 (kieu_gia_tri: chuoi), bus_speed_mhz = 3200 (kieu_gia_tri: so)."],
        ["Ví dụ thông số danh sách","supported_sockets = LGA1700, AM4 (kieu_gia_tri: danh_sach)."],
        ["Ví dụ chuỗi JSON","{\"memory_type\":\"DDR4\",\"bus_speed_mhz\":3200,\"capacity_gb\":16}"],
        ["Kiểu giá trị hợp lệ","chuoi, so, danh_sach, luan_ly, json."],
        ["Quy trình kiểm duyệt","Hệ thống kiểm tra trước toàn bộ dòng và báo lỗi chi tiết trước khi lưu đồng loạt."],
        ["Chứng từ kế toán kho","Tồn đầu kỳ được tự động lập phiếu điều chỉnh kho để đảm bảo đối soát."],
        ["Mã danh mục hợp lệ","Tên danh mục hiển thị"],
    ]: guide.append(row)
    categories=store.categories()
    for category in categories: guide.append([category["slug"],category["name"]])
    if categories:
        validation=DataValidation(type="list",formula1=f"'Huong dan'!$A$17:$A${16+len(categories)}")
        validation.errorTitle="Danh mục không hợp lệ"; validation.error="Chọn mã danh mục trong danh sách."
        validation.showErrorMessage=True; validation.errorStyle="stop"
        sheet.add_data_validation(validation); validation.add("C2:C501")
    for tab in (sheet,specs,guide):
        tab.sheet_view.showGridLines=True
        tab.freeze_panes="A2"
        for cell in tab[1]:
            cell.font=Font(name="Segoe UI",size=10.5,bold=True,color="FFFFFF")
            cell.fill=PatternFill("solid",fgColor="0F172A")
            cell.alignment=Alignment(horizontal="center",vertical="center")
            cell.border=head_border
        tab.row_dimensions[1].height=30
    for r_idx in range(2, 22):
        sheet.row_dimensions[r_idx].height = 23
        specs.row_dimensions[r_idx].height = 23
        bg = PatternFill("solid", fgColor="F8FAFC" if r_idx % 2 == 0 else "FFFFFF")
        for c_idx in range(1, len(HEADERS) + 1):
            c = sheet.cell(row=r_idx, column=c_idx)
            c.fill = bg
            c.border = cell_border
            c.font = Font(name="Segoe UI", size=10, color="0F172A")
            if c_idx == 1:
                c.number_format = "@"
            elif c_idx in (5, 6):
                c.number_format = "#,##0"
        for c_idx in range(1, 5):
            cs = specs.cell(row=r_idx, column=c_idx)
            cs.fill = bg
            cs.border = cell_border
            cs.font = Font(name="Segoe UI", size=10, color="0F172A")
    for col,width in {"A":30,"B":52,"C":20,"D":20,"E":18,"F":15,"G":36,"H":48,"I":44,"J":44,"K":52}.items():
        sheet.column_dimensions[col].width=width
    sheet.column_dimensions["A"].number_format="@"
    sheet.column_dimensions["E"].number_format='#,##0'
    for col,width in {"A":30,"B":32,"C":50,"D":20}.items(): specs.column_dimensions[col].width=width
    guide.column_dimensions["A"].width=42; guide.column_dimensions["B"].width=82
    for row in guide.iter_rows(min_row=2, max_row=guide.max_row, max_col=2):
        r_num = row[0].row
        guide.row_dimensions[r_num].height=26
        is_cat_header = (r_num == 16)
        for idx, cell in enumerate(row):
            cell.alignment=Alignment(wrap_text=True,vertical="center")
            cell.border=cell_border
            if is_cat_header:
                cell.font=Font(name="Segoe UI",size=10,bold=True,color="D5E65A")
                cell.fill=PatternFill("solid",fgColor="1E293B")
            elif r_num > 16:
                cell.font=Font(name="Consolas" if idx == 0 else "Segoe UI",size=10,bold=(idx == 0),color="0F172A")
                cell.fill=PatternFill("solid",fgColor="F0FDF4" if idx == 0 else "FFFFFF")
            else:
                cell.font=Font(name="Segoe UI",size=10,bold=(idx == 0),color="0F172A")
                cell.fill=PatternFill("solid",fgColor="F8FAFC" if r_num % 2 == 0 else "FFFFFF")
    output=io.BytesIO(); book.save(output); book.close(); output.seek(0)
    return StreamingResponse(output,media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition":'attachment; filename="PCMaker_MauNhapSanPham.xlsx"',"Cache-Control":"no-store"})


async def read_product_excel(file):
    from app.services.product_excel import MAX_BYTES
    try:
        if not (file.filename or "").lower().endswith(".xlsx"):
            raise HTTPException(400,"Chỉ nhận file Excel .xlsx.")
        data=await file.read(MAX_BYTES+1)
        if not data or len(data)>MAX_BYTES:
            raise HTTPException(400,"File Excel trống hoặc vượt 5 MB.")
        return data
    finally:
        await file.close()


@router.post("/admin/import-preview")
async def preview_excel(file:UploadFile=File(...),admin=Depends(require_admin)):
    from app.services.product_excel import preview
    from app.database.connection import db
    data=await read_product_excel(file)
    return {"data":await db.run(preview,data),"message":"Chỉ kiểm tra, chưa thêm sản phẩm."}


@router.post("/admin/import-excel")
async def import_excel(file:UploadFile=File(...),digest:str=Form(...,min_length=64,max_length=64,pattern=r"^[a-f0-9]{64}$"),admin=Depends(require_admin)):
    from app.services.product_excel import commit
    from app.database.connection import db
    data=await read_product_excel(file)
    return {"success":True,"data":await db.run(commit,data,digest,int(admin["user_id"]))}

@router.get("/")
def get_products(category_slug:Optional[str]=None,brand:Optional[str]=None,in_stock_only:bool=True,search:Optional[str]=None,
                 min_price:Optional[int]=Query(None,ge=0,le=99999999999999999),max_price:Optional[int]=Query(None,ge=0,le=99999999999999999),
                 sort_by:Optional[str]=Query(None,description="price_asc, price_desc, name_asc, name_desc"),
                 page:int=Query(1,ge=1,le=2147483647),limit:int=Query(20,ge=1,le=100)):
    return store.products(category_slug,brand,in_stock_only,search,min_price,max_price,sort_by,page,limit)

@router.get("/admin/filters")
def product_filters(admin=Depends(require_admin)):
    from app.database.connection import db
    with db.session() as s:
        brands=[r["brand"] for r in s.all("SELECT DISTINCT brand FROM dbo.Products WHERE is_active=1 ORDER BY brand")]
    return {"data":{"brands":brands,"categories":store.categories(include_inactive=True)}}

@router.get("/{slug}")
def get_product_by_slug(slug:str):
    return {"success":True,"data":store.product(slug)}

@router.post("/admin/create")
def create_product(payload:CreateProductRequest,admin=Depends(require_admin)):
    return {"success":True,"product_id":store.save_product(payload.model_dump()),"message":"Tạo sản phẩm thành công!"}

@router.put("/admin/{product_id}")
def update_product(product_id:str,payload:UpdateProductRequest,admin=Depends(require_admin)):
    store.save_product(payload.model_dump(exclude_none=True),product_id,int(admin["user_id"]))
    return {"success":True,"message":"Cập nhật sản phẩm thành công!"}

@router.delete("/admin/{product_id}")
def delete_product(product_id:str,admin=Depends(require_admin)):
    store.delete_product(product_id)
    return {"success":True,"message":"Đã ngừng kinh doanh sản phẩm; lịch sử đơn hàng được giữ lại."}

@router.put("/admin/{product_id}/stock")
def update_product_stock(product_id:str,payload:UpdateStockRequest,admin=Depends(require_admin)):
    store.save_product(payload.model_dump(),product_id,int(admin["user_id"]))
    return {"success":True,"message":"Đã cập nhật tồn kho!"}
