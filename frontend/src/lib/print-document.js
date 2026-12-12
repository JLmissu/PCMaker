import { categoryNames, currency, productName, specSummary, uncheckedLabels } from "./format";
import { imageUrl } from "./api";

const DIGITS = ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"];

function readTriple(num, showZeroHundred) {
  const hundred = Math.floor(num / 100);
  const ten = Math.floor((num % 100) / 10);
  const unit = num % 10;
  const parts = [];
  if (hundred > 0 || showZeroHundred) {
    parts.push(`${DIGITS[hundred]} trăm`);
  }
  if (ten > 1) {
    parts.push(`${DIGITS[ten]} mươi`);
    if (unit === 1) parts.push("mốt");
    else if (unit === 4) parts.push("tư");
    else if (unit === 5) parts.push("lăm");
    else if (unit > 0) parts.push(DIGITS[unit]);
  } else if (ten === 1) {
    parts.push("mười");
    if (unit === 5) parts.push("lăm");
    else if (unit > 0) parts.push(DIGITS[unit]);
  } else if (ten === 0 && unit > 0) {
    if (parts.length > 0) parts.push("lẻ");
    parts.push(DIGITS[unit]);
  }
  return parts.join(" ");
}

export function vietnameseMoneyWords(amount = 0) {
  const value = Math.round(Math.max(0, Number(amount) || 0));
  if (value === 0) return "Không đồng";
  const units = ["", "nghìn", "triệu", "tỷ", "nghìn tỷ"];
  const groups = [];
  let remaining = value;
  while (remaining > 0) {
    groups.push(remaining % 1000);
    remaining = Math.floor(remaining / 1000);
  }
  const words = [];
  for (let i = groups.length - 1; i >= 0; i -= 1) {
    const group = groups[i];
    if (group === 0) continue;
    const showZeroHundred = i < groups.length - 1;
    const text = readTriple(group, showZeroHundred);
    if (text) words.push(`${text}${units[i] ? ` ${units[i]}` : ""}`);
  }
  const sentence = `${words.join(" ")} đồng chẵn`.trim();
  return sentence.charAt(0).toUpperCase() + sentence.slice(1);
}

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function defaultWarrantyMonths(categorySlug, specs) {
  if (specs?.warranty_months) return Number(specs.warranty_months);
  if (["case", "cooler"].includes(categorySlug)) return 12;
  return 36;
}

