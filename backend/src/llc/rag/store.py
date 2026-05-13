import chromadb
from chromadb.api.models.Collection import Collection

COLLECTION_NAME = "spanish_corpus"


def get_collection(persist_dir: str, name: str = COLLECTION_NAME) -> Collection:
    client = chromadb.PersistentClient(path=persist_dir)
    return client.get_or_create_collection(
        name=name,
        metadata={"hnsw:space": "cosine"},
    )
