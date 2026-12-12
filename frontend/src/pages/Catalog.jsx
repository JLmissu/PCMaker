import { useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Camera } from "lucide-react";
import { Icon } from "../components/FigmaIcon";
import { ProductCard } from "../components/FigmaCards";
import { ImageSearchDialog } from "../components/ImageSearchDialog";
import { designCategories } from "../lib/figma";
import { PageHeading, ResourceState } from "../components/CommerceUI";
import { normalize } from "../lib/format";
const PAGE_SIZE = 12;

export default function Catalog({ catalog, loading, error, retry }) {
  const [params, setParams] = useSearchParams();
  const [visionOpen, setVisionOpen] = useState(false);
  const resultsRef = useRef(null);
  const category = params.get("danh-muc") || "";
  const brand=params.get("thuong-hieu") || "";
  const brands=[...new Set(catalog.products.map(p=>p.brand).filter(Boolean))].sort((a,b)=>a.localeCompare(b,"vi"));
  const search = params.get("tim") || "";
  const sort = params.get("sap-xep") || "suggested";
  const products = useMemo(
    () =>
      catalog.products
        .filter(
          (p) =>
            (!category || p.category_slug === category) &&
            (!brand || p.brand === brand) &&
            normalize(`${p.name} ${p.sku} ${p.brand}`).includes(
              normalize(search),
            ),
        )
        .sort((a, b) =>
          sort === "price_desc"
            ? b.best_price - a.best_price
            : sort === "name"
              ? a.name.localeCompare(b.name, "vi")
              : sort === "price_asc"
                ? a.best_price - b.best_price
                : 0,
        ),
    [catalog.products, category, brand, search, sort],
  );
  const pageCount = Math.max(1, Math.ceil(products.length / PAGE_SIZE));
  const requestedPage = Number(params.get("trang"));
  const page = Math.min(pageCount, Math.max(1, Number.isSafeInteger(requestedPage) ? requestedPage : 1));
  const start = (page - 1) * PAGE_SIZE;
  const visibleProducts = products.slice(start, start + PAGE_SIZE);
  function change(key, value) {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    next.delete("trang");
    setParams(next, { replace: true });
  }
  function changePage(value) {
    const next = new URLSearchParams(params);
    if (value === 1) next.delete("trang");
    else next.set("trang", String(value));
    setParams(next);
    resultsRef.current?.scrollIntoView({ block: "start", behavior: "instant" });
  }
  return (
    <main className="container inner-page">
      <PageHeading title="" />
      <div className="section-head">
        <div>
          <div className="section-kicker">TRANG BỊ CHO ĐAM MÊ</div>
          <h1>Khám phá linh kiện</h1>
          <p>Lựa chọn chính hãng cho mọi cấu hình.</p>
        </div>
      </div>
      <div className="catalog-filters">
        <label className="catalog-filter" htmlFor="catalog-brand">
          <span>Thương hiệu</span>
          <select id="catalog-brand" aria-label="Thương hiệu" value={brand} onChange={e=>change("thuong-hieu",e.target.value)}>
            <option value="">Tất cả thương hiệu</option>
            {brands.map(b=><option key={b} value={b}>{b}</option>)}
          </select>
        </label>
        <label className="catalog-filter" htmlFor="catalog-category">
          <span>Linh kiện</span>
          <select id="catalog-category" aria-label="Linh kiện" value={category} onChange={e=>change("danh-muc",e.target.value)}>
            <option value="">Tất cả linh kiện</option>
            {designCategories.filter(c=>catalog.categories.some(x=>x.slug===c.slug)).map(c=><option key={c.slug} value={c.slug}>{c.name}</option>)}
          </select>
        </label>
        <label className="catalog-filter" htmlFor="catalog-sort">
          <span>Sắp xếp</span>
          <select id="catalog-sort"
          aria-label="Sắp xếp sản phẩm"
          value={sort}
          onChange={(e) => change("sap-xep", e.target.value)}
        >
          <option value="suggested">Đề xuất cho bạn</option>
          <option value="price_asc">Giá thấp đến cao</option>
          <option value="price_desc">Giá cao đến thấp</option>
          <option value="name">Tên sản phẩm</option>
          </select>
        </label>
      </div>
      <div className="catalog-search-row">
        <div className="catalog-search">
          <Icon name="search" />
          <input
            aria-label="Tìm linh kiện"
            placeholder="Tìm tên sản phẩm, thương hiệu..."
            value={search}
            onChange={(e) => change("tim", e.target.value)}
          />
        </div>
        <button
          type="button"
          className="button button-outline vision-trigger-btn"
          onClick={() => setVisionOpen(true)}
        >
          <Camera size={17} />
          Tìm bằng ảnh (AI)
        </button>
      </div>
      <p ref={resultsRef} className="muted small" aria-live="polite" style={{ scrollMarginTop: 120 }}>
        {products.length ? `Hiển thị ${start + 1}–${start + visibleProducts.length} / ${products.length} linh kiện` : "0 mã linh kiện"} · {products.filter((p) => p.stock_quantity > 0).length} còn hàng
      </p>
      <ResourceState
        resource={{ loading, error, reload: retry }}
        empty={!products.length}
        emptyTitle="Không tìm thấy sản phẩm"
        emptyDescription="Thử từ khóa khác hoặc chọn danh mục khác."
        action={
          <button className="outline" onClick={() => setParams({})}>
            Xóa bộ lọc
          </button>
        }
      >
        <div className="build-grid">
          {visibleProducts.map((p, index) => (
            <ProductCard p={p} key={p._id} index={index} />
          ))}
        </div>
        {pageCount > 1 && <nav className="pagination" aria-label="Phân trang linh kiện">
          <button className="outline" disabled={page === 1} onClick={() => changePage(page - 1)} aria-label="Trang trước">Trước</button>
          <span aria-live="polite">Trang {page} / {pageCount}</span>
          <button className="outline" disabled={page === pageCount} onClick={() => changePage(page + 1)} aria-label="Trang sau">Sau</button>
        </nav>}
      </ResourceState>
      {visionOpen && (
        <ImageSearchDialog
          mode="catalog"
          onClose={() => setVisionOpen(false)}
        />
      )}
    </main>
  );
}
