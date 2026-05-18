from pathlib import Path

import pytest

from llc.rag.store import InMemoryStore
from llc.rag.tatoeba import (
    _passes_quality,
    ingest_tatoeba,
    parse_sentences,
    stratified_sample,
)

from .fakes import FakeEmbedder


SAMPLE_TSV = "\n".join(
    [
        "1\tspa\tHola.",
        "2\tspa\tMe llamo Carlos y vivo en Madrid.",
        "3\tspa\tSi tuviera más tiempo libre, viajaría por toda Sudamérica visitando ciudades.",
        "4\tspa\tEl gato duerme en el sofá.",
        "5\tspa\tOjalá venga pronto.",
        "6\tspa\t",  # empty text — skipped
        "7\tspa\tDurante años he estudiado idiomas y conocido culturas diferentes con curiosidad.",
        "8\tspa\thttps://example.com",  # filtered as URL
        "9\tspa\tEs",  # too short — filtered
        "10\tspa\tBuenos días, ¿cómo estás hoy?",
    ]
)


@pytest.fixture
def sample_tsv(tmp_path: Path) -> Path:
    path = tmp_path / "spa_sentences.tsv"
    path.write_text(SAMPLE_TSV, encoding="utf-8")
    return path


def test_parse_sentences_yields_id_and_text(sample_tsv):
    rows = list(parse_sentences(sample_tsv))
    ids = {sid for sid, _ in rows}
    assert "1" in ids and "4" in ids
    assert "6" not in ids


def test_quality_filter_rejects_short_long_and_urls():
    assert _passes_quality("Hola, mundo, todo bien.") is True
    assert _passes_quality("Es") is False
    assert _passes_quality("https://example.com lots of words here") is False
    assert _passes_quality("a " * 50) is False
    assert _passes_quality("...!?") is False


def test_stratified_sample_balances_across_levels(sample_tsv):
    docs = stratified_sample(sample_tsv, per_level=10)
    levels = {d["level"] for d in docs}
    assert "A1" in levels
    assert any(level in levels for level in ("B1", "B2"))


def test_stratified_sample_respects_per_level_cap(sample_tsv):
    docs = stratified_sample(sample_tsv, per_level=1)
    by_level: dict[str, int] = {}
    for d in docs:
        by_level[d["level"]] = by_level.get(d["level"], 0) + 1
    assert all(count <= 1 for count in by_level.values())


def test_ingest_tatoeba_end_to_end(sample_tsv, monkeypatch):
    monkeypatch.setattr(
        "llc.rag.tatoeba.download_sentences",
        lambda language="es", cache_dir=None: sample_tsv,
    )
    store = InMemoryStore()
    counts = ingest_tatoeba(
        per_level=10,
        embedder=FakeEmbedder(),
        store=store,
    )
    assert sum(counts.values()) == store.count()
    assert store.count() > 0


def test_ingest_tatoeba_ids_are_namespaced(sample_tsv, monkeypatch):
    monkeypatch.setattr(
        "llc.rag.tatoeba.download_sentences",
        lambda language="es", cache_dir=None: sample_tsv,
    )
    store = InMemoryStore()
    ingest_tatoeba(per_level=10, embedder=FakeEmbedder(), store=store)
    ids = list(store._docs.keys())
    assert all(i.startswith("tatoeba-es-") for i in ids)


FRENCH_SAMPLE_TSV = "\n".join(
    [
        "101\tfra\tBonjour.",
        "102\tfra\tJe m'appelle Carlos et j'habite à Paris.",
        "103\tfra\tIl faut que tu viennes vite.",  # subjunctive trigger → B1+
        "104\tfra\tJ'ai mangé une pomme.",  # passé composé → ≥ A2
        "105\tfra\tLe chat dort sur le canapé.",
    ]
)


@pytest.fixture
def french_sample_tsv(tmp_path: Path) -> Path:
    path = tmp_path / "fra_sentences.tsv"
    path.write_text(FRENCH_SAMPLE_TSV, encoding="utf-8")
    return path


def test_stratified_sample_for_french_tags_language_and_levels(french_sample_tsv):
    docs = stratified_sample(french_sample_tsv, per_level=10, language="fr")
    assert all(d["language"] == "fr" for d in docs)
    assert all(d["id"].startswith("tatoeba-fr-") for d in docs)
    # Subjunctive trigger sentence should land at B1 or B2.
    triggered = [d for d in docs if "il faut que" in d["content_es"].lower()]
    assert triggered, "expected the il-faut-que sentence to be sampled"
    assert triggered[0]["level"] in ("B1", "B2")


def test_ingest_tatoeba_french_end_to_end(french_sample_tsv, monkeypatch):
    captured: dict = {}

    def fake_download(language="es", cache_dir=None):
        captured["language"] = language
        return french_sample_tsv

    monkeypatch.setattr("llc.rag.tatoeba.download_sentences", fake_download)
    store = InMemoryStore()
    counts = ingest_tatoeba(
        per_level=10,
        language="fr",
        embedder=FakeEmbedder(),
        store=store,
    )
    assert captured["language"] == "fr"
    assert sum(counts.values()) == store.count()
    assert store.count() > 0
    # Every ingested row carries the French language tag.
    assert all(d["language"] == "fr" for d in store._docs.values())
