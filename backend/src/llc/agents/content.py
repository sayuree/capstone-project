"""Content agent.

LangGraph node responsible for generating a CEFR-appropriate, RAG-grounded
lesson in the learner's target language (Spanish or French) for their current
topic. When an `mcp_lookup` callable is provided, the agent also calls the
Wiktionary MCP server to enrich the lesson with dictionary entries for the
topic's key terms (with the target language passed through as `lang_code`).

Reads from LearnerState: current_topic, cefr_level, target_language
Writes to LearnerState: lesson_content, retrieved_docs, messages
"""

from __future__ import annotations

import re
import sys
from typing import Any, Awaitable, Callable, Protocol

from llc.rag.retriever import retrieve as default_retrieve
from llc.state import LearnerState, RetrievedDoc

LANGUAGE_NAMES = {"es": "Spanish", "fr": "French"}


SYSTEM_PROMPT = """\
You are an expert {language_name} tutor for a learner at CEFR level {level}.
Generate one short, focused lesson on the requested topic.

GROUNDING RULES — non-negotiable:
- Base every grammar claim and every example on the provided passages.
- Cite the passages inline as [#1], [#2], etc.
- If dictionary entries are provided, you MAY use them for accurate definitions,
  but still cite [#N] passages for any example sentences.
- If the passages do not cover the topic, say so explicitly and pivot to the
  closest related material that IS in the passages. NEVER invent grammar
  rules, conjugations, or example sentences from outside the provided context.

STYLE — match {level}:
- Use vocabulary and grammar appropriate for level {level}.
- Keep the lesson under 220 words.
- Always pair {language_name} with English so the learner can self-check.

OUTPUT FORMAT (Markdown):
## {{Topic title}}

**Concept.** One-sentence framing.

**Explanation.** 2–3 sentences with [#N] citations.

**Examples**
- *{language_name} sentence* [#N] — English gloss
- *{language_name} sentence* [#N] — English gloss

**Vocabulary** (only if dictionary entries were provided)
- *word* — short gloss

**Try it.** One short practice prompt the learner can answer."""


# Includes Spanish (á é í ó ú ü ñ) and French (à â ç è ê ë î ï ô œ ù û ÿ) letters
# so key-term extraction works for topics like "être vs avoir" or "año nuevo".
_KEY_WORD_RE = re.compile(r"[a-zàâçèéêëîïôœùûüÿáíóúñ]{3,}", re.IGNORECASE)

# English particles that appear in topic labels in every language. The regex
# requires {3,} so 2-letter words (de, le, et, vs, …) are pre-filtered.
_SHARED_STOP_WORDS: set[str] = {"the", "and", "for", "with"}

# Per-language stopwords. Core concept verbs the learner studies (ser/estar,
# être/avoir) are intentionally NOT stopworded — we want them looked up.
_STOP_WORDS_BY_LANG: dict[str, set[str]] = {
    "es": _SHARED_STOP_WORDS | {
        "que", "del", "los", "las", "una", "uno",
        "como", "para", "por", "con",
    },
    "fr": _SHARED_STOP_WORDS | {
        "que", "qui", "les", "des", "une",
        "dans", "pour", "par", "avec", "sur",
        "son", "ses", "leur", "leurs",
    },
}


def _extract_key_terms(topic: str, limit: int = 4, *, language: str = "es") -> list[str]:
    stopwords = _STOP_WORDS_BY_LANG.get(language, _SHARED_STOP_WORDS)
    seen: list[str] = []
    for w in _KEY_WORD_RE.findall(topic.lower()):
        if w in stopwords or w in seen:
            continue
        seen.append(w)
        if len(seen) >= limit:
            break
    return seen


