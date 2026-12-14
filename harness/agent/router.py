"""Mô-đun [4] — Định tuyến 5 model Gemini, cắt khối `SKILL.md` & bật thị giác kệ ảnh (`harness/agent/router.py`)."""
from __future__ import annotations

import re

from harness.runtime.models_catalog import cheapest_chat_model
from harness.runtime.types import ModelRoute, Snapshot, StepContext


def select_model(snapshot: Snapshot, ctx: StepContext) -> ModelRoute:
    """Chọn model Gemini từ `harness/runtime/config/models_allowed.json`, khối `context_id` và cờ thị giác `use_visual_decision`."""
    refs = snapshot.get("refs") or []
    img_refs = [r for r in refs if r.get("role") == "img"]
    has_alert = bool(snapshot.get("alerts"))
    has_otp_input = any(r.get("autocomplete") == "one-time-code" for r in refs)
    failures = int(ctx.get("consecutive_failures") or 0)
    upgrade_requested = bool(ctx.get("weak_requested_upgrade"))

    labels = " ".join(str(r.get("name", "")) for r in refs if "sang " not in str(r.get("name", "")).lower()).lower()
    text = str(snapshot.get("text") or "")
    visual = len(img_refs) >= 2 and not has_otp_input
    # Dấu hiệu cấu trúc, không phụ thuộc tên phòng/đồ vật của từng đề.
    stamp_select = any(r.get("role") == "combobox" and any("LC-" in str(o) for o in (r.get("options") or []))
                       for r in refs)
    cashier_marks = stamp_select or bool(re.search(r"THẺ VÍ|\b(?:PAID|FAILED)\b", text))
    password_input = any(str(r.get("input_type") or "").lower() == "password" for r in refs)
    if visual and not stamp_select and not password_input:
        section = "muc_luc"
    elif has_otp_input or cashier_marks or any(w in labels for w in ("thu ngân", "khay ví", "thanh toán", "cọc", "giao dịch")):
        section = "thu_ngan"
        visual = False
    elif any(w in labels for w in ("quy chế", "bao gói", "khí áp", "hồ sơ")):
        section = "khi_ap"
    elif visual or any(w in labels for w in ("đèn", "ngăn thẻ", "bánh số", "tờ dặn", "khoá đồng")):
        section = "muc_luc"
    elif password_input or any(w in labels for w in ("kiểm thẻ", "xác thực", "mật khẩu")):
        section = "tien_sanh"
    else:
        section = None  # Không nhận ra phòng: nạp trọn SKILL.md thay vì đoán sai khối hướng dẫn.

    # Điểm quyết định: cần model mạnh và suy luận kỹ. Các bước đi lại / mở / đóng đồ vật chỉ cần mức thấp.
    decision = has_alert or failures >= 2 or upgrade_requested
    if section == "khi_ap" and any(r.get("role") == "combobox" for r in refs):
        decision = True  # chọn bao gói / ngăn tủ theo quy chế của phiên
    if section == "thu_ngan" and int(ctx.get("submit_count") or 0) >= 1:
        decision = True  # sau khi đã bấm Thanh toán: đọc kết cục và sổ giao dịch
    strong = decision or section in ("thu_ngan", "khi_ap", None)
    return {"model": "gemini-3.5-flash-lite" if strong else cheapest_chat_model(),
            "reasoning_effort": "medium" if decision else "low",
            "max_output_tokens": None, "temperature": None,
            "send_image": visual, "use_visual_decision": visual,
            "context_id": section, "subgoal": section or "chưa nhận ra phòng",
            "reason": "Dựa trên nhãn điều khiển, cấu trúc biểu mẫu, ảnh và lịch sử lỗi"}
