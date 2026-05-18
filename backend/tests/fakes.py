import hashlib


class FakeLLM:
    """Records the messages it was invoked with and returns a canned reply."""

    def __init__(self, reply: str = "## Test lesson\n\n**Concept.** Stub.") -> None:
        self.reply = reply
        self.calls: list[list] = []

    def invoke(self, messages):
        self.calls.append(messages)

        class _Resp:
            def __init__(self, content):
                self.content = content

        return _Resp(self.reply)


class ReverseReranker:
    """Test reranker that reverses the input order — useful for asserting
    the rerank stage actually ran, since the cosine top-k would order
    things differently."""

    def rerank(self, query: str, documents: list[str], top_k: int) -> list[dict]:
        n = len(documents)
        k = min(top_k, n)
        return [{"index": n - 1 - i, "score": float(n - i)} for i in range(k)]


class FakeEmbedder:
    """Deterministic, content-derived embedder for unit tests.

    Builds an 8-dim vector where each dimension is the count of one
    sentinel substring. This gives crude but stable lexical similarity:
    queries that share keywords with a doc get a higher dot-product.
    """

    SENTINELS = ["ser", "estar", "número", "familia", "rutina", "subjuntivo", "condicional", "modismo"]

    def _embed(self, text: str) -> list[float]:
        lower = text.lower()
        vec = [float(lower.count(s)) for s in self.SENTINELS]
        if sum(vec) == 0.0:
            digest = hashlib.sha256(text.encode("utf-8")).digest()
            vec = [b / 255.0 for b in digest[: len(self.SENTINELS)]]
        return vec

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)
