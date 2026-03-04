from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel
import datetime

from backend.app.db import get_db
from backend.app.models.base_models import Depot

router = APIRouter()

# --- Pydantic Schemas ---
class DepotResponse(BaseModel):
    id: str
    name: str
    address: Optional[str] = None
    capacity: Optional[int] = None
    company: Optional[str] = None
    longitude: Optional[float] = None
    latitude: Optional[float] = None
    service_routes: Optional[str] = None
    created_at: datetime.datetime
    
    class Config:
        from_attributes = True

# --- Endpoints ---

@router.get("/depots", response_model=List[DepotResponse])
async def list_depots(
    skip: int = 0, 
    limit: int = 100,
    name: Optional[str] = None,
    company: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """
    List depots with pagination and filtering
    """
    query = db.query(Depot).filter(Depot.is_active == True)
    
    if name:
        query = query.filter(Depot.name.contains(name))
    if company:
        query = query.filter(Depot.company.contains(company))
        
    return query.offset(skip).limit(limit).all()
