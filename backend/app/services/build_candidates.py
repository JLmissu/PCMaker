"""Offer a bounded set of catalog builds whose prices and rules are checked."""
import re
import unicodedata
from app.services.compatibility import HardwareCompatibilityChecker, cpu_has_igpu

BUDGET_BOARD_CHIPSETS = ("H610", "A520", "A620")


def _is_budget_board(board):
    if not board:
        return False
    text = f"{board.get('sku', '')} {board.get('name', '')}".upper()
    return any(chipset in text for chipset in BUDGET_BOARD_CHIPSETS)


def _norm_text(text):
    if not text:
        return ""
    decomposed = unicodedata.normalize("NFD", str(text)).replace("đ", "d").replace("Đ", "D")
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn").lower()


def _has_kw(text, keywords):
    return any(re.search(r"(?<![a-z0-9])" + re.escape(kw) + r"(?![a-z0-9])", text) for kw in keywords)


def _extract_single_preferences(prompt):
    """Extract soft user preferences and explicit negations from a single prompt string."""
    raw_lower = str(prompt or "").lower()
    text = _norm_text(prompt)
    prefs = {
        "cpu_brand": None,
        "gpu_brand": None,
        "min_ram_gb": None,
        "min_ssd_gb": None,
        "case_color": None,
        "prefer_aio": False,
        "need_wifi": False,
    }
    negated = set()
    if not text:
        return prefs, negated

    text_no_intel_gpu = re.sub(r"\b(?:(?:gpu|vga|card)\s+intel(?:\s+arc)?|intel\s+arc)\b", " ", text)
    has_intel_cpu = bool(re.search(r"\b(?:cpu\s+intel|chip\s+intel|intel\s+core|core\s+i[3579]|core\s+ultra|intel)\b", text_no_intel_gpu))
    has_amd_cpu = bool(re.search(r"\b(?:cpu\s+amd|chip\s+amd|ryzen)\b", text))
    if not has_amd_cpu and re.search(r"\bamd\b", text) and not re.search(r"\b(?:gpu|vga|card)\s+amd\b|\bamd\s+(?:rx|radeon)\b", text):
        has_amd_cpu = True
    if has_amd_cpu and not has_intel_cpu:
        prefs["cpu_brand"] = "amd"
    elif has_intel_cpu and not has_amd_cpu:
        prefs["cpu_brand"] = "intel"

    has_nvidia = bool(re.search(r"\b(?:nvidia|geforce|rtx|gtx)\b", text))
    has_amd_gpu = bool(re.search(r"\b(?:radeon|(?:gpu|vga|card)\s+amd|amd\s+(?:rx|radeon)|rx\s*\d{3,4})\b", text))
    if has_nvidia and not has_amd_gpu:
        prefs["gpu_brand"] = "nvidia"
    elif has_amd_gpu and not has_nvidia:
        prefs["gpu_brand"] = "amd"

    ram_matches = [
        int(m.group(1) or m.group(2))
        for m in re.finditer(r"(?:\bram(?:\s+(?:len|tam|khoang|toi\s+thieu|it\s+nhat))?\s*(\d{1,3})\s*gb(?!\s*[-–])|\b(?<!\d[-–])(\d{1,3})\s*gb\s*ram\b)", text)
        if 8 <= int(m.group(1) or m.group(2)) <= 256
    ]
    if ram_matches:
        prefs["min_ram_gb"] = max(ram_matches)

    ssd_matches = []
    for m in re.finditer(r"(?:\bssd[^\n0-9]{0,14}(\d+(?:\.\d+)?)\s*(tb|gb)\b|\b(\d+(?:\.\d+)?)\s*(tb|gb)\s*ssd\b)", text):
        val = float(m.group(1) or m.group(3))
        unit = (m.group(2) or m.group(4)).lower()
        gb = int(round(val * (1000 if unit == "tb" else 1)))
        if 120 <= gb <= 16000:
            ssd_matches.append(gb)
    if ssd_matches:
        prefs["min_ssd_gb"] = max(ssd_matches)

    neg_white = bool(re.search(r"\bkhong\s+(?:can\s+|lay\s+|chon\s+|thich\s+|muon\s+|dung\s+)?(?:case\s+|vo\s+)?(?:mau\s+)?(?:trang|white)\b", text))
    neg_black = bool(re.search(r"\bkhong\s+(?:can\s+|lay\s+|chon\s+|thich\s+|muon\s+|dung\s+)?(?:case\s+|vo\s+)?(?:mau\s+)?(?:den|black)\b", text))
    # Use Vietnamese diacritics ("trắng" vs "trang bị", "đen" vs "đến") when available, and require concrete case/color cues when unaccented.
    want_white = (
        not neg_white
        and (
            bool(re.search(r"\b(?:case|vỏ(?:\s+máy)?|máy|build|tông|tone|màu|full)\b[^\n.,;]{0,18}\b(?:trắng|white)\b|\b(?:trắng|white)\s+(?:case|vỏ)\b", raw_lower))
            or bool(re.search(r"\b(?:case|vo(?:\s+may)?|thung(?:\s+may)?|tone(?:\s+mau)?)\b[^\n.,;]{0,14}\b(?:mau\s+)?(?:trang|white)\b|\bmau\s+(?:trang|white)\b|\b(?:trang|white)\s+(?:case|vo)\b", text))
        )
    )
    want_black = (
        not neg_black
        and (
            bool(re.search(r"\b(?:case|vỏ(?:\s+máy)?|máy|build|tông|tone|màu|full)\b[^\n.,;]{0,18}\b(?:đen|black)\b|\b(?:đen|black)\s+(?:case|vỏ)\b", raw_lower))
            or bool(re.search(r"\b(?:case|vo(?:\s+may)?|thung(?:\s+may)?|tone(?:\s+mau)?)\b[^\n.,;]{0,14}\b(?:mau\s+)?(?:den|black)\b|\bmau\s+(?:den|black)\b|\b(?:den|black)\s+(?:case|vo)\b", text))
        )
    )
    if want_white and not want_black:
        prefs["case_color"] = "white"
    elif want_black and not want_white:
        prefs["case_color"] = "black"
    elif neg_white or neg_black:
        negated.add("case_color")

    neg_aio = bool(re.search(r"\bkhong\s+(?:can\s+|lay\s+|dung\s+)?(?:tan\s+nuoc|aio|liquid)\b", text))
    neg_wifi = bool(re.search(r"\bkhong\s+(?:can\s+|lay\s+|dung\s+)?(?:wifi|wi-fi|mang\s+khong\s+day)\b", text))
    if neg_aio:
        negated.add("prefer_aio")
    else:
        prefs["prefer_aio"] = bool(re.search(r"\b(?:tan\s+nuoc|aio|liquid)\b", text))
    if neg_wifi:
        negated.add("need_wifi")
    else:
        prefs["need_wifi"] = bool(re.search(r"\b(?:wifi|wi-fi|bluetooth|mang\s+khong\s+day)\b", text))
    return prefs, negated


