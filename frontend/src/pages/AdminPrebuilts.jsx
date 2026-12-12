import { useEffect, useState } from "react";
import { Plus, Pencil, EyeOff, RefreshCw } from "lucide-react";
import { api, errorMessage, fetchCatalog } from "../lib/api";
import { useApp } from "../lib/app-context";
import { useMutation, useResource } from "../lib/resources";
import { currency, productName } from "../lib/format";
import { Dialog, Loading, Notice } from "../components/UI";
import { Field, ResourceState, Status } from "../components/CommerceUI";
import { designCategories } from "../lib/figma";

function Editor({ entry, onClose, onSaved }) {
  const [data, setData] = useState(
    entry
      ? {
          ...entry,
          items: entry.items.map((p) => ({
            product_id: p._id,
            quantity: p.quantity,
          })),
        }
      : {
          name: "",
          slug: "",
          tag: "GAMING",
          description: "",
          tone: "purple",
          image_url: "",
          is_active: true,
          items: [],
        },
  );
  const [catalog, setCatalog] = useState(null),
    [loadError, setLoadError] = useState("");
  const mutation = useMutation();
  const { notify } = useApp();
  useEffect(() => {
    const c = new AbortController();
    fetchCatalog(c.signal, false)
      .then((d) => {
        if (!c.signal.aborted) {
          const missing = (entry?.items || []).filter(
            (p) => !d.products.some((live) => live._id === p._id),
          );
          setCatalog({ ...d, products: [...d.products, ...missing] });
        }
      })
      .catch((e) => {
        if (!c.signal.aborted) setLoadError(errorMessage(e));
      });
    return () => c.abort();
  }, [entry]);
  function field(key) {
    return (e) => setData((d) => ({ ...d, [key]: e.target.value }));
  }
  async function submit(e) {
    e.preventDefault();
    const {
      name,
      slug,
      tag,
      description,
      tone,
      image_url,
      is_active,
      items,
    } = data;
    const body = {
      name: name.trim(),
      slug,
      tag: tag.trim(),
      description: description || null,
      tone,
      image_url: image_url || null,
      is_active,
      items,
    };
    const response = await mutation.run(() =>
      entry
        ? api.put(`/prebuilts/admin/${entry.slug}`, body)
        : api.post("/prebuilts/admin/create", body),
    );
    if (response.ok) {
      notify("Đã lưu cấu hình PC build sẵn.");
      onSaved();
    }
  }
  function choose(category, id) {
    setData((d) => ({
      ...d,
      items: [
        ...d.items.filter(
          (item) =>
            catalog.products.find((p) => p._id === item.product_id)
              ?.category_slug !== category,
        ),
        ...(id ? [{ product_id: id, quantity: 1 }] : []),
      ],
    }));
  }
  return (
    <Dialog
      title={entry ? "Sửa PC build sẵn" : "Thêm PC build sẵn"}
      onClose={onClose}
      wide
    >
      {loadError ? (
        <Notice kind="error">{loadError}</Notice>
      ) : !catalog ? (
        <Loading />
      ) : (
        <form onSubmit={submit} className="stack-form admin-editor">
          <fieldset disabled={mutation.busy}>
            <div className="form-grid">
              <Field
                id="bundle-name"
                label="Tên cấu hình"
                required
                maxLength={200}
                value={data.name}
                onChange={field("name")}
              />
              <Field
                id="bundle-slug"
                label="Đường dẫn"
                required
                pattern="[a-z0-9]+(-[a-z0-9]+)*"
                maxLength={150}
                disabled={Boolean(entry)}
                value={data.slug}
                onChange={field("slug")}
              />
              <Field
                id="bundle-tag"
                label="Nhãn nhu cầu"
                required
                maxLength={100}
                value={data.tag}
                onChange={field("tag")}
              />
              <Field id="bundle-tone" label="Màu minh họa">
                <select
                  id="bundle-tone"
                  value={data.tone}
                  onChange={field("tone")}
                >
                  <option value="purple">Tím</option>
                  <option value="green">Xanh lá</option>
                  <option value="blue">Xanh dương</option>
                  <option value="orange">Cam</option>
                </select>
              </Field>
            </div>
            <Field id="bundle-description" label="Mô tả">
              <textarea
                id="bundle-description"
                maxLength={2000}
                rows={2}
                value={data.description || ""}
                onChange={field("description")}
              />
            </Field>
            <Field
              id="bundle-image"
              label="URL ảnh minh họa (tùy chọn)"
              type="text"
              maxLength={2048}
              value={data.image_url || ""}
              onChange={field("image_url")}
            />
            <p className="muted small">Có thể dùng URL ảnh hoặc đường dẫn ảnh trong PCMaker. Để trống để dùng ảnh case. Ảnh AI sẽ được thay bằng ảnh case nếu linh kiện trong cấu hình thay đổi.</p>
            <div className="form-grid">
              <label className="checkbox-label">
                <input
                  type="checkbox"
                  checked={data.is_active}
                  onChange={(e) =>
                    setData({ ...data, is_active: e.target.checked })
                  }
                />
                Hiển thị trên cửa hàng
              </label>
            </div>
            <h3 className="form-section-title">Linh kiện trong bộ PC</h3>
            {designCategories.map((c) => {
              const part = data.items.find(
                (item) =>
                  catalog.products.find((p) => p._id === item.product_id)
                    ?.category_slug === c.slug,
              );
              const category = catalog.categories.find(
                (x) => x.slug === c.slug,
              );
              return (
                <div className="bundle-component" key={c.slug}>
                  <Field id={`bundle-${c.slug}`} label={c.name}>
                    <select
                      id={`bundle-${c.slug}`}
                      value={part?.product_id || ""}
                      onChange={(e) => choose(c.slug, e.target.value)}
                      required={category?.required_in_build}
                    >
                      <option value="">Chưa chọn</option>
                      {catalog.products
                        .filter((p) => p.category_slug === c.slug)
                        .map((p) => (
                          <option
                            key={p._id}
                            value={p._id}
                            disabled={p.is_active === false}
                          >
                            {productName(p)} — {currency(p.best_price)} · tồn{" "}
                            {p.stock_quantity}
                            {p.is_active === false ? " · Ngừng kinh doanh" : ""}
                          </option>
                        ))}
                    </select>
                  </Field>
                  {part && (
                    <Field
                      id={`bundle-${c.slug}-quantity`}
                      label={c.slug === "ram" ? "Số bộ RAM" : "Số đơn vị"}
                      type="number"
                      min={1}
                      max={category?.allow_multiple ? 2147483647 : 1}
                      step={1}
                      value={part.quantity}
                      onChange={(e) =>
                        setData((d) => ({
                          ...d,
                          items: d.items.map((item) =>
                            item.product_id === part.product_id
                              ? { ...item, quantity: Number(e.target.value) }
                              : item,
                          ),
                        }))
                      }
                    />
                  )}
                </div>
              );
            })}
            <Notice>
              Giá được cộng từ linh kiện hiện có. Cấu hình được kiểm tra tương
              thích trước khi lưu.
            </Notice>
            {mutation.error && <Notice kind="error">{mutation.error}</Notice>}
            <div className="dialog-actions">
              <button type="button" className="outline" onClick={onClose}>
                Hủy
              </button>
              <button className="primary">
                {mutation.busy ? "Đang lưu…" : "Lưu cấu hình"}
              </button>
            </div>
          </fieldset>
        </form>
      )}
    </Dialog>
  );
}
export default function AdminPrebuilts() {
  const resource = useResource("/prebuilts/admin/all"),
    mutation = useMutation();
  const [edit, setEdit] = useState(null);
  const { notify } = useApp();
  async function hide(b) {
    const r = await mutation.run(() =>
      api.delete(`/prebuilts/admin/${b.slug}`),
    );
    if (r.ok) {
      resource.reload();
      notify("Đã ẩn cấu hình. Có thể bật lại khi chỉnh sửa.");
    }
  }
  return (
    <>
      <div className="panel-title">
        <h2>PC build sẵn</h2>
        <div className="table-actions">
          <button className="outline" onClick={resource.reload}>
            <RefreshCw size={15} />
            Làm mới
          </button>
          <button className="primary" onClick={() => setEdit({ entry: null })}>
            <Plus size={16} />
            Thêm cấu hình
          </button>
        </div>
      </div>
      <ResourceState
        resource={resource}
        empty={!resource.data?.data?.length}
        emptyTitle="Chưa có cấu hình build sẵn"
      >
        <section className="panel">
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Cấu hình</th>
                  <th>Linh kiện</th>
                  <th>Giá hiện tại</th>
                  <th>Hiển thị</th>
                  <th>Tương thích</th>
                  <th>Thao tác</th>
                </tr>
              </thead>
              <tbody>
                {resource.data?.data?.map((b) => (
                  <tr key={b._id}>
                    <td>
                      <strong>{b.name}</strong>
                      <small>{b.tag}</small>
                    </td>
                    <td>{b.items.length} mã</td>
                    <td>{currency(b.total_price)}</td>
                    <td>{b.is_active ? "Đang hiện" : "Đã ẩn"}</td>
                    <td>
                      <Status value={b.compatibility.status} />
                    </td>
                    <td>
                      <div className="table-actions">
                        <button
                          className="icon-button"
                          aria-label={`Sửa ${b.name}`}
                          onClick={() => setEdit({ entry: b })}
                        >
                          <Pencil size={16} />
                        </button>
                        {b.is_active && (
                          <button
                            className="icon-button"
                            aria-label={`Ẩn ${b.name}`}
                            disabled={mutation.busy}
                            onClick={() => hide(b)}
                          >
                            <EyeOff size={16} />
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </ResourceState>
      {mutation.error && <Notice kind="error">{mutation.error}</Notice>}
      {edit && (
        <Editor
          entry={edit.entry}
          onClose={() => setEdit(null)}
          onSaved={() => {
            setEdit(null);
            resource.reload();
          }}
        />
      )}
    </>
  );
}
