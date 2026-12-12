import { useState } from "react";
import { Mail, Plus, RefreshCw, ShieldCheck } from "lucide-react";
import { api } from "../lib/api";
import { useApp } from "../lib/app-context";
import { date, useMutation, useResource } from "../lib/resources";
import { Field, ResourceState, Status } from "../components/CommerceUI";
import { ClaimDetails, WarrantyCardHeading, WarrantyFilters, WarrantyPagination } from "../components/WarrantyDetails";
import { categoryNames } from "../lib/format";
import { emailStatuses, isInternalWarrantyCode, warrantyStatuses } from "../lib/warranty";
import { Dialog, Notice } from "../components/UI";

function WarrantyEditor({ onClose, onSaved }) {
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const items = useResource("/warranties/admin/eligible-items", { search, page });
  const policies = useResource("/warranties/admin/policies");
  const [selected, setSelected] = useState(null);
  const [identifierMode, setIdentifierMode] = useState("internal");
  const [form, setForm] = useState({ serial_number: "", starts_at: "", policy_id: "standard", notes: "" });
  const [error, setError] = useState("");
  const mutation = useMutation();
  const period = useResource(selected && form.starts_at ? "/warranties/admin/coverage-preview" : null,
    { product_id: selected ? String(selected.product_id) : undefined, starts_on: form.starts_at || undefined });
  const policy = policies.data?.data?.find(entry => entry.id === form.policy_id);
  function choose(item) {
    setSelected(item);
    setIdentifierMode("internal");
    const starts = item.suggested_starts_on || "";
    setForm({ serial_number: "", starts_at: starts, policy_id: item.pc_code ? "prebuilt" : "standard", notes: "" });
    period.reload();
    setError(""); mutation.clearError();
  }
  async function submit(event) {
    event.preventDefault(); setError("");
    if (!period.data || !policy) { setError("Chờ tải thời hạn và chọn chính sách bảo hành trước khi cấp thẻ."); return; }
    const result = await mutation.run(() => api.post("/warranties/admin/create", {
      order_code: selected.order_code, product_id: String(selected.product_id),
      order_item_id: String(selected.order_item_id), unit_number: selected.next_unit_number,
      serial_number: identifierMode === "manufacturer" ? form.serial_number : undefined,
      starts_at: period.data.starts_at, expected_warranty_months: period.data.warranty_months,
      policy_id: form.policy_id, notes: form.notes.trim() || null,
    }));
    if (result.ok) onSaved(result.data.serial_number);
  }
  return <Dialog title="Cấp thẻ bảo hành" wide onClose={mutation.busy ? () => {} : onClose}>
    <p className="dialog-description">Cấp thẻ riêng cho từng linh kiện trong đơn đã giao, gồm cả linh kiện trong PC build sẵn. Mặc định dùng mã nội bộ của từng chiếc trong đơn hàng.</p>
    {!selected ? <>
      <Field id="warranty-find-order" label="Tìm đơn hàng hoặc linh kiện" type="search" maxLength={150} value={search} onChange={event => { setSearch(event.target.value); setPage(1); }} placeholder="Nhập mã đơn, mã hàng hoặc tên sản phẩm" />
      <ResourceState resource={items} empty={!items.data?.data?.length} emptyTitle="Chưa có đơn đã giao phù hợp">
        <div className="warranty-eligible-list">{items.data?.data.map(item => <button className="warranty-eligible-item" key={item.id} disabled={item.issued_count >= item.quantity} onClick={() => choose(item)}>
          <span><small className="warranty-category">{categoryNames[item.category_slug] || item.category_name || "Linh kiện"}</small><strong>{item.product_name}</strong>{item.pc_code && <small>Bộ PC {item.pc_name} · Mã bộ: {item.pc_code}</small>}<small>{item.order_code} · {item.sku}</small><small>Đã cấp {item.issued_count}/{item.quantity} thẻ{item.warranty_months ? ` · ${item.warranty_months} tháng` : " · Chưa đặt thời hạn theo sản phẩm"}</small></span><span>{item.issued_count >= item.quantity ? "Đã cấp đủ" : "Chọn"}</span>
        </button>)}</div>
      </ResourceState>
      <WarrantyPagination page={page} pages={items.data?.pages} setPage={setPage} loading={items.loading} />
    </> : <form className="stack-form" onSubmit={submit}><fieldset disabled={mutation.busy}>
      <div className="warranty-result"><small className="warranty-category">{categoryNames[selected.category_slug] || selected.category_name || "Linh kiện"}</small><strong>{selected.product_name}</strong><p>{selected.order_code} · Còn {selected.quantity - selected.issued_count} thẻ chưa cấp</p><button type="button" className="text-button" onClick={() => setSelected(null)}>Chọn sản phẩm khác</button></div>
      {selected.pc_code && <Field id="warranty-pc-code" label="Mã bộ PC (chung cho mọi linh kiện trong bộ)" readOnly value={selected.pc_code} />}
      <Field id="warranty-identifier-mode" label="Cách định danh linh kiện"><select id="warranty-identifier-mode" value={identifierMode} onChange={event => setIdentifierMode(event.target.value)}><option value="internal">Dùng mã nội bộ từ đơn hàng (tự động)</option><option value="manufacturer">Nhập serial nhà sản xuất</option></select></Field>
      {identifierMode === "internal" ? <>
        <Field id="warranty-internal-code" label="Mã nội bộ PCMaker" readOnly value={selected.next_internal_code || "Tự động lấy mã từ đơn hàng khi lưu"} />
        <small className="muted">Mỗi chiếc linh kiện có một mã riêng. Hệ thống lấy mã từ dòng đơn hàng và chốt mã còn trống khi cấp thẻ; bạn không cần serial thực tế.</small>
      </> : <Field id="warranty-serial" label="Serial nhà sản xuất trên sản phẩm" required maxLength={150} value={form.serial_number} onChange={event => setForm({ ...form, serial_number: event.target.value })} />}
      <div className="form-grid warranty-term-grid">
        <Field id="warranty-months" label="Thời hạn bảo hành (tháng)" readOnly value={period.data?.warranty_months ?? selected.warranty_months ?? ""} />
        <Field id="warranty-starts" label="Ngày bắt đầu" type="date" required max="9998-12-31" value={form.starts_at} onChange={event => setForm({ ...form, starts_at: event.target.value })} />
        <Field id="warranty-expires" label="Ngày hết hạn (tự tính)" type="date" readOnly value={period.data?.expires_on || ""} />
      </div>
      <small className="muted" role="status">{period.loading ? "Đang tính ngày hết hạn…" : "Thời hạn lấy từ linh kiện; ngày bắt đầu mặc định là ngày giao hàng. Đổi ngày bắt đầu sẽ tự tính lại ngày hết hạn."}</small>
      {period.error && <Notice kind="error">{period.error}<button type="button" className="text-button" onClick={period.reload}>Tính lại</button></Notice>}
      <section className="warranty-policy-box" aria-labelledby="warranty-policy-heading">
        <h3 id="warranty-policy-heading">Chính sách bảo hành</h3>
        <ResourceState resource={policies} empty={!policies.data?.data?.length} emptyTitle="Chưa có chính sách bảo hành">
          <Field id="warranty-policy" label="Chọn chính sách áp dụng"><select id="warranty-policy" required value={form.policy_id} onChange={event => setForm({ ...form, policy_id: event.target.value })}>{policies.data?.data?.map(entry => <option key={entry.id} value={entry.id}>{entry.name}</option>)}</select></Field>
          {policy && <div className="warranty-policy-content"><p>{policy.description}</p><ul>{policy.terms.map(term => <li key={term}>{term}</li>)}</ul></div>}
        </ResourceState>
      </section>
      <Field id="warranty-notes" label="Ghi chú bổ sung (không bắt buộc)"><textarea id="warranty-notes" rows={3} maxLength={2000} value={form.notes} onChange={event => setForm({ ...form, notes: event.target.value })} /></Field>
      {(error || mutation.error) && <Notice kind="error">{error || mutation.error}</Notice>}
      <button className="button button-primary" disabled={period.loading || !period.data || policies.loading || !policy}>{mutation.busy ? "Đang cấp thẻ…" : "Xác nhận cấp bảo hành"}</button>
    </fieldset></form>}
  </Dialog>;
}

