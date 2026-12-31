
import logging
import math
import threading
import time

from collections import OrderedDict

from app.models.memory import Memory


logger = logging.getLogger("miraidesk.semantic_memory")


# =========================================================
# CONFIGURATION
# =========================================================

EMBEDDING_MODEL = "gemini-embedding-001"

ALLOWED_MEMORY_TYPES = (
    "goal",
    "favorite_language",
    "location",
)

# Experimental thresholds based on the Day 62 baseline.
# These are initial values, not universal relevance scores.
SIMILARITY_THRESHOLDS = {
    "goal": 0.55,
    "favorite_language": 0.60,
    "location": 0.485,
}

# Detect memory categories explicitly relevant to a query.
QUERY_CATEGORY_KEYWORDS = {
    "goal": (
        "career", "goal", "ambition", "future",
        "profession", "job", "roadmap", "become",
    ),
    "favorite_language": (
        "python", "programming language", "coding language",
        "favorite language", "favourite language",
        "programming skills",
    ),
    "location": (
        "location", "where do i live", "where am i from",
        "which city", "hometown", "my city",
    ),
}


def detect_query_memory_types(message):
    """
    Identify memory categories explicitly relevant to a query.
    Return None when no category is confidently identified.
    """

    normalized = message.lower()
    matched_types = []

    for memory_type, keywords in QUERY_CATEGORY_KEYWORDS.items():
        if any(keyword in normalized for keyword in keywords):
            matched_types.append(memory_type)

    return matched_types or None


# =========================================================
# EMBEDDING CACHE CONFIGURATION
# =========================================================

# Cache is process-local and disappears on restart.
EMBEDDING_CACHE_MAX_SIZE = 512

# Gemini maximum requests per embedding batch.
EMBEDDING_BATCH_SIZE = 100

# Cooldown between batches and after quota errors.
EMBEDDING_BATCH_COOLDOWN_SECONDS = 65

# Maximum attempts for a batch.
EMBEDDING_MAX_ATTEMPTS = 3

_embedding_cache = OrderedDict()
_embedding_cache_lock = threading.Lock()

# Thread-safe cache observability metrics.
_embedding_cache_metrics = {
    "hits": 0,
    "misses": 0,
    "generated_embeddings": 0,
    "evictions": 0,
    "generation_time_seconds": 0.0,
}


# =========================================================
# COSINE SIMILARITY
# =========================================================

def cosine_similarity(vector_a, vector_b):
    """Calculate cosine similarity between two vectors."""

    if len(vector_a) != len(vector_b):
        raise ValueError(
            "Embedding dimensions do not match."
        )

    dot_product = sum(
        a * b
        for a, b in zip(vector_a, vector_b)
    )

    norm_a = math.sqrt(
        sum(a * a for a in vector_a)
    )

    norm_b = math.sqrt(
        sum(b * b for b in vector_b)
    )

    if norm_a == 0 or norm_b == 0:
        return 0.0

    return dot_product / (norm_a * norm_b)


# =========================================================
# EMBEDDING CACHE
# =========================================================

