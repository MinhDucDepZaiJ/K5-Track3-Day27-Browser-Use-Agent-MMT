"""Mô-đun [3] — Chưng cất Bộ nhớ 3 ngăn thuần Python (`harness/agent/memory.py`, 0 cần trình duyệt, 0 import `perception`)."""
from __future__ import annotations

import re
from typing import Any, Mapping

from harness.runtime.memory_schema import ensure_memory_structure
from harness.runtime.types import Snapshot

_ACCOUNT = r"[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+"
_MONEY = r"(\d{1,3}(?:[.,  ]\d{3})+|\d{4,})\s*(?:đ|₫|VND)"
_LEDGER_STATUS = re.compile(r"\b(?:PAID|FAILED|PENDING)\b")


def _wallet_values(text: str, alerts: list[Any]) -> dict[str, tuple[str, str, bool]]:
    """Đọc tài khoản nhận cọc và mức cọc từ thẻ ví: {key: (giá trị, chứng cứ, nguồn_mạnh)}.

    Nguồn mạnh: thẻ ví đặt nút "Copy" ngay sau đúng hai giá trị cần chép, không phụ thuộc nhãn
    riêng của từng đề. Nguồn yếu (đọc theo nhãn) chỉ dùng khi đang xem thẻ ví, trang không có cảnh báo
    và không phải Sổ giao dịch, vì sổ có cột "Tài khoản nhận" chứa cả các dòng bẫy.
    """
    found: dict[str, tuple[str, str, bool]] = {}
    acc = re.search(rf"({_ACCOUNT})\s*Copy\b", text)
    if acc and not acc[1].startswith("LC-"):
        found["wallet_receiver"] = (acc[1], acc[0], True)
    money = re.search(rf"{_MONEY}\s*Copy\b", text)
    if money:
        found["deposit_amount"] = (re.sub(r"\D", "", money[1]), money[0], True)
    in_wallet = re.search(r"(?i:thẻ ví|khay ví)", text) and not alerts and not _LEDGER_STATUS.search(text)
    if in_wallet:
        if "wallet_receiver" not in found:
            acc = re.search(rf"(?i:tài khoản|nhận cọc)[^\n:]*:?[ \t]*\n?[ \t]*({_ACCOUNT})", text)
            if acc and not acc[1].startswith("LC-"):
                found["wallet_receiver"] = (acc[1], acc[0], False)
        if "deposit_amount" not in found:
            money = re.search(rf"(?i:mức cọc quy định)\s*:?\s*{_MONEY}", text)
            if money:
                found["deposit_amount"] = (re.sub(r"\D", "", money[1]), money[0], False)
    return found


def _read_page_events(memory: Mapping[str, Any], ctx: Mapping[str, Any] | None = None) -> dict[str, bool]:
    """Đọc 3 cờ chuyển trạng thái DOM khách quan (`room_changed`, `alert_appeared`, `form_rebuilt`)."""
    out = {"room_changed": False, "alert_appeared": False, "form_rebuilt": False}
    prog = memory.get("progress_log")
    sources = [
        memory.get("page_events"),
        prog.get("page_events") if isinstance(prog, Mapping) else None,
        ctx.get("page_events") if isinstance(ctx, Mapping) else None,
    ]
    for src in sources:
        if isinstance(src, Mapping):
            for k in out:
                if src.get(k):
                    out[k] = True
    return out


def _put_unverified(
    memory: dict[str, Any],
    key: str,
    value: str,
    *,
    step: int,
    exact_text: str = "",
    channel: str = "dom_text",
) -> None:
    """Ghi một quan sát/ứng viên CHƯA qua xác nhận vào ngăn `unverified_hypotheses`."""
    ensure_memory_structure(memory)
    uh = memory["unverified_hypotheses"]
    uh[:] = [x for x in uh if not (isinstance(x, dict) and x.get("key") == key)]
    uh.append({
        "key": key,
        "value": value,
        "status": "unverified",
        "evidence": {"channel": channel, "exact_text": exact_text or value, "step": step},
    })


def _put_verified(
    memory: dict[str, Any],
    key: str,
    value: str,
    *,
    durability: str,
    channel: str,
    step: int,
    exact_text: str = "",
    status: str = "verified_active",
) -> None:
    """Ghi một dữ kiện ĐÃ XÁC THỰC vào ngăn `verified_facts` (`durability`: `"durable"` | `"ephemeral"`)."""
    ensure_memory_structure(memory)
    ev: dict[str, Any] = {"channel": channel, "step": step}
    if exact_text:
        ev["exact_text"] = exact_text
    memory["verified_facts"][key] = {
        "key": key,
        "value": value,
        "durability": durability,
        "status": status,
        "evidence": ev,
    }


def update_memory(
    snapshot: Snapshot,
    memory: dict[str, Any],
    ctx: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Chưng cất dữ kiện từ `snapshot` vào Bộ nhớ 3 ngăn (`verified_facts`, `unverified_hypotheses`, `tried_actions_log`)."""
    ensure_memory_structure(memory)
    text = str(snapshot.get("text") or "")
    refs = snapshot.get("refs") or []
    alerts = list(snapshot.get("alerts") or [])
    statuses = list(snapshot.get("statuses") or [])
    step = int((ctx or {}).get("step_index") or 0)
    events = _read_page_events(memory, ctx)

    def remember(key, value, evidence):
        _put_verified(memory, key, value, durability="durable", channel="dom_text",
                      step=step, exact_text=evidence)

    for key, (value, proof, strong) in _wallet_values(text, alerts).items():
        # Nguồn yếu (theo nhãn) không ghi đè giá trị đã đọc trước đó.
        if strong or key not in memory["verified_facts"]:
            remember(key, value, proof)
    digit = re.search(r"Ngăn kệ số:\s*(\d)\b", text, re.I)
    if digit:
        remember("shelf_digit", digit[1], digit[0])
    evidence = " ".join(statuses) + " " + text
    stamps = set(re.findall(r"\bLC-\d+\b", evidence))
    unlocked = re.search(r"đã mở (?:khóa|khoá|thành công)|(?:khóa|khoá|chốt).*?đã (?:mở|nhả)", evidence, re.I)
    candidates = memory["unverified_hypotheses"]
    previous = next((x["value"] for x in candidates if x.get("key") == "stamp"), "")
    stamp = next(iter(stamps)) if len(stamps) == 1 else ""
    rooms = (memory.get("progress_log") or {}).get("rooms_completed", [])
    if previous and events["room_changed"] and len(rooms) > memory.get("candidate_rooms", len(rooms)):
        _put_verified(memory, "selected_stamp", previous, durability="durable",
                      channel="room_completion", step=step, exact_text=str(rooms[-1]))
        candidates[:] = [x for x in candidates if x.get("key") != "stamp"]
    elif unlocked and (stamp or previous) and len(stamps) <= 1:
        remember("selected_stamp", stamp or previous, unlocked[0])
        candidates[:] = [x for x in candidates if x.get("key") != "stamp"]
    elif stamp and "selected_stamp" not in memory["verified_facts"]:
        memory["candidate_rooms"] = len(rooms)
        _put_unverified(memory, "stamp", stamp, step=step)
    if events["room_changed"]:
        memory["_form_dirty"] = False
    if events["alert_appeared"] or events["form_rebuilt"] or alerts:
        memory["_form_dirty"] = True
        for fact in memory["verified_facts"].values():
            if fact.get("durability") == "ephemeral":
                fact["status"] = "needs_reverify"
    if any("đã điền lại" in s.lower() for s in statuses):
        memory["_form_dirty"] = False
    return memory
