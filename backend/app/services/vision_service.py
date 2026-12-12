"""Low-token Multimodal Vision service for PC component image recognition & local SQL catalog matching."""
import asyncio
from collections import OrderedDict
from hashlib import sha256
import io
import logging
import re
import unicodedata
import warnings

from typing import Optional
from fastapi import HTTPException
from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app import config
from app.database.connection import db
from app.database.store import store
from app.services.compatibility import cpu_has_igpu
from app.services.gemini_router import get_model_chain, mark_model_healthy, mark_model_unavailable

MAX_IMAGE_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB
VISION_MAX_DIMENSION = 1024  # Sharp enough to read small model/sticker text on GPUs, RAM, and SSDs
VISION_WEBP_QUALITY = 88
VISION_TIMEOUT_SECONDS = 55
VISION_CACHE_MAX_ITEMS = 256

ALLOWED_CATEGORIES = {"", "cpu", "motherboard", "ram", "gpu", "ssd", "psu", "case", "cooler"}

_VISION_CACHE: OrderedDict[str, dict] = OrderedDict()
_VISION_INFLIGHT: dict[str, asyncio.Future] = {}


class VisionComponentResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    is_pc_component: bool = Field(default=False)
    is_desktop_pc: bool = Field(default=True)
    is_blurry: bool = Field(default=False)
    category_slug: str = Field(default="", max_length=32)
    brand: str = Field(default="", max_length=64)
    model_name: str = Field(default="", max_length=120)
    keywords: list[str] = Field(default_factory=list, max_length=8)
    socket: str = Field(default="", max_length=32)
    memory_type: list[str] = Field(default_factory=list, max_length=4)
    tdp_watt: int = Field(default=0, ge=0, le=1000)
    has_igpu: Optional[bool] = Field(default=None)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    summary: str = Field(default="", max_length=240)


def assess_recognition_quality(
    recognition: dict,
    matches: list[dict],
    exact_in_catalog: bool,
) -> tuple[bool, str]:
    """Decide whether the uploaded image is too blurry or unrecognizable so UI can ask for a clearer photo."""
    if not recognition or not recognition.get("is_pc_component"):
        return True, "not_pc_component"

    conf = float(recognition.get("confidence") or 0.0)
    is_blurry = bool(recognition.get("is_blurry"))
    category_slug = _normalize_text(recognition.get("category_slug", ""))
    model_name = str(recognition.get("model_name") or "").strip()
    brand = str(recognition.get("brand") or "").strip()
    summary_norm = _normalize_text(recognition.get("summary", ""))
    blur_hint = any(
        phrase in summary_norm
        for phrase in ("qua mo", "bi mo", "nhoe", "khong ro", "khong the doc", "khong doc duoc", "mo nhoe", "thieu sang")
    )

    if (is_blurry or blur_hint) and (conf < 0.65 or not exact_in_catalog):
        return True, "too_blurry"
    if conf < 0.5:
        return True, "too_blurry" if (is_blurry or blur_hint) else "low_confidence"
    if not category_slug and not matches:
        return True, "low_confidence"
    if not model_name and not brand and not matches:
        return True, "low_confidence"
    return False, ""


def _normalize_text(value: str) -> str:
    if not value:
        return ""
    decomposed = unicodedata.normalize("NFD", str(value)).replace("đ", "d").replace("Đ", "D")
    clean = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return clean.lower().strip()


def _extract_tokens(value: str) -> list[str]:
    norm = _normalize_text(value)
    return [tok for tok in re.findall(r"[a-z0-9]+", norm) if len(tok) >= 2]


def prepare_vision_image(raw_bytes: bytes) -> tuple[bytes, str, tuple[int, int]]:
    """Validate, EXIF-orient, resize to <= 768px (1 tile), strip metadata, and return (webp_bytes, sha256_hex, (w, h))."""
    if not raw_bytes:
        raise HTTPException(400, "Vui lòng chọn một tệp ảnh linh kiện.")
    if len(raw_bytes) > MAX_IMAGE_UPLOAD_BYTES:
        raise HTTPException(400, "Ảnh tải lên vượt quá giới hạn 5 MB.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw_bytes)) as img:
                w, h = img.size
                if w <= 0 or h <= 0 or w * h > 25_000_000:
                    raise HTTPException(400, "Kích thước ảnh không hợp lệ hoặc quá lớn.")
                img.load()
                img = ImageOps.exif_transpose(img)
                if img.mode not in ("RGB", "RGBA"):
                    img = img.convert("RGB")
                elif img.mode == "RGBA":
                    bg = Image.new("RGB", img.size, (255, 255, 255))
                    bg.paste(img, mask=img.split()[3])
                    img = bg
                if max(img.size) > VISION_MAX_DIMENSION:
                    img.thumbnail((VISION_MAX_DIMENSION, VISION_MAX_DIMENSION), Image.Resampling.LANCZOS)
                out = io.BytesIO()
                img.save(out, format="WEBP", quality=VISION_WEBP_QUALITY, method=4)
                webp_bytes = out.getvalue()
                dimensions = img.size
    except HTTPException:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, Image.DecompressionBombWarning, OSError, ValueError):
        raise HTTPException(400, "Định dạng ảnh không hợp lệ hoặc độ phân giải quá lớn. Vui lòng chọn ảnh JPG, PNG hoặc WebP.") from None

    digest = sha256(webp_bytes).hexdigest()
    return webp_bytes, digest, dimensions


