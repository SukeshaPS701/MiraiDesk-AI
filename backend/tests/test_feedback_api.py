
from datetime import datetime
from unittest.mock import Mock

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import feedback as feedback_module
from app.services import feedback_service


def create_test_app():
    app = FastAPI()
    app.include_router(feedback_module.router)

    app.dependency_overrides[
        feedback_module.get_current_user
    ] = lambda: Mock(id=2)

    app.dependency_overrides[
        feedback_module.get_db
    ] = lambda: Mock()

    return app


def make_feedback():
    return Mock(
        id=10,
        user_id=2,
        message_id=102,
        rating="helpful",
        comment="Great explanation",
        created_at=datetime(2026, 12, 21, 10, 0, 0),
        updated_at=datetime(2026, 12, 21, 10, 0, 0),
    )


def test_submit_feedback_success(monkeypatch):
    feedback = make_feedback()
    service = Mock(return_value=feedback)

    monkeypatch.setattr(
        feedback_module,
        "submit_feedback",
        service,
    )

    app = create_test_app()

    with TestClient(app) as client:
        response = client.post(
            "/feedback/102",
            json={
                "rating": "helpful",
                "comment": "Great explanation",
            },
        )

    assert response.status_code == 200
    assert response.json()["success"] is True
    assert response.json()["data"]["rating"] == "helpful"

    service.assert_called_once()


def test_submit_feedback_not_found(monkeypatch):
    service = Mock(return_value=None)

    monkeypatch.setattr(
        feedback_module,
        "submit_feedback",
        service,
    )

    app = create_test_app()

    with TestClient(app) as client:
        response = client.post(
            "/feedback/999",
            json={"rating": "helpful"},
        )

    assert response.status_code == 404
    assert response.json()["detail"] == "Assistant message not found"


def test_invalid_rating_returns_422():
    app = create_test_app()

    with TestClient(app) as client:
        response = client.post(
            "/feedback/102",
            json={"rating": "excellent"},
        )

    assert response.status_code == 422


def test_feedback_comment_too_long_returns_422():
    app = create_test_app()

    with TestClient(app) as client:
        response = client.post(
            "/feedback/102",
            json={
                "rating": "helpful",
                "comment": "x" * 1001,
            },
        )

    assert response.status_code == 422


def test_get_feedback_success(monkeypatch):
    feedback = make_feedback()
    service = Mock(return_value=feedback)

    monkeypatch.setattr(
        feedback_module,
        "get_feedback_for_message",
        service,
    )

    app = create_test_app()

    with TestClient(app) as client:
        response = client.get("/feedback/102")

    assert response.status_code == 200
    assert response.json()["data"]["rating"] == "helpful"

    service.assert_called_once()


def test_get_feedback_not_yet_submitted(monkeypatch):
    monkeypatch.setattr(
        feedback_module,
        "get_feedback_for_message",
        Mock(return_value=None),
    )

    monkeypatch.setattr(
        feedback_service,
        "get_owned_assistant_message",
        Mock(return_value=Mock(id=102)),
    )

    app = create_test_app()

    with TestClient(app) as client:
        response = client.get("/feedback/102")

    assert response.status_code == 200
    assert response.json() == {
        "success": True,
        "data": None,
    }


def test_get_feedback_inaccessible_message_returns_404(monkeypatch):
    monkeypatch.setattr(
        feedback_module,
        "get_feedback_for_message",
        Mock(return_value=None),
    )

    monkeypatch.setattr(
        feedback_service,
        "get_owned_assistant_message",
        Mock(return_value=None),
    )

    app = create_test_app()

    with TestClient(app) as client:
        response = client.get("/feedback/999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Assistant message not found"


def test_feedback_analytics_success(monkeypatch):
    service = Mock(
        return_value={
            "total_feedback": 5,
            "helpful": 4,
            "not_helpful": 1,
        }
    )

    monkeypatch.setattr(
        feedback_module,
        "get_feedback_analytics",
        service,
    )

    app = create_test_app()

    with TestClient(app) as client:
        response = client.get(
            "/feedback/analytics/summary"
        )

    assert response.status_code == 200

    assert response.json()["data"] == {
        "total_feedback": 5,
        "helpful": 4,
        "not_helpful": 1,
    }

    service.assert_called_once()


def test_feedback_without_token_returns_401():
    app = FastAPI()
    app.include_router(feedback_module.router)

    app.dependency_overrides[
        feedback_module.get_db
    ] = lambda: Mock()

    with TestClient(app) as client:
        response = client.get("/feedback/102")

    assert response.status_code == 401
