from llc.agents.content import _extract_key_terms, make_content_node
from llc.state import LearnerState, RetrievedDoc

from .fakes import FakeLLM


def _doc(text: str, source: str = "Test", source_id: str = "test-1") -> RetrievedDoc:
    return RetrievedDoc(text=text, source=source, source_id=source_id, score=0.9)


def _fake_retriever(docs: list[RetrievedDoc]):
    captured: dict = {}

    def retriever(query, k=5, cefr_level=None, **kwargs):
        captured["query"] = query
        captured["k"] = k
        captured["cefr_level"] = cefr_level
        return docs

    retriever.captured = captured
    return retriever


async def test_content_node_returns_lesson_with_docs():
    llm = FakeLLM(reply="## Ser y estar\n**Concept.** Two verbs.")
    docs = [_doc("Ser y estar son dos verbos.", source="Ser y estar")]
    node = make_content_node(llm=llm, retriever=_fake_retriever(docs))

    out = await node(LearnerState(current_topic="ser vs estar", cefr_level="A1"))

    assert out["lesson_content"].startswith("## Ser y estar")
    assert out["retrieved_docs"] == docs
    assert len(out["messages"]) == 1
    assert out["messages"][0].content == out["lesson_content"]


async def test_content_node_passes_topic_and_level_to_retriever():
    retriever = _fake_retriever([_doc("...")])
    node = make_content_node(llm=FakeLLM(), retriever=retriever)

    await node(LearnerState(current_topic="pretérito vs imperfecto", cefr_level="A2"))

    assert retriever.captured["query"] == "pretérito vs imperfecto"
    assert retriever.captured["cefr_level"] == "A2"


async def test_content_node_returns_prompt_when_no_topic():
    llm = FakeLLM()
    retriever = _fake_retriever([_doc("...")])
    node = make_content_node(llm=llm, retriever=retriever)

    out = await node(LearnerState(cefr_level="A1"))

    assert "topic" in out["lesson_content"].lower()
    assert out["retrieved_docs"] == []
    assert llm.calls == []  # LLM never invoked


async def test_content_node_handles_empty_retrieval():
    llm = FakeLLM(reply="The passages don't cover this directly, but...")
    node = make_content_node(llm=llm, retriever=_fake_retriever([]))

    out = await node(
        LearnerState(current_topic="quantum mechanics in Spanish", cefr_level="B2")
    )

    assert out["lesson_content"] == llm.reply
    assert out["retrieved_docs"] == []
    user_msg = llm.calls[0][1].content
    assert "no passages" in user_msg.lower()


async def test_content_node_includes_citations_in_prompt():
    docs = [
        _doc("Passage one text", source="One", source_id="one"),
        _doc("Passage two text", source="Two", source_id="two"),
    ]
    llm = FakeLLM()
    node = make_content_node(llm=llm, retriever=_fake_retriever(docs))

    await node(LearnerState(current_topic="x", cefr_level="A1"))

    user_msg = llm.calls[0][1].content
    assert "[#1]" in user_msg and "[#2]" in user_msg
    assert "Passage one text" in user_msg and "Passage two text" in user_msg


async def test_content_node_system_prompt_mentions_level():
    llm = FakeLLM()
    node = make_content_node(llm=llm, retriever=_fake_retriever([_doc("...")]))

    await node(LearnerState(current_topic="x", cefr_level="B2"))

    system_msg = llm.calls[0][0].content
    assert "B2" in system_msg


# ---- Key-term extraction + MCP lookup ----


def test_extract_key_terms_strips_stopwords():
    assert _extract_key_terms("ser vs estar") == ["ser", "estar"]
    assert "del" not in _extract_key_terms("uso del subjuntivo")


def test_extract_key_terms_caps_at_limit():
    terms = _extract_key_terms("uno dos tres cuatro cinco seis siete", limit=3)
    assert len(terms) == 3


def test_extract_key_terms_preserves_french_diacritics():
    # Regression: the old [a-záéíóúüñ] regex stripped ê/â/ç and turned "être"
    # into "tre", sending garbage to the Wiktionary MCP for French topics.
    assert _extract_key_terms("être vs avoir", language="fr") == ["être", "avoir"]
    assert _extract_key_terms("passé composé", language="fr") == ["passé", "composé"]


def test_extract_key_terms_uses_french_stopwords():
    terms = _extract_key_terms("les pronoms dans la phrase", language="fr")
    # "les" and "dans" are FR stopwords; "pronoms" and "phrase" survive.
    assert "les" not in terms and "dans" not in terms
    assert "pronoms" in terms and "phrase" in terms


async def test_content_node_calls_mcp_lookup_with_key_terms():
    captured: dict = {}

    async def fake_mcp(words):
        captured["words"] = list(words)
        return {w: {"word": w, "entries": []} for w in words}

    llm = FakeLLM()
    node = make_content_node(
        llm=llm,
        retriever=_fake_retriever([_doc("...")]),
        mcp_lookup=fake_mcp,
    )

    await node(LearnerState(current_topic="ser vs estar", cefr_level="A1"))

    assert captured["words"] == ["ser", "estar"]


async def test_content_node_includes_mcp_vocab_in_prompt():
    async def fake_mcp(words):
        return {
            "ser": {
                "word": "ser",
                "entries": [{
                    "part_of_speech": "verb",
                    "definitions": [{"definition": "to be (essential)", "examples": []}],
                }],
            }
        }

    llm = FakeLLM()
    node = make_content_node(
        llm=llm,
        retriever=_fake_retriever([_doc("...")]),
        mcp_lookup=fake_mcp,
    )

    await node(LearnerState(current_topic="ser", cefr_level="A1"))

    user_msg = llm.calls[0][1].content
    assert "Wiktionary" in user_msg
    assert "to be (essential)" in user_msg


async def test_content_node_passes_language_to_mcp_for_french():
    captured: dict = {}

    async def fake_mcp(words, language):
        captured["words"] = list(words)
        captured["language"] = language
        return {w: {"word": w, "entries": []} for w in words}

    llm = FakeLLM()
    node = make_content_node(
        llm=llm,
        retriever=_fake_retriever([_doc("...")]),
        mcp_lookup=fake_mcp,
    )

    await node(
        LearnerState(current_topic="être vs avoir", cefr_level="A1", target_language="fr")
    )

    assert captured["language"] == "fr"
    assert captured["words"] == ["être", "avoir"]


async def test_content_node_continues_when_mcp_fails():
    async def broken_mcp(words):
        raise RuntimeError("MCP subprocess died")

    llm = FakeLLM(reply="lesson body")
    node = make_content_node(
        llm=llm,
        retriever=_fake_retriever([_doc("Passage")]),
        mcp_lookup=broken_mcp,
    )

    out = await node(LearnerState(current_topic="ser", cefr_level="A1"))
    assert out["lesson_content"] == "lesson body"
    user_msg = llm.calls[0][1].content
    assert "Wiktionary" not in user_msg
