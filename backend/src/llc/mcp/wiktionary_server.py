"""Wiktionary MCP server.

Exposes vocabulary lookups against the English Wiktionary REST API,
which contains entries for many languages including Spanish and French.
The active language is selected per-call via the `lang_code` argument.

Run standalone for testing:
    PYTHONPATH=src uv run python -m llc.mcp.wiktionary_server

Agents reach this server over MCP stdio (see llc.mcp.client).
"""

from __future__ import annotations

import re
from typing import Any

import httpx
from mcp.server.fastmcp import FastMCP

WIKTIONARY_API = "https://en.wiktionary.org/api/rest_v1/page/definition"
USER_AGENT = "language-learning-companion/0.1 (capstone; educational use)"
TIMEOUT_S = 10.0
MAX_DEFINITIONS = 4
MAX_EXAMPLES = 2

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WIKILINK_RE = re.compile(r"\[\[([^\]|]+\|)?([^\]]+)\]\]")


mcp = FastMCP("wiktionary")


def _clean(text: str) -> str:
    text = _WIKILINK_RE.sub(lambda m: m.group(2), text)
    text = _HTML_TAG_RE.sub("", text)
    return text.replace("&quot;", '"').strip()


@mcp.tool()
async def lookup_word(word: str, lang_code: str = "es") -> dict[str, Any]:
    """Look up a word in Wiktionary.

    Returns part of speech, short definitions, and example sentences for
    the requested language. Default: Spanish ('es').

    Args:
        word: The word to look up (lowercase is best).
        lang_code: ISO 639-1 code (e.g. 'es' for Spanish, 'fr' for French).
    """
    url = f"{WIKTIONARY_API}/{word.strip().lower()}"
    async with httpx.AsyncClient(timeout=TIMEOUT_S) as client:
        try:
            response = await client.get(url, headers={"User-Agent": USER_AGENT})
        except httpx.HTTPError as e:
            return {"word": word, "language": lang_code, "entries": [], "error": str(e)}

    if response.status_code == 404:
        return {"word": word, "language": lang_code, "entries": []}
    if response.status_code != 200:
        return {
            "word": word,
            "language": lang_code,
            "entries": [],
            "error": f"HTTP {response.status_code}",
        }

    data = response.json()
    raw_entries = data.get(lang_code, [])
    entries: list[dict[str, Any]] = []
    for entry in raw_entries:
        pos = entry.get("partOfSpeech", "")
        defs = []
        for d in (entry.get("definitions") or [])[:MAX_DEFINITIONS]:
            definition = _clean(d.get("definition", ""))
            if not definition:
                continue
            examples = [_clean(ex) for ex in (d.get("examples") or [])[:MAX_EXAMPLES]]
            defs.append({"definition": definition, "examples": [e for e in examples if e]})
        if defs:
            entries.append({"part_of_speech": pos, "definitions": defs})

    return {"word": word, "language": lang_code, "entries": entries}


if __name__ == "__main__":
    mcp.run()
