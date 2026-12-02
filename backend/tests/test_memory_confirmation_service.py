
from datetime import datetime, timedelta

import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.database import Base
from app.models.user import User
from app.models.memory import Memory
from app.models.memory_deletion_request import MemoryDeletionRequest

from app.services.memory_confirmation_service import (
    CONFIRMATION_PHRASE,
    create_memory_deletion_request,
    confirm_memory_deletion,
)


# =========================================================
# TEST DATABASE FIXTURE
# =========================================================

@pytest.fixture
def db():
    """Create an isolated in-memory SQLite database for each test."""

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=engine)

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
    )

    session = TestingSessionLocal()

    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


# =========================================================
# TEST HELPERS
# =========================================================

def create_test_user(db, username):
    user = User(
        username=username,
        email=f"{username}@example.com",
        hashed_password="test-password",
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return user


def create_test_memory(db, user_id, content):
    memory = Memory(
        user_id=user_id,
        memory_type="goal",
        content=content,
    )

    db.add(memory)
    db.commit()
    db.refresh(memory)

    return memory


# =========================================================
# CREATE CONFIRMATION REQUEST TESTS
# =========================================================

def test_create_memory_deletion_request(db):
    user = create_test_user(db, "user1")

    request = create_memory_deletion_request(
        db=db,
        user_id=user.id,
    )

    assert request.id is not None
    assert request.user_id == user.id
    assert request.confirmation_token
    assert request.is_used is False
    assert request.expires_at > request.created_at


def test_create_request_invalidates_previous_pending_request(db):
    user = create_test_user(db, "user2")

    first_request = create_memory_deletion_request(
        db=db,
        user_id=user.id,
    )

    second_request = create_memory_deletion_request(
        db=db,
        user_id=user.id,
    )

    db.refresh(first_request)

    assert first_request.is_used is True
    assert second_request.is_used is False
    assert first_request.confirmation_token != second_request.confirmation_token


# =========================================================
# SUCCESSFUL DELETION TESTS
# =========================================================

def test_confirm_deletion_removes_only_current_users_memories(db):
    user1 = create_test_user(db, "user3")
    user2 = create_test_user(db, "user4")

    create_test_memory(db, user1.id, "User 1 memory A")
    create_test_memory(db, user1.id, "User 1 memory B")
    create_test_memory(db, user2.id, "User 2 private memory")

    request = create_memory_deletion_request(
        db=db,
        user_id=user1.id,
    )

    result = confirm_memory_deletion(
        db=db,
        user_id=user1.id,
        confirmation_token=request.confirmation_token,
        confirmation_phrase=CONFIRMATION_PHRASE,
    )

    assert result["success"] is True
    assert result["status"] == "success"
    assert result["deleted_count"] == 2

    remaining_memories = (
        db.query(Memory)
        .filter(Memory.user_id == user2.id)
        .all()
    )

    assert len(remaining_memories) == 1
    assert remaining_memories[0].content == "User 2 private memory"

    db.refresh(request)
    assert request.is_used is True


def test_successful_deletion_with_no_memories(db):
    user = create_test_user(db, "user5")

    request = create_memory_deletion_request(
        db=db,
        user_id=user.id,
    )

    result = confirm_memory_deletion(
        db=db,
        user_id=user.id,
        confirmation_token=request.confirmation_token,
        confirmation_phrase=CONFIRMATION_PHRASE,
    )

    assert result["success"] is True
    assert result["deleted_count"] == 0

    db.refresh(request)
    assert request.is_used is True


# =========================================================
# INVALID CONFIRMATION TESTS
# =========================================================

def test_invalid_confirmation_phrase_does_not_delete_memories(db):
    user = create_test_user(db, "user6")

    create_test_memory(db, user.id, "Important memory")

    request = create_memory_deletion_request(
        db=db,
        user_id=user.id,
    )

    result = confirm_memory_deletion(
        db=db,
        user_id=user.id,
        confirmation_token=request.confirmation_token,
        confirmation_phrase="yes",
    )

    assert result["success"] is False
    assert result["status"] == "invalid_confirmation"
    assert result["deleted_count"] == 0

    assert db.query(Memory).filter(
        Memory.user_id == user.id
    ).count() == 1

    db.refresh(request)
    assert request.is_used is False


def test_invalid_token_does_not_delete_memories(db):
    user = create_test_user(db, "user7")

    create_test_memory(db, user.id, "Important memory")

    result = confirm_memory_deletion(
        db=db,
        user_id=user.id,
        confirmation_token="invalid-token",
        confirmation_phrase=CONFIRMATION_PHRASE,
    )

    assert result["success"] is False
    assert result["status"] == "not_found"
    assert result["deleted_count"] == 0

    assert db.query(Memory).filter(
        Memory.user_id == user.id
    ).count() == 1


def test_empty_token_does_not_delete_memories(db):
    user = create_test_user(db, "user8")

    create_test_memory(db, user.id, "Important memory")

    result = confirm_memory_deletion(
        db=db,
        user_id=user.id,
        confirmation_token="",
        confirmation_phrase=CONFIRMATION_PHRASE,
    )

    assert result["success"] is False
    assert result["status"] == "invalid_confirmation"

    assert db.query(Memory).filter(
        Memory.user_id == user.id
    ).count() == 1


# =========================================================
# USER ISOLATION TESTS
# =========================================================

def test_user_cannot_use_another_users_confirmation_token(db):
    user1 = create_test_user(db, "user9")
    user2 = create_test_user(db, "user10")

    create_test_memory(db, user1.id, "User 1 memory")
    create_test_memory(db, user2.id, "User 2 memory")

    request = create_memory_deletion_request(
        db=db,
        user_id=user1.id,
    )

    result = confirm_memory_deletion(
        db=db,
        user_id=user2.id,
        confirmation_token=request.confirmation_token,
        confirmation_phrase=CONFIRMATION_PHRASE,
    )

    assert result["success"] is False
    assert result["status"] == "not_found"

    assert db.query(Memory).count() == 2

    db.refresh(request)
    assert request.is_used is False


# =========================================================
# EXPIRATION TESTS
# =========================================================

def test_expired_confirmation_does_not_delete_memories(db):
    user = create_test_user(db, "user11")

    create_test_memory(db, user.id, "Important memory")

    request = create_memory_deletion_request(
        db=db,
        user_id=user.id,
    )

    request.expires_at = datetime.utcnow() - timedelta(minutes=1)
    db.commit()

    result = confirm_memory_deletion(
        db=db,
        user_id=user.id,
        confirmation_token=request.confirmation_token,
        confirmation_phrase=CONFIRMATION_PHRASE,
    )

    assert result["success"] is False
    assert result["status"] == "expired"
    assert result["deleted_count"] == 0

    assert db.query(Memory).filter(
        Memory.user_id == user.id
    ).count() == 1

    db.refresh(request)
    assert request.is_used is True


# =========================================================
# SINGLE-USE CONFIRMATION TESTS
# =========================================================

def test_confirmation_token_can_only_be_used_once(db):
    user = create_test_user(db, "user12")

    create_test_memory(db, user.id, "Important memory")

    request = create_memory_deletion_request(
        db=db,
        user_id=user.id,
    )

    first_result = confirm_memory_deletion(
        db=db,
        user_id=user.id,
        confirmation_token=request.confirmation_token,
        confirmation_phrase=CONFIRMATION_PHRASE,
    )

    second_result = confirm_memory_deletion(
        db=db,
        user_id=user.id,
        confirmation_token=request.confirmation_token,
        confirmation_phrase=CONFIRMATION_PHRASE,
    )

    assert first_result["success"] is True
    assert first_result["deleted_count"] == 1

    assert second_result["success"] is False
    assert second_result["status"] == "not_found"
    assert second_result["deleted_count"] == 0


# =========================================================
# TRANSACTION ROLLBACK TEST
# =========================================================

def test_failed_deletion_rolls_back_memory_and_confirmation(db, monkeypatch):
    user = create_test_user(db, "user13")

    create_test_memory(db, user.id, "Important memory")

    request = create_memory_deletion_request(
        db=db,
        user_id=user.id,
    )

    def raise_commit_error(*args, **kwargs):
        raise RuntimeError("Simulated commit failure")

    monkeypatch.setattr(db, "commit", raise_commit_error)

    with pytest.raises(RuntimeError, match="Simulated commit failure"):
        confirm_memory_deletion(
            db=db,
            user_id=user.id,
            confirmation_token=request.confirmation_token,
            confirmation_phrase=CONFIRMATION_PHRASE,
        )

    # Restore normal commit behavior after rollback.
    monkeypatch.undo()

    assert db.query(Memory).filter(
        Memory.user_id == user.id
    ).count() == 1

    db.refresh(request)
    assert request.is_used is False
