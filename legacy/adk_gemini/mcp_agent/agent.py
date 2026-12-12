from contextlib import AsyncExitStack
from google.adk.agents import Agent
from google.adk.tools.mcp_tool.mcp_toolset import MCPToolset, SseServerParams

async def get_root_agent():
    exit_stack = AsyncExitStack()

    tools, _ = await MCPToolset.from_server(
        connection_params=SseServerParams(
            url="http://127.0.0.1:3333/sse",  # or host.docker.internal if using Docker
            env={
                "BROWSER_EXECUTABLE_PATH": "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
                "HEADLESS": "false"
            }
        ),
        async_exit_stack=exit_stack
    )

    print("✅ Loaded MCP tools:")
    for tool in tools:
        print("-", tool.name)

    return Agent(
        name="browser_agent",
        model="gemini-2.0-flash",
        instruction="Use the browser to interact with websites using available MCP tools.",
        tools=tools,
    ), exit_stack

root_agent = get_root_agent()
