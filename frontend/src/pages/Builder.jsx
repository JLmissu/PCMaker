import { useMotionPreference } from "../lib/motion-context";
import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { AnimatePresence, m as motion } from "framer-motion";
import {
  Plus,
  Minus,
  Download,
  Printer,
  Search,
  CheckCircle2,
  LoaderCircle,
  Camera,
} from "lucide-react";
import { Icon } from "../components/FigmaIcon";
import { ProductPhoto } from "../components/ProductPhoto";
import { ProductPhotoDialog } from "../components/ProductPhotoDialog";
import { ImageSearchDialog } from "../components/ImageSearchDialog";
import { designCategories } from "../lib/figma";
import { PageHeading } from "../components/CommerceUI";
import { api, errorMessage } from "../lib/api";
import {
  categoryNames,
  currency,
  productName,
  specSummary,
  normalize,
  downloadBuild,
  uncheckedLabels,
} from "../lib/format";
import { exportBuildQuotePDF } from "../lib/print-document";
import { Dialog, Notice, Loading } from "../components/UI";

const purposes = [
  {
    key: "gaming",
    name: "Gaming",
    prompt:
      "Chơi game (Gaming): gợi ý cấu hình mạnh nhất trong tầm giá tiền, ưu tiên bộ đôi Card đồ họa rời (GPU) và CPU hiệu năng cao cân bằng, các linh kiện tương thích đồng bộ.",
  },
  {
    key: "work",
    name: "Đồ họa",
    prompt:
      "Thiết kế đồ họa, dựng video và render 3D: gợi ý cấu hình mạnh nhất trong tầm giá tiền, kết hợp CPU đa nhân, Card đồ họa rời (GPU), RAM và SSD tương thích đồng bộ.",
  },
  {
    key: "study",
    name: "Học tập",
    prompt:
      "Học lập trình, làm việc văn phòng và đa nhiệm, ưu tiên giá hợp lý.",
  },
  {
    key: "office",
    name: "Văn phòng",
    prompt:
      "Làm việc văn phòng và đa nhiệm: sử dụng CPU có đồ họa tích hợp (iGPU) hợp lý trong tầm giá, không cần GPU rời, các linh kiện tương thích đồng bộ.",
  },
];

const studyFields = [
  {
    key: "it_software",
    name: "Mảng IT / Lập trình & Web",
    hint: "Code, Docker, máy ảo, IDE nặng — ưu tiên CPU đa nhân có iGPU, RAM 16–32GB, SSD NVMe (GPU rời làm tùy chọn).",
    needsDiscreteGpu: false,
    prompt:
      "Học tập mảng Công nghệ thông tin (IT), lập trình phần mềm và Web, chạy Docker, máy ảo và IDE: ưu tiên CPU mạnh nhiều nhân/luồng có đồ họa tích hợp (iGPU), RAM 16GB-32GB, SSD NVMe tốc độ cao và các linh kiện tương thích đồng bộ (không cần GPU rời để tối ưu ngân sách).",
  },
  {
    key: "it_ai_game",
    name: "Mảng IT: AI / Dữ liệu / Game",
    hint: "Học Trí tuệ nhân tạo (AI/ML), Khoa học dữ liệu, lập trình Game — ưu tiên cấu hình có GPU rời + CPU mạnh nhất trong tầm giá.",
    needsDiscreteGpu: true,
    prompt:
      "Học tập mảng IT chuyên sâu về Trí tuệ nhân tạo (AI), Khoa học dữ liệu và Lập trình Game: gợi ý cấu hình mạnh nhất trong tầm giá với Card đồ họa rời (GPU) + CPU đa nhân cân bằng, RAM và Nguồn tương thích.",
  },
  {
    key: "design_arch",
    name: "Mảng Kỹ thuật / Thiết kế / Media",
    hint: "Học AutoCAD, Revit, SolidWorks, Đồ họa & Dựng phim — ưu tiên GPU rời + CPU đa nhân mạnh nhất trong tầm giá.",
    needsDiscreteGpu: true,
    prompt:
      "Học tập mảng Kỹ thuật, Kiến trúc, Thiết kế đồ họa và Dựng video (AutoCAD, Revit, Premiere, Blender): gợi ý cấu hình mạnh nhất trong tầm giá với Card đồ họa rời (GPU) và CPU đa nhân tương thích đồng bộ.",
  },
  {
    key: "general_econ",
    name: "Mảng Kinh tế / Ngoại ngữ / Ngành khác",
    hint: "Word, Excel, thuyết trình, học trực tuyến, đa nhiệm — dùng CPU có iGPU tiết kiệm, hợp lý (GPU rời làm tùy chọn).",
    needsDiscreteGpu: false,
    prompt:
      "Học tập mảng Kinh tế, Ngoại ngữ, Sư phạm và đại cương (làm việc văn phòng, học trực tuyến, đa nhiệm): dùng CPU có đồ họa tích hợp (iGPU), không cần GPU rời để tối ưu chi phí hợp lý cho CPU, Mainboard, RAM 16GB và SSD NVMe.",
  },
];

function toStandardSet(value) {
  if (!value) return new Set();
  const list = Array.isArray(value) ? value : [value];
  return new Set(
    list
      .filter((v) => typeof v === "string" && v.trim())
      .map((v) => v.trim().toUpperCase()),
  );
}

function setsOverlap(setA, setB) {
  for (const item of setA) {
    if (setB.has(item)) return true;
  }
  return false;
}

function isSubset(sub, sup) {
  for (const item of sub) {
    if (!sup.has(item)) return false;
  }
  return true;
}

function normalizeStorageInterface(value) {
  const s = String(value || "")
    .trim()
    .toUpperCase()
    .replace(/[\s-]/g, "");
  if (s.includes("NVME") || s.startsWith("PCIE")) return "NVME";
  if (s.includes("SATA")) return "SATA";
  return s;
}

export function cpuHasIgpu(cpu) {
  if (!cpu) return false;
  const specs = cpu.specs || {};
  for (const key of ["has_igpu", "integrated_graphics"]) {
    if (key in specs) {
      const val = specs[key];
      if (typeof val === "boolean") return val;
      if (typeof val === "string") {
        return !["", "0", "false", "no", "none", "khong", "không"].includes(
          val.trim().toLowerCase(),
        );
      }
      return Boolean(val);
    }
  }
  const text = `${cpu.sku || ""} ${cpu.name || ""}`.toUpperCase();
  const socket = String(specs.socket || "").trim().toUpperCase();
  if (/\b(?:I[3579]-\d{4,5}[A-Z]*F|ULTRA\s+\d+\s+\d{3}[A-Z]*F|\d{4,5}K?F)\b/.test(text)) {
    return false;
  }
  if (
    /\b(?:I[3579]-\d{4,5}[A-Z]*|CORE\s+ULTRA\s+\d+\s+\d{3}[A-Z]*)\b/.test(text) ||
    (text.includes("INTEL") && ["LGA1700", "LGA1851", "LGA1200", "LGA1151", "LGA1150", "LGA1155"].includes(socket))
  ) {
    return true;
  }
  if (/\b\d{4}G(?:E|T)?\b/.test(text)) return true;
  if (/\b[789]\d{3}F\b/.test(text)) return false;
  if (socket === "AM5" || /\bRYZEN\s+[3579]\s+[789]\d{3}(?:X|X3D)?\b/.test(text)) {
    return true;
  }
  return false;
}

