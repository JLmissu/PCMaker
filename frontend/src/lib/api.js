import axios from "axios";

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || "/api",
  timeout: 15000,
  headers: { "Content-Type": "application/json" },
});

export function imageUrl(url) {
  const base=import.meta.env.VITE_API_BASE_URL;
  return url?.startsWith("/media/") && base?.startsWith("http") ? `${base.replace(/\/api\/?$/, "")}${url}` : url;
}

api.interceptors.request.use((request) => {
  const token = sessionStorage.getItem("pcmaker-token");
  if (token) request.headers.Authorization = `Bearer ${token}`;
  return request;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (
      error.response?.status === 401 &&
      !error.config?.url?.startsWith("/auth/")
    ) {
      sessionStorage.removeItem("pcmaker-token");
      sessionStorage.removeItem("pcmaker-user");
      window.dispatchEvent(new Event("pcmaker:session-expired"));
    }
    return Promise.reject(error);
  },
);

export function errorMessage(error) {
  if (error.code === "ERR_CANCELED") return "";
  if (error.code === "ECONNABORTED")
    return "Yêu cầu mất quá nhiều thời gian. Bạn có thể thử lại.";
  if (!error.response)
    return "Chưa kết nối được máy chủ. Kiểm tra backend và thử lại.";
  const detail = error.response.data?.detail;
  if (error.config?.url?.startsWith("/ai/")) {
    if (error.response.status === 429)
      return "Trợ lý AI đang vượt hạn mức. Hãy chờ một lúc rồi thử lại; cấu hình hiện tại vẫn được giữ.";
    if (error.response.status === 503)
      return typeof detail === "string" ? detail : "Trợ lý AI chưa sẵn sàng. Hãy thử lại sau; cấu hình hiện tại vẫn được giữ.";
  }
  if (Array.isArray(detail))
    return "Thông tin nhập chưa hợp lệ. Vui lòng kiểm tra các trường.";
  return typeof detail === "string"
    ? detail
    : "Chưa xử lý được yêu cầu. Vui lòng thử lại.";
}

export async function getHealth(signal) {
  const origin = import.meta.env.VITE_API_BASE_URL;
  const url = origin
    ? `${origin.replace(/\/api\/?$/, "")}/`
    : "/backend-health";
  return (await axios.get(url, { signal, timeout: 10000 })).data;
}

export async function fetchCatalog(signal, inStockOnly = false) {
  const [categories, firstPage] = await Promise.all([
    api.get("/categories/", { signal }),
    api.get("/products/", {
      signal,
      params: { limit: 100, in_stock_only: inStockOnly },
    }),
  ]);
  const products = [...firstPage.data.data];
  for (let page = 2; page <= firstPage.data.pages; page++) {
    const response = await api.get("/products/", {
      signal,
      params: { limit: 100, page, in_stock_only: inStockOnly },
    });
    products.push(...response.data.data);
  }
  return { categories: categories.data.data, products };
}
