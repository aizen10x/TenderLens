
import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.main import app
from backend.app.db import Base
from backend.app.models import AnalysisRecord, AnalysisResultRecord
from backend.app.api import analysis_history


ANALYSIS_ID = "e54446f6-6c13-44b5-9ed0-852431da5b85"
UNKNOWN_ANALYSIS_ID = "0d9ae353-42a6-4655-b89f-f6a53375b9c8"

SAMPLE_RESULT = {
    "analysis_id": ANALYSIS_ID,
    "boq_file": "boq.csv",
    "vendors": {
        "Vendor A": {"quoted_price": 1201000},
        "Vendor B": {"quoted_price": 1059000},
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

    monkeypatch.setattr(
        analysis_history,
        "SessionLocal",
        TestingSessionLocal,
    )

    db = TestingSessionLocal()

    db.add(
        AnalysisRecord(
            id=ANALYSIS_ID,
            boq_file="boq.csv",
            vendor_names=["Vendor A", "Vendor B", "Vendor C"],
            suggested_vendor="Vendor C",
        )
    )

    db.add(
        AnalysisResultRecord(
            analysis_id=ANALYSIS_ID,
            result_json=SAMPLE_RESULT,
        )
    )

    db.commit()
    db.close()

    with TestClient(app) as test_client:
        yield test_client

    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()


def test_analysis_history_list_returns_saved_analyses(client):
    response = client.get("/api/analyses")

    assert response.status_code == 200

    history = response.json()

    assert len(history) == 1
    assert history[0]["analysis_id"] == ANALYSIS_ID
    assert history[0]["boq_file"] == "boq.csv"
    assert history[0]["suggested_vendor"] == "Vendor C"
    assert history[0]["vendor_names"] == [
        "Vendor A",
        "Vendor B",
        "Vendor C",
    ]


def test_analysis_can_be_restored_with_complete_result(client):
    response = client.get(f"/api/analyses/{ANALYSIS_ID}")

    assert response.status_code == 200

    result = response.json()

    assert result["analysis_id"] == ANALYSIS_ID
    assert result["boq_file"] == "boq.csv"
    assert result["vendors"]["Vendor A"]["quoted_price"] == 1201000
    assert result["recommendation"]["primary_pick"]["vendor"] == "Vendor C"


def test_invalid_analysis_id_is_rejected(client):
    response = client.get("/api/analyses/not-a-valid-uuid")

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid analysis ID."


def test_analysis_without_saved_result_cannot_be_restored(client):
    from backend.app.api import analysis_history as history_module

    # The fixture database already contains one complete analysis.
    # Add a second analysis with metadata only.
    db = history_module.SessionLocal()

    db.add(
        AnalysisRecord(
            id=UNKNOWN_ANALYSIS_ID,
            boq_file="older_boq.csv",
            vendor_names=["Vendor X"],
            suggested_vendor="Vendor X",
        )
    )

    db.commit()
    db.close()

    response = client.get(f"/api/analyses/{UNKNOWN_ANALYSIS_ID}")

    assert response.status_code == 404
    assert response.json()["detail"] == "Saved analysis result is not available."


def test_analysis_history_list_excludes_records_without_saved_results(client):
    from backend.app.api import analysis_history as history_module

    db = history_module.SessionLocal()

    db.add(
        AnalysisRecord(
            id=UNKNOWN_ANALYSIS_ID,
            boq_file="older_boq.csv",
            vendor_names=["Vendor X"],
            suggested_vendor="Vendor X",
        )
    )

    db.commit()
    db.close()

    response = client.get("/api/analyses")

    assert response.status_code == 200

    history = response.json()

    assert len(history) == 1
    assert history[0]["analysis_id"] == ANALYSIS_ID

