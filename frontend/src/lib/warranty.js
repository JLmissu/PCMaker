export const warrantyStatuses = { pending: "Chờ tiếp nhận", processing: "Đang kiểm tra / xử lý", resolved: "Đã hoàn tất", rejected: "Từ chối" };
export const emailStatuses = { sent: "Đã gửi email", failed: "Gửi email thất bại", pending: "Đang chờ gửi email", sending: "Đang gửi email", not_configured: "Chưa thể gửi email" };
export const isInternalWarrantyCode = value => /^PCMK-LK-[0-9]{8,}-[0-9]{3,}(?:-R[1-9][0-9]*)?$/i.test(value || "");
export const warrantyIdentifierLabel = value => isInternalWarrantyCode(value) ? "Mã nội bộ PCMaker" : "Serial nhà sản xuất";
