import { useEffect, useRef } from "react";
import { Clock3, Play, RefreshCw, LoaderCircle, ExternalLink } from "lucide-react";
import { api } from "../lib/api";
import { useApp } from "../lib/app-context";
import { useMutation, useResource } from "../lib/resources";
import { currency } from "../lib/format";
import { Notice } from "../components/UI";
import { ResourceState, Status } from "../components/CommerceUI";

const time = value => value ? new Intl.DateTimeFormat("vi-VN", { dateStyle: "short", timeStyle: "medium", timeZone: "Asia/Ho_Chi_Minh" }).format(new Date(value)) : "Chưa có";
const emptyRows = [];

// Retain loaded records while polling so expanded log details stay open.
function usePriceFeed(path) {
  return useResource(path, null, { refreshOnFocus: true, pollMs: 6000, keepPreviousData: true });
}

export default function AdminPriceUpdates() {
  const feed = usePriceFeed("/admin/scrape-logs/");
  const state = usePriceFeed("/admin/scrape-logs/status");
  const mutation = useMutation();
  const { notify, refreshCatalog } = useApp();
  const completed = useRef(null);
  const rows = feed.data?.data || emptyRows;
  const schedule = state.data?.data;
  const active = schedule?.running || rows.some(row => row.status === "running");
  useEffect(() => {
    const last = rows[0];
    if (last && last.status !== "running" && completed.current !== last._id) {
      completed.current = last._id;
      refreshCatalog();
    }
  }, [rows, refreshCatalog]);
  async function run() {
    const result = await mutation.run(() => api.post("/admin/scrape-logs/run"));
    if (result.ok) {
      notify(`Đã bắt đầu phiên cập nhật giá #${result.data.run_id}.`);
      feed.reload();
      state.reload();
    }
  }
  return <>
    <div className="panel-title">
      <div><h2>Cập nhật giá linh kiện</h2><p className="muted">Lấy giá từ đúng model đã đối chiếu tại cửa hàng nguồn.</p></div>
      <div className="management-actions">
        <button className="button button-outline" onClick={() => { feed.reload(); state.reload(); }}><RefreshCw size={16} />Làm mới</button>
        <button className="button button-primary" disabled={!schedule || active || mutation.busy} onClick={run}>
          {active || mutation.busy ? <LoaderCircle size={17} className="spin" /> : <Play size={17} />}
          {active ? "Đang cập nhật giá…" : mutation.busy ? "Đang bắt đầu…" : "Cập nhật giá ngay"}
        </button>
      </div>
    </div>
    {mutation.error && <Notice kind="error">{mutation.error}</Notice>}
    {state.error && <Notice kind="error">{state.error}</Notice>}
    {schedule && <section className="surface-panel price-schedule">
      <h3><Clock3 size={19} />Lịch cập nhật tự động</h3>
      <p>{schedule.enabled ? `Mỗi ${schedule.interval_hours} giờ khi backend đang chạy.` : "Lịch tự chạy đang tắt; bạn vẫn có thể cập nhật thủ công."}</p>
      <p className="muted">Lần kế tiếp: <strong>{schedule.enabled ? time(schedule.next_run_at) : "Chưa bật"}</strong></p>
      <p className="muted">Đã xác minh nguồn: <strong>{schedule.verified_products}/{schedule.total_products} linh kiện</strong>. Giá thay đổi quá {schedule.max_change_percent}% sẽ được ghi vào nhật ký để admin đối chiếu.</p>
      <p className="muted">Giá niêm yết của nguồn có thể thuộc hàng hết hoặc đặt trước. Tồn kho PCMaker được quản lý riêng.</p>
      {schedule.unresolved?.length > 0 && <details><summary>Linh kiện chưa có nguồn đã xác minh ({schedule.unresolved.length})</summary>
        {schedule.unresolved.map(p => <p key={p.sku}><strong>{p.sku}</strong>: {p.reason}</p>)}
      </details>}
    </section>}
    <ResourceState resource={feed} empty={!rows.length} emptyTitle="Chưa có phiên cập nhật giá" emptyDescription="Nhấn Cập nhật giá ngay để bắt đầu. Kết quả sẽ tự làm mới.">
      <div className="records-list">
        {rows.map(row => <details className="conversation-card" key={row._id}>
          <summary><strong>Phiên #{row._id} · {time(row.started_at)}</strong><Status value={row.status} label={row.status === "completed" ? "Đã chạy xong" : undefined} /></summary>
          <div className="crawler-logs">
            <p>{row.updated_count} cập nhật · {row.unchanged_count || 0} không đổi · {row.skipped_count || 0} cần đối chiếu · {Math.max(0, row.failed_count - (row.skipped_count || 0))} lỗi</p>
            <p className="muted">Kết thúc: {time(row.finished_at)}</p>
            {row.logs.map(log => <div key={log._id}>
              <strong>{log.product_name || `Linh kiện #${log.product_id}`} {log.sku && `· ${log.sku}`}</strong>
              <Status value={log.status} label={log.status === "unchanged" ? "Giá không đổi" : undefined} />
              <p>{log.message}</p>
              {log.new_price != null && <p>Giá trước: {currency(Number(log.old_price))} → Giá nguồn: <strong>{currency(log.new_price)}</strong></p>}
              {log.source_url && <a className="text-link" href={log.source_url} target="_blank" rel="noreferrer">{log.source_name || "Xem nguồn giá"}<ExternalLink size={14} /></a>}
            </div>)}
            {!row.logs.length && <p className="muted">{row.status === "running" ? "Đang đọc nguồn giá đầu tiên…" : "Phiên chưa có log chi tiết."}</p>}
          </div>
        </details>)}
      </div>
    </ResourceState>
  </>;
}
