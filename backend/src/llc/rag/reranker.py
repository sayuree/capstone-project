from typing import Protocol, TypedDict

from llc.rag.embedder import _Throttle


class RerankResult(TypedDict):
    index: int
    score: float


class Reranker(Protocol):
    def rerank(
        self,
        query: str,
        documents: list[str],
        top_k: int,
    ) -> list[RerankResult]: ...


class VoyageReranker:
    """Voyage AI reranker (rerank-2). Shares throttle semantics with VoyageEmbedder."""

    def __init__(
        self,
        api_key: str,
        model: str = "rerank-2",
        rpm: int | None = None,
    ) -> None:
        import voyageai

        self.client = voyageai.Client(api_key=api_key)
        self.model = model
        self._throttle = _Throttle(rpm)

    def rerank(
        self,
        query: str,
        documents: list[str],
        top_k: int,
    ) -> list[RerankResult]:
        if not documents:
            return []
        self._throttle.wait()
        result = self.client.rerank(
            query=query,
            documents=documents,
            model=self.model,
            top_k=min(top_k, len(documents)),
        )
        return [
            {"index": int(r.index), "score": float(r.relevance_score)}
            for r in result.results
        ]
