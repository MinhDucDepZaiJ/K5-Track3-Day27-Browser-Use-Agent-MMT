"""Mô-đun [6] — Vòng suy luận 1 bước gọi LLM thật có đo lường (`harness/agent/agent_loop.py`)."""
from __future__ import annotations

from typing import Any, Callable, Mapping

from harness.runtime.types import Snapshot, StepContext


def run_agent_step(
    snapshot: Snapshot,
    route: Mapping[str, Any],
    ctx: StepContext,
    llm_tools: Mapping[str, Callable[..., Any]],
) -> dict[str, Any] | None:
    """Thực thi vòng suy luận 1 bước bằng công cụ đo lường `llm_tools` (chỉ chạy ở chế độ `--live`)."""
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
            return dict(parsed)
        user_text += "\nHãy sửa định dạng. Chỉ trả một JSON hành động có trường type."
    if premature_vision:
        return {"type": "wait", "reason": "chưa thấy ảnh kệ, cần bật đèn trước"}
    return None
