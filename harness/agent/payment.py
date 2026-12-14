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
