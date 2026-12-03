
from datetime import datetime
from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import memory as memory_module


# =========================================================
# TEST APP
# =========================================================

def create_test_app():
    """Create an isolated FastAPI app for memory API tests."""

    app = FastAPI()
    app.include_router(memory_module.router)

    # Mock authentication.
    app.dependency_overrides[
        memory_module.get_current_user
    ] = lambda: Mock(id=2)

    # Mock database dependency.
    app.dependency_overrides[
        memory_module.get_db
    ] = lambda: Mock()

    return app


# =========================================================
# SUCCESSFUL AUDIT HISTORY TESTS
# =========================================================

def test_get_memory_audit_logs_success(monkeypatch):
    """Authenticated users can retrieve their audit history."""

    audit_logs = [
        {
            "id": 1,
            "event_type": "deletion_requested",
            "status": "success",
            "deleted_count": 0,
            "created_at": datetime(2026, 12, 3, 10, 0, 0),
        },
        {
            "id": 2,
            "event_type": "memories_deleted",
            "status": "success",
            "deleted_count": 5,
            "created_at": datetime(2026, 12, 3, 10, 5, 0),
        },
    ]

    mock_service = Mock(return_value=audit_logs)

    monkeypatch.setattr(
        memory_module,
        "get_user_memory_audit_logs",
        mock_service,
    )

    app = create_test_app()

    with TestClient(app) as client:
        response = client.get("/memory/audit-logs")

    assert response.status_code == 200

    data = response.json()

    assert data["success"] is True
    assert len(data["data"]) == 2

    assert data["data"][0]["event_type"] == "deletion_requested"
    assert data["data"][1]["event_type"] == "memories_deleted"
    assert data["data"][1]["deleted_count"] == 5

    mock_service.assert_called_once_with(
        db=mock_service.call_args.kwargs["db"],
        user_id=2,
        skip=0,
        limit=20,
    )


def test_audit_history_uses_authenticated_user_id(monkeypatch):
    """The API must use the authenticated user's ID."""

    mock_service = Mock(return_value=[])

    monkeypatch.setattr(
        memory_module,
        "get_user_memory_audit_logs",
        mock_service,
    )

    app = create_test_app()

    with TestClient(app) as client:
        response = client.get("/memory/audit-logs")

    assert response.status_code == 200

    assert mock_service.call_args.kwargs["user_id"] == 2


def test_audit_history_supports_pagination(monkeypatch):
    """The API passes pagination parameters to the service."""

    mock_service = Mock(return_value=[])

    monkeypatch.setattr(
        memory_module,
        "get_user_memory_audit_logs",
        mock_service,
    )

    app = create_test_app()

    with TestClient(app) as client:
        response = client.get(
            "/memory/audit-logs?skip=10&limit=5"
        )

    assert response.status_code == 200

    mock_service.assert_called_once_with(
        db=mock_service.call_args.kwargs["db"],
        user_id=2,
        skip=10,
        limit=5,
    )


def test_audit_history_returns_empty_list(monkeypatch):
    """Users without audit history receive an empty list."""

    monkeypatch.setattr(
        memory_module,
        "get_user_memory_audit_logs",
        Mock(return_value=[]),
    )

    app = create_test_app()

    with TestClient(app) as client:
        response = client.get("/memory/audit-logs")

    assert response.status_code == 200
    assert response.json() == {
        "success": True,
        "data": [],
    }


# =========================================================
# PAGINATION VALIDATION TESTS
# =========================================================

@pytest.mark.parametrize(
    "query",
    [
        "?skip=-1",
        "?limit=0",
        "?limit=101",
    ],
)
def test_audit_history_rejects_invalid_pagination(query):
    """Invalid pagination values are rejected."""

    app = create_test_app()

    with TestClient(app) as client:
        response = client.get(
            f"/memory/audit-logs{query}"
        )

    assert response.status_code == 422


# =========================================================
# AUTHENTICATION TESTS
# =========================================================

def test_audit_history_without_authentication_returns_401():
    """Unauthenticated users cannot access audit history."""

    app = FastAPI()
    app.include_router(memory_module.router)

    app.dependency_overrides[
        memory_module.get_db
    ] = lambda: Mock()

    with TestClient(app) as client:
        response = client.get("/memory/audit-logs")

    assert response.status_code == 401
