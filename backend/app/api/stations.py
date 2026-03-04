from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel

from backend.app.db import get_db
from backend.app.models.base_models import Station, Route

router = APIRouter()

# --- Pydantic Schemas ---
class StationResponse(BaseModel):
    id: str
    station_name: str
    station_order: int
    direction: Optional[str]
    route_id: str
    route_no: Optional[str] = None
    longitude: Optional[float] = None
    latitude: Optional[float] = None
    is_terminal: bool
    
    class Config:
        from_attributes = True

# --- Endpoints ---

@router.get("/stations", response_model=List[StationResponse])
async def list_stations(
    skip: int = 0, 
    limit: int = 100,
    station_name: Optional[str] = None,
    route_no: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """
    List stations with pagination and filtering
    """
    query = db.query(Station).join(Route).filter(Route.is_active == True)
    
    if station_name:
        query = query.filter(Station.station_name.contains(station_name))
    if route_no:
        query = query.filter(Route.route_no.contains(route_no))
        
    stations = query.offset(skip).limit(limit).all()
    
    # Populate route_no manually if not using Eager Loading or Map
    # But since we joined, we can access station.route
    
    results = []
    for s in stations:
        s_dict = {
            "id": s.id,
            "station_name": s.station_name,
            "station_order": s.station_order,
            "direction": s.direction,
            "route_id": s.route_id,
            "route_no": s.route.route_no if s.route else None,
            "longitude": s.longitude,
            "latitude": s.latitude,
            "is_terminal": s.is_terminal
        }
        results.append(s_dict)
        
    return results
