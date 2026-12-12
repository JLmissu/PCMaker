export const currency = (value = 0) =>
  new Intl.NumberFormat("vi-VN", {
    style: "currency",
    currency: "VND",
    maximumFractionDigits: 0,
  }).format(value);

export const categoryNames = {
  cpu: "Bộ xử lý",
  motherboard: "Mainboard",
  ram: "RAM",
  gpu: "Card đồ họa",
  ssd: "Ổ lưu trữ",
  psu: "Bộ nguồn",
  case: "Vỏ máy",
  cooler: "Tản nhiệt",
};
export const categoryDescriptions = {
  cpu: "Bộ xử lý trung tâm",
  motherboard: "Kết nối mọi linh kiện",
  ram: "Bộ nhớ cho đa nhiệm",
  gpu: "Đồ họa & gaming",
  ssd: "Lưu trữ tốc độ cao",
  psu: "Năng lượng cho hệ thống",
  case: "Không gian cho cấu hình",
  cooler: "Kiểm soát nhiệt độ",
};
export const normalize = (text = "") =>
  text
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/đ/g, "d");
export function productName(product) {
  const name = product.name.replace(
    /^(Bo vi xu ly|Bo mach chu|Bo nho RAM|Card man hinh|O cung SSD|Nguon may tinh|Vo may|Tan nhiet khi|Tan nhiet nuoc AIO)\s*/i,
    "",
  );
  return product.category_slug === "ram"
    ? name.replace(/\b\d+\s*GB\s*(?=\(\s*\d+\s*[x×])/i, "")
    : name;
}
export function specSummary(product) {
  const s = product.specs || {};
  const entries = {
    cpu: [
      s.socket,
      s.cores && `${s.cores} nhân`,
      s.threads && `${s.threads} luồng`,
    ],
    motherboard: [
      s.socket,
      s.form_factor,
      Array.isArray(s.memory_type) ? s.memory_type.join(" / ") : s.memory_type,
    ],
    ram: [s.memory_type, s.bus_speed_mhz && `${s.bus_speed_mhz} MHz`],
    gpu: [s.length_mm && `${s.length_mm} mm`, s.tdp_watt && `${s.tdp_watt} W`],
    ssd: [s.capacity_gb && `${s.capacity_gb} GB`, s.interface || s.form_factor],
    psu: [s.psu_wattage && `${s.psu_wattage} W`],
    case: [
      s.supported_form_factors?.join(" / "),
      s.max_gpu_length_mm && `GPU ≤ ${s.max_gpu_length_mm} mm`,
    ],
    cooler: [
      s.height_mm && `${s.height_mm} mm`,
      (s.supported_sockets || (Array.isArray(s.socket) ? s.socket : [s.socket]))
        .filter(Boolean)
        .join(" / "),
    ],
  };
  return (entries[product.category_slug] || []).filter(Boolean).join(" • ");
}

export function downloadBuild(items, total, compatibility) {
  const text = [
    "CẤU HÌNH PCMaker",
    "",
    ...items.map((item) => {
      const isOwned = Boolean(item.owned || item.external);
      const priceLabel = isOwned ? "0 ₫ (Đã có sẵn)" : currency(item.best_price);
      return `${categoryNames[item.category_slug]}: ${productName(item)}\nSKU: ${item.sku}\nSố đơn vị bán: ${item.quantity}\nĐơn giá: ${priceLabel}\n`;
    }),
    `Tổng giá: ${currency(total)}`,
    "",
    "Kết quả kiểm tra:",
    compatibility
      ? {
          compatible: "Phù hợp theo thông số đã kiểm tra.",
          warning: "Có thông tin cần lưu ý.",
          incomplete: "Cấu hình còn thiếu linh kiện hoặc thông số.",
          incompatible: "Có linh kiện không tương thích.",
        }[compatibility.status] || "Chưa xác nhận tương thích."
      : "Chưa có kết quả kiểm tra tương thích.",
    ...(compatibility?.issues || []).map((issue) => issue.message),
    "Chưa xác minh: " +
      (compatibility?.unchecked_checks || [])
        .map((key) => uncheckedLabels[key] || key)
        .join(", "),
    "",
    "Giá và tồn kho có thể thay đổi.",
  ].join("\n");
  const url = URL.createObjectURL(
    new Blob(["\uFEFF", text], { type: "text/plain;charset=utf-8" }),
  );
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = "cau-hinh-PCMaker.txt";
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export const uncheckedLabels = {
  CPU_MODEL_SUPPORT: "Danh sách model CPU được mainboard hỗ trợ",
  CPU_BIOS_SUPPORT: "Phiên bản BIOS hỗ trợ CPU",
  SSD_INTERFACE_SUPPORT: "Chuẩn kết nối SSD với mainboard",
};

export const specLabels = {
  socket: "Socket",
  cores: "Số nhân",
  threads: "Số luồng",
  tdp_watt: "Công suất tiêu thụ (W)",
  memory_type: "Chuẩn RAM",
  form_factor: "Kích thước / chuẩn kết nối",
  ram_slots: "Số khe RAM",
  m2_slots: "Số khe M.2",
  capacity_gb: "Dung lượng (GB)",
  bus_speed_mhz: "Tốc độ bus (MHz)",
  recommended_psu_watt: "Nguồn khuyến nghị (W)",
  length_mm: "Chiều dài (mm)",
  psu_wattage: "Công suất nguồn (W)",
  supported_form_factors: "Mainboard hỗ trợ",
  max_gpu_length_mm: "Chiều dài GPU tối đa (mm)",
  max_cooler_height_mm: "Chiều cao tản tối đa (mm)",
  height_mm: "Chiều cao (mm)",
  supported_sockets: "Socket hỗ trợ",
  supported_cpu_skus: "CPU hỗ trợ (SKU)",
  supported_storage_interfaces: "Chuẩn lưu trữ hỗ trợ",
  interface: "Giao tiếp",
  warranty_months: "Bảo hành (tháng)",
  performance_score: "Điểm hiệu năng (0–100)",
};
