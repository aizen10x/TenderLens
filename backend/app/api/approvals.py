
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.exc import SQLAlchemyError

from backend.app.db import SessionLocal
from backend.app.models import (
    AnalysisRecord,
    AwardDecision,
    AuditLog,
)


router = APIRouter(
    prefix="/api",
    tags=["Approvals and Audit"],
)


class ApprovalRequest(BaseModel):
    analysis_id: str
    suggested_vendor: str | None = None
    chosen_vendor: str = Field(min_length=1, max_length=255)
    decision_status: str
    decision_maker: str = Field(min_length=1, max_length=255)
    reason: str | None = None


def validate_analysis_id(analysis_id: str) -> str:
    try:
        return str(UUID(analysis_id))
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(
            status_code=400,
            detail="Invalid analysis_id. A valid UUID is required.",
        )


@router.post("/approvals")
def save_approval(request: ApprovalRequest):
    analysis_id = validate_analysis_id(request.analysis_id)

    status = request.decision_status.strip().upper()
    chosen_vendor = request.chosen_vendor.strip()
    decision_maker = request.decision_maker.strip()

    suggested_vendor = (
        request.suggested_vendor.strip()
        if request.suggested_vendor
        else None
    )

    reason = request.reason.strip() if request.reason else None

    if status not in {"APPROVED", "OVERRIDDEN"}:
        raise HTTPException(
            status_code=400,
            detail="decision_status must be APPROVED or OVERRIDDEN.",
        )

    if not chosen_vendor or not decision_maker:
        raise HTTPException(
            status_code=400,
            detail="Chosen vendor and decision maker are required.",
        )

    if status == "OVERRIDDEN" and not reason:
        raise HTTPException(
            status_code=400,
            detail="A reason is required when overriding a recommendation.",
        )

    db = SessionLocal()

    try:
        # 1. Verify that this analysis actually exists.
        analysis = (
            db.query(AnalysisRecord)
            .filter(AnalysisRecord.id == analysis_id)
            .first()
        )

        if not analysis:
            raise HTTPException(
                status_code=404,
                detail="Analysis not found. Run the analysis before saving a decision.",
            )

        # 2. Verify that the chosen vendor belongs to this analysis.
        registered_vendors = analysis.vendor_names or []

        if chosen_vendor not in registered_vendors:
            raise HTTPException(
                status_code=400,
                detail="Chosen vendor does not belong to this analysis.",
            )

        # 3. Verify the suggested vendor against the stored recommendation.
        actual_suggestion = analysis.suggested_vendor

        if suggested_vendor != actual_suggestion:
            raise HTTPException(
                status_code=400,
                detail="Suggested vendor does not match the registered analysis recommendation.",
            )

        # 4. Approval is allowed only for the actual recommendation.
        if status == "APPROVED":
            if not actual_suggestion:
                raise HTTPException(
                    status_code=400,
                    detail="There is no registered recommendation to approve.",
                )

            if chosen_vendor != actual_suggestion:
                raise HTTPException(
                    status_code=400,
                    detail="Approval must select the suggested vendor.",
                )

        # 5. Find the previous decision for audit history.
        previous_decision = (
            db.query(AwardDecision)
            .filter(AwardDecision.analysis_id == analysis_id)
            .order_by(
                AwardDecision.created_at.desc(),
                AwardDecision.id.desc(),
            )
            .first()
        )

        previous_vendor = (
            previous_decision.chosen_vendor
            if previous_decision
            else None
        )

        # 6. Save the decision.
        decision = AwardDecision(
            analysis_id=analysis_id,
            suggested_vendor=actual_suggestion,
            chosen_vendor=chosen_vendor,
            decision_status=status,
            decision_maker=decision_maker,
            reason=reason,
        )

        db.add(decision)
        db.flush()

        # 7. Save the corresponding audit entry.
        audit = AuditLog(
            analysis_id=analysis_id,
            decision_id=decision.id,
            action=status,
            suggested_vendor=actual_suggestion,
            previous_vendor=previous_vendor,
            new_vendor=chosen_vendor,
            decision_maker=decision_maker,
            reason=reason,
        )

        db.add(audit)

        # Both records are committed together.
        db.commit()

        db.refresh(decision)
        db.refresh(audit)

        return {
            "message": "Decision and audit record saved successfully.",
            "decision": {
                "id": decision.id,
                "analysis_id": decision.analysis_id,
                "suggested_vendor": decision.suggested_vendor,
                "chosen_vendor": decision.chosen_vendor,
                "decision_status": decision.decision_status,
                "decision_maker": decision.decision_maker,
                "reason": decision.reason,
                "created_at": decision.created_at.isoformat(),
            },
            "audit": {
                "id": audit.id,
                "action": audit.action,
                "previous_vendor": audit.previous_vendor,
                "new_vendor": audit.new_vendor,
                "created_at": audit.created_at.isoformat(),
            },
        }

    except HTTPException:
        db.rollback()
        raise

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not save the decision. Database transaction rolled back.",
        )

    finally:
        db.close()


@router.get("/approvals/{analysis_id}")
def get_approval_history(analysis_id: str):
    analysis_id = validate_analysis_id(analysis_id)

    db = SessionLocal()

    try:
        # Only return history for a registered analysis.
        analysis = (
            db.query(AnalysisRecord)
            .filter(AnalysisRecord.id == analysis_id)
            .first()
        )

        if not analysis:
            raise HTTPException(
                status_code=404,
                detail="Analysis not found.",
            )

        decisions = (
            db.query(AwardDecision)
            .filter(AwardDecision.analysis_id == analysis_id)
            .order_by(
                AwardDecision.created_at.desc(),
                AwardDecision.id.desc(),
            )
            .all()
        )

        audit_logs = (
            db.query(AuditLog)
            .filter(AuditLog.analysis_id == analysis_id)
            .order_by(
                AuditLog.created_at.desc(),
                AuditLog.id.desc(),
            )
            .all()
        )

        return {
            "analysis_id": analysis_id,
            "decision_count": len(decisions),
            "decisions": [
                {
                    "id": item.id,
                    "suggested_vendor": item.suggested_vendor,
                    "chosen_vendor": item.chosen_vendor,
                    "decision_status": item.decision_status,
                    "decision_maker": item.decision_maker,
                    "reason": item.reason,
                    "created_at": item.created_at.isoformat(),
                }
                for item in decisions
            ],
            "audit_count": len(audit_logs),
            "audit_history": [
                {
                    "id": item.id,
                    "decision_id": item.decision_id,
                    "action": item.action,
                    "suggested_vendor": item.suggested_vendor,
                    "previous_vendor": item.previous_vendor,
                    "new_vendor": item.new_vendor,
                    "decision_maker": item.decision_maker,
                    "reason": item.reason,
                    "created_at": item.created_at.isoformat(),
                }
                for item in audit_logs
            ],
        }

    finally:
        db.close()
