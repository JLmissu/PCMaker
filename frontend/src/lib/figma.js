import { useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { useApp } from "./app-context";
import { api, errorMessage } from "./api";
export const pcImage =
  "https://images.unsplash.com/photo-1587202372775-e229f172b9d7?auto=format&fit=crop&w=1000&q=85";
export const designCategories = [
  { name: "CPU", slug: "cpu", icon: "cpu", sub: "Bộ vi xử lý" },
  { name: "Mainboard", slug: "motherboard", icon: "board", sub: "Bo mạch chủ" },
  { name: "RAM", slug: "ram", icon: "ram", sub: "Bộ nhớ trong" },
  { name: "GPU", slug: "gpu", icon: "gpu", sub: "Card đồ họa" },
  { name: "SSD", slug: "ssd", icon: "ssd", sub: "Ổ cứng" },
  { name: "Nguồn", slug: "psu", icon: "power", sub: "Bộ nguồn" },
  { name: "Case", slug: "case", icon: "case", sub: "Vỏ máy tính" },
  { name: "Tản nhiệt", slug: "cooler", icon: "fan", sub: "Làm mát PC" },
];
const photos = {
  cpu: "photo-1555617981-dac3880eac6e",
  gpu: "photo-1591488320449-011701bb6704",
  ram: "photo-1541029071515-84cc54f84dc5",
};
const partPhotos = {
  motherboard:
    "https://storage-asset.msi.com/global/picture/product/product_170599596228a41c20205d448c88eea32f4700c7ef.webp",
  ssd: "https://media.kingston.com/kingston/press/ktc-press-fe-nv2-ssd.jpg",
  psu: "https://storage-asset.msi.com/global/picture/product/product_16264026911b468295cf2cd594cc57b1ceb5ab5d63.webp",
  case: pcImage,
  cooler:
    "https://upload.wikimedia.org/wikipedia/commons/5/56/CPU_Heatsink_closeup.jpg",
};
export function illustrationPhoto(p) {
  return (
    partPhotos[p.category_slug] ||
    (photos[p.category_slug]
      ? `https://images.unsplash.com/${photos[p.category_slug]}?auto=format&fit=crop&w=500&q=80`
      : null)
  );
}
export function productPhoto(p) {
  return p.images?.[0] || illustrationPhoto(p);
}
export const buildTag = (tag) =>
  ({
    "DO HOA / SANG TAO": "ĐỒ HỌA / SÁNG TẠO",
    "HOC TAP / VAN PHONG": "HỌC TẬP / VĂN PHÒNG",
    "GAMING PHO THONG": "GAMING PHỔ THÔNG",
    "GAMING / DA NHIEM": "GAMING / ĐA NHIỆM",
    "LAM VIEC / SANG TAO": "LÀM VIỆC / SÁNG TẠO",
    "GAMING / CAO CAP": "GAMING / CAO CẤP",
  })[tag] || tag;
export function useOpenDetail() {
  const navigate = useNavigate(),
    location = useLocation();
  return (path) => navigate(path, { state: { background: location } });
}
export function useAddBuild() {
  const { user, openLogin, refreshCart, notify } = useApp();
  const [busy, setBusy] = useState(false);
  async function add(b) {
    if (!user) {
      openLogin();
      return;
    }
    setBusy(true);
    try {
      await api.post(`/prebuilts/${b.slug}/cart`);
      refreshCart();
      notify("Đã thêm các linh kiện của bộ PC vào giỏ hàng.");
    } catch (error) {
      notify(errorMessage(error), "error");
    } finally {
      setBusy(false);
    }
  }
  return { add, busy };
}