GENERIC_SPEC_TOKENS = {
    "ddr3", "ddr4", "ddr5", "gddr5", "gddr6", "gddr6x", "gddr7",
    "4gb", "6gb", "8gb", "12gb", "16gb", "24gb", "32gb", "48gb", "64gb",
    "4g", "6g", "8g", "12g", "16g", "24g", "32g", "64g",
    "1x8gb", "2x8gb", "1x16gb", "2x16gb", "2x32gb",
    "250gb", "256gb", "500gb", "512gb", "1000gb", "1tb", "2tb", "4tb",
    "1600mhz", "2666mhz", "3000mhz", "3200mhz", "3600mhz", "4800mhz", "5200mhz", "5600mhz", "6000mhz", "6400mhz",
    "pcie", "gen3", "gen4", "gen5", "m2", "sata", "nvme", "2280",
    "rgb", "argb", "oc", "gaming", "pro", "plus", "wifi", "black", "white", "edition", "v2", "v3",
}


def _extract_gpu_signature(text: str):
    """Extract normalized GPU chip signature (family, number, suffix), e.g. ('rtx', '5070', 'ti')."""
    upper = _normalize_text(text).upper()
    m = re.search(
        r"\b(RTX|GTX|RX|ARC)[\s-]*([AB]?\d{3,4})\s*(TI\s*SUPER|SUPER|TI|XTX|XT|GRE)?\b",
        upper,
    )
    if m:
        fam = m.group(1).lower()
        num = m.group(2).lower()
        suf = re.sub(r"\s+", "", (m.group(3) or "").lower())
        return (fam, num, suf)
    # Handle compact vendor SKUs like G507T (5070 Ti), G506T (5060 Ti), G5060 (5060)
    m_sku = re.search(r"\bG(50[6789]|40[6789])(T|S)?\b", upper)
    if m_sku:
        num = m_sku.group(1) + "0" if len(m_sku.group(1)) == 3 else m_sku.group(1)
        suf = {"T": "ti", "S": "super"}.get(m_sku.group(2) or "", "")
        return ("rtx", num, suf)
    return None


def _extract_cpu_signature(text: str):
    """Extract normalized CPU model code, e.g. 'i9-9900k', 'i5-12400f', 'ryzen-7-5700x3d'."""
    upper = _normalize_text(text).upper()
    m_intel = re.search(r"\b(I[3579])[\s-]*(\d{4,5}[A-Z]{0,2})\b", upper)
    if m_intel:
        return f"{m_intel.group(1).lower()}-{m_intel.group(2).lower()}"
    m_ultra = re.search(r"\bULTRA\s*([579])[\s-]*(\d{3}[A-Z]{0,2})\b", upper)
    if m_ultra:
        return f"ultra-{m_ultra.group(1)}-{m_ultra.group(2).lower()}"
    m_amd = re.search(r"\bRYZEN\s*([3579])[\s-]*(\d{4}[A-Z0-9]{0,3})\b", upper)
    if m_amd:
        return f"ryzen-{m_amd.group(1)}-{m_amd.group(2).lower()}"
    return None


def _extract_mb_chipset(text: str):
    upper = _normalize_text(text).upper()
    m = re.search(
        r"\b(H55|H61|B75|Z77|H81|B85|Z97|H110|B150|B250|Z270|H310|B360|B365|Z370|Z390|"
        r"H410|B460|H510|B560|Z490|Z590|H610|B660|B760|Z690|Z790|H810|B860|Z890|"
        r"A320|B450|A520|B550|X470|X570|A620|B650E?|B840|B850|X670E?|X870E?)[A-Z0-9-]*\b",
        upper,
    )
    return m.group(1).lower() if m else None


def _extract_ram_specs(text: str, specs: dict | None = None):
    specs = specs or {}
    upper = _normalize_text(text).upper()
    mem = None
    raw_mem = specs.get("memory_type")
    if isinstance(raw_mem, list) and raw_mem:
        mem = str(raw_mem[0]).strip().upper()
    elif isinstance(raw_mem, str) and raw_mem.strip():
        mem = raw_mem.strip().upper()
    if not mem:
        m_ddr = re.search(r"\b(DDR[345])\b", upper)
        if m_ddr:
            mem = m_ddr.group(1)
    cap = specs.get("capacity_gb")
    if not isinstance(cap, (int, float)) or cap <= 0:
        cap = None
        m_kit = re.search(r"\b([1-4])\s*[X×]\s*(\d{1,3})\s*GB?\b", upper)
        if m_kit:
            cap = int(m_kit.group(1)) * int(m_kit.group(2))
        else:
            caps = [int(x) for x in re.findall(r"\b(4|8|16|24|32|48|64|96|128)\s*GB?\b", upper)]
            if caps:
                cap = max(caps)
    bus = specs.get("bus_speed_mhz")
    if not isinstance(bus, (int, float)) or bus <= 0:
        bus = None
        m_bus = re.search(r"\b(1600|2133|2400|2666|3000|3200|3600|4800|5200|5600|6000|6400|7200)\s*(?:MHZ|MT/?S)?\b", upper)
        if m_bus:
            bus = int(m_bus.group(1))
    return (mem.lower() if mem else None, int(cap) if cap else None, int(bus) if bus else None)