function evaluatePartLinkage(product, items) {
  const slug = product.category_slug;
  const specs = product.specs || {};
  const cpu = items.find((p) => p.category_slug === "cpu");
  const board = items.find((p) => p.category_slug === "motherboard");
  const rams = items.filter((p) => p.category_slug === "ram");
  const gpu = items.find((p) => p.category_slug === "gpu");
  const psu = items.find((p) => p.category_slug === "psu");
  const casePart = items.find((p) => p.category_slug === "case");
  const cooler = items.find((p) => p.category_slug === "cooler");

  const reasons = [];
  const badges = [];

  if (slug === "cpu") {
    if (cpuHasIgpu(product)) {
      badges.push("Có đồ họa tích hợp (iGPU)");
    }
    if (board) {
      const cpuSock = toStandardSet(specs.socket);
      const brdSock = toStandardSet(board.specs?.socket);
      if (cpuSock.size && brdSock.size) {
        if (!setsOverlap(cpuSock, brdSock)) {
          reasons.push(`Khác socket với Mainboard đang chọn (cần ${board.specs?.socket})`);
        } else {
          badges.push(`Khớp Socket ${board.specs?.socket}`);
        }
      }
      const cpuMem = toStandardSet(specs.memory_type);
      const brdMem = toStandardSet(board.specs?.memory_type);
      if (cpuMem.size && brdMem.size && !setsOverlap(cpuMem, brdMem)) {
        reasons.push("Chuẩn RAM của CPU không khớp với Mainboard đang chọn");
      }
    }
    if (rams.length) {
      const cpuMem = toStandardSet(specs.memory_type);
      const ramMem = toStandardSet(rams[0].specs?.memory_type);
      if (cpuMem.size && ramMem.size && !isSubset(ramMem, cpuMem)) {
        reasons.push(`Không hỗ trợ chuẩn RAM ${rams[0].specs?.memory_type} đang chọn`);
      }
    }
  } else if (slug === "motherboard") {
    if (cpu) {
      const cpuSock = toStandardSet(cpu.specs?.socket);
      const brdSock = toStandardSet(specs.socket);
      if (cpuSock.size && brdSock.size) {
        if (!setsOverlap(cpuSock, brdSock)) {
          reasons.push(`Khác socket với CPU đang chọn (cần ${cpu.specs?.socket})`);
        } else {
          badges.push(`Khớp Socket ${cpu.specs?.socket}`);
        }
      }
      const cpuMem = toStandardSet(cpu.specs?.memory_type);
      const brdMem = toStandardSet(specs.memory_type);
      if (cpuMem.size && brdMem.size) {
        if (!setsOverlap(cpuMem, brdMem)) {
          reasons.push(`Chuẩn RAM Mainboard không tương thích với CPU ${productName(cpu)}`);
        } else {
          badges.push(`Hỗ trợ ${Array.from(brdMem).join("/")}`);
        }
      }
    }
    if (rams.length) {
      const brdMem = toStandardSet(specs.memory_type);
      const ramMem = toStandardSet(rams[0].specs?.memory_type);
      if (brdMem.size && ramMem.size && !isSubset(ramMem, brdMem)) {
        reasons.push(`Không hỗ trợ RAM ${rams[0].specs?.memory_type} đang chọn`);
      }
    }
    if (casePart) {
      const brdFf = toStandardSet(specs.form_factor);
      const caseFf = toStandardSet(casePart.specs?.supported_form_factors);
      if (brdFf.size && caseFf.size && !isSubset(brdFf, caseFf)) {
        reasons.push(`Kích cỡ ${specs.form_factor} không vừa vỏ máy đang chọn`);
      }
    }
  } else if (slug === "ram") {
    const ramMem = toStandardSet(specs.memory_type);
    if (board) {
      const brdMem = toStandardSet(board.specs?.memory_type);
      if (ramMem.size && brdMem.size) {
        if (!isSubset(ramMem, brdMem)) {
          reasons.push(`Mainboard chỉ hỗ trợ ${Array.from(brdMem).join(", ")}`);
        } else {
          badges.push(`Khớp Mainboard (${specs.memory_type})`);
        }
      }
    }
    if (cpu) {
      const cpuMem = toStandardSet(cpu.specs?.memory_type);
      if (ramMem.size && cpuMem.size) {
        if (!isSubset(ramMem, cpuMem)) {
          reasons.push(`CPU chỉ hỗ trợ ${Array.from(cpuMem).join(", ")}`);
        } else if (!board) {
          badges.push(`Khớp CPU (${specs.memory_type})`);
        }
      }
    }
  } else if (slug === "gpu") {
    if (casePart) {
      const gLen = Number(specs.length_mm);
      const maxLen = Number(casePart.specs?.max_gpu_length_mm);
      if (Number.isFinite(gLen) && Number.isFinite(maxLen)) {
        if (gLen > maxLen) {
          reasons.push(`Dài ${gLen}mm, vượt giới hạn vỏ máy (${maxLen}mm)`);
        } else {
          badges.push(`Vừa vỏ máy (${gLen}/${maxLen}mm)`);
        }
      }
    }
    if (psu) {
      const psuW = Number(psu.specs?.psu_wattage);
      const cpuW = Number(cpu?.specs?.tdp_watt) || 65;
      const gpuW = Number(specs.tdp_watt) || 0;
      const recW = Math.max(
        Number(specs.recommended_psu_watt) || 0,
        Math.ceil((cpuW + gpuW + 100) * 1.25),
      );
      if (Number.isFinite(psuW) && recW > 0) {
        if (psuW < recW) {
          reasons.push(`Cần nguồn tối thiểu ${recW}W (nguồn hiện tại ${psuW}W)`);
        } else {
          badges.push(`Phù hợp nguồn ${psuW}W`);
        }
      }
    }
  } else if (slug === "ssd") {
    if (board && Array.isArray(board.specs?.supported_storage_interfaces) && specs.interface) {
      const supported = new Set(
        board.specs.supported_storage_interfaces.map(normalizeStorageInterface),
      );
      const cur = normalizeStorageInterface(specs.interface);
      if (!supported.has(cur)) {
        reasons.push(`Mainboard không hỗ trợ chuẩn ${specs.interface}`);
      } else {
        badges.push(`Khớp chuẩn ${cur} Mainboard`);
      }
    }
  } else if (slug === "psu") {
    const psuW = Number(specs.psu_wattage);
    if (Number.isFinite(psuW) && (cpu || gpu)) {
      const cpuW = Number(cpu?.specs?.tdp_watt) || 0;
      const gpuW = Number(gpu?.specs?.tdp_watt) || 0;
      const recW = Math.max(
        Number(gpu?.specs?.recommended_psu_watt) || 0,
        Math.ceil((cpuW + gpuW + 100) * 1.25),
      );
      if (psuW < recW) {
        reasons.push(`Công suất ${psuW}W thấp hơn mức khuyến nghị ${recW}W`);
      } else {
        badges.push(`Đủ công suất (khuyến nghị ${recW}W)`);
      }
    }
  } else if (slug === "case") {
    if (board) {
      const brdFf = toStandardSet(board.specs?.form_factor);
      const caseFf = toStandardSet(specs.supported_form_factors);
      if (brdFf.size && caseFf.size) {
        if (!isSubset(brdFf, caseFf)) {
          reasons.push(`Không vừa Mainboard cỡ ${board.specs?.form_factor}`);
        } else {
          badges.push(`Vừa Mainboard ${board.specs?.form_factor}`);
        }
      }
    }
    if (gpu) {
      const gLen = Number(gpu.specs?.length_mm);
      const maxLen = Number(specs.max_gpu_length_mm);
      if (Number.isFinite(gLen) && Number.isFinite(maxLen) && gLen > maxLen) {
        reasons.push(`Không vừa GPU dài ${gLen}mm (tối đa ${maxLen}mm)`);
      }
    }
    if (cooler) {
      const cHeight = Number(cooler.specs?.height_mm);
      const maxHeight = Number(specs.max_cooler_height_mm);
      if (Number.isFinite(cHeight) && Number.isFinite(maxHeight) && cHeight > maxHeight) {
        reasons.push(`Không vừa tản nhiệt cao ${cHeight}mm (tối đa ${maxHeight}mm)`);
      }
    }
  } else if (slug === "cooler") {
    if (cpu) {
      const cpuSock = toStandardSet(cpu.specs?.socket);
      const clrSock = toStandardSet(specs.supported_sockets || specs.socket);
      if (cpuSock.size && clrSock.size) {
        if (!isSubset(cpuSock, clrSock)) {
          reasons.push(`Không hỗ trợ socket ${cpu.specs?.socket} của CPU`);
        } else {
          badges.push(`Khớp Socket ${cpu.specs?.socket}`);
        }
      }
    }
    if (casePart) {
      const cHeight = Number(specs.height_mm);
      const maxHeight = Number(casePart.specs?.max_cooler_height_mm);
      if (Number.isFinite(cHeight) && Number.isFinite(maxHeight) && cHeight > maxHeight) {
        reasons.push(`Cao ${cHeight}mm, vượt giới hạn vỏ máy (${maxHeight}mm)`);
      }
    }
  }

  return {
    compatible: reasons.length === 0,
    reasons,
    badges,
  };
}

