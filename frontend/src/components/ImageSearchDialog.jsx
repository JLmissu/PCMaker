import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  Camera,
  Upload,
  Sparkles,
  LoaderCircle,
  CheckCircle2,
  ShoppingCart,
  Cpu,
  ExternalLink,
} from "lucide-react";
import { api, errorMessage } from "../lib/api";
import { useApp } from "../lib/app-context";
import { categoryNames, currency, productName, specSummary } from "../lib/format";
import { ProductPhoto } from "./ProductPhoto";
import { Dialog, Notice } from "./UI";

function CuteSorryMascot() {
  return (
    <div className="vision-sorry-mascot" aria-hidden="true">
      <svg
        width="124"
        height="124"
        viewBox="0 0 124 124"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
      >
        <defs>
          <radialGradient id="pcmGlow" cx="50%" cy="48%" r="50%">
            <stop offset="0%" stopColor="#d5e65a" stopOpacity="0.28" />
            <stop offset="100%" stopColor="#d5e65a" stopOpacity="0" />
          </radialGradient>
          <linearGradient id="pcmBody" x1="22" y1="24" x2="96" y2="106" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#2c332e" />
            <stop offset="100%" stopColor="#191e1b" />
          </linearGradient>
        </defs>
        {/* Soft aura */}
        <circle cx="62" cy="64" r="54" fill="url(#pcmGlow)" />
        {/* Little antenna */}
        <path d="M62 24V14" stroke="#d5e65a" strokeWidth="3.2" strokeLinecap="round" />
        <circle cx="62" cy="12" r="4.5" fill="#d5e65a" />
        {/* Cute floating "?" bubble */}
        <g className="vision-sorry-bubble">
          <rect x="86" y="14" width="26" height="24" rx="11" fill="#d5e65a" />
          <path d="M92 36L88 43L98 37Z" fill="#d5e65a" />
          <text
            x="99"
            y="31"
            textAnchor="middle"
            fill="#141815"
            fontSize="15"
            fontWeight="800"
            fontFamily="system-ui, sans-serif"
          >
            ?
          </text>
        </g>
        {/* Cute mini PC-bot head/chassis */}
        <rect
          x="24"
          y="26"
          width="76"
          height="68"
          rx="22"
          fill="url(#pcmBody)"
          stroke="#d5e65a"
          strokeWidth="2.8"
        />
        {/* Little cute ears / side handles */}
        <rect x="16" y="49" width="8" height="20" rx="4" fill="#d5e65a" fillOpacity="0.85" />
        <rect x="100" y="49" width="8" height="20" rx="4" fill="#d5e65a" fillOpacity="0.85" />
        {/* Inner face screen */}
        <rect x="33" y="36" width="58" height="46" rx="14" fill="#101411" stroke="#364039" strokeWidth="1.5" />
        {/* Cute apologetic eyebrows */}
        <path d="M44 48C46.5 46 49.5 45.2 52 45.8" stroke="#d5e65a" strokeWidth="2.2" strokeLinecap="round" />
        <path d="M80 48C77.5 46 74.5 45.2 72 45.8" stroke="#d5e65a" strokeWidth="2.2" strokeLinecap="round" />
        {/* Big shiny puppy eyes */}
        <circle cx="49" cy="57" r="5.6" fill="#d5e65a" />
        <circle cx="47.2" cy="55" r="2.1" fill="#ffffff" />
        <circle cx="51" cy="59.2" r="1" fill="#ffffff" />
        <circle cx="75" cy="57" r="5.6" fill="#d5e65a" />
        <circle cx="73.2" cy="55" r="2.1" fill="#ffffff" />
        <circle cx="77" cy="59.2" r="1" fill="#ffffff" />
        {/* Rosy blush cheeks */}
        <ellipse cx="41" cy="65.5" rx="4.5" ry="2.6" fill="#ff8fab" fillOpacity="0.65" />
        <ellipse cx="83" cy="65.5" rx="4.5" ry="2.6" fill="#ff8fab" fillOpacity="0.65" />
        {/* Cute apologetic wavy mouth */}
        <path
          d="M57 69.5C58.8 67.2 61 67.2 62 68.7C63 67.2 65.2 67.2 67 69.5"
          stroke="#e5efe7"
          strokeWidth="2.3"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        {/* Tiny shy sweat drop */}
        <path
          d="M84 41C84 41 87.5 45.2 87.5 47.4C87.5 49.3 85.9 50.8 84 50.8C82.1 50.8 80.5 49.3 80.5 47.4C80.5 45.2 84 41 84 41Z"
          fill="#7dd3fc"
        />
        {/* Cute little paws holding up apologetically */}
        <ellipse cx="44" cy="96" rx="9" ry="5.5" fill="#2c332e" stroke="#d5e65a" strokeWidth="2.2" />
        <ellipse cx="80" cy="96" rx="9" ry="5.5" fill="#2c332e" stroke="#d5e65a" strokeWidth="2.2" />
        {/* Mini magnifying glass near right paw */}
        <circle cx="96" cy="92" r="9.5" fill="#141916" stroke="#d5e65a" strokeWidth="2.5" />
        <path d="M103 99L110 106" stroke="#d5e65a" strokeWidth="3.2" strokeLinecap="round" />
        <path d="M92.5 89.5C93.8 88 95.8 87.5 97.5 88.2" stroke="#ffffff" strokeOpacity="0.65" strokeWidth="1.6" strokeLinecap="round" />
      </svg>
    </div>
  );
}

