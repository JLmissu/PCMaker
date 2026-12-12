import { useEffect, useRef, useState } from "react";
import { RefreshCw, Upload, X } from "lucide-react";
import { api } from "../lib/api";
import { useApp } from "../lib/app-context";
import { useMutation, useResource } from "../lib/resources";
import { AccountLayout, Field, ResourceState } from "../components/CommerceUI";
import { ClaimDetails, WarrantyCardHeading, WarrantyFilters, WarrantyPagination } from "../components/WarrantyDetails";
import { Dialog, Notice, Reveal } from "../components/UI";
import { warrantyIdentifierLabel } from "../lib/warranty";

function ClaimForm({ warranty, onClose, onSaved }) {
  const [description, setDescription] = useState("");
  const [files, setFiles] = useState([]);
  const objectUrls = useRef([]);
  const [error, setError] = useState("");
  const mutation = useMutation();
  useEffect(() => {
    const urls = objectUrls.current;
    return () => urls.forEach(url => URL.revokeObjectURL(url));
  }, []);
  function selectFiles(event) {
    const added = Array.from(event.target.files || []);
    event.target.value = "";
    if (files.length + added.length > 4) { setError("Chọn tối đa 4 ảnh cho mỗi yêu cầu."); return; }
    if (added.some(file => !["image/jpeg", "image/png", "image/webp"].includes(file.type) || file.size > 5 * 1024 * 1024 || file.size === 0)) {
      setError("Chọn ảnh JPG, PNG hoặc WebP, tối đa 5 MB mỗi ảnh."); return;
    }
    const selected = added.map(file => { const url = URL.createObjectURL(file); objectUrls.current.push(url); return { file, url }; });
    setError(""); setFiles([...files, ...selected]);
  }
  async function submit(event) {
    event.preventDefault();
    if (description.trim().length < 3) { setError("Mô tả lỗi cần ít nhất 3 ký tự."); return; }
    setError("");
    const form = new FormData();
    form.append("description", description.trim());
    files.forEach(entry => form.append("files", entry.file));
    const response = await mutation.run(() => api.post(`/warranties/${warranty._id}/claims/with-images`, form, { headers: { "Content-Type": undefined }, timeout: 60000 }));
    if (response.ok) onSaved();
  }
  return <Dialog title="Gửi yêu cầu bảo hành" onClose={mutation.busy ? () => {} : onClose}>
    <p className="dialog-description">{warranty.product_name} · {warrantyIdentifierLabel(warranty.serial_number)}: {warranty.serial_number}</p>
    <form className="stack-form" onSubmit={submit}><fieldset disabled={mutation.busy}>
      <Field id="claim-description" label="Mô tả lỗi và tình trạng linh kiện"><textarea id="claim-description" rows={4} required minLength={3} maxLength={10000} value={description} onChange={event => setDescription(event.target.value)} placeholder="Lỗi xuất hiện khi nào? Bạn đã thử kiểm tra những gì?" /></Field>
      <Field id="claim-photos" label="Ảnh tình trạng linh kiện (không bắt buộc)"><input id="claim-photos" type="file" accept="image/jpeg,image/png,image/webp" multiple onChange={selectFiles} /></Field>
      <small className="muted">Tối đa 4 ảnh, mỗi ảnh tối đa 5 MB. Chỉ bạn và quản trị viên được xem ảnh.</small>
      {!!files.length && <div className="warranty-upload-previews">{files.map((entry, index) => <figure key={entry.url}><img src={entry.url} alt={`Ảnh lỗi đã chọn ${index + 1}`} /><button type="button" className="icon-button" aria-label={`Bỏ ảnh ${index + 1}`} onClick={() => { URL.revokeObjectURL(entry.url); setFiles(files.filter((_, i) => i !== index)); }}><X size={16} /></button></figure>)}</div>}
      {(error || mutation.error) && <Notice kind="error">{error || mutation.error}</Notice>}
      <div className="dialog-actions"><button type="button" className="button button-outline" onClick={onClose}>Hủy</button><button className="button button-primary"><Upload size={16} />{mutation.busy ? "Đang gửi…" : "Gửi yêu cầu"}</button></div>
    </fieldset></form>
  </Dialog>;
}

export default function Warranties() {
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const resource = useResource("/warranties/my-warranties", { page, search, status: status || undefined }, { refreshOnFocus: true, pollMs: 30000, keepPreviousData: true });
  const { notify } = useApp();
  const [selected, setSelected] = useState(null);
  const rows = resource.data?.data || [];
  return <AccountLayout title="Bảo hành của tôi" description="Theo dõi thời hạn, gửi ảnh lỗi và xem tiến độ bảo hành từng linh kiện, kể cả linh kiện trong PC build sẵn.">
    <div className="panel-title"><h2>Thẻ bảo hành & yêu cầu hỗ trợ</h2><button className="button button-outline" disabled={resource.loading} onClick={resource.reload}><RefreshCw size={16} />Làm mới</button></div>
    <WarrantyFilters search={search} status={status} onSearch={value => { setSearch(value); setPage(1); }} onStatus={value => { setStatus(value); setPage(1); }} />
    <ResourceState resource={resource} empty={!rows.length} emptyTitle={search || status ? "Không có bảo hành phù hợp" : "Chưa có thẻ bảo hành"} emptyDescription="Cửa hàng cấp thẻ riêng theo mã nội bộ của từng linh kiện sau khi giao hàng. Với PC build sẵn, mỗi linh kiện trong bộ máy có thẻ và thời hạn riêng. Bạn có thể xem mã nội bộ trong chi tiết đơn mua.">
      <div className="records-list warranty-records">{rows.map(w => <Reveal as="article" className="record-card warranty-card" key={w._id}>
        <WarrantyCardHeading warranty={w} />
        <div className="record-bottom"><small className="muted">{w.has_open_claim ? "Đã có yêu cầu đang xử lý. Theo dõi tiến độ bên dưới." : "Mỗi sản phẩm có một yêu cầu đang xử lý tại một thời điểm."}</small><button className="button button-outline" disabled={!w.can_claim || w.has_open_claim} onClick={() => setSelected(w)}>Gửi yêu cầu bảo hành</button></div>
        {!!w.claims.length && <div className="warranty-claims">{w.claims.map(claim => <ClaimDetails key={claim._id} claim={claim} />)}</div>}
      </Reveal>)}</div>
    </ResourceState>
    <WarrantyPagination page={page} pages={resource.data?.pages} setPage={setPage} loading={resource.loading} />
    {selected && <ClaimForm warranty={selected} onClose={() => setSelected(null)} onSaved={() => { setSelected(null); resource.reload(); notify("Đã gửi yêu cầu. Bạn có thể theo dõi tiến độ tại đây."); }} />}
  </AccountLayout>;
}
