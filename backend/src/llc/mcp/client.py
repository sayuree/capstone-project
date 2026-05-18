"""Async MCP client for the Wiktionary server.

Used as a long-lived context manager from the API lifespan — opens one stdio
subprocess at startup, queries it across requests, closes on shutdown.

    async with WiktionaryClient() as wiki:
        defs = await wiki.lookup_words(["ser", "estar"])
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from contextlib import AsyncExitStack
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

LOOKUP_TOOL = "lookup_word"


class WiktionaryClient:
    def __init__(self, *, lang_code: str = "es") -> None:
        self.lang_code = lang_code  # default if not specified per-lookup
        self._session: ClientSession | None = None
        self._exit_stack: AsyncExitStack | None = None
        self._lock = asyncio.Lock()

    async def __aenter__(self) -> "WiktionaryClient":
        env = {**os.environ, "PYTHONPATH": "src"}
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "llc.mcp.wiktionary_server"],
            env=env,
        )
        self._exit_stack = AsyncExitStack()
        read, write = await self._exit_stack.enter_async_context(stdio_client(params))
        self._session = await self._exit_stack.enter_async_context(ClientSession(read, write))
        await self._session.initialize()
        return self

    async def __aexit__(self, *exc) -> None:
        if self._exit_stack is not None:
            await self._exit_stack.aclose()
        self._session = None
        self._exit_stack = None

    async def lookup_word(self, word: str, lang_code: str | None = None) -> dict[str, Any]:
        if self._session is None:
            raise RuntimeError("WiktionaryClient must be used as an async context manager")
        code = lang_code or self.lang_code
        async with self._lock:
            result = await self._session.call_tool(
                LOOKUP_TOOL, {"word": word, "lang_code": code}
            )
        return _parse_tool_result(result, fallback={"word": word, "entries": []})

    async def lookup_words(
        self, words: list[str], lang_code: str | None = None
    ) -> dict[str, dict[str, Any]]:
        """Look up multiple words. Returns {word: result}."""
        if not words:
            return {}
        out: dict[str, dict[str, Any]] = {}
        for w in words:
            try:
                out[w] = await self.lookup_word(w, lang_code=lang_code)
            except Exception as e:
                out[w] = {"word": w, "entries": [], "error": str(e)}
        return out


def _parse_tool_result(result: Any, *, fallback: dict[str, Any]) -> dict[str, Any]:
    content = getattr(result, "content", None) or []
    for item in content:
        text = getattr(item, "text", None)
        if text:
            try:
                return json.loads(text)
            except json.JSONDecodeError:
                continue
    return fallback
