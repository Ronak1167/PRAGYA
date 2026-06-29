"""PRAGYA — Pydantic Schemas"""
from datetime import datetime
from typing import Optional, Any
from pydantic import BaseModel, Field


class FeatureSnapshot(BaseModel):
    latency_ms_mean: Optional[float] = None
    packet_loss_pct_mean: Optional[float] = None
    tx_bytes_rate_mean: Optional[float] = None
    rx_bytes_rate_mean: Optional[float] = None
    # Can contain other dynamic fields


class TopFeature(BaseModel):
    feature: str
    label: str
    shap_value: float
    value: float
    direction: str


class PredictionResponse(BaseModel):
    id: int
    node: str
    risk_score: float
    fault_type: str
    confidence: float
    time_to_impact_seconds: Optional[int] = None
    top_features: Optional[list[TopFeature]] = None
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


class CopilotRequest(BaseModel):
    query: str
    context_prediction_id: Optional[int] = None


class CopilotContext(BaseModel):
    node: Optional[str] = None
    risk_score: Optional[float] = None
    fault_type: Optional[str] = None
    time_to_impact: Optional[int] = None
    top_features: Optional[list[TopFeature]] = None
