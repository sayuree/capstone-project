import uuid
from urllib.parse import urlparse

import weaviate
from weaviate.classes.config import Configure, DataType, Property
from weaviate.classes.data import DataObject
from weaviate.classes.query import Filter, MetadataQuery

from llc.rag.store import IngestDoc, StoredDoc

COLLECTION_NAME = "LessonPassage"
# Older collection name; only referenced by drop_legacy_collections() for one-shot migration.
LEGACY_COLLECTION_NAMES = ("SpanishPassage",)
VECTOR_NAME = "text_vector"
NAMESPACE = uuid.UUID("8c5d4e2a-1f0b-4d8e-9a7b-3c2e6f1a0b9d")


class WeaviateStore:
    """Weaviate-backed vector store. BYO embeddings via Voyage AI."""

    def __init__(
        self,
        url: str = "http://localhost:8080",
        grpc_port: int = 50051,
        api_key: str | None = None,
        collection: str = COLLECTION_NAME,
    ) -> None:
        parsed = urlparse(url)
        host = parsed.hostname or "localhost"
        http_port = parsed.port or (443 if parsed.scheme == "https" else 80)
        http_secure = parsed.scheme == "https"

        auth = weaviate.classes.init.Auth.api_key(api_key) if api_key else None

        self.client = weaviate.connect_to_custom(
            http_host=host,
            http_port=http_port,
            http_secure=http_secure,
            grpc_host=host,
            grpc_port=grpc_port,
            grpc_secure=http_secure,
            auth_credentials=auth,
            skip_init_checks=False,
        )
        self.collection_name = collection
        self._ensure_collection()

    def _ensure_collection(self) -> None:
        if not self.client.collections.exists(self.collection_name):
            self.client.collections.create(
                name=self.collection_name,
                properties=[
                    Property(name="source_id", data_type=DataType.TEXT),
                    Property(name="text", data_type=DataType.TEXT),
                    Property(name="language", data_type=DataType.TEXT),
                    Property(name="level", data_type=DataType.TEXT),
                    Property(name="topic", data_type=DataType.TEXT),
                    Property(name="title", data_type=DataType.TEXT),
                ],
                vector_config=Configure.Vectors.self_provided(name=VECTOR_NAME),
            )

    def upsert(self, docs: list[IngestDoc], embeddings: list[list[float]]) -> None:
        coll = self.client.collections.get(self.collection_name)
        objects = [
            DataObject(
                properties={
                    "source_id": doc["id"],
                    "text": doc["content_es"],
                    "language": doc.get("language", "es"),
                    "level": doc["level"],
                    "topic": doc["topic"],
                    "title": doc["title"],
                },
                uuid=uuid.uuid5(NAMESPACE, doc["id"]),
                vector={VECTOR_NAME: list(emb)},
            )
            for doc, emb in zip(docs, embeddings)
        ]
        result = coll.data.insert_many(objects)
        if result.has_errors:
            unexpected = [
                err for err in result.errors.values()
                if "already exists" not in err.message.lower()
            ]
            if unexpected:
                raise RuntimeError(
                    f"Weaviate insert errors ({len(unexpected)} non-duplicate): "
                    f"{unexpected[0].message}"
                )

    def query(
        self,
        embedding: list[float],
        k: int = 5,
        level_filter: list[str] | None = None,
        language: str | None = None,
    ) -> list[StoredDoc]:
        coll = self.client.collections.get(self.collection_name)
        clauses: list = []
        if level_filter:
            clauses.append(Filter.by_property("level").contains_any(level_filter))
        if language:
            clauses.append(Filter.by_property("language").equal(language))
        filters = None
        if len(clauses) == 1:
            filters = clauses[0]
        elif len(clauses) > 1:
            filters = Filter.all_of(clauses)
        result = coll.query.near_vector(
            near_vector=list(embedding),
            target_vector=VECTOR_NAME,
            limit=k,
            filters=filters,
            return_metadata=MetadataQuery(distance=True),
        )
        out: list[StoredDoc] = []
        for obj in result.objects:
            props = obj.properties
            distance = obj.metadata.distance if obj.metadata else 1.0
            out.append(
                StoredDoc(
                    source_id=str(props.get("source_id", "")),
                    text=str(props.get("text", "")),
                    language=str(props.get("language", "es")),
                    level=str(props.get("level", "")),
                    topic=str(props.get("topic", "")),
                    title=str(props.get("title", "")),
                    score=1.0 - float(distance or 1.0),
                )
            )
        return out

    def count(self) -> int:
        coll = self.client.collections.get(self.collection_name)
        return coll.aggregate.over_all(total_count=True).total_count or 0

    def reset(self) -> None:
        if self.client.collections.exists(self.collection_name):
            self.client.collections.delete(self.collection_name)
        self._ensure_collection()

    def drop_legacy_collections(self) -> list[str]:
        """One-shot migration: drop any pre-rename collection (e.g. SpanishPassage).
        Returns the names that were dropped."""
        dropped: list[str] = []
        for name in LEGACY_COLLECTION_NAMES:
            if self.client.collections.exists(name):
                self.client.collections.delete(name)
                dropped.append(name)
        return dropped

    def close(self) -> None:
        self.client.close()

    def __enter__(self) -> "WeaviateStore":
        return self

    def __exit__(self, *exc) -> None:
        self.close()
