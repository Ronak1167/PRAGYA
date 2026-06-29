"""PRAGYA — Predictions API Endpoint"""
from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..core.database import get_db
from ..models import db_models, schemas

router = APIRouter()


@router.get("/active", response_model=List[schemas.PredictionResponse])
def get_active_predictions(db: Session = Depends(get_db)):
    """Fetch all active network predictions sorted by risk score."""
    predictions = (
        db.query(db_models.Prediction)
        .filter(db_models.Prediction.status == "active")
        .order_by(db_models.Prediction.risk_score.desc())
        .limit(20)
        .all()
    )
    return predictions


@router.get("/history", response_model=List[schemas.PredictionResponse])
def get_prediction_history(limit: int = 50, db: Session = Depends(get_db)):
    """Fetch historical predictions."""
    predictions = (
        db.query(db_models.Prediction)
        .order_by(db_models.Prediction.created_at.desc())
        .limit(limit)
        .all()
    )
    return predictions


@router.post("/{prediction_id}/acknowledge")
def acknowledge_prediction(prediction_id: int, db: Session = Depends(get_db)):
    """Mark a prediction as acknowledged."""
    pred = db.query(db_models.Prediction).filter(db_models.Prediction.id == prediction_id).first()
    if not pred:
        raise HTTPException(status_code=404, detail="Prediction not found")
    
    pred.status = "acknowledged"
    db.commit()
    return {"status": "success"}
