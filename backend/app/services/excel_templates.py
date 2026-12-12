"""Modern, enterprise-styled Excel workbooks for PCMaker Inventory, Finance & Product intake."""
from datetime import datetime, timedelta, timezone
import io
import re
import zipfile

from fastapi import HTTPException
from fastapi.responses import StreamingResponse
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from app.database.vietnamese import bo_dau

# Modern PCMaker Enterprise Palette
COLOR_BANNER_BG = "111827"      # Deep Charcoal Slate
COLOR_BANNER_ACCENT = "D5E65A"  # PCMaker Lime Gold
COLOR_SUBHEADER_BG = "1E293B"   # Rich Dark Slate
COLOR_TABLE_HEAD_BG = "0F172A"  # Midnight Slate
COLOR_ZEBRA_EVEN = "F8FAFC"     # Crisp Ice White
COLOR_ZEBRA_ODD = "FFFFFF"      # Pure White
COLOR_INPUT_BG = "F0FDF4"       # Soft Mint Input Hint
COLOR_BORDER = "CBD5E1"         # Subtle Slate Border
COLOR_BORDER_STRONG = "64748B"  # Medium Slate Border
COLOR_LOW_STOCK_BG = "FEF3C7"   # Amber Soft Fill
COLOR_LOW_STOCK_FG = "B45309"   # Amber Dark Text
COLOR_OUT_STOCK_BG = "FEE2E2"   # Rose Soft Fill
COLOR_OUT_STOCK_FG = "B91C1C"   # Rose Dark Text
COLOR_OK_STOCK_BG = "DCFCE7"    # Emerald Soft Fill
COLOR_OK_STOCK_FG = "15803D"    # Emerald Dark Text

THIN_SIDE = Side(style="thin", color=COLOR_BORDER)
MEDIUM_BOTTOM = Side(style="medium", color=COLOR_BANNER_ACCENT)
CELL_BORDER = Border(left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=THIN_SIDE)
HEADER_BORDER = Border(left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=MEDIUM_BOTTOM)

MOVEMENT_LABELS = {
    "receipt": "Nhập kho",
    "issue": "Xuất kho nội bộ",
    "sale": "Xuất bán đơn hàng",
    "restock": "Hoàn kho đơn hàng",
    "adjustment": "Điều chỉnh tồn đầu kỳ",
}


def vn_now_str():
    vn_time = datetime.now(timezone.utc) + timedelta(hours=7)
    return vn_time.strftime("%d/%m/%Y %H:%M")


def safe_excel_value(val):
    if hasattr(val, "tzinfo") and val.tzinfo is not None:
        return (val + timedelta(hours=7)).replace(tzinfo=None)
    if isinstance(val, datetime):
        return val + timedelta(hours=7)
    return val


