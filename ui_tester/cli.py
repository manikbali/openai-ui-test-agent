"""Command line: `python -m ui_tester run <suite.yaml>` or `python -m ui_tester chat`."""

from __future__ import annotations

import argparse
import asyncio
import sys

from agents import Runner

from .agent import build_chat_agent, playwright_server
from .config import Settings
from .report import ICONS, write_reports
from .runner import load_suite, run_suite, select


def _model_label(s: Settings) -> str:
    return f"{s.provider}:{s.model or 'SDK default'}"


async def _run(args) -> int:
    settings = Settings()
    if args.headed:
        settings.headless = False
    settings.validate()
    suite = load_suite(args.suite)
    tests = select(suite, args.tag, args.id)
    if not tests:
        print("No tests match the filters.")
        return 2
    print(f"Running {len(tests)} test(s) from '{suite.name}' with {_model_label(settings)}\n")

    def show(r):
        print(f"[{ICONS[r.status]:7}] {r.test.id}: {r.test.name} ({r.duration_s}s, {r.tool_calls} tool calls)")
        if r.ungrounded_evidence:
            print(f"          grounding check flagged {len(r.ungrounded_evidence)} quote(s)")
        if r.error:
            print(f"          {r.error}")

    results = await run_suite(suite, settings, tests, on_result=show)
    paths = write_reports(suite, results, args.out, _model_label(settings))
    print("\nReports: " + ", ".join(str(p) for p in paths))
    return 0 if all(r.status == "passed" for r in results) else 1


async def _chat(args) -> int:
    settings = Settings()
    if args.headed:
        settings.headless = False
    settings.validate()
    async with playwright_server(settings) as server:
        agent = build_chat_agent(settings, server)
        history = []
        print("Browser agent ready. Type a request, or 'exit' to quit.")
        while True:
            try:
                text = input("\nyou> ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if text.lower() in {"exit", "quit"}:
                break
            if not text:
                continue
            result = await Runner.run(agent, history + [{"role": "user", "content": text}], max_turns=settings.max_turns)
            history = result.to_input_list()
            print(f"\nagent> {result.final_output}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="ui_tester", description="Agentic UI testing with the OpenAI Agents SDK and Playwright MCP")
    sub = p.add_subparsers(dest="cmd", required=True)

    run = sub.add_parser("run", help="Run a YAML test suite")
    run.add_argument("suite")
    run.add_argument("--tag", action="append", help="Only tests with this tag (repeatable)")
    run.add_argument("--id", action="append", help="Only this test id (repeatable)")
    run.add_argument("--out", default="reports", help="Folder for report.md, junit.xml and results.json")
    run.add_argument("--headed", action="store_true", help="Show the browser window")

    chat = sub.add_parser("chat", help="Interactive browser agent")
    chat.add_argument("--headed", action="store_true", help="Show the browser window")

    args = p.parse_args(argv)
    return asyncio.run(_run(args) if args.cmd == "run" else _chat(args))


if __name__ == "__main__":
    sys.exit(main())
