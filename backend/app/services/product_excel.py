"""Bounded Excel intake: inspect first, then create new products atomically."""
from hashlib import sha256
import io
import json
import math
import re
import zipfile
from xml.etree.ElementTree import ParseError

from fastapi import HTTPException
from openpyxl import load_workbook
from pydantic import ValidationError

from app.database.connection import db
from app.database import embedded
from app.database.store import replace_images, replace_specs, utcnow
from app.database.vietnamese import bo_dau, REVERSE_SPECS, SLUGS
from app.models.product_model import CreateProductRequest, NUMERIC_SPECS, INTEGER_SPECS

MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 500
HEADERS = ["ma_hang", "ten_san_pham", "danh_muc", "thuong_hieu", "gia_ban", "ton_kho",
           "duong_dan_rut_gon", "mo_ta", "anh_1", "anh_2", "thong_so_json"]


def key(value):
    return re.sub(r"[^a-z0-9]+", "_", bo_dau(str("" if value is None else value)).lower()).strip("_")


ALIASES = {
    "sku": ("ma_hang", "ma_san_pham", "sku"),
    "name": ("ten_san_pham", "ten", "name"),
    "category_slug": ("danh_muc", "category_slug"),
    "brand": ("thuong_hieu", "brand"),
    "best_price": ("gia_ban", "gia_ban_vnd", "gia", "best_price"),
    "stock_quantity": ("ton_kho", "so_luong_ton", "stock_quantity"),
    "slug": ("duong_dan_rut_gon", "slug"),
    "description": ("mo_ta", "description"),
    "image_1": ("anh_1", "image_1"), "image_2": ("anh_2", "image_2"),
    "specs": ("thong_so_json", "specs"),
}
REQUIRED = {"sku", "name", "category_slug", "brand", "best_price"}
SPEC_ALIASES = {"sku": ALIASES["sku"], "spec_key": ("thong_so", "khoa_thong_so", "spec_key"),
                "value": ("gia_tri", "value"), "value_type": ("kieu", "kieu_gia_tri", "value_type")}
LIST_SPECS = {"supported_sockets", "supported_form_factors", "supported_cpu_skus", "supported_storage_interfaces"}


def integer(value, label, maximum):
    if isinstance(value, bool) or value is None:
        raise ValueError(f"{label} phải là số nguyên không âm.")
    if isinstance(value, str):
        value = value.strip()
        if re.fullmatch(r"\d{1,3}([., ])\d{3}(?:\1\d{3})*", value):
            value = re.sub(r"[., ]", "", value)
        if not re.fullmatch(r"\d+", value):
            raise ValueError(f"{label} phải là số nguyên, ví dụ 899000 hoặc 899.000.")
        value = int(value)
    if type(value) not in (int, float) or not math.isfinite(value) or int(value) != value or not 0 <= value <= maximum:
        raise ValueError(f"{label} phải là số nguyên từ 0 đến {maximum}.")
    return int(value)


def header(sheet, aliases, required):
    for number, cells in enumerate(sheet.iter_rows(min_row=1, max_row=10, max_col=32), 1):
        found = {}
        for index, cell in enumerate(cells):
            for field, names in aliases.items():
                if key(cell.value) in names:
                    if field in found:
                        raise ValueError(f"Sheet {sheet.title}: cột {cell.value} bị lặp.")
                    found[field] = index
        if required.issubset(found):
            return number, found
    raise ValueError(f"Sheet {sheet.title}: thiếu cột bắt buộc hoặc tiêu đề không nằm trong 10 dòng đầu.")


def cells_dict(cells, columns):
    result = {}
    for field, index in columns.items():
        cell = cells[index]
        if cell.data_type in ("f", "e"):
            raise ValueError(f"Ô {cell.coordinate} chứa công thức hoặc lỗi Excel. Hãy dán giá trị.")
        result[field] = cell.value.strip() if isinstance(cell.value, str) else cell.value
    return result


def issue(errors, sheet, row, sku, message):
    errors.append({"sheet": sheet, "row": row, "sku": str(sku or ""), "message": message})


