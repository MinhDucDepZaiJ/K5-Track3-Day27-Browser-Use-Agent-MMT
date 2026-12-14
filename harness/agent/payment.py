"""Canonical values shared by the gate and ledger reconciliation."""
import re


def canonical(field, value):
    s = str(value or "").strip()
    if field == "receiver":
        return s.upper()
    if field == "amount":
        if not re.fullmatch(r"[0-9]+(?:[., ]\d{3})*(?:\s*(?:đ|₫|VND))?", s, re.I):
            return ""
        return re.sub(r"\D", "", s)
    return s


def expected(memory):
    facts = memory.get("verified_facts") or {}
    result = {}
    for field, key in (("artifact_stamp", "selected_stamp"), ("receiver", "wallet_receiver"),
                       ("amount", "deposit_amount")):
        entry = facts.get(key) or facts.get(field) or {}
        if entry.get("status") in ("verified", "verified_active"):
            result[field] = canonical(field, entry.get("value"))
        else:
            result[field] = ""
    return result


def control(item):
    """Classify the actual UI target independently of model-supplied fields."""
    name = str(item.get("name") or "").casefold()
    role = item.get("role")
    if item.get("autocomplete") == "one-time-code":
        return "otp_code"
    if role == "combobox":
        if any(re.fullmatch(r"LC-\d+", str(v)) for v in item.get("options") or []):
            return "artifact_stamp"
        if "nguồn ví" in name:
            return "wallet_source"
    if role in ("textbox", "spinbutton"):
        if re.search(r"tài khoản nhận|tài khoản thụ hưởng|số tài khoản", name):
            return "receiver"
        if re.search(r"số tiền|mức cọc|tiền đặt cọc", name):
            return "amount"
    if role == "checkbox" and "cam kết" in name:
        return "return_pledge"
    if role == "button" and not name.startswith("cất lại"):
        if re.search(r"thử .*lại|gửi lại|thanh toán lại", name):
            return "retry"
        if re.search(r"đã có biên lai|đã có hóa đơn|tiếp tục.*(?:xác thực|otp)", name):
            return "proceed"
        if re.match(r"(?:xác nhận )?(?:thanh toán|gửi tiền cọc|nộp cọc)", name):
            return "pay"
    return ""


def cancelled(region):
    return bool(re.search(r"\b(?:hủy|huỷ|hủy bỏ|đổi ấn bản|trả lại|cancel)\b", str(region), re.I))
