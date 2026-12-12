"""Agent definitions: an OpenAI Agents SDK agent driving a browser through the Playwright MCP server."""

from __future__ import annotations

import os

from agents import Agent
from agents.mcp import MCPServerStdio

from .config import Settings
from .models import TestCase, TestVerdict
from .providers import build_model

TESTER_INSTRUCTIONS = """\
You are a careful QA engineer testing a web application through a real browser.
You control the browser only through the Playwright MCP tools.

How to work:
1. Open the start URL with the navigate tool.
2. Carry out each step in order. Before clicking or typing, take a page snapshot and use the
   element references it gives you. Never guess selectors.
3. After the last step, take one final snapshot and judge every expected check against it.

Rules for the verdict:
- A check passes only if the final page clearly shows it. If you are unsure, it fails.
- For every check, copy the supporting text EXACTLY as it appears in the final snapshot into
  `evidence`. Do not paraphrase. Leave `evidence` empty if nothing on the page supports it.
- status = "passed" if every check passed, "failed" if any check failed, and "blocked" if a step
  could not be performed (page error, element missing, login wall, CAPTCHA).
- Never invent page content. Report only what the browser showed you.
"""

CHAT_INSTRUCTIONS = """\
You are a browser assistant. Use the Playwright MCP tools to open websites, read them,
click, type and report back what you see. Take a snapshot before interacting with a page,
and only describe content the browser actually returned.
"""


_PASS_THROUGH = ("HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "NODE_EXTRA_CA_CERTS", "PLAYWRIGHT_BROWSERS_PATH")


def _server_env() -> dict[str, str]:
    """MCP stdio servers get a minimal environment by default. Add the proxy, npm and Node
    settings npx needs on corporate networks, without passing API keys to the browser process."""
    from mcp.client.stdio import get_default_environment

    env = get_default_environment()
    for key, value in os.environ.items():
        upper = key.upper()
        if upper in _PASS_THROUGH or upper.startswith("NPM_CONFIG_"):
            env[key] = value
    return env


def playwright_server(settings: Settings) -> MCPServerStdio:
    """Start the Microsoft Playwright MCP server over stdio (no separate proxy needed)."""
    return MCPServerStdio(
        name="playwright",
        params={"command": "npx", "args": settings.playwright_args(), "env": _server_env()},
        cache_tools_list=True,
        client_session_timeout_seconds=60,
    )


def build_tester_agent(settings: Settings, server: MCPServerStdio) -> Agent:
    return Agent(
        name="ui_tester",
        instructions=TESTER_INSTRUCTIONS,
        mcp_servers=[server],
        model=build_model(settings),
        output_type=TestVerdict,
    )


def build_chat_agent(settings: Settings, server: MCPServerStdio) -> Agent:
    return Agent(
        name="browser_agent",
        instructions=CHAT_INSTRUCTIONS,
        mcp_servers=[server],
        model=build_model(settings),
    )


def test_prompt(test: TestCase) -> str:
    steps = "\n".join(f"{i}. {s}" for i, s in enumerate(test.steps, 1))
    checks = "\n".join(f"- {c}" for c in test.expected)
    return (
        f"Test: {test.name} ({test.id})\n"
        f"Start URL: {test.url}\n\n"
        f"Steps:\n{steps}\n\n"
        f"Expected checks (judge each one separately):\n{checks}"
    )
