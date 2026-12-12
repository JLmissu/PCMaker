import { useState } from "react";
import { Copy, RefreshCw } from "lucide-react";
import { imageUrl } from "../lib/api";
import { currency } from "../lib/format";
import { useResource } from "../lib/resources";
import { useApp } from "../lib/app-context";
import { Notice } from "./UI";
import { ResourceState } from "./CommerceUI";

function TransferInstructions({ details }) {
  const [imageFailed, setImageFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const { notify } = useApp();
  async function copy(value) {
    try { await navigator.clipboard.writeText(String(value)); notify("Đã sao chép."); }
    catch { notify("Chưa sao chép được. Bạn có thể chọn và sao chép thông tin bên dưới."); }
  }
  if (!details.available) return <Notice>Đơn hàng hiện không cần chuyển khoản. Kiểm tra trạng thái thanh toán ở trên.</Notice>;
  return <div className="bank-transfer-layout">
    <div className="bank-qr">
      {!imageFailed ? <img key={attempt} src={imageUrl(details.qr_url)} alt={details.prefilled_amount ? "VietQR thanh toán đúng số tiền đơn hàng" : "QR tài khoản nhận tiền của PCMaker"} referrerPolicy="no-referrer" onError={()=>setImageFailed(true)} /> : <div className="qr-error"><p>Chưa tải được ảnh QR.</p><button type="button" className="button button-outline" onClick={()=>{setImageFailed(false);setAttempt(v=>v+1);}}><RefreshCw size={16}/> Tải lại QR</button></div>}
    </div>
    <div className="bank-transfer-info">
      <p className="muted">{details.prefilled_amount ? "Quét VietQR để điền sẵn số tiền và nội dung chuyển khoản." : "Quét QR của cửa hàng, nhập đúng số tiền và nội dung dưới đây."}</p>
      <dl>
        <div><dt>Ngân hàng</dt><dd>{details.bank_name}</dd></div>
        <div><dt>Chủ tài khoản</dt><dd>{details.account_name}</dd></div>
        {[ ["Số tài khoản",details.account_number], ["Số tiền phải trả",details.amount], ["Nội dung chuyển khoản",details.payment_reference] ].map(([label,value])=><div key={label}><dt>{label}</dt><dd><strong>{label==="Số tiền phải trả" ? currency(value) : value}</strong><button type="button" className="icon-button" aria-label={`Sao chép ${label.toLowerCase()}`} onClick={()=>copy(value)}><Copy size={16}/></button></dd></div>)}
      </dl>
      <Notice>Kiểm tra tên người nhận trong ứng dụng ngân hàng trước khi chuyển. Quét QR chưa đồng nghĩa đã thanh toán; cửa hàng sẽ đối soát tiền nhận.</Notice>
    </div>
  </div>;
}
export default function BankTransfer({ order, onRefresh }) {
  const resource=useResource(`/payments/order/${encodeURIComponent(order._id)}/instructions`,{status:order.payment_status,shipping:order.shipping_status});
  return <section className="surface-panel"><div className="panel-title"><h2>Thông tin chuyển khoản</h2><button type="button" className="button button-outline" onClick={()=>{resource.reload();onRefresh?.();}}><RefreshCw size={16}/> Làm mới</button></div><ResourceState resource={resource}>{resource.data?.data && <TransferInstructions key={`${order._id}-${order.payment_status}-${order.shipping_status}`} details={resource.data.data}/>}</ResourceState></section>;
}
