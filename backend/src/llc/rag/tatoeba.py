"""Tatoeba sentence ingester (Spanish or French).

Pipeline:
  download (cached) → parse TSV → quality filter → CEFR-tag → stratified sample → ingest

The bulk download is the per-language file from Tatoeba (CC-BY 2.0 FR):
https://downloads.tatoeba.org/exports/per_language/

Run as:
    PYTHONPATH=src uv run python -m llc.rag.tatoeba --language es --per-level 200
    PYTHONPATH=src uv run python -m llc.rag.tatoeba --language fr --per-level 200
"""

from __future__ import annotations

import argparse
import bz2
import csv
import random
import sys
from collections import defaultdict
from pathlib import Path
from typing import Iterator

import httpx

from llc.rag.cefr import LEVELS, tag_cefr
from llc.rag.embedder import Embedder, make_embedder
from llc.rag.store import IngestDoc, VectorStore

# ISO 639-1 → Tatoeba's 3-letter code used in download paths and TSV rows.
TATOEBA_LANG_CODE: dict[str, str] = {"es": "spa", "fr": "fra"}

TATOEBA_URL_TEMPLATE = (
    "https://downloads.tatoeba.org/exports/per_language/{code}/{code}_sentences.tsv.bz2"
)
DEFAULT_CACHE_DIR = Path("./data/tatoeba")
MIN_WORDS = 3
MAX_WORDS = 40


def _resolve_lang(language: str) -> str:
    code = TATOEBA_LANG_CODE.get(language)
    if code is None:
        raise ValueError(
            f"Unsupported language for Tatoeba: {language!r}. "
            f"Supported: {sorted(TATOEBA_LANG_CODE)}"
        )
    return code


def download_sentences(
    language: str = "es",
    cache_dir: Path = DEFAULT_CACHE_DIR,
) -> Path:
    """Download Tatoeba sentences TSV for the given language (decompressed).
    Cached after first run."""
    code = _resolve_lang(language)
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)

    target = cache_dir / f"{code}_sentences.tsv"
    if target.exists() and target.stat().st_size > 0:
        return target

    url = TATOEBA_URL_TEMPLATE.format(code=code)
    bz2_path = cache_dir / f"{code}_sentences.tsv.bz2"
    print(f"Downloading {url} …", file=sys.stderr)
    with httpx.stream("GET", url, timeout=120.0, follow_redirects=True) as r:
        r.raise_for_status()
        with open(bz2_path, "wb") as f:
            for chunk in r.iter_bytes(chunk_size=65536):
                f.write(chunk)

    print(f"Decompressing → {target} …", file=sys.stderr)
    with bz2.open(bz2_path, "rb") as src, open(target, "wb") as dst:
        for chunk in iter(lambda: src.read(65536), b""):
            dst.write(chunk)
    bz2_path.unlink()
    return target


def parse_sentences(tsv_path: Path) -> Iterator[tuple[str, str]]:
    """Yield (sentence_id, text) from a Tatoeba per-language TSV."""
    with open(tsv_path, encoding="utf-8", newline="") as f:
        reader = csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
        for row in reader:
            if len(row) < 3:
                continue
            sentence_id, _lang, text = row[0], row[1], row[2]
            if sentence_id and text:
                yield sentence_id, text


def _passes_quality(text: str) -> bool:
    n = len(text.split())
    if n < MIN_WORDS or n > MAX_WORDS:
        return False
    if any(c in text for c in ("http://", "https://", "www.")):
        return False
    if not any(ch.isalpha() for ch in text):
        return False
    return True


def stratified_sample(
    tsv_path: Path,
    per_level: int = 200,
    seed: int = 42,
    *,
    language: str = "es",
) -> list[IngestDoc]:
    """Tag every sentence in the given language, then sample up to `per_level`
    from each CEFR bucket."""
    _resolve_lang(language)  # validate
    rng = random.Random(seed)
    buckets: dict[str, list[IngestDoc]] = defaultdict(list)

    for sid, text in parse_sentences(tsv_path):
        if not _passes_quality(text):
            continue
        level = tag_cefr(text, language=language)
        buckets[level].append(
            IngestDoc(
                id=f"tatoeba-{language}-{sid}",
                language=language,
                content_es=text,  # field name is historical; holds target-language text
                level=level,
                topic="tatoeba sentence",
                title=f"Tatoeba #{sid}",
            )
        )

    sampled: list[IngestDoc] = []
    for level in LEVELS:
        pool = buckets.get(level, [])
        rng.shuffle(pool)
        sampled.extend(pool[:per_level])

    return sampled


def ingest_tatoeba(
    per_level: int = 200,
    cache_dir: Path = DEFAULT_CACHE_DIR,
    *,
    language: str = "es",
    embedder: Embedder | None = None,
    store: VectorStore | None = None,
    batch_size: int = 128,
) -> dict[str, int]:
    """End-to-end: download → sample → embed → upsert. Returns per-level counts."""
    tsv_path = download_sentences(language=language, cache_dir=cache_dir)
    docs = stratified_sample(tsv_path, per_level=per_level, language=language)
    if not docs:
        return {}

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

    counts: dict[str, int] = defaultdict(int)
    try:
        for i in range(0, len(docs), batch_size):
            chunk = docs[i : i + batch_size]
            embeddings = embedder.embed_documents([d["content_es"] for d in chunk])
            store.upsert(chunk, embeddings)
            for d in chunk:
                counts[d["level"]] += 1
            print(
                f"  ingested {i + len(chunk)} / {len(docs)}",
                file=sys.stderr,
                end="\r",
            )
        print(file=sys.stderr)
    finally:
        if owns_store:
            store.close()
        del owns_embedder

    return dict(counts)


def _main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--language", choices=sorted(TATOEBA_LANG_CODE), default="es",
        help="Target language (default: es)",
    )
    parser.add_argument(
        "--per-level", type=int, default=50,
        help="Max sentences per CEFR level (default: 50 — keeps a free-tier run under ~1 min)",
    )
    parser.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE_DIR)
    parser.add_argument(
        "--batch-size", type=int, default=128,
        help="Embedding batch size; bigger = fewer API requests (default: 128, Voyage max)",
    )
    args = parser.parse_args()

    counts = ingest_tatoeba(
        per_level=args.per_level,
        cache_dir=args.cache_dir,
        language=args.language,
        batch_size=args.batch_size,
    )
    total = sum(counts.values())
    print(f"Ingested {total} Tatoeba sentences ({args.language}):")
    for level in LEVELS:
        if level in counts:
            print(f"  {level}: {counts[level]}")
    return 0


if __name__ == "__main__":
    sys.exit(_main())
