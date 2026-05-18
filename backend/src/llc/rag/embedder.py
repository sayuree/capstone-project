import threading
import time
from typing import Protocol

DEFAULT_EMBEDDING_MODELS = {
    "google": "models/gemini-embedding-001",
    "voyage": "voyage-3",
    "ollama": "nomic-embed-text",
}


class _Throttle:
    """Simple in-process RPM rate limiter for Voyage's free-tier (3 RPM)."""

    def __init__(self, rpm: int | None) -> None:
        self._min_interval = 60.0 / rpm if rpm and rpm > 0 else 0.0
        self._last = 0.0
        self._lock = threading.Lock()

    def wait(self) -> None:
        if self._min_interval <= 0:
            return
        with self._lock:
            now = time.monotonic()
            elapsed = now - self._last
            wait = self._min_interval - elapsed
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()


class Embedder(Protocol):
    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...
    def embed_query(self, text: str) -> list[float]: ...


class VoyageEmbedder:
    """Voyage AI embedder with optional client-side RPM throttle.

    Pass `rpm=3` for Voyage's free tier; `rpm=None` for paid plans.
    """

    def __init__(
        self,
        api_key: str,
        model: str = "voyage-3",
        rpm: int | None = None,
    ) -> None:
        import voyageai

        self.client = voyageai.Client(api_key=api_key)
        self.model = model
        self._throttle = _Throttle(rpm)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        self._throttle.wait()
        return self.client.embed(texts, model=self.model, input_type="document").embeddings

    def embed_query(self, text: str) -> list[float]:
        self._throttle.wait()
        return self.client.embed([text], model=self.model, input_type="query").embeddings[0]


class GoogleEmbedder:
    """Google AI embeddings (`text-embedding-004`). Free tier: 1500 RPD, no harsh RPM."""

    def __init__(
        self,
        api_key: str,
        model: str = "models/gemini-embedding-001",
    ) -> None:
        from langchain_google_genai import GoogleGenerativeAIEmbeddings

        self._client = GoogleGenerativeAIEmbeddings(
            model=model,
            google_api_key=api_key,
        )

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._client.embed_documents(list(texts))

    def embed_query(self, text: str) -> list[float]:
        return self._client.embed_query(text)


class OllamaEmbedder:
    """Local Ollama embeddings — no rate limits, no API keys. Defaults to
    `nomic-embed-text` (768-dim multilingual)."""

    def __init__(
        self,
        model: str = "nomic-embed-text",
        base_url: str = "http://localhost:11434",
    ) -> None:
        from langchain_ollama import OllamaEmbeddings

        self._client = OllamaEmbeddings(model=model, base_url=base_url)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._client.embed_documents(list(texts))

    def embed_query(self, text: str) -> list[float]:
        return self._client.embed_query(text)


def make_embedder() -> Embedder:
    """Construct the default Embedder based on settings.embedding_provider."""
    from llc.config import settings

    provider = settings.embedding_provider.lower()
    model = settings.embedding_model or DEFAULT_EMBEDDING_MODELS.get(provider)

    if provider == "google":
        if not settings.google_api_key:
            raise RuntimeError(
                "GOOGLE_API_KEY is required for Google embeddings. "
                "Get a free key at https://aistudio.google.com/apikey"
            )
        return GoogleEmbedder(api_key=settings.google_api_key, model=model)

    if provider == "voyage":
        if not settings.voyage_api_key:
            raise RuntimeError("VOYAGE_API_KEY is required for Voyage embeddings")
        return VoyageEmbedder(
            api_key=settings.voyage_api_key,
            model=model or "voyage-3",
            rpm=settings.voyage_rpm,
        )

    if provider == "ollama":
        return OllamaEmbedder(
            model=model or settings.ollama_embed_model,
            base_url=settings.ollama_base_url,
        )

    raise ValueError(
        f"Unknown EMBEDDING_PROVIDER={provider!r}. "
        "Expected 'google', 'voyage', or 'ollama'."
    )