def _extract_ssd_specs(text: str, specs: dict | None = None):
    specs = specs or {}
    upper = _normalize_text(text).upper()
    cap = specs.get("capacity_gb")
    if not isinstance(cap, (int, float)) or cap <= 0:
        cap = None
        m_tb = re.search(r"\b(\d+(?:\.\d+)?)\s*TB\b", upper)
        if m_tb:
            cap = int(round(float(m_tb.group(1)) * 1000))
        else:
            m_gb = re.search(r"\b(120|128|240|250|256|480|500|512|960|1000|1024|2000|2048|4000)\s*GB?\b", upper)
            if m_gb:
                cap = int(m_gb.group(1))
    raw_iface = str(specs.get("interface") or "").upper()
    iface = None
    if "NVME" in raw_iface or "PCIE" in raw_iface or "NVME" in upper or "PCIE" in upper or "M.2" in upper:
        iface = "nvme"
    elif "SATA" in raw_iface or "SATA" in upper or "2.5" in upper:
        iface = "sata"
    return (int(cap) if cap else None, iface)


def _extract_psu_watt(text: str, specs: dict | None = None):
    specs = specs or {}
    w = specs.get("psu_wattage")
    if isinstance(w, (int, float)) and w > 0:
        return int(w)
    m = re.search(r"\b([3-9]\d{2}|1[0-6]\d{2})\s*W\b", _normalize_text(text).upper())
    return int(m.group(1)) if m else None


def match_catalog_products(recognition: dict, catalog_products: list[dict], limit: int = 6) -> list[dict]:
    """Zero-token local matching of VisionComponentResult against SQL Server products with strict conflict penalties."""
    if not recognition.get("is_pc_component"):
        return []

    rec_cat = _normalize_text(recognition.get("category_slug", ""))
    rec_brand = _normalize_text(recognition.get("brand", ""))
    rec_model = _normalize_text(recognition.get("model_name", ""))
    rec_keywords = [_normalize_text(k) for k in (recognition.get("keywords") or []) if str(k).strip()]
    rec_full = " ".join(filter(None, [rec_brand, rec_model, " ".join(rec_keywords)]))

    model_tokens = set(_extract_tokens(rec_model))
    keyword_tokens = set()
    for kw in rec_keywords:
        keyword_tokens.update(_extract_tokens(kw))
    all_query_tokens = model_tokens | keyword_tokens
    # Model codes containing digits, excluding generic spec sizes/standards (16gb, ddr4, 3200mhz...)
    code_tokens = {
        t for t in all_query_tokens
        if any(ch.isdigit() for ch in t) and t not in GENERIC_SPEC_TOKENS
    }

    rec_gpu = _extract_gpu_signature(rec_full) if rec_cat in ("", "gpu") else None
    rec_cpu = _extract_cpu_signature(rec_full) if rec_cat in ("", "cpu") else None
    rec_mb = _extract_mb_chipset(rec_full) if rec_cat in ("", "motherboard") else None
    rec_ram = _extract_ram_specs(rec_full, {"memory_type": recognition.get("memory_type")}) if rec_cat == "ram" else (None, None, None)
    rec_ssd = _extract_ssd_specs(rec_full) if rec_cat == "ssd" else (None, None)
    rec_psu_w = _extract_psu_watt(rec_full) if rec_cat == "psu" else None

    scored = []
    for product in catalog_products:
        p_cat = _normalize_text(product.get("category_slug", ""))
        if rec_cat and p_cat != rec_cat:
            continue

        score = 20.0 if rec_cat else 0.0
        score_cap = 99.0
        reasons = ["Cùng danh mục linh kiện"] if rec_cat else []
        p_specs = product.get("specs") or {}
        p_brand = _normalize_text(product.get("brand", ""))
        p_haystack = _normalize_text(f"{product.get('name', '')} {product.get('sku', '')} {product.get('brand', '')}")
        p_tokens = set(_extract_tokens(p_haystack))
        specs_text = _normalize_text(" ".join(str(v) for v in p_specs.values()))
        p_all_tokens = p_tokens | set(_extract_tokens(specs_text))

        # --- Category-specific structured matching with HARD conflict penalties ---
        if p_cat == "gpu" and rec_gpu:
            p_gpu = _extract_gpu_signature(p_haystack)
            if p_gpu:
                if p_gpu == rec_gpu:
                    score += 54.0
                    reasons.insert(0, f"Khớp chính xác GPU {rec_gpu[0].upper()} {rec_gpu[1].upper()}{(' ' + rec_gpu[2].upper()) if rec_gpu[2] else ''}")
                elif p_gpu[:2] == rec_gpu[:2]:
                    score += 10.0
                    score_cap = min(score_cap, 70.0)
                    reasons.append(f"Cùng dòng {rec_gpu[0].upper()} {rec_gpu[1].upper()} (khác phiên bản Ti/Super/XT)")
                else:
                    score -= 75.0
        elif p_cat == "cpu" and rec_cpu:
            p_cpu = _extract_cpu_signature(p_haystack)
            if p_cpu:
                if p_cpu == rec_cpu:
                    score += 54.0
                    reasons.insert(0, f"Khớp chính xác CPU {rec_cpu.upper()}")
                else:
                    score -= 75.0
        elif p_cat == "motherboard" and rec_mb:
            p_mb = _extract_mb_chipset(p_haystack)
            if p_mb:
                if p_mb == rec_mb:
                    score += 46.0
                    reasons.insert(0, f"Khớp chipset {rec_mb.upper()}")
                else:
                    score -= 55.0
        elif p_cat == "ram":
            p_mem, p_cap, p_bus = _extract_ram_specs(p_haystack, p_specs)
            r_mem, r_cap, r_bus = rec_ram
            if r_mem and p_mem:
                if r_mem == p_mem:
                    score += 24.0
                    reasons.append(f"Khớp chuẩn {r_mem.upper()}")
                else:
                    score -= 65.0
            if r_cap and p_cap:
                if r_cap == p_cap:
                    score += 24.0
                    reasons.append(f"Khớp dung lượng {r_cap}GB")
                else:
                    score -= 35.0
            if r_bus and p_bus:
                if r_bus == p_bus:
                    score += 12.0
                    reasons.append(f"Khớp bus {r_bus}MHz")
                else:
                    score -= 8.0
        elif p_cat == "ssd":
            p_cap, p_iface = _extract_ssd_specs(p_haystack, p_specs)
            r_cap, r_iface = rec_ssd
            if r_cap and p_cap:
                if abs(p_cap - r_cap) <= max(32, r_cap * 0.08):
                    score += 25.0
                    reasons.append(f"Khớp dung lượng {p_cap}GB")
                else:
                    score -= 35.0
            if r_iface and p_iface:
                if r_iface == p_iface:
                    score += 14.0
                    reasons.append(f"Khớp chuẩn {r_iface.upper()}")
                else:
                    score -= 35.0
        elif p_cat == "psu" and rec_psu_w:
            p_w = _extract_psu_watt(p_haystack, p_specs)
            if p_w:
                if p_w == rec_psu_w:
                    score += 32.0
                    reasons.insert(0, f"Khớp công suất {p_w}W")
                elif abs(p_w - rec_psu_w) <= 100:
                    score += 8.0
                else:
                    score -= 35.0

        # --- Brand, exact model text, and specific model-code tokens ---
        if rec_brand and (p_brand == rec_brand or rec_brand in p_brand or p_brand in rec_brand):
            score += 14.0
            reasons.append(f"Cùng thương hiệu {product.get('brand')}")

        if rec_model and len(rec_model) >= 4 and rec_model in p_haystack:
            score += 32.0
            reasons.append("Khớp trực tiếp tên model")

        if code_tokens:
            matched_codes = {t for t in code_tokens if t in p_all_tokens or t in p_haystack}
            if matched_codes:
                ratio = len(matched_codes) / len(code_tokens)
                score += 20.0 * ratio
                reasons.append("Khớp mã dòng (" + ", ".join(sorted(matched_codes)[:3]).upper() + ")")

        if all_query_tokens:
            matched_general = all_query_tokens & p_all_tokens
            if matched_general:
                score += 10.0 * (len(matched_general) / len(all_query_tokens))

        if product.get("stock_quantity", 0) > 0:
            score += 2.0

        if score >= 42.0:
            capped_score = min(score, score_cap)
            normalized_pct = min(99, max(45, int(round(capped_score))))
            scored.append({
                "product": product,
                "match_score": normalized_pct,
                "match_reasons": reasons[:3],
                "_raw_score": capped_score,
            })

    scored.sort(key=lambda item: (-item["_raw_score"], item["product"].get("best_price", 0)))
    return [
        {
            **entry["product"],
            "match_score": entry["match_score"],
            "match_reasons": entry["match_reasons"],
        }
        for entry in scored[:limit]
    ]


