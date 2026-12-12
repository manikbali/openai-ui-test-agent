"""Load YAML suites and run each test with a fresh, isolated browser."""

from __future__ import annotations

import time
from pathlib import Path

import yaml
from agents import Runner
from agents.items import ToolCallItem

from .agent import build_tester_agent, playwright_server, test_prompt
from .config import Settings
from .grounding import snapshot_text, ungrounded
from .models import Suite, TestCase, TestResult, TestVerdict


def load_suite(path: str | Path) -> Suite:
    with open(path, encoding="utf-8") as f:
        return Suite.model_validate(yaml.safe_load(f))


def select(suite: Suite, tags: list[str] | None = None, ids: list[str] | None = None) -> list[TestCase]:
    tests = suite.tests
    if tags:
        tests = [t for t in tests if set(tags) & set(t.tags)]
    if ids:
        tests = [t for t in tests if t.id in ids]
    return tests


def apply_grounding(verdict: TestVerdict, page_text: str) -> tuple[str, list[str]]:
    """Return the final status and the ungrounded quotes."""
    missing = ungrounded(verdict.checks, page_text)
    status = verdict.status
    if missing and status == "passed":
        status = "failed"
    return status, missing


async def run_test(test: TestCase, settings: Settings) -> TestResult:
    start = time.perf_counter()
    try:
        async with playwright_server(settings) as server:
            agent = build_tester_agent(settings, server)
            result = await Runner.run(agent, test_prompt(test), max_turns=settings.max_turns)
            verdict: TestVerdict = result.final_output
            tool_calls = sum(isinstance(i, ToolCallItem) for i in result.new_items)

            # Independent snapshot of the final page, taken by the runner, not the model.
            page_text = snapshot_text(await server.call_tool("browser_snapshot", {}))
            status, missing = apply_grounding(verdict, page_text)
            summary = verdict.summary
            if missing:
                summary += f" [Grounding check: {len(missing)} evidence quote(s) not found on the final page.]"

            return TestResult(
                test=test,
                status=status,
                summary=summary,
                checks=verdict.checks,
                ungrounded_evidence=missing,
                final_url=verdict.final_url,
                duration_s=round(time.perf_counter() - start, 1),
                tool_calls=tool_calls,
            )
    except Exception as exc:  # report and keep going with the rest of the suite
        return TestResult(
            test=test,
            status="error",
            summary="The test could not be run.",
            duration_s=round(time.perf_counter() - start, 1),
            error=f"{type(exc).__name__}: {exc}",
        )


async def run_suite(suite: Suite, settings: Settings, tests: list[TestCase] | None = None, on_result=None) -> list[TestResult]:
    results = []
    for test in tests or suite.tests:
        result = await run_test(test, settings)
        results.append(result)
        if on_result:
            on_result(result)
    return results
