import { useEffect, useState } from "react";
import { ImageOff, ShieldCheck } from "lucide-react";
import { api } from "../lib/api";
import { date } from "../lib/resources";
import { warrantyStatuses, emailStatuses, warrantyIdentifierLabel } from "../lib/warranty";
import { Status } from "./CommerceUI";
import { ProductPhoto } from "./ProductPhoto";
import { categoryNames } from "../lib/format";

const timestamp = value => value ? new Intl.DateTimeFormat("vi-VN", { dateStyle: "medium", timeStyle: "short", timeZone: "Asia/Ho_Chi_Minh" }).format(new Date(value)) : "Chưa cập nhật";

function EvidenceImage({ claimId, filename, index }) {
  const [state, setState] = useState(null);
  const path = `/warranties/claims/${claimId}/images/${filename}`;
  useEffect(() => {
    const controller = new AbortController();
    let objectUrl;
    api.get(path, { responseType: "blob", signal: controller.signal })
      .then(response => {
        if (controller.signal.aborted) return;
        objectUrl = URL.createObjectURL(response.data);
        setState({ path, url: objectUrl });
      }).catch(() => { if (!controller.signal.aborted) setState({ path, error: true }); });
    return () => { controller.abort(); if (objectUrl) URL.revokeObjectURL(objectUrl); };
  }, [path]);
  const current = state?.path === path ? state : null;
  return current?.url ? <a className="warranty-evidence" href={current.url} target="_blank" rel="noreferrer" aria-label={`Mở ảnh lỗi ${index + 1}`}>
    <img src={current.url} alt={`Ảnh tình trạng linh kiện ${index + 1}`} />
  </a> : <span className="warranty-evidence warranty-evidence-empty"><ImageOff size={22} /><small>{current?.error ? "Không tải được ảnh" : "Đang tải ảnh"}</small></span>;
}

export function ClaimDetails({ claim, admin = false }) {
  return <div className="warranty-claim-details">
    <div className="record-top"><strong>Yêu cầu BH-{claim._id}</strong><Status value={claim.status} label={warrantyStatuses[claim.status]} /></div>
    <p className="warranty-multiline">{claim.description}</p>
    <small className="muted">Gửi lúc {timestamp(claim.created_at)}{claim.original_serial_number ? ` · ${warrantyIdentifierLabel(claim.original_serial_number)} khi tiếp nhận: ${claim.original_serial_number}` : ""}</small>
    {!!claim.images?.length && <div className="warranty-evidence-grid">{claim.images.map((filename, index) => <EvidenceImage key={filename} claimId={claim._id} filename={filename} index={index} />)}</div>}
    {claim.processing_notes && <p className="warranty-multiline"><strong>Tiến độ xử lý: </strong>{claim.processing_notes}</p>}
    {claim.resolution_notes && <div className={`warranty-result ${claim.status === "rejected" ? "warranty-result-rejected" : ""}`}>
      <strong>{claim.status === "rejected" ? "Lý do từ chối" : claim.resolution_type === "replacement" ? "Kết quả: Đổi mới cùng mã hàng" : "Kết quả: Sửa chữa"}</strong>
      <p className="warranty-multiline">{claim.resolution_notes}</p>
      {claim.replacement_serial_number && <small>{warrantyIdentifierLabel(claim.replacement_serial_number)} mới: {claim.replacement_serial_number}. Thời hạn bảo hành tiếp tục theo thẻ hiện tại.</small>}
      {admin && claim.replacement_stock_document_id && <p>Phiếu xuất kho số {claim.replacement_stock_document_id} · Hàng lỗi không cộng vào kho bán.</p>}
    </div>}
    <details className="warranty-history" open={admin}>
      <summary>Lịch sử xử lý ({claim.history?.length || 0})</summary>
      {claim.history?.length ? <ol>{[...claim.history].reverse().map(event => <li key={event.id}>
        <div><strong>{warrantyStatuses[event.next_status]}</strong><time dateTime={event.created_at}>{timestamp(event.created_at)}</time></div>
        <small>{event.actor_name || "PCMaker"}</small>
        <p className="warranty-multiline">{event.notes}</p>
        {admin && <small className={event.notification_status === "failed" ? "phone-field-error" : "muted"}>{emailStatuses[event.notification_status] || "Chưa cập nhật email"}</small>}
      </li>)}</ol> : <p className="muted">Yêu cầu được tạo trước khi có chức năng ghi lịch sử.</p>}
    </details>
  </div>;
}

export function WarrantyCardHeading({ warranty, admin = false }) {
  return <>
    <div className="warranty-card-heading">
      <span className="warranty-product-photo"><ProductPhoto product={{ name: warranty.product_name, images: warranty.images || [] }} /></span>
      <div><small className="warranty-category">{categoryNames[warranty.category_slug] || warranty.category_name || "Linh kiện"}</small><h3>{warranty.product_name}</h3><p>{warranty.sku} · {warranty.order_code}</p>
        {warranty.pc_code ? <><p className="warranty-pc-code">Mã bộ PC: <strong>{warranty.pc_code}</strong></p><details><summary>Định danh riêng khi sửa / đổi linh kiện</summary><p>{warrantyIdentifierLabel(warranty.serial_number)}: <strong>{warranty.serial_number}</strong></p></details></> : <p>{warrantyIdentifierLabel(warranty.serial_number)}: <strong>{warranty.serial_number}</strong></p>}
        {admin && <small>{warranty.customer_name} · {warranty.customer_email}</small>}</div>
      <Status value={warranty.status !== "active" ? warranty.status : warranty.is_expired ? "expired" : "active"} label={warranty.status === "active" && !warranty.has_started ? "Chưa tới ngày hiệu lực" : undefined} />
    </div>
    <p className="warranty-coverage"><ShieldCheck size={17} />{date(warranty.starts_at)} đến {date(warranty.expires_at)}</p>
    {warranty.notes && <div className="warranty-policy-snapshot"><strong>Chính sách / ghi chú trên thẻ</strong><p className="muted warranty-multiline">{warranty.notes}</p></div>}
  </>;
}

export function WarrantyFilters({ search, status, onSearch, onStatus }) {
  return <div className="warranty-filters">
    <label>Tìm bảo hành<input type="search" maxLength={150} placeholder="Mã bộ PC, linh kiện, mã đơn hoặc serial" value={search} onChange={event => onSearch(event.target.value)} /></label>
    <label>Trạng thái yêu cầu<select value={status} onChange={event => onStatus(event.target.value)}><option value="">Tất cả trạng thái</option>{Object.entries(warrantyStatuses).map(([value, label]) => <option value={value} key={value}>{label}</option>)}</select></label>
  </div>;
}

export function WarrantyPagination({ page, pages = 1, setPage, loading }) {
  return pages > 1 ? <nav className="pagination" aria-label="Trang bảo hành"><button className="button button-outline" disabled={loading || page <= 1} onClick={() => setPage(page - 1)}>Trước</button><span>Trang {page} / {pages}</span><button className="button button-outline" disabled={loading || page >= pages} onClick={() => setPage(page + 1)}>Sau</button></nav> : null;
}
