import { useState } from "react";
import { productName } from "../lib/format";
import { Dialog } from "./UI";
import { ProductPhoto } from "./ProductPhoto";

export function ProductPhotoDialog({ product, onClose }) {
  const [index, setIndex] = useState(0);
  const images = product.images || [];
  const name = productName(product);
  return <Dialog title={`Ảnh ${name}`} onClose={onClose} className="product-photo-dialog">
    <div className="photo-preview-main">
      <ProductPhoto product={{ ...product, images: images[index] ? [images[index]] : [] }} loading="eager" />
    </div>
    {images.length > 1 && <div className="photo-preview-thumbs" role="group" aria-label="Chọn ảnh sản phẩm">
      {images.map((url, i) => <button type="button" key={`${url}-${i}`} aria-label={`Ảnh ${i + 1} của ${name}`} aria-pressed={i === index} onClick={() => setIndex(i)}>
        <ProductPhoto product={{ ...product, images: [url] }} />
      </button>)}
    </div>}
    <p className="small muted" aria-live="polite">{images.length ? `Ảnh ${index + 1} / ${images.length}` : "Ảnh minh họa linh kiện"}</p>
  </Dialog>;
}
