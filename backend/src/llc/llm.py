"""Provider-agnostic LLM factory.

Reads `settings.llm_provider` and returns a LangChain `BaseChatModel`
with consistent behavior across Gemini and Claude:
- temperature + max_tokens passthrough
- `.with_structured_output(schema)` works on both (used by the Quiz agent)
"""

from __future__ import annotations

from llc.config import settings


def make_llm(*, temperature: float = 0.4, max_tokens: int = 1500):
    provider = settings.llm_provider.lower()

    if provider == "gemini":
        if not settings.google_api_key:
            raise RuntimeError(
                "GOOGLE_API_KEY is required when LLM_PROVIDER=gemini. "
                "Get one free at https://aistudio.google.com/apikey"
            )
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(
            model=settings.gemini_model,
            google_api_key=settings.google_api_key,
            temperature=temperature,
            max_output_tokens=max_tokens,
        )

    if provider == "anthropic":
        if not settings.anthropic_api_key:
            raise RuntimeError(
                "ANTHROPIC_API_KEY is required when LLM_PROVIDER=anthropic"
            )
        from langchain_anthropic import ChatAnthropic

        return ChatAnthropic(
            model=settings.agent_model,
            api_key=settings.anthropic_api_key,
            temperature=temperature,
            max_tokens=max_tokens,
        )

    raise ValueError(
        f"Unknown LLM_PROVIDER={settings.llm_provider!r}. "
        "Expected 'gemini' or 'anthropic'."
    )
