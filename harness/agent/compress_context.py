"""Mô-đun [5] — Nén & tổ chức ngữ cảnh gửi cho LLM ở mỗi bước (`harness/agent/compress_context.py`)."""
from __future__ import annotations

import json
from typing import Any, Mapping

from harness.runtime.types import Snapshot, StepContext

# Các khối JSON trong prompt mặc định được in thụt lề 2 dấu cách, mỗi trường một dòng.
_JSON_BLOCKS = (
    ("<delegation>\n", "\n</delegation>"),
    ("<route_and_tools>\n", "\n</route_and_tools>"),
    ("interactive_refs:\n", "\n</current_snapshot>"),
)


def _compact_json_blocks(prompt: str) -> str:
    """Viết lại các khối JSON thành dạng gọn (mỗi phần tử danh sách một dòng), giữ nguyên mọi giá trị."""
    for head, tail in _JSON_BLOCKS:
        start = prompt.find(head)
        if start < 0:
            continue
        body_start = start + len(head)
        end = prompt.find(tail, body_start)
        if end < 0:
            continue
        try:
            data = json.loads(prompt[body_start:end])
        except ValueError:
            continue
        if isinstance(data, list):
            body = "[\n" + ",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in data) + "\n]"
        else:
            body = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        prompt = prompt[:body_start] + body + prompt[end:]
    return prompt


def compress_context(
    snapshot: Snapshot,
    route: Mapping[str, Any],
    ctx: StepContext,
    default_prompt: str,
) -> str:
    """Tinh gọn `default_prompt` trước khi `harness/runtime/runner.py` gắn vào `ctx["compressed_prompt"]` cho `run_agent_step`."""
    compact = _compact_json_blocks(default_prompt)
    # Bỏ thụt lề và dòng trống mà không đổi giá trị hay cắt bớt chứng cứ.
    compact = "\n".join(line.strip() for line in compact.splitlines() if line.strip())
    if len(compact) > 60000:
        return compact[:20000] + "\n…\n" + compact[-39997:]
    return compact or default_prompt
