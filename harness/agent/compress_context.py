"""Mô-đun [5] — Nén & tổ chức ngữ cảnh gửi cho LLM ở mỗi bước (`harness/agent/compress_context.py`)."""
from __future__ import annotations

from typing import Any, Mapping

from harness.runtime.types import Snapshot, StepContext


def compress_context(
    snapshot: Snapshot,
    route: Mapping[str, Any],
    ctx: StepContext,
    default_prompt: str,
) -> str:
    """Tinh gọn `default_prompt` trước khi `harness/runtime/runner.py` gắn vào `ctx["compressed_prompt"]` cho `run_agent_step`."""
    # Compact indentation without changing field values or truncating evidence.
    lines = default_prompt.splitlines()
    compact = "\n".join(line.strip() for line in lines if line.strip())
    if len(compact) > 60000:
        return compact[:20000] + "\n…\n" + compact[-39997:]
    return compact or default_prompt
