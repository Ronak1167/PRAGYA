"""PRAGYA — Copilot API Endpoint"""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from ..core.database import get_db
from ..models import db_models, schemas
from ..services.prediction_svc import CopilotService
from ..services.rag_svc import RAGService
from ..services.ollama_svc import OllamaService

router = APIRouter()

# Dependency injection for services
def get_copilot_service():
    return CopilotService(RAGService(), OllamaService())


@router.post("/query")
async def query_copilot(
    req: schemas.CopilotRequest,
    db: Session = Depends(get_db),
    copilot: CopilotService = Depends(get_copilot_service)
):
    """Send a query to the local LLM, augmented by ChromaDB."""
    
    prediction = None
    if req.context_prediction_id:
        prediction = db.query(db_models.Prediction).filter(
            db_models.Prediction.id == req.context_prediction_id
        ).first()
        
    result = await copilot.query(req.query, prediction)
    return result


@router.post("/query/stream")
async def query_copilot_stream(
    req: schemas.CopilotRequest,
    db: Session = Depends(get_db),
    copilot: CopilotService = Depends(get_copilot_service)
):
    """Send a query and stream the response via Server-Sent Events."""
    
    prediction = None
    if req.context_prediction_id:
        prediction = db.query(db_models.Prediction).filter(
            db_models.Prediction.id == req.context_prediction_id
        ).first()
        
    async def event_generator():
        async for chunk in copilot.query_stream(req.query, prediction):
            # SSE format
            yield f"data: {chunk}\n\n"
            
    return StreamingResponse(event_generator(), media_type="text/event-stream")
