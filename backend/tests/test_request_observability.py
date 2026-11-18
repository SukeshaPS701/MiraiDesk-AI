
import re

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_request_without_id_generates_uuid():
    """Requests without an ID receive a generated UUID."""

    response = client.get("/")

    assert response.status_code == 200

    request_id = response.headers.get("X-Request-ID")

    assert request_id is not None
    assert re.fullmatch(
        r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-"
        r"[0-9a-f]{4}-[0-9a-f]{12}",
        request_id,
    )


def test_valid_request_id_is_preserved():
    """Valid incoming request IDs are preserved."""

    expected_id = "day50-test-001"

    response = client.get(
        "/",
        headers={"X-Request-ID": expected_id},
    )

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == expected_id


def test_invalid_request_id_is_replaced():
    """Invalid incoming request IDs are replaced with UUIDs."""

    response = client.get(
        "/",
        headers={"X-Request-ID": "bad@id"},
    )

    assert response.status_code == 200

    request_id = response.headers.get("X-Request-ID")

    assert request_id is not None
    assert request_id != "bad@id"

    assert re.fullmatch(
        r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-"
        r"[0-9a-f]{4}-[0-9a-f]{12}",
        request_id,
    )


def test_request_id_is_limited_to_64_characters():
    """Overlong incoming IDs are rejected."""

    response = client.get(
        "/",
        headers={"X-Request-ID": "a" * 65},
    )

    assert response.status_code == 200

    request_id = response.headers.get("X-Request-ID")

    assert request_id is not None
    assert request_id != "a" * 65
    assert len(request_id) == 36


def test_each_request_gets_its_own_generated_id():
    """Separate requests receive separate generated IDs."""

    first_response = client.get("/")
    second_response = client.get("/")

    first_id = first_response.headers["X-Request-ID"]
    second_id = second_response.headers["X-Request-ID"]

    assert first_id != second_id
