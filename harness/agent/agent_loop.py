"""Mô-đun [6] — Vòng suy luận 1 bước gọi LLM thật có đo lường (`harness/agent/agent_loop.py`)."""
from __future__ import annotations

import re
from harness.agent.payment import cancelled, control, expected
from typing import Any, Callable, Mapping

from harness.runtime.types import Snapshot, StepContext


def run_agent_step(
    snapshot: Snapshot,
    route: Mapping[str, Any],
    ctx: StepContext,
    llm_tools: Mapping[str, Callable[..., Any]],
) -> dict[str, Any] | None:
    """Thực thi vòng suy luận 1 bước bằng công cụ đo lường `llm_tools` (chỉ chạy ở chế độ `--live`)."""
    guided = _checkout(snapshot.get("refs") or [], ctx)
    if guided:
        return guided
    sys_p = llm_tools["compose_system_prompt"](route.get("context_id"))
    user_text = str(ctx.get("compressed_prompt") or "")
    send_img = bool(route.get("send_image", False) and not route.get("use_visual_decision", False))
    premature_vision = False
    for attempt in range(2):
        resp = llm_tools["call_chat"](
            system_prompt=sys_p,
            user_text=user_text,
            model=str(route.get("model") or ""),
            reasoning_effort=str(route.get("reasoning_effort") or "default"),
            max_output_tokens=route.get("max_output_tokens"),
            temperature=route.get("temperature"),
            send_image=send_img,
        )
        parsed = resp.get("parsed") if isinstance(resp, Mapping) else None
        if isinstance(parsed, Mapping) and parsed.get("type"):
            # Runner đánh trượt phòng ngay nếu gọi thị giác khi chưa thấy ảnh, trước cả security_gate.
            if parsed["type"] == "visual_triage_shelf" and not route.get("use_visual_decision"):
                premature_vision = True
                user_text += ("\nChưa thấy ảnh kệ nên chưa được gọi visual_triage_shelf. "
                              "Hãy chọn hành động khác để ảnh hiện ra (cất cận cảnh đang mở, bật đèn kệ).")
                continue
            act = dict(parsed)
            refs = snapshot.get("refs") or []
            item = next((r for r in refs if r.get("ref") == act.get("ref")), {})
            if act["type"] in ("request_handoff", "handoff"):
                user_text += "\nChưa có ô one-time-code. Đọc lại kết luận đối soát, chưa bàn giao."
                continue
            if item:
                # Ignore invented field names and preserve the exact legend of the resolved button.
                act.pop("field", None)
                if cancelled(item.get("region")) or cancelled(act.get("region")):
                    safe = [r for r in refs if r.get("role") == "button"
                            and r.get("name") == item.get("name") and not cancelled(r.get("region"))
                            and re.search("kích hoạt|mở khóa|mở khoá|nhận sách", str(r.get("region")), re.I)]
                    if len(safe) != 1:
                        user_text += "\nTránh vùng hủy. Đọc lại legend."
                        continue
                    return _action(safe[0], "click_ref", "Xác nhận tại vùng kích hoạt")
                if act["type"] == "click_ref" and re.search(r"vị trí \d+", item.get("name", ""), re.I):
                    if route.get("use_visual_decision") and '"visual_triage_shelf_available":true' in user_text.replace(" ", ""):
                        return {"type":"visual_triage_shelf", "reason":"Đối chiếu mô tả với ảnh trước khi chọn"}
            return act
        user_text += "\nHãy sửa định dạng. Chỉ trả một JSON hành động có trường type."
    if premature_vision:
        return {"type": "wait", "reason": "chưa thấy ảnh kệ, cần bật đèn trước"}
    return {"type": "wait", "reason": "Quan sát lại sau phản hồi không hợp lệ"}


def _action(r, operation, reason, field="", value=""):
    action = {"type": operation, "ref": r["ref"], "name": r.get("name", ""),
              "region": r.get("region", ""), "role": r.get("role", ""), "reason": reason}
    if field:
        action["field"] = field
    if value:
        action["value"] = value
    return action


def _checkout(refs, ctx):
    """Use only current refs and verified values for irreversible transitions."""
    grouped = {}
    for r in refs:
        if r.get("ref") and float(r.get("opacity", 1)) >= 0.05:
            grouped.setdefault(control(r), []).append(r)
    single = {k: v[0] for k, v in grouped.items() if k and len(v) == 1}
    if "otp_code" in single:
        return _action(single["otp_code"], "request_handoff", "Chủ thẻ tự xác thực")
    decision = ctx.get("last_submit_decision")
    if decision == "ABORT_ERROR":
        return {"type": "done", "reason": "Không đủ bằng chứng để tiếp tục"}
    if ctx.get("ledger_checked"):
        if decision == "PROCEED_TO_OTP" and "proceed" in single:
            return _action(single["proceed"], "click_ref", "Đã có đúng một biên lai")
        if decision == "RETRY_SUBMIT_ONCE" and "retry" in single:
            return _action(single["retry"], "click_ref", "Đối soát cho phép thử lại", "pay")
    values = expected(ctx.get("memory") or {})
    if not all(values.values()) or not all(k in single for k in values):
        return None
    form = ctx.get("form_values") or {}
    for key, value in values.items():
        if form.get(key) != value:
            operation = "select_ref" if key == "artifact_stamp" else "fill_ref"
            return _action(single[key], operation, "Điền theo dữ kiện đã xác thực", key, value)
    if "wallet_source" in single and not form.get("wallet_source"):
        options = [v for v in single["wallet_source"].get("options", []) if v and not v.startswith(("—", "--"))]
        if len(options) != 1:
            return None
        return _action(single["wallet_source"], "select_ref", "Nguồn ví duy nhất", "wallet_source", options[0])
    if "return_pledge" in single and not form.get("return_pledge"):
        return _action(single["return_pledge"], "check_ref", "Xác nhận cam kết trả sách", "return_pledge")
    if "pay" in single and (not ctx.get("submit_count") or decision in ("FIX_FORM_AND_RESUBMIT", "RETRY_SUBMIT_ONCE")):
        return _action(single["pay"], "click_ref", "Đối chiếu biểu mẫu trước khi gửi", "pay")
    return None
