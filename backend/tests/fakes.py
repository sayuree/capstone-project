import hashlib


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