def extract_preferences(prompt, prior_prompts=None):
    """Extract soft user preferences (brands, RAM/SSD capacity, case color, AIO) from prompt and optional conversation history."""
    if not prior_prompts:
        prefs, _ = _extract_single_preferences(prompt)
        return prefs
    merged = {
        "cpu_brand": None,
        "gpu_brand": None,
        "min_ram_gb": None,
        "min_ssd_gb": None,
        "case_color": None,
        "prefer_aio": False,
        "need_wifi": False,
    }
    for turn_prompt in [*prior_prompts, prompt]:
        cur, negated = _extract_single_preferences(turn_prompt)
        for key in negated:
            merged[key] = False if isinstance(merged[key], bool) else None
        for key, value in cur.items():
            if value:
                merged[key] = value
    return merged


def _matches_preference(slug, product, prefs):
    if product is None or not prefs:
        return False
    text = _norm_text(f"{product.get('brand', '')} {product.get('sku', '')} {product.get('name', '')}")
    specs = product.get("specs") or {}
    if slug == "cpu" and prefs.get("cpu_brand"):
        return prefs["cpu_brand"] in text
    if slug == "motherboard" and prefs.get("need_wifi"):
        return bool(specs.get("has_wifi")) or bool(re.search(r"\bwifi(?:\d+e?)?\b|\bwi-fi\b|\bwf\d?\b|\bax\b|\b/ac\b|\bac\b", text))
    if slug == "gpu" and prefs.get("gpu_brand"):
        if prefs["gpu_brand"] == "nvidia":
            return any(k in text for k in ("nvidia", "geforce", "rtx", "gtx"))
        if prefs["gpu_brand"] == "amd":
            return any(k in text for k in ("radeon", "rx ", "rx6", "rx7", "rx9", "axrx"))
    if slug == "ram" and prefs.get("min_ram_gb"):
        return (specs.get("capacity_gb") or 0) >= prefs["min_ram_gb"]
    if slug == "ssd" and prefs.get("min_ssd_gb"):
        return (specs.get("capacity_gb") or 0) >= int(prefs["min_ssd_gb"] * 0.95)
    if slug == "case" and prefs.get("case_color"):
        spec_color = _norm_text(specs.get("color") or "")
        if prefs["case_color"] == "white":
            return spec_color in {"white", "trang"} or bool(re.search(r"\b(?:white|trang)\b|whmt\b|wh\b|-w\b|-ww\b", text))
        if prefs["case_color"] == "black":
            return spec_color in {"black", "den"} or bool(re.search(r"\b(?:black|den)\b|-bk\b|bkag", text))
    if slug == "cooler" and prefs.get("prefer_aio"):
        return any(k in text for k in ("aio", "nuoc", "liquid"))
    return False


def _prefer_pool(slug, items, prefs):
    """Return subset matching user preference when available, otherwise original items."""
    if not items or not prefs:
        return items
    real = [p for p in items if p is not None]
    nones = [p for p in items if p is None]
    matched = [p for p in real if _matches_preference(slug, p, prefs)]
    return (matched + nones) if matched else items


def _classify_explicit_workload(prompt):
    raw = str(prompt or "")
    text = _norm_text(raw)
    if not text:
        return None
    gaming_keywords = (
        "choi game",
        "gaming",
        "stream game",
        "lap trinh game",
        "card roi",
        "gpu roi",
        "vga roi",
        "aaa",
    )
    graphics_keywords = (
        "thiet ke do hoa",
        "do hoa",
        "dung video",
        "edit video",
        "chinh sua video",
        "lam video",
        "dung phim",
        "kien truc",
        "render",
        "3d",
        "3d max",
        "3ds max",
        "autocad",
        "revit",
        "solidworks",
        "premiere",
        "after effects",
        "davinci",
        "photoshop",
        "illustrator",
        "blender",
        "khoa hoc du lieu",
        "data science",
        "tri tue nhan tao",
        "machine learning",
        "deep learning",
        "hoc may",
        "stable diffusion",
        "ai/ml",
        "lam ai",
        "hoc ai",
        "chay ai",
    )
    it_code_keywords = (
        "mang it",
        "cong nghe thong tin",
        "lap trinh phan mem",
        "lap trinh web",
        "hoc lap trinh",
        "lap trinh",
        "docker",
        "may ao",
        "ide",
    )
    office_keywords = (
        "van phong",
        "hoc tap",
        "kinh te",
        "ngoai ngu",
        "su pham",
        "dai cuong",
        "office",
        "study",
        "ke toan",
        "word",
        "excel",
        "luot web",
        "khong can card",
        "khong card roi",
        "card tich hop",
        "igpu",
    )
    no_dgpu_phrases = (
        "khong can card",
        "khong card roi",
        "khong can gpu",
        "khong gpu roi",
        "khong dung gpu roi",
        "khong dung card roi",
    )
    no_gaming_phrases = (
        "khong choi game",
        "khong can choi game",
    )
    explicit_no_dgpu = _has_kw(text, no_dgpu_phrases)
    explicit_no_gaming = _has_kw(text, no_gaming_phrases)
    has_ai_acronym = bool(re.search(r"\bAI\b", raw))
    if not explicit_no_dgpu:
        if _has_kw(text, graphics_keywords) or (has_ai_acronym and _has_kw(text, ("deep learning", "machine learning", "model", "train", "training", "gpu", "du lieu", "nghien cuu", "chuyen sau"))):
            return "graphics_work"
        if not explicit_no_gaming and _has_kw(text, gaming_keywords):
            return "gaming"
    if _has_kw(text, it_code_keywords):
        return "study_it_code"
    if _has_kw(text, office_keywords) or explicit_no_dgpu or explicit_no_gaming:
        return "office_general"
    return None