def _normalize_socket(raw: str) -> str:
    if not raw:
        return ""
    cleaned = re.sub(r"\b(?:SOCKET|CPU)\b", "", str(raw).upper()).strip()
    cleaned = re.sub(r"[\s_-]+", "", cleaned)
    if re.fullmatch(r"LGA\d{4}", cleaned):
        return cleaned
    if re.fullmatch(r"AM[45]", cleaned):
        return cleaned
    return cleaned


def _infer_socket_from_text(text: str) -> str:
    upper = str(text or "").upper()
    if (
        re.search(r"\bLGA\s*1851\b", upper)
        or re.search(r"\bCORE\s+ULTRA\s+[579]\s+2\d{2}[A-Z]*\b", upper)
        or re.search(r"\b(?:Z890|B860|H810)\b", upper)
    ):
        return "LGA1851"
    if (
        re.search(r"\bLGA\s*1700\b", upper)
        or re.search(r"\bI[3579]-(?:12|13|14)\d{3}[A-Z]*\b", upper)
        or re.search(r"\b(?:Z790|Z690|B760|B660|H670|H610)\b", upper)
    ):
        return "LGA1700"
    if (
        re.search(r"\bLGA\s*1200\b", upper)
        or re.search(r"\bI[3579]-(?:10|11)\d{3}[A-Z]*\b", upper)
        or re.search(r"\b(?:Z590|Z490|B560|B460|H570|H510|H470|H410)\b", upper)
    ):
        return "LGA1200"
    if (
        re.search(r"\bLGA\s*1151\b", upper)
        or re.search(r"\bI[3579]-[6789]\d{3}[A-Z]*\b", upper)
        or re.search(r"\b(?:Z390|Z370|H370|B365|B360|H310|Z270|B250|H110)\b", upper)
    ):
        return "LGA1151"
    if (
        re.search(r"\bLGA\s*1150\b", upper)
        or re.search(r"\bI[3579]-[45]\d{3}[A-Z]*\b", upper)
        or re.search(r"\b(?:H81|B85|H87|Z87|H97|Z97)\b", upper)
    ):
        return "LGA1150"
    if (
        re.search(r"\bLGA\s*1155\b", upper)
        or re.search(r"\bI[357]-[23]\d{3}[A-Z]*\b", upper)
        or re.search(r"\b(?:H61|B75|H77|Z68|Z77)\b", upper)
    ):
        return "LGA1155"
    if (
        re.search(r"\bLGA\s*1156\b", upper)
        or re.search(r"\b(?:I[357]-[5678]\d{2}[A-Z]*|X34\d{2})\b", upper)
        or re.search(r"\b(?:H55|H57|P55)\b", upper)
    ):
        return "LGA1156"
    if (
        re.search(r"\bAM5\b", upper)
        or re.search(r"\bRYZEN\s+[3579]\s+[789]\d{3}[A-Z0-9]*\b", upper)
        or re.search(r"\b(?:X870|X670|B850|B840|B650|A620)\b", upper)
    ):
        return "AM5"
    if (
        re.search(r"\bAM4\b", upper)
        or re.search(r"\bRYZEN\s+[3579]\s+[12345]\d{3}[A-Z0-9]*\b", upper)
        or re.search(r"\b(?:X570|X470|B550|B450|A520|A320)\b", upper)
    ):
        return "AM4"
    return ""