def add_banner(sheet, title, subtitle, max_col, meta_cards=None):
    """Render a modern dark enterprise banner + optional KPI summary strip at the top of a sheet."""
    sheet.sheet_view.showGridLines = True

    # Row 1: Main Brand Banner
    sheet.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
    c1 = sheet.cell(row=1, column=1, value=f"PCMAKER ENTERPRISE  ·  {title.upper()}")
    c1.font = Font(name="Segoe UI", size=14, bold=True, color=COLOR_BANNER_ACCENT)
    c1.fill = PatternFill("solid", fgColor=COLOR_BANNER_BG)
    c1.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    sheet.row_dimensions[1].height = 34

    # Row 2: Subtitle & Timestamp
    sheet.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max_col)
    c2 = sheet.cell(row=2, column=1, value=f"{subtitle}   |   Xuất lúc: {vn_now_str()} (GMT+7)")
    c2.font = Font(name="Segoe UI", size=10, italic=True, color="E2E8F0")
    c2.fill = PatternFill("solid", fgColor=COLOR_SUBHEADER_BG)
    c2.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    sheet.row_dimensions[2].height = 22

    # Ensure merged banner cells have consistent background fill
    for r in (1, 2):
        fill = PatternFill("solid", fgColor=COLOR_BANNER_BG if r == 1 else COLOR_SUBHEADER_BG)
        for col in range(1, max_col + 1):
            sheet.cell(row=r, column=col).fill = fill

    current_row = 3
    if meta_cards:
        sheet.row_dimensions[current_row].height = 8
        current_row += 1
        # Render KPI cards across columns
        sheet.row_dimensions[current_row].height = 20
        sheet.row_dimensions[current_row + 1].height = 26
        for idx, (label, value, num_fmt) in enumerate(meta_cards, 1):
            if idx > max_col:
                break
            lbl_cell = sheet.cell(row=current_row, column=idx, value=label)
            lbl_cell.font = Font(name="Segoe UI", size=9, bold=True, color="475569")
            lbl_cell.fill = PatternFill("solid", fgColor="F1F5F9")
            lbl_cell.alignment = Alignment(horizontal="center", vertical="center")
            lbl_cell.border = Border(top=THIN_SIDE, left=THIN_SIDE, right=THIN_SIDE)

            val_cell = sheet.cell(row=current_row + 1, column=idx, value=value)
            val_cell.font = Font(name="Segoe UI", size=12, bold=True, color="0F172A")
            val_cell.fill = PatternFill("solid", fgColor="F8FAFC")
            val_cell.alignment = Alignment(horizontal="center", vertical="center")
            val_cell.border = Border(bottom=THIN_SIDE, left=THIN_SIDE, right=THIN_SIDE)
            if num_fmt:
                val_cell.number_format = num_fmt
        current_row += 2

    sheet.row_dimensions[current_row].height = 10
    return current_row + 1


def style_table_headers(sheet, header_row, headers, subheaders=None):
    """Render primary table headers (and optional human-friendly Vietnamese labels row)."""
    if subheaders:
        sheet.row_dimensions[header_row].height = 26
        for col_idx, text in enumerate(subheaders, 1):
            cell = sheet.cell(row=header_row, column=col_idx, value=text)
            cell.font = Font(name="Segoe UI", size=10.5, bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor=COLOR_TABLE_HEAD_BG)
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            cell.border = Border(left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE)
        header_row += 1

    sheet.row_dimensions[header_row].height = 24 if subheaders else 30
    for col_idx, code_name in enumerate(headers, 1):
        cell = sheet.cell(row=header_row, column=col_idx, value=code_name)
        cell.font = Font(
            name="Consolas" if subheaders else "Segoe UI",
            size=9.5 if subheaders else 10.5,
            bold=True,
            color=COLOR_BANNER_ACCENT if subheaders else "FFFFFF",
        )
        cell.fill = PatternFill("solid", fgColor=COLOR_SUBHEADER_BG if subheaders else COLOR_TABLE_HEAD_BG)
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = HEADER_BORDER
    return header_row


