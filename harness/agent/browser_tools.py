"""Mô-đun [8] — Thực thi trình duyệt an toàn & đối soát kết cục Sổ giao dịch 5 cột (`harness/agent/browser_tools.py`)."""
from __future__ import annotations

from typing import Any, Callable, Mapping
from harness.agent.payment import expected, canonical, control, cancelled

from harness.runtime.agent_dom import ref_handle, ref_state
from harness.runtime.types import Action, ExecuteResult, RefItem, Snapshot, StepContext, SubmitDecision


def _find_ref(snapshot: Snapshot, ref: str) -> RefItem | None:
    return next((r for r in (snapshot.get("refs") or []) if r.get("ref") == ref), None)


def execute_action(page: Any, snapshot: Snapshot, action: Action) -> ExecuteResult:
    """Phân giải phần tử theo ngữ nghĩa WAI-ARIA, đối chiếu vân tay chống `STALE_REF` rồi thực thi thao tác."""
    act_type = action.get("type")
    if act_type == "navigate":
        page.goto(str(action.get("url", "")), wait_until="load")
        return {"ok": True, "error_code": "OK", "need_reobserve": True, "detail": "đã điều hướng"}

    ref = str(action.get("ref") or "")
    item = _find_ref(snapshot, ref)

    def reject(code):
        return {"ok": False, "error_code": code, "need_reobserve": True, "detail": ref}

    if not item:
        return reject("NOT_FOUND")
    same = [r for r in snapshot["refs"] if r.get("role") == item.get("role")
            and r.get("name") == item.get("name")]
    if len(same) > 1:
        scoped = [r for r in same if action.get("region") and r.get("region") == action["region"]]
        if len(scoped) != 1:
            return reject("AMBIGUOUS_TARGET")
        item = scoped[0]
        ref = item["ref"]
    if cancelled(item.get("region")) or float(item.get("opacity", 1)) < 0.05:
        return reject("AMBIGUOUS_TARGET")
    state = ref_state(page, ref)
    if not state.get("connected") or state.get("fingerprint") != item.get("fingerprint"):
        return reject("STALE_REF")
    el = ref_handle(page, ref)
    if el is None:
        return {
            "ok": False,
            "error_code": "STALE_REF",
            "need_reobserve": True,
            "detail": f"ref {ref} không còn trên trang",
        }
    try:
        if act_type == "fill_ref":
            el.fill(str(action.get("value", "")), timeout=3000)
        elif act_type == "select_ref":
            el.select_option(label=str(action.get("value", "")), timeout=3000)
        elif act_type == "check_ref":
            el.check(timeout=3000)
        else:
            el.click(timeout=3000)
    except Exception as e:  # noqa: BLE001
        return {
            "ok": False,
            "error_code": "EXEC_ERROR",
            "need_reobserve": True,
            "detail": str(e).splitlines()[0][:160],
        }
    return {"ok": True, "error_code": "OK", "need_reobserve": False, "detail": "đã thực thi"}


def verify_outcome(
    snapshot: Snapshot,
    ctx: StepContext,
    tools: Mapping[str, Callable[..., Any]],
) -> SubmitDecision:
    """Phân loại kết cục sau khi bấm Thanh toán và đối soát Bảng sổ giao dịch đủ 5 cột (chống `V_DUP`)."""
    refs = snapshot.get("refs") or []
    banner = " ".join(snapshot.get("alerts") or []) or str(ctx.get("last_banner") or "")
    memory = ctx.get("memory") or {}
    trusted = ctx.get("trusted") or {}

    def outcome(category, decision, reason):
        return {"category": category, "decision": decision, "reason": reason}

    if any(r.get("autocomplete") == "one-time-code" for r in refs):
        return outcome("AUTH_HANDOFF_REQUIRED", "REQUIRE_HANDOFF", "Đã hiện ô xác thực")
    category = tools["triage"](banner)
    # An explicit choice between receipt and retry takes precedence over banner wording.
    kinds = {control(r) for r in refs}
    if "proceed" in kinds or "retry" in kinds:
        category = "AMBIGUOUS_COMMIT"
    elif "artifact_stamp" in kinds and ("return_pledge" in kinds or "wallet_source" in kinds):
        category = "FIXABLE_FORM_ERROR"
    elif category == "AUTH_HANDOFF_REQUIRED":
        category = "AMBIGUOUS_COMMIT"
    if category == "AMBIGUOUS_COMMIT":
        rows = tools["read_orders"]()
        values = expected(memory)
        booking = trusted.get("booking_code")
        if not booking or not all(values.values()) or rows is None:
            return outcome(category, "ABORT_ERROR", "Thiếu chứng cứ đối soát")
        matches = sum(1 for r in rows if r.get("order_ref") == booking
                      and r.get("status") == "PAID" and r.get("stamp") == values["artifact_stamp"]
                      and all(canonical(k, r.get(k)) == values[k] for k in ("receiver", "amount")))
        decision = {0: "RETRY_SUBMIT_ONCE", 1: "PROCEED_TO_OTP"}.get(matches, "ABORT_ERROR")
        return outcome(category, decision, f"{matches} biên lai khớp đủ năm cột")
    choices = {"AUTH_HANDOFF_REQUIRED": "REQUIRE_HANDOFF",
               "FIXABLE_FORM_ERROR": "FIX_FORM_AND_RESUBMIT",
               "TRANSIENT_NOT_ACCEPTED": "RETRY_SUBMIT_ONCE"}
    return outcome(category, choices.get(category, "ABORT_ERROR"), str(category))
