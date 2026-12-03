
import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.database import Base
from app.models.user import User
from app.models.memory_audit_log import MemoryAuditLog

from app.services.memory_audit_service import (
    create_memory_audit_log,
    get_user_memory_audit_logs,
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


# =========================================================
# CREATE AUDIT LOG TESTS
# =========================================================

def test_create_memory_audit_log(db):
    user = create_test_user(db, "audit_user1")

    audit_log = create_memory_audit_log(
        db=db,
        user_id=user.id,
        event_type="deletion_requested",
        status="success",
    )

    assert audit_log.id is not None
    assert audit_log.user_id == user.id
    assert audit_log.event_type == "deletion_requested"
    assert audit_log.status == "success"
    assert audit_log.deleted_count == 0
    assert audit_log.created_at is not None


def test_create_audit_log_with_deleted_count(db):
    user = create_test_user(db, "audit_user2")

    audit_log = create_memory_audit_log(
        db=db,
        user_id=user.id,
        event_type="memories_deleted",
        status="success",
        deleted_count=5,
    )

    assert audit_log.deleted_count == 5


def test_create_audit_log_without_immediate_commit(db):
    user = create_test_user(db, "audit_user3")

    audit_log = create_memory_audit_log(
        db=db,
        user_id=user.id,
        event_type="memories_deleted",
        status="success",
        deleted_count=2,
        commit=False,
    )

    assert audit_log.id is None

    db.commit()

    assert audit_log.id is not None


# =========================================================
# USER ISOLATION TESTS
# =========================================================

def test_user_can_only_retrieve_own_audit_logs(db):
    user1 = create_test_user(db, "audit_user4")
    user2 = create_test_user(db, "audit_user5")

    create_memory_audit_log(
        db=db,
        user_id=user1.id,
        event_type="deletion_requested",
        status="success",
    )

    create_memory_audit_log(
        db=db,
        user_id=user2.id,
        event_type="memories_deleted",
        status="success",
        deleted_count=3,
    )

    user1_logs = get_user_memory_audit_logs(
        db=db,
        user_id=user1.id,
    )

    assert len(user1_logs) == 1
    assert user1_logs[0].user_id == user1.id
    assert user1_logs[0].event_type == "deletion_requested"


def test_user_with_no_audit_logs_gets_empty_list(db):
    user = create_test_user(db, "audit_user6")

    audit_logs = get_user_memory_audit_logs(
        db=db,
        user_id=user.id,
    )

    assert audit_logs == []


# =========================================================
# PAGINATION TESTS
# =========================================================

def test_audit_logs_support_pagination(db):
    user = create_test_user(db, "audit_user7")

    created_logs = []

    for index in range(5):
        audit_log = create_memory_audit_log(
            db=db,
            user_id=user.id,
            event_type=f"event_{index}",
            status="success",
        )

        created_logs.append(audit_log)

    audit_logs = get_user_memory_audit_logs(
        db=db,
        user_id=user.id,
        skip=1,
        limit=2,
    )

    assert len(audit_logs) == 2

    # Newest records should appear first.
    assert audit_logs[0].id == created_logs[3].id
    assert audit_logs[1].id == created_logs[2].id


def test_audit_log_limit_is_capped_at_100(db):
    user = create_test_user(db, "audit_user8")

    for index in range(105):
        create_memory_audit_log(
            db=db,
            user_id=user.id,
            event_type="deletion_requested",
            status="success",
        )

    audit_logs = get_user_memory_audit_logs(
        db=db,
        user_id=user.id,
        skip=0,
        limit=200,
    )

    assert len(audit_logs) == 100


def test_negative_skip_is_reset_to_zero(db):
    user = create_test_user(db, "audit_user9")

    create_memory_audit_log(
        db=db,
        user_id=user.id,
        event_type="deletion_requested",
        status="success",
    )

    audit_logs = get_user_memory_audit_logs(
        db=db,
        user_id=user.id,
        skip=-10,
        limit=20,
    )

    assert len(audit_logs) == 1
