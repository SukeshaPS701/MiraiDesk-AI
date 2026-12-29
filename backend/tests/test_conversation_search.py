
from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.database import Base
from app.models import User, Conversation, Message
from app.services import conversation_search_service as search_service


@pytest.fixture
def db_session():
    """Create an isolated in-memory SQLite database."""

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
    )

    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()

    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture
def mock_embeddings(monkeypatch):
    """Mock embeddings with deterministic semantic relevance."""

    def fake_embeddings(ai_client, texts):
        embeddings = {}

        for text in texts:
            normalized_text = text.lower()

            # Identify whether this is a message embedding or query embedding.
            is_message = normalized_text.startswith(
                "conversation title:"
            )

            # Exact chatbot query and matching message.
            if (
                normalized_text
                == "i am planning to build an ai chatbot."
                or "message: i am planning to build an ai chatbot."
                in normalized_text
            ):
                embeddings[text] = [1.0, 0.0]

            # MiraiDesk-AI project-related content.
            elif "miraidesk-ai" in normalized_text:
                embeddings[text] = [0.9, 0.1]

            # Chatbot-related content.
            elif "chatbot" in normalized_text:
                embeddings[text] = [0.8, 0.2]

            # General project-related content.
            elif "project" in normalized_text:
                embeddings[text] = [0.6, 0.4]

            # Unclassified messages receive a neutral embedding.
            elif is_message:
                embeddings[text] = [1.0, 0.0]

            # Unknown queries receive a different embedding.
            else:
                embeddings[text] = [0.0, 1.0]

        return embeddings

    def fake_cosine_similarity(first, second):
        return sum(
            a * b
            for a, b in zip(first, second)
        )

    monkeypatch.setattr(
        search_service,
        "get_cached_embeddings",
        fake_embeddings,
    )

    monkeypatch.setattr(
        search_service,
        "cosine_similarity",
        fake_cosine_similarity,
    )


