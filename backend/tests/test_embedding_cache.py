
from unittest.mock import Mock

import pytest

from app.services import semantic_memory_service as semantic


@pytest.fixture(autouse=True)
def reset_embedding_cache():
    semantic.clear_embedding_cache()
    yield
    semantic.clear_embedding_cache()


def make_client(vectors):
    client = Mock()

    response = Mock()
    response.embeddings = [
        Mock(values=vector)
        for vector in vectors
    ]

    client.models.embed_content.return_value = response

    return client


def test_cache_generates_embedding_on_first_request():
    client = make_client([[0.1, 0.2, 0.3]])

    result = semantic.get_cached_embeddings(
        client,
        ["hello"],
    )

    assert result["hello"] == (0.1, 0.2, 0.3)
    client.models.embed_content.assert_called_once()


def test_cache_reuses_embedding_on_second_request():
    client = make_client([[0.1, 0.2, 0.3]])

    first = semantic.get_cached_embeddings(
        client,
        ["hello"],
    )

    second = semantic.get_cached_embeddings(
        client,
        ["hello"],
    )

    assert first["hello"] == second["hello"]
    client.models.embed_content.assert_called_once()


def test_cache_removes_duplicate_and_empty_texts():
    client = make_client([[0.1, 0.2, 0.3]])

    result = semantic.get_cached_embeddings(
        client,
        ["hello", "hello", " ", "", None],
    )

    assert list(result.keys()) == ["hello"]
    client.models.embed_content.assert_called_once()


def test_cache_clear_removes_existing_entries():
    client = make_client([[0.1, 0.2, 0.3]])

    semantic.get_cached_embeddings(
        client,
        ["hello"],
    )

    semantic.clear_embedding_cache()

    stats = semantic.get_embedding_cache_stats()

    assert stats["entries"] == 0


def test_cache_rejects_missing_ai_client():
    with pytest.raises(ValueError, match="Gemini client is unavailable"):
        semantic.get_cached_embeddings(
            None,
            ["hello"],
        )

def test_cache_tracks_hits_misses_and_hit_rate():
    client = make_client([[0.1, 0.2, 0.3]])

    semantic.get_cached_embeddings(
        client,
        ["hello"],
    )

    semantic.get_cached_embeddings(
        client,
        ["hello"],
    )

    stats = semantic.get_embedding_cache_stats()

    assert stats["hits"] == 1
    assert stats["misses"] == 1
    assert stats["hit_rate"] == 50.0
    assert stats["generated_embeddings"] == 1
    assert stats["entries"] == 1


def test_cache_resets_metrics_when_cleared():
    client = make_client([[0.1, 0.2, 0.3]])

    semantic.get_cached_embeddings(
        client,
        ["hello"],
    )

    semantic.clear_embedding_cache()

    stats = semantic.get_embedding_cache_stats()

    assert stats["entries"] == 0
    assert stats["hits"] == 0
    assert stats["misses"] == 0
    assert stats["generated_embeddings"] == 0
    assert stats["evictions"] == 0
    assert stats["generation_time_seconds"] == 0.0


def test_cache_records_lru_eviction(monkeypatch):
    monkeypatch.setattr(
        semantic,
        "EMBEDDING_CACHE_MAX_SIZE",
        2,
    )

    client = make_client([
        [0.1, 0.2, 0.3],
        [0.4, 0.5, 0.6],
        [0.7, 0.8, 0.9],
    ])

    semantic.get_cached_embeddings(
        client,
        ["first", "second", "third"],
    )

    stats = semantic.get_embedding_cache_stats()

    assert stats["entries"] == 2
    assert stats["evictions"] == 1
    assert stats["generated_embeddings"] == 3

    assert (
        semantic.EMBEDDING_MODEL,
        "first",
    ) not in semantic._embedding_cache


def test_failed_embedding_request_does_not_cache_vectors():
    client = Mock()

    client.models.embed_content.side_effect = RuntimeError(
        "Simulated Gemini failure"
    )

    with pytest.raises(
        RuntimeError,
        match="Simulated Gemini failure",
    ):
        semantic.get_cached_embeddings(
            client,
            ["hello"],
        )

    stats = semantic.get_embedding_cache_stats()

    assert stats["entries"] == 0
    assert stats["generated_embeddings"] == 0


def test_cache_returns_zero_hit_rate_when_empty():
    stats = semantic.get_embedding_cache_stats()

    assert stats["hits"] == 0
    assert stats["misses"] == 0
    assert stats["hit_rate"] == 0.0

def test_concurrent_requests_do_not_corrupt_cache():
    import threading

    client = make_client([[0.1, 0.2, 0.3]])

    results = []
    errors = []

    def worker():
        try:
            result = semantic.get_cached_embeddings(
                client,
                ["shared text"],
            )
            results.append(result)
        except Exception as error:
            errors.append(error)

    threads = [
        threading.Thread(target=worker)
        for _ in range(5)
    ]

    for thread in threads:
        thread.start()

    for thread in threads:
        thread.join()

    assert not errors
    assert len(results) == 5

    for result in results:
        assert result["shared text"] == (0.1, 0.2, 0.3)

    assert semantic.get_embedding_cache_stats()["entries"] == 1
