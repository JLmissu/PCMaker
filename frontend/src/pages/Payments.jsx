import { Link } from "react-router-dom";
import { currency } from "../lib/format";
import { date, paymentNames, useResource } from "../lib/resources";
import { AccountLayout, ResourceState, Status } from "../components/CommerceUI";
export default function Payments() {
  const resource = useResource("/payments/history");
  const rows = resource.data?.data || [];
  return (
    <AccountLayout
      title="Lịch sử thanh toán"
      description="Trạng thái thanh toán của các đơn hàng của bạn."
    >
      <ResourceState
        resource={resource}
        empty={!rows.length}
        emptyTitle="Chưa có giao dịch"
        emptyDescription="Thông tin thanh toán sẽ xuất hiện cùng đơn hàng."
      >
        <div className="records-list">
          {rows.map((p) => (
            <article className="record-card" key={p._id}>
              <div className="record-top">
                <Link to={`/don-hang/${p.order_id}`}>
                  <strong>{p.order_code}</strong>
                </Link>
                <Status value={p.status} />
              </div>
              <p>{paymentNames[p.payment_method] || p.payment_method}</p>
              <div className="record-bottom">
                <small>
                  {date(p.paid_at || p.created_at)}
                  {p.status === "completed" && p.receipt_code && ` · Phiếu thu ${p.receipt_code}`}
                  {p.transaction_id && p.transaction_id !== p.receipt_code && ` · Tham chiếu ${p.transaction_id}`}
                </small>
                <strong>{currency(p.amount)}</strong>
              </div>
            </article>
          ))}
        </div>
      </ResourceState>
    </AccountLayout>
  );
}
