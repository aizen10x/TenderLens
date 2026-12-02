
import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.main import app
from backend.app.db import Base
from backend.app.models import AnalysisRecord
from backend.app.api import approvals


ANALYSIS_ID = "e54446f6-6c13-44b5-9ed0-852431da5b85"
UNKNOWN_ANALYSIS_ID = "0d9ae353-42a6-4655-b89f-f6a53375b9c8"


@pytest.fixture
def client(monkeypatch):
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=test_engine,
    )

    Base.metadata.create_all(bind=test_engine)

    monkeypatch.setattr(
        approvals,
        "SessionLocal",
        TestingSessionLocal,
    )

    # Register a real analysis in the isolated test database.
    db = TestingSessionLocal()

    db.add(
        AnalysisRecord(
            id=ANALYSIS_ID,
            boq_file="boq.csv",
            vendor_names=["Vendor A", "Vendor B", "Vendor C"],
            suggested_vendor="Vendor C",
        )
    )

    db.commit()
    db.close()

    with TestClient(app) as test_client:
        yield test_client

    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()


def valid_approval_payload():
    return {
        "analysis_id": ANALYSIS_ID,
        "suggested_vendor": "Vendor C",
        "chosen_vendor": "Vendor C",
        "decision_status": "APPROVED",
        "decision_maker": "Tender Manager",
        "reason": "Approved after reviewing the analysis.",
    }


def test_approval_is_saved_and_audit_history_retrieved(client):
    payload = valid_approval_payload()

    save_response = client.post(
        "/api/approvals",
        json=payload,
    )

    assert save_response.status_code == 200

    saved = save_response.json()

    assert saved["decision"]["chosen_vendor"] == "Vendor C"
    assert saved["decision"]["suggested_vendor"] == "Vendor C"
    assert saved["audit"]["new_vendor"] == "Vendor C"
    assert saved["audit"]["action"] == "APPROVED"

    history_response = client.get(
        f"/api/approvals/{ANALYSIS_ID}"
    )

    assert history_response.status_code == 200

    history = history_response.json()

    assert history["decision_count"] == 1
    assert history["audit_count"] == 1
    assert history["decisions"][0]["chosen_vendor"] == "Vendor C"
    assert history["audit_history"][0]["new_vendor"] == "Vendor C"


def test_override_is_saved_with_reason(client):
    payload = {
        "analysis_id": ANALYSIS_ID,
        "suggested_vendor": "Vendor C",
        "chosen_vendor": "Vendor A",
        "decision_status": "OVERRIDDEN",
        "decision_maker": "Tender Manager",
        "reason": "Vendor A meets the additional delivery requirement.",
    }

    response = client.post(
        "/api/approvals",
        json=payload,
    )

    assert response.status_code == 200

    result = response.json()

    assert result["decision"]["decision_status"] == "OVERRIDDEN"
    assert result["decision"]["chosen_vendor"] == "Vendor A"
    assert result["audit"]["new_vendor"] == "Vendor A"


def test_override_requires_reason(client):
    payload = {
        "analysis_id": ANALYSIS_ID,
        "suggested_vendor": "Vendor C",
        "chosen_vendor": "Vendor A",
        "decision_status": "OVERRIDDEN",
        "decision_maker": "Tender Manager",
    }

    response = client.post(
        "/api/approvals",
        json=payload,
    )

    assert response.status_code == 400
    assert "reason is required" in response.json()["detail"]


def test_approval_cannot_select_different_vendor(client):
    payload = {
        "analysis_id": ANALYSIS_ID,
        "suggested_vendor": "Vendor C",
        "chosen_vendor": "Vendor A",
        "decision_status": "APPROVED",
        "decision_maker": "Tender Manager",
    }

    response = client.post(
        "/api/approvals",
        json=payload,
    )

    assert response.status_code == 400
    assert "Approval must select the suggested vendor" in response.json()["detail"]


def test_invalid_analysis_id_is_rejected(client):
    response = client.get(
        "/api/approvals/not-a-valid-uuid"
    )

    assert response.status_code == 400
    assert "Invalid analysis_id" in response.json()["detail"]


def test_unregistered_analysis_cannot_save_approval(client):
    payload = valid_approval_payload()
    payload["analysis_id"] = UNKNOWN_ANALYSIS_ID

    response = client.post(
        "/api/approvals",
        json=payload,
    )

    assert response.status_code == 404
    assert "Analysis not found" in response.json()["detail"]


def test_vendor_not_in_analysis_is_rejected(client):
    payload = valid_approval_payload()
    payload["chosen_vendor"] = "Unknown Vendor"
    payload["decision_status"] = "OVERRIDDEN"
    payload["reason"] = "Testing an unknown vendor."

    response = client.post(
        "/api/approvals",
        json=payload,
    )

    assert response.status_code == 400
    assert "does not belong to this analysis" in response.json()["detail"]


def test_forged_suggested_vendor_is_rejected(client):
    payload = valid_approval_payload()
    payload["suggested_vendor"] = "Vendor A"
    payload["chosen_vendor"] = "Vendor A"
    payload["decision_status"] = "OVERRIDDEN"
    payload["reason"] = "Testing a forged recommendation."

    response = client.post(
        "/api/approvals",
        json=payload,
    )

    assert response.status_code == 400
    assert "does not match the registered analysis recommendation" in response.json()["detail"]


def test_unregistered_analysis_has_no_approval_history(client):
    response = client.get(
        f"/api/approvals/{UNKNOWN_ANALYSIS_ID}"
    )

    assert response.status_code == 404
    assert "Analysis not found" in response.json()["detail"]
