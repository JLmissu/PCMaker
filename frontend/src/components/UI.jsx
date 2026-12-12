import { useEffect, useId, useRef, useState } from "react";
import {
  Cpu,
  CircuitBoard,
  MemoryStick,
  Monitor,
  HardDrive,
  Zap,
  PcCase,
  Fan,
  X,
  ImageOff,
  LoaderCircle,
  CheckCircle2,
  AlertTriangle,
} from "lucide-react";
export { Reveal } from "./Motion";

const icons = {
  cpu: Cpu,
  motherboard: CircuitBoard,
  ram: MemoryStick,
  gpu: Monitor,
  ssd: HardDrive,
  psu: Zap,
  case: PcCase,
  cooler: Fan,
};
export function CategoryIcon({ category, size = 24, ...props }) {
  const Icon = icons[category] || Cpu;
  return <Icon size={size} strokeWidth={1.6} aria-hidden="true" {...props} />;
}

export function ProductImage({ product, className = "" }) {
  const [failedUrl, setFailedUrl] = useState(null);
  const url = product.images?.[0];
  return (
    <div className={`product-image ${className}`}>
      {url && failedUrl !== url ? (
        <img
          src={url}
          alt={product.name}
          loading="lazy"
          onError={() => setFailedUrl(url)}
        />
      ) : (
        <>
          <CategoryIcon category={product.category_slug} size={54} />
          <span>Chưa có ảnh sản phẩm</span>
        </>
      )}
    </div>
  );
}

export function Dialog({
  title,
  children,
  onClose,
  wide = false,
  className = "",
  showTitle = true,
}) {
  const ref = useRef(null);
  const titleId = useId();
  useEffect(() => {
    const dialog = ref.current;
    dialog.showModal();
    return () => dialog.close();
  }, []);
  return (
    <dialog
      ref={ref}
      className={`dialog ${wide ? "dialog-wide" : ""} ${className}`}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onClick={(event) => {
        if (event.target === ref.current) onClose();
      }}
      aria-labelledby={titleId}
    >
      <div className={`dialog-header ${showTitle ? "" : "modal-heading"}`}>
        <h2 id={titleId} className={showTitle ? "" : "sr-only"}>
          {title}
        </h2>
        <button
          className="icon-button"
          onClick={onClose}
          aria-label="Đóng hộp thoại"
        >
          <X size={22} />
        </button>
      </div>
      {children}
    </dialog>
  );
}

export function Notice({ kind = "info", children }) {
  const Icon =
    kind === "error" || kind === "warning" ? AlertTriangle : CheckCircle2;
  return (
    <div
      className={`notice notice-${kind}`}
      role={kind === "error" ? "alert" : "status"}
    >
      <Icon size={19} aria-hidden="true" />
      <div>{children}</div>
    </div>
  );
}

export function Loading({ children = "Đang tải dữ liệu…" }) {
  return (
    <div className="loading-state" role="status">
      <LoaderCircle size={23} className="spin" aria-hidden="true" />
      <span>{children}</span>
    </div>
  );
}

export function Illustration({ items, result }) {
  if (!items.length)
    return (
      <div className="illustration-empty">
        <PcCase size={48} strokeWidth={1.2} />
        <h3>Bộ PC của bạn</h3>
        <p>Chọn linh kiện hoặc nhờ AI gợi ý để bắt đầu.</p>
      </div>
    );
  const url =
    result?.illustration?.status === "completed"
      ? result.illustration.url
      : null;
  if (url)
    return (
      <figure className="build-illustration">
        <img src={url} alt="Ảnh minh họa cấu hình PC do AI tạo" />
        <figcaption>
          Ảnh minh họa do AI tạo. Cấu hình chính xác nằm trong danh sách linh
          kiện.
        </figcaption>
      </figure>
    );
  const pending = ["pending", "processing"].includes(
    result?.illustration?.status,
  );
  return (
    <div
      className="illustration-empty illustration-selected"
      aria-live="polite"
    >
      {pending ? (
        <LoaderCircle size={36} className="spin" />
      ) : (
        <ImageOff size={36} strokeWidth={1.4} />
      )}
      <h3>
        {pending ? "Đang tạo ảnh minh họa…" : "Ảnh minh họa chưa sẵn sàng"}
      </h3>
      <p>
        {pending
          ? "Bạn vẫn có thể xem và chỉnh cấu hình."
          : "Bạn vẫn có thể xem linh kiện, thông số và chỉnh cấu hình."}
      </p>
      <div className="mini-parts">
        {[...new Set(items.map((p) => p.category_slug))].map((category) => (
          <CategoryIcon key={category} category={category} size={20} />
        ))}
      </div>
    </div>
  );
}