def classify_workload(prompt, prior_prompts=None):
    """Classify the build workload into 'office_general', 'study_it_code', 'graphics_work', or 'gaming'."""
    direct = _classify_explicit_workload(prompt)
    if direct is not None:
        return direct
    if prior_prompts:
        for prev in reversed(prior_prompts):
            found = _classify_explicit_workload(prev)
            if found is not None:
                return found
    return "gaming"


def is_office_or_study_workload(prompt):
    """Return True when the user prompt describes office or coding/general study usage that does not require a discrete GPU."""
    return classify_workload(prompt) in {"office_general", "study_it_code"}


def _standards(value):
    if value is None:
        return set()
    values = value if isinstance(value, list) else [value]
    return {str(v).strip().upper() for v in values if isinstance(v, str) and str(v).strip()}


def _quick_link_compatible(product, current_parts):
    """Fast pre-check of hardware linkage (Socket, DDR standard, form factor) before full validation."""
    if product is None:
        return True
    slug = product.get("category_slug")
    specs = product.get("specs") or {}
    by_cat = {}
    for p in current_parts:
        by_cat.setdefault(p.get("category_slug"), []).append(p)

    cpu = next(iter(by_cat.get("cpu", [])), None)
    board = next(iter(by_cat.get("motherboard", [])), None)
    case = next(iter(by_cat.get("case", [])), None)

    if slug == "motherboard" and cpu:
        cpu_sock = _standards((cpu.get("specs") or {}).get("socket"))
        brd_sock = _standards(specs.get("socket"))
        if cpu_sock and brd_sock and cpu_sock != brd_sock:
            return False
        cpu_mem = _standards((cpu.get("specs") or {}).get("memory_type"))
        brd_mem = _standards(specs.get("memory_type"))
        if cpu_mem and brd_mem and not (cpu_mem & brd_mem):
            return False

    elif slug == "ram":
        ram_mem = _standards(specs.get("memory_type"))
        if board:
            brd_mem = _standards((board.get("specs") or {}).get("memory_type"))
            if ram_mem and brd_mem and not ram_mem.issubset(brd_mem):
                return False
        if cpu:
            cpu_mem = _standards((cpu.get("specs") or {}).get("memory_type"))
            if ram_mem and cpu_mem and not ram_mem.issubset(cpu_mem):
                return False

    elif slug == "psu":
        watt = specs.get("psu_wattage")
        if isinstance(watt, (int, float)):
            tdp = 0
            rec_gpu = 0
            for part in current_parts:
                if part.get("category_slug") in {"cpu", "gpu"}:
                    pw = (part.get("specs") or {}).get("tdp_watt")
                    if isinstance(pw, (int, float)):
                        tdp += pw * part.get("quantity", 1)
                if part.get("category_slug") == "gpu":
                    rg = (part.get("specs") or {}).get("recommended_psu_watt")
                    if isinstance(rg, (int, float)):
                        rec_gpu = max(rec_gpu, rg)
            needed = max(int((tdp + 100) * 1.25), int(rec_gpu))
            if watt < needed:
                return False

    elif slug == "case":
        if board:
            brd_ff = _standards((board.get("specs") or {}).get("form_factor"))
            case_ff = _standards(specs.get("supported_form_factors"))
            if brd_ff and case_ff and not brd_ff.issubset(case_ff):
                return False
        gpu = next(iter(by_cat.get("gpu", [])), None)
        if gpu:
            glen = (gpu.get("specs") or {}).get("length_mm")
            mlen = specs.get("max_gpu_length_mm")
            if isinstance(glen, (int, float)) and isinstance(mlen, (int, float)) and glen > mlen:
                return False

    elif slug == "cooler":
        if cpu:
            cpu_sock = _standards((cpu.get("specs") or {}).get("socket"))
            clr_sock = _standards(specs.get("supported_sockets") or specs.get("socket"))
            if cpu_sock and clr_sock and not cpu_sock.issubset(clr_sock):
                return False
        if case:
            h = specs.get("height_mm")
            lim = (case.get("specs") or {}).get("max_cooler_height_mm")
            if isinstance(h, (int, float)) and isinstance(lim, (int, float)) and h > lim:
                return False

    return True


def external_cpu_lacks_store_board(owned, inventory):
    """Return True when owned parts include an external CPU whose socket has no matching motherboard in inventory."""
    ext_cpu = next((p for p in owned if p.get("category_slug") == "cpu" and p.get("external")), None)
    if not ext_cpu:
        return False
    cpu_sock = _standards((ext_cpu.get("specs") or {}).get("socket"))
    if not cpu_sock:
        return False
    return not any(
        p.get("category_slug") == "motherboard"
        and _standards((p.get("specs") or {}).get("socket")) == cpu_sock
        for p in inventory
    )


# Target budget proportions per category (sum = 1.00).
# Owned or skipped components keep their % slice reserved and NEVER transfer it into GPU or other parts.
DISCRETE_GPU_BUDGET_SHARE = {
    "gpu": 0.30,
    "cpu": 0.22,
    "motherboard": 0.14,
    "ram": 0.10,
    "ssd": 0.09,
    "psu": 0.06,
    "case": 0.06,
    "cooler": 0.03,
}

GRAPHICS_BUDGET_SHARE = {
    "gpu": 0.28,
    "cpu": 0.26,
    "motherboard": 0.13,
    "ram": 0.12,
    "ssd": 0.09,
    "psu": 0.05,
    "case": 0.04,
    "cooler": 0.03,
}

