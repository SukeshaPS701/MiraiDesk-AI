
from datetime import date
from unittest.mock import Mock, patch

import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient

import app.api.memory as memory_module


# =========================================================
# TEST APP SETUP
# =========================================================

def create_test_app(authenticated=True):
    app = FastAPI()
    app.include_router(memory_module.router)

    if authenticated:
        app.dependency_overrides[
            memory_module.get_current_user
        ] = lambda: Mock(id=2)

    app.dependency_overrides[
        memory_module.get_db
    ] = lambda: Mock()

    return app


# =========================================================
# BASIC API TESTS
# =========================================================

@patch.object(
    memory_module,
    "get_user_memory_audit_logs",
    return_value=[],
)
def test_get_memory_audit_logs_success(mock_service):
    app = create_test_app()
    client = TestClient(app)

    response = client.get("/memory/audit-logs")

    assert response.status_code == 200

    data = response.json()

    assert data["success"] is True
    assert data["data"] == []

    mock_service.assert_called_once_with(
        db=mock_service.call_args.kwargs["db"],
        user_id=2,
        skip=0,
        limit=20,
        start_date=None,
        end_date=None,
        event_type=None,
        status=None,
        search=None,
    )


@patch.object(
    memory_module,
    "get_user_memory_audit_logs",
    return_value=[],
)
def test_audit_history_uses_authenticated_user_id(mock_service):
    app = create_test_app()
    client = TestClient(app)

    response = client.get("/memory/audit-logs")

    assert response.status_code == 200
    assert mock_service.call_args.kwargs["user_id"] == 2


@patch.object(
    memory_module,
    "get_user_memory_audit_logs",
    return_value=[],
)
def test_audit_history_supports_pagination(mock_service):
    app = create_test_app()
    client = TestClient(app)

    response = client.get(
        "/memory/audit-logs?skip=10&limit=5"
    )

    assert response.status_code == 200

    mock_service.assert_called_once()

    call_args = mock_service.call_args.kwargs

    assert call_args["skip"] == 10
    assert call_args["limit"] == 5
    assert call_args["user_id"] == 2


@patch.object(
    memory_module,
    "get_user_memory_audit_logs",
    return_value=[],
)
def test_audit_history_returns_empty_list(mock_service):
    app = create_test_app()
    client = TestClient(app)

    response = client.get("/memory/audit-logs")

    assert response.status_code == 200
    assert response.json()["data"] == []


# =========================================================
# DAY 58 FILTER API TESTS
# =========================================================

@patch.object(
    memory_module,
    "get_user_memory_audit_logs",
    return_value=[],
)
def test_audit_history_supports_date_filters(mock_service):
    app = create_test_app()
    client = TestClient(app)

    response = client.get(
        "/memory/audit-logs"
        "?start_date=2026-12-01"
        "&end_date=2026-12-05"
    )

    assert response.status_code == 200

    call_args = mock_service.call_args.kwargs

    assert call_args["start_date"] == date(2026, 12, 1)
    assert call_args["end_date"] == date(2026, 12, 5)


@patch.object(
    memory_module,
    "get_user_memory_audit_logs",
    return_value=[],
)
def test_audit_history_supports_event_type_filter(mock_service):
    app = create_test_app()
    client = TestClient(app)

    response = client.get(
        "/memory/audit-logs?event_type=memories_deleted"
    )

    assert response.status_code == 200

    assert (
        mock_service.call_args.kwargs["event_type"]
        == "memories_deleted"
    )


@patch.object(
    memory_module,
    "get_user_memory_audit_logs",
    return_value=[],
)
def test_audit_history_supports_status_filter(mock_service):
    app = create_test_app()
    client = TestClient(app)

    response = client.get(
        "/memory/audit-logs?status=success"
    )

    assert response.status_code == 200

    assert mock_service.call_args.kwargs["status"] == "success"


@patch.object(
    memory_module,
    "get_user_memory_audit_logs",
    return_value=[],
)
def test_audit_history_supports_search_filter(mock_service):
    app = create_test_app()
    client = TestClient(app)

    response = client.get(
        "/memory/audit-logs?search=deletion"
    )

    assert response.status_code == 200

    assert mock_service.call_args.kwargs["search"] == "deletion"


@patch.object(
    memory_module,
    "get_user_memory_audit_logs",
    return_value=[],
)
def test_audit_history_supports_combined_filters(mock_service):
    app = create_test_app()
    client = TestClient(app)

    response = client.get(
        "/memory/audit-logs"
        "?skip=5"
        "&limit=10"
        "&start_date=2026-12-01"
        "&end_date=2026-12-05"
        "&event_type=memories_deleted"
        "&status=success"
        "&search=memories"
    )

    assert response.status_code == 200

    call_args = mock_service.call_args.kwargs

    assert call_args["user_id"] == 2
    assert call_args["skip"] == 5
    assert call_args["limit"] == 10
    assert call_args["start_date"] == date(2026, 12, 1)
    assert call_args["end_date"] == date(2026, 12, 5)
    assert call_args["event_type"] == "memories_deleted"
    assert call_args["status"] == "success"
    assert call_args["search"] == "memories"


# =========================================================
# INVALID INPUT TESTS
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
    app = create_test_app()
    client = TestClient(app)

    response = client.get(
        f"/memory/audit-logs{query}"
    )

    assert response.status_code == 422


def test_audit_history_rejects_invalid_date_range():
    app = create_test_app()
    client = TestClient(app)

    response = client.get(
        "/memory/audit-logs"
        "?start_date=2026-12-10"
        "&end_date=2026-12-01"
    )

    assert response.status_code == 422


def test_audit_history_rejects_invalid_date_format():
    app = create_test_app()
    client = TestClient(app)

    response = client.get(
        "/memory/audit-logs?start_date=invalid-date"
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "event_type",
    [
        "unknown_event",
        "invalid_type",
    ],
)
def test_audit_history_rejects_invalid_event_type(event_type):
    app = create_test_app()
    client = TestClient(app)

    response = client.get(
        f"/memory/audit-logs?event_type={event_type}"
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "status",
    [
        "unknown",
        "pending",
    ],
)
def test_audit_history_rejects_invalid_status(status):
    app = create_test_app()
    client = TestClient(app)

    response = client.get(
        f"/memory/audit-logs?status={status}"
    )

    assert response.status_code == 422


# =========================================================
# AUTHENTICATION TEST
# =========================================================

def test_audit_history_without_authentication_returns_401():
    app = create_test_app(authenticated=False)
    client = TestClient(app)

    response = client.get("/memory/audit-logs")

    assert response.status_code == 401
