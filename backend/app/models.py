
from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    Text,
    DateTime,
    ForeignKey,
    JSON,
)

from backend.app.db import Base


def utc_now():
    """Return the current timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


class Tender(Base):
    __tablename__ = "tenders"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False)
    organization = Column(String(255), nullable=True)
    estimated_value = Column(Float, nullable=True)
    location = Column(String(255), nullable=True)
    deadline = Column(String(100), nullable=True)
    description = Column(Text, nullable=True)


class AnalysisRecord(Base):
    __tablename__ = "analysis_records"

    id = Column(String(64), primary_key=True, index=True)
    boq_file = Column(String(255), nullable=True)
    vendor_names = Column(JSON, nullable=False)
    suggested_vendor = Column(String(255), nullable=True)

    created_at = Column(
        DateTime,
        nullable=False,
        default=utc_now,
    )


class AnalysisResultRecord(Base):
    __tablename__ = "analysis_results"

    analysis_id = Column(
        String(64),
        ForeignKey("analysis_records.id"),
        primary_key=True,
    )

    result_json = Column(JSON, nullable=False)

    created_at = Column(
        DateTime,
        nullable=False,
        default=utc_now,
    )


class AwardDecision(Base):
    __tablename__ = "award_decisions"

    id = Column(Integer, primary_key=True, index=True)
    analysis_id = Column(String(64), nullable=False, index=True)

    suggested_vendor = Column(String(255), nullable=True)
    chosen_vendor = Column(String(255), nullable=False)

    decision_status = Column(String(30), nullable=False)
    decision_maker = Column(String(255), nullable=False)
    reason = Column(Text, nullable=True)

    created_at = Column(
        DateTime,
        nullable=False,
        default=utc_now,
    )


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    analysis_id = Column(String(64), nullable=False, index=True)

    decision_id = Column(
        Integer,
        ForeignKey("award_decisions.id"),
        nullable=False,
    )

    action = Column(String(50), nullable=False)
    suggested_vendor = Column(String(255), nullable=True)
    previous_vendor = Column(String(255), nullable=True)
    new_vendor = Column(String(255), nullable=False)

    decision_maker = Column(String(255), nullable=False)
    reason = Column(Text, nullable=True)

    created_at = Column(
        DateTime,
        nullable=False,
        default=utc_now,
    )


class AnalysisRun(Base):
    __tablename__ = "analysis_runs"

    id = Column(String(36), primary_key=True, index=True)
    boq_file = Column(String(255), nullable=False)
    vendor_count = Column(Integer, nullable=False)
    result_json = Column(Text, nullable=False)
    created_at = Column(DateTime, default=utc_now, nullable=False)


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id = Column(Integer, primary_key=True, index=True)

    analysis_id = Column(
        String(36),
        ForeignKey("analysis_runs.id"),
        nullable=False,
        index=True,
    )

    decision_maker = Column(String(255), nullable=False)
    suggested_vendor = Column(String(255), nullable=True)
    chosen_vendor = Column(String(255), nullable=False)
    status = Column(String(30), nullable=False)
    reason = Column(Text, nullable=True)

    created_at = Column(DateTime, default=utc_now, nullable=False)
