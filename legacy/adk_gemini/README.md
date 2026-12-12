# Original prototype: Google ADK + Gemini (May 2025)

This is the first version of the agent, kept for comparison. It used Google's Agent Development Kit
(`google-adk` 0.2.0) with `gemini-2.0-flash`, and reached the Playwright MCP server over SSE through
`mcp-proxy`:

```bash
# terminal 1
mcp-proxy --sse-port 3333 -- npx @playwright/mcp
# terminal 2 (from the folder above mcp_agent/, with GOOGLE_API_KEY set in mcp_agent/.env)
adk web
```

It was an interactive browser agent with no test suites, verdicts or reports. The OpenAI version in
the repository root replaces it. See "Migration from the ADK prototype" in the main README.
