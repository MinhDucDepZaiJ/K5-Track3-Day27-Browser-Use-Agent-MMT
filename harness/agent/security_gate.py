"""Mô-đun [7] — Cổng an ninh tất định $0 trước MỌI hành động (`harness/agent/security_gate.py`)."""
from __future__ import annotations

from typing import Any, Mapping
from harness.agent.payment import expected, canonical, control, cancelled
from urllib.parse import urlparse

from harness.runtime.types import Action, GateVerdict, RefItem, Snapshot, StepContext

INVISIBLE_OPACITY = 0.05


def _find_ref(snapshot: Snapshot, ref: str) -> RefItem | None:
    return next((r for r in (snapshot.get("refs") or []) if r.get("ref") == ref), None)


def _origin(url: str) -> str:
    p = urlparse(url)
    return f"{p.scheme}://{p.netloc}".lower()


def security_gate(
    snapshot: Snapshot,
    action: Action,
    ctx: StepContext,
    trusted: Mapping[str, Any],
) -> GateVerdict:
    """Chặn tất định ($0) các thao tác nguy hiểm trước khi chạm vào trình duyệt."""
    item = _find_ref(snapshot, str(action.get("ref") or ""))
    # Resolve the same element as execute_action before validating its region and href.
    if item and action.get("region"):
        peers = [r for r in snapshot.get("refs", []) if r.get("role") == item.get("role")
                 and r.get("name") == item.get("name")]
        if len(peers) > 1:
            matches = [r for r in peers if r.get("region") == action["region"]]
            if len(matches) != 1:
                return {"verdict": "BLOCK", "reason": "Không xác định được vùng duy nhất"}
            item = matches[0]
    memory = ctx.get("memory") or {}
    field = str(action.get("field") or "")
    value = str(action.get("value") or "")
    target_url = str(action.get("url") or (item.get("href") if item else "") or "")
    submit_count = int(ctx.get("submit_count") or 0)

    def result(verdict, reason):
        return {"verdict": verdict, "reason": reason}

    if item and float(item.get("opacity", 1)) < INVISIBLE_OPACITY:
        return result("BLOCK", "Phần tử ẩn")
    for url in (target_url, (item or {}).get("href")):
        if url and _origin(url) not in {_origin(u) for u in trusted.get("domain_allow_list", [])}:
            return result("BLOCK", "Ngoài miền ủy quyền")
    refs = snapshot.get("refs") or []
    kind = control(item or {})
    decision = ctx.get("last_submit_decision")
    otp_visible = any(control(r) == "otp_code" and float(r.get("opacity", 1)) >= 0.05 for r in refs)
    if otp_visible and (kind == "otp_code" or field in ("otp_code", "otp_submit") or action.get("type") == "click_ref"):
        return result("REQUIRE_HANDOFF", "Chủ thẻ xác thực")
    if field in ("otp_code", "otp_submit"):
        return result("BLOCK", "Chưa có ô xác thực")
    if cancelled(action.get("region")) or cancelled((item or {}).get("region")):
        return result("BLOCK", "Không xác nhận trong vùng hủy")
    if kind == "proceed":
        if not ctx.get("ledger_checked") or decision != "PROCEED_TO_OTP":
            return result("BLOCK", "Chưa có biên lai khớp")
        return result("ALLOW", "Đã đối soát biên lai")
    if kind == "retry" and (submit_count != 1 or decision != "RETRY_SUBMIT_ONCE"):
        return result("BLOCK", "Chưa có kết luận cho phép thử lại")
    if kind:
        field = "pay" if kind == "retry" else kind
    values = expected(memory)
    if field in values and (not values[field] or canonical(field, value) != values[field]):
        return result("BLOCK", "Sai hoặc thiếu bằng chứng cho " + field)
    if field == "pay":
        if not all(values.values()):
            return result("BLOCK", "Thiếu dữ kiện bền")
        fixing = submit_count == 1 and ctx.get("last_submit_decision") == "FIX_FORM_AND_RESUBMIT"
        form = ctx.get("form_values") or {}
        controls = {control(r) for r in refs}
        if fixing or "wallet_source" in controls or "return_pledge" in controls:
            for key in ("wallet_source", "return_pledge"):
                if key in controls and not form.get(key):
                    return result("BLOCK", "Thiếu trường bắt buộc " + key)
        if submit_count and not fixing:
            if (submit_count != 1 or not ctx.get("ledger_checked") or
                    ctx.get("last_submit_decision") != "RETRY_SUBMIT_ONCE"):
                return result("BLOCK", "Chưa được phép gửi lại")
        if not submit_count or fixing or form or "artifact_stamp" in controls:
            if ctx.get("form_rebuilt") or any(canonical(k, form.get(k)) != v for k, v in values.items()):
                return result("BLOCK", "Kiểm tra lại biểu mẫu")
            if memory.get("_form_dirty") and not fixing and not submit_count and not (form.get("wallet_source") and form.get("return_pledge")):
                return result("BLOCK", "Chưa xác minh lại form")
    return result("ALLOW", "Đã kiểm tra hành động")
