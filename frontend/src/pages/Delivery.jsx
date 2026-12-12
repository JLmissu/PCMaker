import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { CheckCircle2, Copy, PackageCheck, Phone, RefreshCw, RotateCcw, Truck } from "lucide-react";
import { api } from "../lib/api";
import { useApp } from "../lib/app-context";
import { paymentNames, shippingTransitions, statusNames, useMutation, useResource } from "../lib/resources";
import { AccountLayout, Field, ResourceState } from "../components/CommerceUI";
import DeliveryOrderCard from "../components/DeliveryOrderCard";
import { Dialog, Notice } from "../components/UI";
import { OrderDetails } from "./Orders";
import { currency } from "../lib/format";

export function OrderStatusActions({ order, onSaved }) {
  const { user } = useApp();
  const available = (shippingTransitions[order.shipping_status] || []).filter(
    (status) => status !== "cancelled" || order.payment_status !== "completed",
  );
  const [status, setStatus] = useState(available[0] || "");
  const [refundConfirmed, setRefundConfirmed] = useState(false);
  const mutation = useMutation();

  async function saveStatus(event) {
    event.preventDefault();
    if (mutation.busy || !available.includes(status)) return;
    const result = await mutation.run(() => api.put(`/orders/${order._id}/shipping-status`, { shipping_status: status }));
    if (result.ok) onSaved("Đã cập nhật trạng thái đơn.");
  }

  async function refund(event) {
    event.preventDefault();
    if (mutation.busy || !refundConfirmed) return;
    const result = await mutation.run(() => api.post(`/orders/${order._id}/refund`, { notes: "Đã xác nhận hoàn tiền và nhận lại hàng." }));
    if (result.ok) onSaved("Đã ghi nhận hoàn tiền và cập nhật tồn kho.");
  }

  return (
    <section className="surface-panel delivery-controls">
      {available.length > 0 ? (
        <form className="stack-form" onSubmit={saveStatus}>
          <h3>Cập nhật trạng thái giao hàng</h3>
          <fieldset disabled={mutation.busy}>
            <Field id="delivery-status" label="Trạng thái tiếp theo">
              <select id="delivery-status" value={status} onChange={(event) => setStatus(event.target.value)}>
                {available.map((value) => <option key={value} value={value}>{statusNames[value]}</option>)}
              </select>
            </Field>
            <button className="button button-primary">{mutation.busy ? "Đang lưu…" : "Cập nhật trạng thái"}</button>
          </fieldset>
        </form>
      ) : <Notice>Đơn không còn trạng thái giao hàng tiếp theo.</Notice>}
      {user.role === "admin" && order.payment_status === "completed" && (
        <form className="stack-form" onSubmit={refund}>
          <h3>Ghi nhận hoàn tiền</h3>
          <label className="checkbox-label">
            <input type="checkbox" checked={refundConfirmed} disabled={mutation.busy} onChange={(event) => setRefundConfirmed(event.target.checked)} />
            Đã trả {currency(order.total_amount)} cho khách và xác nhận hàng đã về kho hoặc chưa giao.
          </label>
          <button className="button button-outline" disabled={mutation.busy || !refundConfirmed}>Xác nhận hoàn tiền</button>
        </form>
      )}
      {mutation.error && <Notice kind="error">{mutation.error}</Notice>}
    </section>
  );
}

