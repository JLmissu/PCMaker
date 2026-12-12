import { useMemo, useState } from "react";
import { X } from "lucide-react";
import { useApp } from "../lib/app-context";
import { categoryNames, currency, productName, specLabels, specSummary } from "../lib/format";
import { ProductPhoto } from "./ProductPhoto";
import { Dialog } from "./UI";

const HIGHER_IS_BETTER_UNITS = {
  cores: "nhân",
  threads: "luồng",
  capacity_gb: "GB",
  bus_speed_mhz: "MHz",
  max_memory_speed_mhz: "MHz",
  psu_wattage: "W",
  ram_slots: "khe",
  m2_slots: "khe",
  warranty_months: "tháng",
  max_gpu_length_mm: "mm",
  max_cooler_height_mm: "mm",
};

const LOWER_IS_BETTER_UNITS = {
  tdp_watt: "W",
  recommended_psu_watt: "W",
  length_mm: "mm",
  height_mm: "mm",
};

function formatSpecValue(key, value) {
  if (value === undefined || value === null || value === "") return "—";
  if (Array.isArray(value)) return value.join(", ");
  if (key === "warranty_months") return `${value} tháng`;
  if (key === "tdp_watt" || key === "psu_wattage" || key === "recommended_psu_watt") return `${value} W`;
  if (key === "capacity_gb") return `${value} GB`;
  if (key === "bus_speed_mhz" || key === "max_memory_speed_mhz") return `${value} MHz`;
  if (key === "length_mm" || key === "height_mm" || key === "max_gpu_length_mm" || key === "max_cooler_height_mm") {
    return `${value} mm`;
  }
  return String(value);
}

function numericValue(raw) {
  if (typeof raw === "number" && Number.isFinite(raw)) return raw;
  if (typeof raw === "string" && raw.trim() !== "") {
    const parsed = Number(raw);
    if (Number.isFinite(parsed)) return parsed;
  }
  return null;
}

function computeCellAnalysis(key, rawValues, isDifferent) {
  if (!isDifferent || rawValues.length < 2) {
    return rawValues.map(() => ({ isWinner: false, deltaLabel: null, arrow: null, kind: "same" }));
  }
  const nums = rawValues.map(numericValue);
  const validNums = nums.filter((n) => n !== null);

  if (validNums.length >= 2 && (key in HIGHER_IS_BETTER_UNITS || key in LOWER_IS_BETTER_UNITS)) {
    const higherBetter = key in HIGHER_IS_BETTER_UNITS;
    const unit = HIGHER_IS_BETTER_UNITS[key] || LOWER_IS_BETTER_UNITS[key] || "";
    const maxVal = Math.max(...validNums);
    const minVal = Math.min(...validNums);
    if (maxVal === minVal) {
      return rawValues.map(() => ({ isWinner: false, deltaLabel: null, arrow: null, kind: "same" }));
    }
    return nums.map((n) => {
      if (n === null) return { isWinner: false, deltaLabel: "Chưa rõ", arrow: null, kind: "neutral" };
      if (higherBetter) {
        if (n === maxVal) {
          const gain = maxVal - minVal;
          return {
            isWinner: true,
            arrow: "↑",
            deltaLabel: `Cao hơn +${gain} ${unit}`,
            kind: "winner",
          };
        }
        const diff = maxVal - n;
        return {
          isWinner: false,
          arrow: "↓",
          deltaLabel: `Thấp hơn -${diff} ${unit}`,
          kind: "lower",
        };
      }
      if (n === minVal) {
        const saved = maxVal - minVal;
        return {
          isWinner: true,
          arrow: "↓",
          deltaLabel: `Thấp hơn -${saved} ${unit}`,
          kind: "winner",
        };
      }
      const extra = n - minVal;
      return {
        isWinner: false,
        arrow: "↑",
        deltaLabel: `Cao hơn +${extra} ${unit}`,
        kind: "lower",
      };
    });
  }

  return rawValues.map((val) => ({
    isWinner: false,
    arrow: null,
    deltaLabel: val !== undefined && val !== null && val !== "" ? "Khác chuẩn" : null,
    kind: "diff-text",
  }));
}

