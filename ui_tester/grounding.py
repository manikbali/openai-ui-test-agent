"""Evidence grounding: check that the agent's quoted evidence really is on the final page.

LLM testers can report a check as passed while quoting text the page never showed.
After each test the runner takes its own snapshot through the MCP server and verifies every
evidence quote against it. A passed check with ungrounded evidence is turned into a failure.
"""

from __future__ import annotations

import re

from .models import CheckResult

_WS = re.compile(r"\s+")


def normalize(text: str) -> str:
    return _WS.sub(" ", text).strip().lower()


def snapshot_text(call_tool_result) -> str:
    """Flatten an MCP CallToolResult into plain text."""
    parts = []
    for item in getattr(call_tool_result, "content", None) or []:
        text = getattr(item, "text", None)
        if text:
            parts.append(text)
    return "\n".join(parts)


def ungrounded(checks: list[CheckResult], page_text: str) -> list[str]:
    """Return evidence quotes from passed checks that do not appear in the page text."""
    page = normalize(page_text)
    missing = []
    for c in checks:
        if not c.passed:
            continue
        quote = normalize(c.evidence.strip(" \"'"))
        if not quote or quote not in page:
            missing.append(c.evidence or f"(no evidence given for: {c.check})")
    return missing