def _standard_set(value) -> set[str]:
    if not value:
        return set()
    values = value if isinstance(value, list) else [value]
    return {str(v).strip().upper() for v in values if isinstance(v, str) and str(v).strip()}


def _nonempty_subset(sub: set[str], sup: set[str]) -> bool:
    return bool(sub) and bool(sup) and sub.issubset(sup)


def _infer_memory_types(recognition: dict, combined_text: str, socket: str = "") -> list[str]:
    raw_mem = [
        str(m).strip().upper()
        for m in (recognition.get("memory_type") or [])
        if str(m).strip().upper() in {"DDR3", "DDR4", "DDR5"}
    ]
    if not raw_mem:
        upper = combined_text.upper()
        if "DDR5" in upper:
            raw_mem.append("DDR5")
        if "DDR4" in upper:
            raw_mem.append("DDR4")
        if "DDR3" in upper:
            raw_mem.append("DDR3")
    if not raw_mem:
        if socket in {"AM5", "LGA1851"}:
            raw_mem = ["DDR5"]
        elif socket in {"AM4", "LGA1200", "LGA1151"}:
            raw_mem = ["DDR4"]
        elif socket in {"LGA1150", "LGA1155", "LGA1156"}:
            raw_mem = ["DDR3"]
        elif socket == "LGA1700":
            raw_mem = ["DDR4", "DDR5"]
    return raw_mem


def _infer_gpu_tdp_watt(recognition: dict, combined_text: str) -> int:
    tdp = int(recognition.get("tdp_watt") or 0)
    if tdp > 0:
        return tdp
    upper = combined_text.upper()
    if re.search(r"\b(?:4090|5090|3090|7900\s*XTX)\b", upper):
        return 450
    if re.search(r"\b(?:5080|4080|3080|7900\s*XT|6900|6950)\b", upper):
        return 320
    if re.search(r"\b(?:5070\s*TI|9070\s*XT)\b", upper):
        return 300
    if re.search(r"\b(?:4070\s*TI|3070\s*TI|7800|6800)\b", upper):
        return 260
    if re.search(r"\b(?:5070)\b", upper):
        return 250
    if re.search(r"\b(?:9070)\b", upper):
        return 220
    if re.search(r"\b(?:4070|3070|7700|6700|6750)\b", upper):
        return 200
    if re.search(r"\b(?:5060\s*TI)\b", upper):
        return 180
    if re.search(r"\b(?:5060|4060|3060|2060|7600|6600|6650|1660)\b", upper):
        return 145
    if re.search(r"\b(?:3050|1650|6500|6400|1050)\b", upper):
        return 100
    return 180