function formatDateTime(value) {
  const d = value ? new Date(value) : new Date();
  return d.toLocaleString("vi-VN", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function formatDateOnly(value) {
  if (!value) return "—";
  return new Date(value).toLocaleDateString("vi-VN", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  });
}

function openPrintDocument(title, bodyHtml) {
  const printWindow = window.open("", "_blank", "width=1024,height=840");
  if (!printWindow) {
    window.alert("Trình duyệt đang chặn cửa sổ bật lên (Pop-up). Vui lòng cho phép mở cửa sổ để xuất bản in / PDF.");
    return;
  }
  const html = `<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8" />
  <title>${escapeHtml(title)}</title>
  <style>
    @page { size: A4 portrait; margin: 12mm; }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      padding: 0;
      font-family: "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
      color: #0f172a;
      background: #f1f5f9;
      font-size: 12.5px;
      line-height: 1.45;
    }
    .toolbar {
      position: sticky;
      top: 0;
      z-index: 10;
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 12px 24px;
      background: #0f172a;
      color: #f8fafc;
      box-shadow: 0 2px 10px rgba(15, 23, 42, 0.2);
    }
    .toolbar-actions { display: flex; gap: 10px; }
    .btn {
      border: none;
      border-radius: 6px;
      padding: 8px 16px;
      font-weight: 600;
      font-size: 13px;
      cursor: pointer;
    }
    .btn-primary { background: #dc2626; color: #ffffff; }
    .btn-secondary { background: #334155; color: #f8fafc; }
    .sheet {
      max-width: 210mm;
      margin: 20px auto;
      background: #ffffff;
      padding: 24px 28px;
      border-radius: 8px;
      box-shadow: 0 6px 24px rgba(15, 23, 42, 0.08);
    }
    .header {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      border-bottom: 2px solid #dc2626;
      padding-bottom: 14px;
      margin-bottom: 16px;
    }
    .brand-title {
      font-size: 22px;
      font-weight: 800;
      letter-spacing: -0.02em;
      color: #0f172a;
      margin: 0 0 4px 0;
    }
    .brand-title span { color: #dc2626; }
    .brand-meta { color: #475569; font-size: 11.5px; margin: 2px 0; }
    .doc-badge {
      text-align: right;
    }
    .doc-type {
      display: inline-block;
      background: #fef2f2;
      color: #b91c1c;
      border: 1px solid #fecaca;
      padding: 4px 10px;
      font-weight: 700;
      font-size: 12px;
      border-radius: 4px;
      text-transform: uppercase;
      margin-bottom: 6px;
    }
    .meta-grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 14px;
      background: #f8fafc;
      border: 1px solid #e2e8f0;
      border-radius: 6px;
      padding: 12px 14px;
      margin-bottom: 16px;
    }
    .meta-box h4 {
      margin: 0 0 6px 0;
      font-size: 11.5px;
      text-transform: uppercase;
      color: #64748b;
      letter-spacing: 0.04em;
    }
    .meta-box p { margin: 3px 0; font-size: 12px; }
    table.items-table {
      width: 100%;
      border-collapse: collapse;
      margin-bottom: 16px;
    }
    table.items-table th {
      background: #0f172a;
      color: #ffffff;
      font-weight: 600;
      font-size: 11.5px;
      text-transform: uppercase;
      padding: 8px 8px;
      border: 1px solid #0f172a;
      text-align: left;
    }
    table.items-table td {
      padding: 8px 8px;
      border: 1px solid #cbd5e1;
      vertical-align: middle;
      font-size: 12px;
    }
    table.items-table tr:nth-child(even) td { background: #f8fafc; }
    .col-center { text-align: center !important; }
    .col-right { text-align: right !important; }
    .thumb {
      width: 42px;
      height: 42px;
      object-fit: contain;
      border: 1px solid #e2e8f0;
      border-radius: 4px;
      background: #fff;
    }
    .sku-code {
      font-family: Consolas, monospace;
      font-size: 11px;
      color: #334155;
      background: #f1f5f9;
      padding: 2px 5px;
      border-radius: 3px;
    }
    .sub-spec {
      display: block;
      color: #64748b;
      font-size: 11px;
      margin-top: 2px;
    }
    .summary-wrap {
      display: flex;
      justify-content: space-between;
      gap: 20px;
      margin-bottom: 16px;
    }
    .notes-box {
      flex: 1.2;
      border: 1px solid #e2e8f0;
      border-radius: 6px;
      padding: 10px 12px;
      background: #fffbeb;
      font-size: 11.5px;
    }
    .notes-box h4 { margin: 0 0 6px 0; font-size: 12px; color: #92400e; }
    .notes-box ul { margin: 4px 0 0 16px; padding: 0; }
    .notes-box li { margin-bottom: 3px; }
    .totals-box {
      flex: 1;
      border: 1px solid #cbd5e1;
      border-radius: 6px;
      padding: 10px 14px;
      background: #f8fafc;
    }
    .total-row {
      display: flex;
      justify-content: space-between;
      padding: 4px 0;
      font-size: 12.5px;
    }
    .total-row.final {
      border-top: 2px solid #0f172a;
      margin-top: 6px;
      padding-top: 8px;
      font-size: 15px;
      font-weight: 800;
      color: #dc2626;
    }
    .money-words {
      margin-top: 6px;
      font-style: italic;
      font-size: 11.5px;
      color: #334155;
      text-align: right;
    }
    .warranty-section {
      margin-top: 14px;
      margin-bottom: 16px;
    }
    .warranty-section h3 {
      font-size: 13px;
      text-transform: uppercase;
      margin: 0 0 8px 0;
      color: #0f172a;
      border-left: 4px solid #dc2626;
      padding-left: 8px;
    }
    .signatures {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 12px;
      text-align: center;
      margin-top: 22px;
      page-break-inside: avoid;
    }
    .sig-block strong { display: block; font-size: 12px; }
    .sig-block small { color: #64748b; font-size: 11px; }
    .sig-space { height: 65px; }
    @media print {
      body { background: #ffffff; }
      .toolbar { display: none !important; }
      .sheet {
        max-width: none;
        margin: 0;
        padding: 0;
        box-shadow: none;
        border-radius: 0;
      }
    }
  </style>
</head>
<body>
  <div class="toolbar">
    <div>
      <strong>${escapeHtml(title)}</strong> — Chọn máy in hoặc chọn <em>"Save as PDF" (Lưu dưới dạng PDF)</em> để tải tệp PDF chuẩn A4.
    </div>
    <div class="toolbar-actions">
      <button class="btn btn-primary" onclick="window.print()">In / Lưu tệp PDF</button>
      <button class="btn btn-secondary" onclick="window.close()">Đóng</button>
    </div>
  </div>
  <div class="sheet">
    ${bodyHtml}
  </div>
  <script>
    window.addEventListener("load", function () {
      setTimeout(function () { window.print(); }, 350);
    });
  </script>
</body>
</html>`;
  printWindow.document.open();
  printWindow.document.write(html);
  printWindow.document.close();
}

export function exportBuildQuotePDF(items, total, compatibility, user = null) {
  const now = new Date();
  const quoteCode = `BG-${now.getFullYear()}${String(now.getMonth() + 1).padStart(2, "0")}${String(now.getDate()).padStart(2, "0")}-${String(now.getHours()).padStart(2, "0")}${String(now.getMinutes()).padStart(2, "0")}`;
  const compatText = compatibility
    ? {
        compatible: "Tương thích hoàn toàn theo thông số kỹ thuật đã kiểm tra.",
        warning: "Tương thích nhưng có lưu ý kỹ thuật cần kiểm tra thêm.",
        incomplete: "Cấu hình chưa đủ linh kiện bắt buộc.",
        incompatible: "Phát hiện xung đột tương thích phần cứng.",
      }[compatibility.status] || "Chưa xác nhận tương thích."
    : "Chưa có kết quả kiểm tra tương thích.";

  const buyCount = items.reduce(
    (sum, i) => sum + (i.owned || i.external ? 0 : Number(i.quantity || 1)),
    0,
  );
  const ownedCount = items.filter((i) => i.owned || i.external).length;

  const rowsHtml = items
    .map((item, idx) => {
      const isOwned = Boolean(item.owned || item.external);
      const unitPrice = isOwned ? 0 : Number(item.best_price ?? item.price ?? 0);
      const qty = Number(item.quantity || 1);
      const lineTotal = unitPrice * qty;
      const warrantyMonths = isOwned ? 0 : defaultWarrantyMonths(item.category_slug, item.specs);
      const photo = item.images?.[0] ? imageUrl(item.images[0]) : "";
      return `<tr>
        <td class="col-center">${idx + 1}</td>
        <td class="col-center">
          ${photo ? `<img class="thumb" src="${escapeHtml(photo)}" alt="" />` : "—"}
        </td>
        <td><span class="sku-code">${escapeHtml(item.sku || "—")}</span></td>
        <td>
          <strong>${escapeHtml(productName(item))}</strong>${isOwned ? ' <span class="sku-code" style="color:#15803d;background:#dcfce7;">Đã có sẵn · 0 ₫</span>' : ""}
          <span class="sub-spec">${escapeHtml(categoryNames[item.category_slug] || item.category_slug)} · ${escapeHtml(specSummary(item))}</span>
        </td>
        <td class="col-center">${isOwned ? "—" : `${warrantyMonths} tháng`}</td>
        <td class="col-center"><strong>${qty}</strong></td>
        <td class="col-right">${escapeHtml(currency(unitPrice))}</td>
        <td class="col-right"><strong>${escapeHtml(currency(lineTotal))}</strong></td>
      </tr>`;
    })
    .join("");

  const issuesHtml = (compatibility?.issues || [])
    .map((issue) => `<li>${escapeHtml(issue.message)}</li>`)
    .join("");
  const uncheckedHtml = (compatibility?.unchecked_checks || [])
    .map((k) => uncheckedLabels[k] || k)
    .join(", ");

  const bodyHtml = `
    <div class="header">
      <div>
        <h1 class="brand-title">PC<span>Maker</span> Hardware &amp; Custom PC</h1>
        <p class="brand-meta">Hệ thống Xây dựng Cấu hình Máy tính &amp; Linh kiện Chính hãng</p>
        <p class="brand-meta">Hotline: 1900 6868 · Email: support@pcmaker.vn · Website: pcmaker.vn</p>
      </div>
      <div class="doc-badge">
        <div class="doc-type">Bảng Báo Giá Cấu Hình PC</div>
        <p class="brand-meta"><strong>Số báo giá:</strong> ${escapeHtml(quoteCode)}</p>
        <p class="brand-meta"><strong>Ngày lập:</strong> ${escapeHtml(formatDateTime(now))}</p>
      </div>
    </div>

    <div class="meta-grid">
      <div class="meta-box">
        <h4>Thông tin khách hàng</h4>
        <p><strong>Khách hàng:</strong> ${escapeHtml(user?.full_name || "Khách hàng lẻ / Tham khảo cấu hình")}</p>
        <p><strong>Email:</strong> ${escapeHtml(user?.email || "—")}</p>
        <p><strong>Số điện thoại:</strong> ${escapeHtml(user?.phone_number || "—")}</p>
      </div>
      <div class="meta-box">
        <h4>Chính sách áp dụng tại PCMaker</h4>
        <p><strong>Vận chuyển:</strong> Miễn phí giao hàng nội tỉnh (0₫)</p>
        <p><strong>Lắp ráp &amp; Cài đặt:</strong> Miễn phí lắp ráp, đi dây gọn &amp; kiểm tra nhiệt độ</p>
        <p><strong>Bảo hành:</strong> Theo từng mã linh kiện chính hãng + thẻ bảo hành điện tử</p>
      </div>
    </div>

    <table class="items-table">
      <thead>
        <tr>
          <th class="col-center" style="width: 36px;">STT</th>
          <th class="col-center" style="width: 54px;">Ảnh</th>
          <th style="width: 110px;">Mã SKU</th>
          <th>Tên linh kiện &amp; Thông số kỹ thuật</th>
          <th class="col-center" style="width: 78px;">Bảo hành</th>
          <th class="col-center" style="width: 44px;">SL</th>
          <th class="col-right" style="width: 105px;">Đơn giá</th>
          <th class="col-right" style="width: 115px;">Thành tiền</th>
        </tr>
      </thead>
      <tbody>
        ${rowsHtml}
      </tbody>
    </table>

    <div class="summary-wrap">
      <div class="notes-box">
        <h4>Đánh giá kỹ thuật &amp; Tương thích phần cứng</h4>
        <p><strong>Trạng thái:</strong> ${escapeHtml(compatText)}</p>
        ${issuesHtml ? `<ul>${issuesHtml}</ul>` : ""}
        ${uncheckedHtml ? `<p style="margin-top:4px;color:#475569;"><em>Hạng mục kiểm tra khi lắp thực tế:</em> ${escapeHtml(uncheckedHtml)}</p>` : ""}
        <p style="margin-top:6px;color:#475569;">* Báo giá có giá trị tham khảo tại thời điểm in. Giá bán và tồn kho được khóa chính thức khi xác nhận đặt hàng.</p>
      </div>
      <div class="totals-box">
        <div class="total-row">
          <span>Tổng tiền linh kiện mua thêm (${buyCount} sản phẩm${ownedCount > 0 ? `, ${ownedCount} đã có sẵn` : ""}):</span>
          <strong>${escapeHtml(currency(total))}</strong>
        </div>
        <div class="total-row">
          <span>Phí vận chuyển nội tỉnh:</span>
          <strong style="color:#15803d;">Miễn phí (0 ₫)</strong>
        </div>
        <div class="total-row final">
          <span>TỔNG CỘNG DỰ KIẾN:</span>
          <span>${escapeHtml(currency(total))}</span>
        </div>
        <div class="money-words">
          Bằng chữ: ${escapeHtml(vietnameseMoneyWords(total))}
        </div>
      </div>
    </div>

    <div class="signatures">
      <div class="sig-block">
        <strong>Tư vấn viên / Người lập</strong>
        <small>(Ký, ghi rõ họ tên)</small>
        <div class="sig-space"></div>
        <span>Hệ thống PCMaker AI</span>
      </div>
      <div class="sig-block">
        <strong>Kỹ thuật viên kiểm duyệt</strong>
        <small>(Ký xác nhận tương thích)</small>
        <div class="sig-space"></div>
      </div>
      <div class="sig-block">
        <strong>Khách hàng xác nhận</strong>
        <small>(Ký, ghi rõ họ tên)</small>
        <div class="sig-space"></div>
        <span>${escapeHtml(user?.full_name || "")}</span>
      </div>
    </div>
  `;

  openPrintDocument(`Bao-gia-PCMaker-${quoteCode}`, bodyHtml);
}

export function exportOrderInvoicePDF(order, paymentLabel = "") {
  const items = order.items || [];
  const warranties = order.warranties || [];
  const address = order.shipping_address || {};
  const fullAddress = [address.address_line, address.ward, address.district, address.province]
    .filter(Boolean)
    .join(", ");
  const rawSubtotal = Number(order.raw_subtotal ?? order.subtotal ?? 0);
  const discountAmount = Number(order.discount_amount ?? 0);
  const shippingFee = Number(order.shipping_fee ?? 0);
  const totalAmount = Number(order.total_amount ?? 0);

  const itemRowsHtml = items
    .map((item, idx) => {
      const unitPrice = Number(item.price || 0);
      const qty = Number(item.quantity || 1);
      const lineTotal = unitPrice * qty;
      const codeRange =
        qty > 1
          ? `${item.internal_code_start || ""} → ${item.internal_code_end || ""}`
          : item.internal_code_start || "—";
      return `<tr>
        <td class="col-center">${idx + 1}</td>
        <td><span class="sku-code">${escapeHtml(item.sku || "—")}</span></td>
        <td>
          <strong>${escapeHtml(item.product_name)}</strong>
          ${item.pc_group_name ? `<span class="sub-spec">Thuộc bộ: ${escapeHtml(item.pc_group_name)} (${escapeHtml(item.pc_group_id || "")})</span>` : ""}
        </td>
        <td><span class="sku-code">${escapeHtml(codeRange)}</span></td>
        <td class="col-center"><strong>${qty}</strong></td>
        <td class="col-right">${escapeHtml(currency(unitPrice))}</td>
        <td class="col-right"><strong>${escapeHtml(currency(lineTotal))}</strong></td>
      </tr>`;
    })
    .join("");

  const warrantyRowsHtml = warranties
    .map(
      (w, idx) => `<tr>
        <td class="col-center">${idx + 1}</td>
        <td><strong>${escapeHtml(w.product_name)}</strong> <span class="sku-code">${escapeHtml(w.sku)}</span></td>
        <td><span class="sku-code">${escapeHtml(w.serial_number)}</span></td>
        <td class="col-center">${escapeHtml(formatDateOnly(w.starts_at))}</td>
        <td class="col-center"><strong>${escapeHtml(formatDateOnly(w.expires_at))}</strong></td>
        <td class="col-center">${w.status === "active" ? "Còn hiệu lực" : escapeHtml(w.status)}</td>
      </tr>`,
    )
    .join("");

  const bodyHtml = `
    <div class="header">
      <div>
        <h1 class="brand-title">PC<span>Maker</span> Hardware &amp; Custom PC</h1>
        <p class="brand-meta">Phiếu Xuất Kho Kiêm Chứng Nhận Bảo Hành Điện Tử Chính Hãng</p>
        <p class="brand-meta">Hotline: 1900 6868 · Tra cứu bảo hành trực tuyến tại: Tài khoản &gt; Bảo hành</p>
      </div>
      <div class="doc-badge">
        <div class="doc-type">Phiếu Xuất Kho &amp; Bảo Hành</div>
        <p class="brand-meta"><strong>Mã đơn hàng:</strong> ${escapeHtml(order.order_code)}</p>
        <p class="brand-meta"><strong>Ngày đặt:</strong> ${escapeHtml(formatDateTime(order.created_at))}</p>
        ${order.delivered_at ? `<p class="brand-meta"><strong>Ngày giao:</strong> ${escapeHtml(formatDateTime(order.delivered_at))}</p>` : ""}
      </div>
    </div>

    <div class="meta-grid">
      <div class="meta-box">
        <h4>Thông tin người nhận hàng</h4>
        <p><strong>Họ và tên:</strong> ${escapeHtml(address.full_name || "—")}</p>
        <p><strong>Số điện thoại:</strong> ${escapeHtml(address.phone_number || "—")}</p>
        <p><strong>Địa chỉ nhận:</strong> ${escapeHtml(fullAddress || "—")}</p>
      </div>
      <div class="meta-box">
        <h4>Thông tin thanh toán &amp; vận chuyển</h4>
        <p><strong>Phương thức:</strong> ${escapeHtml(paymentLabel || order.payment_method)}</p>
        <p><strong>Trạng thái TT:</strong> ${order.payment_status === "completed" ? "Đã thanh toán" : order.payment_status === "refunded" ? "Đã hoàn tiền" : "Chờ thanh toán"}</p>
        ${order.voucher_code ? `<p><strong>Mã ưu đãi đã áp dụng:</strong> ${escapeHtml(order.voucher_code)}</p>` : ""}
      </div>
    </div>

    <table class="items-table">
      <thead>
        <tr>
          <th class="col-center" style="width: 34px;">STT</th>
          <th style="width: 105px;">Mã SKU</th>
          <th>Tên linh kiện / Sản phẩm</th>
          <th style="width: 155px;">Mã định danh BH</th>
          <th class="col-center" style="width: 42px;">SL</th>
          <th class="col-right" style="width: 100px;">Đơn giá</th>
          <th class="col-right" style="width: 110px;">Thành tiền</th>
        </tr>
      </thead>
      <tbody>
        ${itemRowsHtml}
      </tbody>
    </table>

    <div class="summary-wrap">
      <div class="notes-box">
        <h4>Quy định Bảo hành Chính hãng PCMaker</h4>
        <ul>
          <li>Bảo hành điện tử dựa trên <strong>Mã định danh / Serial (PCMK-LK-...)</strong> và Mã đơn hàng.</li>
          <li>Hỗ trợ kiểm tra, sửa chữa hoặc đổi linh kiện cùng mã khi phát sinh lỗi kỹ thuật của nhà sản xuất.</li>
          <li>Không bảo hành các trường hợp rơi vỡ, biến dạng vật lý, vào nước, cháy nổ hoặc tự ý can thiệp.</li>
        </ul>
      </div>
      <div class="totals-box">
        <div class="total-row">
          <span>Tạm tính tiền hàng:</span>
          <strong>${escapeHtml(currency(rawSubtotal))}</strong>
        </div>
        ${
          discountAmount > 0
            ? `<div class="total-row" style="color:#15803d;">
                <span>Giảm giá Voucher${order.voucher_code ? ` (${escapeHtml(order.voucher_code)})` : ""}:</span>
                <strong>-${escapeHtml(currency(discountAmount))}</strong>
              </div>`
            : ""
        }
        <div class="total-row">
          <span>Phí giao hàng:</span>
          <strong>${shippingFee > 0 ? escapeHtml(currency(shippingFee)) : "Miễn phí (0 ₫)"}</strong>
        </div>
        <div class="total-row final">
          <span>TỔNG THANH TOÁN:</span>
          <span>${escapeHtml(currency(totalAmount))}</span>
        </div>
        <div class="money-words">
          Bằng chữ: ${escapeHtml(vietnameseMoneyWords(totalAmount))}
        </div>
      </div>
    </div>

    ${
      warranties.length > 0
        ? `<div class="warranty-section">
            <h3>Danh sách Thẻ Bảo Hành Điện Tử đã kích hoạt (${warranties.length} đơn vị)</h3>
            <table class="items-table">
              <thead>
                <tr>
                  <th class="col-center" style="width: 36px;">STT</th>
                  <th>Linh kiện</th>
                  <th style="width: 170px;">Mã Thẻ / Serial BH</th>
                  <th class="col-center" style="width: 95px;">Ngày bắt đầu</th>
                  <th class="col-center" style="width: 95px;">Ngày hết hạn</th>
                  <th class="col-center" style="width: 95px;">Trạng thái</th>
                </tr>
              </thead>
              <tbody>
                ${warrantyRowsHtml}
              </tbody>
            </table>
          </div>`
        : ""
    }

    <div class="signatures">
      <div class="sig-block">
        <strong>Người lập phiếu</strong>
        <small>(Ký, đóng dấu)</small>
        <div class="sig-space"></div>
        <span>PCMaker Store</span>
      </div>
      <div class="sig-block">
        <strong>Nhân viên giao hàng</strong>
        <small>(Ký, ghi rõ họ tên)</small>
        <div class="sig-space"></div>
      </div>
      <div class="sig-block">
        <strong>Khách hàng nhận hàng</strong>
        <small>(Đã kiểm tra đủ số lượng &amp; nguyên tem)</small>
        <div class="sig-space"></div>
        <span>${escapeHtml(address.full_name || "")}</span>
      </div>
    </div>
  `;

  openPrintDocument(`Phieu-xuat-bao-hanh-${order.order_code}`, bodyHtml);
}