IGPU_BUDGET_SHARE = {
    "cpu": 0.34,
    "motherboard": 0.19,
    "ram": 0.14,
    "ssd": 0.13,
    "psu": 0.08,
    "case": 0.08,
    "cooler": 0.04,
}

DISCRETE_GPU_MAX_SHARE = {
    "gpu": 0.36,
    "cpu": 0.30,
    "motherboard": 0.20,
    "ram": 0.24,
    "ssd": 0.16,
    "psu": 0.12,
    "case": 0.12,
    "cooler": 0.08,
}

IGPU_MAX_SHARE = {
    "cpu": 0.42,
    "motherboard": 0.25,
    "ram": 0.22,
    "ssd": 0.20,
    "psu": 0.14,
    "case": 0.14,
    "cooler": 0.10,
}


def _dedupe_products(items):
    out = []
    seen = set()
    for item in items:
        key = item["_id"] if item is not None else None
        if key not in seen:
            seen.add(key)
            out.append(item)
    return out


def _pick_capacity_value(items, target_price, limit=2, cap_price=None):
    """For RAM/SSD: prune strictly dominated items (less or equal capacity at higher price), then pick best value."""
    real = [p for p in items if p is not None]
    nones = [p for p in items if p is None]
    if len(real) <= limit:
        return items
    # Keep only Pareto-optimal items: no other item has >= capacity_gb (within 5%) at a strictly lower price.
    pareto = []
    for p in real:
        cap_p = (p.get("specs") or {}).get("capacity_gb") or 0
        price_p = p["best_price"]
        dominated = any(
            q is not p
            and (((q.get("specs") or {}).get("capacity_gb") or 0) >= cap_p * 0.95)
            and q["best_price"] < price_p
            for q in real
        )
        if not dominated:
            pareto.append(p)
    pool = pareto if pareto else real
    # Sort by highest capacity within cap_price (or near target_price), keeping cheapest option for tight budgets.
    upper_bound = cap_price if cap_price is not None else target_price * 1.15
    affordable = [p for p in pool if p["best_price"] <= upper_bound]
    best_cap = sorted(
        affordable if affordable else pool,
        key=lambda p: (-((p.get("specs") or {}).get("capacity_gb") or 0), p["best_price"]),
    )
    picks = best_cap[: max(1, limit - 1)]
    cheapest = min(pool, key=lambda p: p["best_price"])
    if cheapest not in picks:
        picks.append(cheapest)
    return _dedupe_products(picks[:limit]) + nones


def _pick_near_target(items, target_price, limit=3):
    """Pick representative items closest to target_price, favoring higher performance_score when available."""
    real = [p for p in items if p is not None]
    nones = [p for p in items if p is None]
    if len(real) <= limit:
        return items
    by_target = sorted(
        real,
        key=lambda p: (
            abs(p["best_price"] - target_price) - (((p.get("specs") or {}).get("performance_score") or 0) * 25000),
            p["best_price"],
        ),
    )
    picks = by_target[: max(1, limit - 1)]
    cheapest = min(real, key=lambda p: p["best_price"])
    if cheapest not in picks:
        picks.append(cheapest)
    return _dedupe_products(picks[:limit]) + nones


def _build_floor_search(inventory, owned, categories, use_igpu_plan, require_dgpu):
    owned_categories = {p["category_slug"] for p in owned}
    owned_cpu = next((p for p in owned if p.get("category_slug") == "cpu"), None)
    skip_unavailable_board = (
        "motherboard" not in owned_categories
        and external_cpu_lacks_store_board(owned, inventory)
    )
    effective_categories = [
        ({**cat, "required_in_build": False} if (skip_unavailable_board and cat["slug"] == "motherboard") else cat)
        for cat in categories
    ]
    pools = []
    slugs = []
    for cat in effective_categories:
        slug = cat["slug"]
        slugs.append(slug)
        items = sorted(
            ({**p, "quantity": 1} for p in inventory if p["category_slug"] == slug),
            key=lambda p: p["best_price"],
        )
        if slug in owned_categories:
            pool = [None]
        elif slug == "motherboard" and skip_unavailable_board:
            pool = [None]
        elif slug == "gpu":
            if require_dgpu:
                if not items:
                    return None, None
                pool = items
            elif use_igpu_plan:
                pool = [None]
            else:
                pool = [None] + items
        elif slug == "cooler":
            if owned_cpu:
                compatible_coolers = [c for c in items if _quick_link_compatible(c, [owned_cpu])]
                pool = compatible_coolers if compatible_coolers else [None]
            else:
                pool = items if items else [None]
        elif cat.get("required_in_build"):
            if not items:
                return None, None
            pool = items
        else:
            pool = [None]
        pools.append(pool)

    if not pools:
        return None, None

    n = len(pools)
    suffix_min = [0] * (n + 1)
    for i in range(n - 1, -1, -1):
        p0 = pools[i][0]
        suffix_min[i] = suffix_min[i + 1] + (0 if p0 is None else p0["best_price"])

    best_total = None
    best_items = None
    best_incomplete_total = None
    best_incomplete_items = None
    nodes = 0
    max_nodes = 15000

    def dfs(idx, purchases, total):
        nonlocal best_total, best_items, best_incomplete_total, best_incomplete_items, nodes
        nodes += 1
        if nodes > max_nodes:
            return
        if best_total is not None and total + suffix_min[idx] >= best_total:
            return
        combined = owned + purchases
        if purchases:
            check = HardwareCompatibilityChecker.check_build(combined, [])
            if check["status"] == "incompatible":
                return
        if idx == n:
            full_check = HardwareCompatibilityChecker.check_build(combined, effective_categories)
            if full_check["status"] in {"compatible", "warning"}:
                best_total = total
                best_items = [{"product_id": p["_id"], "quantity": 1} for p in purchases]
            elif (
                not owned
                and best_total is None
                and full_check["status"] == "incomplete"
                and not any(i["code"] == "MISSING_REQUIRED_CATEGORY" for i in full_check["issues"])
                and (best_incomplete_total is None or total < best_incomplete_total)
            ):
                best_incomplete_total = total
                best_incomplete_items = [{"product_id": p["_id"], "quantity": 1} for p in purchases]
            return

        current_slug = slugs[idx]
        current_cpu = next((p for p in combined if p.get("category_slug") == "cpu"), None)
        gpu_required_by_cpu = (
            current_slug == "gpu"
            and current_slug not in owned_categories
            and effective_categories[idx].get("required_in_build")
            and not cpu_has_igpu(current_cpu)
        )
        for prod in pools[idx]:
            if nodes > max_nodes:
                break
            price = 0 if prod is None else prod["best_price"]
            if best_total is not None and total + price + suffix_min[idx + 1] >= best_total:
                if prod is not None:
                    break
                continue
            if prod is None and gpu_required_by_cpu:
                continue
            if not _quick_link_compatible(prod, combined):
                continue
            next_purchases = purchases + [prod] if prod is not None else purchases
            dfs(idx + 1, next_purchases, total + price)

    dfs(0, [], 0)
    if best_total is None:
        if best_incomplete_total is not None:
            return int(round(best_incomplete_total)), {"items": best_incomplete_items, "total_price": int(round(best_incomplete_total))}
        return None, None
    return int(round(best_total)), {"items": best_items, "total_price": int(round(best_total))}


