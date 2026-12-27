import os

import httpx
import pytest


BASE_URL = os.getenv(
    "REPAIRFLOW_TEST_URL",
    "http://127.0.0.1:8001",
)


@pytest.fixture(scope="module")
def client():

    with httpx.Client(
        base_url=BASE_URL,
        timeout=30.0,
    ) as test_client:

        yield test_client


@pytest.mark.parametrize(
    "endpoint",
    [
        "/",
        "/health",
        "/ready",
        "/api/v1/status",
        "/api/v1/customers",
        "/api/v1/visits",
        "/api/v1/visits/tomorrow",
        "/api/v1/technicians",
        "/api/v1/calls/queue",
        "/api/v1/schedule",
        "/api/v1/schedule/tomorrow",
        "/api/v1/waiting-list",
        "/api/v1/escalations",
        "/api/v1/escalations/pending",
        "/api/v1/dashboard",
        "/api/v1/dashboard/tomorrow",
        "/api/v1/logs/transcripts",
        "/api/v1/logs/extracted-details",
        "/api/v1/logs/decisions",
        "/api/v1/logs/executions",
        "/api/v1/logs/escalations",
    ],
)
def test_api_endpoints(client, endpoint):

    response = client.get(endpoint)

    assert response.status_code == 200, (
        f"{endpoint}: {response.text}"
    )

    assert isinstance(response.json(), dict)


def test_backend_readiness(client):

    response = client.get("/ready")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "ready"

    services = data["services"]

    assert services["postgresql"] == "connected"
    assert services["mongodb"] == "connected"
    assert services["qdrant"] == "connected"
    assert services["langgraph"] == "initialized"


def test_dashboard_consistency(client):

    response = client.get("/api/v1/dashboard")

    assert response.status_code == 200

    data = response.json()

    statistics = data["statistics"]

    visit_count = sum(
        item["count"]
        for item in data["visit_status_distribution"]
    )

    assert visit_count == statistics["total_visits"]

    total_slots = sum(
        item["total_slots"]
        for item in data["technician_workload"]
    )

    available_slots = sum(
        item["available_slots"]
        for item in data["technician_workload"]
    )

    assert total_slots == statistics["total_slots"]

    assert (
        available_slots
        == statistics["available_slots"]
    )


def test_audit_pagination(client):

    first_page = client.get(
        "/api/v1/logs/transcripts",
        params={"skip": 0, "limit": 2},
    )

    second_page = client.get(
        "/api/v1/logs/transcripts",
        params={"skip": 2, "limit": 2},
    )

    assert first_page.status_code == 200
    assert second_page.status_code == 200

    first_logs = first_page.json()["logs"]
    second_logs = second_page.json()["logs"]

    assert len(first_logs) == 2
    assert len(second_logs) == 2

    first_ids = {
        log["event_id"]
        for log in first_logs
    }

    second_ids = {
        log["event_id"]
        for log in second_logs
    }

    assert first_ids.isdisjoint(second_ids)


def test_session_audit(client):

    session_id = (
        "b34cc8ba-b72b-5685-b699-efb722eb2a53"
    )

    response = client.get(
        f"/api/v1/logs/session/{session_id}"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["session_id"] == session_id
    assert len(data["transcripts"]) > 0
    assert len(data["decisions"]) > 0

    for transcript in data["transcripts"]:

        assert transcript["session_id"] == session_id


def test_urgent_escalation(client):

    response = client.get(
        "/api/v1/escalations/28"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["priority"] == "urgent"
    assert data["status"] == "in_review"
    assert data["assigned_to"] == "Safety Operator"


@pytest.mark.parametrize(
    "endpoint",
    [
        "/api/v1/customers/99999",
        "/api/v1/visits/99999",
        "/api/v1/technicians/99999",
        "/api/v1/escalations/99999",
    ],
)
def test_not_found(client, endpoint):

    response = client.get(endpoint)

    assert response.status_code == 404


@pytest.mark.parametrize(
    "endpoint",
    [
        "/api/v1/dashboard?schedule_date=invalid",
        "/api/v1/logs/transcripts?limit=500",
        "/api/v1/logs/transcripts?skip=-1",
        "/api/v1/logs/transcripts?visit_id=0",
    ],
)
def test_invalid_inputs(client, endpoint):

    response = client.get(endpoint)

    assert response.status_code == 422