def find_compatible_companions(recognition: dict, catalog_products: list[dict], digest: str) -> dict:
    """Build an external owned part for any recognized desktop PC component and find compatible in-stock companions."""
    empty = {
        "socket_supported": False,
        "external_owned_part": None,
        "compatible_companions": {"motherboards": [], "rams": [], "coolers": []},
    }
    if not recognition.get("is_pc_component") or not recognition.get("is_desktop_pc", True):
        return empty
    category_slug = _normalize_text(recognition.get("category_slug", ""))
    if category_slug not in {"cpu", "motherboard", "ram", "gpu", "ssd", "psu", "case", "cooler"}:
        return empty

    combined_text = " ".join([
        str(recognition.get("brand", "")),
        str(recognition.get("model_name", "")),
        " ".join(recognition.get("keywords") or []),
    ])
    upper = combined_text.upper()
    in_stock = [p for p in catalog_products if p.get("stock_quantity", 0) > 0]
    brand_label = str(recognition.get("brand") or "Ngoài kho").strip()
    model_label = str(recognition.get("model_name") or "").strip() or f"{brand_label} ({category_slug.upper()})".strip()

    if category_slug == "cpu":
        socket = _normalize_socket(recognition.get("socket", "")) or _infer_socket_from_text(combined_text)
        raw_mem = _infer_memory_types(recognition, combined_text, socket)
        mem_set = set(raw_mem)

        tdp = int(recognition.get("tdp_watt") or 0)
        if tdp <= 0:
            if socket in {"LGA1151", "LGA1150"} and re.search(r"\b\d{4}K(?:F|S)?\b", upper):
                tdp = 95
            elif re.search(r"\b\d{4,5}K(?:F|S)?\b", upper):
                tdp = 125
            elif re.search(r"\bRYZEN\s+[79]\s+\d{4}X(?:3D)?\b", upper):
                tdp = 105
            else:
                tdp = 65

        has_igpu_val = recognition.get("has_igpu")
        if has_igpu_val is None:
            has_igpu_val = cpu_has_igpu({
                "sku": recognition.get("model_name", ""),
                "name": combined_text,
                "specs": {"socket": socket} if socket else {},
            })

        motherboards = [
            p for p in in_stock
            if socket
            and p.get("category_slug") == "motherboard"
            and _normalize_socket((p.get("specs") or {}).get("socket", "")) == socket
            and (not mem_set or bool(mem_set & _standard_set((p.get("specs") or {}).get("memory_type"))))
        ]
        motherboards.sort(key=lambda p: p.get("best_price", 0))
        socket_supported = len(motherboards) > 0

        if motherboards:
            board_mem_union = set()
            for b in motherboards:
                board_mem_union.update(_standard_set((b.get("specs") or {}).get("memory_type")))
            effective_mem = sorted(mem_set & board_mem_union) if (mem_set and board_mem_union) else (raw_mem or sorted(board_mem_union))
        else:
            effective_mem = raw_mem or ["DDR4"]

        rams = [
            p for p in in_stock
            if p.get("category_slug") == "ram"
            and _nonempty_subset(_standard_set((p.get("specs") or {}).get("memory_type")), set(effective_mem))
        ]
        rams.sort(key=lambda p: p.get("best_price", 0))

        coolers = [
            p for p in in_stock
            if socket
            and p.get("category_slug") == "cooler"
            and socket in {
                _normalize_socket(s)
                for s in ((p.get("specs") or {}).get("supported_sockets") or [(p.get("specs") or {}).get("socket") or ""])
            }
        ]
        coolers.sort(key=lambda p: p.get("best_price", 0))

        specs = {
            "memory_type": effective_mem or ["DDR4", "DDR5"],
            "tdp_watt": tdp,
            "has_igpu": bool(has_igpu_val),
        }
        if socket:
            specs["socket"] = socket

        external_owned_part = {
            "_id": f"ext-cpu-{digest[:10]}",
            "product_id": f"ext-cpu-{digest[:10]}",
            "external": True,
            "owned": True,
            "store_has_matching_board": socket_supported,
            "category_slug": "cpu",
            "brand": brand_label,
            "name": model_label,
            "sku": f"EXT-CPU-{socket or 'CUSTOM'}",
            "best_price": 0,
            "stock_quantity": 1,
            "quantity": 1,
            "specs": specs,
            "images": [],
        }

        return {
            "socket_supported": socket_supported,
            "external_owned_part": external_owned_part,
            "compatible_companions": {
                "motherboards": motherboards[:4],
                "rams": rams[:4],
                "coolers": coolers[:3],
            },
        }

    # Other desktop PC components (GPU, RAM, Mainboard, SSD, PSU, Case, Cooler)
    specs = {}
    companions = {"cpus": [], "motherboards": [], "rams": [], "coolers": [], "psus": [], "cases": []}
    socket_supported = False

    if category_slug == "gpu":
        tdp = _infer_gpu_tdp_watt(recognition, combined_text)
        specs = {
            "tdp_watt": tdp,
            "length_mm": 260,
        }
        rec_psu = int((tdp + 165) * 1.25)
        psus = [
            p for p in in_stock
            if p.get("category_slug") == "psu" and ((p.get("specs") or {}).get("psu_wattage") or 0) >= rec_psu
        ]
        psus.sort(key=lambda p: p.get("best_price", 0))
        cases = [
            p for p in in_stock
            if p.get("category_slug") == "case" and ((p.get("specs") or {}).get("max_gpu_length_mm") or 0) >= 260
        ]
        cases.sort(key=lambda p: p.get("best_price", 0))
        companions["psus"] = psus[:3]
        companions["cases"] = cases[:3]
    elif category_slug == "ram":
        mem = _infer_memory_types(recognition, combined_text)
        _, cap_gb, bus_mhz = _extract_ram_specs(combined_text)
        specs = {"memory_type": mem[0] if mem else "DDR4"}
        if cap_gb:
            specs["capacity_gb"] = cap_gb
        if bus_mhz:
            specs["bus_speed_mhz"] = bus_mhz
        ram_mem = _standard_set(specs["memory_type"])
        mbs = [
            p for p in in_stock
            if p.get("category_slug") == "motherboard"
            and bool(ram_mem & _standard_set((p.get("specs") or {}).get("memory_type")))
        ]
        mbs.sort(key=lambda p: p.get("best_price", 0))
        companions["motherboards"] = mbs[:4]
    elif category_slug == "motherboard":
        socket = _normalize_socket(recognition.get("socket", "")) or _infer_socket_from_text(combined_text)
        mem = _infer_memory_types(recognition, combined_text, socket)
        form_factor = "mATX" if re.search(r"\b(?:MATX|MICRO[\s-]?ATX|[BHZAX]\d{3}M)\b", upper) else ("ITX" if "ITX" in upper else "ATX")
        specs = {
            "memory_type": mem[0] if len(mem) == 1 else (mem or ["DDR4"]),
            "form_factor": form_factor,
        }
        if socket:
            specs["socket"] = socket
            cpus = [
                p for p in in_stock
                if p.get("category_slug") == "cpu"
                and _normalize_socket((p.get("specs") or {}).get("socket", "")) == socket
            ]
            cpus.sort(key=lambda p: p.get("best_price", 0))
            socket_supported = len(cpus) > 0
            companions["cpus"] = cpus[:4]
        rams = [
            p for p in in_stock
            if p.get("category_slug") == "ram"
            and _nonempty_subset(_standard_set((p.get("specs") or {}).get("memory_type")), _standard_set(specs["memory_type"]))
        ]
        rams.sort(key=lambda p: p.get("best_price", 0))
        companions["rams"] = rams[:4]
    elif category_slug == "ssd":
        cap_gb, iface = _extract_ssd_specs(combined_text)
        specs = {"interface": "SATA" if iface == "sata" else "M.2 NVMe"}
        if cap_gb:
            specs["capacity_gb"] = cap_gb
    elif category_slug == "psu":
        watt_match = re.search(r"\b([4-9]\d{2}|1[0-6]\d{2})\s*W\b", upper)
        specs = {"psu_wattage": int(watt_match.group(1)) if watt_match else 650}
    elif category_slug == "case":
        specs = {
            "supported_form_factors": ["ATX", "mATX", "ITX"],
            "max_gpu_length_mm": 340,
            "max_cooler_height_mm": 165,
        }
    elif category_slug == "cooler":
        socket = _normalize_socket(recognition.get("socket", "")) or _infer_socket_from_text(combined_text)
        specs = {
            "supported_sockets": [socket] if socket else ["LGA1700", "LGA1851", "LGA1200", "LGA1151", "AM4", "AM5"],
            "height_mm": 155,
        }

    external_owned_part = {
        "_id": f"ext-{category_slug}-{digest[:10]}",
        "product_id": f"ext-{category_slug}-{digest[:10]}",
        "external": True,
        "owned": True,
        "category_slug": category_slug,
        "brand": brand_label,
        "name": model_label,
        "sku": f"EXT-{category_slug.upper()}-{digest[:6].upper()}",
        "best_price": 0,
        "stock_quantity": 1,
        "quantity": 1,
        "specs": specs,
        "images": [],
    }
    return {
        "socket_supported": socket_supported,
        "external_owned_part": external_owned_part,
        "compatible_companions": companions,
    }