function createThumbnailDataUrl(file, maxDim = 240) {
  return new Promise((resolve) => {
    const objectUrl = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      try {
        const scale = Math.min(1, maxDim / Math.max(img.width || 1, img.height || 1));
        const width = Math.max(1, Math.round((img.width || 1) * scale));
        const height = Math.max(1, Math.round((img.height || 1) * scale));
        const canvas = document.createElement("canvas");
        canvas.width = width;
        canvas.height = height;
        const ctx = canvas.getContext("2d");
        if (!ctx) {
          resolve("");
          return;
        }
        ctx.drawImage(img, 0, 0, width, height);
        const webp = canvas.toDataURL("image/webp", 0.8);
        resolve(webp.startsWith("data:image/webp") ? webp : canvas.toDataURL("image/jpeg", 0.82));
      } catch {
        resolve("");
      } finally {
        URL.revokeObjectURL(objectUrl);
      }
    };
    img.onerror = () => {
      URL.revokeObjectURL(objectUrl);
      resolve("");
    };
    img.src = objectUrl;
  });
}

export function ImageSearchDialog({
  onClose,
  mode = "catalog",
  onPickOwned = null,
  onPickBuy = null,
}) {
  const { addCart, choose, notify } = useApp();
  const fileInputRef = useRef(null);
  const [previewUrl, setPreviewUrl] = useState("");
  const [dragOver, setDragOver] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  const analyzeFile = useCallback(async (file) => {
    if (!file) return;
    if (!file.type.startsWith("image/")) {
      setError("Vui lòng chọn tệp ảnh hợp lệ (JPG, PNG, WebP).");
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      setError("Ảnh tải lên vượt quá 5 MB. Vui lòng chọn ảnh nhỏ hơn.");
      return;
    }
    setError("");
    setResult(null);
    setPreviewUrl((prev) => {
      if (prev) URL.revokeObjectURL(prev);
      return URL.createObjectURL(file);
    });
    setBusy(true);
    try {
      const form = new FormData();
      form.append("file", file);
      const [response, thumbUrl] = await Promise.all([
        api.post("/ai/recognize-image", form, {
          headers: { "Content-Type": undefined },
          timeout: 60000,
        }),
        createThumbnailDataUrl(file),
      ]);
      const data = response.data?.data || null;
      setResult(data ? { ...data, _scannedThumbUrl: thumbUrl || "" } : null);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    function handlePaste(event) {
      const items = event.clipboardData?.items || [];
      for (const item of items) {
        if (item.type.startsWith("image/")) {
          const pastedFile = item.getAsFile();
          if (pastedFile) {
            event.preventDefault();
            analyzeFile(pastedFile);
            break;
          }
        }
      }
    }
    window.addEventListener("paste", handlePaste);
    return () => window.removeEventListener("paste", handlePaste);
  }, [analyzeFile]);

  function handleDrop(event) {
    event.preventDefault();
    setDragOver(false);
    const file = event.dataTransfer?.files?.[0];
    if (file) analyzeFile(file);
  }

  function attachScannedImage(product) {
    const thumb = result?._scannedThumbUrl;
    if ((product?.external || !product?.images?.length) && thumb) {
      return { ...product, images: [thumb] };
    }
    return product;
  }

  function handleOwnedClick(product) {
    const picked = attachScannedImage(product);
    if (onPickOwned) {
      onPickOwned(picked);
      onClose();
      return;
    }
    choose({ ...picked, owned: true });
    onClose();
  }

  function handleBuyBuildClick(product) {
    const picked = attachScannedImage(product);
    if (onPickBuy) {
      onPickBuy(picked);
      onClose();
      return;
    }
    choose(picked);
    onClose();
  }

  const recognition = result?.recognition;
  const matches = result?.matches || [];
  const meta = result?.meta;
  const exactInCatalog = Boolean(result?.exact_in_catalog);
  const socketSupported = Boolean(result?.socket_supported);
  const externalPart = result?.external_owned_part || null;
  const companions = result?.compatible_companions || {
    cpus: [],
    motherboards: [],
    rams: [],
    coolers: [],
    psus: [],
    cases: [],
  };
  const isUnrecognized = Boolean(
    result &&
      (result.unrecognized ||
        !recognition?.is_pc_component ||
        (recognition?.is_blurry &&
          !exactInCatalog &&
          (recognition?.confidence || 0) < 0.65) ||
        (recognition?.confidence || 0) < 0.5),
  );
  const unrecognizedReason =
    result?.unrecognized_reason ||
    (!recognition?.is_pc_component
      ? "not_pc_component"
      : recognition?.is_blurry
        ? "too_blurry"
        : "low_confidence");
  const isRecognitionError = Boolean(
    error &&
      /chưa nhận diện được|rõ nét hơn|quá mờ/i.test(error),
  );
  const isDesktopComponent =
    !isUnrecognized &&
    Boolean(recognition?.is_pc_component) &&
    recognition?.is_desktop_pc !== false;
  const primaryOwnedPart = !isDesktopComponent
    ? null
    : exactInCatalog && matches[0]
      ? matches[0]
      : externalPart;
  const hasCompanions =
    (companions.cpus?.length || 0) > 0 ||
    (companions.motherboards?.length || 0) > 0 ||
    (companions.rams?.length || 0) > 0 ||
    (companions.coolers?.length || 0) > 0 ||
    (companions.psus?.length || 0) > 0 ||
    (companions.cases?.length || 0) > 0;
  const showOutOfCatalogCase1 =
    isDesktopComponent &&
    !exactInCatalog &&
    Boolean(externalPart) &&
    (externalPart.category_slug === "cpu" || hasCompanions);

  return (
    <Dialog
      title={
        mode === "builder"
          ? "Nhận diện ảnh linh kiện (Đánh dấu đã có sẵn hoặc thêm vào cấu hình)"
          : "Tìm kiếm & nhận diện linh kiện bằng hình ảnh (AI Vision)"
      }
      onClose={onClose}
      wide
      className="vision-dialog"
    >
      <div className="vision-layout">
        <div
          className={`vision-dropzone ${dragOver ? "drag-over" : ""}`}
          onDragOver={(e) => {
            e.preventDefault();
            setDragOver(true);
          }}
          onDragLeave={() => setDragOver(false)}
          onDrop={handleDrop}
          onClick={() => !busy && fileInputRef.current?.click()}
          role="button"
          tabIndex={0}
          aria-label="Tải ảnh linh kiện PC để AI nhận diện (kéo thả, bấm chọn hoặc dán Ctrl+V)"
          aria-disabled={busy}
          onKeyDown={(e) => {
            if ((e.key === "Enter" || e.key === " ") && !busy) {
              e.preventDefault();
              fileInputRef.current?.click();
            }
          }}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept="image/jpeg,image/png,image/webp"
            style={{ display: "none" }}
            onChange={(e) => {
              const f = e.target.files?.[0];
              e.target.value = "";
              if (f) analyzeFile(f);
            }}
          />
          {previewUrl ? (
            <div className="vision-preview-box">
              <img src={previewUrl} alt="Ảnh linh kiện vừa tải lên" />
              <span className="vision-reupload-hint">
                Bấm hoặc kéo ảnh khác vào đây (hoặc nhấn Ctrl+V để dán ảnh)
              </span>
            </div>
          ) : (
            <div className="vision-dropzone-empty">
              <Camera size={36} />
              <strong>Tải ảnh linh kiện PC hoặc vỏ hộp lên để AI nhận diện</strong>
              <p className="muted small">
                Kéo thả ảnh vào đây, bấm để chọn tệp (JPG / PNG / WebP ≤ 5MB), hoặc dán trực tiếp bằng <strong>Ctrl + V</strong>.
              </p>
              <span className="button button-outline">
                <Upload size={16} /> Chọn ảnh từ máy
              </span>
            </div>
          )}
        </div>

        {busy && (
          <div className="vision-loading" role="status">
            <LoaderCircle size={20} className="spin" />
            <span>
              Đang xử lý ảnh độ nét cao (&le;1024px) và nhận diện linh kiện…
            </span>
          </div>
        )}

        {error && !isRecognitionError && <Notice kind="error">{error}</Notice>}

        {(isUnrecognized || isRecognitionError) && !busy && (
          <section className="vision-sorry-card" role="status">
            <CuteSorryMascot />
            <div className="vision-sorry-body">
              <span className="vision-sorry-badge">Xin lỗi bạn nhé!</span>
              <h3>
                {unrecognizedReason === "too_blurry"
                  ? "Úi, ảnh hơi mờ nên PCMaker chưa nhìn rõ linh kiện rồi!"
                  : unrecognizedReason === "not_pc_component"
                    ? "Mình chưa tìm thấy linh kiện PC trong bức ảnh này!"
                    : "Mình chưa nhận diện chắc chắn được linh kiện trong ảnh!"}
              </h3>
              <p className="muted">
                {isRecognitionError
                  ? error
                  : recognition?.summary ||
                    "Ảnh hiện tại bị mờ, thiếu sáng hoặc chưa thấy rõ tên/mã linh kiện. Bạn vui lòng chọn một ảnh khác rõ nét hơn giúp mình nhé!"}
              </p>
              <div className="vision-sorry-tips">
                <span>Chụp thẳng, đủ sáng</span>
                <span>Rõ tên / tem mã sản phẩm hoặc vỏ hộp</span>
                <span>Tránh rung nhòe, chói đèn</span>
              </div>
              <div className="vision-sorry-actions">
                <button
                  type="button"
                  className="button button-primary"
                  onClick={() => fileInputRef.current?.click()}
                >
                  <Upload size={16} />
                  Chọn ảnh khác rõ hơn
                </button>
                <span className="muted small">hoặc dán ảnh mới bằng Ctrl + V</span>
              </div>
            </div>
          </section>
        )}

        {recognition && !isUnrecognized && (
          <section className="vision-result-card">
            <div className="vision-result-head">
              <div className="vision-result-title">
                <Sparkles size={18} />
                <strong>
                  {recognition.is_pc_component
                    ? recognition.model_name ||
                      categoryNames[recognition.category_slug] ||
                      "Đã nhận diện linh kiện PC"
                    : "Không nhận diện được linh kiện PC trong ảnh"}
                </strong>
              </div>
              {meta && (
                <span className="vision-token-pill">
                  {meta.cached
                    ? "Cache SHA-256 · 0 token"
                    : `Ảnh ${meta.image_dimensions} · ${meta.tokens_used > 0 ? `${meta.tokens_used} tokens` : "Chế độ tiết kiệm token"}`}
                </span>
              )}
            </div>
            {recognition.summary && (
              <p className="vision-summary-text">{recognition.summary}</p>
            )}
            {recognition.is_pc_component && (
              <div className="vision-tags-row">
                {recognition.category_slug && (
                  <span className="picker-compat-pill ok">
                    Danh mục: {categoryNames[recognition.category_slug] || recognition.category_slug}
                  </span>
                )}
                {recognition.brand && (
                  <span className="vision-tag-chip">Hãng: {recognition.brand}</span>
                )}
                {recognition.confidence > 0 && (
                  <span className="vision-tag-chip">
                    Độ tin cậy: {Math.round(recognition.confidence * 100)}%
                  </span>
                )}
                {(recognition.keywords || []).slice(0, 4).map((kw) => (
                  <span key={kw} className="vision-tag-chip">
                    {kw}
                  </span>
                ))}
              </div>
            )}
            {primaryOwnedPart && (
              <div className="vision-use-owned-bar">
                <div className="vision-use-owned-copy">
                  <strong>
                    Đã có sẵn {primaryOwnedPart.name || productName(primaryOwnedPart)}?
                  </strong>
                  <small className="muted">
                    Đưa linh kiện vừa chụp vào cấu hình ở trạng thái <strong>Đã có sẵn (0 ₫)</strong>, sau đó nhập ngân sách và bấm <strong>Tìm cấu hình phù hợp</strong> để AI gợi ý các linh kiện còn lại tương thích.
                  </small>
                </div>
                <button
                  type="button"
                  className="button button-primary"
                  onClick={() => handleOwnedClick(primaryOwnedPart)}
                >
                  <CheckCircle2 size={16} />
                  Sử dụng {primaryOwnedPart.name || productName(primaryOwnedPart)} (0 ₫) → Build PC
                </button>
              </div>
            )}
            {recognition.is_pc_component && recognition.is_desktop_pc === false && (
              <Notice kind="info">
                Đây là linh kiện dành cho laptop / thiết bị di động nên không lắp trực tiếp vào bo mạch chủ PC để bàn. Bạn có thể tham khảo các linh kiện PC để bàn tương đương bên dưới.
              </Notice>
            )}
          </section>
        )}

        {showOutOfCatalogCase1 && (
          <section className={`vision-external-card ${externalPart.category_slug === "cpu" && !socketSupported ? "partial" : ""}`}>
            <div className="vision-external-head">
              <div>
                <span className={`picker-compat-pill ${socketSupported || externalPart.category_slug !== "cpu" ? "ok" : "warn"}`}>
                  {externalPart.category_slug === "cpu"
                    ? socketSupported
                      ? `Tương thích nền tảng ${externalPart.specs?.socket} trong kho`
                      : `Nền tảng ${externalPart.specs?.socket || "ngoài kho"} · Kho chưa có Mainboard ${externalPart.specs?.socket || "cùng socket"}`
                    : `Linh kiện ${categoryNames[externalPart.category_slug] || externalPart.category_slug} ngoài kho`}
                </span>
                <h3>
                  {externalPart.category_slug === "cpu" && !socketSupported
                    ? `Kho chưa bán đúng mã "${externalPart.name}" và chưa có Mainboard Socket ${externalPart.specs?.socket}, nhưng vẫn có sẵn RAM / GPU / SSD / Nguồn / Vỏ máy / Tản nhiệt tương thích!`
                    : `Kho chưa bán đúng mã "${externalPart.name}", nhưng có sẵn đầy đủ linh kiện ghép cùng!`}
                </h3>
                <p className="muted small">
                  {externalPart.category_slug === "cpu" && !socketSupported
                    ? `Khi bấm "Sử dụng ${externalPart.name} (0 ₫) → Build PC", AI sẽ giữ nguyên CPU này (0 ₫) và tự động gợi ý RAM (${(externalPart.specs?.memory_type || ["DDR4"]).join("/")}), GPU, SSD, Nguồn, Vỏ máy & Tản nhiệt hỗ trợ ${externalPart.specs?.socket} trong mức giá bạn yêu cầu (bạn dùng/mua riêng Mainboard ${externalPart.specs?.socket}).`
                    : `Bạn có thể giữ nguyên linh kiện này ở trạng thái Đã có sẵn (0 ₫) để AI tự động ghép toàn bộ linh kiện còn lại tương thích 100% trong mức ngân sách của bạn.`}
                </p>
              </div>
            </div>
            <div className="vision-tags-row">
              {externalPart.specs?.socket && (
                <span className="vision-tag-chip">
                  Socket: <strong>{externalPart.specs.socket}</strong>
                </span>
              )}
              {(Array.isArray(externalPart.specs?.memory_type)
                ? externalPart.specs.memory_type.length > 0
                : Boolean(externalPart.specs?.memory_type)) && (
                <span className="vision-tag-chip">
                  RAM hỗ trợ:{" "}
                  <strong>
                    {Array.isArray(externalPart.specs.memory_type)
                      ? externalPart.specs.memory_type.join(" / ")
                      : externalPart.specs.memory_type}
                  </strong>
                </span>
              )}
              {externalPart.specs?.tdp_watt > 0 && (
                <span className="vision-tag-chip">
                  TDP: <strong>{externalPart.specs.tdp_watt} W</strong>
                </span>
              )}
              {externalPart.category_slug === "cpu" && (
                <span className="vision-tag-chip">
                  Đồ họa tích hợp (iGPU):{" "}
                  <strong>{externalPart.specs?.has_igpu ? "Có" : "Không (cần GPU rời)"}</strong>
                </span>
              )}
            </div>

            {[
              [
                "CPU tương thích Socket " + (externalPart.specs?.socket || ""),
                companions.cpus,
              ],
              [
                externalPart.category_slug === "ram"
                  ? "Mainboard hỗ trợ RAM " + (externalPart.specs?.memory_type || "")
                  : "Mainboard tương thích Socket " + (externalPart.specs?.socket || ""),
                companions.motherboards,
              ],
              [
                "RAM tương thích (" +
                  (Array.isArray(externalPart.specs?.memory_type)
                    ? externalPart.specs.memory_type.join("/")
                    : externalPart.specs?.memory_type || "DDR4") +
                  ")",
                companions.rams,
              ],
              [
                "Tản nhiệt hỗ trợ Socket " + (externalPart.specs?.socket || ""),
                companions.coolers,
              ],
              ["Nguồn đủ công suất cho GPU này", companions.psus],
              ["Vỏ máy lắp vừa GPU này", companions.cases],
            ]
              .filter(([, list]) => list?.length > 0)
              .map(([groupTitle, list]) => (
                <div className="vision-companion-group" key={groupTitle}>
                  <h4>{groupTitle}</h4>
                  <div className="vision-companion-grid">
                    {list.map((comp) => (
                      <article className="vision-companion-item" key={comp._id}>
                        <div className="vision-companion-top">
                          <div className="vision-match-photo">
                            <ProductPhoto product={comp} />
                          </div>
                          <div className="vision-match-info">
                            <span className="product-brand">{comp.brand}</span>
                            <strong>{productName(comp)}</strong>
                            <small className="muted">{specSummary(comp)}</small>
                          </div>
                        </div>
                        <div className="vision-companion-bottom">
                          <strong className="vision-match-price">
                            {currency(comp.best_price)}
                          </strong>
                          <div className="vision-action-buttons">
                            <button
                              type="button"
                              className="button button-outline"
                              onClick={() => handleBuyBuildClick(comp)}
                            >
                              <Cpu size={14} />
                              Build PC
                            </button>
                            <button
                              type="button"
                              className="button button-outline"
                              onClick={async () => {
                                const ok = await addCart(comp, 1);
                                if (ok) notify(`Đã thêm ${productName(comp)} vào giỏ.`);
                              }}
                            >
                              <ShoppingCart size={14} />
                              Giỏ
                            </button>
                          </div>
                        </div>
                      </article>
                    ))}
                  </div>
                </div>
              ))}
          </section>
        )}

        {recognition && !isUnrecognized && (
          <section className="vision-matches-section">
            <h3>
              {matches.length
                ? exactInCatalog
                  ? `Linh kiện khớp nhất trong kho PCMaker (${matches.length} kết quả)`
                  : `Linh kiện cùng loại / cùng hãng tham khảo trong kho (${matches.length} kết quả)`
                : "Chưa tìm thấy mã trùng khớp trực tiếp trong kho"}
            </h3>
            {matches.length > 0 ? (
              <div className="vision-matches-list">
                {matches.map((p) => (
                  <article className="vision-match-row" key={p._id}>
                    <div className="vision-match-photo">
                      <ProductPhoto product={p} />
                    </div>
                    <div className="vision-match-info">
                      <div className="vision-match-meta">
                        <span className="product-brand">{p.brand}</span>
                        <span className="picker-compat-pill ok">
                          Khớp {p.match_score}%
                        </span>
                        {p.stock_quantity > 0 ? (
                          <small className="stock-ok">Còn {p.stock_quantity} đv</small>
                        ) : (
                          <small className="warning-text">Hết hàng</small>
                        )}
                      </div>
                      <strong>{productName(p)}</strong>
                      <small className="muted">{specSummary(p)}</small>
                      {p.match_reasons?.length > 0 && (
                        <small className="muted">
                          {p.match_reasons.join(" · ")}
                        </small>
                      )}
                    </div>
                    <div className="vision-match-actions">
                      <strong className="vision-match-price">
                        {currency(p.best_price)}
                      </strong>
                      <div className="vision-action-buttons">
                        <button
                          type="button"
                          className="button button-primary"
                          onClick={() => handleOwnedClick(p)}
                          title="Đưa vào Build PC với trạng thái bạn đã có sẵn linh kiện này (0 ₫)"
                        >
                          <CheckCircle2 size={15} />
                          Đã có sẵn → Build PC
                        </button>
                        {mode === "builder" ? (
                          <button
                            type="button"
                            className="button button-outline"
                            disabled={p.stock_quantity <= 0}
                            onClick={() => handleBuyBuildClick(p)}
                          >
                            <Cpu size={15} />
                            Chọn mua mới
                          </button>
                        ) : (
                          <>
                            <button
                              type="button"
                              className="button button-outline"
                              disabled={p.stock_quantity <= 0}
                              onClick={async () => {
                                const ok = await addCart(p, 1);
                                if (ok) notify(`Đã thêm ${productName(p)} vào giỏ.`);
                              }}
                            >
                              <ShoppingCart size={15} />
                              Thêm giỏ
                            </button>
                            <Link
                              to={`/san-pham/${p.slug}`}
                              className="button button-outline"
                              onClick={onClose}
                            >
                              <ExternalLink size={15} />
                              Chi tiết
                            </Link>
                          </>
                        )}
                      </div>
                    </div>
                  </article>
                ))}
              </div>
            ) : (
              <p className="muted small">
                {recognition.is_pc_component
                  ? "Kho hiện tại chưa có đúng mã này. Bạn có thể chọn một linh kiện cùng danh mục và cùng Socket/DDR để thay thế trong trang Build PC."
                  : "Hãy thử chụp rõ hơn phần linh kiện hoặc tem tên sản phẩm trên vỏ hộp."}
              </p>
            )}
          </section>
        )}
      </div>
    </Dialog>
  );
}