function Picker({ category, catalog, items, onSelect, onClose }) {
  const [search, setSearch] = useState("");
  const [sort, setSort] = useState("price_asc");
  const [onlyCompatible, setOnlyCompatible] = useState(true);

  const hasLinkedContext = useMemo(
    () => items.some((p) => p.category_slug !== category.slug),
    [items, category.slug],
  );

  const allEvaluated = useMemo(() => {
    return catalog.products
      .filter(
        (p) =>
          p.category_slug === category.slug &&
          normalize(`${p.name} ${p.sku} ${p.brand}`).includes(normalize(search)),
      )
      .map((p) => ({
        product: p,
        linkage: evaluatePartLinkage(p, items),
      }))
      .sort((a, b) => {
        if (a.linkage.compatible !== b.linkage.compatible) {
          return a.linkage.compatible ? -1 : 1;
        }
        return sort === "price_asc"
          ? a.product.best_price - b.product.best_price
          : b.product.best_price - a.product.best_price;
      });
  }, [catalog.products, category.slug, search, sort, items]);

  const compatibleCount = useMemo(
    () => allEvaluated.filter((entry) => entry.linkage.compatible).length,
    [allEvaluated],
  );

  const visibleEntries = useMemo(() => {
    if (hasLinkedContext && onlyCompatible && compatibleCount > 0) {
      return allEvaluated.filter((entry) => entry.linkage.compatible);
    }
    return allEvaluated;
  }, [allEvaluated, hasLinkedContext, onlyCompatible, compatibleCount]);

  const ramType = items.find((p) => p.category_slug === "ram")?.specs
    ?.memory_type;
  return (
    <Dialog
      title={`Chọn ${categoryNames[category.slug] || category.name}`}
      onClose={onClose}
      wide
    >
      <div className="picker-toolbar">
        <div className="search-field">
          <Search size={18} />
          <input
            autoFocus
            aria-label="Tìm trong danh mục"
            placeholder="Tìm tên hoặc mã linh kiện…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <select
          aria-label="Sắp xếp linh kiện"
          value={sort}
          onChange={(e) => setSort(e.target.value)}
        >
          <option value="price_asc">Giá tăng dần</option>
          <option value="price_desc">Giá giảm dần</option>
        </select>
      </div>
      {hasLinkedContext && (
        <div className="picker-linkage-bar">
          <label className="compare-diff-toggle">
            <input
              type="checkbox"
              checked={onlyCompatible && compatibleCount > 0}
              disabled={compatibleCount === 0}
              onChange={(e) => setOnlyCompatible(e.target.checked)}
            />
            <span>
              Chỉ hiện linh kiện tương thích với cấu hình đang chọn ({compatibleCount}/
              {allEvaluated.length})
            </span>
          </label>
        </div>
      )}
      <div className="picker-products">
        {visibleEntries.map(({ product: p, linkage }) => {
          const selected = items.some((item) => item._id === p._id);
          const mixed =
            category.slug === "ram" &&
            ramType &&
            p.specs?.memory_type !== ramType &&
            !selected;
          return (
            <article className="picker-product" key={p._id}>
              <div className="product-image">
                <ProductPhoto product={p} />
              </div>
              <div>
                <span className="product-brand">{p.brand}</span>
                <h3>{productName(p)}</h3>
                <p>{specSummary(p)}</p>
                <small>Còn {p.stock_quantity} đơn vị</small>
                {linkage.badges.length > 0 && linkage.compatible && (
                  <div className="picker-compat-badges">
                    {linkage.badges.map((b) => (
                      <span key={b} className="picker-compat-pill ok">
                        ✓ {b}
                      </span>
                    ))}
                  </div>
                )}
                {!linkage.compatible &&
                  linkage.reasons.map((r) => (
                    <p key={r} className="warning-text small">
                      {r}
                    </p>
                  ))}
                {mixed && linkage.compatible && (
                  <p className="warning-text">
                    Thay RAM hiện tại để dùng {p.specs.memory_type}.
                  </p>
                )}
              </div>
              <div className="picker-price">
                <strong>{currency(p.best_price)}</strong>
                <button
                  className={`button ${selected ? "button-outline" : "button-primary"}`}
                  disabled={p.stock_quantity <= 0}
                  onClick={() => onSelect(p)}
                >
                  {selected ? "Đã chọn" : mixed ? "Thay chuẩn RAM" : "Chọn"}
                  {selected ? <CheckCircle2 size={17} /> : <Plus size={17} />}
                </button>
              </div>
            </article>
          );
        })}
        {!visibleEntries.length && (
          <div className="empty-state">
            <Search size={30} />
            <p>Chưa có sản phẩm phù hợp với từ khóa này.</p>
          </div>
        )}
      </div>
    </Dialog>
  );
}

function serializeBuildItem(p) {
  return p.external
    ? {
        product_id: p._id,
        quantity: p.quantity,
        owned: true,
        external: true,
        category_slug: p.category_slug,
        name: p.name,
        sku: p.sku,
        brand: p.brand || "Ngoài kho",
        specs: p.specs || {},
      }
    : {
        product_id: p._id,
        quantity: p.quantity,
        ...(p.owned ? { owned: true } : {}),
      };
}

