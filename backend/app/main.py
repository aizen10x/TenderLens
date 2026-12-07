
import json
import math
import re
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

import uuid

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError

from backend.app.db import engine, Base, SessionLocal
from backend.app import models
from backend.app.api.approvals import router as approvals_router
from backend.app.api.analysis_history import router as analysis_history_router
from backend.app.api.pdf_reports import router as pdf_reports_router
from backend.app.api.ai_chat import router as ai_chat_router

from backend.app.core.pipeline import run_usp1, run_usp1_from_data
from backend.app.core.ingest import load_tabular_file
from backend.app.core.specification_document import (
    extract_specification_pdf_text,
    extract_specification_requirements,
    SpecificationDocumentError,
)
from backend.app.core.what_if import (
    simulate_price_reduction,
    WhatIfError,
)
from backend.app.core.text_extraction import (
    extract_quotation_text,
    TextExtractionError,
)
from backend.app.core.validation import (
    validate_quotation_item,
    ValidationError,
)


class TenderCreate(BaseModel):
    title: str
    organization: str
    estimated_value: float
    location: str
    deadline: str
    description: str


class TextExtractionRequest(BaseModel):
    quotation_text: str


class AwardDecisionRequest(BaseModel):
    decision_maker: str
    chosen_vendor: str
    status: str
    reason: str = ""


class WhatIfPriceReductionRequest(BaseModel):
    vendor_name: str
    reduction: float


app = FastAPI(
    title="TenderLens API",
    description="Backend API for TenderLens tender evaluation platform",
    version="1.0.0",
)


app.include_router(approvals_router)
app.include_router(analysis_history_router)
app.include_router(pdf_reports_router)
app.include_router(ai_chat_router)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)


def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema

    openapi_schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )

    schemas = openapi_schema.get("components", {}).get("schemas", {})

    for schema_name, request_schema in schemas.items():
        if not schema_name.startswith("Body_"):
            continue

        if "analyze" not in schema_name:
            continue

        properties = request_schema.get("properties", {})

        for field_name in ("boq_file", "vendor_files"):
            field_schema = properties.get(field_name, {})

            if field_schema.get("contentMediaType"):
                field_schema.pop("contentMediaType", None)
                field_schema["format"] = "binary"

            items_schema = field_schema.get("items", {})

            if (
                isinstance(items_schema, dict)
                and items_schema.get("contentMediaType")
            ):
                items_schema.pop("contentMediaType", None)
                items_schema["format"] = "binary"

    app.openapi_schema = openapi_schema
    return app.openapi_schema


app.openapi = custom_openapi

Base.metadata.create_all(bind=engine)


def make_json_safe(value):
    if isinstance(value, Decimal):
        if not value.is_finite():
            return None

        if value == value.to_integral_value():
            return int(value)

        return float(value)

    if isinstance(value, float):
        if not math.isfinite(value):
            return None
        return value

    if isinstance(value, dict):
        return {
            key: make_json_safe(item)
            for key, item in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [make_json_safe(item) for item in value]

    return value


def register_analysis(
    result: dict,
    boq_file_name: str | None = None,
):
    """
    Save a successfully completed analysis in the database.
    """

    analysis_id = result.get("analysis_id")

    if not analysis_id:
        raise ValueError(
            "Analysis result does not contain an analysis_id."
        )

    vendors = result.get("vendors") or {}

    if not isinstance(vendors, dict) or not vendors:
        raise ValueError(
            "Analysis result does not contain valid vendor data."
        )

    vendor_names = list(vendors.keys())

    recommendation = result.get("recommendation") or {}
    primary_pick = recommendation.get("primary_pick")

    suggested_vendor = None

    if isinstance(primary_pick, dict):
        suggested_vendor = (
            primary_pick.get("vendor")
            or primary_pick.get("vendor_name")
        )
    elif isinstance(primary_pick, str):
        suggested_vendor = primary_pick

    db = SessionLocal()

    try:
        existing_record = (
            db.query(models.AnalysisRecord)
            .filter(models.AnalysisRecord.id == analysis_id)
            .first()
        )

        if existing_record:
            raise ValueError(
                f"Analysis ID {analysis_id} is already registered."
            )

        analysis_record = models.AnalysisRecord(
            id=analysis_id,
            boq_file=boq_file_name or result.get("boq_file"),
            vendor_names=vendor_names,
            suggested_vendor=suggested_vendor,
        )

        db.add(analysis_record)
        db.add(
            models.AnalysisResultRecord(
                analysis_id=analysis_id,
                result_json=make_json_safe(result),
            )
        )

        db.commit()
        return analysis_id

    except SQLAlchemyError:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def normalize_vendor_names(
    vendor_names: str | None,
    vendor_files: list[UploadFile],
) -> list[str]:

    if vendor_names:
        cleaned_names = [
            part.strip()
            for part in vendor_names.split(",")
            if part.strip()
        ]

        if len(cleaned_names) != len(vendor_files):
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Received {len(cleaned_names)} vendor names "
                    f"but {len(vendor_files)} vendor files."
                ),
            )

        if len(set(cleaned_names)) != len(cleaned_names):
            raise HTTPException(
                status_code=400,
                detail="Vendor names must be unique.",
            )

        return cleaned_names

    generated_names = [
        Path(
            (file.filename or "vendor")
            .replace("\\", "/")
            .split("/")[-1]
        ).stem
        for file in vendor_files
    ]

    if len(set(generated_names)) != len(generated_names):
        raise HTTPException(
            status_code=400,
            detail="Duplicate vendor filenames found.",
        )

    return generated_names


