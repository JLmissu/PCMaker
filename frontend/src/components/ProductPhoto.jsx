import { useState } from "react";
import { designCategories, illustrationPhoto } from "../lib/figma";
import { productName } from "../lib/format";
import { Icon } from "./FigmaIcon";
import { imageUrl } from "../lib/api";

export function ProductPhoto({ product, loading = "lazy" }) {
  const imagesKey = (product.images || []).join("|");
  const [failedState, setFailedState] = useState({ key: "", urls: [] });
  const failed = failedState.key === imagesKey ? failedState.urls : [];
  const category = designCategories.find(
    (c) => c.slug === product.category_slug,
  );
  const candidates = [...(product.images || []), illustrationPhoto(product)];
  const url = candidates.find((src) => src && !failed.includes(src));
  const original = product.images?.includes(url);
  const label = original
    ? productName(product)
    : `Ảnh minh họa ${category?.name || "linh kiện"}`;
  return url ? (
    <img
      className={original ? "catalog-product-photo" : "catalog-illustration"}
      src={imageUrl(url)}
      alt={label}
      title={label}
      loading={loading}
      decoding="async"
      onError={() =>
        setFailedState((current) => ({
          key: imagesKey,
          urls: [...(current.key === imagesKey ? current.urls : []), url],
        }))
      }
    />
  ) : (
    <div
      className="part-photo-empty"
      role="img"
      aria-label={`Chưa tải được ảnh ${productName(product)}`}
    >
      <Icon name={category?.icon || "cpu"} size={30} />
    </div>
  );
}