def spec_value(field, value, kind=None):
    if value is None or value == "":
        raise ValueError(f"Thông số {field} chưa có giá trị.")
    if kind in ("json", "danh_sach", "array") or field in LIST_SPECS or field == "memory_type" and isinstance(value, str) and any(c in value for c in ",;["):
        if not isinstance(value, str):
            raise ValueError(f"{field} cần danh sách chuỗi.")
        return json.loads(value) if value.startswith("[") or kind == "json" else [s.strip() for s in re.split(r"[,;|]", value) if s.strip()]
    if field in INTEGER_SPECS:
        return integer(value, field, 2147483647)
    if field in NUMERIC_SPECS or kind in ("so", "number"):
        try:
            number = float(value)
        except (ValueError, TypeError):
            raise ValueError(f"{field} cần một số.")
        if not math.isfinite(number):
            raise ValueError(f"{field} cần một số hữu hạn.")
        return int(number) if number.is_integer() else number
    if kind in ("boolean", "luan_ly"):
        if key(value) not in ("true", "false", "1", "0", "co", "khong"):
            raise ValueError(f"{field} dùng true hoặc false.")
        return key(value) in ("true", "1", "co")
    return value


def parse(data):
    if not data or len(data) > MAX_BYTES:
        raise HTTPException(400, "File Excel phải nhỏ hơn hoặc bằng 5 MB và không được trống.")
    book = None
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            entries = archive.infolist()
            if len(entries) > 1000 or sum(i.file_size for i in entries) > 30 * 1024 * 1024 or any("vbaproject" in i.filename.lower() or "externallinks/" in i.filename.lower() for i in entries):
                raise ValueError("File quá lớn sau giải nén hoặc chứa macro / liên kết workbook ngoài.")
        book = load_workbook(io.BytesIO(data), read_only=True, data_only=False, keep_links=False)
        sheet = next((s for s in book if key(s.title) in ("san_pham", "mau_nhap", "sanpham")), book.active)
        # Some XLSX exporters omit worksheet dimensions; read the actual bounds.
        if sheet.max_row is None or sheet.max_column is None:
            sheet.calculate_dimension(force=True)
        row_number, columns = header(sheet, ALIASES, REQUIRED)
        if sheet.max_row > row_number + MAX_ROWS or sheet.max_column > 32:
            raise ValueError("Mỗi file tối đa 500 sản phẩm và 32 cột. Xóa các dòng trống đã định dạng ở cuối file nếu có.")
        rows, errors, seen = [], [], set()
        for line, cells in enumerate(sheet.iter_rows(min_row=row_number + 1, max_row=sheet.max_row, max_col=32), row_number+1):
            if all(cells[i].value in (None, "") for i in columns.values()):
                continue
            sku = ""
            row = {"row": line, "sheet": sheet.title, "payload": None}
            rows.append(row)
            try:
                values = cells_dict(cells, columns)
                sku = str(values.get("sku") or "").strip()
                row.update(sku=sku, name=str(values.get("name") or ""))
                if not sku or len(sku) > 100:
                    raise ValueError("Mã hàng cần từ 1 đến 100 ký tự.")
                if bo_dau(sku).casefold() in seen:
                    raise ValueError("Mã hàng bị trùng trong file Excel.")
                seen.add(bo_dau(sku).casefold())
                name = str(values.get("name") or "").strip()
                brand = str(values.get("brand") or "").strip()
                category = str(values.get("category_slug") or "").strip()
                slug = values.get("slug") or re.sub(r"[^a-z0-9]+", "-", bo_dau(name + "-" + sku).lower()).strip("-")[:250].rstrip("-")
                if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", str(slug)):
                    raise ValueError("Đường dẫn chỉ dùng chữ thường không dấu, số và dấu gạch ngang.")
                description = str(values.get("description") or "")
                if len(description) > 10000:
                    raise ValueError("Mô tả tối đa 10.000 ký tự.")
                specs = json.loads(values["specs"]) if values.get("specs") else {}
                if not isinstance(specs, dict) or len(specs) > 100:
                    raise ValueError("Thông số JSON cần là đối tượng, tối đa 100 thuộc tính.")
                images = []
                for field in ("image_1", "image_2"):
                    if values.get(field):
                        url = str(values[field])
                        local = re.fullmatch(r"http://(?:127\.0\.0\.1|localhost):\d+(/media/products/[a-f0-9]{32}\.webp)", url)
                        images.append(local.group(1) if local else url)
                model = CreateProductRequest(name=name, sku=sku, slug=slug, brand=brand, category_slug=category,
                    best_price=integer(values.get("best_price"), "Giá bán", 999999999999999),
                    stock_quantity=integer(values.get("stock_quantity") if values.get("stock_quantity") not in (None, "") else 0, "Tồn kho", 2147483647),
                    specs=specs, images=list(dict.fromkeys(images)), description=description)
                row["payload"] = model.model_dump()
            except ValidationError as exc:
                issue(errors, sheet.title, line, sku, "; ".join(f"{'.'.join(map(str,e['loc']))}: {e['msg']}" for e in exc.errors(include_url=False)))
            except (ValueError, TypeError) as exc:
                issue(errors, sheet.title, line, sku, str(exc))
        if not rows:
            raise ValueError("Sheet sản phẩm chưa có dữ liệu.")
        by_sku = {bo_dau(r.get("sku", "")).casefold(): r for r in rows}
        details = next((s for s in book if key(s.title) in ("thong_so", "thongso")), None)
        if details:
            if details.max_row is None or details.max_column is None:
                details.calculate_dimension(force=True)
            first, spec_columns = header(details, SPEC_ALIASES, {"sku", "spec_key", "value"})
            if details.max_row > first + 10000 or details.max_column > 32:
                raise ValueError("Sheet thông số tối đa 10.000 dòng và 32 cột.")
            for line, cells in enumerate(details.iter_rows(min_row=first+1, max_row=details.max_row, max_col=32),first+1):
                if all(cells[i].value in (None, "") for i in spec_columns.values()):
                    continue
                sku = ""
                try:
                    values = cells_dict(cells, spec_columns)
                    sku = str(values.get("sku") or "").strip()
                    target = by_sku.get(bo_dau(sku).casefold())
                    if not target:
                        raise ValueError("Mã hàng không nằm trong sheet sản phẩm của file này.")
                    if target["payload"] is None:
                        continue
                    field = REVERSE_SPECS.get(bo_dau(str(values.get("spec_key") or "")), bo_dau(str(values.get("spec_key") or "")))
                    if field in target["payload"]["specs"]:
                        raise ValueError(f"Thông số {field} bị lặp ở sheet Thong so hoặc JSON.")
                    target["payload"]["specs"][field] = spec_value(field, values.get("value"), key(values.get("value_type")))
                except (ValueError, TypeError) as exc:
                    issue(errors, details.title, line, sku, str(exc))
        for row in rows:
            if row["payload"]:
                try:
                    row["payload"] = CreateProductRequest(**row["payload"]).model_dump()
                    if len(row["payload"]["specs"] or {}) > 100:
                        raise ValueError("Mỗi sản phẩm tối đa 100 thông số.")
                except (ValidationError, ValueError) as exc:
                    issue(errors, sheet.title, row["row"], row.get("sku"), str(exc))
        return {"rows": rows, "errors": errors, "digest": sha256(data).hexdigest()}
    except (ValueError, TypeError, KeyError, StopIteration, zipfile.BadZipFile, OSError, ParseError, OverflowError) as exc:
        raise HTTPException(400, "Không đọc được Excel: " + str(exc))
    finally:
        if book:
            book.close()


