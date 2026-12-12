"""Voucher catalog, eligibility rules, and order discount calculation for PCMaker."""
import re
from fastapi import HTTPException

VOUCHERS = (
    {
        "code": "PCMAKER100K",
        "title": "Giảm 100.000₫ đơn từ 2 triệu",
        "description": "Áp dụng cho mọi đơn hàng linh kiện hoặc PC từ 2.000.000₫.",
        "discount_type": "fixed",
        "discount_value": 100_000,
        "min_order_amount": 2_000_000,
        "max_discount": 100_000,
        "requires_pc_bundle": False,
    },
    {
        "code": "PCMAKER300K",
        "title": "Giảm 300.000₫ đơn từ 10 triệu",
        "description": "Ưu đãi nâng cấp linh kiện cho đơn hàng từ 10.000.000₫.",
        "discount_type": "fixed",
        "discount_value": 300_000,
        "min_order_amount": 10_000_000,
        "max_discount": 300_000,
        "requires_pc_bundle": False,
    },
    {
        "code": "PCMAKER500K",
        "title": "Giảm 500.000₫ đơn từ 20 triệu",
        "description": "Áp dụng cho đơn hàng linh kiện cao cấp hoặc bộ PC từ 20.000.000₫.",
        "discount_type": "fixed",
        "discount_value": 500_000,
        "min_order_amount": 20_000_000,
        "max_discount": 500_000,
        "requires_pc_bundle": False,
    },
    {
        "code": "BUILDPC5",
        "title": "Ưu đãi trọn bộ PC: Giảm 5% (tối đa 1 triệu)",
        "description": "Chiết khấu khi đặt PC Build sẵn hoặc cấu hình từ 5 linh kiện trở lên (tối thiểu 12.000.000₫).",
        "discount_type": "percent",
        "discount_value": 5,
        "min_order_amount": 12_000_000,
        "max_discount": 1_000_000,
        "requires_pc_bundle": True,
    },
)

VOUCHER_BY_CODE = {v["code"]: v for v in VOUCHERS}
NOTE_PATTERN = re.compile(r"VOUCHER:([A-Z0-9_-]+)\|DISCOUNT:([0-9]+)\|RAW:([0-9]+)")


def is_pc_bundle(items, has_prebuilt_group=False):
    if has_prebuilt_group:
        return True
    total_units = sum(int(item.get("quantity", 1)) for item in (items or []))
    distinct_lines = len(items or [])
    return distinct_lines >= 5 or total_units >= 5


def evaluate_voucher(code, raw_subtotal, items=(), has_prebuilt_group=False, raise_on_invalid=True):
    if not code or not str(code).strip():
        return {"voucher_code": None, "discount_amount": 0, "final_subtotal": int(raw_subtotal), "voucher": None}
    normalized = str(code).strip().upper()
    voucher = VOUCHER_BY_CODE.get(normalized)
    if not voucher:
        if raise_on_invalid:
            raise HTTPException(400, f"Mã voucher '{normalized}' không tồn tại hoặc đã ngừng áp dụng.")
        return {"voucher_code": None, "discount_amount": 0, "final_subtotal": int(raw_subtotal), "voucher": None, "reason": "Mã không tồn tại."}

    raw = int(raw_subtotal)
    if raw < voucher["min_order_amount"]:
        reason = f"Mã {normalized} yêu cầu đơn hàng tối thiểu {voucher['min_order_amount']:,}₫.".replace(",", ".")
        if raise_on_invalid:
            raise HTTPException(400, reason)
        return {"voucher_code": None, "discount_amount": 0, "final_subtotal": raw, "voucher": voucher, "reason": reason}

    if voucher["requires_pc_bundle"] and not is_pc_bundle(items, has_prebuilt_group):
        reason = f"Mã {normalized} chỉ áp dụng cho bộ PC Build sẵn hoặc cấu hình từ 5 linh kiện trở lên."
        if raise_on_invalid:
            raise HTTPException(400, reason)
        return {"voucher_code": None, "discount_amount": 0, "final_subtotal": raw, "voucher": voucher, "reason": reason}

    if voucher["discount_type"] == "percent":
        discount = (raw * voucher["discount_value"]) // 100
        if voucher.get("max_discount"):
            discount = min(discount, voucher["max_discount"])
    else:
        discount = voucher["discount_value"]

    discount = max(0, min(int(discount), max(0, raw - 1000)))
    return {
        "voucher_code": normalized,
        "discount_amount": discount,
        "final_subtotal": raw - discount,
        "voucher": voucher,
        "reason": None,
    }


def list_available_vouchers(raw_subtotal=0, items=(), has_prebuilt_group=False):
    result = []
    for voucher in VOUCHERS:
        check = evaluate_voucher(
            voucher["code"],
            raw_subtotal=raw_subtotal,
            items=items,
            has_prebuilt_group=has_prebuilt_group,
            raise_on_invalid=False,
        )
        result.append({
            **voucher,
            "eligible": check["voucher_code"] is not None and check["discount_amount"] > 0,
            "estimated_discount": check["discount_amount"],
            "ineligible_reason": check.get("reason"),
        })
    return result


def encode_sale_note(voucher_code, discount_amount, raw_subtotal):
    if not voucher_code or discount_amount <= 0:
        return None
    return f"VOUCHER:{voucher_code}|DISCOUNT:{int(discount_amount)}|RAW:{int(raw_subtotal)}"


def decode_sale_note(notes):
    if not notes:
        return None
    match = NOTE_PATTERN.search(str(notes))
    if not match:
        return None
    return {
        "voucher_code": match.group(1),
        "discount_amount": int(match.group(2)),
        "raw_subtotal": int(match.group(3)),
    }