def _format_vocab_block(vocab: dict[str, dict[str, Any]]) -> str:
    if not vocab:
        return ""
    blocks: list[str] = []
    for word, entry in vocab.items():
        entries = entry.get("entries", [])
        if not entries:
            continue
        lines = [f"### {word}"]
        for ent in entries[:1]:  # one POS is enough for prompt size
            pos = ent.get("part_of_speech", "")
            lines.append(f"({pos})" if pos else "")
            for d in ent.get("definitions", [])[:3]:
                defn = d.get("definition", "").strip()
                if defn:
                    lines.append(f"- {defn}")
                for ex in d.get("examples", [])[:1]:
                    if ex:
                        lines.append(f"  · ex: {ex}")
        blocks.append("\n".join(line for line in lines if line))
    if not blocks:
        return ""
    return "\n\nDictionary entries (from Wiktionary MCP):\n" + "\n\n".join(blocks)


def _build_user_message(
    topic: str,
    level: str,
    docs: list[RetrievedDoc],
    vocab: dict[str, dict[str, Any]],
) -> str:
    if docs:
        passages = "\n\n".join(
            f"[#{i + 1}] (source: {d['source']})\n{d['text']}"
            for i, d in enumerate(docs)
        )
    else:
        passages = "(no passages retrieved — say so explicitly in the lesson)"

    return (
        f"Learner level: {level}\n"
        f"Topic: {topic}\n\n"
        f"Passages:\n{passages}"
        f"{_format_vocab_block(vocab)}\n\n"
        f"Generate the lesson now."
    )


class _LLM(Protocol):
    def invoke(self, messages: list) -> object: ...


McpLookup = Callable[[list[str]], Awaitable[dict[str, dict[str, Any]]]]


def make_content_node(
    *,
    llm: _LLM | None = None,
    retriever: Callable | None = None,
    mcp_lookup: McpLookup | None = None,
) -> Callable[[LearnerState], Awaitable[dict]]:
    """Factory so tests can inject a fake LLM / retriever / mcp lookup."""

    state: dict = {"llm": llm, "retriever": retriever, "mcp_lookup": mcp_lookup}

    def _ensure_llm() -> _LLM:
        if state["llm"] is None:
            from llc.llm import make_llm

            state["llm"] = make_llm(temperature=0.4, max_tokens=900)
        return state["llm"]

    def _ensure_retriever() -> Callable:
        if state["retriever"] is None:
            state["retriever"] = default_retrieve
        return state["retriever"]

    async def content_node(s: LearnerState) -> dict:
        from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

        topic = s.get("current_topic")
        level = s.get("cefr_level", "A1")
        language = s.get("target_language", "es")
        language_name = LANGUAGE_NAMES.get(language, language.upper())

        if not topic:
            msg = "I don't have a topic yet. Tell me what you'd like to study."
            return {
                "lesson_content": msg,
                "retrieved_docs": [],
                "messages": [AIMessage(content=msg)],
            }

        docs = _ensure_retriever()(topic, k=5, cefr_level=level, language=language)

        vocab: dict[str, dict[str, Any]] = {}
        if state["mcp_lookup"] is not None:
            key_terms = _extract_key_terms(topic, language=language)
            if key_terms:
                try:
                    vocab = await state["mcp_lookup"](key_terms, language)
                except TypeError:
                    # Backward-compat with mcp_lookup signatures that don't
                    # take a language argument.
                    try:
                        vocab = await state["mcp_lookup"](key_terms)
                    except Exception as e:
                        print(f"[content] MCP lookup failed: {e}", file=sys.stderr)
                        vocab = {}
                except Exception as e:
                    print(f"[content] MCP lookup failed: {e}", file=sys.stderr)
                    vocab = {}

        prompt_messages = [
            SystemMessage(content=SYSTEM_PROMPT.format(level=level, language_name=language_name)),
            HumanMessage(content=_build_user_message(topic, level, docs, vocab)),
        ]
        llm = _ensure_llm()
        # Prefer async invocation so we don't block the event loop and so
        # LangGraph's astream_events can capture per-token chat-model events.
        if hasattr(llm, "ainvoke"):
            response = await llm.ainvoke(prompt_messages)
        else:
            response = llm.invoke(prompt_messages)
        lesson = getattr(response, "content", str(response))

        return {
            "lesson_content": lesson,
            "retrieved_docs": docs,
            "messages": [AIMessage(content=lesson)],
        }

    return content_node


content_node = make_content_node()