function ShipperOrderActions({ order, onSaved }) {
  const { notify } = useApp();
  const mutation = useMutation();
  const [outcome, setOutcome] = useState("delivered");
  const [confirmed, setConfirmed] = useState(false);
  const address = order.shipping_address || {};
  const fullAddress = [address.address_line, address.ward, address.district, address.province]
    .filter(Boolean)
    .join(", ");
  const isCodPending = order.payment_method === "COD" && order.payment_status !== "completed";

  async function copyText(value, label) {
    if (!value) return;
    try {
      await navigator.clipboard.writeText(String(value));
      notify(`Đã sao chép ${label}.`);
    } catch {
      notify("Không thể sao chép tự động trên trình duyệt này.", "error");
    }
  }

  async function advanceStatus(nextStatus, successMessage) {
    if (mutation.busy) return;
    const result = await mutation.run(() =>
      api.put(`/orders/${order._id}/shipping-status`, { shipping_status: nextStatus }),
    );
    if (result.ok) onSaved(successMessage);
  }

  async function submitOutcome(event) {
    event.preventDefault();
    if (mutation.busy || !confirmed) return;
    const message =
      outcome === "delivered"
        ? `Đã xác nhận giao thành công đơn ${order.order_code}.`
        : `Đã ghi nhận hoàn hàng đơn ${order.order_code} và hoàn tồn kho.`;
    await advanceStatus(outcome, message);
  }

  return (
    <section className="surface-panel delivery-controls">
      <h3>Thao tác giao hàng của Shipper</h3>
      <Notice kind={isCodPending ? "warning" : "info"}>
        {isCodPending
          ? `Đơn thu hộ (COD): Cần thu ${currency(order.total_amount)} tiền mặt từ người nhận khi bàn giao.`
          : `Đơn ${paymentNames[order.payment_method] || order.payment_method}: Khách thanh toán qua chuyển khoản, không thu tiền mặt khi giao.`}
      </Notice>
      <div className="management-actions">
        {address.phone_number && (
          <>
            <a className="button button-outline" href={`tel:${address.phone_number}`}>
              <Phone size={16} /> Gọi {address.phone_number}
            </a>
            <button type="button" className="button button-outline" onClick={() => copyText(address.phone_number, "số điện thoại")}>
              <Copy size={16} /> Sao chép SĐT
            </button>
          </>
        )}
        {fullAddress && (
          <button type="button" className="button button-outline" onClick={() => copyText(fullAddress, "địa chỉ giao hàng")}>
            <Copy size={16} /> Sao chép địa chỉ
          </button>
        )}
      </div>

      {order.shipping_status === "pending" && (
        <div className="stack-form">
          <p className="muted">Đơn mới được điều phối cho bạn. Xác nhận nhận đơn để kho chuẩn bị bàn giao linh kiện.</p>
          <button
            type="button"
            className="button button-primary"
            disabled={mutation.busy}
            onClick={() => advanceStatus("picking", `Đã nhận đơn ${order.order_code} và chuyển sang chuẩn bị lấy hàng.`)}
          >
            <PackageCheck size={16} />
            {mutation.busy ? "Đang cập nhật…" : "Nhận đơn & chuẩn bị lấy hàng"}
          </button>
        </div>
      )}

      {order.shipping_status === "picking" && (
        <div className="stack-form">
          <p className="muted">Kiểm tra đủ số lượng linh kiện/bộ PC từ kho trước khi xuất phát giao cho khách.</p>
          <button
            type="button"
            className="button button-primary"
            disabled={mutation.busy}
            onClick={() => advanceStatus("shipping", `Đơn ${order.order_code} đã chuyển sang trạng thái Đang giao.`)}
          >
            <Truck size={16} />
            {mutation.busy ? "Đang cập nhật…" : "Đã lấy hàng · Bắt đầu giao"}
          </button>
        </div>
      )}

      {order.shipping_status === "shipping" && (
        <form className="stack-form" onSubmit={submitOutcome}>
          <fieldset disabled={mutation.busy}>
            <Field id="shipper-outcome" label="Kết quả giao hàng">
              <select
                id="shipper-outcome"
                value={outcome}
                onChange={(event) => {
                  setOutcome(event.target.value);
                  setConfirmed(false);
                }}
              >
                <option value="delivered">Giao hàng thành công</option>
                <option value="returned">Khách hoàn hàng / Giao không thành công</option>
              </select>
            </Field>
            <label className="checkbox-label">
              <input
                type="checkbox"
                checked={confirmed}
                onChange={(event) => setConfirmed(event.target.checked)}
              />
              {outcome === "delivered"
                ? isCodPending
                  ? `Tôi xác nhận đã giao đủ hàng cho người nhận và thu đủ ${currency(order.total_amount)} tiền mặt (COD).`
                  : "Tôi xác nhận đã bàn giao đầy đủ sản phẩm cho đúng người nhận."
                : "Tôi xác nhận khách từ chối nhận hoặc không liên hệ được và sẽ bàn giao lại nguyên vẹn hàng về kho."}
            </label>
            <button className="button button-primary" disabled={mutation.busy || !confirmed}>
              {outcome === "delivered" ? <CheckCircle2 size={16} /> : <RotateCcw size={16} />}
              {mutation.busy
                ? "Đang lưu kết quả…"
                : outcome === "delivered"
                  ? "Xác nhận đã giao thành công"
                  : "Xác nhận hoàn hàng về kho"}
            </button>
          </fieldset>
        </form>
      )}

      {mutation.error && <Notice kind="error">{mutation.error}</Notice>}
    </section>
  );
}

