"""Write test results as Markdown, JUnit XML (for CI) and JSON."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree as ET

from .models import Suite, TestResult

ICONS = {"passed": "PASS", "failed": "FAIL", "blocked": "BLOCKED", "error": "ERROR"}


def counts(results: list[TestResult]) -> dict[str, int]:
    c = {k: 0 for k in ICONS}
    for r in results:
        c[r.status] += 1
    return c


def to_markdown(suite: Suite, results: list[TestResult], model_label: str) -> str:
    c = counts(results)
    when = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        f"# UI test report: {suite.name}",
        "",
        f"Run {when} · model: {model_label} · {len(results)} tests · "
        f"{c['passed']} passed, {c['failed']} failed, {c['blocked']} blocked, {c['error']} errors",
        "",
        "| Test | Result | Checks passed | Tool calls | Time (s) |",
        "| --- | --- | --- | --- | --- |",
    ]
    for r in results:
        ok = sum(ch.passed for ch in r.checks)
        lines.append(f"| {r.test.id}: {r.test.name} | {ICONS[r.status]} | {ok}/{len(r.test.expected)} | {r.tool_calls} | {r.duration_s} |")
    for r in results:
        lines += ["", f"## {r.test.id}: {r.test.name} ({ICONS[r.status]})", "", r.summary]
        if r.error:
            lines += ["", f"Error: `{r.error}`"]
        for ch in r.checks:
            mark = "x" if ch.passed else " "
            ev = f" (evidence: \"{ch.evidence}\")" if ch.evidence else ""
            lines.append(f"- [{mark}] {ch.check}{ev}")
        if r.ungrounded_evidence:
            lines += ["", "Ungrounded evidence (not found on the final page):"]
            lines += [f"- \"{q}\"" for q in r.ungrounded_evidence]
    return "\n".join(lines) + "\n"


def to_junit(suite: Suite, results: list[TestResult]) -> str:
    c = counts(results)
    root = ET.Element(
        "testsuite",
        name=suite.name,
        tests=str(len(results)),
        failures=str(c["failed"]),
        errors=str(c["error"] + c["blocked"]),
        time=str(round(sum(r.duration_s for r in results), 1)),
    )
    for r in results:
        case = ET.SubElement(root, "testcase", classname=suite.name, name=f"{r.test.id}: {r.test.name}", time=str(r.duration_s))
        if r.status == "failed":
            ET.SubElement(case, "failure", message=r.summary).text = "\n".join(
                f"{'PASS' if ch.passed else 'FAIL'}: {ch.check}" for ch in r.checks
            )
        elif r.status in ("blocked", "error"):
            ET.SubElement(case, "error", message=r.error or r.summary)
    ET.indent(root)
    return ET.tostring(root, encoding="unicode", xml_declaration=True)


def write_reports(suite: Suite, results: list[TestResult], out_dir: str | Path, model_label: str) -> list[Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = [out / "report.md", out / "junit.xml", out / "results.json"]
    paths[0].write_text(to_markdown(suite, results, model_label), encoding="utf-8")
    paths[1].write_text(to_junit(suite, results), encoding="utf-8")
    paths[2].write_text(json.dumps([r.model_dump() for r in results], indent=2), encoding="utf-8")
    return paths