function ClaimEditor({ claim, warranty, onClose, onSaved }) {
  const transitions = claim.allowed_transitions || [];
  const autoReplacement = isInternalWarrantyCode(warranty.serial_number);
  const [form, setForm] = useState({ status: transitions[0] || claim.status, processing_notes: "", resolution_type: "repair", resolution_notes: "", replacement_serial_number: "", defective_received: false });
  const change = key => event => setForm({ ...form, [key]: event.target.type === "checkbox" ? event.target.checked : event.target.value });
  const mutation = useMutation();
  const notification = useMutation();
  const lastEvent = claim.history?.at(-1);
  async function submit(event) {
    event.preventDefault();
    const payload = { status: form.status, expected_status: claim.status, expected_history_id: lastEvent?.id || null,
      processing_notes: form.processing_notes || null, resolution_notes: form.status === "processing" ? null : form.resolution_notes,
      resolution_type: form.status === "resolved" ? form.resolution_type : null,
      replacement_serial_number: form.status === "resolved" && form.resolution_type === "replacement" && !autoReplacement ? form.replacement_serial_number : null,
      defective_received: form.defective_received };
    const result = await mutation.run(() => api.put(`/warranties/admin/claims/${claim._id}`, payload));
    if (result.ok) onSaved();
  }
  return <Dialog title={`Xử lý bảo hành BH-${claim._id}`} wide onClose={mutation.busy ? () => {} : onClose}>
    <p className="dialog-description">{warranty.product_name} · {warranty.order_code} · {warranty.customer_email}</p>
    <ClaimDetails claim={claim} admin />
    {!!lastEvent && lastEvent.notification_status !== "sent" && <div className="warranty-email-retry"><small>{emailStatuses[lastEvent.notification_status]}</small><button className="button button-outline" disabled={notification.busy || mutation.busy} onClick={async () => { const r = await notification.run(() => api.post(`/warranties/admin/claims/${claim._id}/notify`)); if (r.ok) onSaved(); }}><Mail size={15} />Gửi lại thông báo</button>{notification.error && <Notice kind="error">{notification.error}</Notice>}</div>}
    {transitions.length ? <form className="stack-form warranty-processing-form" onSubmit={submit}><fieldset disabled={mutation.busy}>
      <Field id="claim-status" label="Bước xử lý tiếp theo"><select id="claim-status" value={form.status} onChange={change("status")}>{transitions.map(status => <option key={status} value={status}>{status === "processing" && claim.status === "processing" ? "Cập nhật tiến độ xử lý" : warrantyStatuses[status]}</option>)}</select></Field>
      <Field id="claim-processing-notes" label={form.status === "processing" ? "Thông tin tiếp nhận / tiến độ xử lý" : "Ghi chú xử lý bổ sung"}><textarea id="claim-processing-notes" rows={3} required={form.status === "processing"} minLength={form.status === "processing" ? 3 : undefined} maxLength={2000} value={form.processing_notes} onChange={change("processing_notes")} /></Field>
      {form.status === "resolved" && <Field id="claim-resolution-type" label="Hình thức giải quyết"><select id="claim-resolution-type" value={form.resolution_type} onChange={change("resolution_type")}><option value="repair">Sửa chữa</option><option value="replacement">Đổi mới cùng mã hàng</option></select></Field>}
      {form.status !== "processing" && <Field id="claim-resolution-notes" label={form.status === "rejected" ? "Lý do từ chối (bắt buộc)" : "Kết quả kiểm tra và sửa chữa / đổi mới"}><textarea id="claim-resolution-notes" rows={3} required minLength={3} maxLength={2000} value={form.resolution_notes} onChange={change("resolution_notes")} /></Field>}
      {form.status === "resolved" && form.resolution_type === "replacement" && <>
        <Notice kind="warning">Xuất 1 sản phẩm cùng mã hàng {warranty.sku} từ kho bán. Hàng lỗi được ghi nhận trong hồ sơ này và không cộng vào tồn kho bán. Thẻ tiếp tục thời hạn đến {date(warranty.expires_at)}.</Notice>
        {autoReplacement ? <Notice>Mã nội bộ của linh kiện thay thế sẽ được cấp tự động với hậu tố R1, R2… Mã linh kiện đã tiếp nhận vẫn được giữ trong lịch sử.</Notice> : <Field id="claim-replacement-serial" label="Serial sản phẩm mới giao thay thế" required maxLength={150} value={form.replacement_serial_number} onChange={change("replacement_serial_number")} />}
        <label className="check-line"><input type="checkbox" required checked={form.defective_received} onChange={change("defective_received")} />Đã nhận lại linh kiện lỗi và đối chiếu mã định danh</label>
      </>}
      {mutation.error && <Notice kind="error">{mutation.error}</Notice>}
      <div className="dialog-actions"><button type="button" className="button button-outline" onClick={onClose}>Đóng</button><button className="button button-primary">{mutation.busy ? "Đang lưu…" : form.status === "resolved" && form.resolution_type === "replacement" ? "Hoàn tất & xuất đổi bảo hành" : "Lưu xử lý bảo hành"}</button></div>
    </fieldset></form> : <Notice>Yêu cầu đã kết thúc. Lịch sử và kết quả được giữ để đối chiếu.</Notice>}
  </Dialog>;
}

