"""Full agent loop with a scripted model: Agents SDK runner + real Playwright MCP + real browser.

The scripted model stands in for the LLM so the whole pipeline (tool calls through MCP,
structured TestVerdict output, runner snapshot, grounding check, reports) runs without an API key.
Runs only with RUN_LIVE_MCP=1.
"""

import asyncio
import json
import os
import re
import threading
from functools import partial
from http.server import HTTPServer, SimpleHTTPRequestHandler

import pytest
from agents.items import ModelResponse
from agents.models.interface import Model
from agents.usage import Usage
from openai.types.responses import ResponseFunctionToolCall, ResponseOutputMessage, ResponseOutputText

import ui_tester.agent as agent_mod
from ui_tester.config import Settings
from ui_tester.models import TestCase
from ui_tester.runner import run_test

pytestmark = pytest.mark.skipif(os.getenv("RUN_LIVE_MCP") != "1", reason="set RUN_LIVE_MCP=1 to run")

HTML = """<html><body><h1>Checkout</h1>
<button onclick="document.getElementById('m').textContent='Payment accepted'">Pay now</button>
<p id="m"></p></body></html>"""


class ScriptedModel(Model):
    """Navigate, snapshot, click the button, snapshot, then return a verdict."""

    def __init__(self, url, verdict):
        self.url, self.verdict, self.step = url, verdict, 0

    def _call(self, name, args):
        self.step += 1
        return ResponseFunctionToolCall(type="function_call", id=f"fc_{self.step}", call_id=f"call_{self.step}", name=name, arguments=json.dumps(args))

    async def get_response(self, system_instructions, input, *args, **kwargs):
        if self.step == 0:
            out = self._call("browser_navigate", {"url": self.url})
        elif self.step == 1:
            out = self._call("browser_snapshot", {})
        elif self.step == 2:
            # Find the button ref in the last snapshot the tool returned.
            ref = re.search(r'Pay now\W+\[ref=(\w+)\]', json.dumps(input)).group(1)
            out = self._call("browser_click", {"element": "Pay now button", "target": ref})
        else:
            out = ResponseOutputMessage(
                type="message", id="msg", role="assistant", status="completed",
                content=[ResponseOutputText(type="output_text", text=json.dumps(self.verdict), annotations=[])],
            )
        return ModelResponse(output=[out], usage=Usage(), response_id=None)

    async def stream_response(self, *a, **k):  # pragma: no cover
        raise NotImplementedError


@pytest.fixture
def page_url(tmp_path):
    (tmp_path / "index.html").write_text(HTML)
    httpd = HTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(tmp_path)))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}/index.html"
    httpd.shutdown()


def _run(monkeypatch, url, verdict):
    monkeypatch.setattr(agent_mod, "build_model", lambda settings: ScriptedModel(url, verdict))
    test = TestCase(id="T1", name="Pay", url=url, steps=["Click Pay now"], expected=["Payment accepted is shown"])
    return asyncio.run(run_test(test, Settings()))


def test_grounded_pass(monkeypatch, page_url):
    verdict = {"status": "passed", "summary": "Paid.", "final_url": page_url,
               "checks": [{"check": "Payment accepted is shown", "passed": True, "evidence": "Payment accepted"}]}
    r = _run(monkeypatch, page_url, verdict)
    assert r.error == "", r.error
    assert r.status == "passed" and r.tool_calls == 3 and r.ungrounded_evidence == []


def test_hallucinated_pass_is_caught(monkeypatch, page_url):
    verdict = {"status": "passed", "summary": "Paid.", "final_url": page_url,
               "checks": [{"check": "Payment accepted is shown", "passed": True, "evidence": "Receipt emailed to you"}]}
    r = _run(monkeypatch, page_url, verdict)
    assert r.status == "failed" and r.ungrounded_evidence == ["Receipt emailed to you"]
