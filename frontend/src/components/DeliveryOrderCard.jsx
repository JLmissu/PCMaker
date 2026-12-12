import { Link } from "react-router-dom";
import { currency } from "../lib/format";
import { date, paymentNames } from "../lib/resources";
import { Status } from "./CommerceUI";
import OrderProducts from "./OrderProducts";

export default function DeliveryOrderCard({ order, to, onClick, compact = false }) {
  const Card = to ? Link : "button";
  const address = order.shipping_address;
  const isCodPending = order.payment_method === "COD" && order.payment_status !== "completed";
  const fullAddress = [address?.address_line, address?.ward, address?.district, address?.province]
    .filter(Boolean)
    .join(", ");
  return <Card className="record-card delivery-card" {...(to ? { to } : { type: "button", onClick })} aria-label={`Xem đơn giao ${order.order_code}`}>
    <div className="record-top">
      <strong>{order.order_code}</strong>
      <Status value={order.shipping_status} />
    </div>
    {!compact && <>
      <p><strong>{address?.full_name || "Người nhận"}</strong>{address?.phone_number ? ` · ${address.phone_number}` : ""}</p>
      {fullAddress && <p className="muted">{fullAddress}</p>}
    </>}
    <OrderProducts items={order.display_items || order.items} compact limit={compact ? 2 : undefined} />
    <div className="record-bottom">
      <small>
        {date(order.created_at)} · {isCodPending ? "Thu hộ COD" : (paymentNames[order.payment_method] || order.payment_method)}
      </small>
      <strong>{currency(order.total_amount)}</strong>
    </div>
  </Card>;
}