class VisionRecognitionService:
    def __init__(self):
        if not config.GEMINI_API_KEY:
            raise ValueError("Chưa cấu hình GEMINI_API_KEY trong file .env")
        self.client = genai.Client(
            api_key=config.GEMINI_API_KEY,
            http_options=types.HttpOptions(
                timeout=20000,
                retry_options=types.HttpRetryOptions(
                    attempts=1,
                ),
            ),
        )

    def _call_gemini_vision(self, webp_bytes: bytes) -> tuple[VisionComponentResult, dict]:
        schema = VisionComponentResult.model_json_schema()
        prompt = (
            "Nhận diện chính xác linh kiện PC trong ảnh bằng cách ĐỌC KỸ TỪNG CHỮ VÀ SỐ in trên vỏ hộp, tem nhãn, tản nhiệt, PCB hoặc mặt linh kiện. "
            "TUYỆT ĐỐI KHÔNG đoán bừa mã đời cũ (như RTX 3060 hay DDR4) nếu không nhìn thấy chữ/số đó trong ảnh. "
            "Nếu ảnh QUÁ MỜ, nhòe, mất nét, quá tối, bị che khuất hoặc không đủ rõ để nhận diện linh kiện/mã sản phẩm: đặt is_blurry=true, giảm confidence xuống dưới 0.50 và giải thích ngắn gọn trong summary; "
            "nếu ảnh không chứa linh kiện PC đặt is_pc_component=false. "
            "Trả về JSON đúng schema: is_desktop_pc=false nếu là linh kiện laptop/mobile (Ryzen Mobile, SO-DIMM), true nếu là linh kiện PC để bàn; "
            "category_slug thuộc [cpu, motherboard, ram, gpu, ssd, psu, case, cooler] hoặc rỗng; brand là hãng (VD: ASUS, MSI, Gigabyte, Kingston, Corsair, Intel, AMD, Samsung); "
            "model_name ghi chính xác mã số đọc được (VD: 'ASUS Dual GeForce RTX 5070 12GB', 'Kingston Fury Beast 16GB (2x8GB) DDR4 3200MHz', 'Corsair Vengeance 32GB DDR5 6000MHz', 'Samsung 980 PRO 1TB NVMe', 'MSI MAG A750BN 750W'); "
            "nếu là CPU/Mainboard điền socket (LGA1700, LGA1851, LGA1200, LGA1151, LGA1150, LGA1155, LGA1156, AM4, AM5); "
            "nếu là RAM/CPU/Mainboard điền memory_type ([\"DDR3\"], [\"DDR4\"], [\"DDR5\"]); "
            "điền tdp_watt (W cho CPU/GPU) và has_igpu (cho CPU) nếu biết; "
            "keywords gồm tối đa 6 từ khóa cụ thể (mã chip GPU/CPU, dung lượng GB/TB, DDR3/DDR4/DDR5, bus MHz, công suất W); summary tiếng Việt ngắn gọn 1 câu."
        )
        image_part = types.Part.from_bytes(data=webp_bytes, mime_type="image/webp")
        last_error = None

        for model in get_model_chain("search"):
            # Use HIGH media_resolution with thinking_budget=0 so small printed text (e.g. RTX 5070, DDR5 6000MHz) is read accurately.
            config_variants = [
                dict(
                    temperature=0.05,
                    max_output_tokens=320,
                    response_mime_type="application/json",
                    response_json_schema=schema,
                    media_resolution=types.MediaResolution.MEDIA_RESOLUTION_HIGH,
                    thinking_config=types.ThinkingConfig(thinking_budget=0),
                ),
                dict(
                    temperature=0.05,
                    max_output_tokens=320,
                    response_mime_type="application/json",
                    response_json_schema=schema,
                ),
            ]
            for cfg_kwargs in config_variants:
                try:
                    response = self.client.models.generate_content(
                        model=model,
                        contents=[image_part, prompt],
                        config=types.GenerateContentConfig(**cfg_kwargs),
                    )
                    parsed = VisionComponentResult.model_validate_json(response.text or "")
                    if parsed.category_slug not in ALLOWED_CATEGORIES:
                        parsed.category_slug = ""
                    if parsed.socket:
                        parsed.socket = _normalize_socket(parsed.socket)
                    mark_model_healthy(model)
                    usage = getattr(response, "usage_metadata", None)
                    usage_info = {
                        "prompt_tokens": int(getattr(usage, "prompt_token_count", 0) or 0),
                        "output_tokens": int(getattr(usage, "candidates_token_count", 0) or 0),
                        "total_tokens": int(getattr(usage, "total_token_count", 0) or 0),
                        "model": model,
                    }
                    return parsed, usage_info
                except genai_errors.ClientError as exc:
                    last_error = exc
                    # If 400 was caused by unsupported thinking_config/media_resolution on this model, try simpler config.
                    if exc.code == 400 and cfg_kwargs is config_variants[0]:
                        continue
                    mark_model_unavailable(model, exc)
                    logging.getLogger(__name__).warning(
                        "Vision model request failed: model=%s code=%s", model, getattr(exc, "code", None)
                    )
                    break
                except (ValidationError, ValueError, TypeError) as exc:
                    last_error = exc
                    break
                except Exception as exc:
                    last_error = exc
                    mark_model_unavailable(model, exc)
                    logging.getLogger(__name__).warning(
                        "Vision model request failed: model=%s type=%s", model, type(exc).__name__
                    )
                    break

        if isinstance(last_error, genai_errors.APIError):
            raise last_error
        raise HTTPException(502, "AI chưa nhận diện được ảnh linh kiện. Vui lòng thử ảnh rõ nét hơn.")

    async def recognize_and_match(self, raw_bytes: bytes) -> dict:
        webp_bytes, digest, dimensions = await asyncio.to_thread(prepare_vision_image, raw_bytes)
        cache_key = f"v5:{digest}"
        cached_entry = _VISION_CACHE.get(cache_key)
        if cached_entry is not None:
            _VISION_CACHE.move_to_end(cache_key)
            recognition_dict = cached_entry["recognition"]
            usage_info = {"prompt_tokens": 0, "output_tokens": 0, "total_tokens": 0, "model": cached_entry.get("model", "cache")}
            cached = True
        else:
            inflight = _VISION_INFLIGHT.get(cache_key)
            if inflight is not None:
                recognition_dict, model_name = await asyncio.shield(inflight)
                usage_info = {"prompt_tokens": 0, "output_tokens": 0, "total_tokens": 0, "model": model_name}
                cached = True
            else:
                loop = asyncio.get_running_loop()
                fut = loop.create_future()
                fut.add_done_callback(lambda f: f.exception() if not f.cancelled() else None)
                _VISION_INFLIGHT[cache_key] = fut
                try:
                    try:
                        parsed, usage_info = await asyncio.wait_for(
                            asyncio.to_thread(self._call_gemini_vision, webp_bytes),
                            timeout=VISION_TIMEOUT_SECONDS,
                        )
                    except TimeoutError:
                        raise HTTPException(504, "Nhận diện ảnh quá thời gian chờ. Vui lòng thử lại.") from None
                    recognition_dict = parsed.model_dump()
                    model_name = usage_info.get("model", "")
                    _VISION_CACHE[cache_key] = {"recognition": recognition_dict, "model": model_name}
                    if len(_VISION_CACHE) > VISION_CACHE_MAX_ITEMS:
                        _VISION_CACHE.popitem(last=False)
                    if not fut.done():
                        fut.set_result((recognition_dict, model_name))
                    cached = False
                except BaseException as exc:
                    if not fut.done():
                        fut.set_exception(exc)
                    raise
                finally:
                    if _VISION_INFLIGHT.get(cache_key) is fut:
                        _VISION_INFLIGHT.pop(cache_key, None)

        catalog_page = await db.run(store.products, None, None, False, None, None, None, None, 1, 2000, False)
        catalog_products = catalog_page.get("data", []) if isinstance(catalog_page, dict) else []
        matches = match_catalog_products(recognition_dict, catalog_products, limit=6)
        exact_in_catalog = any(m.get("match_score", 0) >= 82 for m in matches)
        unrecognized, unrecognized_reason = assess_recognition_quality(recognition_dict, matches, exact_in_catalog)
        if unrecognized:
            matches = []
            exact_in_catalog = False
            companion_info = {
                "socket_supported": False,
                "external_owned_part": None,
                "compatible_companions": {"motherboards": [], "rams": [], "coolers": []},
            }
        else:
            companion_info = find_compatible_companions(recognition_dict, catalog_products, digest)

        return {
            "recognition": recognition_dict,
            "unrecognized": unrecognized,
            "unrecognized_reason": unrecognized_reason,
            "matches": matches,
            "exact_in_catalog": exact_in_catalog,
            "socket_supported": companion_info["socket_supported"],
            "external_owned_part": companion_info["external_owned_part"],
            "compatible_companions": companion_info["compatible_companions"],
            "meta": {
                "cached": cached,
                "model_used": usage_info.get("model", ""),
                "image_hash": digest[:12],
                "image_bytes": len(webp_bytes),
                "image_dimensions": f"{dimensions[0]}x{dimensions[1]}",
                "tokens_used": usage_info.get("total_tokens", 0),
                "prompt_tokens": usage_info.get("prompt_tokens", 0),
                "output_tokens": usage_info.get("output_tokens", 0),
            },
        }
