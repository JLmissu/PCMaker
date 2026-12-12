import { Link, useNavigate } from "react-router-dom";
import { currency } from "../lib/format";
import { date, useResource } from "../lib/resources";
import { useApp } from "../lib/app-context";
import { AccountLayout, ResourceState, Status } from "../components/CommerceUI";
export default function SavedConfigs() {
  const resource = useResource("/builder/my-configs");
  const { catalog, loading, error, setItems, notify } = useApp();
  const navigate = useNavigate();
  const rows = resource.data?.data || [];
  function load(config) {
    const parts = config.items
      .map((p) => {
        if (p.external && typeof p.product_id === "string" && p.product_id.startsWith("ext-")) {
          return {
            _id: p.product_id,
            product_id: p.product_id,
            external: true,
            owned: true,
            category_slug: p.category_slug,
            name: p.name,
            sku: p.sku || p.product_id,
            brand: p.brand || "Ngoài kho",
            best_price: 0,
            stock_quantity: p.quantity || 1,
            quantity: p.quantity || 1,
            specs: p.specs || {},
            images: [],
          };
        }
        const product = catalog.products.find(
          (item) => item._id === p.product_id,
        );
        if (!product) return null;
        const isOwned = Boolean(p.owned);
        if (!isOwned && product.stock_quantity <= 0) return null;
        return {
          ...product,
          owned: isOwned,
          quantity: isOwned
            ? Math.max(1, p.quantity || 1)
            : Math.max(1, Math.min(product.stock_quantity, p.quantity || 1)),
        };
      })
      .filter(Boolean);
    if (!parts.length) {
      notify("Linh kiện trong cấu hình này không còn trong kho.", "error");
      return;
    }
    setItems(parts);
    notify(
      parts.length === config.items.length
        ? "Đã mở cấu hình theo giá và tồn kho hiện tại."
        : "Một số linh kiện không còn trong kho; hãy bổ sung vào cấu hình.",
    );
    navigate("/build-pc?che-do=thu-cong");
  }
  return (
    <AccountLayout
      title="Cấu hình đã lưu"
      description="Mở lại cấu hình và kiểm tra với giá, tồn kho hiện tại."
    >
      <ResourceState
        resource={resource}
        empty={!rows.length}
        emptyTitle="Chưa có cấu hình đã lưu"
        emptyDescription="Build một bộ PC và chọn Lưu cấu hình để xem lại ở đây."
        action={
          <Link className="button button-primary" to="/build-pc">
            Bắt đầu build PC
          </Link>
        }
      >
        <div className="records-list">
          {rows.map((config) => (
            <article className="record-card" key={config._id}>
              <div className="record-top">
                <h2>{config.config_name}</h2>
                <Status value={config.compatibility_status || config.status} />
              </div>
              <p>{config.items.map((p) => p.name).join(", ")}</p>
              <div className="record-bottom">
                <span>
                  <small>{date(config.created_at)} · Giá lúc lưu</small>
                  <strong>{currency(config.total_price)}</strong>
                </span>
                <button
                  className="button button-outline"
                  disabled={loading || Boolean(error)}
                  onClick={() => load(config)}
                >
                  Mở cấu hình
                </button>
              </div>
              {config.unchecked_checks?.length > 0 && (
                <small>
                  Cần đối chiếu thêm model CPU, BIOS và chuẩn kết nối lưu trữ.
                </small>
              )}
            </article>
          ))}
        </div>
      </ResourceState>
    </AccountLayout>
  );
}
