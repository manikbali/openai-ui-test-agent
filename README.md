# OpenAI UI Test Agent

Agentic UI testing with the **OpenAI Agents SDK** and Microsoft's **Playwright MCP** server.
Write tests in plain language; an agent drives a real browser, returns a structured verdict for
every check, and an independent **grounding check** catches verdicts that quote text the page
never showed.

```text
suites/*.yaml ──► Runner ──► OpenAI Agents SDK agent ──MCP (stdio)──► Playwright MCP ──► Chrome / Edge
                    │              │  structured TestVerdict (Pydantic)
                    │              ▼
                    └──► runner's own page snapshot ──► grounding check ──► report.md · junit.xml · results.json
```

## Why it is built this way

| Concern | Approach |
| --- | --- |
| Reliable browser control | Playwright MCP gives the model accessibility-tree snapshots and element refs, not screenshots or guessed selectors |
| Machine-readable results | The agent must return a Pydantic `TestVerdict` (status, per-check pass/fail, evidence) |
| Hallucinated passes | After each test the runner takes its own snapshot and verifies every evidence quote. A "passed" check whose evidence is not on the page is turned into a failure |
| Test isolation | Fresh MCP server and in-memory browser profile per test (`--isolated`) |
| CI | JUnit XML for any CI system; non-zero exit code when a test fails; GitHub Actions workflow included |
| Model choice | One setting switches between the **OpenAI API**, **Azure OpenAI** and **LiteLLM** (any gateway or model behind it) |

## Quick start

Requires Python 3.10+, Node.js 18+ and Chrome or Edge.

```bash
pip install -r requirements.txt
cp .env.example .env        # add OPENAI_API_KEY, or Azure / LiteLLM settings
python -m ui_tester run suites/demo_suite.yaml            # headless
python -m ui_tester run suites/demo_suite.yaml --headed --tag auth
python -m ui_tester chat --headed                          # interactive browser agent
```

Reports are written to `reports/`: `report.md` (human-readable), `junit.xml` (CI) and
`results.json` (full verdicts, evidence, tool-call counts and timings).

## Writing tests

```yaml
- id: TC-003
  name: Login with valid demo credentials
  url: https://the-internet.herokuapp.com/login
  tags: [regression, auth]
  steps:
    - Enter "tomsmith" as the username.
    - Enter "SuperSecretPassword!" as the password.
    - Click the Login button.
  expected:
    - A message says "You logged into a secure area!".
    - A Logout button or link is visible.
```

`suites/demo_suite.yaml` has smoke, form and negative tests against public demo sites.

## Model providers

| `MODEL_PROVIDER` | `OPENAI_MODEL` | Also set |
| --- | --- | --- |
| `openai` (default) | model name, or empty for the SDK default | `OPENAI_API_KEY` |
| `azure` | Azure deployment name | `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_API_VERSION` |
| `litellm` | LiteLLM string, e.g. `azure/<deployment>` or `openai/<model>` | `LITELLM_BASE_URL` and `LITELLM_API_KEY` if you use a LiteLLM proxy |

The OpenAI provider uses the Responses API; Azure uses Chat Completions through `AsyncAzureOpenAI`.
Tracing to the OpenAI dashboard is off unless `OPENAI_TRACING=true`.

## Tests

```bash
pytest -q                                   # offline unit tests, no API key
RUN_LIVE_MCP=1 pytest -q                    # + live Playwright MCP and full agent-loop tests
```

The live tests start the real Playwright MCP server and browser. The agent-loop test replaces the
LLM with a scripted model, so the whole pipeline (MCP tool calls, structured output, runner
snapshot, grounding check) is exercised in CI without an API key, including a case where a
hallucinated "pass" is caught.

## Project layout

```text
ui_tester/
  agent.py      Agents SDK agents + Playwright MCP server (stdio)
  providers.py  OpenAI / Azure OpenAI / LiteLLM model selection
  runner.py     suite loading, per-test isolation, grounding enforcement
  grounding.py  evidence verification against the runner's own snapshot
  report.py     Markdown, JUnit XML and JSON reports
  cli.py        `run` and `chat` commands
suites/         YAML test suites
tests/          unit and live tests
legacy/         original Google ADK + Gemini prototype
```

## Migration from the ADK prototype

The first version (in `legacy/adk_gemini`, May 2025) used Google ADK with Gemini 2.0 Flash and
reached Playwright MCP over SSE through `mcp-proxy`. This version:

- moves to the OpenAI Agents SDK, with OpenAI, Azure OpenAI and LiteLLM providers;
- launches Playwright MCP directly over stdio, so no proxy or second terminal is needed;
- turns a chat-only browser agent into a test runner with YAML suites, structured verdicts,
  a grounding check against hallucinated results, and CI-ready reports;
- adds unit tests, live browser tests and a GitHub Actions workflow.

## License

MIT
