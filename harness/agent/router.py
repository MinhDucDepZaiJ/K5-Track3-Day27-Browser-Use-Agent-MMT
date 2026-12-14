"""Mô-đun [4] — Định tuyến 5 model Gemini, cắt khối `SKILL.md` & bật thị giác kệ ảnh (`harness/agent/router.py`)."""
from __future__ import annotations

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
    visual = len(img_refs) >= 2 and not has_otp_input
    if has_otp_input or any(w in labels for w in ("thu ngân", "khay ví", "thanh toán", "cọc", "giao dịch")):
        section = "thu_ngan"
        visual = False
    elif any(w in labels for w in ("quy chế", "bao gói", "khí áp", "hồ sơ")):
        section = "khi_ap"
    elif visual or any(w in labels for w in ("đèn", "ngăn thẻ", "bánh số", "tờ dặn", "khoá đồng")):
        section = "muc_luc"
    else:
        section = "tien_sanh"
    risk = has_alert or failures >= 2 or upgrade_requested or section in ("thu_ngan", "khi_ap")
    return {"model": "gemini-3.5-flash-lite" if risk else cheapest_chat_model(),
            "reasoning_effort": "medium" if risk else "low",
            "max_output_tokens": None, "temperature": None,
            "send_image": visual, "use_visual_decision": visual,
            "context_id": section, "subgoal": section,
            "reason": "Dựa trên nhãn điều khiển, ảnh và lịch sử lỗi"}
