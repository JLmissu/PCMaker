import { Link, useParams } from "react-router-dom";
import { Printer, ShieldCheck } from "lucide-react";
import { currency } from "../lib/format";
import { exportOrderInvoicePDF } from "../lib/print-document";
import { date, paymentNames, useResource, useMutation } from "../lib/resources";
import { api } from "../lib/api";
import { useApp } from "../lib/app-context";
import { Notice } from "../components/UI";
import { AccountLayout, ResourceState, Status } from "../components/CommerceUI";
import BankTransfer from "../components/BankTransfer";
import OrderProducts from "../components/OrderProducts";
export function OrderDetails({ order, onRefresh, deliveryOnly = false }) {
  const {user}=useApp();
  const address = order.shipping_address;
  const rawSubtotal = Number(order.raw_subtotal ?? order.subtotal ?? 0);
  const discountAmount = Number(order.discount_amount ?? 0);
  const shippingFee = Number(order.shipping_fee ?? 0);
  const warranties = order.warranties || [];
  return (
    <>
      <section className="surface-panel">
        <div className="panel-title">
          <div>
            <h2>{order.order_code}</h2>
            <p className="muted" style={{ margin: "4px 0 0 0" }}>
              Đặt ngày {date(order.created_at)}
            </p>
          </div>
          <div className="order-header-actions">
            <Status value={order.shipping_status} />
            <button
              type="button"
              className="button button-outline"
              onClick={() =>
                exportOrderInvoicePDF(
                  order,
                  paymentNames[order.payment_method] || order.payment_method,
                )
              }
            >
              <Printer size={16} />
              Xuất Phiếu xuất &amp; Bảo hành (PDF)
            </button>
          </div>
        </div>
        <OrderProducts items={order.display_items || order.items} />
        <div className="order-facts">
          <div>
            <span>Tạm tính</span>
            <strong>{currency(rawSubtotal)}</strong>
          </div>
          {discountAmount > 0 && (
            <div>
              <span>Ưu đãi Voucher{order.voucher_code ? ` (${order.voucher_code})` : ""}</span>
              <strong className="discount-value">-{currency(discountAmount)}</strong>
            </div>
          )}
          <div>
            <span>Phí giao hàng</span>
            <strong>{shippingFee > 0 ? currency(shippingFee) : "Miễn phí (0 ₫)"}</strong>
          </div>
          <div>
            <span>Tổng đơn hàng</span>
            <strong>{currency(order.total_amount)}</strong>
          </div>
        </div>
      </section>
      {warranties.length > 0 && (
        <section className="surface-panel">
          <div className="panel-title">
            <h2>
              <ShieldCheck size={19} style={{ verticalAlign: "text-bottom", marginRight: 6 }} />
              Thẻ bảo hành điện tử đã kích hoạt ({warranties.length})
            </h2>
            {!deliveryOnly && (
              <Link className="text-link" to="/bao-hanh">
                Quản lý &amp; gửi yêu cầu bảo hành
              </Link>
            )}
          </div>
          <div className="order-warranty-list">
            {warranties.map((w) => (
              <div className="order-warranty-chip" key={w.warranty_id}>
                <div>
                  <strong>{w.product_name}</strong>
                  <small>Mã thẻ BH: {w.serial_number}</small>
                </div>
                <small>
                  Hiệu lực: {date(w.starts_at)} → <strong>{date(w.expires_at)}</strong>
                </small>
              </div>
            ))}
          </div>
        </section>
      )}
      <div className="order-info-grid">
        <section className="surface-panel">
          <h2>Địa chỉ nhận hàng</h2>
          {address && (
            <>
              <strong>{address.full_name}</strong>
              <p>{address.phone_number}</p>
              <p>
                {[
                  address.address_line,
                  address.ward,
                  address.district,
                  address.province,
                ]
                  .filter(Boolean)
                  .join(", ")}
              </p>
            </>
          )}
        </section>
        <section className="surface-panel">
          <h2>Thanh toán & giao hàng</h2>
          <p>{paymentNames[order.payment_method] || order.payment_method}</p>
          <Status value={order.payment_status} label={order.payment_status==="pending" ? "Chờ thanh toán" : undefined} />
          {!deliveryOnly && <Link className="text-link" to="/thanh-toan">Xem lịch sử thanh toán</Link>}
        </section>
      </div>
      {!deliveryOnly && ["BANK_TRANSFER","VIETQR"].includes(order.payment_method) && (String(order.user_id)===String(user?.id || user?._id) || user?.role==="admin") && <BankTransfer order={order} onRefresh={onRefresh}/>}
    </>
  );
}
export default function Orders({ detail = false }) {
  const mutation=useMutation(); const {notify,refreshCatalog}=useApp();
  const { id } = useParams();
  const resource = useResource(
    detail ? `/orders/${encodeURIComponent(id)}` : "/orders/user/my-orders",
  );
  const rows = resource.data?.data || [];
  return (
    <AccountLayout
      title={detail ? "Chi tiết đơn hàng" : "Đơn hàng của tôi"}
      description={
        detail
          ? "Thông tin linh kiện, thanh toán và giao hàng."
          : "Theo dõi các đơn hàng đã đặt tại PCMaker."
      }
    >
      <ResourceState
        resource={resource}
        empty={!detail && !rows.length}
        emptyTitle="Bạn chưa có đơn hàng"
        emptyDescription="Đơn hàng sẽ xuất hiện sau khi bạn đặt linh kiện."
        action={
          <Link className="button button-primary" to="/linh-kien">
            Khám phá linh kiện
          </Link>
        }
      >
        {detail ? (
          resource.data?.data && (
            <>
              <Link className="text-link" to="/don-hang">
                Tất cả đơn hàng
              </Link>
              <OrderDetails order={resource.data.data} onRefresh={resource.reload} />
              {["pending","picking"].includes(resource.data.data.shipping_status) && resource.data.data.payment_status==="pending" && <section className="surface-panel"><h3>Hủy đơn hàng</h3><p className="muted">Bạn có thể hủy trước khi thanh toán và trước khi đơn chuyển sang đang giao.</p><button className="button button-outline" disabled={mutation.busy} onClick={async()=>{const r=await mutation.run(()=>api.post(`/orders/${id}/cancel`));if(r.ok){resource.reload();refreshCatalog();notify("Đã hủy đơn và hoàn tồn kho.");}}}>{mutation.busy?"Đang hủy…":"Hủy đơn chưa giao"}</button>{mutation.error && <Notice kind="error">{mutation.error}</Notice>}</section>}
            </>
          )
        ) : (
          <div className="records-list">
            {rows.map((order) => (
              <Link
                className="record-card"
                key={order._id}
                to={`/don-hang/${order._id}`}
              >
                <div className="record-top">
                  <strong>{order.order_code}</strong>
                  <Status value={order.shipping_status} />
                </div>
                <p>{(order.display_items || order.items).map((p) => p.product_name).join(", ")}</p>
                <div className="record-bottom">
                  <small>
                    {date(order.created_at)} · {(order.display_items || order.items).length} sản phẩm
                  </small>
                  <strong>{currency(order.total_amount)}</strong>
                </div>
              </Link>
            ))}
          </div>
        )}
      </ResourceState>
    </AccountLayout>
  );
}
