import { currency } from "../lib/format";
import { ProductPhoto } from "./ProductPhoto";

export default function OrderProducts({ items = [], compact = false, limit }) {
  const visible = limit ? items.slice(0, limit) : items;
  return <div className={`order-parts order-products${compact ? " order-products-compact" : ""}`}>
    {visible.map(item => <div className={`order-product-row${item.kind === "prebuilt" ? " order-pc-row" : ""}`} key={item.kind === "prebuilt" ? item.pc_code : (item.order_item_id || item.product_id)}>
      <span className="order-product-thumb">
        <ProductPhoto product={{ name: item.product_name, images: item.images || [], category_slug: item.category_slug }} />
      </span>
      <span className="order-product-copy">
        <strong>{item.product_name}</strong>
        <small>{item.kind === "prebuilt" ? `${item.items.length} loại linh kiện · ${item.quantity} bộ` : `${item.sku} · Số lượng ${item.quantity}`}</small>
        {item.pc_code && <small className="warranty-pc-code">Mã bộ PC: {item.pc_code}</small>}
        {!compact && item.internal_code_start && <small>Mã nội bộ: {item.internal_code_start}{item.internal_code_end !== item.internal_code_start ? ` → ${item.internal_code_end} (mỗi chiếc một mã)` : ""}</small>}
      </span>
      {!compact && <strong className="order-product-total">{currency(item.price * item.quantity)}</strong>}
      {item.kind === "prebuilt" && !compact && <details className="order-pc-parts"><summary>Chi tiết linh kiện & bảo hành trong bộ</summary><p className="muted">Các linh kiện bên dưới cùng thuộc mã bộ PC {item.pc_code}.</p><OrderProducts items={item.items} /></details>}
    </div>)}
    {visible.length < items.length && <small className="order-products-more">Và {items.length - visible.length} sản phẩm khác</small>}
  </div>;
}
