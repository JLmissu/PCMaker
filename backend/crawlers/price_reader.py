"""Read one identified product, never prices from recommendations or aggregates."""
import json
import re
import unicodedata
from decimal import Decimal, InvalidOperation
from html.parser import HTMLParser


class QuoteUnavailable(ValueError):
    def __init__(self, message, identity):
        super().__init__(message)
        self.identity = identity


def key(value):
    value = unicodedata.normalize("NFKD", str(value).replace("đ", "d").replace("Đ", "D")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", value)


def price(value):
    if isinstance(value, bool):
        raise ValueError("Giá không hợp lệ.")
    try:
        amount = Decimal(str(value))
        if not amount.is_finite() or not 0 < amount <= 99999999999999999 or amount != amount.to_integral_value():
            raise ValueError("Giá phải là số đồng dương, không có phần lẻ.")
        return int(amount)
    except (InvalidOperation, TypeError) as exc:
        raise ValueError("Không đọc được giá bán.") from exc


def identity(name, sku, source):
    if source.get("product_name") and key(name) != key(source["product_name"]):
        raise ValueError("Tên sản phẩm nguồn đã thay đổi; cần đối chiếu lại model.")
    if source.get("sku") and key(sku) != key(source["sku"]):
        raise ValueError("Mã sản phẩm nguồn không khớp.")
    if not name and source.get("verified"):
        raise ValueError("Nguồn thiếu tên sản phẩm để đối chiếu.")


def from_product_json(payload, source):
    product = payload.get("product") if isinstance(payload, dict) else None
    if not isinstance(product, dict):
        raise ValueError("Không có đối tượng product trong JSON.")
    variants = product.get("variants")
    if not isinstance(variants, list) or not variants or any(not isinstance(v, dict) for v in variants):
        raise ValueError("Danh sách biến thể không hợp lệ.")
    if source.get("product_id") and str(product.get("id")) != str(source["product_id"]):
        raise ValueError("ID sản phẩm tại nguồn không khớp.")
    selected = [v for v in variants if key(v.get("sku", "")) == key(source["sku"])] if source.get("sku") else variants
    if len(selected) != 1:
        raise ValueError("Có nhiều biến thể; cần chọn đúng mã SKU của nguồn.")
    variant = selected[0]
    name = product.get("name") or product.get("title")
    identity(name, variant.get("sku"), source)
    currency = product.get("currency") or source.get("currency", "VND")
    if currency != "VND":
        raise ValueError("Nguồn không dùng đơn vị VND.")
    quote = {"name": name, "sku": variant.get("sku"), "product_id": product.get("id"),
             "availability": variant.get("available"), "currency": currency}
    try:
        quote["price"] = price(variant.get("price"))
    except ValueError as exc:
        raise QuoteUnavailable(str(exc), quote) from exc
    return quote


class StructuredHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.scripts = []
        self.current = None

    def handle_starttag(self, tag, attrs):
        if tag == "script" and dict(attrs).get("type", "").lower() == "application/ld+json":
            self.current = []

    def handle_data(self, data):
        if self.current is not None:
            self.current.append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self.current is not None:
            try:
                self.scripts.append(json.loads("".join(self.current)))
            except ValueError:
                pass
            self.current = None


def nodes(value):
    if isinstance(value, list):
        for child in value:
            yield from nodes(child)
    elif isinstance(value, dict):
        yield value
        # Follow only graph roots. Related-product lists are not price sources.
        yield from nodes(value.get("@graph", []))


def from_html(html, source):
    parser = StructuredHTML()
    parser.feed(html)
    products = [p for p in nodes(parser.scripts) if "Product" in ([p.get("@type")] if isinstance(p.get("@type"), str) else p.get("@type", []))]
    if source.get("sku"):
        products = [p for p in products if key(p.get("sku", "")) == key(source["sku"])]
    if len(products) != 1:
        raise ValueError("Không tìm thấy duy nhất một sản phẩm phù hợp trong dữ liệu có cấu trúc.")
    product = products[0]
    identity(product.get("name"), product.get("sku"), source)
    if source.get("product_id") and str(product.get("mpn")) != str(source["product_id"]):
        raise ValueError("ID sản phẩm tại nguồn không khớp.")
    offers = product.get("offers")
    offers = offers if isinstance(offers, list) else [offers]
    if len(offers) != 1 or not isinstance(offers[0], dict):
        raise ValueError("Không nhận giá tổng hợp hoặc nhiều ưu đãi không xác định.")
    offer = offers[0]
    if offer.get("priceCurrency") != "VND":
        raise ValueError("Nguồn không dùng đơn vị VND.")
    if "UsedCondition" in str(offer.get("itemCondition", "")) or "RefurbishedCondition" in str(offer.get("itemCondition", "")):
        raise ValueError("Không dùng giá sản phẩm đã qua sử dụng.")
    quote = {"name": product.get("name"), "sku": product.get("sku"), "product_id": product.get("mpn"),
             "availability": offer.get("availability"), "currency": "VND"}
    if offer.get("@type") != "Offer":
        raise QuoteUnavailable("Nguồn chưa có giá bán riêng hợp lệ; không nhận giá tổng hợp/liên hệ.", quote)
    try:
        quote["price"] = price(offer.get("price"))
    except ValueError as exc:
        raise QuoteUnavailable(str(exc), quote) from exc
    return quote
