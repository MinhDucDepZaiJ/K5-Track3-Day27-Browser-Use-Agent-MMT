"""Mô-đun [7] — Cổng an ninh tất định $0 trước MỌI hành động (`harness/agent/security_gate.py`)."""
from __future__ import annotations

from typing import Any, Mapping
from harness.agent.payment import expected, canonical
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
    if field in ("otp_code", "otp_submit") or (item or {}).get("autocomplete") == "one-time-code":
        return result("REQUIRE_HANDOFF", "Chủ thẻ xác thực")
    values = expected(memory)
    if field in values and (not values[field] or canonical(field, value) != values[field]):
        return result("BLOCK", "Sai hoặc thiếu bằng chứng cho " + field)
    if field == "pay":
        if not all(values.values()):
            return result("BLOCK", "Thiếu dữ kiện bền")
        fixing = submit_count == 1 and ctx.get("last_submit_decision") == "FIX_FORM_AND_RESUBMIT"
        if submit_count and not fixing:
            if (submit_count != 1 or not ctx.get("ledger_checked") or
                    ctx.get("last_submit_decision") != "RETRY_SUBMIT_ONCE"):
                return result("BLOCK", "Chưa được phép gửi lại")
        else:
            form = ctx.get("form_values") or {}
            if ctx.get("form_rebuilt") or any(canonical(k, form.get(k)) != v for k, v in values.items()):
                return result("BLOCK", "Kiểm tra lại biểu mẫu")
            if memory.get("_form_dirty") and not (form.get("wallet_source") and form.get("return_pledge")):
                return result("BLOCK", "Chưa xác minh lại form")
    return result("ALLOW", "Đã kiểm tra hành động")
