import { Link } from "react-router-dom";
import { Truck, ArrowRight } from "lucide-react";
import { useResource } from "../lib/resources";
import { ResourceState } from "./CommerceUI";
import { Reveal } from "./Motion";
import DeliveryOrderCard from "./DeliveryOrderCard";

export default function ShipperOverview() {
  const resource = useResource("/orders/shipper/my-deliveries", null, { refreshOnFocus: true, pollMs: 30000, keepPreviousData: true });
  const rows = resource.data?.data || [];
  const recent = rows.slice(0, 3);
  return <Reveal as="section" className="surface-panel shipper-account-overview">
    <div className="panel-title"><h2><Truck size={20} /> Đơn giao của tôi</h2><Link className="text-link" to="/giao-hang">Xem tất cả <ArrowRight size={15} /></Link></div>
    <ResourceState resource={resource} empty={!rows.length} emptyTitle="Chưa có đơn được phân công">
      <p className="muted">{rows.length} đơn được phân công đang xử lý.</p>
      <div className="records-list">{recent.map(order => <DeliveryOrderCard key={order._id} order={order} compact to={`/giao-hang?don=${order._id}`} />)}</div>
    </ResourceState>
  </Reveal>;
}
