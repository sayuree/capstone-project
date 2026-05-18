import math
from typing import Protocol, TypedDict


class StoredDoc(TypedDict):
    source_id: str
    text: str
    language: str
    level: str
    topic: str
    title: str
    score: float


class IngestDoc(TypedDict):
    id: str
    language: str
    content_es: str  # historical name; holds the text in the target language
    level: str
    topic: str
    title: str


class VectorStore(Protocol):
    def upsert(self, docs: list[IngestDoc], embeddings: list[list[float]]) -> None: ...
    def query(
        self,
        embedding: list[float],
        k: int = 5,
        level_filter: list[str] | None = None,
        language: str | None = None,
    ) -> list[StoredDoc]: ...
    def count(self) -> int: ...
    def reset(self) -> None: ...
    def close(self) -> None: ...


class InMemoryStore:
    """Tiny cosine-similarity store for unit tests. Not for production use."""

    def __init__(self) -> None:
        self._docs: dict[str, dict] = {}

    def upsert(self, docs: list[IngestDoc], embeddings: list[list[float]]) -> None:
        for doc, emb in zip(docs, embeddings):
            self._docs[doc["id"]] = {
                "source_id": doc["id"],
                "text": doc["content_es"],
                "language": doc.get("language", "es"),
                "level": doc["level"],
                "topic": doc["topic"],
                "title": doc["title"],
                "vec": list(emb),
            }

    def query(
        self,
        embedding: list[float],
        k: int = 5,
        level_filter: list[str] | None = None,
        language: str | None = None,
    ) -> list[StoredDoc]:
        candidates = list(self._docs.values())
        if language is not None:
            candidates = [d for d in candidates if d.get("language") == language]
        if level_filter is not None:
            candidates = [d for d in candidates if d["level"] in level_filter]

        scored = [(_cosine(d["vec"], embedding), d) for d in candidates]
        scored.sort(key=lambda x: -x[0])

        return [
            StoredDoc(
                source_id=d["source_id"],
                text=d["text"],
                language=d.get("language", "es"),
                level=d["level"],
                topic=d["topic"],
                title=d["title"],
                score=score,
            )
            for score, d in scored[:k]
        ]

    def count(self) -> int:
        return len(self._docs)

    def reset(self) -> None:
        self._docs.clear()

    def close(self) -> None:
        pass


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)