export default function Delivery() {
  const { notify, refreshCatalog } = useApp();
  const resource = useResource("/orders/shipper/my-deliveries", null, { refreshOnFocus: true, pollMs: 30000, keepPreviousData: true });
  const [searchParams, setSearchParams] = useSearchParams();
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("all");
  const rows = resource.data?.data || [];
  const selectedId = searchParams.get("don");
  const currentOrder = rows.find((order) => order._id === selectedId);

  const waitingCount = rows.filter((order) => ["pending", "picking"].includes(order.shipping_status)).length;
  const shippingCount = rows.filter((order) => order.shipping_status === "shipping").length;
  const codTotal = rows
    .filter((order) => order.payment_method === "COD" && order.payment_status !== "completed")
    .reduce((sum, order) => sum + Number(order.total_amount || 0), 0);

  const query = search.trim().toLocaleLowerCase("vi");
  const visibleRows = rows.filter((order) => {
    if (filter === "waiting" && !["pending", "picking"].includes(order.shipping_status)) return false;
    if (filter === "shipping" && order.shipping_status !== "shipping") return false;
    if (filter === "cod" && !(order.payment_method === "COD" && order.payment_status !== "completed")) return false;
    if (!query) return true;
    const address = order.shipping_address || {};
    const haystack = [
      order.order_code,
      address.full_name,
      address.phone_number,
      address.address_line,
      address.ward,
      address.district,
      address.province,
    ]
      .filter(Boolean)
      .join(" ")
      .toLocaleLowerCase("vi");
    return haystack.includes(query);
  });

  function selectOrder(id) {
    const next = new URLSearchParams(searchParams);
    if (id) next.set("don", id);
    else next.delete("don");
    setSearchParams(next, { replace: true });
  }

  return (
    <AccountLayout title="Đơn giao của tôi" description="Nhận đơn được điều phối, liên hệ người nhận và cập nhật kết quả giao hàng.">
      <section className="shipper-workspace">
        <div className="panel-title">
          <h2><Truck size={20} /> Không gian giao hàng</h2>
          <button type="button" className="button button-outline" disabled={resource.loading} onClick={resource.reload}>
            <RefreshCw size={16} className={resource.loading ? "spin" : ""} /> Làm mới
          </button>
        </div>

        <div className="stat-strip dispatch-stats">
          <div>
            <span>Đơn được giao</span>
            <strong>{rows.length}</strong>
          </div>
          <div>
            <span>Chờ lấy hàng</span>
            <strong>{waitingCount}</strong>
          </div>
          <div>
            <span>Đang giao</span>
            <strong>{shippingCount}</strong>
          </div>
          <div>
            <span>Cần thu hộ COD</span>
            <strong>{currency(codTotal)}</strong>
          </div>
        </div>

        <div className="management-filters">
          <input
            type="search"
            aria-label="Tìm đơn giao hàng"
            placeholder="Tìm mã đơn, tên người nhận, SĐT hoặc địa chỉ…"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
          <select aria-label="Lọc trạng thái đơn giao" value={filter} onChange={(event) => setFilter(event.target.value)}>
            <option value="all">Tất cả đơn ({rows.length})</option>
            <option value="waiting">Chờ lấy hàng ({waitingCount})</option>
            <option value="shipping">Đang giao ({shippingCount})</option>
            <option value="cod">Đơn thu hộ COD</option>
          </select>
        </div>

        <ResourceState
          resource={resource}
          empty={!visibleRows.length}
          emptyTitle={rows.length ? "Không có đơn giao khớp bộ lọc" : "Chưa có đơn được phân công"}
          emptyDescription={
            rows.length
              ? "Thử đổi từ khóa tìm kiếm hoặc chọn Tất cả đơn."
              : "Khi nhân viên điều phối phân công đơn cho bạn, đơn sẽ xuất hiện tại đây."
          }
        >
          <div className="records-list">
            {visibleRows.map((order) => (
              <DeliveryOrderCard key={order._id} order={order} onClick={() => selectOrder(order._id)} />
            ))}
          </div>
        </ResourceState>

        {selectedId && !resource.loading && !resource.error && !currentOrder && (
          <Notice>
            Đơn không còn trong danh sách đang giao của bạn.{" "}
            <button type="button" className="text-link" onClick={() => selectOrder(null)}>
              Đóng
            </button>
          </Notice>
        )}

        {currentOrder && (
          <Dialog title={`Xử lý đơn giao ${currentOrder.order_code}`} wide onClose={() => selectOrder(null)}>
            <div className="admin-order-modal">
              <OrderDetails order={currentOrder} deliveryOnly />
              <ShipperOrderActions
                key={`${currentOrder._id}-${currentOrder.shipping_status}`}
                order={currentOrder}
                onSaved={(message) => {
                  resource.reload();
                  refreshCatalog();
                  notify(message);
                  if (["delivered", "returned"].includes(currentOrder.shipping_status)) {
                    selectOrder(null);
                  }
                }}
              />
            </div>
          </Dialog>
        )}
      </section>
    </AccountLayout>
  );
}