def get_cached_embeddings(
    ai_client,
    texts,
):
    """
    Retrieve embeddings from the process-local cache.

    Generate embeddings only for texts that are not
    already cached.

    Tracks:
    - Cache hits.
    - Cache misses.
    - Successfully generated embeddings.
    - LRU evictions.
    - Gemini API generation time.

    Cache keys include the model and exact normalized text.

    Missing embeddings are generated in batches of
    at most EMBEDDING_BATCH_SIZE requests.

    Quota errors receive a cooldown and limited retries.
    """

    if ai_client is None:
        raise ValueError(
            "Gemini client is unavailable."
        )

    results = {}

    unique_texts = list(dict.fromkeys(
        text.strip()
        for text in texts
        if isinstance(text, str) and text.strip()
    ))

    missing_texts = []

    # -----------------------------------------------------
    # CHECK CACHE AND RECORD METRICS
    # -----------------------------------------------------

    with _embedding_cache_lock:

        for text in unique_texts:

            cache_key = (
                EMBEDDING_MODEL,
                text,
            )

            cached_vector = _embedding_cache.get(
                cache_key
            )

            if cached_vector is not None:

                _embedding_cache.move_to_end(
                    cache_key
                )

                results[text] = cached_vector

                _embedding_cache_metrics["hits"] += 1

            else:

                missing_texts.append(text)

                _embedding_cache_metrics["misses"] += 1

    # -----------------------------------------------------
    # GENERATE ONLY MISSING EMBEDDINGS
    # -----------------------------------------------------

    if missing_texts:

        generated_vectors = {}

        # Process missing texts in batches of at most 100.
        for start in range(
            0,
            len(missing_texts),
            EMBEDDING_BATCH_SIZE,
        ):

            batch_texts = missing_texts[
                start:start + EMBEDDING_BATCH_SIZE
            ]

            # Wait between batches.
            if start > 0:

                logger.info(
                    "Waiting %s seconds before next "
                    "Gemini embedding batch.",
                    EMBEDDING_BATCH_COOLDOWN_SECONDS,
                )

                time.sleep(
                    EMBEDDING_BATCH_COOLDOWN_SECONDS
                )

            logger.info(
                "Generating embeddings: batch_size=%s "
                "total_missing=%s",
                len(batch_texts),
                len(missing_texts),
            )

            response = None

            # -------------------------------------------------
            # QUOTA-AWARE RETRY
            # -------------------------------------------------

            for attempt in range(EMBEDDING_MAX_ATTEMPTS):

                started_at = time.perf_counter()

                try:

                    response = ai_client.models.embed_content(
                        model=EMBEDDING_MODEL,
                        contents=batch_texts,
                    )

                    break

                except Exception as error:

                    status_code = getattr(
                        error,
                        "code",
                        None,
                    )

                    if status_code is None:
                        status_code = getattr(
                            error,
                            "status_code",
                            None,
                        )

                    if (
                        status_code == 429
                        and attempt < EMBEDDING_MAX_ATTEMPTS - 1
                    ):

                        logger.warning(
                            "Gemini quota reached. "
                            "Retrying after %s seconds. "
                            "Attempt %s/%s.",
                            EMBEDDING_BATCH_COOLDOWN_SECONDS,
                            attempt + 1,
                            EMBEDDING_MAX_ATTEMPTS,
                        )

                        time.sleep(
                            EMBEDDING_BATCH_COOLDOWN_SECONDS
                        )

                    else:
                        raise

                finally:

                    elapsed = (
                        time.perf_counter() - started_at
                    )

                    with _embedding_cache_lock:

                        _embedding_cache_metrics[
                            "generation_time_seconds"
                        ] += elapsed

            if response is None:
                raise RuntimeError(
                    "Gemini embedding request failed."
                )

            embeddings = response.embeddings

            if (
                not embeddings
                or len(embeddings) != len(batch_texts)
            ):
                raise ValueError(
                    "Invalid Gemini embedding response."
                )

            batch_vectors = {}

            for index, text in enumerate(batch_texts):

                vector = tuple(
                    embeddings[index].values
                )

                if not vector:
                    raise ValueError(
                        "Gemini returned an empty embedding."
                    )

                batch_vectors[text] = vector

            generated_vectors.update(batch_vectors)

            with _embedding_cache_lock:

                _embedding_cache_metrics[
                    "generated_embeddings"
                ] += len(batch_vectors)

        # -----------------------------------------------------
        # STORE IN CACHE
        # -----------------------------------------------------

        # Cache only after every batch succeeds.
        with _embedding_cache_lock:

            for text, vector in generated_vectors.items():

                cache_key = (
                    EMBEDDING_MODEL,
                    text,
                )

                _embedding_cache[cache_key] = vector

                _embedding_cache.move_to_end(
                    cache_key
                )

                while (
                    len(_embedding_cache)
                    > EMBEDDING_CACHE_MAX_SIZE
                ):

                    _embedding_cache.popitem(
                        last=False
                    )

                    _embedding_cache_metrics[
                        "evictions"
                    ] += 1

                results[text] = vector

    return results


# =========================================================
# CACHE MANAGEMENT
# =========================================================

def clear_embedding_cache():
    """
    Clear cached embeddings and reset cache metrics.
    """

    with _embedding_cache_lock:

        _embedding_cache.clear()

        for metric in _embedding_cache_metrics:
            _embedding_cache_metrics[metric] = 0

    logger.info(
        "Semantic embedding cache and metrics cleared."
    )


def get_embedding_cache_stats():
    """
    Return cache size, lookup metrics, hit rate,
    generation count, eviction count, and API time.
    """

    with _embedding_cache_lock:

        hits = _embedding_cache_metrics["hits"]
        misses = _embedding_cache_metrics["misses"]

        total_lookups = hits + misses

        hit_rate = (
            hits / total_lookups * 100
            if total_lookups
            else 0.0
        )

        return {
            "entries": len(_embedding_cache),
            "maximum_entries": EMBEDDING_CACHE_MAX_SIZE,
            "hits": hits,
            "misses": misses,
            "hit_rate": round(hit_rate, 2),
            "generated_embeddings": (
                _embedding_cache_metrics[
                    "generated_embeddings"
                ]
            ),
            "evictions": (
                _embedding_cache_metrics["evictions"]
            ),
            "generation_time_seconds": round(
                _embedding_cache_metrics[
                    "generation_time_seconds"
                ],
                6,
            ),
        }


