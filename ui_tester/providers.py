"""Model provider selection: OpenAI API, Azure OpenAI, or any model routed through LiteLLM."""

from __future__ import annotations

import os

from agents import OpenAIChatCompletionsModel, set_tracing_disabled

from .config import Settings


def build_model(settings: Settings):
    """Return the `model` argument for an Agent.

    - openai : the model name (or None to use the OpenAI Agents SDK default), via the Responses API.
    - azure  : an OpenAIChatCompletionsModel bound to an AsyncAzureOpenAI client (model = deployment name).
    - litellm: a LitellmModel, so the same agent can run behind a LiteLLM gateway.
    """
    settings.validate()
    set_tracing_disabled(not settings.tracing)

    if settings.provider == "openai":
        return settings.model or None

    if settings.provider == "azure":
        from openai import AsyncAzureOpenAI

        client = AsyncAzureOpenAI(
            api_key=os.getenv("AZURE_OPENAI_API_KEY"),
            azure_endpoint=settings.azure_endpoint,
            api_version=settings.azure_api_version,
        )
        return OpenAIChatCompletionsModel(model=settings.model, openai_client=client)

    # litellm
    from agents.extensions.models.litellm_model import LitellmModel

    return LitellmModel(
        model=settings.model,
        base_url=settings.litellm_base_url or None,
        api_key=os.getenv("LITELLM_API_KEY") or None,
    )
