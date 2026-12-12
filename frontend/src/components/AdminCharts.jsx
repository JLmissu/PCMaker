import { currency } from "../lib/format";
import { statusNames } from "../lib/resources";

const statusColors = {
  pending: "#d9b866", picking: "#a6a5da", shipping: "#7db5d1",
  delivered: "var(--accent)", returned: "#d49a81", cancelled: "var(--muted)",
};
const compact = new Intl.NumberFormat("vi-VN", { notation: "compact", maximumFractionDigits: 1 });

export function RevenueChart({ months, year }) {
  const values = months.map(month => Number(month.revenue) || 0);
  const max = Math.max(1, ...values), min = Math.min(0, ...values);
  const scale = 180 / (max - min);
  const baseline = 24 + max * scale;
  const step = 630 / Math.max(1, months.length);
  const ticks = [max, (max + min) / 2, min];
  const hasRevenue = values.some(value => value !== 0);
  return <>
    <p className="muted chart-description">Đơn đã giao và thanh toán, gồm phí giao hàng. Đơn đã hoàn tiền được loại khỏi doanh thu.</p>
    {hasRevenue ? <div className="revenue-chart-scroll" tabIndex={0} role="region" aria-label="Biểu đồ doanh thu, có thể cuộn ngang">
      <svg className="revenue-chart" viewBox="0 0 720 240" role="img" aria-label={`Doanh thu từng tháng năm ${year}. Xem bảng số liệu bên dưới biểu đồ.`}>
        {ticks.map((value, index) => {
          const y = 24 + (max - value) * scale;
          return <g key={index}><line x1="75" x2="705" y1={y} y2={y} className="chart-gridline" /><text x="65" y={y + 4} textAnchor="end" className="chart-axis">{compact.format(value)}</text></g>;
        })}
        <line x1="75" x2="705" y1={baseline} y2={baseline} className="chart-baseline" />
        {months.map((month, index) => <g key={month.month}>
          <rect x={75 + index * step + step * 0.2} y={24 + (max - Math.max(0, values[index])) * scale} width={step * 0.6} height={Math.abs(values[index]) * scale} rx="2" className={`revenue-bar${values[index] < 0 ? " negative" : ""}`}>
            <title>Tháng {month.month}: {currency(values[index])}</title>
          </rect>
          <text x={75 + (index + 0.5) * step} y="228" textAnchor="middle" className="chart-axis">T{month.month}</text>
        </g>)}
      </svg>
    </div> : <p className="chart-empty">Chưa có doanh thu được ghi nhận trong năm {year}.</p>}
    <details className="chart-data"><summary>Xem doanh thu từng tháng</summary>
      <div className="table-scroll"><table className="data-table"><caption className="sr-only">Doanh thu theo tháng năm {year}</caption><thead><tr><th scope="col">Tháng</th><th scope="col">Doanh thu</th></tr></thead><tbody>
        {months.map(month => <tr key={month.month}><th scope="row">Tháng {month.month}</th><td>{currency(month.revenue)}</td></tr>)}
      </tbody></table></div>
    </details>
  </>;
}

export function OrderStatusChart({ breakdown = {} }) {
  const entries = Object.entries(breakdown).filter(([, count]) => count > 0);
  const total = entries.reduce((sum, [, count]) => sum + Number(count), 0);
  let offset = 0;
  const segments = entries.map(([status, count]) => {
    const percent = Number(count) / total * 100;
    const segment = { status, count, percent, offset, color: statusColors[status] || "var(--muted)" };
    offset += percent;
    return segment;
  });
  if (!total) return <p className="chart-empty">Chưa có đơn hàng để thống kê.</p>;
  return <div className="order-status-chart">
    <svg viewBox="0 0 200 200" role="img" aria-label={`Biểu đồ tròn trạng thái của ${total} đơn hàng. Chi tiết nằm trong chú giải.`}>
      <circle cx="100" cy="100" r="70" fill="none" stroke="var(--border)" strokeWidth="22" />
      {segments.map(segment => <circle key={segment.status} cx="100" cy="100" r="70" fill="none" stroke={segment.color} strokeWidth="22" pathLength="100" strokeDasharray={`${segment.percent} ${100 - segment.percent}`} strokeDashoffset={-segment.offset} transform="rotate(-90 100 100)">
        <title>{statusNames[segment.status] || segment.status}: {segment.count} đơn</title>
      </circle>)}
      <text x="100" y="99" textAnchor="middle" className="donut-total">{total}</text>
      <text x="100" y="122" textAnchor="middle" className="chart-axis">đơn hàng</text>
    </svg>
    <ul className="chart-legend">{segments.map(segment => <li key={segment.status}>
      <span className="chart-swatch" style={{ background: segment.color }} aria-hidden="true" />
      <span>{statusNames[segment.status] || segment.status}</span>
      <strong>{segment.count} <small>({segment.percent.toLocaleString("vi-VN", { maximumFractionDigits: 1 })}%)</small></strong>
    </li>)}</ul>
  </div>;
}
