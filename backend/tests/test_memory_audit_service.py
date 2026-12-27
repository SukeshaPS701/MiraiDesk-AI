
from datetime import date, datetime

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


def create_test_audit_log(
    db,
    user_id,
    event_type,
    status,
    created_at,
    deleted_count=0,
):
    audit_log = MemoryAuditLog(
        user_id=user_id,
        event_type=event_type,
        status=status,
        deleted_count=deleted_count,
        created_at=created_at,
    )

    db.add(audit_log)
    db.commit()
    db.refresh(audit_log)

    return audit_log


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


# =========================================================
# DAY 58 FILTER TEST FIXTURE
# =========================================================

@pytest.fixture
def filtered_audit_data(db):
    user = create_test_user(db, "audit_filter_user")

    create_test_audit_log(
        db,
        user.id,
        "deletion_requested",
        "success",
        datetime(2026, 12, 1, 10, 0),
    )

    create_test_audit_log(
        db,
        user.id,
        "memories_deleted",
        "success",
        datetime(2026, 12, 2, 12, 30),
        deleted_count=5,
    )

    create_test_audit_log(
        db,
        user.id,
        "confirmation_rejected",
        "failed",
        datetime(2026, 12, 3, 14, 0),
    )

    create_test_audit_log(
        db,
        user.id,
        "confirmation_expired",
        "expired",
        datetime(2026, 12, 4, 16, 0),
    )

    return user


# =========================================================
# DAY 58 DATE FILTER TESTS
# =========================================================

def test_filter_audit_logs_by_start_date(
    db,
    filtered_audit_data,
):
    user = filtered_audit_data

    logs = get_user_memory_audit_logs(
        db=db,
        user_id=user.id,
        start_date=date(2026, 12, 3),
    )

    assert len(logs) == 2
    assert all(
        log.created_at.date() >= date(2026, 12, 3)
        for log in logs
    )


def test_filter_audit_logs_by_end_date(
    db,
    filtered_audit_data,
):
    user = filtered_audit_data

    logs = get_user_memory_audit_logs(
        db=db,
        user_id=user.id,
        end_date=date(2026, 12, 2),
    )

    assert len(logs) == 2
    assert all(
        log.created_at.date() <= date(2026, 12, 2)
        for log in logs
    )


def test_filter_audit_logs_by_date_range(
    db,
    filtered_audit_data,
):
    user = filtered_audit_data

    logs = get_user_memory_audit_logs(
        db=db,
        user_id=user.id,
        start_date=date(2026, 12, 2),
        end_date=date(2026, 12, 3),
    )

    assert len(logs) == 2


def test_end_date_includes_entire_day(
    db,
    filtered_audit_data,
):
    user = filtered_audit_data

    create_test_audit_log(
        db,
        user.id,
        "deletion_requested",
        "success",
        datetime(2026, 12, 3, 23, 59, 59),
    )

    logs = get_user_memory_audit_logs(
        db=db,
        user_id=user.id,
        end_date=date(2026, 12, 3),
    )

    # December 1: 1, December 2: 1, December 3: 2
    assert len(logs) == 4


# =========================================================
# DAY 58 EVENT TYPE FILTER TESTS
# =========================================================

def test_filter_audit_logs_by_event_type(
    db,
    filtered_audit_data,
):
    user = filtered_audit_data

    logs = get_user_memory_audit_logs(
        db=db,
        user_id=user.id,
        event_type="memories_deleted",
    )

    assert len(logs) == 1
    assert logs[0].event_type == "memories_deleted"


def test_unknown_event_type_returns_empty_list(
    db,
    filtered_audit_data,
):
    user = filtered_audit_data

    logs = get_user_memory_audit_logs(
        db=db,
        user_id=user.id,
        event_type="unknown_event",
    )

    assert logs == []


# =========================================================
# DAY 58 STATUS FILTER TESTS
# =========================================================

@pytest.mark.parametrize(
    "status, expected_count",
    [
        ("success", 2),
        ("failed", 1),
        ("expired", 1),
    ],
)
def test_filter_audit_logs_by_status(
    db,
    filtered_audit_data,
    status,
    expected_count,
):
    user = filtered_audit_data

    logs = get_user_memory_audit_logs(
        db=db,
        user_id=user.id,
        status=status,
    )

    assert len(logs) == expected_count
    assert all(log.status == status for log in logs)


# =========================================================
# DAY 58 SEARCH TESTS
# =========================================================

def test_search_audit_logs_by_event_type(
    db,
    filtered_audit_data,
):
    user = filtered_audit_data

    logs = get_user_memory_audit_logs(
        db=db,
        user_id=user.id,
        search="MEMORIES",
    )

    assert len(logs) == 1
    assert logs[0].event_type == "memories_deleted"


def test_search_audit_logs_ignores_empty_search(
    db,
    filtered_audit_data,
):
    user = filtered_audit_data

    logs = get_user_memory_audit_logs(
        db=db,
        user_id=user.id,
        search="   ",
    )

    assert len(logs) == 4


# =========================================================
# DAY 58 COMBINED FILTER TESTS
# =========================================================

def test_combined_audit_filters(
    db,
    filtered_audit_data,
):
    user = filtered_audit_data

    logs = get_user_memory_audit_logs(
        db=db,
        user_id=user.id,
        start_date=date(2026, 12, 2),
        end_date=date(2026, 12, 3),
        event_type="memories_deleted",
        status="success",
        search="memories",
    )

    assert len(logs) == 1
    assert logs[0].event_type == "memories_deleted"
    assert logs[0].status == "success"


def test_filters_preserve_user_isolation(
    db,
    filtered_audit_data,
):
    user1 = filtered_audit_data
    user2 = create_test_user(db, "another_filter_user")

    create_test_audit_log(
        db,
        user2.id,
        "memories_deleted",
        "success",
        datetime(2026, 12, 2, 12, 0),
    )

    logs = get_user_memory_audit_logs(
        db=db,
        user_id=user1.id,
        event_type="memories_deleted",
        status="success",
    )

    assert len(logs) == 1
    assert all(log.user_id == user1.id for log in logs)


def test_filters_preserve_pagination(
    db,
    filtered_audit_data,
):
    user = filtered_audit_data

    logs = get_user_memory_audit_logs(
        db=db,
        user_id=user.id,
        status="success",
        skip=1,
        limit=1,
    )

    assert len(logs) == 1
    assert logs[0].status == "success"