export default function AdminWarranties() {
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [create, setCreate] = useState(false);
  const [selected, setSelected] = useState(null);
  const { notify, refreshCatalog } = useApp();
  const resource = useResource("/warranties/my-warranties", { search, status: status || undefined, page }, { refreshOnFocus: true, pollMs: 30000, keepPreviousData: true });
  function saved(identifier) { setCreate(false); setSelected(null); resource.reload(); refreshCatalog(); notify(identifier ? `Đã cấp bảo hành: ${identifier}` : "Đã cập nhật bảo hành."); }
  return <>
    <div className="panel-title"><h2><ShieldCheck size={22} /> Bảo hành & hỗ trợ sau bán</h2><div className="management-actions"><button className="button button-outline" onClick={resource.reload} disabled={resource.loading}><RefreshCw size={16} />Làm mới</button><button className="button button-primary" onClick={() => setCreate(true)}><Plus size={16} />Cấp bảo hành</button></div></div>
    <p className="muted warranty-intro">Cấp thẻ theo từng linh kiện đã giao, bao gồm linh kiện trong PC build sẵn. Mỗi chiếc dùng mã nội bộ từ đơn hàng, có thời hạn và lịch sử xử lý riêng.</p>
    <WarrantyFilters search={search} status={status} onSearch={value => { setSearch(value); setPage(1); }} onStatus={value => { setStatus(value); setPage(1); }} />
      <ResourceState resource={resource} empty={!resource.data?.data?.length} emptyTitle="Chưa có thẻ bảo hành phù hợp" emptyDescription="Dùng nút Cấp bảo hành để cấp thẻ cho từng linh kiện trong đơn đã giao, kể cả linh kiện thuộc PC build sẵn.">
      <div className="records-list warranty-records">{resource.data?.data.map(w => <article className="record-card warranty-card" key={w._id}>
        <WarrantyCardHeading warranty={w} admin />
        {w.claims.length ? <div className="warranty-admin-claims">{w.claims.map(claim => <div className="warranty-admin-claim" key={claim._id}><div><strong>BH-{claim._id} · {date(claim.created_at)}</strong><p>{claim.description}</p><Status value={claim.status} label={warrantyStatuses[claim.status]} /></div><button className="button button-outline" onClick={() => setSelected({ claim, warranty: w })}>{claim.allowed_transitions?.length ? "Tiếp nhận / xử lý" : "Xem kết quả"}</button></div>)}</div> : <p className="muted">Chưa có yêu cầu bảo hành.</p>}
      </article>)}</div>
    </ResourceState>
    <WarrantyPagination page={page} pages={resource.data?.pages} setPage={setPage} loading={resource.loading} />
    {create && <WarrantyEditor onClose={() => setCreate(false)} onSaved={saved} />}
    {selected && <ClaimEditor {...selected} onClose={() => setSelected(null)} onSaved={saved} />}
  </>;
}