def parse_vendor_text_payload(
    vendor_texts: str,
    vendor_names: str | None,
) -> list[dict]:

    try:
        data = json.loads(vendor_texts)
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=400,
            detail="vendor_texts must contain valid JSON.",
        ) from exc

    if not isinstance(data, list) or not data:
        raise HTTPException(
            status_code=400,
            detail="vendor_texts must be a non-empty JSON array.",
        )

    if len(data) > 10:
        raise HTTPException(
            status_code=400,
            detail="A maximum of 10 vendor quotations is allowed.",
        )

    parsed_vendors = []

    for index, vendor in enumerate(data, start=1):
        if not isinstance(vendor, dict):
            raise HTTPException(
                status_code=400,
                detail=f"Vendor entry {index} must be a JSON object.",
            )

        name = vendor.get("vendor_name")
        quotation = vendor.get("quotation_text")

        if not isinstance(name, str) or not name.strip():
            raise HTTPException(
                status_code=400,
                detail=f"Vendor name is missing in entry {index}.",
            )

        if not isinstance(quotation, str) or not quotation.strip():
            raise HTTPException(
                status_code=400,
                detail=f"Quotation text is empty for entry {index}.",
            )

        parsed_vendors.append({
            "vendor_name": name.strip(),
            "quotation_text": quotation.strip(),
        })

    names = [vendor["vendor_name"] for vendor in parsed_vendors]

    if len(set(names)) != len(names):
        raise HTTPException(
            status_code=400,
            detail="Vendor names in JSON must be unique.",
        )

    if vendor_names:
        supplied_names = [
            name.strip()
            for name in vendor_names.split(",")
            if name.strip()
        ]

        if supplied_names != names:
            raise HTTPException(
                status_code=400,
                detail=(
                    "vendor_names must match the vendor_name values "
                    "inside vendor_texts JSON, in the same order."
                ),
            )

    return parsed_vendors


async def save_uploaded_file(
    upload: UploadFile,
    folder: Path,
) -> Path:

    original_name = (
        (upload.filename or "")
        .replace("\\", "/")
        .split("/")[-1]
    )

    if not original_name or original_name in {".", ".."}:
        raise HTTPException(
            status_code=400,
            detail="Invalid filename.",
        )

    safe_name = re.sub(r'[<>:"/\\|?*]', "_", original_name)
    extension = Path(safe_name).suffix.lower()

    if extension not in {".csv", ".xlsx", ".xls"}:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unsupported file type: {extension or 'no extension'}. "
                "Use CSV or Excel."
            ),
        )

    content = await upload.read()

    if not content:
        raise HTTPException(
            status_code=400,
            detail=f"The uploaded file {safe_name} is empty.",
        )

    if len(content) > 20 * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail=f"{safe_name} exceeds the 20 MB file limit.",
        )

    folder.mkdir(parents=True, exist_ok=True)
    destination = folder / safe_name
    destination.write_bytes(content)

    return destination


