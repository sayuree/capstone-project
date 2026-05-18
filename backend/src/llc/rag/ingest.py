import argparse
import json
import sys
from pathlib import Path

from llc.rag.embedder import Embedder, make_embedder
from llc.rag.store import IngestDoc, VectorStore


def load_passages(corpus_dir: str | Path) -> list[IngestDoc]:
    path = Path(corpus_dir) / "passages.json"
    return json.loads(path.read_text(encoding="utf-8"))


def ingest_corpus(
    corpus_dir: str | Path = "./data/corpus",
    *,
    embedder: Embedder | None = None,
    store: VectorStore | None = None,
    reset: bool = False,
    drop_legacy: bool = False,
) -> int:
    passages = load_passages(corpus_dir)
    if not passages:
        return 0

    owns_embedder = embedder is None
    owns_store = store is None

    if embedder is None:
        embedder = make_embedder()

    if store is None:
        from llc.config import settings
        from llc.rag.weaviate_store import WeaviateStore

        store = WeaviateStore(
            url=settings.weaviate_url,
            grpc_port=settings.weaviate_grpc_port,
            api_key=settings.weaviate_api_key,
        )

    try:
        if drop_legacy and hasattr(store, "drop_legacy_collections"):
            dropped = store.drop_legacy_collections()
            if dropped:
                print(f"Dropped legacy collections: {', '.join(dropped)}", file=sys.stderr)

        if reset:
            store.reset()

        texts = [p["content_es"] for p in passages]
        embeddings = embedder.embed_documents(texts)
        store.upsert(passages, embeddings)
        return len(passages)
    finally:
        if owns_store:
            store.close()
        del owns_embedder


def _main() -> int:
    parser = argparse.ArgumentParser(description=__doc__ or "Ingest curated passages.")
    parser.add_argument(
        "--corpus-dir", default="./data/corpus",
        help="Directory containing passages.json (default: ./data/corpus)",
    )
    parser.add_argument(
        "--reset", action="store_true",
        help="Drop + recreate the active collection before ingesting.",
    )
    parser.add_argument(
        "--drop-legacy", action="store_true",
        help="Also drop pre-rename collections (SpanishPassage). One-shot migration.",
    )
    args = parser.parse_args()

    n = ingest_corpus(
        corpus_dir=args.corpus_dir,
        reset=args.reset,
        drop_legacy=args.drop_legacy,
    )
    print(f"Ingested {n} passages")
    return 0


if __name__ == "__main__":
    sys.exit(_main())
