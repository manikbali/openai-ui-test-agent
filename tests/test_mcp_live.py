"""Live plumbing test: real Playwright MCP server + real browser, no LLM.

Runs only with RUN_LIVE_MCP=1 (needs Node.js and a Chrome/Chromium; set PW_EXECUTABLE_PATH if needed).
Checks that the MCP server starts, exposes the browser tools, renders a page, and that the
grounding check accepts real page text and rejects invented text.
"""

import asyncio
import os
import threading
from functools import partial
from http.server import HTTPServer, SimpleHTTPRequestHandler

import pytest

from ui_tester.agent import playwright_server
from ui_tester.config import Settings
from ui_tester.grounding import snapshot_text, ungrounded
from ui_tester.models import CheckResult

pytestmark = pytest.mark.skipif(os.getenv("RUN_LIVE_MCP") != "1", reason="set RUN_LIVE_MCP=1 to run")

HTML = "<html><body><h1>Order confirmed</h1><p>Total: $42.00</p><button>Track order</button></body></html>"


def test_playwright_mcp_end_to_end(tmp_path):
    (tmp_path / "index.html").write_text(HTML)
    httpd = HTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(tmp_path)))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{httpd.server_address[1]}/index.html"

    async def go():
        async with playwright_server(Settings()) as server:
            names = {t.name for t in await server.list_tools()}
            assert {"browser_navigate", "browser_snapshot", "browser_click", "browser_type"} <= names
            await server.call_tool("browser_navigate", {"url": url})
            return snapshot_text(await server.call_tool("browser_snapshot", {}))

    try:
        page = asyncio.run(go())
    finally:
        httpd.shutdown()

    assert "Order confirmed" in page
    real = CheckResult(check="heading", passed=True, evidence="Order confirmed")
    fake = CheckResult(check="refund", passed=True, evidence="Refund issued")
    assert ungrounded([real, fake], page) == ["Refund issued"]
