import { useEffect, useRef, useState } from "react";
import { useMotionPreference } from "../lib/motion-context";
import { Link, NavLink, Navigate, Route, Routes, useLocation } from "react-router-dom";
import {
  LayoutDashboard,
  Cpu,
  Layers,
  Package,
  Truck,
  CreditCard,
  ShieldCheck,
  Activity,
  Plus,
  Pencil,
  Trash2,
  RefreshCw,
  LogOut,
  ExternalLink,
  FileSpreadsheet,
} from "lucide-react";
import { api, imageUrl } from "../lib/api";
import { useApp } from "../lib/app-context";
import {
  date,
  paymentNames,
  shippingTransitions,
  statusNames,
  useMutation,
  useResource,
} from "../lib/resources";
import { currency, categoryNames, productName } from "../lib/format";
import { Dialog, Notice } from "../components/UI";
import { ProductPhoto } from "../components/ProductPhoto";
import { RevenueChart, OrderStatusChart } from "../components/AdminCharts";
import {
  Field,
  ResourceState,
  Status,
} from "../components/CommerceUI";
import { OrderDetails } from "./Orders";
import AdminPrebuilts from "./AdminPrebuilts";
import AdminPriceUpdates from "./AdminPriceUpdates";
import AdminProductImport from "./AdminProductImport";
import AdminWarrantyPage from "./AdminWarranties";
import { AdminInventory,AdminFinance,AdminPeople } from "./AdminOperations";
import { OrderStatusActions } from "./Delivery";
import AdminDispatch from "./AdminDispatch";

const reportYear = Number(new Intl.DateTimeFormat("en", { year: "numeric", timeZone: "Asia/Ho_Chi_Minh" }).format(new Date()));

