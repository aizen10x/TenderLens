
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
import re
import math

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from pydantic import BaseModel

from backend.app.db import engine, Base, SessionLocal
from backend.app import models
from backend.app.core.pipeline import run_usp1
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


app = FastAPI(
    title="TenderLens API",
    description="Backend API for TenderLens tender analysis platform",
    version="1.0.0",
)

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
    request_schema = schemas.get(
        "Body_analyze_bids_api_analyze_post", {}
    )
    properties = request_schema.get("properties", {})

    boq_schema = properties.get("boq_file", {})
    if boq_schema.get("contentMediaType"):
        boq_schema.pop("contentMediaType", None)
        boq_schema["format"] = "binary"

    vendor_schema = properties.get("vendor_files", {})
    vendor_items = vendor_schema.get("items", {})
    if vendor_items.get("contentMediaType"):
        vendor_items.pop("contentMediaType", None)
        vendor_items["format"] = "binary"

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


def normalize_vendor_names(
    vendor_names: list[str] | None,
    vendor_files: list[UploadFile],
) -> list[str]:
    if vendor_names:
        cleaned_names = []
        for value in vendor_names:
            cleaned_names.extend(
                part.strip()
                for part in value.split(",")
                if part.strip()
            )

        if len(cleaned_names) != len(vendor_files):
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Received {len(cleaned_names)} vendor names "
                    f"but {len(vendor_files)} vendor files. "
                    "The number of vendor names must match "
                    "the number of vendor files."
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
            detail=(
                "Duplicate vendor filenames found. "
                "Please provide unique vendor_names."
            ),
        )
    return generated_names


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
        raise HTTPException(status_code=400, detail="Invalid filename.")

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
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Text extraction failed: {str(error)}",
        )


@app.post("/api/analyze")
async def analyze_bids(
    boq_file: UploadFile = File(...),
    vendor_files: list[UploadFile] = File(...),
    vendor_names: list[str] | None = Form(default=None),
):
    if not vendor_files:
        raise HTTPException(
            status_code=400,
            detail="Upload at least one vendor quotation file.",
        )

    try:
        cleaned_names = normalize_vendor_names(
            vendor_names, vendor_files
        )

        with TemporaryDirectory(prefix="tenderlens_") as temp_dir:
            temp_root = Path(temp_dir)

            boq_path = await save_uploaded_file(
                boq_file, temp_root / "boq"
            )

            vendor_paths = {}
            for index, (vendor_file, vendor_name) in enumerate(
                zip(vendor_files, cleaned_names)
            ):
                saved_path = await save_uploaded_file(
                    vendor_file, temp_root / f"vendor_{index}"
                )
                vendor_paths[vendor_name] = str(saved_path)

            result = run_usp1(
                boq_file=str(boq_path),
                vendor_files=vendor_paths,
            )
            return make_json_safe(result)

    except HTTPException:
        raise

    except (ValueError, FileNotFoundError) as exc:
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
        for vendor_file in vendor_files:
            await vendor_file.close()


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