export function CompareBar() {
  const {
    compareItems = [],
    removeCompare,
    clearCompare,
    compareSamePrice,
    compareOpen,
    setCompareOpen,
  } = useApp();

  if (!compareItems.length) return null;
  const categorySlug = compareItems[0]?.category_slug;
  const categoryLabel = categoryNames[categorySlug] || categorySlug;

  return (
    <>
      <aside className="compare-floating-bar" aria-label="Khay so sánh linh kiện">
        <div className="container compare-bar-inner">
          <div className="compare-bar-title">
            <div>
              <strong>So sánh {categoryLabel}</strong>
              <small>Đã chọn {compareItems.length}/3 linh kiện cùng danh mục</small>
            </div>
          </div>
          <div className="compare-bar-slots">
            {compareItems.map((item) => (
              <div className="compare-slot" key={item._id}>
                <div className="compare-slot-thumb">
                  <ProductPhoto product={item} />
                </div>
                <div className="compare-slot-info">
                  <strong>{productName(item)}</strong>
                  <span>{currency(item.best_price)}</span>
                </div>
                <button
                  type="button"
                  className="icon-button"
                  aria-label={`Bỏ ${productName(item)} khỏi so sánh`}
                  onClick={() => removeCompare(item._id)}
                >
                  <X size={15} />
                </button>
              </div>
            ))}
          </div>
          <div className="compare-bar-actions">
            {compareSamePrice && (
              <button
                type="button"
                className="button button-outline"
                onClick={() => compareSamePrice(compareItems[0])}
              >
                So sánh cùng tầm giá
              </button>
            )}
            <button type="button" className="text-button" onClick={clearCompare}>
              Xóa hết
            </button>
            <button
              type="button"
              className="button button-primary"
              onClick={() => setCompareOpen(true)}
            >
              So sánh ngay ({compareItems.length})
            </button>
          </div>
        </div>
      </aside>
      {compareOpen && <CompareDialog onClose={() => setCompareOpen(false)} />}
    </>
  );
}