def resolve_rows(session, parsed, lock=False):
    categories = session.all("SELECT id,slug,name FROM dbo.Categories WHERE is_active=1")
    mapping = {}
    for category in categories:
        for alias in (category["slug"], category["name"], SLUGS.get(category["slug"]), {"gpu":"GPU", "motherboard":"Mainboard", "psu":"Nguồn máy tính", "case":"Vỏ máy tính", "cooler":"Tản nhiệt CPU", "ssd":"SSD", "ram":"RAM", "cpu":"CPU"}.get(category["slug"])):
            if alias:
                mapping[key(alias)] = category
    hint = " WITH(UPDLOCK,HOLDLOCK)" if lock else ""
    slugs = set()
    for row in parsed["rows"]:
        p = row["payload"]
        row["status"] = "error" if not p else "new"
        if not p:
            continue
        existing = session.one(f"SELECT id FROM dbo.Products{hint} WHERE sku=?", (p["sku"],))
        if existing:
            row["status"] = "skipped"
            continue
        category = mapping.get(key(p["category_slug"]))
        if not category:
            issue(parsed["errors"], row["sheet"], row["row"], p["sku"], "Danh mục không tồn tại hoặc đã tắt. Dùng mã danh mục trong file mẫu.")
            row["status"] = "error"
            continue
        p["category_slug"] = category["slug"]
        row["category_id"] = category["id"]
        slug_key = bo_dau(p["slug"]).casefold()
        if slug_key in slugs or session.one(f"SELECT id FROM dbo.Products{hint} WHERE product_slug=?", (p["slug"],)):
            issue(parsed["errors"], row["sheet"], row["row"], p["sku"], "Đường dẫn sản phẩm bị trùng. Điền duong_dan_rut_gon khác.")
            row["status"] = "error"
        slugs.add(slug_key)
    invalid_skus = {bo_dau(e["sku"]).casefold() for e in parsed["errors"]}
    for row in parsed["rows"]:
        if bo_dau(row.get("sku", "")).casefold() in invalid_skus:
            row["status"] = "error"