def find_minimum_compatible_build(inventory, owned, categories, prompt="", require_dgpu=None, allow_igpu_fallback=False, prior_intents=None):
    """Find the lowest-cost compatible build (price, candidate_dict) from inventory honoring owned parts."""
    if not inventory:
        return None, None
    owned_categories = {p["category_slug"] for p in owned}
    owned_cpu = next((p for p in owned if p.get("category_slug") == "cpu"), None)
    workload = classify_workload(prompt, prior_prompts=prior_intents)
    prefer_igpu = workload in {"office_general", "study_it_code"}
    has_owned_gpu = "gpu" in owned_categories
    has_any_igpu_cpu = (
        cpu_has_igpu(owned_cpu)
        if owned_cpu is not None
        else any(cpu_has_igpu(p) for p in inventory if p.get("category_slug") == "cpu")
    )
    use_igpu_plan = prefer_igpu and has_any_igpu_cpu and not has_owned_gpu
    want_dgpu = (not use_igpu_plan and not has_owned_gpu) if require_dgpu is None else bool(require_dgpu and not has_owned_gpu)

    total, build = _build_floor_search(inventory, owned, categories, use_igpu_plan, want_dgpu)
    if total is None and want_dgpu and allow_igpu_fallback:
        total, build = _build_floor_search(inventory, owned, categories, False, False)
    return total, build


def minimum_required_budget(inventory, owned, categories, prompt="", require_dgpu=None, allow_igpu_fallback=False, prior_intents=None):
    """Return the lowest compatible purchase budget to complete required unowned categories from inventory."""
    total, _ = find_minimum_compatible_build(
        inventory,
        owned,
        categories,
        prompt,
        require_dgpu=require_dgpu,
        allow_igpu_fallback=allow_igpu_fallback,
        prior_intents=prior_intents,
    )
    return total