def create_user(db, username, email):
    """Create a test user."""

    user = User(
        username=username,
        email=email,
        hashed_password="test-password",
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return user


def create_conversation(db, user_id, title, messages):
    """Create a conversation with test messages."""

    conversation = Conversation(
        title=title,
        user_id=user_id,
    )

    db.add(conversation)
    db.commit()
    db.refresh(conversation)

    for index, content in enumerate(messages):
        message = Message(
            conversation_id=conversation.id,
            role="user",
            content=content,
            created_at=(
                datetime.now(timezone.utc).replace(tzinfo=None)
                + timedelta(seconds=index)
            ),
        )

        db.add(message)

    db.commit()
    db.refresh(conversation)

    return conversation


def add_message(
    db,
    conversation_id,
    role,
    content,
    created_at,
):
    """Create a message with a specified role and timestamp."""

    message = Message(
        conversation_id=conversation_id,
        role=role,
        content=content,
        created_at=created_at,
    )

    db.add(message)
    db.commit()
    db.refresh(message)

    return message


def run_search(
    db,
    user_id,
    query,
    limit=10,
    role="all",
    start_date=None,
    end_date=None,
):
    """Execute conversation search using a mocked AI client."""

    return search_service.search_user_conversations(
        db=db,
        user_id=user_id,
        query=query,
        ai_client=object(),
        limit=limit,
        role=role,
        start_date=start_date,
        end_date=end_date,
    )


def test_exact_phrase_retrieval(db_session, mock_embeddings):
    """Exact phrase matches should appear at the top."""

    user = create_user(
        db_session,
        "search_user",
        "search@example.com",
    )

    conversation = create_conversation(
        db_session,
        user.id,
        "AI Chatbot Project",
        [
            "I am planning to build an AI chatbot.",
            "I want to use Python for this project.",
        ],
    )

    results = run_search(
        db_session,
        user.id,
        "I am planning to build an AI chatbot.",
    )

    assert len(results) > 0

    assert results[0]["conversation_id"] == conversation.id

    assert results[0]["content"] == (
        "I am planning to build an AI chatbot."
    )

    assert results[0]["similarity"] == 1.0


def test_user_isolation(db_session, mock_embeddings):
    """A user must never retrieve another user's messages."""

    user_one = create_user(
        db_session,
        "owner_one",
        "owner1@example.com",
    )

    user_two = create_user(
        db_session,
        "owner_two",
        "owner2@example.com",
    )

    create_conversation(
        db_session,
        user_one.id,
        "Private Conversation",
        [
            "This is a private message belonging to user one."
        ],
    )

    user_two_conversation = create_conversation(
        db_session,
        user_two.id,
        "User Two Conversation",
        [
            "This is a separate conversation."
        ],
    )

    results = run_search(
        db_session,
        user_two.id,
        "private message belonging to user one",
    )

    assert all(
        result["conversation_id"] == user_two_conversation.id
        for result in results
    )

    assert all(
        result["content"]
        != "This is a private message belonging to user one."
        for result in results
    )


def test_excludes_known_test_conversations(
    db_session,
    mock_embeddings,
):
    """Known development test conversations must be excluded."""

    user = create_user(
        db_session,
        "filter_user",
        "filter@example.com",
    )

    create_conversation(
        db_session,
        user.id,
        "Day 15 Test",
        [
            "This is a test message about a project."
        ],
    )

    valid_conversation = create_conversation(
        db_session,
        user.id,
        "Real Project Discussion",
        [
            "This is a real project discussion."
        ],
    )

    results = run_search(
        db_session,
        user.id,
        "project discussion",
    )

    conversation_ids = {
        result["conversation_id"]
        for result in results
    }

    assert valid_conversation.id in conversation_ids

    assert all(
        result["conversation_title"] != "Day 15 Test"
        for result in results
    )


def test_maximum_three_results_per_conversation(
    db_session,
    mock_embeddings,
):
    """No conversation should contribute more than three results."""

    user = create_user(
        db_session,
        "limit_user",
        "limit@example.com",
    )

    conversation = create_conversation(
        db_session,
        user.id,
        "Project Discussion",
        [
            "Project discussion message one.",
            "Project discussion message two.",
            "Project discussion message three.",
            "Project discussion message four.",
        ],
    )

    results = run_search(
        db_session,
        user.id,
        "project discussion",
        limit=10,
    )

    matching_results = [
        result
        for result in results
        if result["conversation_id"] == conversation.id
    ]

    assert len(matching_results) <= 3


def test_search_result_limit(db_session, mock_embeddings):
    """Search must respect the requested result limit."""

    user = create_user(
        db_session,
        "result_user",
        "result@example.com",
    )

    for index in range(4):
        create_conversation(
            db_session,
            user.id,
            f"Project Conversation {index}",
            [
                f"Project discussion message {index}."
            ],
        )

    results = run_search(
        db_session,
        user.id,
        "project discussion",
        limit=2,
    )

    assert len(results) <= 2


def test_miraidesk_keyword_extraction():
    """Distinctive project names should be retained as search keywords."""

    keywords = search_service._extract_keywords(
        "What did I work on in MiraiDesk-AI?"
    )

    assert "miraidesk-ai" in keywords


def test_miraidesk_project_search_prioritizes_project_messages(
    db_session,
    mock_embeddings,
):
    """Project-specific messages should rank above unrelated messages."""

    user = create_user(
        db_session,
        "miraidesk_user",
        "miraidesk@example.com",
    )

    project_conversation = create_conversation(
        db_session,
        user.id,
        "MiraiDesk-AI Development",
        [
            "I implemented semantic search in MiraiDesk-AI.",
            "I improved the MiraiDesk-AI conversation retrieval system.",
        ],
    )

    create_conversation(
        db_session,
        user.id,
        "General AI Discussion",
        [
            "Artificial intelligence is changing many industries.",
            "Machine learning models can classify data.",
        ],
    )

    results = run_search(
        db_session,
        user.id,
        "What did I work on in MiraiDesk-AI?",
    )

    assert len(results) > 0

    assert results[0]["conversation_id"] == project_conversation.id

    assert "MiraiDesk-AI" in results[0]["content"]


def test_unrelated_messages_are_not_returned_when_no_relevant_match(
    db_session,
    mock_embeddings,
):
    """Unrelated messages should not be treated as relevant matches."""

    user = create_user(
        db_session,
        "unrelated_user",
        "unrelated@example.com",
    )

    create_conversation(
        db_session,
        user.id,
        "Cooking Discussion",
        [
            "I enjoy cooking pasta and trying new recipes.",
            "My favorite food is vegetable biryani.",
        ],
    )

    results = run_search(
        db_session,
        user.id,
        "quantum computing architecture",
    )

    assert results == []


@pytest.mark.parametrize(
    "query",
    [
        "",
        " ",
        "a",
    ],
)
def test_rejects_short_queries(db_session, query):
    """Queries shorter than two characters must be rejected."""

    with pytest.raises(ValueError):
        run_search(
            db_session,
            user_id=1,
            query=query,
        )


def test_rejects_invalid_result_limit(db_session):
    """Invalid result limits must be rejected."""

    with pytest.raises(ValueError):
        run_search(
            db_session,
            user_id=1,
            query="project discussion",
            limit=20,
        )

def test_miraidesk_name_variants_are_normalized():
    """Different spellings of the project name should be searchable."""

    variants = [
        "MiraiDesk-AI",
        "MiraiDesk AI",
        "Mirai Desk AI",
    ]

    for variant in variants:
        keywords = search_service._extract_keywords(variant)

        assert "miraidesk-ai" in keywords


def test_summary_retrieval_returns_real_messages(
    db_session,
    mock_embeddings,
):
    """A matching summary should discover its conversation."""

    user = create_user(
        db_session,
        "summary_search_user",
        "summary_search@example.com",
    )

    conversation = create_conversation(
        db_session,
        user.id,
        "Development Discussion",
        [
            "Today I configured the application."
        ],
    )

    conversation.summary = (
        "MiraiDesk-AI backend development using FastAPI, "
        "SQLAlchemy, JWT authentication and semantic search."
    )
    db_session.commit()

    results = run_search(
        db_session,
        user.id,
        "MiraiDesk AI SQLAlchemy backend",
    )

    assert results

    assert all(
        result["conversation_id"] == conversation.id
        for result in results
    )

    assert all(
        result["content"] == "Today I configured the application."
        for result in results
    )


def test_summary_search_preserves_user_isolation(
    db_session,
    mock_embeddings,
):
    """A user's search must not discover another user's summary."""

    user_one = create_user(
        db_session,
        "summary_owner_one",
        "summary_owner1@example.com",
    )

    user_two = create_user(
        db_session,
        "summary_owner_two",
        "summary_owner2@example.com",
    )

    private_conversation = create_conversation(
        db_session,
        user_one.id,
        "Private Development",
        ["This is a private conversation."],
    )

    private_conversation.summary = (
        "MiraiDesk-AI backend SQLAlchemy development."
    )

    create_conversation(
        db_session,
        user_two.id,
        "My Conversation",
        ["This is an unrelated discussion."],
    )

    db_session.commit()

    results = run_search(
        db_session,
        user_two.id,
        "MiraiDesk AI SQLAlchemy backend",
    )

    assert all(
        result["conversation_id"] != private_conversation.id
        for result in results
    )


# ============================================================
# DAY 73: ROLE AND DATE FILTER TESTS
# ============================================================


def test_role_filter_returns_only_user_messages(
    db_session,
    mock_embeddings,
):
    """User role filter must exclude assistant messages."""

    user = create_user(
        db_session,
        "role_user",
        "role@example.com",
    )

    conversation = create_conversation(
        db_session,
        user.id,
        "Project Discussion",
        ["Project discussion from the user."],
    )

    add_message(
        db_session,
        conversation.id,
        "assistant",
        "Project discussion from the assistant.",
        datetime(2026, 12, 29, 10, 0, 0),
    )

    results = run_search(
        db_session,
        user.id,
        "project discussion",
        role="user",
    )

    assert results
    assert all(result["role"] == "user" for result in results)


def test_role_filter_returns_only_assistant_messages(
    db_session,
    mock_embeddings,
):
    """Assistant role filter must exclude user messages."""

    user = create_user(
        db_session,
        "assistant_user",
        "assistant@example.com",
    )

    conversation = create_conversation(
        db_session,
        user.id,
        "Project Discussion",
        ["Project discussion from the user."],
    )

    add_message(
        db_session,
        conversation.id,
        "assistant",
        "Project discussion from the assistant.",
        datetime(2026, 12, 29, 10, 0, 0),
    )

    results = run_search(
        db_session,
        user.id,
        "project discussion",
        role="assistant",
    )

    assert results
    assert all(
        result["role"] == "assistant"
        for result in results
    )


def test_date_filter_includes_start_and_end_dates(
    db_session,
    mock_embeddings,
):
    """Date filtering must include both selected calendar dates."""

    user = create_user(
        db_session,
        "date_user",
        "date@example.com",
    )

    conversation = Conversation(
        title="Project Discussion",
        user_id=user.id,
    )

    db_session.add(conversation)
    db_session.commit()
    db_session.refresh(conversation)

    add_message(
        db_session,
        conversation.id,
        "user",
        "Project discussion on the start date.",
        datetime(2026, 12, 1, 0, 0, 0),
    )

    add_message(
        db_session,
        conversation.id,
        "user",
        "Project discussion on the end date.",
        datetime(2026, 12, 2, 23, 59, 59, 999999),
    )

    add_message(
        db_session,
        conversation.id,
        "user",
        "Project discussion outside the date range.",
        datetime(2026, 12, 3, 0, 0, 0),
    )

    results = run_search(
        db_session,
        user.id,
        "project discussion",
        start_date=date(2026, 12, 1),
        end_date=date(2026, 12, 2),
    )

    contents = {
        result["content"]
        for result in results
    }

    assert "Project discussion on the start date." in contents
    assert "Project discussion on the end date." in contents
    assert "Project discussion outside the date range." not in contents


def test_combined_role_and_date_filters(
    db_session,
    mock_embeddings,
):
    """Role and date filters must work together."""

    user = create_user(
        db_session,
        "combined_user",
        "combined@example.com",
    )

    conversation = Conversation(
        title="Project Discussion",
        user_id=user.id,
    )

    db_session.add(conversation)
    db_session.commit()
    db_session.refresh(conversation)

    add_message(
        db_session,
        conversation.id,
        "assistant",
        "Project discussion assistant inside range.",
        datetime(2026, 12, 10, 12, 0, 0),
    )

    add_message(
        db_session,
        conversation.id,
        "user",
        "Project discussion user inside range.",
        datetime(2026, 12, 10, 13, 0, 0),
    )

    add_message(
        db_session,
        conversation.id,
        "assistant",
        "Project discussion assistant outside range.",
        datetime(2026, 12, 15, 12, 0, 0),
    )

    results = run_search(
        db_session,
        user.id,
        "project discussion",
        role="assistant",
        start_date=date(2026, 12, 10),
        end_date=date(2026, 12, 10),
    )

    assert results
    assert all(result["role"] == "assistant" for result in results)
    assert all(
        result["created_at"].date() == date(2026, 12, 10)
        for result in results
    )


@pytest.mark.parametrize(
    "invalid_role",
    ["admin", "system", "unknown", ""],
)
def test_rejects_invalid_roles(
    db_session,
    invalid_role,
):
    """Unsupported roles must be rejected."""

    with pytest.raises(ValueError):
        run_search(
            db_session,
            user_id=1,
            query="project discussion",
            role=invalid_role,
        )


def test_rejects_end_date_before_start_date(db_session):
    """End date must not be earlier than start date."""

    with pytest.raises(ValueError):
        run_search(
            db_session,
            user_id=1,
            query="project discussion",
            start_date=date(2026, 12, 20),
            end_date=date(2026, 12, 10),
        )


def test_date_filter_preserves_user_isolation(
    db_session,
    mock_embeddings,
):
    """Date filters must never expose another user's messages."""

    user_one = create_user(
        db_session,
        "date_owner_one",
        "date_owner1@example.com",
    )

    user_two = create_user(
        db_session,
        "date_owner_two",
        "date_owner2@example.com",
    )

    conversation_one = Conversation(
        title="Project Discussion",
        user_id=user_one.id,
    )

    conversation_two = Conversation(
        title="Project Discussion",
        user_id=user_two.id,
    )

    db_session.add_all([
        conversation_one,
        conversation_two,
    ])
    db_session.commit()
    db_session.refresh(conversation_one)
    db_session.refresh(conversation_two)

    add_message(
        db_session,
        conversation_one.id,
        "user",
        "Project discussion belonging to user one.",
        datetime(2026, 12, 10, 10, 0, 0),
    )

    add_message(
        db_session,
        conversation_two.id,
        "user",
        "Project discussion belonging to user two.",
        datetime(2026, 12, 10, 11, 0, 0),
    )

    results = run_search(
        db_session,
        user_two.id,
        "project discussion",
        start_date=date(2026, 12, 10),
        end_date=date(2026, 12, 10),
    )

    assert results
    assert all(
        result["conversation_id"] == conversation_two.id
        for result in results
    )
    assert all(
        "belonging to user one" not in result["content"]
        for result in results
    )


def test_role_filter_is_case_insensitive(
    db_session,
    mock_embeddings,
):
    """Role values should be normalized before searching."""

    user = create_user(
        db_session,
        "case_role_user",
        "case_role@example.com",
    )

    create_conversation(
        db_session,
        user.id,
        "Project Discussion",
        ["Project discussion from the user."],
    )

    results = run_search(
        db_session,
        user.id,
        "project discussion",
        role="USER",
    )

    assert results
    assert all(result["role"] == "user" for result in results)
