import os
import socket
from pathlib import Path

import pytest

from llc.rag.eval import (
    EvalResult,
    hit_at_k,
    load_eval_set,
    mrr,
    run_eval,
)
from llc.rag.ingest import ingest_corpus, load_passages
from llc.rag.store import InMemoryStore

from .fakes import FakeEmbedder


def _r(found_at: int | None) -> EvalResult:
    return EvalResult(
        query="",
        expected_id="x",
        found_at=found_at,
        retrieved_ids=[],
        retrieved_texts=[],
        expected_text=None,
    )


def test_hit_at_k_counts_within_rank():
    results = [_r(1), _r(3), _r(None), _r(2)]
    assert hit_at_k(results, 1) == 0.25
    assert hit_at_k(results, 3) == 0.75
    assert hit_at_k(results, 5) == 0.75
    assert hit_at_k([], 5) == 0.0


def test_mrr_uses_reciprocal_rank():
    results = [_r(1), _r(2), _r(None)]
    assert mrr(results) == pytest.approx((1.0 + 0.5 + 0.0) / 3)
    assert mrr([]) == 0.0


def test_load_eval_set_real_file_has_30_cases():
    repo_eval = Path(__file__).resolve().parents[1] / "data" / "eval" / "retrieval_eval.json"
    cases = load_eval_set(repo_eval)
    assert len(cases) == 30
    assert all({"query", "expected_id"} <= set(c.keys()) for c in cases)


def test_eval_set_ids_exist_in_corpus():
    repo = Path(__file__).resolve().parents[1] / "data"
    corpus_ids = {p["id"] for p in load_passages(repo / "corpus")}
    eval_ids = {c["expected_id"] for c in load_eval_set(repo / "eval" / "retrieval_eval.json")}
    missing = eval_ids - corpus_ids
    assert not missing, f"eval references non-existent passages: {missing}"


def test_run_eval_finds_exact_keyword_matches():
    repo = Path(__file__).resolve().parents[1] / "data"
    store = InMemoryStore()
    embedder = FakeEmbedder()
    ingest_corpus(repo / "corpus", embedder=embedder, store=store)

    cases = [
        {"query": "ser estar verbos", "expected_id": "es-a1-ser-estar"},
        {"query": "subjuntivo deseos dudas", "expected_id": "es-b1-subjuntivo"},
    ]
    summary, results = run_eval(cases, embedder=embedder, store=store, k=3)
    assert summary["n"] == 2
    assert summary["hit_at_3"] == 1.0
    assert all(r["found_at"] is not None for r in results)


def _weaviate_running(host: str = "localhost", port: int = 8080) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.5):
            return True
    except OSError:
        return False


@pytest.mark.eval
@pytest.mark.skipif(
    not os.getenv("VOYAGE_API_KEY") or not _weaviate_running(),
    reason="Eval needs VOYAGE_API_KEY and a running Weaviate (rate-limited, ~10 min on free tier)",
)
def test_retrieval_eval_meets_thresholds():
    from llc.config import settings
    from llc.rag.embedder import VoyageEmbedder
    from llc.rag.reranker import VoyageReranker
    from llc.rag.weaviate_store import WeaviateStore

    repo = Path(__file__).resolve().parents[1] / "data"
    corpus = {p["id"]: p["content_es"] for p in load_passages(repo / "corpus")}
    eval_set = load_eval_set(repo / "eval" / "retrieval_eval.json")

    store = WeaviateStore(collection="EvalPassage")
    try:
        store.reset()
        embedder = VoyageEmbedder(
            api_key=settings.voyage_api_key, rpm=settings.voyage_rpm
        )
        reranker = VoyageReranker(
            api_key=settings.voyage_api_key, rpm=settings.voyage_rpm
        )
        ingest_corpus(repo / "corpus", embedder=embedder, store=store)
        summary, _ = run_eval(
            eval_set,
            embedder=embedder,
            store=store,
            reranker=reranker,
            id_to_text=corpus,
        )
    finally:
        store.reset()
        store.close()

    assert summary["hit_at_5"] >= 0.80, summary
    assert summary["hit_at_1"] >= 0.40, summary
    assert summary["mrr"] >= 0.55, summary