export default function Builder({
  catalog,
  loading,
  error,
  retry,
  items,
  setItems,
  user,
  openLogin,
  notify,
}) {
  const [params, setParams] = useSearchParams();
  const navigate = useNavigate();
  const conversationId = params.get("hoi-thoai");
  const mode = params.get("che-do") === "thu-cong" ? "manual" : "ai";
  const [purpose, setPurpose] = useState("gaming");
  const [studyField, setStudyField] = useState("it_software");
  const activeStudyField =
    studyFields.find((f) => f.key === studyField) || studyFields[0];
  const [budget, setBudget] = useState("25000000");
  const budgetAmount = budget === "" ? null : Number(budget);
  const [prompt, setPrompt] = useState("");
  const [picker, setPicker] = useState(null);
  const [visionOpen, setVisionOpen] = useState(false);
  const [previewProduct, setPreviewProduct] = useState(null);
  const [busy, setBusy] = useState(false);
  const [aiError, setAiError] = useState("");
  const [result, setResult] = useState(null);
  const [assessment, setAssessment] = useState(null);
  const [saving, setSaving] = useState(false);
  const request = useRef(null);
  const { reduced: reduce } = useMotionPreference();
  const ownedItems = useMemo(() => items.filter((p) => p.owned), [items]);
  const buyItems = useMemo(() => items.filter((p) => !p.owned), [items]);
  const total = useMemo(
    () => buyItems.reduce((sum, p) => sum + p.best_price * p.quantity, 0),
    [buyItems],
  );
  const selectedCpu = useMemo(
    () => items.find((p) => p.category_slug === "cpu"),
    [items],
  );
  const selectedCpuHasIgpu = useMemo(
    () => cpuHasIgpu(selectedCpu),
    [selectedCpu],
  );
  const externalCpuLacksStoreBoard = useMemo(
    () =>
      Boolean(
        selectedCpu?.external &&
          selectedCpu?.specs?.socket &&
          !catalog.products.some(
            (p) =>
              p.category_slug === "motherboard" &&
              p.stock_quantity > 0 &&
              evaluatePartLinkage(p, [selectedCpu]).compatible,
          ),
      ),
    [selectedCpu, catalog.products],
  );
  const missing = useMemo(
    () =>
      catalog.categories.filter(
        (c) =>
          c.required_in_build &&
          !(c.slug === "gpu" && selectedCpuHasIgpu) &&
          !(c.slug === "motherboard" && externalCpuLacksStoreBoard) &&
          !items.some((p) => p.category_slug === c.slug),
      ),
    [catalog.categories, selectedCpuHasIgpu, externalCpuLacksStoreBoard, items],
  );
  const optionalCompatibleGpus = useMemo(
    () =>
      !selectedCpuHasIgpu || items.some((p) => p.category_slug === "gpu")
        ? []
        : catalog.products
            .filter(
              (p) =>
                p.category_slug === "gpu" &&
                p.stock_quantity > 0 &&
                evaluatePartLinkage(p, items).compatible,
            )
            .sort((a, b) => a.best_price - b.best_price)
            .slice(0, 3),
    [selectedCpuHasIgpu, items, catalog.products],
  );

  const signature = useMemo(
    () =>
      JSON.stringify(
        items
          .map(serializeBuildItem)
          .sort((a, b) => a.product_id.localeCompare(b.product_id)),
      ),
    [items],
  );
  const validationKey = useMemo(
    () =>
      JSON.stringify([
        signature,
        items.map((p) => [p.stock_quantity, p.best_price, p.specs]),
        catalog.categories.map((c) => [
          c.slug,
          c.required_in_build,
          c.allow_multiple,
        ]),
      ]),
    [signature, items, catalog.categories],
  );
  const currentAssessment =
    items.length && assessment?.key === validationKey ? assessment : null;
  const compatibility = currentAssessment?.data;
  const checkError = currentAssessment?.error;
  const checking = items.length > 0 && !currentAssessment;

  useEffect(() => () => request.current?.abort(), []);
  useEffect(() => {
    const controller = new AbortController();
    if (!items.length) return () => controller.abort();
    const timer = setTimeout(async () => {
      try {
        const response = await api.post(
          "/builder/check-compatibility",
          { items: JSON.parse(signature) },
          { signal: controller.signal },
        );
        if (!controller.signal.aborted)
          setAssessment({ key: validationKey, data: response.data.data });
      } catch (err) {
        if (!controller.signal.aborted)
          setAssessment({ key: validationKey, error: errorMessage(err) });
      }
    }, 400);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [signature, validationKey, items.length]);

  function switchMode(value) {
    const next = new URLSearchParams(params);
    if (value === "manual") next.set("che-do", "thu-cong");
    else next.delete("che-do");
    setParams(next, { replace: true });
  }
  function choose(product) {
    const category = catalog.categories.find(
      (c) => c.slug === product.category_slug,
    );
    let syncedNotice = "";
    if (!items.some((p) => p._id === product._id)) {
      const newPart = { ...product, quantity: 1 };
      let next = [
        ...items.filter(
          (p) =>
            p.category_slug !== product.category_slug ||
            (category?.allow_multiple &&
              (product.category_slug !== "ram" ||
                p.specs?.memory_type === product.specs?.memory_type)),
        ),
        newPart,
      ];

      const inStockPool = catalog.products
        .filter((p) => p.stock_quantity > 0)
        .sort((a, b) => a.best_price - b.best_price);

      if (product.category_slug === "cpu") {
        const board = next.find((p) => p.category_slug === "motherboard");
        let activeBoard = board;
        if (board && !evaluatePartLinkage(board, [newPart]).compatible) {
          if (board.owned) {
            syncedNotice = `Lưu ý: Mainboard đã có sẵn (${productName(board)}) chưa khớp với CPU mới.`;
          } else {
            const replacementBoard = inStockPool.find(
              (p) =>
                p.category_slug === "motherboard" &&
                evaluatePartLinkage(p, [newPart]).compatible,
            );
            if (replacementBoard) {
              activeBoard = { ...replacementBoard, quantity: 1 };
              next = next.map((p) =>
                p.category_slug === "motherboard" ? activeBoard : p,
              );
              syncedNotice = `Đã tự động đồng bộ Mainboard (${productName(replacementBoard)}) khớp với CPU mới.`;
            }
          }
        }
        const anchorParts = [newPart, ...(activeBoard ? [activeBoard] : [])];
        const rams = next.filter((p) => p.category_slug === "ram");
        if (
          rams.length &&
          !rams.some((r) => r.owned) &&
          rams.some((r) => !evaluatePartLinkage(r, anchorParts).compatible)
        ) {
          const replacementRam = inStockPool.find(
            (p) =>
              p.category_slug === "ram" &&
              evaluatePartLinkage(p, anchorParts).compatible,
          );
          if (replacementRam) {
            next = [
              ...next.filter((p) => p.category_slug !== "ram"),
              { ...replacementRam, quantity: 1 },
            ];
            syncedNotice =
              syncedNotice ||
              `Đã tự động đồng bộ RAM (${productName(replacementRam)}) khớp với CPU mới.`;
          }
        }
        const cooler = next.find((p) => p.category_slug === "cooler");
        if (
          cooler &&
          !cooler.owned &&
          !evaluatePartLinkage(cooler, anchorParts).compatible
        ) {
          const replacementCooler = inStockPool.find(
            (p) =>
              p.category_slug === "cooler" &&
              evaluatePartLinkage(p, anchorParts).compatible,
          );
          next = replacementCooler
            ? next.map((p) =>
                p.category_slug === "cooler"
                  ? { ...replacementCooler, quantity: 1 }
                  : p,
              )
            : next.filter((p) => p.category_slug !== "cooler");
        }
      } else if (product.category_slug === "motherboard") {
        const cpu = next.find((p) => p.category_slug === "cpu");
        let activeCpu = cpu;
        if (cpu && !evaluatePartLinkage(cpu, [newPart]).compatible) {
          if (cpu.owned) {
            syncedNotice = `Lưu ý: CPU đã có sẵn (${productName(cpu)}) chưa khớp với Mainboard mới.`;
          } else {
            const replacementCpu = inStockPool.find(
              (p) =>
                p.category_slug === "cpu" &&
                evaluatePartLinkage(p, [newPart]).compatible,
            );
            if (replacementCpu) {
              activeCpu = { ...replacementCpu, quantity: 1 };
              next = next.map((p) =>
                p.category_slug === "cpu" ? activeCpu : p,
              );
              syncedNotice = `Đã tự động đồng bộ CPU (${productName(replacementCpu)}) khớp với Mainboard mới.`;
            }
          }
        }
        const anchorParts = [newPart, ...(activeCpu ? [activeCpu] : [])];
        const rams = next.filter((p) => p.category_slug === "ram");
        if (
          rams.length &&
          !rams.some((r) => r.owned) &&
          rams.some((r) => !evaluatePartLinkage(r, anchorParts).compatible)
        ) {
          const replacementRam = inStockPool.find(
            (p) =>
              p.category_slug === "ram" &&
              evaluatePartLinkage(p, anchorParts).compatible,
          );
          if (replacementRam) {
            next = [
              ...next.filter((p) => p.category_slug !== "ram"),
              { ...replacementRam, quantity: 1 },
            ];
            syncedNotice =
              syncedNotice ||
              `Đã tự động đồng bộ RAM (${productName(replacementRam)}) khớp với Mainboard mới.`;
          }
        }
        const cooler = next.find((p) => p.category_slug === "cooler");
        if (
          cooler &&
          !cooler.owned &&
          activeCpu &&
          !evaluatePartLinkage(cooler, [activeCpu]).compatible
        ) {
          const replacementCooler = inStockPool.find(
            (p) =>
              p.category_slug === "cooler" &&
              evaluatePartLinkage(p, anchorParts).compatible,
          );
          next = replacementCooler
            ? next.map((p) =>
                p.category_slug === "cooler"
                  ? { ...replacementCooler, quantity: 1 }
                  : p,
              )
            : next.filter((p) => p.category_slug !== "cooler");
        }
      }
      setItems(next);
    }
    if (syncedNotice) notify(syncedNotice);
    setResult(null);
    setAiError("");
    setPicker(null);
  }

  function autoLinkFromCpu(cpuProduct) {
    if (!cpuProduct) return;
    const inStockPool = catalog.products
      .filter((p) => p.stock_quantity > 0)
      .sort((a, b) => a.best_price - b.best_price);
    const hasIgpu = cpuHasIgpu(cpuProduct);
    const isOfficeMode =
      purpose === "office" ||
      (purpose === "study" && !activeStudyField.needsDiscreteGpu);
    const isStrongCpu =
      (cpuProduct.best_price || 0) >= 4500000 ||
      Number(cpuProduct.specs?.tdp_watt || 0) >= 100;

    let built = [{ ...cpuProduct, quantity: cpuProduct.quantity || 1 }];
    const warnings = [];
    const pickCompatible = (slug) => {
      const existingList = items.filter((p) => p.category_slug === slug);
      const ownedList = existingList.filter((p) => p.owned);
      if (ownedList.length) {
        for (const ownedPart of ownedList) {
          built.push(ownedPart);
          if (!evaluatePartLinkage(ownedPart, built).compatible) {
            warnings.push(`${productName(ownedPart)} (đã có sẵn) chưa khớp hoàn toàn với CPU`);
          }
        }
        return ownedList[0];
      }
      const existing = existingList[0];
      if (existing && evaluatePartLinkage(existing, built).compatible) {
        built.push(existing);
        return existing;
      }
      const matches = inStockPool.filter(
        (p) => p.category_slug === slug && evaluatePartLinkage(p, built).compatible,
      );
      let match = matches[0];
      if (slug === "motherboard" && isStrongCpu && matches.length > 1) {
        const betterBoard = matches.find(
          (b) => !/\b(?:H610|A520|A620)\b/i.test(`${b.sku || ""} ${b.name || ""}`),
        );
        if (betterBoard) match = betterBoard;
      }
      if (match) {
        const part = { ...match, quantity: 1 };
        built.push(part);
        return part;
      }
      return null;
    };

    pickCompatible("motherboard");
    pickCompatible("ram");
    const ownedGpu = items.find((p) => p.category_slug === "gpu" && p.owned);
    if (ownedGpu) {
      built.push(ownedGpu);
    } else if (!hasIgpu || !isOfficeMode) {
      const existingGpu = items.find((p) => p.category_slug === "gpu");
      if (existingGpu && evaluatePartLinkage(existingGpu, built).compatible) {
        built.push(existingGpu);
      } else if (!hasIgpu) {
        pickCompatible("gpu");
      }
    }
    pickCompatible("ssd");
    pickCompatible("case");
    pickCompatible("psu");
    pickCompatible("cooler");

    setItems(built);
    setResult(null);
    setAiError("");
    notify(
      warnings.length
        ? `Đã ghép bộ linh kiện theo ${productName(cpuProduct)}. Lưu ý: ${warnings.join("; ")}.`
        : hasIgpu && !ownedGpu
          ? `Đã ghép bộ linh kiện tương thích theo ${productName(cpuProduct)}. GPU rời được để ở mục tùy chọn chọn thêm.`
          : `Đã ghép đầy đủ Mainboard và linh kiện tương thích theo ${productName(cpuProduct)}.`,
    );
  }
  function quantity(product, amount) {
    if (
      !catalog.categories.find((c) => c.slug === product.category_slug)
        ?.allow_multiple
    )
      return;
    setItems((current) =>
      current.map((p) =>
        p._id === product._id
          ? {
              ...p,
              quantity: Math.max(
                1,
                Math.min(p.stock_quantity, p.quantity + amount),
              ),
            }
          : p,
      ),
    );
    setResult(null);
  }
  function remove(id) {
    setItems((current) => current.filter((p) => p._id !== id));
    setResult(null);
  }
  function toggleOwned(id) {
    setItems((current) =>
      current.map((p) => (p._id === id ? { ...p, owned: !p.owned } : p)),
    );
    setResult(null);
  }
  function chooseOwned(product) {
    const category = catalog.categories.find(
      (c) => c.slug === product.category_slug,
    );
    setItems((current) => {
      if (current.some((p) => p._id === product._id)) {
        return current.map((p) =>
          p._id === product._id
            ? {
                ...p,
                owned: true,
                ...(product.images?.length ? { images: product.images } : {}),
              }
            : p,
        );
      }
      return [
        ...current.filter(
          (p) =>
            p.category_slug !== product.category_slug ||
            (category?.allow_multiple &&
              (product.category_slug !== "ram" ||
                p.specs?.memory_type === product.specs?.memory_type)),
        ),
        { ...product, quantity: 1, owned: true },
      ];
    });
    setResult(null);
    setAiError("");
    setPicker(null);
    if (mode !== "ai") switchMode("ai");
    notify(
      `Đã đánh dấu ${productName(product)} là linh kiện đã có sẵn (0 ₫). Nhập ngân sách và bấm "Tìm cấu hình phù hợp" để AI ghép các linh kiện còn lại.`,
    );
  }
  async function suggest(event) {
    event.preventDefault();
    if (!Number.isSafeInteger(budgetAmount) || budgetAmount <= 0 || budgetAmount > 1000000000) {
      setAiError("Ngân sách cần từ 1 đến 1.000.000.000 đồng.");
      return;
    }
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    setBusy(true);
    setAiError("");
    setResult(null);
    try {
      const basePurposePrompt =
        purpose === "study"
          ? activeStudyField.prompt
          : purposes.find((p) => p.key === purpose).prompt;
      const existingPartsPayload = ownedItems.map(serializeBuildItem);
      const isContinuingConversation = Boolean(
        user && /^[1-9]\d{0,18}$/.test(conversationId || ""),
      );
      const currentPartsPayload = isContinuingConversation
        ? buyItems.map(serializeBuildItem)
        : [];
      const response = await api.post(
        "/ai/suggest",
        {
          budget: budgetAmount,
          ...(existingPartsPayload.length
            ? { existing_parts: existingPartsPayload }
            : {}),
          ...(currentPartsPayload.length
            ? { current_parts: currentPartsPayload }
            : {}),
          ...(isContinuingConversation
            ? { conversation_id: conversationId }
            : {}),
          prompt: `${basePurposePrompt}\n${prompt.trim() || "Chọn một cấu hình hoàn chỉnh phù hợp với ngân sách."}`,
        },
        { signal: controller.signal, timeout: 200000 },
      );
      if (controller.signal.aborted) return;
      const data = response.data;
      const build = (data.build || []).map((part) => {
        if (part.external) {
          const existingExternal = items.find((p) => p._id === part.product_id);
          return {
            _id: part.product_id,
            product_id: part.product_id,
            external: true,
            owned: true,
            category_slug: part.category_slug,
            name: part.name,
            sku: part.sku,
            brand: part.brand || "Ngoài kho",
            best_price: 0,
            stock_quantity: part.quantity || 1,
            quantity: part.quantity || 1,
            specs: part.specs || {},
            images: existingExternal?.images?.length ? existingExternal.images : [],
            reason: part.reason,
          };
        }
        const product = catalog.products.find((p) => p._id === part.product_id);
        if (!product) throw new Error("CATALOG_CHANGED");
        const isOwnedAll = Boolean(
          part.existing_quantity > 0 && part.existing_quantity >= part.quantity,
        );
        const effectiveQuantity = isOwnedAll
          ? part.quantity
          : part.existing_quantity > 0 && Number.isInteger(part.purchase_quantity)
            ? Math.max(1, part.purchase_quantity)
            : part.quantity;
        return {
          ...product,
          best_price: part.price,
          quantity: effectiveQuantity,
          reason: part.reason,
          owned: isOwnedAll,
        };
      });
      if (!build.length) {
        setAiError(
          data.explanation ||
            "AI chưa tìm được cấu hình phù hợp trong kho. Hãy điều chỉnh ngân sách hoặc nhu cầu.",
        );
        return;
      }
      setItems(build);
      setResult(data);
      if (user && /^[1-9]\d{0,18}$/.test(data.conversation_id || "")) {
        const next = new URLSearchParams(params);
        next.set("hoi-thoai", data.conversation_id);
        setParams(next, { replace: true });
      }
      if (!data.success)
        setAiError(
          "AI chưa xác nhận cấu hình hoàn chỉnh. Xem thông tin còn thiếu bên dưới.",
        );
      else notify("Đã nhận cấu hình từ AI. Bạn có thể đổi từng linh kiện.");
    } catch (err) {
      if (!controller.signal.aborted)
        setAiError(
          err.message === "CATALOG_CHANGED"
            ? "Kho hàng đã thay đổi. Hãy tải lại dữ liệu trước khi build."
            : errorMessage(err),
        );
    } finally {
      if (request.current === controller) setBusy(false);
    }
  }
  async function save() {
    if (!user) {
      openLogin();
      return;
    }
    setSaving(true);
    try {
      const configLabel =
        purpose === "study"
          ? `PCMaker - Học tập (${activeStudyField.name})`
          : `PCMaker - ${purposes.find((p) => p.key === purpose).name}`;
      await api.post("/builder/save-config", {
        config_name: configLabel,
        items: JSON.parse(signature),
        total_price: total,
      });
      notify("Đã lưu cấu hình vào tài khoản của bạn.");
    } catch (err) {
      notify(errorMessage(err), "error");
    } finally {
      setSaving(false);
    }
  }

  const blocked =
    !items.length ||
    busy ||
    checking ||
    saving ||
    !compatibility ||
    ["incompatible", "incomplete"].includes(compatibility.status);
  const status = checking
    ? "Đang kiểm tra tương thích…"
    : checkError
      ? "Chưa kiểm tra được cấu hình"
      : !items.length
        ? "Chưa có linh kiện"
        : compatibility?.status === "incompatible"
          ? "Có linh kiện không tương thích"
          : compatibility?.status === "incomplete"
            ? "Cần bổ sung linh kiện hoặc thông số"
            : compatibility
              ? "Phù hợp theo thông số đã kiểm tra"
              : "Chưa xác nhận tương thích";
  return (
    <main className="container inner-page">
      <PageHeading title="" />
      <div className="section-head">
        <div>
          <div className="section-kicker">CẤU HÌNH DÀNH RIÊNG CHO BẠN</div>
          <h1>
            Build PC theo cách của bạn<span className="heading-dot">.</span>
          </h1>
          <p>Biến nhu cầu thành hiệu năng. Để PCMaker đồng hành cùng bạn.</p>
        </div>
        <span className="demo-label">Trợ lý AI · Linh kiện trong kho</span>
      </div>
      {conversationId && user && (
        <p className="small muted">
          Đang tiếp tục cuộc tư vấn đã lưu. Nhập yêu cầu mới để điều chỉnh cấu
          hình{" "}
          <button
            type="button"
            className="text-link"
            onClick={() => {
              const next = new URLSearchParams(params);
              next.delete("hoi-thoai");
              setParams(next, { replace: true });
              setResult(null);
              setAiError("");
            }}
          >
            · Bắt đầu tư vấn mới
          </button>
        </p>
      )}
      <div className="tabs" role="tablist" aria-label="Chế độ xây dựng">
        <button
          type="button"
          role="tab"
          aria-selected={mode === "ai"}
          className={mode === "ai" ? "selected" : ""}
          onClick={() => switchMode("ai")}
        >
          <Icon name="spark" />
          Build với AI
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={mode === "manual"}
          className={mode === "manual" ? "selected" : ""}
          onClick={() => switchMode("manual")}
        >
          <Icon name="cpu" />
          Tự chọn linh kiện
        </button>
      </div>
      <div className="builder-layout">
        <div>
          <AnimatePresence initial={false}>
            {mode === "ai" && (
              <motion.section
                className="panel ai-form-figma"
                key="ai-form"
                initial={reduce ? false : { opacity: 0, y: -12 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: reduce ? 0 : -8 }}
                transition={{ duration: reduce ? 0 : 0.2 }}
              >
                <h2>Cho chúng tôi biết về PC của bạn</h2>
                <p className="muted">
                  Một vài thông tin nhỏ. Một cấu hình đúng ý.
                </p>
                <form onSubmit={suggest}>
                  <fieldset disabled={busy || loading || Boolean(error)}>
                    <label htmlFor="budget">Ngân sách dự kiến cho cả cấu hình (VNĐ)</label>
                    <input
                      id="budget"
                      className="full"
                      type="number"
                      min="1"
                      max="1000000000"
                      step="1"
                      required
                      value={budget}
                      onChange={(e) => setBudget(e.target.value)}
                    />
                    <div className="quick-options" role="group" aria-label="Mức ngân sách gợi ý">
                      {[15000000, 25000000, 35000000, 50000000, 100000000].map((value) => (
                        <button
                          type="button"
                          aria-pressed={value === budgetAmount}
                          className={value === budgetAmount ? "selected" : ""}
                          key={value}
                          onClick={() => setBudget(String(value))}
                        >
                          {value / 1000000} triệu
                        </button>
                      ))}
                    </div>
                    <span className="field-group-label" id="purpose-group-label">Nhu cầu sử dụng</span>
                    <div className="quick-options" role="group" aria-labelledby="purpose-group-label">
                      {["gaming", "study", "office", "work"]
                        .map((key) => purposes.find((p) => p.key === key))
                        .map((p) => (
                          <button
                            type="button"
                            key={p.key}
                            aria-pressed={purpose === p.key}
                            className={purpose === p.key ? "selected" : ""}
                            onClick={() => setPurpose(p.key)}
                          >
                            {p.name}
                          </button>
                        ))}
                    </div>
                    {purpose === "study" && (
                      <div className="study-field-box">
                        <span className="field-group-label" id="study-field-group-label">Chuyên ngành / Mảng học tập của bạn</span>
                        <div
                          className="quick-options study-field-options"
                          role="group"
                          aria-labelledby="study-field-group-label"
                        >
                          {studyFields.map((field) => (
                            <button
                              type="button"
                              key={field.key}
                              aria-pressed={studyField === field.key}
                              className={
                                studyField === field.key ? "selected" : ""
                              }
                              onClick={() => setStudyField(field.key)}
                            >
                              {field.name}
                            </button>
                          ))}
                        </div>
                        <small className="study-field-hint">
                          {activeStudyField.hint}
                        </small>
                      </div>
                    )}
                    <label htmlFor="build-prompt">Yêu cầu thêm</label>
                    <textarea
                      className="full"
                      id="build-prompt"
                      maxLength={8000}
                      rows={3}
                      placeholder="Ví dụ: Chơi Valorant 144fps, case màu đen, ưu tiên máy chạy êm..."
                      value={prompt}
                      onChange={(e) => setPrompt(e.target.value)}
                    />
                    <div className="owned-parts-panel">
                      <div className="owned-parts-head">
                        <strong>Đã có sẵn linh kiện?</strong>
                        <div className="owned-parts-actions">
                          <button
                            type="button"
                            className="button button-outline"
                            onClick={() => setVisionOpen(true)}
                          >
                            <Camera size={15} />
                            Quét ảnh linh kiện (AI)
                          </button>
                        </div>
                      </div>
                      {ownedItems.length > 0 ? (
                        <div className="owned-parts-chips">
                          {ownedItems.map((item) => (
                            <span className="owned-part-chip" key={item._id}>
                              <span>
                                {categoryNames[item.category_slug] || item.category_slug}:{" "}
                                <strong>{productName(item)}</strong> (0 ₫)
                              </span>
                              <button
                                type="button"
                                className="icon-button"
                                aria-label={`Bỏ linh kiện đã có ${productName(item)}`}
                                onClick={() => remove(item._id)}
                              >
                                <Icon name="close" size={13} />
                              </button>
                            </span>
                          ))}
                        </div>
                      ) : (
                        <small className="muted">
                          Nếu bạn đã có sẵn CPU/RAM/GPU ở nhà, quét ảnh vào đây hoặc đánh dấu ở danh sách bên dưới — AI sẽ giữ nguyên tầm giá cấu hình theo ngân sách, ghép phần còn lại tương thích và không tính tiền món đã có.
                        </small>
                      )}
                    </div>
                    <button className="primary ai-submit" type="submit">
                      {busy ? (
                        <>
                          <LoaderCircle className="spin" size={18} />
                          AI đang xây dựng cấu hình...
                        </>
                      ) : (
                        <>
                          <Icon name="spark" size={18} />
                          Tìm cấu hình phù hợp
                          <Icon name="arrow" size={18} />
                        </>
                      )}
                    </button>
                  </fieldset>
                </form>
                {busy && (
                  <div className="ai-working" role="status">
                    <div className="ai-processing-line" />
                    <p>
                      Đang đối chiếu nhu cầu với kho linh kiện. Kết quả có thể
                      mất khoảng một phút.
                    </p>
                    <button
                      className="text-link"
                      onClick={() => {
                        request.current?.abort();
                        setBusy(false);
                      }}
                    >
                      Dừng chờ kết quả
                    </button>
                  </div>
                )}
                {aiError && <Notice kind="error">{aiError}</Notice>}
              </motion.section>
            )}
          </AnimatePresence>
          {(mode === "manual" || items.length > 0) && (
            <section className="panel" aria-labelledby="parts-title">
              <div className="panel-title">
                <h2 id="parts-title">
                  {result ? "Cấu hình AI gợi ý" : "Linh kiện trong cấu hình"}
                </h2>
                <div className="builder-panel-actions">
                  <button
                    type="button"
                    className="button button-outline"
                    disabled={busy}
                    onClick={() => setVisionOpen(true)}
                  >
                    <Camera size={15} />
                    Quét ảnh linh kiện
                  </button>
                  <button
                    className="text-link"
                    disabled={!items.length || busy}
                    onClick={() => {
                      setItems([]);
                      setResult(null);
                    }}
                  >
                    Xóa tất cả
                  </button>
                </div>
              </div>
              {result?.explanation && (
                <div className="success-message">
                  <Icon name="spark" size={18} />
                  {result.explanation}
                </div>
              )}
              {(result?.compatibility?.issues || [])
                .filter((i) => i.code === "NO_DGPU_IN_BUDGET")
                .map((issue) => (
                  <Notice key={issue.code} kind="warning">
                    {issue.message}
                  </Notice>
                ))}
              {loading ? (
                <Loading />
              ) : error ? (
                <Notice kind="error">
                  {error}
                  <button className="text-link" onClick={retry}>
                    Thử lại
                  </button>
                </Notice>
              ) : (
                catalog.categories.map((category) => {
                  const selected = items.filter(
                    (p) => p.category_slug === category.slug,
                  );
                  const c = designCategories.find(
                    (c) => c.slug === category.slug,
                  );
                  return (
                    <div key={category.slug}>
                      {(selected.length ? selected : [null]).map(
                        (product, i) => (
                          <motion.div
                            className="component-row build-component-row"
                            key={product?._id || i}
                            initial={reduce ? false : { opacity: 0, x: -12 }}
                            animate={{ opacity: 1, x: 0 }}
                            transition={{ duration: reduce ? 0 : 0.3 }}
                          >
                            {product ? (
                              <button type="button" className="component-photo photo-preview-trigger" aria-label={`Xem ảnh ${productName(product)}`} onClick={() => setPreviewProduct(product)}>
                                <ProductPhoto product={product} />
                              </button>
                            ) : (
                              <div className="component-icon">
                                <Icon name={c?.icon || "cpu"} size={23} />
                              </div>
                            )}
                            <div className="component-copy">
                              <small>
                                {c?.name || category.name}
                                {(!category.required_in_build ||
                                  (category.slug === "gpu" &&
                                    selectedCpuHasIgpu)) &&
                                  " · Tùy chọn"}
                                {category.slug === "gpu" &&
                                  selectedCpuHasIgpu &&
                                  " (CPU đã có đồ họa tích hợp)"}
                              </small>
                              {product ? (
                                <button
                                  type="button"
                                  className="component-name"
                                  onClick={() => setPreviewProduct(product)}
                                >
                                  {productName(product)}
                                </button>
                              ) : category.slug === "gpu" &&
                                selectedCpuHasIgpu ? (
                                <>
                                  <strong>
                                    Đang dùng đồ họa tích hợp (iGPU) của CPU — Có thể chọn thêm GPU rời
                                  </strong>
                                  <span>
                                    {/^(?:CPU|Bộ vi xử lý|Bo vi xu ly)/i.test(
                                      productName(selectedCpu),
                                    )
                                      ? productName(selectedCpu)
                                      : `CPU ${productName(selectedCpu)}`}{" "}
                                    đã tích hợp đồ họa (iGPU), đủ xuất hình cho văn phòng / học tập.
                                  </span>
                                  {optionalCompatibleGpus.length > 0 && (
                                    <div className="optional-gpu-suggestions">
                                      <small>Gợi ý GPU rời tương thích cấu hình (tùy chọn nâng cấp):</small>
                                      <div className="optional-gpu-chips">
                                        {optionalCompatibleGpus.map((g) => (
                                          <button
                                            key={g._id}
                                            type="button"
                                            className="optional-gpu-chip"
                                            disabled={busy}
                                            onClick={() => choose(g)}
                                          >
                                            <span>+ {productName(g)}</span>
                                            <strong>{currency(g.best_price)}</strong>
                                          </button>
                                        ))}
                                      </div>
                                    </div>
                                  )}
                                </>
                              ) : category.slug === "motherboard" &&
                                externalCpuLacksStoreBoard ? (
                                <>
                                  <strong>
                                    Kho chưa bán Mainboard Socket {selectedCpu?.specs?.socket} — Dùng hoặc mua riêng Mainboard tương thích
                                  </strong>
                                  <span>
                                    Các linh kiện còn lại (RAM, GPU, SSD, Nguồn, Vỏ máy, Tản nhiệt) vẫn được AI gợi ý và kiểm tra tương thích đầy đủ với {productName(selectedCpu)}.
                                  </span>
                                </>
                              ) : (
                                <strong>Chưa chọn linh kiện</strong>
                              )}
                              {product && (
                                <>
                                  <span>
                                    {specSummary(product)} ·{" "}
                                    {product.external ? (
                                      <strong className="stock-ok">
                                        0 ₫ (Linh kiện ngoài kho · Đã có sẵn)
                                      </strong>
                                    ) : product.owned ? (
                                      <strong className="stock-ok">
                                        0 ₫ (Đã có sẵn)
                                      </strong>
                                    ) : (
                                      currency(
                                        product.best_price * product.quantity,
                                      )
                                    )}
                                  </span>
                                  {!product.external && (
                                    <label className="owned-inline-toggle">
                                      <input
                                        type="checkbox"
                                        disabled={busy}
                                        checked={Boolean(product.owned)}
                                        onChange={() => toggleOwned(product._id)}
                                      />
                                      <span>Đã có sẵn linh kiện này (không tính tiền khi đặt hàng)</span>
                                    </label>
                                  )}
                                  {category.slug === "gpu" &&
                                    selectedCpuHasIgpu && (
                                      <div className="cpu-autolink-row">
                                        <button
                                          type="button"
                                          className="text-link"
                                          disabled={busy}
                                          onClick={() => remove(product._id)}
                                        >
                                          Bỏ GPU rời để dùng đồ họa tích hợp (iGPU) của CPU
                                        </button>
                                      </div>
                                    )}
                                  {category.slug === "cpu" &&
                                    missing.length > 0 && (
                                      <div className="cpu-autolink-row">
                                        <button
                                          type="button"
                                          className="text-link"
                                          disabled={busy}
                                          onClick={() =>
                                            autoLinkFromCpu(product)
                                          }
                                        >
                                          + Tự động ghép Mainboard &amp; bộ linh kiện phù hợp với CPU này
                                        </button>
                                      </div>
                                    )}
                                  <div className="part-quantity">
                                    <div className="quantity">
                                      <button
                                        disabled={
                                          busy ||
                                          !category.allow_multiple ||
                                          product.quantity <= 1
                                        }
                                        aria-label={`Giảm số lượng ${productName(product)}`}
                                        onClick={() => quantity(product, -1)}
                                      >
                                        <Minus size={12} />
                                      </button>
                                      <span>{product.quantity}</span>
                                      <button
                                        disabled={
                                          busy ||
                                          !category.allow_multiple ||
                                          product.quantity >=
                                            product.stock_quantity
                                        }
                                        aria-label={`Tăng số lượng ${productName(product)}`}
                                        onClick={() => quantity(product, 1)}
                                      >
                                        <Plus size={12} />
                                      </button>
                                    </div>
                                    <small>
                                      {category.slug === "ram"
                                        ? "Số bộ RAM theo mã hàng"
                                        : "Số đơn vị bán"}
                                    </small>
                                    <button
                                      className="icon-button"
                                      disabled={busy}
                                      aria-label={`Bỏ ${productName(product)}`}
                                      onClick={() => remove(product._id)}
                                    >
                                      <Icon name="close" size={14} />
                                    </button>
                                  </div>
                                  {product.reason && (
                                    <details className="part-reason">
                                      <summary>Lý do AI chọn</summary>
                                      <p>{product.reason}</p>
                                    </details>
                                  )}
                                </>
                              )}
                            </div>
                            <button
                              className="outline"
                              disabled={busy}
                              onClick={() => setPicker(category)}
                            >
                              {product
                                ? "Thay đổi"
                                : category.slug === "gpu" && selectedCpuHasIgpu
                                  ? "Chọn thêm"
                                  : "Chọn"}
                            </button>
                          </motion.div>
                        ),
                      )}
                      {category.allow_multiple && selected.length > 0 && (
                        <button
                          className="text-link add-part"
                          disabled={busy}
                          onClick={() => setPicker(category)}
                        >
                          Thêm {c?.name || category.name}
                          <Icon name="arrow" size={14} />
                        </button>
                      )}
                    </div>
                  );
                })
              )}
            </section>
          )}
        </div>
        <aside className="panel summary">
          {items.length ? (
            <div className="summary-parts">
              <div
                className="summary-photo-grid"
                aria-label="Ảnh linh kiện đã chọn"
              >
                {items.map((p) => (
                  <motion.figure key={p._id} title={productName(p)}
                    initial={reduce ? false : { opacity: 0, scale: 0.9 }}
                    animate={{ opacity: 1, scale: 1 }}
                    transition={{ duration: reduce ? 0 : 0.25 }}
                  >
                    <button type="button" className="summary-part-photo photo-preview-trigger" aria-label={`Xem ảnh ${productName(p)}`} onClick={() => setPreviewProduct(p)}>
                      <ProductPhoto product={p} />
                    </button>
                    <figcaption>
                      {designCategories.find((c) => c.slug === p.category_slug)
                        ?.name || p.category_slug}
                      {p.quantity > 1 && ` ×${p.quantity}`}
                    </figcaption>
                  </motion.figure>
                ))}
              </div>
              <p>{items.length} mã linh kiện đã chọn</p>
              {items.some((p) => !p.images?.length) && (
                <small>
                  Ảnh minh họa theo loại linh kiện ·{" "}
                  <a
                    href="/image-credits.html"
                    target="_blank"
                    rel="noreferrer"
                  >
                    Nguồn ảnh
                  </a>
                </small>
              )}
            </div>
          ) : (
            <div className="summary-art">
              <Icon name="case" size={62} />
              <span>Cấu hình của bạn sẽ xuất hiện ở đây</span>
            </div>
          )}
          <h2>Tổng quan cấu hình</h2>
          <div className="summary-line">
            <span>Ngân sách</span>
            <strong>{budgetAmount === null ? "Chưa nhập" : currency(budgetAmount)}</strong>
          </div>
          {ownedItems.length > 0 && (
            <div className="summary-line">
              <span>Linh kiện đã có sẵn</span>
              <strong className="stock-ok">{ownedItems.length} món · 0 ₫</strong>
            </div>
          )}
          <div className="summary-line">
            <span>Tổng cần mua thêm</span>
            <strong className="accent">{currency(total)}</strong>
          </div>
          {mode === "ai" && budgetAmount !== null && total > budgetAmount && (
            <p className="warning-text small">
              Vượt ngân sách {currency(total - budgetAmount)}
            </p>
          )}
          <div className="compat" aria-live="polite">
            {checking ? (
              <LoaderCircle size={21} className="spin" />
            ) : (
              <Icon name="shield" size={21} />
            )}
            <div>
              <strong>{status}</strong>
              <p>
                {!items.length
                  ? "Socket, chuẩn RAM và công suất nguồn sẽ được kiểm tra tự động."
                  : missing.length
                    ? `Còn thiếu: ${missing.map((c) => categoryNames[c.slug] || c.name).join(", ")}`
                    : "Đối chiếu theo thông số hiện có trong kho."}
              </p>
            </div>
          </div>
          {checkError && <Notice kind="error">{checkError}</Notice>}
          {(() => {
            const baseIssues = compatibility?.issues || [];
            const seenCodes = new Set(baseIssues.map((i) => i.code));
            const extraAiIssues = (result?.compatibility?.issues || []).filter(
              (i) => i.code === "NO_DGPU_IN_BUDGET" && !seenCodes.has(i.code),
            );
            const allIssues = [...baseIssues, ...extraAiIssues];
            return allIssues.length > 0 ? (
              <div className="compatibility-details">
                {allIssues.map((issue, i) => (
                  <p
                    key={issue.code + i}
                    className={issue.severity === "error" ? "warning-text" : ""}
                  >
                    {issue.message}
                  </p>
                ))}
              </div>
            ) : null;
          })()}
          {compatibility?.unchecked_checks?.length > 0 && (
            <details className="unchecked-details">
              <summary>Thông tin chưa được xác minh</summary>
              {compatibility.unchecked_checks.map((key) => (
                <p key={key}>{uncheckedLabels[key] || key}</p>
              ))}
            </details>
          )}
          <button
            className="primary full"
            disabled={blocked || !buyItems.length}
            onClick={() =>
              user
                ? navigate("/dat-hang?nguon=cau-hinh")
                : openLogin("/dat-hang?nguon=cau-hinh")
            }
          >
            <Icon name="cart" size={17} />
            {ownedItems.length > 0 ? "Đặt phần linh kiện mua thêm" : "Đặt cấu hình này"}
            <Icon name="arrow" size={17} />
          </button>
          <button className="outline full" disabled={blocked} onClick={save}>
            {saving ? "Đang lưu…" : "Lưu cấu hình"}
          </button>
          <button
            type="button"
            className="outline full"
            disabled={!items.length || busy}
            onClick={() => exportBuildQuotePDF(items, total, compatibility, user)}
          >
            <Printer size={15} />
            Xuất Báo giá PDF / Bản in chuẩn
          </button>
          <button
            className="text-link"
            disabled={!items.length || busy}
            onClick={() => downloadBuild(items, total, compatibility)}
          >
            <Download size={15} />
            Tải danh sách linh kiện (.txt)
          </button>
        </aside>
      </div>
      {previewProduct && <ProductPhotoDialog product={previewProduct} onClose={() => setPreviewProduct(null)} />}
      {visionOpen && (
        <ImageSearchDialog
          mode="builder"
          onClose={() => setVisionOpen(false)}
          onPickOwned={chooseOwned}
          onPickBuy={choose}
        />
      )}
      {picker && (
        <Picker
          category={picker}
          catalog={catalog}
          items={items}
          onSelect={choose}
          onClose={() => setPicker(null)}
        />
      )}
    </main>
  );
}
