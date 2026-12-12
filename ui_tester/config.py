"""Runtime configuration, read from environment variables (and an optional .env file)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

try:  # python-dotenv is optional
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover
    pass

PROVIDERS = ("openai", "azure", "litellm")


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass
class Settings:
    """Settings for the model provider and the Playwright MCP browser."""

    # Model provider: "openai" (OpenAI API), "azure" (Azure OpenAI) or "litellm" (any LiteLLM route).
    provider: str = field(default_factory=lambda: os.getenv("MODEL_PROVIDER", "openai").lower())
    # Model or Azure deployment name. Empty means the OpenAI Agents SDK default model.
    model: str = field(default_factory=lambda: os.getenv("OPENAI_MODEL", ""))

    # Azure OpenAI
    azure_endpoint: str = field(default_factory=lambda: os.getenv("AZURE_OPENAI_ENDPOINT", ""))
    azure_api_version: str = field(default_factory=lambda: os.getenv("AZURE_OPENAI_API_VERSION", "2024-10-21"))

    # LiteLLM (model string such as "openai/<model>" or "azure/<deployment>", optional proxy URL)
    litellm_base_url: str = field(default_factory=lambda: os.getenv("LITELLM_BASE_URL", ""))

    # Browser driven by Playwright MCP
    browser: str = field(default_factory=lambda: os.getenv("PW_BROWSER", "chrome"))  # chrome | msedge | firefox | webkit
    headless: bool = field(default_factory=lambda: _env_bool("PW_HEADLESS", True))
    executable_path: str = field(default_factory=lambda: os.getenv("PW_EXECUTABLE_PATH", ""))
    playwright_mcp_package: str = field(default_factory=lambda: os.getenv("PLAYWRIGHT_MCP_PACKAGE", "@playwright/mcp@latest"))

    max_turns: int = field(default_factory=lambda: int(os.getenv("MAX_TURNS", "30")))
    tracing: bool = field(default_factory=lambda: _env_bool("OPENAI_TRACING", False))

    def validate(self) -> None:
        if self.provider not in PROVIDERS:
            raise ValueError(f"MODEL_PROVIDER must be one of {PROVIDERS}, got {self.provider!r}")
        if self.provider == "azure":
            missing = [n for n, v in (("AZURE_OPENAI_ENDPOINT", self.azure_endpoint), ("OPENAI_MODEL (deployment name)", self.model)) if not v]
            if missing:
                raise ValueError("Azure OpenAI needs: " + ", ".join(missing))
        if self.provider == "litellm" and not self.model:
            raise ValueError("LiteLLM needs OPENAI_MODEL set to a LiteLLM model string, e.g. 'openai/<model>' or 'azure/<deployment>'")

    def playwright_args(self) -> list[str]:
        """Command-line arguments for the Playwright MCP server."""
        args = ["-y", self.playwright_mcp_package, "--browser", self.browser, "--isolated"]
        if self.headless:
            args.append("--headless")
        if self.executable_path:
            args += ["--executable-path", self.executable_path]
        return args