def build_candidates(inventory, owned, categories, budget, prompt="", preferred_ids=None, prior_intents=None):
    owned_categories = {p["category_slug"] for p in owned}
    owned_ids = {p.get("product_id") or p.get("_id") for p in owned if not p.get("external")}
    preferred_id_set = set(preferred_ids or ())
    owned_cpu = next((p for p in owned if p.get("category_slug") == "cpu"), None)
    skip_unavailable_board = (
        "motherboard" not in owned_categories
        and external_cpu_lacks_store_board(owned, inventory)
    )
    effective_categories = [
        ({**cat, "required_in_build": False} if (skip_unavailable_board and cat["slug"] == "motherboard") else cat)
        for cat in categories
    ]
    workload = classify_workload(prompt, prior_prompts=prior_intents)
    prefs = extract_preferences(prompt, prior_prompts=prior_intents)
    prefer_igpu = workload in {"office_general", "study_it_code"}
    has_owned_gpu = "gpu" in owned_categories
    if owned_cpu is not None:
        has_any_igpu_cpu = cpu_has_igpu(owned_cpu)
    else:
        has_any_igpu_cpu = any(
            cpu_has_igpu(p) for p in inventory if p.get("category_slug") == "cpu"
        )
    use_igpu_plan = prefer_igpu and has_any_igpu_cpu and not has_owned_gpu
    share_map = (
        IGPU_BUDGET_SHARE
        if use_igpu_plan
        else (GRAPHICS_BUDGET_SHARE if workload == "graphics_work" else DISCRETE_GPU_BUDGET_SHARE)
    )
    max_share_map = IGPU_MAX_SHARE if use_igpu_plan else DISCRETE_GPU_MAX_SHARE
    if not use_igpu_plan and budget is not None and budget >= 70000000:
        share_map = {**share_map, "gpu": 0.36}
        max_share_map = {**max_share_map, "gpu": 0.42}

    min_price_by_slug = {}
    for p in inventory:
        s = p["category_slug"]
        price = p["best_price"]
        if s not in min_price_by_slug or price < min_price_by_slug[s]:
            min_price_by_slug[s] = price

    def _owned_multi_satisfied(slug):
        if slug not in owned_categories:
            return False
        owned_cap = sum(
            ((p.get("specs") or {}).get("capacity_gb") or 0) * max(1, int(p.get("quantity") or 1))
            for p in owned
            if p.get("category_slug") == slug
        )
        if slug == "ram":
            needed = prefs.get("min_ram_gb")
            return needed is None or owned_cap >= needed
        if slug == "ssd":
            needed = prefs.get("min_ssd_gb")
            return needed is None or owned_cap >= int(needed * 0.95)
        return True

    # Any category already owned (0 VND) or skipped keeps its proportional % slice reserved (never dumped into GPU/others).
    preserved_slugs = {
        s for s in owned_categories
        if _owned_multi_satisfied(s) or s not in {"ram", "ssd"}
    }
    if skip_unavailable_board:
        preserved_slugs.add("motherboard")
    preserved_share = min(0.85, sum(share_map.get(s, 0.0) for s in preserved_slugs))
    purchase_budget_target = (
        int(round(budget * max(0.15, 1.0 - preserved_share)))
        if budget is not None
        else None
    )
    purchase_budget_cap = (
        min(budget, int(round(purchase_budget_target * 1.06)))
        if (budget is not None and preserved_slugs)
        else budget
    )

    def _apply_category_cap(slug, items_list):
        if budget is None or not items_list:
            return items_list
        max_share = max_share_map.get(slug)
        if not max_share:
            return items_list
        cap = budget * max_share
        within = [p for p in items_list if p is None or p["best_price"] <= cap]
        if any(p is not None for p in within):
            return within
        return items_list

    choices = []
    category_slugs = []
    for category in effective_categories:
        slug = category["slug"]
        category_slugs.append(slug)
        products = [{**p, "quantity": 1} for p in inventory if p["category_slug"] == slug]
        if slug in owned_categories and (not category.get("allow_multiple") or _owned_multi_satisfied(slug)):
            products = [None]
        elif slug in owned_categories and category.get("allow_multiple"):
            extra_products = [p for p in products if p["_id"] not in owned_ids]
            products = [None] + extra_products
        elif slug == "motherboard" and skip_unavailable_board:
            products = [None]
        elif slug == "gpu" and slug not in owned_categories:
            if use_igpu_plan:
                # Leave discrete GPU unselected so it remains an optional add-on in the UI.
                products = [None]
            else:
                products = products + [None]
        elif slug == "cooler" and slug not in owned_categories:
            # Always include a compatible CPU cooler when matching coolers exist in the catalog.
            if owned_cpu:
                compatible_coolers = [c for c in products if _quick_link_compatible(c, [owned_cpu])]
                products = compatible_coolers if compatible_coolers else [None]
            else:
                products = products if products else [None]
        elif not category.get("required_in_build"):
            products = [None] + products
        if not products:
            return []
        if slug == "cpu" and slug not in owned_categories:
            products = _apply_category_cap("cpu", products)
            if prefs.get("cpu_brand"):
                preferred_cpus = _prefer_pool("cpu", products, prefs)
                if len(preferred_cpus) < len(products):
                    products = _dedupe_products(preferred_cpus + products)
        choices.append(products)
    if not choices:
        return []

    def _search(active_budget):
        valid = []
        nodes = 0
        max_total_nodes = 5000
        top_choices = choices[0]
        per_branch_quota = max(180, max_total_nodes // max(1, len(top_choices)))
        branch_nodes = 0

        def visit(index, purchases, total):
            nonlocal nodes, branch_nodes
            nodes += 1
            branch_nodes += 1
            if nodes > max_total_nodes or branch_nodes > per_branch_quota or (active_budget is not None and total > active_budget):
                return
            combined = owned + purchases
            check = HardwareCompatibilityChecker.check_build(combined, [])
            if check["status"] == "incompatible":
                return
            if index == len(choices):
                check = HardwareCompatibilityChecker.check_build(combined, effective_categories)
                if check["status"] in {"compatible", "warning"}:
                    valid.append({
                        "items": [{"product_id": p["_id"], "quantity": 1} for p in purchases],
                        "total_price": total,
                    })
                return

            current_slug = category_slugs[index]
            current_cpu = next((p for p in combined if p.get("category_slug") == "cpu"), None)
            level_choices = choices[index]
            if len(choices) >= 6:
                compatible_items = [
                    p for p in level_choices
                    if (
                        not (p is None and current_slug == "gpu" and current_slug not in owned_categories and effective_categories[index].get("required_in_build") and not cpu_has_igpu(current_cpu))
                    ) and _quick_link_compatible(p, combined)
                ]
                if current_slug == "motherboard" and len(compatible_items) > 1:
                    compatible_items = _apply_category_cap("motherboard", compatible_items)
                    if prefs.get("need_wifi"):
                        compatible_items = _prefer_pool("motherboard", compatible_items, prefs)
                    if current_cpu and (
                        current_cpu.get("best_price", 0) >= 4500000
                        or ((current_cpu.get("specs") or {}).get("tdp_watt") or 0) >= 100
                        or ((current_cpu.get("specs") or {}).get("performance_score") or 0) >= 72
                    ):
                        non_budget_board = [b for b in compatible_items if b and not _is_budget_board(b)]
                        if non_budget_board:
                            compatible_items = non_budget_board + [b for b in compatible_items if b not in non_budget_board][:1]
                    if budget is not None and len(compatible_items) > 3:
                        level_choices = _pick_near_target(compatible_items, budget * share_map["motherboard"], limit=3)
                    elif len(compatible_items) > 3:
                        step = max(1, len(compatible_items) // 3)
                        level_choices = compatible_items[::step][:3]
                    else:
                        level_choices = compatible_items
                elif current_slug == "ram" and len(compatible_items) > 2:
                    pool = _prefer_pool("ram", _apply_category_cap("ram", compatible_items), prefs)
                    if budget is not None:
                        level_choices = _pick_capacity_value(
                            pool,
                            budget * share_map["ram"],
                            limit=3 if owned_cpu else 2,
                            cap_price=budget * max_share_map["ram"],
                        )
                    else:
                        level_choices = [pool[0], pool[len(pool) // 2]]
                elif current_slug == "gpu" and not use_igpu_plan and len(compatible_items) > 1:
                    real_gpus = [g for g in compatible_items if g is not None]
                    none_gpus = [g for g in compatible_items if g is None]
                    if active_budget is not None:
                        # Dynamically reserve only the minimum cost of remaining unowned categories after GPU.
                        min_rest = sum(
                            min_price_by_slug.get(s, 0)
                            for s, cat in zip(category_slugs[index + 1:], effective_categories[index + 1:])
                            if s not in owned_categories and (cat.get("required_in_build") or s == "cooler")
                        )
                        affordable_gpus = [g for g in real_gpus if total + g["best_price"] + min_rest <= active_budget]
                        if not affordable_gpus:
                            affordable_gpus = [g for g in real_gpus if total + g["best_price"] <= active_budget]
                    else:
                        affordable_gpus = real_gpus
                    preferred_gpus = _prefer_pool("gpu", affordable_gpus, prefs)
                    if preferred_gpus and budget is not None:
                        gpu_target = budget * share_map["gpu"]
                        gpu_cap = budget * max_share_map["gpu"]
                        within_gpu_cap = [g for g in preferred_gpus if g["best_price"] <= gpu_cap]
                        gpu_pool = within_gpu_cap if within_gpu_cap else preferred_gpus[:2]
                        picks = _pick_near_target(gpu_pool, gpu_target, limit=3)
                        level_choices = picks + none_gpus
                    elif preferred_gpus:
                        strongest_first = list(reversed(preferred_gpus))
                        picks = strongest_first[:3]
                        if preferred_gpus[0] not in picks:
                            picks.append(preferred_gpus[0])
                        level_choices = picks + none_gpus
                    else:
                        level_choices = real_gpus[:2] + none_gpus
                elif current_slug == "ssd" and len(compatible_items) > 2:
                    pool = _prefer_pool("ssd", _apply_category_cap("ssd", compatible_items), prefs)
                    if budget is not None:
                        level_choices = _pick_capacity_value(pool, budget * share_map["ssd"], limit=3 if owned_cpu else 2)
                    else:
                        level_choices = [pool[0], pool[min(3, len(pool) - 1)]]
                elif current_slug == "psu" and len(compatible_items) > 2:
                    pool = _apply_category_cap("psu", compatible_items)
                    if use_igpu_plan and (budget is None or budget >= 11000000):
                        upgrade_ready = [
                            p for p in pool
                            if p and ((p.get("specs") or {}).get("psu_wattage") or 0) >= 500
                        ]
                        pool = upgrade_ready if upgrade_ready else pool
                    if budget is not None:
                        level_choices = _pick_near_target(pool, budget * share_map["psu"], limit=2)
                    else:
                        level_choices = pool[:2]
                elif current_slug == "case" and len(compatible_items) > 2:
                    pool = _prefer_pool("case", _apply_category_cap("case", compatible_items), prefs)
                    if budget is not None:
                        level_choices = _pick_near_target(pool, budget * share_map["case"], limit=2)
                    else:
                        level_choices = pool[:2]
                elif current_slug == "cooler" and len(compatible_items) > 1:
                    real_coolers = [c for c in _apply_category_cap("cooler", compatible_items) if c is not None]
                    if real_coolers:
                        affordable_coolers = [c for c in real_coolers if active_budget is None or total + c["best_price"] <= active_budget]
                        pool = _prefer_pool("cooler", affordable_coolers if affordable_coolers else real_coolers, prefs)
                        if budget is not None:
                            level_choices = _pick_near_target(pool, budget * share_map["cooler"], limit=2)
                        else:
                            level_choices = pool[:2]
                    else:
                        level_choices = compatible_items
                else:
                    level_choices = compatible_items

            for product in level_choices:
                if nodes > max_total_nodes or branch_nodes > per_branch_quota:
                    break
                if product is None and current_slug == "gpu" and current_slug not in owned_categories:
                    gpu_cat = effective_categories[index]
                    if gpu_cat.get("required_in_build") and not cpu_has_igpu(current_cpu):
                        continue
                if not _quick_link_compatible(product, combined):
                    continue
                next_purchases = purchases + [product] if product else purchases
                next_total = total + product["best_price"] if product else total
                if active_budget is not None and next_total > active_budget:
                    continue
                visit(index + 1, next_purchases, next_total)

        for first_choice in top_choices:
            if nodes > max_total_nodes:
                break
            branch_nodes = 0
            initial_purchases = [first_choice] if first_choice else []
            initial_total = first_choice["best_price"] if first_choice else 0
            if active_budget is not None and initial_total > active_budget:
                continue
            visit(1, initial_purchases, initial_total)
        return valid

    by_id = {p["_id"]: p for p in inventory}
    valid = _search(purchase_budget_cap)
    has_dgpu_candidate = any(
        any(by_id[i["product_id"]]["category_slug"] == "gpu" for i in c["items"] if i["product_id"] in by_id)
        for c in valid
    )
    if (not valid or (not use_igpu_plan and "gpu" not in owned_categories and not has_dgpu_candidate)) and purchase_budget_cap != budget:
        valid = _search(budget) or valid
    groups = {}
    for candidate in valid:
        item_cats = {by_id[i["product_id"]]["category_slug"]: i["product_id"] for i in candidate["items"] if i["product_id"] in by_id}
        cpu_id = item_cats.get("cpu", "owned_cpu")
        gpu_id = item_cats.get("gpu", "no_dgpu")
        board_id = item_cats.get("motherboard", "owned_board")
        key = (cpu_id, gpu_id, board_id)
        groups.setdefault(key, []).append(candidate)

    selected = []
    for (_cpu_id, gpu_id, _board_id), group in groups.items():
        group.sort(key=lambda c: c["total_price"])
        if use_igpu_plan and gpu_id == "no_dgpu":
            mid = group[len(group) // 2]
            picks = [group[0], mid] if mid != group[0] else [group[0]]
            if len(group) > 2 and group[-1] not in picks:
                picks.append(group[-1])
            selected.extend(picks)
        else:
            mid = group[len(group) // 2]
            picks = [group[0]]
            if mid not in picks:
                picks.append(mid)
            if group[-1] not in picks:
                picks.append(group[-1])
            selected.extend(picks)

    def _candidate_rank(c):
        item_cats = {by_id[i["product_id"]]["category_slug"]: by_id[i["product_id"]] for i in c["items"] if i["product_id"] in by_id}
        has_dgpu = "gpu" in item_cats or "gpu" in owned_categories
        has_cooler = "cooler" in item_cats or "cooler" in owned_categories
        cooler_rank = 0 if has_cooler else 1
        price = c["total_price"]
        cpu_part = item_cats.get("cpu") or next((p for p in owned if p.get("category_slug") == "cpu"), None)
        gpu_part = item_cats.get("gpu") or next((p for p in owned if p.get("category_slug") == "gpu"), None)
        board_part = item_cats.get("motherboard")
        ram_part = item_cats.get("ram")
        ssd_part = item_cats.get("ssd")
        case_part = item_cats.get("case")
        cooler_part = item_cats.get("cooler")
        cpu_price = cpu_part["best_price"] if cpu_part else 0
        gpu_price = gpu_part["best_price"] if gpu_part else 0
        cpu_tdp = ((cpu_part.get("specs") or {}).get("tdp_watt") or 0) if cpu_part else 0
        cpu_score = ((cpu_part.get("specs") or {}).get("performance_score") or 0) if cpu_part else 0
        gpu_score = ((gpu_part.get("specs") or {}).get("performance_score") or 0) if gpu_part else 0
        cpu_threads = ((cpu_part.get("specs") or {}).get("threads") or 0) if cpu_part else 0
        ram_gb = ((ram_part.get("specs") or {}).get("capacity_gb") or 0) if ram_part else 0
        ssd_gb = ((ssd_part.get("specs") or {}).get("capacity_gb") or 0) if ssd_part else 0
        board_penalty = 2000000 if (_is_budget_board(board_part) and (cpu_price >= 4500000 or cpu_tdp >= 100 or cpu_score >= 72)) else 0
        cooler_penalty = 800000 if (cooler_part and cpu_tdp >= 120 and cooler_part.get("best_price", 0) < 700000) else 0
        bottleneck_penalty = 2200000 if (has_dgpu and cpu_score > 0 and gpu_score > 0 and abs(cpu_score - gpu_score) >= 30) else 0
        continuity_bonus = 250000 * sum(1 for i in c["items"] if i["product_id"] in preferred_id_set)
        pref_bonus = (
            (1800000 if _matches_preference("cpu", cpu_part, prefs) else 0)
            + (1400000 if _matches_preference("motherboard", board_part, prefs) else 0)
            + (1800000 if _matches_preference("gpu", gpu_part, prefs) else 0)
            + (1200000 if _matches_preference("ram", ram_part, prefs) else 0)
            + (1000000 if _matches_preference("ssd", ssd_part, prefs) else 0)
            + (800000 if _matches_preference("case", case_part, prefs) else 0)
            + (800000 if _matches_preference("cooler", cooler_part, prefs) else 0)
            + continuity_bonus
        )

        if workload == "study_it_code":
            if purchase_budget_target is not None:
                target = purchase_budget_target * 0.90
                over_pen = max(0, price - purchase_budget_target) * 3.0
                return (0 if not has_dgpu else 1, cooler_rank, abs(price - target) + over_pen + board_penalty + cooler_penalty - pref_bonus - cpu_score * 50000 - ram_gb * 30000 - cpu_threads * 60000)
            perf = cpu_price * 1.0 + cpu_score * 140000 + cpu_threads * 180000 + ram_gb * 95000 + pref_bonus - board_penalty - cooler_penalty
            return (0 if not has_dgpu else 1, cooler_rank, -perf)

        if workload == "office_general":
            target = (purchase_budget_target * 0.80) if purchase_budget_target is not None else price
            return (0 if not has_dgpu else 1, cooler_rank, abs(price - target) + board_penalty + cooler_penalty - pref_bonus - cpu_score * 25000)

        if budget is not None:
            gpu_target = budget * share_map["gpu"]
            gpu_cap = budget * max_share_map["gpu"]
            gpu_bought = "gpu" in item_cats
            gpu_over_penalty = max(0, gpu_price - gpu_cap) * 5.0 if gpu_bought else 0
            gpu_deviation = abs(gpu_price - gpu_target) * (1.0 if gpu_score > 0 else 1.6) if gpu_bought else 0
            cpu_bought = "cpu" in item_cats
            cpu_target = budget * share_map["cpu"]
            cpu_deviation = abs(cpu_price - cpu_target) * (0.35 if cpu_score > 0 else 0.8) if cpu_bought else 0
            total_over_penalty = max(0, price - purchase_budget_target) * 2.5
            total_deviation = abs(price - purchase_budget_target) * (0.45 if (cpu_score > 0 or gpu_score > 0) else 0.7)
            imbalance_penalty = (
                2500000
                if (has_dgpu and cpu_bought and gpu_bought and cpu_price > gpu_price * (1.5 if workload == "graphics_work" else 1.15))
                else 0
            )
            perf_bonus = (
                (cpu_score * 140000 + gpu_score * 120000)
                if workload == "graphics_work"
                else (gpu_score * 160000 + cpu_score * 120000)
            )
            quality_bonus = ram_gb * (45000 if workload == "graphics_work" else 35000) + ssd_gb * 1000 + perf_bonus
            score = (
                gpu_over_penalty
                + gpu_deviation
                + cpu_deviation
                + total_over_penalty
                + total_deviation
                + board_penalty
                + cooler_penalty
                + bottleneck_penalty
                + imbalance_penalty
                - quality_bonus
                - pref_bonus
            )
            return (0 if has_dgpu else 1, cooler_rank, score)

        if workload == "graphics_work":
            imbalance_penalty = 2500000 if (has_dgpu and cpu_price > gpu_price * 1.6) else 0
            perf = cpu_price * 1.1 + gpu_price * 1.1 + cpu_score * 180000 + gpu_score * 160000 + cpu_threads * 120000 + ram_gb * 60000 + pref_bonus - board_penalty - cooler_penalty - bottleneck_penalty - imbalance_penalty
            return (0 if has_dgpu else 1, cooler_rank, -perf)

        imbalance_penalty = 3000000 if (has_dgpu and cpu_price > gpu_price * 1.15) else 0
        perf = gpu_price * 1.3 + cpu_price * 0.8 + gpu_score * 220000 + cpu_score * 130000 + ram_gb * 25000 + pref_bonus - board_penalty - cooler_penalty - bottleneck_penalty - imbalance_penalty
        return (0 if has_dgpu else 1, cooler_rank, -perf)

    selected.sort(key=_candidate_rank)
    unique = {}
    for c in selected:
        sig = tuple(i["product_id"] for i in c["items"])
        if sig not in unique:
            unique[sig] = c
    return [{"candidate_id": f"PA{index:02}", **c} for index, c in enumerate(list(unique.values())[:24], 1)]
