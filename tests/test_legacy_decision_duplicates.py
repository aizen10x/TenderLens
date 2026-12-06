from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
import pytest

from backend.app.main import app
from backend.app.db import Base
from backend.app import main, models


ANALYSIS_ID = "a54446f6-6c13-44b5-9ed0-852431da5b85"

SAMPLE_RESULT = {
    "vendors": {
        "Vendor A": {"quoted_price": 1201000},
        "Vendor C": {"quoted_price": 1200000},
    },
    "recommendation": {
        "primary_pick": {
            "vendor": "Vendor C"
        }
    },
}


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

    monkeypatch.setattr(main, "SessionLocal", TestingSessionLocal)

    db = TestingSessionLocal()
    db.add(
        models.AnalysisRun(
            id=ANALYSIS_ID,
            boq_file="boq.csv",
            vendor_count=2,
            result_json=__import__("json").dumps(SAMPLE_RESULT),
        )
    )
    db.commit()
    db.close()

    with TestClient(app) as test_client:
        yield test_client

    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()


def valid_payload():
    return {
        "decision_maker": "Abhinav",
        "chosen_vendor": "Vendor C",
        "status": "approved",
        "reason": "Approved after reviewing the analysis.",
    }


def test_identical_consecutive_decision_is_not_saved_twice(client):
    payload = valid_payload()

    first = client.post(
        f"/api/analyses/{ANALYSIS_ID}/decisions",
        json=payload,
    )
    second = client.post(
        f"/api/analyses/{ANALYSIS_ID}/decisions",
        json=payload,
    )

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["id"] == second.json()["id"]
    assert second.json()["duplicate"] is True

    history = client.get(
        f"/api/analyses/{ANALYSIS_ID}/audit"
    )

    assert history.status_code == 200
    assert history.json()["total_events"] == 1


def test_changed_decision_is_saved_as_new_audit_event(client):
    first_payload = valid_payload()
    second_payload = valid_payload()
    second_payload["reason"] = "Confirmed after final vendor discussion."

    first = client.post(
        f"/api/analyses/{ANALYSIS_ID}/decisions",
        json=first_payload,
    )
    second = client.post(
        f"/api/analyses/{ANALYSIS_ID}/decisions",
        json=second_payload,
    )

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["id"] != second.json()["id"]

    history = client.get(
        f"/api/analyses/{ANALYSIS_ID}/audit"
    )

    assert history.status_code == 200
    assert history.json()["total_events"] == 2