async def save_specification_pdf(upload: UploadFile, folder: Path) -> Path:
    original_name = (
        (upload.filename or "")
        .replace("\\", "/")
        .split("/")[-1]
    )

    if not original_name or original_name in {".", ".."}:
        raise HTTPException(status_code=400, detail="Invalid specification filename.")

    safe_name = re.sub(r'[<>:"/\\|?*]', "_", original_name)

    if Path(safe_name).suffix.lower() != ".pdf":
        raise HTTPException(
            status_code=400,
            detail="Technical specification must be a PDF file.",
        )

    content = await upload.read()

    if not content:
        raise HTTPException(status_code=400, detail="The specification PDF is empty.")

    if len(content) > 20 * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail="The specification PDF exceeds the 20 MB file limit.",
        )

    if b"%PDF" not in content[:1024]:
        raise HTTPException(
            status_code=400,
            detail="The uploaded specification is not a valid PDF file.",
        )

    folder.mkdir(parents=True, exist_ok=True)
    destination = folder / safe_name
    destination.write_bytes(content)

    return destination


@app.get("/")
def home():
    return {
        "message": "Welcome to TenderLens API",
        "status": "running",
    }


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "service": "tenderlens-backend",
    }


@app.post("/api/extract-text")
def extract_text(request: TextExtractionRequest):

    try:
        extraction = extract_quotation_text(
            request.quotation_text
        )

        validated_items = []

        for item in extraction["items"]:
            try:
                validation = validate_quotation_item(item)

                validated_items.append({
                    **item,
                    "validation_status": validation["status"],
                    "validation_message": validation["message"],
                })

            except ValidationError as error:
                validated_items.append({
                    **item,
                    "validation_status": "UNRESOLVED",
                    "validation_message": str(error),
                })

        return make_json_safe({
            "source": "pasted_text",
            "item_count": len(validated_items),
            "model": extraction["model"],
            "items": validated_items,
        })

    except TextExtractionError as error:
        raise HTTPException(status_code=400, detail=str(error))

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Text extraction failed: {str(error)}",
        )


@app.post("/api/analyze")
async def analyze_bids(
    boq_file: UploadFile = File(...),
    vendor_files: list[UploadFile] = File(...),
    vendor_names: str | None = Form(default=None),
    specification_file: UploadFile | None = File(default=None),
):
    try:
        if not vendor_files:
            raise HTTPException(
                status_code=400,
                detail="Upload at least one vendor quotation."
            )

        cleaned_names = normalize_vendor_names(
            vendor_names,
            vendor_files,
        )

        with TemporaryDirectory(prefix="tenderlens_") as temp_dir:
            temp_root = Path(temp_dir)

            boq_path = await save_uploaded_file(
                boq_file,
                temp_root / "boq",
            )

            vendor_paths = {}

            for index, (vendor_file, vendor_name) in enumerate(
                zip(vendor_files, cleaned_names)
            ):
                saved_path = await save_uploaded_file(
                    vendor_file,
                    temp_root / f"vendor_{index}",
                )

                vendor_paths[vendor_name] = str(saved_path)

            specification_requirements = None
            if specification_file is not None:
                specification_path = await save_specification_pdf(
                    specification_file,
                    temp_root / "specification",
                )
                pdf_data = extract_specification_pdf_text(specification_path)
                boq_items = load_tabular_file(boq_path)
                parsed_specification = extract_specification_requirements(
                    pdf_data,
                    boq_items,
                )
                specification_requirements = parsed_specification["requirements"]

            result = run_usp1(
                boq_file=str(boq_path),
                vendor_files=vendor_paths,
                specification_requirements=specification_requirements,
            )

            # Register this analysis for future approval/audit validation.
            register_analysis(
                result,
                boq_file_name=boq_file.filename,
            )

            safe_result = make_json_safe(result)
            analysis_id = str(safe_result["analysis_id"])

            db = SessionLocal()

            try:
                analysis_record = models.AnalysisRun(
                    id=analysis_id,
                    boq_file=boq_path.name,
                    vendor_count=len(vendor_paths),
                    result_json=json.dumps(
                        safe_result,
                        ensure_ascii=False,
                    ),
                )

                db.add(analysis_record)
                db.commit()

            finally:
                db.close()

            return {
                **safe_result,
                "analysis_id": analysis_id,
            }

    except HTTPException:
        raise

    except (ValueError, FileNotFoundError, SpecificationDocumentError) as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Unable to analyze the uploaded files: {str(exc)}",
        )

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Analysis failed: {str(exc)}",
        )

    finally:
        await boq_file.close()
        if specification_file is not None:
            await specification_file.close()

        for vendor_file in vendor_files:
            await vendor_file.close()


