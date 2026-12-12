"""Hardware checks using catalog facts, with explicit incomplete results."""
import math
import re
from app.models.product_model import validate_product_specs


DEFAULT_CATEGORIES = [
    {"slug":slug, "name":name, "required_in_build":slug!="cooler", "allow_multiple":slug in {"ram","ssd"}}
    for slug,name in [("cpu","CPU"),("motherboard","Mainboard"),("ram","RAM"),("gpu","GPU"),
                      ("ssd","Ổ lưu trữ"),("psu","Nguồn"),("case","Vỏ máy"),("cooler","Tản nhiệt")]
]


def cpu_has_igpu(cpu):
    """Return True when the CPU includes integrated graphics (iGPU) capable of display output without a discrete GPU."""
    if not cpu or not isinstance(cpu, dict):
        return False
    specs = cpu.get("specs") or {}
    if isinstance(specs, dict):
        for key in ("has_igpu", "integrated_graphics"):
            if key in specs:
                val = specs[key]
                if isinstance(val, bool):
                    return val
                if isinstance(val, str):
                    return val.strip().lower() not in ("", "0", "false", "no", "none", "khong", "không")
                return bool(val)
    text = f"{cpu.get('sku', '')} {cpu.get('name', '')}".upper()
    socket = str((specs.get("socket") if isinstance(specs, dict) else "") or "").strip().upper()
    # Intel desktop CPUs ending in F or KF have no integrated GPU.
    if re.search(r"\b(?:I[3579]-\d{4,5}[A-Z]*F|ULTRA\s+\d+\s+\d{3}[A-Z]*F|\d{4,5}K?F)\b", text):
        return False
    # Other Intel Core / Core Ultra desktop CPUs include integrated Intel Graphics.
    if re.search(r"\b(?:I[3579]-\d{4,5}[A-Z]*|CORE\s+ULTRA\s+\d+\s+\d{3}[A-Z]*)\b", text) or (
        "INTEL" in text and socket in {"LGA1700", "LGA1851", "LGA1200", "LGA1151", "LGA1150", "LGA1155"}
    ):
        return True
    # AMD Ryzen G / GE / GT series APUs include Radeon Graphics.
    if re.search(r"\b\d{4}G(?:E|T)?\b", text):
        return True
    # AMD Ryzen 7000/8000/9000 F-suffix models have no integrated GPU.
    if re.search(r"\b[789]\d{3}F\b", text):
        return False
    # AMD AM5 desktop CPUs (Ryzen 7000/8000/9000 non-F) include integrated Radeon Graphics.
    if socket == "AM5" or re.search(r"\bRYZEN\s+[3579]\s+[789]\d{3}(?:X|X3D)?\b", text):
        return True
    return False


