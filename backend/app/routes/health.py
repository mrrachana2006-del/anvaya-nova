"""
Health & Diagnostics Router
"""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from sqlalchemy import text
from backend.app.config import settings
from backend.app.database.session import get_db

router = APIRouter(tags=["Health"])

@router.get("/health", status_code=status.HTTP_200_OK)
def get_health(db: Session = Depends(get_db)):
    """
    Returns backend health status, application version, database connectivity, and timestamp.
    """
    db_status = "connected"
    try:
        db.execute(text("SELECT 1"))
    except Exception as ex:
        db_status = f"disconnected: {str(ex)}"
        
    return {
        "status": "healthy" if db_status == "connected" else "degraded",
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "database": db_status,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

