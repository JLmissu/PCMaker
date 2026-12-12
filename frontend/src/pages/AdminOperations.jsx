import { useState } from "react";
import { Download, Plus, Upload } from "lucide-react";
import { api, errorMessage } from "../lib/api";
import { currency } from "../lib/format";
import { useApp } from "../lib/app-context";
import { useResource, useMutation, date } from "../lib/resources";
import { Field, PhoneField, ResourceState } from "../components/CommerceUI";
import { Dialog, Notice } from "../components/UI";

const currentYear=new Date().getFullYear();
const roles={admin:"Quản trị",employee:"Nhân viên",customer:"Khách hàng",shipper:"Shipper"};
const blankLine=()=>({product_id:"",quantity:1,unit_cost:0});
function DataTable({ headings, children }) {
  return <div className="table-scroll"><table className="data-table"><thead><tr>{headings.map(h=><th scope="col" key={h}>{h}</th>)}</tr></thead><tbody>{children}</tbody></table></div>;
}
async function download(path,name) {
  const response=await api.get(path,{responseType:"blob"});
  const url=URL.createObjectURL(response.data); const anchor=document.createElement("a");
  anchor.href=url; anchor.download=name; anchor.click(); setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function ExportButton({path,name,label="Xuất Excel"}) {
  const [busy,setBusy]=useState(false); const {notify}=useApp();
  return <button type="button" className="button button-outline" disabled={busy} onClick={async()=>{setBusy(true);try{await download(path,name);}catch(e){notify(errorMessage(e),"error");}finally{setBusy(false);}}}><Download size={16}/>{busy ? "Đang tải…" : label}</button>;
}

export function AdminInventory() {
  const resource=useResource("/admin/inventory"); const {notify,refreshCatalog}=useApp();
  const products=resource.data?.data?.products || [];
  const [page, setPage] = useState(1);
  const pageSize = 15;
  const pages = Math.max(1, Math.ceil(products.length / pageSize));
  const currentPage = Math.min(page, pages);
  const start = (currentPage - 1) * pageSize;
  const visibleProducts = products.slice(start, start + pageSize);
  const [editing,setEditing]=useState(false); const [kind,setKind]=useState("receipt"); const [items,setItems]=useState([blankLine()]);
  const [supplier,setSupplier]=useState(""); const [notes,setNotes]=useState("");
  const mutation=useMutation();
  const [requestKey,setRequestKey]=useState(()=>crypto.randomUUID());
  const changeLine=(i,key,value)=>setItems(current=>current.map((item,j)=>i===j ? {...item,[key]:value} : item));
  function open() {setRequestKey(crypto.randomUUID());setItems([blankLine()]);setNotes("");setSupplier("");mutation.clearError();setEditing(true);}
  async function preview(e) {
    const file=e.target.files?.[0]; e.target.value=""; if(!file)return;
    const data=new FormData();data.append("file",file);
    const response=await mutation.run(()=>api.post("/admin/inventory/import-preview",data,{headers:{"Content-Type":undefined}}));
    if(response.ok) {setItems(response.data.data.map(r=>({product_id:r.product_id,quantity:r.quantity,unit_cost:r.unit_cost})));notify(`Đã nạp ${response.data.data.length} dòng linh kiện từ Excel. Kiểm tra rồi bấm Lưu phiếu.`);}
  }
  async function submit(e) {
    e.preventDefault();
    const response=await mutation.run(()=>api.post("/admin/inventory/documents",{request_key:requestKey,movement_type:kind,items:items.map(i=>({...i,quantity:Number(i.quantity),unit_cost:String(i.unit_cost)})),supplier:supplier.trim() || null,notes:notes.trim()}));
    if(response.ok){setEditing(false);resource.reload();refreshCatalog();notify("Đã ghi phiếu và cập nhật tồn kho.");}
  }
  const totalQuantity = items.reduce((acc, i) => acc + (Number(i.quantity) || 0), 0);
  const totalCostValue = items.reduce((acc, i) => acc + (Number(i.quantity) || 0) * (Number(i.unit_cost) || 0), 0);
  return <>
    <div className="panel-title"><div><h2>Nhập & xuất kho</h2><p className="muted">Theo dõi từng biến động, từ nhập hàng đến xuất đơn và hoàn hàng.</p></div><div className="management-actions"><ExportButton path="/admin/inventory/template.xlsx" name="PCMaker_MauNhapKho.xlsx" label="Tải mẫu Excel"/><ExportButton path="/admin/inventory/export.xlsx" name="PCMaker_Kho.xlsx" label="Xuất báo cáo Excel"/><button className="button button-primary" onClick={open}><Plus size={16}/>Lập phiếu</button></div></div>
    <ResourceState resource={resource}><section className="surface-panel"><h3>Tồn kho hiện tại</h3><DataTable headings={["Mã hàng","Linh kiện","Tồn kho","Giá bán"]}>{visibleProducts.map(p=><tr key={p.id}><td>{p.sku}</td><td>{p.name}{!p.is_active && <small>Đã ngừng bán</small>}</td><td><strong>{p.stock_quantity}</strong></td><td>{currency(p.best_price)}</td></tr>)}{!products.length && <tr><td colSpan={4}>Chưa có linh kiện trong kho.</td></tr>}</DataTable>
      <nav className="pagination inventory-pagination" aria-label="Phân trang tồn kho">
        <span role="status">{products.length ? start + 1 : 0}–{Math.min(start + pageSize, products.length)} / {products.length} linh kiện · Trang {currentPage} / {pages}</span>
        <div className="row-actions">
          <button className="button button-outline" disabled={currentPage === 1} onClick={() => setPage(1)}>Đầu</button>
          <button className="button button-outline" disabled={currentPage === 1} onClick={() => setPage(currentPage - 1)}>Trước</button>
          <button className="button button-outline" disabled={currentPage >= pages} onClick={() => setPage(currentPage + 1)}>Sau</button>
          <button className="button button-outline" disabled={currentPage >= pages} onClick={() => setPage(pages)}>Cuối</button>
        </div>
      </nav>
    </section>
    </ResourceState>
    {editing && <Dialog title="Lập phiếu kho" wide onClose={()=>!mutation.busy && setEditing(false)}><form className="stack-form" onSubmit={submit}><fieldset disabled={mutation.busy}>
      <div className="form-grid"><Field id="stock-kind" label="Loại phiếu"><select id="stock-kind" value={kind} onChange={e=>setKind(e.target.value)}><option value="receipt">Nhập kho</option><option value="issue">Xuất kho (không phải đơn bán)</option></select></Field><Field id="stock-supplier" label="Nhà cung cấp (tùy chọn)" maxLength={200} value={supplier} onChange={e=>setSupplier(e.target.value)}/></div>
      <div className="surface-panel" style={{padding:"12px 16px", background:"var(--surface2)"}}>
        <div className="management-actions" style={{justifyContent:"space-between", flexWrap:"wrap", gap:"10px"}}>
          <div style={{display:"flex", gap:"10px", alignItems:"center", flexWrap:"wrap"}}>
            <ExportButton path="/admin/inventory/template.xlsx" name="PCMaker_MauNhapKho.xlsx" label="Tải file mẫu hiện đại (.xlsx)"/>
            <label className="button button-outline"><Upload size={16}/>Đọc từ file Excel<input className="visually-hidden" type="file" accept=".xlsx" onChange={preview}/></label>
          </div>
          <small className="muted">Hỗ trợ danh sách thả xuống chọn SKU, định dạng tiền tệ &amp; tự động kiểm tra mã hàng.</small>
        </div>
      </div>
      <div className="stock-editor-lines">{items.map((item,i)=><div className="stock-editor-line" key={i}>
        <Field id={`stock-product-${i}`} label={`Linh kiện ${i+1}`}><select id={`stock-product-${i}`} required value={item.product_id} onChange={e=>changeLine(i,"product_id",e.target.value)}><option value="">Chọn linh kiện</option>{products.map(p=><option key={p.id} value={p.id}>{p.sku} · {p.name} (tồn {p.stock_quantity})</option>)}</select></Field>
        <Field id={`stock-quantity-${i}`} label="Số lượng" type="number" required min={1} max={2147483647} step={1} value={item.quantity} onChange={e=>changeLine(i,"quantity",e.target.value)}/>
        <Field id={`stock-cost-${i}`} label="Giá nhập / đơn vị" type="number" min={0} step="0.01" value={item.unit_cost} onChange={e=>changeLine(i,"unit_cost",e.target.value)}/>
        <button className="text-button" type="button" disabled={items.length===1} onClick={()=>setItems(items.filter((_,j)=>j!==i))}>Bỏ dòng</button>
      </div>)}</div>
      <div className="management-actions" style={{justifyContent:"space-between", flexWrap:"wrap"}}>
        <button className="text-link" type="button" disabled={items.length>=250} onClick={()=>setItems([...items,blankLine()])}>+ Thêm linh kiện</button>
        <small className="muted">Tổng cộng: <strong>{items.length}</strong> mặt hàng · <strong>{totalQuantity}</strong> đơn vị · Tổng giá trị nhập: <strong>{currency(totalCostValue)}</strong></small>
      </div>
      <Field id="stock-note" label="Lý do / ghi chú" required minLength={3} maxLength={1000} value={notes} onChange={e=>setNotes(e.target.value)}/>
      {mutation.error && <Notice kind="error">{mutation.error}</Notice>}<button className="button button-primary">{mutation.busy ? "Đang ghi phiếu…" : "Lưu phiếu & cập nhật kho"}</button>
    </fieldset></form></Dialog>}
  </>;
}

export function AdminFinance() {
  const [year, setYear] = useState(currentYear);
  const resource = useResource("/admin/finance", { year });
  const data = resource.data?.data;

  return (
    <>
      <div className="panel-title">
        <div>
          <h2>Báo cáo doanh thu</h2>
          <p className="muted">Doanh thu từ đơn đã giao và thanh toán, gồm phí giao hàng. Các khoản hoàn tiền được theo dõi riêng.</p>
        </div>
        <div className="management-actions">
          <select aria-label="Năm báo cáo" value={year} onChange={(event) => setYear(Number(event.target.value))}>
            {Array.from({ length: 8 }, (_, i) => currentYear + 1 - i).map((value) => <option key={value} value={value}>{value}</option>)}
          </select>
          <ExportButton path={`/admin/finance/export.xlsx?year=${year}`} name={`PCMaker_DoanhThu_${year}.xlsx`} />
        </div>
      </div>
      <ResourceState resource={resource}>
        {data && <>
          <div className="stat-strip finance-stats">
            {[["Doanh thu", data.totals.revenue], ["Tiền đơn đã thu", data.totals.cash_in], ["Tiền đã hoàn", data.totals.cash_out]].map(
              ([label, value]) => <div key={label}><span>{label}</span><strong>{currency(value)}</strong></div>,
            )}
          </div>
          <section className="surface-panel">
            <h3>Doanh thu theo tháng · {year}</h3>
            <DataTable headings={["Tháng", "Doanh thu", "Tiền đơn đã thu", "Tiền đã hoàn"]}>
              {data.months.map((month) => <tr key={month.month}>
                <td>Tháng {month.month}</td><td>{currency(month.revenue)}</td>
                <td>{currency(month.cash_in)}</td><td>{currency(month.cash_out)}</td>
              </tr>)}
            </DataTable>
          </section>
          <section className="surface-panel">
            <h3>Giao dịch từ đơn hàng</h3>
            {data.entries.length ? <DataTable headings={["Ngày", "Đơn hàng", "Loại giao dịch", "Số tiền"]}>
              {data.entries.map((entry) => <tr key={entry.id}>
                <td>{date(entry.occurred_at)}</td><td>{entry.notes || `Đơn #${entry.order_id}`}</td>
                <td>{entry.entry_category}</td><td>{currency(entry.amount)}</td>
              </tr>)}
            </DataTable> : <p className="muted">Chưa có giao dịch đơn hàng trong năm này.</p>}
          </section>
        </>}
      </ResourceState>
    </>
  );
}

export function AdminPeople() {
  const [role,setRole]=useState("");const [search,setSearch]=useState("");const [page,setPage]=useState(1);
  const resource=useResource("/admin/users",{role:role || undefined,search:search || undefined,page});const rows=resource.data?.data || [];
  const [editor,setEditor]=useState(null);const [form,setForm]=useState({});const mutation=useMutation();const {notify}=useApp();
  function open(person) {mutation.clearError();setEditor({person});setForm({full_name:person?.full_name || "",email:person?.email || "",phone_number:person?.phone_number || "",role:person?.role || "employee",is_active:person?.is_active ?? true,password:""});}
  const change=key=>e=>setForm({...form,[key]:e.target.value});
  async function submit(e) {e.preventDefault();const body={full_name:form.full_name.trim(),phone_number:form.phone_number || null,role:form.role,is_active:form.is_active};const result=await mutation.run(()=>editor.person ? api.put(`/admin/users/${editor.person._id}`,body) : api.post("/admin/users",{...body,email:form.email.trim(),password:form.password}));if(result.ok){setEditor(null);resource.reload();notify("Đã lưu tài khoản.");}}
  return <><div className="panel-title"><h2>Nhân viên, khách hàng & shipper</h2><button className="button button-primary" onClick={()=>open(null)}><Plus size={16}/>Thêm tài khoản</button></div><div className="management-filters"><input aria-label="Tìm tên hoặc email" placeholder="Tìm tên hoặc email…" value={search} onChange={e=>{setSearch(e.target.value);setPage(1);}}/><select aria-label="Lọc vai trò" value={role} onChange={e=>{setRole(e.target.value);setPage(1);}}><option value="">Tất cả vai trò</option>{Object.entries(roles).map(([key,label])=><option value={key} key={key}>{label}</option>)}</select></div>
    <ResourceState resource={resource} empty={!rows.length} emptyTitle="Không có tài khoản phù hợp"><DataTable headings={["Họ tên","Email","Điện thoại","Vai trò","Trạng thái","Thao tác"]}>{rows.map(p=><tr key={p._id}><td>{p.full_name}</td><td>{p.email}</td><td>{p.phone_number || "—"}</td><td>{roles[p.role]}</td><td>{p.is_active?"Hoạt động":"Đã khóa"}</td><td><button className="text-link" onClick={()=>open(p)}>Chỉnh sửa</button></td></tr>)}</DataTable></ResourceState>
    <div className="pagination"><button className="button button-outline" disabled={page===1} onClick={()=>setPage(page-1)}>Trang trước</button><span>Trang {page} · {resource.data?.total || 0} tài khoản</span><button className="button button-outline" disabled={page*50>=(resource.data?.total || 0)} onClick={()=>setPage(page+1)}>Trang sau</button></div>
    {editor && <Dialog title={editor.person ? "Chỉnh sửa tài khoản" : "Thêm tài khoản"} onClose={()=>!mutation.busy && setEditor(null)}><form className="stack-form" onSubmit={submit}><fieldset disabled={mutation.busy}>
      <Field id="person-name" label="Họ tên" required maxLength={200} value={form.full_name} onChange={change("full_name")}/><Field id="person-email" label="Email" type="email" required disabled={Boolean(editor.person)} maxLength={254} value={form.email} onChange={change("email")}/>
      <PhoneField id="person-phone" label="Điện thoại" value={form.phone_number} onChange={change("phone_number")}/><Field id="person-role" label="Vai trò"><select id="person-role" value={form.role} onChange={change("role")}>{Object.entries(roles).map(([key,label])=><option key={key} value={key}>{label}</option>)}</select></Field>
      {!editor.person && <Field id="person-password" label="Mật khẩu ban đầu" type="password" autoComplete="new-password" required minLength={8} value={form.password} onChange={change("password")}/>}
      <label className="checkbox-label"><input type="checkbox" checked={form.is_active} onChange={e=>setForm({...form,is_active:e.target.checked})}/>Tài khoản đang hoạt động</label><small>Đổi vai trò hoặc khóa tài khoản sẽ thu hồi phiên đăng nhập. Shipper phải bàn giao đơn đang giao trước khi bị khóa.</small>
      {mutation.error && <Notice kind="error">{mutation.error}</Notice>}<button className="button button-primary">{mutation.busy?"Đang lưu…":"Lưu tài khoản"}</button>
    </fieldset></form></Dialog>}</>;
}
