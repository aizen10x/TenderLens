
from uuid import UUID

from fastapi import APIRouter, HTTPException

from backend.app import models
from backend.app.db import SessionLocal


router = APIRouter(
    prefix="/api/analyses",
    tags=["Analysis History"],
)


@router.get("")
def list_analyses():
    """Return analyses whose complete results are saved."""

    db = SessionLocal()

    try:
        records = (
            db.query(models.AnalysisRecord)
            .join(
                models.AnalysisResultRecord,
                models.AnalysisRecord.id
                == models.AnalysisResultRecord.analysis_id,
            )
            .order_by(models.AnalysisRecord.created_at.desc())
            .all()
        )

        return [
            {
                "analysis_id": record.id,
                "boq_file": record.boq_file,
                "vendor_names": record.vendor_names,
                "suggested_vendor": record.suggested_vendor,
                "created_at": (
                    record.created_at.isoformat()
                    if record.created_at
                    else None
                ),
            }
            for record in records
        ]

    finally:
        db.close()


@router.get("/{analysis_id}")
def get_analysis(analysis_id: str):
    """Restore the complete result of a previously saved analysis."""

    try:
        UUID(analysis_id)
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(
            status_code=400,
            detail="Invalid analysis ID.",
        )

    db = SessionLocal()

    try:
        record = (
            db.query(models.AnalysisRecord)
            .filter(models.AnalysisRecord.id == analysis_id)
            .first()
        )

        if not record:
            raise HTTPException(
                status_code=404,
                detail="Analysis not found.",
            )

        saved_result = (
            db.query(models.AnalysisResultRecord)
            .filter(
                models.AnalysisResultRecord.analysis_id == analysis_id
            )
            .first()
        )

        if not saved_result:
            raise HTTPException(
                status_code=404,
                detail="Saved analysis result is not available.",
            )

        return saved_result.result_json

    finally:
        db.close()