function Table({ headings, children }) {
  return (
    <div className="table-scroll">
      <table className="data-table">
        <thead>
          <tr>
            {headings.map((h) => (
              <th key={h} scope="col">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  );
}
function Refresh({ resource }) {
  return (
    <button className="button button-outline" onClick={resource.reload} disabled={resource.loading} aria-busy={resource.loading}>
      <RefreshCw size={16} className={resource.loading ? "spin" : ""} />
      Làm mới
    </button>
  );
}
function parseObject(value, label) {
  const parsed = JSON.parse(value || "{}");
  if (!parsed || Array.isArray(parsed) || typeof parsed !== "object")
    throw new Error(`${label} phải là một đối tượng JSON.`);
  return parsed;
}

function Dashboard() {
  const { catalog } = useApp();
  const productById = new Map(catalog.products.map(product => [product._id, product]));
  const [year, setYear] = useState(reportYear);
  const finance = useResource("/admin/finance", { year });
  const summary = useResource("/admin/analytics/dashboard-summary");
  const stock = useResource("/admin/analytics/low-stock-items");
  const data = summary.data?.data;
  return (
    <>
      <div className="panel-title">
        <h2>Tổng quan cửa hàng</h2>
        <Refresh resource={{ loading: summary.loading || finance.loading || stock.loading, reload: () => { summary.reload(); finance.reload(); stock.reload(); } }} />
      </div>
      <ResourceState resource={summary}>
        {data && (
            <div className="stat-strip">
              {[
                ["Doanh thu đã hoàn tất", currency(data.total_revenue)],
                ["Đơn đã giao & thanh toán", data.successful_orders],
                ["Sản phẩm đang bán", data.total_products],
              ].map(([label, value]) => (
                <div key={label}>
                  <span>{label}</span>
                  <strong>{value}</strong>
                </div>
              ))}
            </div>
        )}
      </ResourceState>
      <div className="admin-charts-grid">
        <section className="surface-panel admin-chart-panel revenue-panel">
          <div className="panel-title">
            <h2>Doanh thu theo tháng</h2>
            <select aria-label="Năm biểu đồ doanh thu" value={year} onChange={event => setYear(Number(event.target.value))}>
              {Array.from({ length: 8 }, (_, i) => reportYear + 1 - i).map(value => <option key={value} value={value}>{value}</option>)}
            </select>
          </div>
          <ResourceState resource={finance}>
            {finance.data?.data && (
              <>
                <p className="chart-total">
                  Tổng năm {year}: <strong>{currency(finance.data.data.totals.revenue)}</strong>
                </p>
                <RevenueChart months={finance.data.data.months} year={year} />
              </>
            )}
          </ResourceState>
        </section>
        <section className="surface-panel admin-chart-panel order-status-panel">
          <div className="panel-title">
            <h2>Trạng thái đơn hàng</h2>
          </div>
          {data ? (
            <OrderStatusChart breakdown={data.shipping_status_breakdown} />
          ) : (
            <p className="chart-empty">Đang tải dữ liệu đơn hàng...</p>
          )}
        </section>
      </div>
      <section className="surface-panel">
        <div className="panel-title">
          <h2>Linh kiện sắp hết hàng</h2>
          <Link className="text-link" to="/quan-tri/san-pham">
            Quản lý kho
          </Link>
        </div>
        <ResourceState
          resource={stock}
          empty={!stock.data?.data?.length}
          emptyTitle="Kho chưa có cảnh báo"
          emptyDescription="Các sản phẩm còn dưới 5 đơn vị sẽ xuất hiện ở đây."
        >
          <Table headings={["Sản phẩm", "SKU", "Tồn kho", "Giá"]}>
            {stock.data?.data.map((p) => (
              <tr key={p._id}>
                <td><div className="admin-product-cell"><span className="admin-product-thumb"><ProductPhoto product={{ ...productById.get(p._id), ...p }} /></span><span>{p.name}</span></div></td>
                <td>{p.sku}</td>
                <td>{p.stock_quantity}</td>
                <td>{currency(p.best_price)}</td>
              </tr>
            ))}
          </Table>
        </ResourceState>
      </section>
    </>
  );
}

function ProductEditor({ product, onClose, onSaved }) {
  const { catalog } = useApp();
  const editing = Boolean(product);
  const [form, setForm] = useState({
    name: product?.name || "",
    slug: product?.slug || "",
    sku: product?.sku || "",
    brand: product?.brand || "",
    category_slug: product?.category_slug || catalog.categories[0]?.slug || "",
    best_price: product?.best_price ?? 0,
    stock_quantity: product?.stock_quantity ?? 0,
    warranty_months: product?.specs?.warranty_months ?? "",
    description: product?.description || "",
    images: product?.images?.join("\n") || "",
    specs: JSON.stringify(product?.specs || {}, null, 2),
  });
  const mutation = useMutation();
  const [validation, setValidation] = useState("");
  const change = (key) => (e) => setForm({ ...form, [key]: e.target.value });
  const upload=useMutation();
  async function uploadPhoto(e) {
    const file=e.target.files?.[0]; e.target.value=""; if(!file)return;
    const data=new FormData();data.append("file",file);
    const r=await upload.run(()=>api.post("/admin/product-images",data,{headers:{"Content-Type":undefined}}));
    if(r.ok)setForm(current=>({...current,images:[current.images.trim(),r.data.url].filter(Boolean).join("\n")}));
  }
  async function submit(e) {
    e.preventDefault();
    setValidation("");
    let payload;
    try {
      const price = Number(form.best_price),
        stock = Number(form.stock_quantity);
      if (
        !Number.isSafeInteger(price) ||
        price < 0 ||
        !Number.isInteger(stock) ||
        stock < 0 ||
        stock > 2147483647
      )
        throw new Error(
          "Giá và tồn kho cần là số nguyên không âm trong giới hạn cho phép.",
        );
      payload = {
        name: form.name.trim(),
        brand: form.brand.trim(),
        best_price: price,
        stock_quantity: stock,
        description: form.description.trim(),
        images: form.images
          .split("\n")
          .map((v) => v.trim())
          .filter(Boolean),
        specs: parseObject(form.specs, "Thông số"),
      };
      if (form.warranty_months === "") delete payload.specs.warranty_months;
      else {
        const months = Number(form.warranty_months);
        if (!Number.isInteger(months) || months < 1 || months > 120) throw new Error("Thời hạn bảo hành cần từ 1 đến 120 tháng.");
        payload.specs.warranty_months = months;
      }
      if (!editing)
        payload = {
          ...payload,
          sku: form.sku.trim(),
          slug: form.slug.trim(),
          category_slug: form.category_slug,
        };
    } catch (error) {
      setValidation(
        error instanceof SyntaxError
          ? "Thông số JSON chưa đúng định dạng."
          : error.message,
      );
      return;
    }
    const response = await mutation.run(() =>
      editing
        ? api.put(`/products/admin/${product._id}`, payload)
        : api.post("/products/admin/create", payload),
    );
    if (response.ok) onSaved();
  }
  return (
    <Dialog
      title={editing ? "Chỉnh sửa sản phẩm" : "Thêm sản phẩm"}
      onClose={onClose}
      wide
    >
      <form className="stack-form admin-editor" onSubmit={submit}>
        <fieldset disabled={mutation.busy || upload.busy}>
          <div className="form-grid">
            <Field
              id="admin-product-name"
              label="Tên sản phẩm"
              required
              maxLength={300}
              value={form.name}
              onChange={change("name")}
            />
            <Field
              id="admin-product-brand"
              label="Thương hiệu"
              required
              maxLength={100}
              value={form.brand}
              onChange={change("brand")}
            />
            <Field
              id="admin-product-sku"
              label="Mã hàng SKU"
              disabled={editing}
              required
              maxLength={100}
              value={form.sku}
              onChange={change("sku")}
            />
            <Field
              id="admin-product-slug"
              label="Đường dẫn sản phẩm"
              disabled={editing}
              required
              pattern="[a-z0-9]+(-[a-z0-9]+)*"
              maxLength={250}
              value={form.slug}
              onChange={change("slug")}
            />
            <Field id="admin-product-category" label="Danh mục">
              <select
                id="admin-product-category"
                disabled={editing}
                value={form.category_slug}
                onChange={change("category_slug")}
              >
                {catalog.categories.map((c) => (
                  <option key={c._id} value={c.slug}>
                    {categoryNames[c.slug] || c.name}
                  </option>
                ))}
              </select>
            </Field>
            <Field
              id="admin-product-price"
              label="Giá bán (đồng)"
              type="number"
              min={0}
              max={Number.MAX_SAFE_INTEGER}
              step={1}
              required
              value={form.best_price}
              onChange={change("best_price")}
            />
            <Field
              id="admin-product-stock"
              label="Tồn kho"
              type="number"
              min={0}
              max={2147483647}
              step={1}
              required
              value={form.stock_quantity}
              onChange={change("stock_quantity")}
            />
            <Field id="admin-product-warranty" label="Bảo hành (tháng, để trống dùng mức mặc định PCMaker theo nhóm)" type="number" min={1} max={120} step={1}
              value={form.warranty_months} onChange={change("warranty_months")} />
          </div>
          <Field id="admin-product-description" label="Mô tả">
            <textarea
              id="admin-product-description"
              rows={2}
              value={form.description}
              onChange={change("description")}
            />
          </Field>
          <Field id="admin-product-images" label="URL ảnh (mỗi dòng một ảnh)">
            <textarea
              id="admin-product-images"
              rows={2}
              value={form.images}
              onChange={change("images")}
            />
          </Field>
          <Field id="admin-upload-image" label="Tải ảnh linh kiện từ máy"><input id="admin-upload-image" type="file" accept="image/jpeg,image/png,image/webp" onChange={uploadPhoto}/></Field>
          <small>JPG, PNG hoặc WebP, tối đa 5 MB. Ảnh sẽ xuất hiện sau khi lưu sản phẩm. Dòng đầu là ảnh đại diện.</small>
          {upload.busy && <Notice>Đang tải ảnh…</Notice>}{upload.error && <Notice kind="error">{upload.error}</Notice>}
          <div className="admin-photo-preview">{form.images.split("\n").map(v=>v.trim()).filter(Boolean).map((url,i)=><div key={`${url}-${i}`}><img src={imageUrl(url)} alt={`Ảnh linh kiện ${i+1}`}/><button type="button" className="text-button" onClick={()=>setForm({...form,images:form.images.split("\n").filter((_,j)=>j!==i).join("\n")})}>Bỏ ảnh {i+1}</button></div>)}</div>
          <Field id="admin-product-specs" label="Thông số linh kiện (JSON)">
            <textarea
              id="admin-product-specs"
              className="code-input"
              rows={6}
              value={form.specs}
              onChange={change("specs")}
            />
          </Field>
          <small>
            Ví dụ RAM:{" "}
            {JSON.stringify({ memory_type: "DDR4", bus_speed_mhz: 3200 })}. Danh
            sách hỗ trợ dùng mảng chuỗi.
          </small>
          {(validation || mutation.error) && (
            <Notice kind="error">{validation || mutation.error}</Notice>
          )}
          <div className="dialog-actions">
            <button
              type="button"
              className="button button-outline"
              onClick={onClose}
            >
              Hủy
            </button>
            <button className="button button-primary">
              {mutation.busy ? "Đang lưu…" : "Lưu sản phẩm"}
            </button>
          </div>
        </fieldset>
      </form>
    </Dialog>
  );
}
function Products() {
  const { refreshCatalog, notify, catalog } = useApp();
  const [brand,setBrand]=useState("");
  const [category,setCategory]=useState("");
  const filters=useResource("/products/admin/filters");
  const brands=filters.data?.data?.brands || [...new Set(catalog.products.map(p=>p.brand).filter(Boolean))].sort((a,b)=>a.localeCompare(b,"vi"));
  const filterCategories=filters.data?.data?.categories || catalog.categories;
  const [editor, setEditor] = useState(null);
  const [importing, setImporting] = useState(false);
  const [deleting, setDeleting] = useState(null);
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const mutation = useMutation();
  const resource = useResource("/products/", {
    limit: 15,
    page,
    search: search || undefined,
    brand: brand || undefined,
    category_slug: category || undefined,
    in_stock_only: false,
  });
  const rows = resource.data?.data || [];
  const visible = rows;
  function saved() {
    setEditor(null);
    resource.reload();
    filters.reload();
    refreshCatalog();
    notify("Đã lưu sản phẩm.");
  }
  async function remove() {
    const response = await mutation.run(() =>
      api.delete(`/products/admin/${deleting._id}`),
    );
    if (response.ok) {
      setDeleting(null);
      resource.reload();
      refreshCatalog();
      notify("Đã ngừng kinh doanh sản phẩm.");
    }
  }
  return (
    <>
      <div className="panel-title">
        <h2>Sản phẩm & tồn kho</h2>
        <div className="management-actions">
        <button className="button button-outline" onClick={() => setImporting(true)}><FileSpreadsheet size={17} />Nhập từ Excel</button>
        <button
          className="button button-primary"
          onClick={() => setEditor({ product: null })}
        >
          <Plus size={16} />
          Thêm sản phẩm
        </button>
        </div>
      </div>
      <div className="admin-product-filters">
        <Field id="admin-filter-brand" label="Thương hiệu"><select id="admin-filter-brand" value={brand} onChange={e=>{setBrand(e.target.value);setPage(1);}}><option value="">Tất cả thương hiệu</option>{brands.map(b=><option key={b} value={b}>{b}</option>)}</select></Field>
        <Field id="admin-filter-category" label="Danh mục"><select id="admin-filter-category" value={category} onChange={e=>{setCategory(e.target.value);setPage(1);}}><option value="">Tất cả danh mục</option>{filterCategories.map(c=><option key={c._id} value={c.slug}>{categoryNames[c.slug] || c.name}</option>)}</select></Field>
        <button className="button button-outline" disabled={!brand && !category && !search} onClick={()=>{setBrand("");setCategory("");setSearch("");setPage(1);}}>Xóa bộ lọc</button>
      </div>
      <input
        aria-label="Tìm sản phẩm quản trị"
        placeholder="Tìm tên hoặc mã hàng…"
        value={search}
        onChange={(e) => {
          setSearch(e.target.value);
          setPage(1);
        }}
      />
      <ResourceState
        resource={resource}
        empty={!rows.length}
        emptyTitle="Chưa có sản phẩm phù hợp"
      >
        <Table
          headings={["Sản phẩm", "Danh mục", "Giá", "Tồn kho", "Thao tác"]}
        >
          {visible.map((p) => (
            <tr key={p._id}>
              <td>
                <div className="admin-product-cell">
                <span className="admin-product-thumb"><ProductPhoto product={p} /></span>
                <div>
                <strong>{productName(p)}</strong>
                <small>{p.sku}</small>
                </div>
                </div>
              </td>
              <td>{categoryNames[p.category_slug] || p.category_slug}</td>
              <td>{currency(p.best_price)}</td>
              <td>{p.stock_quantity}</td>
              <td>
                <div className="row-actions">
                  <button
                    className="icon-button"
                    aria-label={`Sửa ${p.sku}`}
                    onClick={() => setEditor({ product: p })}
                  >
                    <Pencil size={16} />
                  </button>
                  <button
                    className="icon-button"
                    aria-label={`Ngừng kinh doanh ${p.sku}`}
                    onClick={() => {
                      setDeleting(p);
                      mutation.clearError();
                    }}
                  >
                    <Trash2 size={16} />
                  </button>
                </div>
              </td>
            </tr>
          ))}
        </Table>
        <div className="pagination">
          <button
            className="button button-outline"
            disabled={page === 1}
            onClick={() => setPage((v) => v - 1)}
          >
            Trước
          </button>
          <span>
            Trang {page} / {Math.max(1, resource.data?.pages || 1)}
          </span>
          <button
            className="button button-outline"
            disabled={page >= (resource.data?.pages || 1)}
            onClick={() => setPage((v) => v + 1)}
          >
            Sau
          </button>
        </div>
      </ResourceState>
      {importing && <AdminProductImport onClose={() => setImporting(false)} onImported={result => {
        setImporting(false); resource.reload(); filters.reload(); refreshCatalog();
        notify(`Đã thêm ${result.created} sản phẩm, bỏ qua ${result.skipped} mã đã có.`);
      }} />}
      {editor && (
        <ProductEditor
          product={editor.product}
          onClose={() => setEditor(null)}
          onSaved={saved}
        />
      )}{" "}
      {deleting && (
        <Dialog
          title="Ngừng kinh doanh sản phẩm?"
          onClose={() => setDeleting(null)}
        >
          <p className="dialog-description">
            {deleting.name}. Lịch sử đơn hàng vẫn được giữ.
          </p>
          {mutation.error && <Notice kind="error">{mutation.error}</Notice>}
          <div className="dialog-actions">
            <button
              className="button button-outline"
              onClick={() => setDeleting(null)}
            >
              Giữ lại
            </button>
            <button
              className="button button-primary"
              disabled={mutation.busy}
              onClick={remove}
            >
              Ngừng kinh doanh
            </button>
          </div>
        </Dialog>
      )}
    </>
  );
}

function CategoryEditor({ category, onClose, onSaved }) {
  const [form, setForm] = useState({
    name: category?.name || "",
    slug: category?.slug || "",
    description: category?.description || "",
    required_in_build: category?.required_in_build ?? false,
    spec_template: JSON.stringify(category?.spec_template || [], null, 2),
  });
  const mutation = useMutation();
  const [validation, setValidation] = useState("");
  const change = (key) => (e) => setForm({ ...form, [key]: e.target.value });
  async function submit(e) {
    e.preventDefault();
    setValidation("");
    let payload;
    try {
      const definitions = JSON.parse(form.spec_template);
      if (!Array.isArray(definitions))
        throw new Error("Mẫu thông số phải là một mảng JSON.");
      payload = {
        ...form,
        spec_template: definitions,
      };
    } catch (error) {
      setValidation(
        error instanceof SyntaxError
          ? "Mẫu thông số JSON chưa đúng."
          : error.message,
      );
      return;
    }
    const response = await mutation.run(() =>
      category
        ? api.put(`/categories/admin/${category._id}`, payload)
        : api.post("/categories/admin/create", payload),
    );
    if (response.ok) onSaved();
  }
  return (
    <Dialog
      title={category ? "Chỉnh sửa danh mục" : "Thêm danh mục"}
      onClose={onClose}
      wide
    >
      <form className="stack-form admin-editor" onSubmit={submit}>
        <fieldset disabled={mutation.busy}>
          <div className="form-grid">
            <Field
              id="category-name"
              label="Tên danh mục"
              required
              maxLength={200}
              value={form.name}
              onChange={change("name")}
            />
            <Field
              id="category-slug"
              label="Mã danh mục"
              required
              pattern="[a-z0-9]+(-[a-z0-9]+)*"
              value={form.slug}
              onChange={change("slug")}
            />
          </div>
          <Field id="category-description" label="Mô tả">
            <textarea
              id="category-description"
              value={form.description}
              onChange={change("description")}
            />
          </Field>
          <label className="checkbox-label">
            <input type="checkbox" checked={form.required_in_build}
              onChange={(event) => setForm({ ...form, required_in_build: event.target.checked })} />
            Bắt buộc trong cấu hình PC
          </label>
          <Field id="category-template" label="Mẫu thông số (mảng JSON)">
            <textarea
              id="category-template"
              className="code-input"
              rows={6}
              value={form.spec_template}
              onChange={change("spec_template")}
            />
          </Field>
          <small>
            Mỗi thông số cần key, label và type. Ví dụ:{" "}
            {JSON.stringify([
              { key: "memory_type", label: "Chuẩn RAM", type: "string" },
            ])}
            .
          </small>
          {(validation || mutation.error) && (
            <Notice kind="error">{validation || mutation.error}</Notice>
          )}
          <button className="button button-primary">Lưu danh mục</button>
        </fieldset>
      </form>
    </Dialog>
  );
}
function Categories() {
  const resource = useResource("/categories/admin/all");
  const { refreshCatalog, notify } = useApp();
  const mutation = useMutation();
  const [editor, setEditor] = useState(null);
  const [deleting, setDeleting] = useState(null);
  function saved() {
    setEditor(null);
    resource.reload();
    refreshCatalog();
    notify("Đã lưu danh mục.");
  }
  async function remove() {
    const response = await mutation.run(() =>
      api.delete(`/categories/admin/${deleting._id}`),
    );
    if (response.ok) {
      setDeleting(null);
      resource.reload();
      refreshCatalog();
      notify("Đã xóa danh mục.");
    }
  }
  return (
    <>
      <div className="panel-title">
        <h2>Danh mục linh kiện</h2>
        <button
          className="button button-primary"
          onClick={() => setEditor({ category: null })}
        >
          <Plus size={16} />
          Thêm danh mục
        </button>
      </div>
      <ResourceState
        resource={resource}
        empty={!resource.data?.data?.length}
        emptyTitle="Chưa có danh mục"
      >
        <Table
          headings={[
            "Danh mục",
            "Mã",
            "Bắt buộc build",
            "Cho phép nhiều",
            "Thao tác",
          ]}
        >
          {resource.data?.data.map((c) => (
            <tr key={c._id}>
              <td>
                {categoryNames[c.slug] || c.name}
                {!c.is_active && <small>Đã tắt</small>}
              </td>
              <td>{c.slug}</td>
              <td>{c.required_in_build ? "Có" : "Không"}</td>
              <td>{c.allow_multiple ? "Có" : "Không"}</td>
              <td>
                <div className="row-actions">
                  <button
                    className="icon-button"
                    aria-label={`Sửa danh mục ${c.slug}`}
                    onClick={() => setEditor({ category: c })}
                  >
                    <Pencil size={16} />
                  </button>
                  <button
                    className="icon-button"
                    aria-label={`Xóa danh mục ${c.slug}`}
                    onClick={() => {
                      setDeleting(c);
                      mutation.clearError();
                    }}
                  >
                    <Trash2 size={16} />
                  </button>
                </div>
              </td>
            </tr>
          ))}
        </Table>
      </ResourceState>
      {editor && (
        <CategoryEditor
          category={editor.category}
          onClose={() => setEditor(null)}
          onSaved={saved}
        />
      )}{" "}
      {deleting && (
        <Dialog title="Xóa danh mục?" onClose={() => setDeleting(null)}>
          <p className="dialog-description">
            {deleting.name}. Chỉ danh mục chưa có sản phẩm mới có thể xóa.
          </p>
          {mutation.error && <Notice kind="error">{mutation.error}</Notice>}
          <div className="dialog-actions">
            <button
              className="button button-outline"
              onClick={() => setDeleting(null)}
            >
              Giữ lại
            </button>
            <button
              className="button button-primary"
              disabled={mutation.busy}
              onClick={remove}
            >
              Xóa danh mục
            </button>
          </div>
        </Dialog>
      )}
    </>
  );
}

function AdminOrders() {
  const resource = useResource("/orders/admin/all",null,{refreshOnFocus:true,pollMs:30000});
  const [selected, setSelected] = useState(null);
  const [status, setStatus] = useState("");
  const { notify, refreshCatalog } = useApp();
  const currentOrder = resource.data?.data?.find(o=>o._id===selected?._id) || selected;
  const rows = (resource.data?.data || []).filter(
    (order) => !status || order.shipping_status === status,
  );
  return (
    <>
      <div className="panel-title">
        <h2>Đơn hàng cửa hàng</h2>
        <button className="button button-outline" onClick={resource.reload}><RefreshCw size={16}/>Làm mới</button>
      </div>
      <select
        aria-label="Lọc trạng thái đơn hàng"
        value={status}
        onChange={(e) => setStatus(e.target.value)}
      >
        <option value="">Tất cả trạng thái</option>
        {Object.keys(shippingTransitions).map((key) => (
          <option key={key} value={key}>
            {statusNames[key]}
          </option>
        ))}
      </select>
      <ResourceState
        resource={resource}
        empty={!rows.length}
        emptyTitle="Chưa có đơn hàng phù hợp"
      >
        <Table
          headings={[
            "Mã đơn",
            "Người nhận",
            "Tổng tiền",
            "Giao hàng",
            "Thanh toán",
            "Thao tác",
          ]}
        >
          {rows.map((order) => (
            <tr key={order._id}>
              <td>
                <strong>{order.order_code}</strong>
                <small>{date(order.created_at)}</small>
              </td>
              <td>{order.shipping_address?.full_name}</td>
              <td>{currency(order.total_amount)}</td>
              <td>
                <Status value={order.shipping_status} />
              </td>
              <td>
                <Status value={order.payment_status} />
              </td>
              <td>
                <button
                  className="text-button"
                  onClick={() => setSelected(order)}
                >
                  Xem & xử lý
                </button>
              </td>
            </tr>
          ))}
        </Table>
      </ResourceState>
      {selected && (
        <Dialog title="Xử lý đơn hàng" wide onClose={() => setSelected(null)}>
          <div className="admin-order-modal">
            <OrderDetails order={currentOrder} onRefresh={resource.reload} />
            <OrderStatusActions
              key={`${currentOrder._id}-${currentOrder.shipping_status}-${currentOrder.payment_status}`}
              order={currentOrder}
              onSaved={(message) => {
                setSelected(null);
                resource.reload();
                refreshCatalog();
                notify(message);
              }}
            />
          </div>
        </Dialog>
      )}
    </>
  );
}

function AdminPayments() {
  const resource = useResource("/payments/admin/all", null, { refreshOnFocus: true, pollMs: 30000, keepPreviousData: true });
  const mutation = useMutation();
  const { notify } = useApp();
  const [selected, setSelected] = useState(null);
  const [transaction, setTransaction] = useState("");
  const [confirmedReceived, setConfirmedReceived] = useState(false);
  const payment = selected ? resource.data?.data?.find(p => p._id === selected._id) || selected : null;
  const isCOD = payment?.payment_method === "COD";
  async function submit(e) {
    e.preventDefault();
    if (!payment?.can_confirm || !confirmedReceived) return;
    const response = await mutation.run(() =>
      api.post("/payments/confirm-callback", {
        order_code: payment.order_code,
        payment_method: payment.payment_method,
        transaction_id: transaction.trim() || null,
        confirmed_received: confirmedReceived,
      }),
    );
    if (response.ok) {
      setSelected(null);
      setTransaction("");
      setConfirmedReceived(false);
      resource.reload();
      notify(`Đã ghi nhận tiền. Phiếu thu ${response.data.data.receipt_code}.`);
    }
  }
  return (
    <>
      <div className="panel-title">
        <h2>Thanh toán</h2>
        <Refresh resource={resource} />
      </div>
      <Notice>
        Chỉ xác nhận sau khi đối chiếu tiền mặt đã thu hoặc giao dịch ngân hàng
        đúng số tiền và nội dung của đơn. Quét QR không tự xác nhận thanh toán.
      </Notice>
      <ResourceState
        resource={resource}
        empty={!resource.data?.data?.length}
        emptyTitle="Chưa có thanh toán"
      >
        <Table
          headings={[
            "Mã đơn",
            "Phương thức",
            "Số tiền",
            "Giao hàng",
            "Thanh toán",
            "Thao tác",
          ]}
        >
          {resource.data?.data.map((p) => (
            <tr key={p._id}>
              <td><strong>{p.order_code}</strong><small>{p.receipt_code}</small></td>
              <td>{paymentNames[p.payment_method] || p.payment_method}</td>
              <td>{currency(p.amount)}</td>
              <td><Status value={p.shipping_status} /></td>
              <td>
                <Status value={p.status} label={p.status === "pending" ? "Chờ thanh toán" : undefined} />
              </td>
              <td>
                {p.status === "completed" ? <span className="muted small">Đã ghi nhận</span> : p.can_confirm ? <button
                  className="text-button"
                  onClick={() => {
                    setSelected(p);
                    setTransaction("");
                    setConfirmedReceived(false);
                    mutation.clearError();
                  }}
                >
                  Xác nhận nhận tiền
                </button> : <span className="muted small" title={p.confirmation_block_reason}>{p.status === "pending" && p.payment_method === "COD" && p.shipping_status !== "delivered" ? "Chờ giao thành công" : p.confirmation_block_reason || "Chưa thể xác nhận"}</span>}
              </td>
            </tr>
          ))}
        </Table>
      </ResourceState>
      {payment && (
        <Dialog
          title="Xác nhận đã nhận tiền"
          onClose={() => setSelected(null)}
        >
          <p className="dialog-description">
            {payment.order_code} · {currency(payment.amount)}
          </p>
          <form className="stack-form" onSubmit={submit}>
            <Field
              id="payment-receipt"
              label="Mã phiếu thu PCMaker (tự động)"
              readOnly
              value={payment.receipt_code || "Đang tải…"}
            />
            <p className="muted small">Mã phiếu thu do PCMaker cấp, không phải mã giao dịch ngân hàng.</p>
            {isCOD ? <Notice>Không cần nhập mã giao dịch ngân hàng cho tiền mặt. Chỉ ghi nhận sau khi giao thành công và đã đối soát tiền thu.</Notice> : <>
              <Field id="payment-reference" label="Nội dung chuyển khoản của đơn" readOnly value={payment.payment_reference || "Đơn cũ chưa lưu nội dung chuyển khoản"} />
              <Field
                id="payment-transaction"
                label="Mã giao dịch ngân hàng (nếu có)"
                placeholder="Có thể để trống nếu không có mã ngân hàng"
                maxLength={150}
                autoComplete="off"
                value={transaction}
                onChange={(e) => setTransaction(e.target.value)}
              />
              <p className="muted small">Lấy mã này từ lịch sử giao dịch nhận tiền. Nội dung chuyển khoản ở trên không phải mã ngân hàng; PCMaker chưa tự xác minh tiền đã về.</p>
            </>}
            {!payment.can_confirm && <Notice kind="error">{payment.confirmation_block_reason || "Đang kiểm tra điều kiện xác nhận…"}</Notice>}
            <label className="payment-confirm-check">
              <input type="checkbox" required checked={confirmedReceived} disabled={mutation.busy || !payment.can_confirm} onChange={e => setConfirmedReceived(e.target.checked)} />
              <span>Tôi đã đối soát và nhận đủ <strong>{currency(payment.amount)}</strong> cho đúng đơn hàng này.</span>
            </label>
            {mutation.error && <Notice kind="error">{mutation.error}</Notice>}
            <button className="button button-primary" disabled={mutation.busy || !payment.can_confirm || !confirmedReceived}>
              {mutation.busy ? "Đang ghi nhận…" : "Xác nhận đã nhận tiền"}
            </button>
          </form>
        </Dialog>
      )}
    </>
  );
}

const tabs = [
  ["", "Tổng quan", LayoutDashboard],
  ["san-pham", "Sản phẩm", Cpu],
  ["danh-muc", "Danh mục", Layers],
  ["pc-build-san", "PC build sẵn", Cpu],
  ["don-hang", "Đơn hàng", Package],
  ["dieu-phoi", "Điều phối", Truck],
  ["kho", "Nhập / xuất kho", Package],
  ["doanh-thu", "Doanh thu", CreditCard],
  ["nguoi-dung", "Tài khoản & nhân sự", Layers],
  ["thanh-toan", "Thanh toán", CreditCard],
  ["bao-hanh", "Bảo hành", ShieldCheck],
  ["nhat-ky-gia", "Nhật ký giá", Activity],
];
export default function Admin() {
  const {user,logout}=useApp(); const staff=user.role==="employee";
  const location=useLocation();
  const content = useRef(null);
  const { reduced } = useMotionPreference();
  useEffect(() => {
    if (reduced || !content.current?.animate) return;
    const animation = content.current.animate(
      [{ opacity: 0.4, transform: "translateY(8px)" }, { opacity: 1, transform: "none" }],
      { duration: 240, easing: "cubic-bezier(0.16, 1, 0.3, 1)" },
    );
    return () => animation.cancel();
  }, [location.pathname, reduced]);
  if(staff && !["/quan-tri/don-hang","/quan-tri/dieu-phoi","/quan-tri/kho"].includes(location.pathname))return <Navigate to="/quan-tri/don-hang" replace />;
  return (
    <main className="admin-workspace">
      <h1 className="sr-only">Quản trị PCMaker</h1>
      <header className="admin-topbar">
        <Link className="admin-logo" to="/quan-tri">PCMaker<span> / Quản trị</span></Link>
        <div className="management-actions"><span className="admin-user">{user.full_name}</span><Link className="button button-outline" to="/"><ExternalLink size={16}/>Cửa hàng</Link><button className="button button-outline" onClick={logout}><LogOut size={16}/>Đăng xuất</button></div>
      </header>
      <div className="admin-layout">
        <aside className="admin-sidebar">
          <nav aria-label="Quản trị">
            {tabs.filter(([path])=>!staff || ["don-hang","dieu-phoi","kho"].includes(path)).map(([path, label, Icon]) => (
              <NavLink end to={`/quan-tri${path ? "/" + path : ""}`} key={path}>
                <Icon size={18} />
                {label}
              </NavLink>
            ))}
          </nav>
          <Link className="text-link" to="/tai-khoan">
            Tài khoản của tôi
          </Link>
        </aside>
        <div className="admin-content" ref={content}>
          <Routes>
            <Route index element={staff ? <Navigate to="/quan-tri/don-hang" replace /> : <Dashboard />} />
            <Route path="kho" element={<AdminInventory />} />
            <Route path="doanh-thu" element={<AdminFinance />} />
            <Route path="thu-chi" element={<Navigate to="/quan-tri/doanh-thu" replace />} />
            <Route path="nguoi-dung" element={staff ? <Navigate to="/quan-tri/don-hang" replace /> : <AdminPeople />} />
            <Route path="san-pham" element={<Products />} />
            <Route path="danh-muc" element={<Categories />} />
            <Route path="pc-build-san" element={<AdminPrebuilts />} />
            <Route path="don-hang" element={<AdminOrders />} />
            <Route path="dieu-phoi" element={<AdminDispatch />} />
            <Route path="thanh-toan" element={<AdminPayments />} />
            <Route path="bao-hanh" element={<AdminWarrantyPage />} />
            <Route path="nhat-ky-gia" element={<AdminPriceUpdates />} />
            <Route path="*" element={<Navigate to="/quan-tri" replace />} />
          </Routes>
        </div>
      </div>
    </main>
  );
}
