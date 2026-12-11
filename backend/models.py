"""SQLAlchemy ORM models for inspections, work orders, and self-learning feedback logs."""
from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from database import Base


def utc_now():
    return datetime.now(timezone.utc)


class Inspection(Base):
    __tablename__ = "inspections"

    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime(timezone=True), default=utc_now, index=True)
    shift = Column(Integer, nullable=False, default=6, index=True)
    machine_line = Column(String(64), nullable=False, index=True)
    sku = Column(String(64), nullable=False, index=True)
    batch_id = Column(String(64), nullable=False, index=True)
    serial_number = Column(String(64), nullable=False)
    defect_type = Column(String(64), nullable=False, default="CLEAN", index=True)
    confidence = Column(Float, nullable=False, default=0.0)
    severity = Column(String(32), nullable=False, default="NONE")
    snapshot_url = Column(String(255), nullable=False, default="")
    status = Column(String(32), nullable=False, default="PASSED", index=True)
    bboxes_json = Column(Text, nullable=False, default="[]")
    ocr_raw_json = Column(Text, nullable=False, default="{}")

    work_orders = relationship("WorkOrder", back_populates="inspection")
    feedback_logs = relationship("FeedbackLog", back_populates="inspection")


class WorkOrder(Base):
    __tablename__ = "work_orders"

    id = Column(Integer, primary_key=True, index=True)
    work_order_code = Column(String(32), unique=True, nullable=False, index=True)
    inspection_id = Column(Integer, ForeignKey("inspections.id"), nullable=True)
    target_asset = Column(String(128), nullable=False)
    priority = Column(String(32), nullable=False, default="HIGH")
    assigned_team = Column(String(128), nullable=False, default="Mechanical Maintenance Team")
    root_cause = Column(Text, nullable=False)
    sop_citation = Column(String(255), nullable=False)
    action_steps_json = Column(Text, nullable=False, default="[]")
    impact_prevented = Column(String(255), nullable=False, default="")
    maintenance_window = Column(String(128), nullable=False, default="Next Break (15 min)")
    status = Column(String(32), nullable=False, default="OPEN", index=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, index=True)

    inspection = relationship("Inspection", back_populates="work_orders")
    feedback_logs = relationship("FeedbackLog", back_populates="work_order")


class FeedbackLog(Base):
    __tablename__ = "feedback_logs"

    id = Column(Integer, primary_key=True, index=True)
    work_order_id = Column(Integer, ForeignKey("work_orders.id"), nullable=True)
    inspection_id = Column(Integer, ForeignKey("inspections.id"), nullable=False)
    feedback_type = Column(String(32), nullable=False, index=True)  # VERIFIED_FIX | FALSE_POSITIVE
    technician_notes = Column(Text, nullable=False, default="")
    created_at = Column(DateTime(timezone=True), default=utc_now, index=True)

    work_order = relationship("WorkOrder", back_populates="feedback_logs")
    inspection = relationship("Inspection", back_populates="feedback_logs")