# =========================================================
# SEMANTIC MEMORY RETRIEVAL
# =========================================================

def retrieve_semantic_memories(
    db,
    user_id,
    message,
    ai_client,
    limit=2,
):
    """
    Retrieve relevant memories using semantic similarity.

    Features:
    - Authenticated user isolation.
    - Approved memory categories only.
    - Latest memory per category.
    - Gemini embedding generation.
    - Process-local embedding caching.
    - Category-specific relevance thresholds.
    - Similarity confidence logging.
    - Highest-relevance-first ranking.

    Returns:
        List of Memory objects when retrieval succeeds.
        None when embedding retrieval fails.
        Empty list when no relevant memories exist.

    Database records are never modified.
    """

    if (
        not isinstance(message, str)
        or not message.strip()
    ):
        return []

    if ai_client is None:
        return None

    try:

        # -------------------------------------------------
        # VALIDATE LIMIT
        # -------------------------------------------------

        limit = max(
            1,
            min(int(limit), len(ALLOWED_MEMORY_TYPES)),
        )

        # -------------------------------------------------
        # FETCH AUTHORIZED MEMORIES
        # -------------------------------------------------

        records = (
            db.query(Memory)
            .filter(
                Memory.user_id == user_id,
                Memory.memory_type.in_(
                    ALLOWED_MEMORY_TYPES
                ),
            )
            .order_by(
                Memory.created_at.desc()
            )
            .all()
        )

        # -------------------------------------------------
        # KEEP LATEST MEMORY PER CATEGORY
        # -------------------------------------------------

        latest_by_type = {}

        for memory in records:

            if memory.memory_type not in latest_by_type:

                latest_by_type[
                    memory.memory_type
                ] = memory

        memories = list(
            latest_by_type.values()
        )

        if not memories:
            return []

        # Narrow candidates when the query clearly identifies a category.
        # Otherwise, retain semantic ranking across all approved categories.
        preferred_types = detect_query_memory_types(message)

        if preferred_types:
            memories = [
                memory
                for memory in memories
                if memory.memory_type in preferred_types
            ]

        if not memories:
            return []

        # -------------------------------------------------
        # GET CACHED OR NEW EMBEDDINGS
        # -------------------------------------------------

        query_text = message.strip()

        texts = [
            query_text
        ] + [
            memory.content.strip()
            for memory in memories
        ]

        embeddings = get_cached_embeddings(
            ai_client=ai_client,
            texts=texts,
        )

        query_vector = embeddings.get(
            query_text
        )

        if query_vector is None:
            raise ValueError(
                "Query embedding was not generated."
            )

        # -------------------------------------------------
        # CALCULATE AND RANK SIMILARITY
        # -------------------------------------------------

        ranked_memories = []

        for memory in memories:

            memory_text = memory.content.strip()

            memory_vector = embeddings.get(
                memory_text
            )

            if memory_vector is None:
                logger.warning(
                    "Missing cached embedding for memory "
                    "category=%s user_id=%s",
                    memory.memory_type,
                    user_id,
                )
                continue

            similarity = cosine_similarity(
                query_vector,
                memory_vector,
            )

            threshold = SIMILARITY_THRESHOLDS.get(
                memory.memory_type,
                1.0,
            )

            ranked_memories.append({
                "memory": memory,
                "similarity": similarity,
                "threshold": threshold,
            })

        # -------------------------------------------------
        # HIGHEST SIMILARITY FIRST
        # -------------------------------------------------

        ranked_memories.sort(
            key=lambda item: item["similarity"],
            reverse=True,
        )

        # -------------------------------------------------
        # RELEVANCE FILTERING
        # -------------------------------------------------

        selected_memories = []

        for item in ranked_memories:

            memory = item["memory"]
            similarity = item["similarity"]
            threshold = item["threshold"]

            accepted = similarity >= threshold

            logger.info(
                "Memory relevance: user_id=%s "
                "category=%s similarity=%.4f "
                "threshold=%.4f accepted=%s",
                user_id,
                memory.memory_type,
                similarity,
                threshold,
                accepted,
            )

            if accepted:
                selected_memories.append(
                    memory
                )

            if len(selected_memories) >= limit:
                break

        # -------------------------------------------------
        # RETRIEVAL SUMMARY
        # -------------------------------------------------

        logger.info(
            "Semantic retrieval completed: "
            "user_id=%s candidates=%s selected=%s",
            user_id,
            len(memories),
            len(selected_memories),
        )

        return selected_memories

    except Exception:

        logger.exception(
            "Semantic memory retrieval failed "
            "for user_id=%s.",
            user_id,
        )

        return None
