import { useRef, useState } from "react";
import { Download, FileSpreadsheet, LoaderCircle, Upload } from "lucide-react";
import { api, errorMessage } from "../lib/api";
import { currency, categoryNames } from "../lib/format";
import { Dialog, Notice } from "../components/UI";

const statusNames = { new: "Sẽ thêm mới", skipped: "Bỏ qua mã đã có", error: "Cần sửa" };

export default function AdminProductImport({ onClose, onImported }) {
  const input = useRef(null);
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  async function template() {
    setBusy("template"); setError("");
    try {
      const response = await api.get("/products/admin/import-template.xlsx", { responseType: "blob" });
      const url = URL.createObjectURL(response.data);
      const anchor = document.createElement("a");
      anchor.href = url; anchor.download = "PCMaker_MauNhapSanPham.xlsx"; anchor.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (failure) { setError(errorMessage(failure)); }
    finally { setBusy(""); }
  }

  async function inspect(selected = file) {
    setPreview(null); setError(""); setFile(selected || null);
    if (!selected) return;
    if (!selected.name.toLowerCase().endsWith(".xlsx") || selected.size > 5 * 1024 * 1024 || !selected.size) {
      setError("Chọn file .xlsx không trống, tối đa 5 MB."); return;
    }
    const data = new FormData(); data.append("file", selected);
    setBusy("preview");
    try {
      const response = await api.post("/products/admin/import-preview", data, { headers: { "Content-Type": undefined }, timeout: 60000 });
      setPreview(response.data.data);
    } catch (failure) { setError(errorMessage(failure)); }
    finally { setBusy(""); }
  }

  async function confirm() {
    if (!file || !preview?.can_import || busy) return;
    setBusy("import"); setError("");
    const data = new FormData(); data.append("file", file); data.append("digest", preview.digest);
    try {
      const response = await api.post("/products/admin/import-excel", data, { headers: { "Content-Type": undefined }, timeout: 120000 });
      onImported(response.data.data);
    } catch (failure) {
      setError(errorMessage(failure));
      setPreview(null);
    } finally { setBusy(""); }
  }

  return <Dialog title="Nhập sản phẩm từ Excel" wide className="product-import-dialog" onClose={() => { if (!busy) onClose(); }}>
    <div className="product-import-content" aria-busy={Boolean(busy)}>
      <p className="muted">Tải file mẫu, điền sản phẩm rồi chọn file để kiểm tra. Tối đa 500 mã mới mỗi lần.</p>
      <div className="management-actions product-import-tools">
        <button className="button button-outline" disabled={Boolean(busy)} onClick={template}><Download size={17} />{busy === "template" ? "Đang tải mẫu…" : "Tải file mẫu"}</button>
        <button className="button button-primary" disabled={Boolean(busy)} onClick={() => input.current?.click()}><Upload size={17} />{file ? "Chọn file khác" : "Chọn file Excel"}</button>
        <input ref={input} hidden className="product-import-file" type="file" accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" aria-label="File Excel sản phẩm" disabled={Boolean(busy)} onChange={e => { const selected = e.target.files?.[0]; e.target.value = ""; inspect(selected); }} />
      </div>
      {file && <p className="product-import-filename"><FileSpreadsheet size={18} /><span>{file.name}</span><small>{Math.ceil(file.size / 1024)} KB</small></p>}
      <p className="small muted">Mã hàng đã tồn tại được bỏ qua. Tồn kho để trống là 0; giá và tồn của mã cũ được giữ nguyên. Ảnh dùng đường dẫn, thông số điền trong sheet “Thong so” hoặc cột JSON.</p>
      {busy && <Notice><LoaderCircle size={16} className="spin" /> {busy === "import" ? "Đang thêm sản phẩm…" : busy === "preview" ? "Đang kiểm tra từng dòng…" : "Đang tạo file mẫu…"}</Notice>}
      {error && <Notice kind="error">{error}</Notice>}
      {preview && <>
        <div className="product-import-counts" aria-live="polite"><span><strong>{preview.counts.new}</strong> thêm mới</span><span><strong>{preview.counts.skipped}</strong> bỏ qua</span><span><strong>{preview.error_count}</strong> lỗi cần sửa</span></div>
        {preview.error_count > 0 ? <Notice kind="error">Chưa thể nhập. Sửa các lỗi dưới đây rồi chọn lại file; chưa có sản phẩm nào được thêm.</Notice> : !preview.counts.new ? <Notice>Toàn bộ mã hàng trong file đã tồn tại. Không có sản phẩm mới để nhập.</Notice> : <Notice>Đã kiểm tra {preview.total} dòng. Xem lại danh sách trước khi xác nhận.</Notice>}
        {preview.errors.length > 0 && <div className="product-import-errors" role="region" aria-label="Lỗi trong file Excel"><ul>{preview.errors.map((item, index) => <li key={index}><strong>{item.sheet}, dòng {item.row}{item.sku ? ` (${item.sku})` : ""}:</strong> {item.message}</li>)}</ul>{preview.error_count > preview.errors.length && <p>Còn {preview.error_count - preview.errors.length} lỗi. File đang hiển thị 200 lỗi đầu tiên.</p>}</div>}
        <div className="table-scroll product-import-preview"><table className="data-table"><thead><tr>{["Dòng", "Sản phẩm", "Danh mục", "Giá bán", "Tồn đầu kỳ", "Kết quả"].map(label => <th scope="col" key={label}>{label}</th>)}</tr></thead><tbody>{preview.rows.map(row => <tr key={row.row}><td>{row.row}</td><td><strong>{row.name || "Chưa có tên"}</strong><small>{row.sku}</small>{row.warnings.map(warning => <small className="product-import-warning" key={warning}>{warning}</small>)}</td><td>{categoryNames[row.category_slug] || row.category_slug || "—"}</td><td>{row.best_price == null ? "—" : currency(row.best_price)}</td><td>{row.stock_quantity ?? "—"}</td><td><span className={`product-import-status is-${row.status}`}>{statusNames[row.status]}</span></td></tr>)}</tbody></table></div>
      </>}
      <div className="dialog-actions">
        <button className="button button-outline" disabled={Boolean(busy)} onClick={onClose}>Đóng</button>
        {file && !preview && <button className="button button-outline" disabled={Boolean(busy)} onClick={() => inspect()}>Kiểm tra lại file</button>}
        <button className="button button-primary" disabled={Boolean(busy) || !preview?.can_import} onClick={confirm}>{busy === "import" ? "Đang thêm…" : `Xác nhận thêm ${preview?.counts.new || 0} sản phẩm`}</button>
      </div>
    </div>
  </Dialog>;
}