@app.post("/api/analyze-text")
async def analyze_text_bids(
    boq_file: UploadFile = File(...),
    vendor_texts: str = Form(...),
    vendor_names: str | None = Form(default=None),
):
    try:
        parsed_vendors = parse_vendor_text_payload(
            vendor_texts,
            vendor_names,
        )

        with TemporaryDirectory(prefix="tenderlens_text_") as temp_dir:
            temp_root = Path(temp_dir)

            boq_path = await save_uploaded_file(
                boq_file,
                temp_root / "boq",
            )

            boq_items = load_tabular_file(boq_path)

            vendor_data = {}
            extraction_summary = {}

            for vendor in parsed_vendors:
                vendor_name = vendor["vendor_name"]

                extraction = extract_quotation_text(
                    vendor["quotation_text"]
                )

                if not extraction["items"]:
                    raise HTTPException(
                        status_code=400,
                        detail=(
                            f"No quotation line items could be extracted "
                            f"for {vendor_name}."
                        ),
                    )

                vendor_data[vendor_name] = extraction["items"]

                extraction_summary[vendor_name] = {
                    "item_count": extraction["item_count"],
                    "model": extraction["model"],
                }

            result = run_usp1_from_data(
                boq_items=boq_items,
                vendor_data=vendor_data,
                boq_file_name=boq_path.name,
            )

            result["input_source"] = "gemini_pasted_text"
            result["text_extraction"] = extraction_summary

            register_analysis(
                result,
                boq_file_name=boq_file.filename,
            )

            return make_json_safe(result)

    except HTTPException:
        raise

    except TextExtractionError as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Quotation extraction failed: {str(exc)}",
        )

    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Unable to analyze the quotations: {str(exc)}",
        )

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Text analysis failed: {str(exc)}",
        )

    finally:
        await boq_file.close()

@app.post("/api/analyses/{analysis_id}/what-if/price-reduction")
def run_what_if_price_reduction(
    analysis_id: str,
    request: WhatIfPriceReductionRequest,
):
    """
    Run a hypothetical price reduction simulation.
    The saved analysis is read-only; the simulation works on copied data.
    """
    db = SessionLocal()

    try:
        # The frontend-visible analysis ID is stored in AnalysisRun.
        analysis = (
            db.query(models.AnalysisRun)
            .filter(models.AnalysisRun.id == analysis_id)
            .first()
        )

        if not analysis:
            raise HTTPException(
                status_code=404,
                detail="Analysis not found.",
            )

        try:
            analysis_result = json.loads(analysis.result_json)
        except (TypeError, json.JSONDecodeError):
            raise HTTPException(
                status_code=500,
                detail="Saved analysis result contains invalid JSON.",
            )

        if not isinstance(analysis_result, dict):
            raise HTTPException(
                status_code=500,
                detail="Saved analysis result has an invalid format.",
            )

        vendors = analysis_result.get("vendors")

        if not isinstance(vendors, dict) or not vendors:
            raise HTTPException(
                status_code=400,
                detail="No valid vendor data found in this analysis.",
            )

        try:
            simulation = simulate_price_reduction(
                vendors=vendors,
                vendor_name=request.vendor_name,
                reduction=request.reduction,
            )
        except WhatIfError as exc:
            raise HTTPException(
                status_code=400,
                detail=str(exc),
            )

        return make_json_safe({
            "analysis_id": analysis_id,
            **simulation,
        })

    finally:
        db.close()