def build_inventory_export_workbook(products, movements, template_only=False):
    """Build a modern, styled Excel workbook for Inventory Export or Import Template."""
    book = Workbook()
    book.remove(book.active)

    # -------------------------------------------------------------------------
    # SHEET 1: BIỂU MẪU NHẬP / XUẤT KHO ("Mau nhap")
    # Placed first when template_only=True, or third when exporting full report
    # -------------------------------------------------------------------------
    def create_mau_nhap_sheet():
        sheet = book.create_sheet("Mau nhap")
        max_col = 5
        start_row = add_banner(
            sheet,
            "Biểu mẫu Nhập / Xuất Kho Hàng Loạt",
            "Điền danh sách linh kiện cần nhập/xuất vào bảng dưới đây rồi tải lên mục Lập phiếu kho",
            max_col,
        )

        # Instruction callout box
        guide_lines = [
            "HƯỚNG DẪN NHANH: (1) Chọn hoặc dán Mã hàng (ma_hang) ở Cột A (có thể bấm mũi tên sổ xuống hoặc tra cứu ở sheet 'Ton kho').",
            "(2) Điền Số lượng (so_luong > 0) ở Cột B và Đơn giá nhập VNĐ (gia_nhap >= 0) ở Cột C. Cột D & E chỉ để ghi chú tham khảo.",
            "(3) Tối đa 250 dòng / lần lập phiếu. Không sử dụng công thức Excel (=SUM, =VLOOKUP...) trong 3 cột A, B, C.",
        ]
        for g_line in guide_lines:
            sheet.merge_cells(start_row=start_row, start_column=1, end_row=start_row, end_column=max_col)
            g_cell = sheet.cell(row=start_row, column=1, value=g_line)
            g_cell.font = Font(name="Segoe UI", size=9.5, color="1E293B")
            g_cell.fill = PatternFill("solid", fgColor="F1F5F9")
            g_cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
            for c in range(1, max_col + 1):
                sheet.cell(row=start_row, column=c).fill = PatternFill("solid", fgColor="F1F5F9")
                sheet.cell(row=start_row, column=c).border = CELL_BORDER
            sheet.row_dimensions[start_row].height = 21
            start_row += 1

        sheet.row_dimensions[start_row].height = 8
        start_row += 1

        subheaders = [
            "Mã hàng hóa (SKU) *",
            "Số lượng nhập/xuất *",
            "Đơn giá nhập (VNĐ) *",
            "Tên linh kiện (Tham khảo)",
            "Ghi chú dòng (Tùy chọn)",
        ]
        headers = ["ma_hang", "so_luong", "gia_nhap", "ten_linh_kien_tham_khao", "ghi_chu_dong"]
        code_row = style_table_headers(sheet, start_row, headers, subheaders=subheaders)
        first_data_row = code_row + 1
        sheet.freeze_panes = f"A{first_data_row}"

        # Pre-fill 2 sample rows when downloading template_only so user sees concrete examples
        sample_rows = []
        if template_only and products:
            for p in products[:2]:
                sample_rows.append([
                    p["sku"],
                    5,
                    int(round(float(p["best_price"] or 0) * 0.85, -3)),
                    p["name"],
                    "Dòng mẫu — có thể sửa hoặc xóa trước khi tải lên",
                ])

        total_template_rows = 35
        for idx in range(total_template_rows):
            r_num = first_data_row + idx
            sheet.row_dimensions[r_num].height = 24
            sample = sample_rows[idx] if idx < len(sample_rows) else ["", None, None, "", ""]
            is_even = idx % 2 == 1
            for col_idx, val in enumerate(sample, 1):
                cell = sheet.cell(row=r_num, column=col_idx, value=val)
                cell.border = CELL_BORDER
                cell.font = Font(
                    name="Consolas" if col_idx == 1 else "Segoe UI",
                    size=10,
                    bold=(col_idx == 1),
                    italic=(col_idx >= 4),
                    color="0F172A" if col_idx <= 3 else "64748B",
                )
                if col_idx <= 3:
                    cell.fill = PatternFill("solid", fgColor=COLOR_INPUT_BG if not is_even else "DCFCE7")
                else:
                    cell.fill = PatternFill("solid", fgColor=COLOR_ZEBRA_EVEN if is_even else COLOR_ZEBRA_ODD)

                if col_idx == 1:
                    cell.number_format = "@"
                    cell.alignment = Alignment(horizontal="left", vertical="center")
                elif col_idx == 2:
                    cell.number_format = "#,##0"
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                elif col_idx == 3:
                    cell.number_format = '#,##0 "₫"'
                    cell.alignment = Alignment(horizontal="right", vertical="center")
                else:
                    cell.alignment = Alignment(horizontal="left", vertical="center")

        # Add SKU dropdown validation if Ton kho sheet has products (data starts on row 9 after banner + 2-row header)
        if products:
            ton_kho_first_row = 9
            max_prod_row = ton_kho_first_row + len(products) - 1
            dv = DataValidation(
                type="list",
                formula1=f"'Ton kho'!$A${ton_kho_first_row}:$A${max_prod_row}",
                allow_blank=True,
            )
            dv.promptTitle = "Chọn Mã hàng (SKU)"
            dv.prompt = "Chọn mã hàng từ kho hoặc dán trực tiếp mã SKU hợp lệ."
            sheet.add_data_validation(dv)
            dv.add(f"A{first_data_row}:A{first_data_row + 249}")

        for col_letter, width in {"A": 32, "B": 22, "C": 24, "D": 48, "E": 34}.items():
            sheet.column_dimensions[col_letter].width = width

    # -------------------------------------------------------------------------
    # SHEET 2: BÁO CÁO TỒN KHO HIỆN TẠI ("Ton kho")
    # -------------------------------------------------------------------------
    def create_ton_kho_sheet():
        sheet = book.create_sheet("Ton kho")
        total_skus = len(products)
        total_units = sum(int(p.get("stock_quantity") or 0) for p in products)
        total_value = sum(int(p.get("stock_quantity") or 0) * int(p.get("best_price") or 0) for p in products)
        low_stock_count = sum(1 for p in products if int(p.get("stock_quantity") or 0) < 5)

        start_row = add_banner(
            sheet,
            "Báo Cáo Tồn Kho Linh Kiện Hiện Tại",
            "Tổng hợp số lượng tồn kho thực tế và định giá theo giá niêm yết",
            6,
            meta_cards=[
                ("TỔNG MÃ LINH KIỆN", total_skus, "#,##0"),
                ("TỔNG ĐƠN VỊ TỒN KHO", total_units, "#,##0"),
                ("TỔNG GIÁ TRỊ NIÊM YẾT", total_value, '#,##0 "₫"'),
                ("CẢNH BÁO SẮP HẾT (< 5)", low_stock_count, "#,##0"),
            ],
        )

        subheaders = [
            "Mã hàng hóa (SKU)",
            "Tên linh kiện máy tính",
            "Số lượng tồn",
            "Giá bán niêm yết",
            "Giá trị tồn kho",
            "Trạng thái tồn",
        ]
        headers = ["ma_hang", "ten_san_pham", "ton_kho", "gia_ban", "gia_tri_ton", "trang_thai_ton"]
        code_row = style_table_headers(sheet, start_row, headers, subheaders=subheaders)
        first_data_row = code_row + 1
        sheet.freeze_panes = f"A{first_data_row}"

        for idx, p in enumerate(products):
            r_num = first_data_row + idx
            sheet.row_dimensions[r_num].height = 23
            qty = int(p.get("stock_quantity") or 0)
            price = int(p.get("best_price") or 0)
            stock_val = qty * price
            if qty <= 0:
                status_label = "Hết hàng (0)"
            elif qty < 5:
                status_label = f"Sắp hết ({qty})"
            else:
                status_label = "Sẵn hàng"

            row_vals = [str(p["sku"]), str(p["name"]), qty, price, stock_val, status_label]
            bg_color = COLOR_ZEBRA_EVEN if idx % 2 == 1 else COLOR_ZEBRA_ODD

            for col_idx, val in enumerate(row_vals, 1):
                cell = sheet.cell(row=r_num, column=col_idx, value=val)
                if isinstance(val, str):
                    cell.data_type = "s"
                cell.border = CELL_BORDER
                cell.fill = PatternFill("solid", fgColor=bg_color)
                cell.font = Font(
                    name="Consolas" if col_idx == 1 else "Segoe UI",
                    size=10,
                    bold=(col_idx in (1, 3, 6)),
                    color="0F172A",
                )
                if col_idx == 1:
                    cell.alignment = Alignment(horizontal="left", vertical="center")
                elif col_idx == 2:
                    cell.alignment = Alignment(horizontal="left", vertical="center")
                elif col_idx == 3:
                    cell.number_format = "#,##0"
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                elif col_idx in (4, 5):
                    cell.number_format = '#,##0 "₫"'
                    cell.alignment = Alignment(horizontal="right", vertical="center")
                elif col_idx == 6:
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                    if qty <= 0:
                        cell.fill = PatternFill("solid", fgColor=COLOR_OUT_STOCK_BG)
                        cell.font = Font(name="Segoe UI", size=9.5, bold=True, color=COLOR_OUT_STOCK_FG)
                    elif qty < 5:
                        cell.fill = PatternFill("solid", fgColor=COLOR_LOW_STOCK_BG)
                        cell.font = Font(name="Segoe UI", size=9.5, bold=True, color=COLOR_LOW_STOCK_FG)
                    else:
                        cell.fill = PatternFill("solid", fgColor=COLOR_OK_STOCK_BG)
                        cell.font = Font(name="Segoe UI", size=9.5, bold=True, color=COLOR_OK_STOCK_FG)

        if products:
            sheet.auto_filter.ref = f"A{code_row}:F{first_data_row + len(products) - 1}"

        for col_letter, width in {"A": 32, "B": 56, "C": 16, "D": 20, "E": 22, "F": 18}.items():
            sheet.column_dimensions[col_letter].width = width

    # -------------------------------------------------------------------------
    # SHEET 3: NHẬT KÝ BIẾN ĐỘNG KHO ("Nhap xuat kho")
    # -------------------------------------------------------------------------
    def create_nhap_xuat_sheet():
        sheet = book.create_sheet("Nhap xuat kho")
        total_moves = len(movements)
        receipt_count = sum(1 for m in movements if m[1] == "receipt")
        sale_count = sum(1 for m in movements if m[1] == "sale")
        other_count = total_moves - receipt_count - sale_count

        start_row = add_banner(
            sheet,
            "Nhật Ký Chứng Từ Nhập & Xuất Kho",
            "Lịch sử chi tiết từng biến động tồn kho theo số phiếu và thời gian thực",
            10,
            meta_cards=[
                ("TỔNG DÒNG BIẾN ĐỘNG", total_moves, "#,##0"),
                ("DÒNG NHẬP KHO", receipt_count, "#,##0"),
                ("DÒNG XUẤT BÁN ĐƠN", sale_count, "#,##0"),
                ("ĐIỀU CHỈNH / HOÀN KHO", other_count, "#,##0"),
            ],
        )

        subheaders = [
            "Số phiếu kho",
            "Loại chứng từ",
            "Thời gian ghi nhận",
            "Ghi chú / Nội dung",
            "Mã hàng (SKU)",
            "Tên linh kiện",
            "Số lượng",
            "Đơn giá nhập",
            "Tồn trước",
            "Tồn sau",
        ]
        headers = [
            "so_phieu",
            "loai",
            "ngay",
            "ghi_chu",
            "ma_hang",
            "ten",
            "so_luong",
            "gia_nhap",
            "ton_truoc",
            "ton_sau",
        ]
        code_row = style_table_headers(sheet, start_row, headers, subheaders=subheaders)
        first_data_row = code_row + 1
        sheet.freeze_panes = f"A{first_data_row}"

        for idx, m in enumerate(movements):
            r_num = first_data_row + idx
            sheet.row_dimensions[r_num].height = 23
            doc_code, m_type, created_at, notes, sku, name, qty, unit_cost, before, after = m
            type_label = MOVEMENT_LABELS.get(str(m_type), str(m_type))
            row_vals = [
                str(doc_code or ""),
                type_label,
                safe_excel_value(created_at),
                str(notes or ""),
                str(sku or ""),
                str(name or ""),
                int(qty or 0),
                float(unit_cost or 0),
                int(before or 0),
                int(after or 0),
            ]
            bg_color = COLOR_ZEBRA_EVEN if idx % 2 == 1 else COLOR_ZEBRA_ODD
            for col_idx, val in enumerate(row_vals, 1):
                cell = sheet.cell(row=r_num, column=col_idx, value=val)
                if isinstance(val, str):
                    cell.data_type = "s"
                cell.border = CELL_BORDER
                cell.fill = PatternFill("solid", fgColor=bg_color)
                cell.font = Font(
                    name="Consolas" if col_idx in (1, 5) else "Segoe UI",
                    size=10,
                    bold=(col_idx in (1, 2, 7, 10)),
                    color="0F172A",
                )
                if col_idx in (1, 2):
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                elif col_idx == 3:
                    cell.number_format = "dd/mm/yyyy hh:mm"
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                elif col_idx in (4, 5, 6):
                    cell.alignment = Alignment(horizontal="left", vertical="center")
                elif col_idx in (7, 9, 10):
                    cell.number_format = "#,##0"
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                elif col_idx == 8:
                    cell.number_format = '#,##0 "₫"'
                    cell.alignment = Alignment(horizontal="right", vertical="center")

        if movements:
            sheet.auto_filter.ref = f"A{code_row}:J{first_data_row + len(movements) - 1}"

        widths = {
            "A": 22,
            "B": 22,
            "C": 20,
            "D": 42,
            "E": 30,
            "F": 48,
            "G": 14,
            "H": 20,
            "I": 14,
            "J": 14,
        }
        for col_letter, width in widths.items():
            sheet.column_dimensions[col_letter].width = width

    if template_only:
        create_mau_nhap_sheet()
        create_ton_kho_sheet()
    else:
        create_ton_kho_sheet()
        create_nhap_xuat_sheet()
        create_mau_nhap_sheet()

    output = io.BytesIO()
    book.save(output)
    book.close()
    output.seek(0)
    filename = "PCMaker_MauNhapKho.xlsx" if template_only else "PCMaker_Kho.xlsx"
    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )


STOCK_HEADER_ALIASES = {
    "sku": ("ma_hang", "ma_hang_hoa_sku", "ma_hang_sku", "sku", "ma_san_pham", "ma_linh_kien"),
    "quantity": ("so_luong", "so_luong_nhap_xuat", "so_luong_nhap", "so_luong_xuat", "quantity", "sl"),
    "unit_cost": ("gia_nhap", "don_gia_nhap_vnd", "don_gia_nhap", "gia_von", "unit_cost", "don_gia"),
}


def _norm_header(value):
    return re.sub(r"[^a-z0-9]+", "_", bo_dau(str("" if value is None else value)).lower()).strip("_")


def parse_stock_import_workbook(data, session, stock_line_cls):
    """Parse stock intake Excel workbook supporting both modern banner templates and legacy 3-column sheets."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if sum(i.file_size for i in archive.infolist()) > 20 * 1024 * 1024:
                raise ValueError("File quá lớn sau khi giải nén.")
        book = load_workbook(io.BytesIO(data), read_only=True, data_only=False)
        try:
            sheet = None
            for name in book.sheetnames:
                if _norm_header(name) in ("mau_nhap", "maunhap", "nhap_kho", "phieu_kho"):
                    sheet = book[name]
                    break
            if sheet is None:
                sheet = book.active

            if sheet.max_row is None or sheet.max_column is None:
                sheet.calculate_dimension(force=True)

            # Find header row within the first 20 rows
            header_row_idx = None
            col_map = {}
            for r_idx, cells in enumerate(sheet.iter_rows(min_row=1, max_row=20, max_col=16), 1):
                candidate = {}
                for c_idx, cell in enumerate(cells):
                    norm = _norm_header(cell.value)
                    if not norm:
                        continue
                    for field, aliases in STOCK_HEADER_ALIASES.items():
                        if norm in aliases and field not in candidate:
                            candidate[field] = c_idx
                if {"sku", "quantity", "unit_cost"}.issubset(candidate):
                    header_row_idx = r_idx
                    col_map = candidate
                    # Check if the immediate next row is the technical code header row ("ma_hang", "so_luong", "gia_nhap")
                    break

            if header_row_idx is None:
                raise ValueError("Không tìm thấy dòng tiêu đề cột (ma_hang, so_luong, gia_nhap).")

            rows = []
            seen_products = set()
            for r_idx, cells in enumerate(sheet.iter_rows(min_row=header_row_idx + 1, max_row=sheet.max_row, max_col=16), header_row_idx + 1):
                sku_cell = cells[col_map["sku"]] if col_map["sku"] < len(cells) else None
                qty_cell = cells[col_map["quantity"]] if col_map["quantity"] < len(cells) else None
                cost_cell = cells[col_map["unit_cost"]] if col_map["unit_cost"] < len(cells) else None

                raw_sku = sku_cell.value if sku_cell else None
                raw_qty = qty_cell.value if qty_cell else None
                raw_cost = cost_cell.value if cost_cell else None

                if all(v is None or str(v).strip() == "" for v in (raw_sku, raw_qty, raw_cost)):
                    continue

                # Skip technical sub-header row if present right below Vietnamese header row
                if _norm_header(raw_sku) in STOCK_HEADER_ALIASES["sku"] and _norm_header(raw_qty) in STOCK_HEADER_ALIASES["quantity"]:
                    continue

                if len(rows) >= 250:
                    raise HTTPException(400, "Mỗi phiếu kho tối đa 250 dòng linh kiện.")

                if any(c is not None and c.data_type in ("f", "e") for c in (sku_cell, qty_cell, cost_cell)):
                    raise HTTPException(400, f"Dòng {r_idx}: Không được dùng công thức Excel. Hãy nhập số trực tiếp.")

                sku = str(raw_sku or "").strip()
                if not sku:
                    raise HTTPException(400, f"Dòng {r_idx}: Thiếu mã hàng (ma_hang).")

                # Clean formatted numbers if entered as strings (e.g. "1.500.000")
                if isinstance(raw_qty, str):
                    cleaned_qty = re.sub(r"[.,\s]", "", raw_qty.strip())
                    if cleaned_qty.isdigit():
                        raw_qty = int(cleaned_qty)
                if isinstance(raw_cost, str):
                    cleaned_cost = re.sub(r"[₫VNDvnd\s]", "", raw_cost.strip())
                    if re.fullmatch(r"\d{1,3}([.,])\d{3}(?:\1\d{3})*", cleaned_cost):
                        cleaned_cost = re.sub(r"[.,]", "", cleaned_cost)
                    raw_cost = cleaned_cost

                product = session.one("SELECT id,name,stock_quantity FROM dbo.Products WHERE sku=?", (sku,))
                if not product:
                    raise HTTPException(400, f"Mã hàng '{sku}' không tồn tại ở dòng {r_idx}.")

                pid = str(product["id"])
                if pid in seen_products:
                    raise HTTPException(400, f"Dòng {r_idx}: Mã hàng '{sku}' bị trùng lặp trong cùng một phiếu.")
                seen_products.add(pid)

                line = stock_line_cls(
                    product_id=pid,
                    quantity=raw_qty,
                    unit_cost=raw_cost if raw_cost not in (None, "") else 0,
                )
                rows.append({
                    **line.model_dump(mode="json"),
                    "name": product["name"],
                    "sku": sku,
                    "stock_quantity": product["stock_quantity"],
                })

            if not rows:
                raise ValueError("Chưa có dòng dữ liệu nào trong sheet Mau nhap.")
            return rows
        finally:
            book.close()
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            400,
            "File Excel không hợp lệ. Dùng sheet 'Mau nhap' với cột ma_hang, so_luong, gia_nhap; tối đa 250 dòng, không có công thức.",
        )

