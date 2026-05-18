"""Retrieval eval harness.

Given a list of (query, expected_passage_id) pairs, runs each through `retrieve()`
and reports hit@k, MRR, plus a Ragas `NonLLMContextRecall` score for credibility.

Run as:
    PYTHONPATH=src uv run python -m llc.rag.eval
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import TypedDict

from llc.config import settings
from llc.rag.embedder import Embedder, VoyageEmbedder
from llc.rag.reranker import Reranker, VoyageReranker
from llc.rag.retriever import retrieve
from llc.rag.store import VectorStore

DEFAULT_EVAL_PATH = Path("./data/eval/retrieval_eval.json")


class EvalCase(TypedDict, total=False):
    query: str
    expected_id: str
    cefr_level: str


class EvalResult(TypedDict):
    query: str
    expected_id: str
    found_at: int | None
    retrieved_ids: list[str]
    retrieved_texts: list[str]
    expected_text: str | None


class EvalSummary(TypedDict):
    n: int
    hit_at_1: float
    hit_at_3: float
    hit_at_5: float
    mrr: float
    ragas_context_recall: float | None


def load_eval_set(path: str | Path = DEFAULT_EVAL_PATH) -> list[EvalCase]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def hit_at_k(results: list[EvalResult], k: int) -> float:
    if not results:
        return 0.0
    hits = sum(1 for r in results if r["found_at"] is not None and r["found_at"] <= k)
    return hits / len(results)


def mrr(results: list[EvalResult]) -> float:
    if not results:
        return 0.0
    return sum(1.0 / r["found_at"] if r["found_at"] else 0.0 for r in results) / len(results)


def _ragas_recall(results: list[EvalResult]) -> float | None:
    """Average NonLLMContextRecall across cases that have an expected_text.

    Returns None if no reference text is available or Ragas isn't installed.
    """
    cases = [r for r in results if r.get("expected_text")]
    if not cases:
        return None

    try:
        from ragas.dataset_schema import SingleTurnSample
        try:
            from ragas.metrics.collections import NonLLMContextRecall
        except ImportError:
            from ragas.metrics import NonLLMContextRecall
        metric = NonLLMContextRecall()
    except ImportError:
        return None

    scores: list[float] = []
    for r in cases:
        sample = SingleTurnSample(
            retrieved_contexts=r["retrieved_texts"],
            reference_contexts=[r["expected_text"]],
        )
        try:
            scores.append(float(metric.single_turn_score(sample)))
        except Exception:
            continue
    return sum(scores) / len(scores) if scores else None


def run_eval(
    eval_set: list[EvalCase],
    *,
    embedder: Embedder,
    store: VectorStore,
    reranker: Reranker | None = None,
    k: int = 5,
    over_fetch: int = 20,
    id_to_text: dict[str, str] | None = None,
) -> tuple[EvalSummary, list[EvalResult]]:
    results: list[EvalResult] = []

    for case in eval_set:
        retrieved = retrieve(
            case["query"],
            k=k,
            cefr_level=case.get("cefr_level"),
            embedder=embedder,
            store=store,
            reranker=reranker,
            over_fetch=over_fetch,
        )
        retrieved_ids = [r["source_id"] for r in retrieved]
        retrieved_texts = [r["text"] for r in retrieved]
        try:
            rank = retrieved_ids.index(case["expected_id"]) + 1
        except ValueError:
            rank = None

        results.append(
            EvalResult(
                query=case["query"],
                expected_id=case["expected_id"],
                found_at=rank,
                retrieved_ids=retrieved_ids,
                retrieved_texts=retrieved_texts,
                expected_text=(id_to_text or {}).get(case["expected_id"]),
            )
        )

    summary = EvalSummary(
        n=len(results),
        hit_at_1=hit_at_k(results, 1),
        hit_at_3=hit_at_k(results, 3),
        hit_at_5=hit_at_k(results, 5),
        mrr=mrr(results),
        ragas_context_recall=_ragas_recall(results),
    )
    return summary, results


def _format_summary(summary: EvalSummary) -> str:
    parts = [
        f"n              = {summary['n']}",
        f"hit@1          = {summary['hit_at_1']:.2%}",
        f"hit@3          = {summary['hit_at_3']:.2%}",
        f"hit@5          = {summary['hit_at_5']:.2%}",
        f"MRR            = {summary['mrr']:.3f}",
    ]
    if summary["ragas_context_recall"] is not None:
        parts.append(f"Ragas recall   = {summary['ragas_context_recall']:.3f}")
    return "\n".join(parts)


def _main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--eval-path", type=Path, default=DEFAULT_EVAL_PATH)
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--over-fetch", type=int, default=20)
    parser.add_argument("--no-rerank", action="store_true")
    parser.add_argument("--show-failures", action="store_true",
                        help="Print queries where the expected doc wasn't in top-k")
    args = parser.parse_args()

    from llc.rag.ingest import load_passages
    from llc.rag.weaviate_store import WeaviateStore

    if not settings.voyage_api_key:
        print("VOYAGE_API_KEY not set", file=sys.stderr)
        return 1

    corpus = {p["id"]: p["content_es"] for p in load_passages("./data/corpus")}
    eval_set = load_eval_set(args.eval_path)

    embedder = VoyageEmbedder(api_key=settings.voyage_api_key, rpm=settings.voyage_rpm)
    reranker = (
        None
        if args.no_rerank
        else VoyageReranker(api_key=settings.voyage_api_key, rpm=settings.voyage_rpm)
    )

    store = WeaviateStore(
        url=settings.weaviate_url,
        grpc_port=settings.weaviate_grpc_port,
        api_key=settings.weaviate_api_key,
    )
    try:
        summary, results = run_eval(
            eval_set,
            embedder=embedder,
            store=store,
            reranker=reranker,
            k=args.k,
            over_fetch=args.over_fetch,
            id_to_text=corpus,
        )
    finally:
        store.close()

    print(_format_summary(summary))
    if args.show_failures:
        misses = [r for r in results if r["found_at"] is None or r["found_at"] > args.k]
        if misses:
            print("\nMisses:")
            for r in misses:
                print(f"  - {r['query']!r}")
                print(f"      expected: {r['expected_id']}")
                print(f"      got     : {r['retrieved_ids']}")
    return 0


if __name__ == "__main__":
    sys.exit(_main())
