import { useCallback, useEffect, useState } from "react";
import { api, errorMessage } from "./api";
import { useApp } from "./app-context";
export const blankAddress = {
  full_name: "",
  phone_number: "",
  address_line: "",
  ward: "",
  district: "",
  province: "",
};

export function useResource(path, params = null, { refreshOnFocus = false, pollMs = 0, keepPreviousData = false } = {}) {
  const { token } = useApp();
  const [version, setVersion] = useState(0);
  const [state, setState] = useState(null);
  const reload = useCallback(() => setVersion(v => v + 1), []);
  const key = JSON.stringify([path, params, token, version]);
  const resourceKey = JSON.stringify([path, params, token]);
  useEffect(() => {
    if (!path) return;
    const controller = new AbortController();
    const [, query] = JSON.parse(key);
    api
      .get(path, { params: query, signal: controller.signal })
      .then((response) => {
        if (!controller.signal.aborted) setState({ key, resourceKey: JSON.stringify(JSON.parse(key).slice(0, 3)), data: response.data });
      })
      .catch((error) => {
        if (!controller.signal.aborted)
          setState({ key, error: errorMessage(error) });
      });
    return () => controller.abort();
  }, [path, key]);
  useEffect(() => {
    if (!path) return;
    const visible = () => { if (document.visibilityState === "visible") reload(); };
    if (refreshOnFocus) {
      window.addEventListener("focus", visible);
      document.addEventListener("visibilitychange", visible);
    }
    const timer = pollMs ? setInterval(visible, pollMs) : null;
    return () => {
      window.removeEventListener("focus", visible);
      document.removeEventListener("visibilitychange", visible);
      if (timer) clearInterval(timer);
    };
  }, [path, refreshOnFocus, pollMs, reload]);
  const current = state?.key === key ? state : null;
  const retained = keepPreviousData && state?.resourceKey === resourceKey ? state.data : undefined;
  return {
    data: current?.data || retained,
    error: current?.error,
    loading: Boolean(path) && !current && !retained,
    reload,
  };
}

export function useMutation() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function run(task) {
    setBusy(true);
    setError("");
    try {
      return { ok: true, data: (await task()).data };
    } catch (failure) {
      const message = errorMessage(failure);
      setError(message);
      return { ok: false, error: message };
    } finally {
      setBusy(false);
    }
  }
  return { busy, error, run, clearError: () => setError("") };
}

export const safeNext = (path) =>
  path?.startsWith("/") &&
  !path.startsWith("//") &&
  !path.includes("\\") &&
  !/^\/dang-(nhap|ky)/.test(path)
    ? path
    : "/tai-khoan";
export const date = (value) =>
  value
    ? new Intl.DateTimeFormat("vi-VN", {
        dateStyle: "medium",
        timeZone: "Asia/Ho_Chi_Minh",
      }).format(new Date(value))
    : "Chưa cập nhật";
export const statusNames = {
  pending: "Chờ xử lý",
  picking: "Đang chuẩn bị",
  shipping: "Đang giao",
  delivered: "Đã giao",
  returned: "Đã trả hàng",
  cancelled: "Đã hủy",
  completed: "Đã thanh toán",
  refunded: "Đã hoàn tiền",
  failed: "Thất bại",
  processing: "Đang xử lý",
  resolved: "Đã hoàn tất",
  rejected: "Từ chối",
  active: "Có hiệu lực",
  expired: "Hết hạn",
  success: "Thành công",
  error: "Lỗi",
  warning: "Cần lưu ý",
  updated: "Đã cập nhật",
  approved: "Đã duyệt",
  accepted: "Shipper đã nhận đơn",
  delivery_reported: "Shipper báo kết quả, chờ admin duyệt",
  delivery_rejected: "Admin yêu cầu báo cáo lại",
  skipped: "Bỏ qua",
  running: "Đang chạy",
  compatible: "Phù hợp",
  incomplete: "Chưa đầy đủ",
  incompatible: "Không tương thích",
};
export const paymentNames = {
  COD: "Tiền mặt khi nhận hàng",
  BANK_TRANSFER: "Chuyển khoản qua QR của PCMaker",
  VIETQR: "Chuyển khoản qua QR của PCMaker",
  VNPAY: "VNPAY",
  MOMO: "MoMo",
};
export const shippingTransitions = {
  pending: ["picking", "cancelled"],
  picking: ["shipping", "cancelled"],
  shipping: ["delivered", "returned"],
  delivered: [],
  returned: [],
  cancelled: [],
};