export function CompareDialog({ onClose }) {
  const {
    compareItems = [],
    setCompareItems,
    toggleCompare,
    removeCompare,
    clearCompare,
    compareSamePrice,
    catalog,
    addCart,
    choose,
  } = useApp();
  const [onlyDiff, setOnlyDiff] = useState(false);

  const categorySlug = compareItems[0]?.category_slug;
  const categoryDoc = catalog.categories.find((c) => c.slug === categorySlug);
  const templateSpecs = categoryDoc?.spec_template || [];

  const anchorPrice = useMemo(() => {
    if (!compareItems.length) return 0;
    const sum = compareItems.reduce((acc, p) => acc + Number(p.best_price || 0), 0);
    return Math.round(sum / compareItems.length);
  }, [compareItems]);

  const samePricePeers = useMemo(() => {
    if (!categorySlug) return [];
    const selectedIds = new Set(compareItems.map((p) => p._id));
    return catalog.products
      .filter(
        (p) =>
          p.category_slug === categorySlug &&
          !selectedIds.has(p._id) &&
          p.stock_quantity > 0,
      )
      .map((p) => ({
        ...p,
        priceDiff: Number(p.best_price || 0) - anchorPrice,
        absDiff: Math.abs(Number(p.best_price || 0) - anchorPrice),
      }))
      .sort((a, b) => a.absDiff - b.absDiff)
      .slice(0, 4);
  }, [catalog.products, categorySlug, compareItems, anchorPrice]);

  if (!compareItems.length) return null;

  const allSpecKeys = [];
  const seenKeys = new Set();
  for (const item of templateSpecs) {
    if (item?.key && !seenKeys.has(item.key)) {
      seenKeys.add(item.key);
      allSpecKeys.push(item.key);
    }
  }
  for (const product of compareItems) {
    for (const key of Object.keys(product.specs || {})) {
      if (!seenKeys.has(key)) {
        seenKeys.add(key);
        allSpecKeys.push(key);
      }
    }
  }

  const prices = compareItems.map((p) => Number(p.best_price || 0));
  const minPrice = Math.min(...prices);
  const maxPrice = Math.max(...prices);
  const priceHasDiff = compareItems.length > 1 && maxPrice !== minPrice;

  const allRows = allSpecKeys.map((key) => {
    const label =
      specLabels[key] ||
      templateSpecs.find((s) => s.key === key)?.label ||
      (key === "warranty_months" ? "Thời hạn bảo hành" : key);
    const rawValues = compareItems.map((p) => p.specs?.[key]);
    const values = rawValues.map((val) => formatSpecValue(key, val));
    const uniqueValues = new Set(values);
    const isDifferent = compareItems.length > 1 && uniqueValues.size > 1;
    const analysis = computeCellAnalysis(key, rawValues, isDifferent);
    return { key, label, values, isDifferent, analysis };
  });

  const diffCount = allRows.filter((r) => r.isDifferent).length;
  const specRows = allRows.filter((row) => !(onlyDiff && compareItems.length > 1 && !row.isDifferent));

  function addOrReplacePeer(peer) {
    if (compareItems.length < 3) {
      toggleCompare(peer);
    } else if (setCompareItems) {
      setCompareItems((current) => [...current.slice(0, 2), peer]);
    }
  }

  return (
    <Dialog
      title={`So sánh chi tiết: ${categoryNames[categorySlug] || categorySlug} (${compareItems.length}/3 sản phẩm)`}
      onClose={onClose}
      wide
      className="compare-dialog"
    >
      <div className="compare-dialog-toolbar">
        <div className="compare-toolbar-left">
          <label className="compare-diff-toggle">
            <input
              type="checkbox"
              checked={onlyDiff}
              onChange={(e) => setOnlyDiff(e.target.checked)}
            />
            <span>Chỉ hiển thị thông số khác biệt</span>
          </label>
          {compareItems.length > 1 && (
            <span className="compare-diff-summary-pill">
              Phát hiện <strong>{diffCount}</strong>/{allRows.length} thông số khác biệt
            </span>
          )}
        </div>
        <div className="compare-toolbar-right">
          {compareSamePrice && (
            <button
              type="button"
              className="button button-outline"
              onClick={() => compareSamePrice(compareItems[0])}
            >
              Tự động nạp 3 mẫu cùng mức giá (~{currency(compareItems[0]?.best_price)})
            </button>
          )}
          <button
            type="button"
            className="text-button"
            onClick={() => {
              clearCompare();
              onClose();
            }}
          >
            Xóa danh sách
          </button>
        </div>
      </div>

      <div className="compare-table-wrapper">
        <table className={`compare-table cols-${compareItems.length}`}>
          <thead>
            <tr>
              <th className="compare-criteria-col">
                <div className="compare-criteria-head">
                  <strong>Tiêu chí / Thông số</strong>
                  <small className="muted">
                    Các dòng được đánh dấu là thông số có sự chênh lệch giữa các sản phẩm.
                  </small>
                </div>
              </th>
              {compareItems.map((p, index) => {
                const isBestPrice = priceHasDiff && Number(p.best_price) === minPrice;
                const isSamePrice = compareItems.length > 1 && !priceHasDiff;
                return (
                  <th key={p._id} className="compare-product-col">
                    <div className="compare-product-header">
                      <span className="compare-col-index">Mẫu #{index + 1}</span>
                      <button
                        type="button"
                        className="icon-button compare-remove-btn"
                        aria-label={`Bỏ ${productName(p)}`}
                        onClick={() => removeCompare(p._id)}
                      >
                        <X size={16} />
                      </button>
                      <div className="compare-product-photo">
                        <ProductPhoto product={p} />
                      </div>
                      <span className="product-brand">{p.brand}</span>
                      <h4 className="compare-product-title">{productName(p)}</h4>
                      <small className="compare-sku">SKU: {p.sku}</small>
                      <div className="compare-price-row">
                        <strong className="compare-price">{currency(p.best_price)}</strong>
                        {isBestPrice && (
                          <span className="compare-best-badge">
                            <span className="compare-mono-arrow" aria-hidden="true">↓</span> Giá tốt nhất
                          </span>
                        )}
                        {isSamePrice && (
                          <span className="compare-same-price-badge">
                            Cùng mức giá
                          </span>
                        )}
                      </div>
                      <div className="compare-rating-row">
                        <span>
                          {p.review_count > 0
                            ? `Đánh giá: ${p.average_rating}/5 (${p.review_count})`
                            : "Chưa có đánh giá"}
                        </span>
                      </div>
                      <div className="compare-header-actions">
                        <button
                          type="button"
                          className="button button-primary"
                          disabled={p.stock_quantity <= 0}
                          onClick={() => addCart(p, 1)}
                        >
                          Thêm giỏ
                        </button>
                        <button
                          type="button"
                          className="button button-outline"
                          disabled={p.stock_quantity <= 0}
                          onClick={() => {
                            onClose();
                            choose(p);
                          }}
                        >
                          Build PC
                        </button>
                      </div>
                    </div>
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {compareItems.length > 1 && (
              <tr className={priceHasDiff ? "compare-row-diff compare-price-diff-row" : "compare-row-same"}>
                <th>
                  <div className="compare-th-label">
                    <span>So sánh &amp; Chênh lệch giá</span>
                    <span className={`compare-row-tag ${priceHasDiff ? "diff" : "same"}`}>
                      {priceHasDiff ? "CHÊNH LỆCH" : "ĐỒNG GIÁ"}
                    </span>
                  </div>
                </th>
                {compareItems.map((p) => {
                  const price = Number(p.best_price || 0);
                  const diff = price - minPrice;
                  const pct = minPrice > 0 ? ((diff / minPrice) * 100).toFixed(1) : "0";
                  return (
                    <td
                      key={`price-diff-${p._id}`}
                      className={diff === 0 ? "compare-cell-winner" : "compare-cell-delta"}
                    >
                      {!priceHasDiff ? (
                        <div className="compare-delta-box same">
                          <strong>Đồng giá {currency(price)}</strong>
                          <small>Chênh lệch: 0 ₫ (Cùng phân khúc giá)</small>
                        </div>
                      ) : diff === 0 ? (
                        <div className="compare-delta-box winner">
                          <strong>
                            <span className="compare-mono-arrow" aria-hidden="true">↓</span> Mức giá thấp nhất
                          </strong>
                          <small>Thấp hơn {currency(maxPrice - minPrice)} so với mẫu cao nhất</small>
                        </div>
                      ) : (
                        <div className="compare-delta-box higher">
                          <strong>
                            <span className="compare-mono-arrow" aria-hidden="true">↑</span> +{currency(diff)} (+{pct}%)
                          </strong>
                          <small>Cao hơn {currency(diff)} so với mẫu rẻ nhất</small>
                        </div>
                      )}
                    </td>
                  );
                })}
              </tr>
            )}
            <tr className="compare-row-same">
              <th>
                <div className="compare-th-label">
                  <span>Tình trạng tồn kho</span>
                </div>
              </th>
              {compareItems.map((p) => (
                <td key={p._id}>
                  {p.stock_quantity > 0 ? (
                    <span className="stock-ok">Còn hàng ({p.stock_quantity} đơn vị)</span>
                  ) : (
                    <span className="warning-text">Hết hàng</span>
                  )}
                </td>
              ))}
            </tr>
            {specRows.map((row) => (
              <tr
                key={row.key}
                className={row.isDifferent ? "compare-row-diff" : "compare-row-same"}
              >
                <th>
                  <div className="compare-th-label">
                    <span>{row.label}</span>
                    {compareItems.length > 1 && (
                      <span className={`compare-row-tag ${row.isDifferent ? "diff" : "same"}`}>
                        {row.isDifferent ? "KHÁC BIỆT" : "GIỐNG NHAU"}
                      </span>
                    )}
                  </div>
                </th>
                {row.values.map((val, idx) => {
                  const cell = row.analysis[idx] || {};
                  return (
                    <td
                      key={`${compareItems[idx]._id}-${row.key}`}
                      className={
                        cell.isWinner
                          ? "compare-cell-winner"
                          : row.isDifferent
                            ? "compare-cell-diff"
                            : ""
                      }
                    >
                      <div className="compare-spec-cell">
                        <strong className="compare-spec-value">{val}</strong>
                        {row.isDifferent && cell.deltaLabel && (
                          <span className={`compare-delta-pill ${cell.kind}`}>
                            {cell.arrow && (
                              <span className="compare-mono-arrow" aria-hidden="true">
                                {cell.arrow}
                              </span>
                            )}
                            <span>{cell.deltaLabel}</span>
                          </span>
                        )}
                      </div>
                    </td>
                  );
                })}
              </tr>
            ))}
            {!specRows.length && (
              <tr>
                <td colSpan={compareItems.length + 1} className="muted" style={{ textAlign: "center", padding: "20px" }}>
                  Tất cả thông số kỹ thuật của các sản phẩm đang chọn đều giống nhau.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {samePricePeers.length > 0 && (
        <section className="compare-same-price-section">
          <div className="compare-same-price-head">
            <div>
              <h3>Gợi ý so sánh cùng mức giá (~{currency(anchorPrice)})</h3>
              <p className="muted small">
                Các {categoryNames[categorySlug] || "linh kiện"} có mức giá gần nhất với lựa chọn hiện tại để bạn đối chiếu hiệu năng / giá thành.
              </p>
            </div>
          </div>
          <div className="compare-peers-grid">
            {samePricePeers.map((peer) => {
              const diff = peer.priceDiff;
              return (
                <article className="compare-peer-card" key={peer._id}>
                  <div className="compare-peer-top">
                    <div className="compare-peer-photo">
                      <ProductPhoto product={peer} />
                    </div>
                    <div className="compare-peer-info">
                      <span className="product-brand">{peer.brand}</span>
                      <strong>{productName(peer)}</strong>
                      <small className="muted">{specSummary(peer)}</small>
                    </div>
                  </div>
                  <div className="compare-peer-bottom">
                    <div>
                      <strong className="compare-peer-price">{currency(peer.best_price)}</strong>
                      <span
                        className={`compare-peer-diff ${
                          diff === 0 ? "equal" : diff < 0 ? "cheaper" : "higher"
                        }`}
                      >
                        {diff === 0
                          ? "Bằng giá"
                          : diff > 0
                            ? `↑ +${currency(diff)}`
                            : `↓ ${currency(diff)}`}
                      </span>
                    </div>
                    <button
                      type="button"
                      className="button button-outline"
                      onClick={() => addOrReplacePeer(peer)}
                    >
                      {compareItems.length < 3 ? "Thêm vào so sánh" : "Đổi vào cột #3"}
                    </button>
                  </div>
                </article>
              );
            })}
          </div>
        </section>
      )}
    </Dialog>
  );
}
