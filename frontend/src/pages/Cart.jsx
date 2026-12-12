import { Link, useLocation } from "react-router-dom";
import { Minus, Plus, Trash2, ArrowRight, ShoppingBag } from "lucide-react";
import { api } from "../lib/api";
import { useApp } from "../lib/app-context";
import { useMutation } from "../lib/resources";
import { currency, productName } from "../lib/format";
import { Notice } from "../components/UI";
import { PageHeading, ResourceState } from "../components/CommerceUI";
import { ProductPhoto } from "../components/ProductPhoto";
export default function Cart() {
  const location = useLocation();
  const { cart, cartLoading, cartError, refreshCart, catalog, notify } =
    useApp();
  const mutation = useMutation();
  const lines = cart.lines || cart.items;
  async function update(item, quantity) {
    const bundle = item.kind === "prebuilt";
    const response = await mutation.run(() =>
      quantity <= 0
        ? api.delete(bundle ? `/cart/bundles/${item.key}` : `/cart/remove/${item.product_id}`)
        : api.put(bundle ? `/cart/bundles/${item.key}` : "/cart/update", bundle ? { quantity } : { product_id: item.product_id, quantity }),
    );
    if (response.ok) refreshCart();
  }
  async function clear() {
    const response = await mutation.run(() => api.delete("/cart/clear"));
    if (response.ok) {
      refreshCart();
      notify("Đã dọn giỏ hàng.");
    }
  }
  return (
    <main className="container inner-page">
      <PageHeading
        title="Giỏ hàng của bạn."
        description="Kiểm tra linh kiện và số lượng trước khi đặt hàng."
      >
        <Link to="/linh-kien" className="text-link">
          Tiếp tục mua hàng <ArrowRight size={16} />
        </Link>
      </PageHeading>
      <ResourceState
        resource={{
          loading: cartLoading,
          error: cartError,
          reload: refreshCart,
        }}
        empty={!cart.items.length}
        emptyTitle="Giỏ hàng đang trống"
        emptyDescription="Thêm linh kiện từ danh mục hoặc trang chi tiết sản phẩm."
        action={
          <Link to="/linh-kien" className="primary">
            Khám phá linh kiện
          </Link>
        }
      >
        <div className="builder-layout">
          <section className="panel">
            <div className="panel-title">
              <h2>{lines.length} sản phẩm trong giỏ</h2>
              <button
                className="text-button"
                disabled={mutation.busy}
                onClick={clear}
              >
                <Trash2 size={15} />
                Xóa tất cả
              </button>
            </div>
            {lines.map((item) => {
              const p = catalog.products.find(
                (product) => product._id === item.product_id,
              );
              return (
                <article className={`cart-row${item.kind === "prebuilt" ? " cart-pc-row" : ""}`} key={item.key || item.product_id}>
                  <div className={item.kind === "prebuilt" ? "cart-pc-photo" : "component-icon"}>
                    {item.kind === "prebuilt" ? <ProductPhoto product={item} /> : <ShoppingBag size={26} />}
                  </div>
                  <div className="cart-item-name">
                    {p ? (
                      <Link to={`/san-pham/${p.slug}`} state={{ background: location }}>
                        <h3>{productName(item)}</h3>
                      </Link>
                    ) : (
                      <h3>{productName(item)}</h3>
                    )}
                    <small>{item.kind === "prebuilt" ? `${item.items.length} loại linh kiện · Bảo hành theo mã bộ PC` : item.sku}</small>
                    <span>{currency(item.price)} / {item.kind === "prebuilt" ? "bộ" : "đơn vị"}</span>
                  </div>
                  <div className="quantity">
                    <button
                      disabled={mutation.busy || item.quantity <= 1}
                      aria-label={`Giảm số lượng ${item.name}`}
                      onClick={() => update(item, item.quantity - 1)}
                    >
                      <Minus size={14} />
                    </button>
                    <span>{item.quantity}</span>
                    <button
                      disabled={
                        mutation.busy ||
                        (item.kind === "prebuilt" && item.quantity >= 20) ||
                        (p && item.quantity >= p.stock_quantity)
                      }
                      aria-label={`Tăng số lượng ${item.name}`}
                      onClick={() => update(item, item.quantity + 1)}
                    >
                      <Plus size={14} />
                    </button>
                  </div>
                  <strong className="cart-line-price">
                    {currency(item.price * item.quantity)}
                  </strong>
                  <button
                    className="icon-button"
                    disabled={mutation.busy}
                    aria-label={`Bỏ ${item.name} khỏi giỏ`}
                    onClick={() => update(item, 0)}
                  >
                    <Trash2 size={17} />
                  </button>
                  {item.kind === "prebuilt" && <details className="cart-pc-parts"><summary>Xem linh kiện trong bộ PC</summary><ul>{item.items.map(part => <li key={part.product_id}><span>{productName(part)} × {part.quantity}</span><span>{currency(part.price * part.quantity)}</span></li>)}</ul></details>}
                </article>
              );
            })}
            {mutation.error && <Notice kind="error">{mutation.error}</Notice>}
          </section>
          <aside className="panel summary">
            <h2>Tổng đơn hàng</h2>
            <div className="summary-line">
              <span>Tổng tiền hàng</span>
              <strong>{currency(cart.total_price)}</strong>
            </div>
            <div className="summary-line">
              <span>Vận chuyển nội tỉnh</span>
              <strong className="freeship-tag">Miễn phí (0 ₫)</strong>
            </div>
            <div className="summary-line total">
              <span>Tổng dự kiến</span>
              <strong>{currency(cart.total_price)}</strong>
            </div>
            <p className="muted">
              Bạn có thể chọn mã Voucher giảm giá ở bước hoàn tất đặt hàng.
            </p>
            <Link to="/dat-hang" className="primary full">
              Tiến hành thanh toán <ArrowRight size={18} />
            </Link>
          </aside>
        </div>
      </ResourceState>
    </main>
  );
}