@app.post("/api/analyses/{analysis_id}/decisions")
def save_award_decision(
    analysis_id: str,
    request: AwardDecisionRequest,
):
    db = SessionLocal()

    try:
        analysis = db.query(models.AnalysisRun).filter(
            models.AnalysisRun.id == analysis_id
        ).first()

        if not analysis:
            raise HTTPException(
                status_code=404,
                detail="Analysis not found.",
            )

        status = request.status.strip().lower()

        if status not in {"approved", "overridden"}:
            raise HTTPException(
                status_code=400,
                detail="Status must be approved or overridden.",
            )

        if not request.decision_maker.strip():
            raise HTTPException(
                status_code=400,
                detail="Decision maker name is required.",
            )

        if not request.chosen_vendor.strip():
            raise HTTPException(
                status_code=400,
                detail="Chosen vendor is required.",
            )

        if status == "overridden" and not request.reason.strip():
            raise HTTPException(
                status_code=400,
                detail="Override reason is required.",
            )

        analysis_result = json.loads(analysis.result_json)

        if request.chosen_vendor not in analysis_result.get("vendors", {}):
            raise HTTPException(
                status_code=400,
                detail="Chosen vendor does not belong to this analysis.",
            )

        suggested_vendor = (
            analysis_result.get("recommendation", {})
            .get("primary_pick", {})
        )

        suggested_vendor = (
            suggested_vendor.get("vendor")
            if suggested_vendor
            else None
        )

        if status == "approved" and (
            not suggested_vendor
            or request.chosen_vendor != suggested_vendor
        ):
            raise HTTPException(
                status_code=400,
                detail=(
                    "Only the system-recommended vendor can be approved. "
                    "Use override instead."
                ),
            )

        decision_maker = request.decision_maker.strip()
        chosen_vendor = request.chosen_vendor.strip()
        reason = request.reason.strip()

        # Prevent saving the exact same decision consecutively.
        latest_event = (
            db.query(models.AuditEvent)
            .filter(models.AuditEvent.analysis_id == analysis_id)
            .order_by(
                models.AuditEvent.created_at.desc(),
                models.AuditEvent.id.desc(),
            )
            .first()
        )

        if (
            latest_event
            and latest_event.decision_maker == decision_maker
            and latest_event.suggested_vendor == suggested_vendor
            and latest_event.chosen_vendor == chosen_vendor
            and latest_event.status == status
            and (latest_event.reason or "") == reason
        ):
            return {
                "message": "This exact decision has already been recorded.",
                "duplicate": True,
                "id": latest_event.id,
                "analysis_id": latest_event.analysis_id,
                "decision_maker": latest_event.decision_maker,
                "suggested_vendor": latest_event.suggested_vendor,
                "chosen_vendor": latest_event.chosen_vendor,
                "status": latest_event.status,
                "reason": latest_event.reason,
                "created_at": latest_event.created_at.isoformat(),
            }

        event = models.AuditEvent(
            analysis_id=analysis_id,
            decision_maker=decision_maker,
            suggested_vendor=suggested_vendor,
            chosen_vendor=chosen_vendor,
            status=status,
            reason=reason,
        )

        db.add(event)
        db.commit()
        db.refresh(event)

        return {
            "message": "Award decision saved successfully.",
            "duplicate": False,
            "id": event.id,
            "analysis_id": event.analysis_id,
            "decision_maker": event.decision_maker,
            "suggested_vendor": event.suggested_vendor,
            "chosen_vendor": event.chosen_vendor,
            "status": event.status,
            "reason": event.reason,
            "created_at": event.created_at.isoformat(),
        }

    finally:
        db.close()


@app.get("/api/analyses/{analysis_id}/audit")
def get_audit_history(analysis_id: str):
    db = SessionLocal()

    try:
        analysis = (
            db.query(models.AnalysisRun)
            .filter(models.AnalysisRun.id == analysis_id)
            .first()
        )

        if not analysis:
            raise HTTPException(
                status_code=404,
                detail="Analysis not found.",
            )

        events = (
            db.query(models.AuditEvent)
            .filter(models.AuditEvent.analysis_id == analysis_id)
            .order_by(models.AuditEvent.created_at.desc())
            .all()
        )

        return {
            "analysis_id": analysis_id,
            "total_events": len(events),
            "events": [
                {
                    "id": event.id,
                    "decision_maker": event.decision_maker,
                    "suggested_vendor": event.suggested_vendor,
                    "chosen_vendor": event.chosen_vendor,
                    "status": event.status,
                    "reason": event.reason,
                    "created_at": event.created_at.isoformat(),
                }
                for event in events
            ],
        }

    finally:
        db.close()


@app.get("/tenders")
def get_all_tenders():

    db = SessionLocal()

    try:
        tenders = db.query(models.Tender).all()

        return [
            {
                "id": tender.id,
                "title": tender.title,
                "organization": tender.organization,
                "estimated_value": tender.estimated_value,
                "location": tender.location,
                "deadline": tender.deadline,
                "description": tender.description,
            }
            for tender in tenders
        ]

    finally:
        db.close()


@app.post("/tenders")
def create_tender(tender: TenderCreate):

    db = SessionLocal()

    try:
        new_tender = models.Tender(
            title=tender.title,
            organization=tender.organization,
            estimated_value=tender.estimated_value,
            location=tender.location,
            deadline=tender.deadline,
            description=tender.description,
        )

        db.add(new_tender)
        db.commit()
        db.refresh(new_tender)

        return {
            "message": "Tender created successfully",
            "id": new_tender.id,
            "title": new_tender.title,
            "organization": new_tender.organization,
            "estimated_value": new_tender.estimated_value,
            "location": new_tender.location,
            "deadline": new_tender.deadline,
            "description": new_tender.description,
        }

    finally:
        db.close()


