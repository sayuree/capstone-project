from llc.rag.embedder import Embedder, make_embedder
from llc.rag.reranker import Reranker
from llc.rag.store import VectorStore
from llc.state import RetrievedDoc

LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"]

# Module-level cache so the throttle clock (Voyage) or auth client (Google)
# is shared across calls within the same process.
_default_embedder: Embedder | None = None


def _get_default_embedder() -> Embedder:
    global _default_embedder
    if _default_embedder is None:
        _default_embedder = make_embedder()
    return _default_embedder


def _allowed_levels(max_level: str) -> list[str]:
    try:
        return LEVELS[: LEVELS.index(max_level) + 1]
    except ValueError:
        return LEVELS


def retrieve(
    query: str,
    k: int = 5,
    cefr_level: str | None = None,
    language: str | None = None,
    *,
    embedder: Embedder | None = None,
    store: VectorStore | None = None,
    reranker: Reranker | None = None,
    over_fetch: int = 20,
) -> list[RetrievedDoc]:
    if not query.strip():
        return []

    owns_store = store is None

    if embedder is None:
        embedder = _get_default_embedder()

    if store is None:
        from llc.config import settings
        from llc.rag.weaviate_store import WeaviateStore

        store = WeaviateStore(
            url=settings.weaviate_url,
            grpc_port=settings.weaviate_grpc_port,
            api_key=settings.weaviate_api_key,
        )

    try:
        query_emb = embedder.embed_query(query)
        level_filter = _allowed_levels(cefr_level) if cefr_level else None
        fetch_k = max(k, over_fetch) if reranker else k
        results = store.query(
            query_emb, k=fetch_k, level_filter=level_filter, language=language
        )

        if reranker and len(results) > 1:
            texts = [r["text"] for r in results]
            ranked = reranker.rerank(query, texts, top_k=k)
            return [
                RetrievedDoc(
                    text=results[rr["index"]]["text"],
                    source=results[rr["index"]]["title"] or results[rr["index"]]["source_id"],
                    source_id=results[rr["index"]]["source_id"],
                    score=rr["score"],
                )
                for rr in ranked
            ]

        return [
            RetrievedDoc(
                text=r["text"],
                source=r["title"] or r["source_id"],
                source_id=r["source_id"],
                score=float(r["score"]),
            )
            for r in results[:k]
        ]
    finally:
        if owns_store:
            store.close()
