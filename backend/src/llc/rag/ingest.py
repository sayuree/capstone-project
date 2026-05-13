import json
from pathlib import Path

from llc.config import settings
from llc.rag.embedder import Embedder, VoyageEmbedder
from llc.rag.store import get_collection


def load_passages(corpus_dir: str | Path) -> list[dict]:
    path = Path(corpus_dir) / "passages.json"
    return json.loads(path.read_text(encoding="utf-8"))


def ingest_corpus(
    corpus_dir: str | Path = "./data/corpus",
    *,
    embedder: Embedder | None = None,
    persist_dir: str | None = None,
) -> int:
    passages = load_passages(corpus_dir)
    if not passages:
        return 0

    embedder = embedder or VoyageEmbedder(api_key=settings.voyage_api_key)
    collection = get_collection(persist_dir or settings.chroma_persist_dir)

    texts = [p["content_es"] for p in passages]
    embeddings = embedder.embed_documents(texts)

    collection.upsert(
        ids=[p["id"] for p in passages],
        documents=texts,
        embeddings=embeddings,
        metadatas=[
            {"level": p["level"], "topic": p["topic"], "title": p["title"]}
            for p in passages
        ],
    )
    return len(passages)


if __name__ == "__main__":
    n = ingest_corpus()
    print(f"Ingested {n} passages")
