from llc.config import settings
from llc.rag.embedder import Embedder, VoyageEmbedder
from llc.rag.store import get_collection
from llc.state import RetrievedDoc

LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"]


def _allowed_levels(max_level: str) -> list[str]:
    try:
        return LEVELS[: LEVELS.index(max_level) + 1]
    except ValueError:
        return LEVELS


def retrieve(
    query: str,
    k: int = 5,
    cefr_level: str | None = None,
    *,
    embedder: Embedder | None = None,
    persist_dir: str | None = None,
) -> list[RetrievedDoc]:
    if not query.strip():
        return []

    embedder = embedder or VoyageEmbedder(api_key=settings.voyage_api_key)
    collection = get_collection(persist_dir or settings.chroma_persist_dir)

    query_emb = embedder.embed_query(query)
    where = {"level": {"$in": _allowed_levels(cefr_level)}} if cefr_level else None

    result = collection.query(
        query_embeddings=[query_emb],
        n_results=k,
        where=where,
    )

    docs: list[RetrievedDoc] = []
    documents = result["documents"][0] if result["documents"] else []
    metadatas = result["metadatas"][0] if result["metadatas"] else []
    distances = result["distances"][0] if result["distances"] else []

    for doc, meta, dist in zip(documents, metadatas, distances):
        docs.append(
            RetrievedDoc(
                text=doc,
                source=meta.get("title", "unknown") if meta else "unknown",
                score=1.0 - float(dist),
            )
        )
    return docs
