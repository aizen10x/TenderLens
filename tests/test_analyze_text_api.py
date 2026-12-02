
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app import main


PROJECT_ROOT = Path(__file__).resolve().parents[1]
BOQ_FILE = PROJECT_ROOT / "data" / "golden" / "boq.csv"

client = TestClient(main.app)


def sample_vendors():
    return [
        {
            "vendor_name": "Vendor A",
            "quotation_text": "Cement 200 bags at Rs. 380. Included."
        },
        {
            "vendor_name": "Vendor B",
            "quotation_text": "Cement 200 bags at Rs. 370. Included."
        },
        {
            "vendor_name": "Vendor C",
            "quotation_text": "Cement 200 bags at Rs. 385. Included."
        },
    ]


def test_parse_three_vendor_quotations():
    vendors = sample_vendors()

    result = main.parse_vendor_text_payload(
        json.dumps(vendors),
        "Vendor A,Vendor B,Vendor C",
    )

    assert len(result) == 3
    assert result[0]["vendor_name"] == "Vendor A"
    assert result[1]["vendor_name"] == "Vendor B"
    assert result[2]["vendor_name"] == "Vendor C"


def test_reject_invalid_json():
    with pytest.raises(main.HTTPException) as error:
        main.parse_vendor_text_payload(
            "this is not valid JSON",
            None,
        )

    assert error.value.status_code == 400


def test_reject_empty_vendor_list():
    with pytest.raises(main.HTTPException) as error:
        main.parse_vendor_text_payload(
            "[]",
            None,
        )

    assert error.value.status_code == 400


def test_reject_vendor_name_mismatch():
    vendors = sample_vendors()

    with pytest.raises(main.HTTPException) as error:
        main.parse_vendor_text_payload(
            json.dumps(vendors),
            "Vendor A,Vendor B",
        )

    assert error.value.status_code == 400


def test_reject_empty_quotation_text():
    vendors = sample_vendors()
    vendors[1]["quotation_text"] = ""

    with pytest.raises(main.HTTPException) as error:
        main.parse_vendor_text_payload(
            json.dumps(vendors),
            None,
        )

    assert error.value.status_code == 400


def test_reject_duplicate_vendor_names():
    vendors = sample_vendors()
    vendors[1]["vendor_name"] = "Vendor A"

    with pytest.raises(main.HTTPException) as error:
        main.parse_vendor_text_payload(
            json.dumps(vendors),
            None,
        )

    assert error.value.status_code == 400


def test_analyze_text_processes_three_vendors(monkeypatch):
    vendors = sample_vendors()
    extraction_calls = []

    analysis_id = "e54446f6-6c13-44b5-9ed0-852431da5b85"

    def fake_extract_quotation_text(quotation_text):
        extraction_calls.append(quotation_text)

        return {
            "items": [
                {
                    "item": "Cement",
                    "quantity": "200",
                    "unit": "Bags",
                    "rate": "380",
                    "total": "76000",
                    "status": "included",
                    "offered_spec": None,
                    "source_text": quotation_text,
                    "_source_file": "pasted_text",
                    "_source_row": 1,
                }
            ],
            "item_count": 1,
            "model": "test-model",
        }

    pipeline_calls = []

    def fake_run_usp1_from_data(
        boq_items,
        vendor_data,
        boq_file_name,
    ):
        pipeline_calls.append(vendor_data)

        return {
            "analysis_id": analysis_id,
            "boq_file": boq_file_name,
            "vendor_count": len(vendor_data),
            "vendors": {
                name: {"quoted_total": 76000}
                for name in vendor_data
            },
            "recommendation": {},
            "fix_to_win": {},
            "bid_similarity_analysis": {},
        }

    registration_calls = []

    def fake_register_analysis(result, boq_file_name=None):
        registration_calls.append({
            "analysis_id": result["analysis_id"],
            "boq_file_name": boq_file_name,
            "vendor_names": list(result["vendors"].keys()),
        })

    monkeypatch.setattr(
        main,
        "extract_quotation_text",
        fake_extract_quotation_text,
    )

    monkeypatch.setattr(
        main,
        "run_usp1_from_data",
        fake_run_usp1_from_data,
    )

    monkeypatch.setattr(
        main,
        "register_analysis",
        fake_register_analysis,
    )

    with BOQ_FILE.open("rb") as boq:
        response = client.post(
            "/api/analyze-text",
            files={
                "boq_file": (
                    "boq.csv",
                    boq,
                    "text/csv",
                )
            },
            data={
                "vendor_texts": json.dumps(vendors),
                "vendor_names": "Vendor A,Vendor B,Vendor C",
            },
        )

    assert response.status_code == 200

    result = response.json()

    assert result["analysis_id"] == analysis_id
    assert result["vendor_count"] == 3

    assert set(result["vendors"].keys()) == {
        "Vendor A",
        "Vendor B",
        "Vendor C",
    }

    assert result["input_source"] == "gemini_pasted_text"
    assert len(extraction_calls) == 3
    assert len(pipeline_calls) == 1

    assert result["text_extraction"]["Vendor A"]["item_count"] == 1
    assert result["text_extraction"]["Vendor B"]["item_count"] == 1
    assert result["text_extraction"]["Vendor C"]["item_count"] == 1

    assert len(registration_calls) == 1
    assert registration_calls[0]["analysis_id"] == analysis_id
    assert registration_calls[0]["boq_file_name"] == "boq.csv"
    assert registration_calls[0]["vendor_names"] == [
        "Vendor A",
        "Vendor B",
        "Vendor C",
    ]
