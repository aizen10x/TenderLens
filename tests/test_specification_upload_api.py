from pathlib import Path

import pymupdf
import pytest
from fastapi.testclient import TestClient

from backend.app import main


ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "data" / "golden"
client = TestClient(main.app)


class FakeSession:
    def add(self, record):
        pass

    def commit(self):
        pass

    def close(self):
        pass


@pytest.fixture
def isolated_api(monkeypatch):
    calls = []

    def fake_run_usp1(boq_file, vendor_files, specification_requirements=None):
        calls.append({
            "boq_file": boq_file,
            "vendor_files": vendor_files,
            "specification_requirements": specification_requirements,
        })

        return {
            "analysis_id": "e54446f6-6c13-44b5-9ed0-852431da5b85",
            "boq_file": "boq.csv",
            "vendor_count": len(vendor_files),
            "vendors": {
                name: {"quoted_price": 100000}
                for name in vendor_files
            },
            "recommendation": {},
        }

    monkeypatch.setattr(main, "run_usp1", fake_run_usp1)
    monkeypatch.setattr(main, "register_analysis", lambda *args, **kwargs: None)
    monkeypatch.setattr(main, "SessionLocal", FakeSession)

    return calls


def make_pdf():
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "Technical Specifications")
    page.insert_text((72, 110), "Cement: OPC 53 grade")
    page.insert_text((72, 140), "TMT Steel: Fe500D")
    page.insert_text((72, 170), "Ready Mix Concrete: M25")
    content = document.tobytes()
    document.close()
    return content


def make_upload_files():
    files = [
        ("boq_file", ("boq.csv", (GOLDEN / "boq.csv").read_bytes(), "text/csv")),
        ("vendor_files", ("vendor_a.csv", (GOLDEN / "vendor_a.csv").read_bytes(), "text/csv")),
        ("vendor_files", ("vendor_b.csv", (GOLDEN / "vendor_b.csv").read_bytes(), "text/csv")),
        ("vendor_files", ("vendor_c.csv", (GOLDEN / "vendor_c.csv").read_bytes(), "text/csv")),
    ]
    return files


def test_analyze_accepts_pdf_and_passes_requirements_to_usp2(isolated_api):
    files = make_upload_files()
    files.append(
        ("specification_file", ("technical_specs.pdf", make_pdf(), "application/pdf"))
    )

    response = client.post(
        "/api/analyze",
        files=files,
        data={"vendor_names": "Vendor A,Vendor B,Vendor C"},
    )

    assert response.status_code == 200

    assert len(isolated_api) == 1
    call = isolated_api[0]

    requirements = call["specification_requirements"]

    assert requirements is not None
    assert requirements["Cement"]["required_spec"] == "OPC 53 grade"
    assert requirements["TMT Steel"]["required_spec"] == "Fe500D"
    assert requirements["Ready Mix Concrete"]["required_spec"] == "M25"

    assert len(call["vendor_files"]) == 3


def test_analyze_without_pdf_keeps_existing_flow(isolated_api):
    response = client.post(
        "/api/analyze",
        files=make_upload_files(),
        data={"vendor_names": "Vendor A,Vendor B,Vendor C"},
    )

    assert response.status_code == 200
    assert len(isolated_api) == 1
    assert isolated_api[0]["specification_requirements"] is None


def test_analyze_rejects_invalid_specification_pdf(isolated_api):
    files = make_upload_files()
    files.append(
        ("specification_file", ("invalid.pdf", b"This is not a PDF", "application/pdf"))
    )

    response = client.post(
        "/api/analyze",
        files=files,
        data={"vendor_names": "Vendor A,Vendor B,Vendor C"},
    )

    assert response.status_code == 400
    assert len(isolated_api) == 0