def report(parsed):
    rows = []
    for row in parsed["rows"]:
        p = row["payload"] or {}
        warnings = []
        if row["status"] == "new":
            if not p.get("images"):
                warnings.append("Chưa có ảnh")
            if not p.get("specs"):
                warnings.append("Chưa có thông số để kiểm tra tương thích")
            elif p.get("category_slug") == "gpu" and p["specs"].get("tdp_watt") is None:
                warnings.append("Chưa có công suất tiêu thụ GPU")
        rows.append({"row": row["row"], "sku": row.get("sku", ""), "name": row.get("name", ""),
            "category_slug": p.get("category_slug"), "best_price": p.get("best_price"), "stock_quantity": p.get("stock_quantity"),
            "status": row["status"], "warnings": warnings})
    counts = {status: sum(r["status"] == status for r in rows) for status in ("new", "skipped", "error")}
    return {"digest": parsed["digest"], "total": len(rows), "counts": counts, "can_import": bool(counts["new"] and not parsed["errors"]),
            "rows": rows, "errors": parsed["errors"][:200], "error_count": len(parsed["errors"])}


def preview(data):
    parsed = parse(data)
    with db.session() as session:
        resolve_rows(session, parsed)
    return report(parsed)


def commit(data, digest, actor):
    parsed = parse(data)
    if parsed["digest"] != digest:
        raise HTTPException(409, "File đã thay đổi. Hãy kiểm tra lại trước khi nhập.")
    with db.session() as session:
        result = session.scalar("""DECLARE @result int;
            EXEC @result=sys.sp_getapplock @Resource=N'PCMaker.ProductExcelImport', @LockMode='Exclusive', @LockOwner='Transaction', @LockTimeout=5000;
            SELECT @result AS result""")
        if result < 0:
            raise HTTPException(409, "Một lần nhập Excel khác đang chạy. Hãy thử lại sau.")
        resolve_rows(session, parsed, lock=True)
        if parsed["errors"]:
            raise HTTPException(409, "File có lỗi hoặc dữ liệu đã thay đổi. Hãy kiểm tra lại file; chưa thêm sản phẩm nào.")
        created, movements = [], []
        for row in parsed["rows"]:
            if row["status"] != "new":
                continue
            payload = dict(row["payload"])
            specs, images = payload.pop("specs"), payload.pop("images")
            payload.pop("category_slug")
            payload["product_slug"] = payload.pop("slug")
            payload["category_id"] = row["category_id"]
            pid = session.insert("Products", payload)
            replace_specs(session, pid, specs)
            replace_images(session, pid, images)
            embedded.write(session, pid, "price_history_json", [{"price": payload["best_price"], "recorded_at": utcnow(), "source": "Quan tri Excel", "origin": "admin", "is_simulated": False}], append=True)
            if payload["stock_quantity"]:
                movements.append({"product_id": pid, "quantity": payload["stock_quantity"], "stock_before": 0, "stock_after": payload["stock_quantity"]})
            created.append(str(pid))
        if movements:
            from app.database.operations import stock_document
            stock_document(session, "adjustment", movements, actor, notes="Khoi tao ton kho san pham moi bang Excel. Chua ghi nhan gia von hoac thanh toan.")
    return {"created": len(created), "skipped": sum(r["status"] == "skipped" for r in parsed["rows"]), "product_ids": created}
