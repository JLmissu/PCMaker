import { useState } from "react";
import { Link } from "react-router-dom";
import { RefreshCw } from "lucide-react";
import { api } from "../lib/api";
import { useApp } from "../lib/app-context";
import { date, useMutation, useResource } from "../lib/resources";
import { Field, ResourceState, Status } from "../components/CommerceUI";
import { Dialog, Notice } from "../components/UI";

function AssignmentDialog({ order, shippers, onClose, onSaved }) {
  const [shipperId, setShipperId] = useState(order.shipper_id || "");
  const mutation = useMutation();
  const unavailable = order.shipper_id && !shippers.some((shipper) => shipper.id === order.shipper_id);
  const changed = (shipperId || null) !== order.shipper_id;
  const canSave = changed && (!shipperId || shippers.some((shipper) => shipper.id === shipperId));

  async function submit(event) {
    event.preventDefault();
    if (!canSave || mutation.busy) return;
    const result = await mutation.run(() => api.put(`/orders/${order._id}/assign-shipper`, {
      shipper_id: shipperId || null,
      expected_shipper_id: order.shipper_id,
    }));
    if (result.ok) onSaved(shipperId ? "Đã lưu phân công." : "Đã bỏ phân công.");
  }

  return (
    <Dialog title="Phân công giao hàng" onClose={() => !mutation.busy && onClose()}>
      <p><strong>{order.order_code}</strong> <Status value={order.shipping_status} /></p>
      {order.recipient_address && <p className="muted">{order.recipient_address}</p>}
      <form className="stack-form" onSubmit={submit}>
        <Field id="dispatch-shipper" label="Người giao hàng">
          <select id="dispatch-shipper" value={shipperId} disabled={mutation.busy} onChange={(event) => setShipperId(event.target.value)}>
            <option value="">Chưa phân công</option>
            {unavailable && <option value={order.shipper_id} disabled>Shipper hiện tại không còn hoạt động</option>}
            {shippers.map((shipper) => <option key={shipper.id} value={shipper.id}>
              {[shipper.full_name, shipper.phone_number].filter(Boolean).join(" · ")}
            </option>)}
          </select>
        </Field>
        {mutation.error && <Notice kind="error">{mutation.error}</Notice>}
        <div className="management-actions">
          <button type="button" className="button button-outline" disabled={mutation.busy} onClick={onClose}>Đóng</button>
          <button className="button button-primary" disabled={mutation.busy || !canSave}>
            {mutation.busy ? "Đang lưu…" : shipperId ? "Lưu phân công" : "Bỏ phân công"}
          </button>
        </div>
      </form>
    </Dialog>
  );
}

export default function AdminDispatch() {
  const { user, notify } = useApp();
  const resource = useResource("/orders/staff/dispatch", null, { refreshOnFocus: true, pollMs: 30000, keepPreviousData: true });
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("all");
  const [selectedId, setSelectedId] = useState(null);
  const { orders = [], shippers = [] } = resource.data?.data || {};
  const query = search.trim().toLocaleLowerCase("vi");
  const shipperNames = new Map(shippers.map((shipper) => [shipper.id, shipper.full_name]));
  const rows = orders.filter((order) =>
    (filter === "all" || (filter === "assigned" ? order.shipper_id : !order.shipper_id)) &&
    (!query || [order.order_code, order.recipient_name].some((value) => value?.toLocaleLowerCase("vi").includes(query)))
  );
  const selected = orders.find((order) => order._id === selectedId);
  const assignedCount = orders.filter((order) => order.shipper_id).length;

  function close() {
    setSelectedId(null);
    resource.reload();
  }

  return (
    <>
      <div className="panel-title">
        <div>
          <h2>Điều phối giao hàng</h2>
          <p className="muted">Phân công người giao cho các đơn đang xử lý.</p>
        </div>
        <button type="button" className="button button-outline" onClick={resource.reload}><RefreshCw size={16} /> Làm mới</button>
      </div>
      <ResourceState resource={resource}>
        {!shippers.length && <Notice>
          Chưa có shipper đang hoạt động.{" "}
          {user.role === "admin" && <Link className="text-link" to="/quan-tri/nguoi-dung">Quản lý tài khoản</Link>}
        </Notice>}
        <div className="stat-strip dispatch-stats">
          <div><span>Đơn đang xử lý</span><strong>{orders.length}</strong></div>
          <div><span>Chưa phân công</span><strong>{orders.length - assignedCount}</strong></div>
          <div><span>Đã phân công</span><strong>{assignedCount}</strong></div>
        </div>
        <div className="management-filters">
          <input type="search" aria-label="Tìm đơn cần điều phối" placeholder="Tìm mã đơn hoặc người nhận" value={search} onChange={(event) => setSearch(event.target.value)} />
          <select aria-label="Lọc phân công" value={filter} onChange={(event) => setFilter(event.target.value)}>
            <option value="all">Tất cả phân công</option>
            <option value="unassigned">Chưa phân công</option>
            <option value="assigned">Đã phân công</option>
          </select>
        </div>
        {rows.length ? <div className="records-list">
          {rows.map((order) => (
            <article className="record-card" key={order._id}>
              <div className="record-top"><strong>{order.order_code}</strong><Status value={order.shipping_status} /></div>
              <p>{[order.recipient_name, order.recipient_address].filter(Boolean).join(" · ") || "Chưa có thông tin người nhận"}</p>
              <p className="muted">Đặt ngày {date(order.created_at)}</p>
              <div className="record-bottom">
                <span>{order.shipper_id ? shipperNames.get(order.shipper_id) || "Shipper không còn hoạt động" : "Chưa phân công"}</span>
                <button type="button" className="button button-outline" onClick={() => setSelectedId(order._id)}
                  aria-label={`Phân công đơn ${order.order_code}`} disabled={!shippers.length && !order.shipper_id}>
                  {order.shipper_id ? "Đổi phân công" : "Phân công"}
                </button>
              </div>
            </article>
          ))}
        </div> : <Notice>{orders.length ? "Không có đơn khớp bộ lọc." : "Chưa có đơn cần điều phối."}</Notice>}
      </ResourceState>
      {selected && <AssignmentDialog key={`${selected._id}:${selected.shipper_id}`} order={selected} shippers={shippers}
        onClose={close} onSaved={(message) => { close(); notify(message); }} />}
      {selectedId && !selected && !resource.loading && !resource.error && <Notice>
        Đơn không còn trong danh sách điều phối. <button type="button" className="text-link" onClick={close}>Đóng</button>
      </Notice>}
    </>
  );
}
