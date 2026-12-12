"""Offline unit tests: suite loading, grounding check, providers and reports. No API key needed."""

from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

from ui_tester.config import Settings
from ui_tester.grounding import normalize, ungrounded
from ui_tester.models import CheckResult, TestResult, TestVerdict
from ui_tester.report import to_junit, to_markdown
from ui_tester.runner import apply_grounding, load_suite, select

SUITE = Path(__file__).parent.parent / "suites" / "demo_suite.yaml"
PAGE = """- heading "Example Domain" [level=1]
- paragraph: This domain is for use in documentation examples.
- link "Learn more" [ref=e6]"""


def test_suite_loads_and_filters():
    suite = load_suite(SUITE)
    assert len(suite.tests) == 4
    assert [t.id for t in select(suite, tags=["negative"])] == ["TC-004"]
    assert [t.id for t in select(suite, ids=["TC-002"])] == ["TC-002"]


def test_grounded_evidence_passes():
    checks = [CheckResult(check="heading", passed=True, evidence='"Example   Domain"')]
    assert ungrounded(checks, PAGE) == []


def test_hallucinated_evidence_is_flagged_and_downgraded():
    verdict = TestVerdict(
        status="passed",
        summary="ok",
        checks=[
            CheckResult(check="heading", passed=True, evidence="Example Domain"),
            CheckResult(check="banner", passed=True, evidence="Welcome back, admin"),
        ],
    )
    status, missing = apply_grounding(verdict, PAGE)
    assert status == "failed"
    assert missing == ["Welcome back, admin"]


def test_failed_checks_are_not_grounding_checked():
    checks = [CheckResult(check="banner", passed=False, evidence="")]
    assert ungrounded(checks, PAGE) == []


def test_normalize():
    assert normalize("  A\n  b\tC ") == "a b c"


def test_settings_validation(monkeypatch):
    monkeypatch.setenv("MODEL_PROVIDER", "azure")
    monkeypatch.delenv("AZURE_OPENAI_ENDPOINT", raising=False)
    with pytest.raises(ValueError):
        Settings().validate()
    monkeypatch.setenv("MODEL_PROVIDER", "bogus")
    with pytest.raises(ValueError):
        Settings().validate()


def test_playwright_args(monkeypatch):
    monkeypatch.setenv("PW_HEADLESS", "false")
    monkeypatch.setenv("PW_EXECUTABLE_PATH", "/opt/chrome")
    args = Settings().playwright_args()
    assert "--headless" not in args
    assert args[-2:] == ["--executable-path", "/opt/chrome"]


def test_providers(monkeypatch):
    from agents import OpenAIChatCompletionsModel
    from agents.extensions.models.litellm_model import LitellmModel

    from ui_tester.providers import build_model

    monkeypatch.setenv("MODEL_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_MODEL", "")
    assert build_model(Settings()) is None  # SDK default model

    monkeypatch.setenv("MODEL_PROVIDER", "azure")
    monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", "https://example.openai.azure.com")
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "test")
    monkeypatch.setenv("OPENAI_MODEL", "my-deployment")
    assert isinstance(build_model(Settings()), OpenAIChatCompletionsModel)

    monkeypatch.setenv("MODEL_PROVIDER", "litellm")
    monkeypatch.setenv("OPENAI_MODEL", "openai/some-model")
    assert isinstance(build_model(Settings()), LitellmModel)


def test_reports():
    suite = load_suite(SUITE)
    t = suite.tests[0]
    results = [
        TestResult(test=t, status="passed", summary="ok", checks=[CheckResult(check=c, passed=True, evidence="x") for c in t.expected], duration_s=3.2, tool_calls=4),
        TestResult(test=suite.tests[3], status="failed", summary="bad", checks=[CheckResult(check="msg", passed=False, evidence="")], ungrounded_evidence=["ghost"]),
        TestResult(test=suite.tests[2], status="error", summary="x", error="TimeoutError: boom"),
    ]
    md = to_markdown(suite, results, "openai:test")
    assert "1 passed, 1 failed, 0 blocked, 1 errors" in md and '"ghost"' in md
    root = ET.fromstring(to_junit(suite, results))
    assert root.get("tests") == "3" and root.get("failures") == "1" and root.get("errors") == "1"
