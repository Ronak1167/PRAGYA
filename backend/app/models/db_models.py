"""PRAGYA — SQLAlchemy ORM Models"""
from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Float, Text, DateTime, JSON, Boolean
from ..core.database import Base


class Prediction(Base):
    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True, index=True)
    node = Column(String(64), nullable=False, index=True)
    risk_score = Column(Float, nullable=False)
    fault_type = Column(String(64), nullable=False)
    fault_type_code = Column(Integer, nullable=False)
    confidence = Column(Float, nullable=False)
    time_to_impact_seconds = Column(Integer)
    feature_snapshot = Column(JSON)
    top_features = Column(JSON)
    status = Column(String(32), default="active", index=True)
    acknowledged_by = Column(String(128))
    resolution_notes = Column(Text)
    created_at = Column(DateTime(timezone=True),
                         default=lambda: datetime.now(timezone.utc))


class FaultLabel(Base):
    __tablename__ = "fault_labels"

    id = Column(Integer, primary_key=True, index=True)
    scenario_name = Column(String(128), nullable=False)
    fault_type = Column(String(64), nullable=False)
    node = Column(String(64), nullable=False)
    start_ts = Column(DateTime(timezone=True), nullable=False)
    end_ts = Column(DateTime(timezone=True))
    severity = Column(String(32), default="medium")
    created_at = Column(DateTime(timezone=True),
                         default=lambda: datetime.now(timezone.utc))
