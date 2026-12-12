import { useState } from "react";
import { Star, Scale } from "lucide-react";
import {
  designCategories,
  useOpenDetail,
  useAddBuild,
  buildTag,
} from "../lib/figma";
import { Icon } from "./FigmaIcon";
import { ProductPhoto } from "./ProductPhoto";
import { BuildPhoto } from "./BuildPhoto";
import { Reveal } from "./Motion";
import { useApp } from "../lib/app-context";
import { productName, specSummary, currency } from "../lib/format";

export function Stock({ available = true, children }) {
  return (
    <span className={`stock ${available ? "" : "out-of-stock"}`}>
      <i />
      {children || (available ? "Còn hàng" : "Tạm hết hàng")}
    </span>
  );
}
export function BuildCard({ b, index = 0 }) {
  const open = useOpenDetail(),
    { add, busy } = useAddBuild();
  const part = (slug) => b.items.find((p) => p.category_slug === slug);
  const ram = part("ram"),
    ssd = part("ssd");
  const memory = ram
    ? `${productName(ram).match(/\(?\d+\s*[x×]\s*\d+\s*GB\)?/i)?.[0] || "RAM"} ${ram.specs?.memory_type || ""}`
    : "Chưa chọn RAM";
  return (
    <Reveal as="article" className="build-card" delay={(index % 4) * 0.06}>
      <div className={`build-image ${b.tone}`}>
        <span className="image-label">{buildTag(b.tag)}</span>
        <BuildPhoto build={b} />
        {b.image_kind === "ai" && <span className="ai-image-label">AI minh họa</span>}
        <span className="image-watermark">
          PC<span>Maker</span>
        </span>
      </div>
      <div className="card-body">
        <div className="card-title">
          <h3>{b.name}</h3>
          <Stock available={b.available} />
        </div>
        <div className="spec">
          <Icon name="cpu" size={15} />
          {part("cpu") ? productName(part("cpu")) : "Chưa chọn CPU"}
        </div>
        <div className="spec">
          <Icon name="gpu" size={15} />
          {part("gpu") ? productName(part("gpu")) : "Chưa chọn GPU"}
        </div>
        <div className="spec">
          <Icon name="ram" size={15} />
          {memory} · SSD {ssd?.specs?.capacity_gb || "—"} GB
        </div>
        <div className="card-bottom">
          <strong>{currency(b.total_price)}</strong>
          <button
            className="square"
            aria-label={`Thêm cả bộ ${b.name} vào giỏ`}
            disabled={!b.available || busy}
            onClick={() => add(b)}
          >
            <Icon name="cart" size={18} />
          </button>
        </div>
        <button
          className="outline full"
          onClick={() => open(`/pc-build-san/${b.slug}`)}
        >
          Xem cấu hình <Icon name="arrow" size={16} />
        </button>
      </div>
    </Reveal>
  );
}
export function ProductCard({ p, index = 0 }) {
  const open = useOpenDetail(),
    { addCart, compareItems = [], toggleCompare } = useApp();
  const [busy, setBusy] = useState(false);
  const name = productName(p),
    detail = () => open(`/san-pham/${p.slug}`),
    isComparing = compareItems.some((item) => item._id === p._id),
    ratingAvg = Number(p.average_rating || 0),
    reviewCount = Number(p.review_count || 0);
  return (
    <Reveal as="article" className="product-card" delay={(index % 4) * 0.06}>
      <button
        className="product-photo"
        onClick={detail}
        aria-label={`Xem ${name}`}
      >
        <ProductPhoto product={p} />
        <span>
          {designCategories.find((c) => c.slug === p.category_slug)?.name ||
            p.category_slug}
        </span>
        {p.stock_quantity <= 0 && (
          <span className="product-stock-overlay" aria-hidden="true">
            <strong>HẾT HÀNG</strong>
          </span>
        )}
      </button>
      <div className="card-body">
        <div className="card-meta-row">
          <Stock available={p.stock_quantity > 0} />
          <span
            className={`card-rating ${reviewCount > 0 ? "has-rating" : ""}`}
            title={
              reviewCount > 0
                ? `${ratingAvg}/5 sao từ ${reviewCount} đánh giá`
                : "Chưa có đánh giá"
            }
          >
            <Star size={13} fill={reviewCount > 0 ? "currentColor" : "none"} />
            {reviewCount > 0 ? `${ratingAvg} (${reviewCount})` : "Mới"}
          </span>
        </div>
        <h3>
          <button className="product-name" onClick={detail}>
            {name}
          </button>
        </h3>
        <p className="muted small">{specSummary(p)}</p>
        <div className="card-bottom">
          <strong>{currency(p.best_price)}</strong>
          <div className="card-action-group">
            {toggleCompare && (
              <button
                type="button"
                className={`square compare-btn ${isComparing ? "active" : ""}`}
                aria-label={isComparing ? `Bỏ so sánh ${name}` : `So sánh ${name}`}
                aria-pressed={isComparing}
                title={isComparing ? "Đang trong khay so sánh" : "Thêm vào so sánh thông số"}
                onClick={() => toggleCompare(p)}
              >
                <Scale size={16} />
              </button>
            )}
            <button
              className="square"
              aria-label={`Thêm ${name}`}
              disabled={busy || p.stock_quantity <= 0}
              onClick={async () => {
                setBusy(true);
                try {
                  await addCart(p);
                } finally {
                  setBusy(false);
                }
              }}
            >
              <Icon name="cart" size={18} />
            </button>
          </div>
        </div>
      </div>
    </Reveal>
  );
}
