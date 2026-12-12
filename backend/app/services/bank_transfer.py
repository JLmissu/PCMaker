"""Official VietQR QuickLink SVG; never treats a QR display as money received."""
import re
from decimal import Decimal
from urllib.parse import urlencode
from fastapi import HTTPException
from app import config
from app.database.vietnamese import bo_dau

def merchant_details():
    bank_bin=config.PAYMENT_BANK_BIN.strip()
    number=config.PAYMENT_ACCOUNT_NUMBER.strip()
    name=bo_dau(config.PAYMENT_ACCOUNT_NAME.strip()).upper()
    bank_name=config.PAYMENT_BANK_NAME.strip()
    if not re.fullmatch(r"[0-9]{6}",bank_bin) or not re.fullmatch(r"[0-9]{6,19}",number) or not re.fullmatch(r"[A-Z0-9 ]{5,50}",name):
        raise HTTPException(503,"PCMaker chưa cấu hình tài khoản ngân hàng nhận tiền. Vui lòng chọn tiền mặt hoặc liên hệ cửa hàng.")
    return {"bank_bin":bank_bin,"bank_name":bank_name or bank_bin,"account_number":number,"account_name":name}

def payment_options():
    try:merchant_details(); enabled=True
    except HTTPException:enabled=False
    return [
        {"code":"COD","label":"Tiền mặt khi nhận hàng","enabled":True,"description":"Thanh toán cho người giao hàng khi nhận linh kiện."},
        {"code":"BANK_TRANSFER","label":"Chuyển khoản qua QR của PCMaker","enabled":enabled,"description":"Quét VietQR để tự điền đúng tổng tiền và nội dung chuyển khoản."},
    ]

def transfer_snapshot(method,oid,amount,merchant):
    money=Decimal(str(amount))
    if money!=money.to_integral_value() or not 0<money<=9999999999999:
        raise HTTPException(400,"Chuyển khoản QR hỗ trợ số tiền nguyên dương, tối đa 13 chữ số.")
    return {**merchant,"payment_reference":"PCMK "+str(oid),"amount":int(money),"payment_method":method}

def instructions(order):
    if order["payment_method"]=="COD":
        return {"payment_method":"COD","amount":order["total_amount"],"available":False,"qr_url":None}
    if order["payment_method"] not in {"BANK_TRANSFER", "VIETQR"}:
        raise HTTPException(409, "Đơn hàng dùng phương thức thanh toán khác.")
    ready = order["payment_status"] == "pending" and order["shipping_status"] not in ("cancelled", "returned")
    if not ready:
        return {"payment_method":order["payment_method"], "amount":order["total_amount"],
                "payment_reference":f"PCMK {order['id']}", "available":False, "qr_url":None}
    data = transfer_snapshot(order["payment_method"], order["id"], order["total_amount"], merchant_details())
    qr_url=None
    if ready:
        query={"accountName":data["account_name"],"amount":data["amount"],"addInfo":data["payment_reference"]}
        qr_url=f"https://img.vietqr.io/image/{data['bank_bin']}-{data['account_number']}-compact2.svg?"+urlencode(query)
    return {"payment_method":order["payment_method"],"amount":data["amount"],"bank_bin":data["bank_bin"],"bank_name":data["bank_name"],"account_number":data["account_number"],"account_name":data["account_name"],"payment_reference":data["payment_reference"],"available":ready,"qr_url":qr_url,"prefilled_amount":True}
