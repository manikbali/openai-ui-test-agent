"""Data models for test suites, agent verdicts and results."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class TestCase(BaseModel):
    """One UI test written in plain language."""

    __test__ = False  # not a pytest class

    id: str
    name: str
    url: str
    steps: list[str] = Field(min_length=1)
    expected: list[str] = Field(min_length=1, description="Checks the page must satisfy after the steps")
    tags: list[str] = Field(default_factory=list)


class Suite(BaseModel):
    name: str
    description: str = ""
    tests: list[TestCase] = Field(min_length=1)


class CheckResult(BaseModel):
    """The agent's verdict on one expected check."""

    check: str
    passed: bool
    evidence: str = Field(description="Exact text copied from the final page snapshot that supports the verdict; empty if none")


class TestVerdict(BaseModel):
    """Structured output the agent must return for each test."""

    __test__ = False  # not a pytest class

    status: Literal["passed", "failed", "blocked"]
    summary: str
    checks: list[CheckResult]
    final_url: str = ""


class TestResult(BaseModel):
    """Verdict plus what the runner measured and verified."""

    __test__ = False  # not a pytest class

    test: TestCase
    status: Literal["passed", "failed", "blocked", "error"]
    summary: str
    checks: list[CheckResult] = Field(default_factory=list)
    ungrounded_evidence: list[str] = Field(
        default_factory=list,
        description="Evidence quotes the agent gave that were NOT found on the final page (possible hallucination)",
    )
    final_url: str = ""
    duration_s: float = 0.0
    tool_calls: int = 0
    error: str = ""