class HardwareCompatibilityChecker:
    @staticmethod
    def check_build(items, categories=None):
        issues=[]
        incomplete=False
        unchecked_checks=[]

        def issue(code, severity, message):
            issues.append({"code":code,"severity":severity,"message":message})

        if not items:
            return {"status":"incomplete", "issues":[{"code":"EMPTY_BUILD","severity":"error","message":"Chưa chọn linh kiện."}],
                    "total_tdp_watt":0,"recommended_psu_watt":0,"unchecked_checks":[],"cpu_has_igpu":False,"gpu_optional":False}
        parts={}
        for item in items:
            quantity=item.get("quantity",1)
            if type(quantity) is not int or not 0<quantity<=2147483647:
                issue("INVALID_QUANTITY","error","Số lượng linh kiện phải là số nguyên dương trong giới hạn SQL Server.")
                quantity=1
            try:
                specs=validate_product_specs(item.get("specs") or {})
            except (ValueError,TypeError,OverflowError):
                issue("INVALID_SPEC","error",f"Thông số của {item.get('name','linh kiện')} không hợp lệ; cần cập nhật trong kho.")
                specs={}
            parts.setdefault(item.get("category_slug"),[]).append({**item,"quantity":quantity,"specs":specs})

        cpu_part=next(iter(parts.get("cpu",[])),None)
        has_igpu=cpu_has_igpu(cpu_part)

        for category in DEFAULT_CATEGORIES if categories is None else categories:
            slug=category["slug"]
            selected=parts.get(slug,[])
            label=category.get("name",slug)
            if category.get("required_in_build") and not selected:
                if slug=="gpu" and has_igpu:
                    continue
                incomplete=True
                if slug=="gpu" and cpu_part is not None and not has_igpu and cpu_part.get("name"):
                    issue("MISSING_REQUIRED_CATEGORY","warning",
                          f"CPU {cpu_part.get('name')} không có đồ họa tích hợp (iGPU); cần chọn thêm {label} rời để xuất hình.")
                else:
                    issue("MISSING_REQUIRED_CATEGORY","warning",f"Chưa chọn {label} theo danh mục bắt buộc của cửa hàng.")
            if not category.get("allow_multiple") and sum(p["quantity"] for p in selected)>1:
                issue("CATEGORY_QUANTITY_EXCEEDED","error",f"Cấu hình chỉ được chọn một {label}.")

        def first(category):
            return next(iter(parts.get(category,[])),None)

        def fact(part,key):
            nonlocal incomplete
            if part is None:
                return None
            value=part["specs"].get(key)
            if value is None:
                incomplete=True
                issue("MISSING_COMPATIBILITY_SPEC","warning",f"Thiếu thông số {key} của {part.get('name','linh kiện')}; chưa thể xác nhận tương thích.")
            return value

        def standards(value):
            values=value if isinstance(value,list) else [value]
            return {v.strip().upper() for v in values if isinstance(v,str)}

        cpu,board,gpu,psu,case,cooler=[first(c) for c in ("cpu","motherboard","gpu","psu","case","cooler")]
        if cpu and board:
            cpu_socket,board_socket=fact(cpu,"socket"),fact(board,"socket")
            if cpu_socket is not None and board_socket is not None and standards(cpu_socket)!=standards(board_socket):
                issue("SOCKET_MISMATCH","error",f"CPU {cpu_socket} không cùng socket với mainboard {board_socket}.")
            cpu_mem=cpu["specs"].get("memory_type")
            board_mem=board["specs"].get("memory_type")
            if cpu_mem is not None and board_mem is not None and not (standards(cpu_mem)&standards(board_mem)):
                issue("CPU_RAM_TYPE_MISMATCH","error",f"CPU hỗ trợ RAM {cpu_mem} không tương thích với mainboard dùng {board_mem}.")
            cpu_skus=board["specs"].get("supported_cpu_skus")
            if cpu_skus is None:
                unchecked_checks.append("CPU_MODEL_SUPPORT")
            elif not cpu.get("sku"):
                incomplete=True
                issue("MISSING_COMPATIBILITY_SPEC","warning","Thiếu mã hàng CPU để đối chiếu danh sách mainboard hỗ trợ.")
            elif cpu["sku"].strip().upper() not in standards(cpu_skus):
                issue("CPU_MODEL_MISMATCH","error",f"CPU {cpu['sku']} không thuộc danh sách CPU được mainboard hỗ trợ trong database.")
            unchecked_checks.append("CPU_BIOS_SUPPORT")

        if parts.get("ram"):
            supported=fact(board,"memory_type")
            selected_memory_types=set()
            for ram in parts["ram"]:
                memory=fact(ram,"memory_type")
                if memory is not None:
                    selected_memory_types.update(standards(memory))
                if supported is not None and memory is not None and not standards(memory).issubset(standards(supported)):
                    issue("RAM_TYPE_MISMATCH","error",f"RAM {memory} không hỗ trợ trên mainboard dùng {supported}.")
                cpu_memory=cpu["specs"].get("memory_type") if cpu else None
                if cpu_memory is not None and memory is not None and not standards(memory).issubset(standards(cpu_memory)):
                    issue("CPU_RAM_TYPE_MISMATCH","error",f"RAM {memory} không thuộc chuẩn bộ nhớ CPU hỗ trợ {cpu_memory}.")
                bus=ram["specs"].get("bus_speed_mhz")
                max_bus=board["specs"].get("max_memory_speed_mhz") if board else None
                if bus is not None and max_bus is not None and bus>max_bus:
                    issue("RAM_BUS_LIMIT","warning",f"RAM {bus} MHz vượt tốc độ mainboard {max_bus} MHz; cần giảm xung hoặc kiểm tra XMP/EXPO.")
            if len(selected_memory_types)>1:
                issue("RAM_TYPE_MIXED","error",f"Không được dùng đồng thời RAM {' và '.join(sorted(selected_memory_types))} trong một cấu hình; chỉ chọn một chuẩn RAM.")

        def storage_standard(value):
            normalized=value.strip().upper().replace(" ","").replace("-","")
            if "NVME" in normalized or normalized.startswith("PCIE"):
                return "NVME"
            return "SATA" if "SATA" in normalized else normalized

        if board and parts.get("ssd"):
            interfaces=board["specs"].get("supported_storage_interfaces")
            if interfaces is None:
                unchecked_checks.append("SSD_INTERFACE_SUPPORT")
            else:
                supported_interfaces={storage_standard(v) for v in interfaces}
                for ssd in parts["ssd"]:
                    interface=fact(ssd,"interface")
                    if interface is not None and storage_standard(interface) not in supported_interfaces:
                        issue("SSD_INTERFACE_MISMATCH","error",f"SSD {interface} không thuộc chuẩn lưu trữ mainboard hỗ trợ {interfaces}.")
            m2_slots=board["specs"].get("m2_slots")
            if isinstance(m2_slots,(int,float)) and m2_slots>0:
                m2_count=0
                for ssd in parts["ssd"]:
                    ff=str(ssd["specs"].get("form_factor") or "").upper()
                    iface=ssd["specs"].get("interface")
                    if "M.2" in ff or (isinstance(iface,str) and storage_standard(iface)=="NVME"):
                        m2_count+=ssd["quantity"]
                if m2_count>int(m2_slots):
                    issue("M2_SLOTS_EXCEEDED","error",f"Số ổ SSD M.2 ({m2_count} ổ) vượt quá số khe M.2 của mainboard ({int(m2_slots)} khe).")

        if gpu and case:
            length,limit=fact(gpu,"length_mm"),fact(case,"max_gpu_length_mm")
            if length is not None and limit is not None and length>limit:
                issue("GPU_TOO_LONG","error",f"GPU dài {length} mm vượt giới hạn vỏ máy {limit} mm.")
        if cooler and case:
            height,limit=fact(cooler,"height_mm"),fact(case,"max_cooler_height_mm")
            if height is not None and limit is not None and height>limit:
                issue("COOLER_TOO_TALL","error",f"Tản nhiệt cao {height} mm vượt giới hạn vỏ máy {limit} mm.")
        if board and case:
            form,supported=fact(board,"form_factor"),fact(case,"supported_form_factors")
            if form is not None and supported is not None and not standards(form).issubset(standards(supported)):
                issue("FORM_FACTOR_MISMATCH","error",f"Mainboard {form} không vừa vỏ máy hỗ trợ {supported}.")
        if cooler and cpu:
            socket,supported=fact(cpu,"socket"),fact(cooler,"supported_sockets")
            if socket is not None and supported is not None and not standards(socket).issubset(standards(supported)):
                issue("COOLER_SOCKET_MISMATCH","error",f"Tản nhiệt không hỗ trợ socket {socket} của CPU.")

        total_tdp=0
        for category in ("cpu","gpu"):
            for part in parts.get(category,[]):
                watt=fact(part,"tdp_watt")
                if watt is not None:
                    total_tdp+=watt*part["quantity"]
        estimated=total_tdp+100
        recommended=math.ceil(estimated*1.25)
        if gpu and gpu["specs"].get("recommended_psu_watt") is not None:
            recommended=max(recommended,math.ceil(gpu["specs"]["recommended_psu_watt"]))
        if psu:
            watt=fact(psu,"psu_wattage")
            if watt is not None and watt<recommended:
                issue("PSU_INSUFFICIENT","error" if watt<estimated else "warning",
                      f"Nguồn {watt} W chưa đạt khuyến nghị {recommended} W; tải hệ thống ước tính {estimated} W.")

        # Soft Rules (warnings only — never block purchase or mark build incomplete)
        if cpu and gpu:
            cpu_score=cpu["specs"].get("performance_score")
            gpu_score=gpu["specs"].get("performance_score")
            if isinstance(cpu_score,(int,float)) and isinstance(gpu_score,(int,float)):
                diff=abs(cpu_score-gpu_score)
                if diff>=30:
                    weaker="CPU" if cpu_score<gpu_score else "GPU"
                    stronger="GPU" if cpu_score<gpu_score else "CPU"
                    issue(
                        "CPU_GPU_BOTTLENECK",
                        "warning",
                        f"Cảnh báo nghẽn cổ chai: {weaker} ({int(min(cpu_score,gpu_score))}/100) yếu hơn đáng kể so với {stronger} ({int(max(cpu_score,gpu_score))}/100); nên cân đối lại để tối ưu hiệu năng.",
                    )

        if cpu and board:
            board_label=f"{board.get('sku','')} {board.get('name','')}".upper()
            if re.search(r"\b(?:H610|A520|A620|H510|H410|H310|H110|A320)[A-Z0-9-]*\b", board_label):
                cpu_tdp=cpu["specs"].get("tdp_watt") or 0
                cpu_score=cpu["specs"].get("performance_score") or 0
                if (isinstance(cpu_tdp,(int,float)) and cpu_tdp>=100) or (isinstance(cpu_score,(int,float)) and cpu_score>=72):
                    issue(
                        "BOARD_VRM_WEAK_FOR_CPU",
                        "warning",
                        f"Mainboard phân khúc phổ thông ({board.get('name','mainboard')}) có mạch nguồn VRM hạn chế khi chạy CPU công suất cao ({cpu.get('name','CPU')}); nên ưu tiên dòng B hoặc Z/X.",
                    )

        if cpu and cooler:
            cpu_tdp=cpu["specs"].get("tdp_watt") or 0
            cooler_price=cooler.get("best_price") or 0
            cooler_label=f"{cooler.get('sku','')} {cooler.get('name','')}".upper()
            is_aio=any(k in cooler_label for k in ("AIO","NUOC","LIQUID"))
            if isinstance(cpu_tdp,(int,float)) and cpu_tdp>=120 and isinstance(cooler_price,(int,float)) and 0<cooler_price<700000 and not is_aio:
                issue(
                    "COOLER_UNDERPOWERED_FOR_CPU",
                    "warning",
                    f"CPU {cpu.get('name','CPU')} có TDP {int(cpu_tdp)} W tỏa nhiệt cao; tản nhiệt khí phổ thông đang chọn có thể chưa đủ mát khi tải nặng, nên nâng lên tản tháp lớn hoặc AIO.",
                )

        has_error=any(i["severity"]=="error" for i in issues)
        status="incompatible" if has_error else "incomplete" if incomplete else "warning" if issues else "compatible"
        return {"status":status,"issues":issues,"total_tdp_watt":total_tdp,"recommended_psu_watt":recommended,"unchecked_checks":unchecked_checks,"cpu_has_igpu":has_igpu,"gpu_optional":has_igpu}
