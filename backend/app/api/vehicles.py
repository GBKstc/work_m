from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel

from backend.app.db import get_db
from backend.app.models.base_models import Vehicle
from backend.app.models.dataset_models import DataSet

router = APIRouter()

# --- Pydantic Schemas ---
from datetime import datetime

class VehicleResponse(BaseModel):
    id: str
    vehicle_no: str
    plate_no: Optional[str] = None
    company: Optional[str] = None
    fleet: Optional[str] = None
    depot: Optional[str] = None
    vehicle_type: Optional[str] = None
    brand: Optional[str] = None
    model: Optional[str] = None
    fuel_type: Optional[str] = None
    seat_count: Optional[int] = None
    capacity: Optional[int] = None
    purchase_date: Optional[datetime] = None
    status: str
    
    class Config:
        from_attributes = True

class VehicleUpdate(BaseModel):
    status: str

# --- Endpoints ---

@router.get("/vehicles", response_model=List[VehicleResponse])
async def list_vehicles(
    skip: int = 0, 
    limit: int = 100,
    vehicle_no: Optional[str] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """
    List vehicles with pagination and filtering
    """
    query = db.query(Vehicle).filter(Vehicle.is_active == True)
    
    if vehicle_no:
        query = query.filter(Vehicle.vehicle_no.contains(vehicle_no))
    if status:
        query = query.filter(Vehicle.status == status)
        
    return query.offset(skip).limit(limit).all()

@router.patch("/vehicles/{vehicle_id}", response_model=VehicleResponse)
async def update_vehicle_status(
    vehicle_id: str,
    vehicle_update: VehicleUpdate,
    db: Session = Depends(get_db)
):
    """
    Update vehicle status (available, operating, maintenance, fault)
    """
    vehicle = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
    if not vehicle:
        raise HTTPException(status_code=404, detail="Vehicle not found")
        
    if vehicle_update.status not in ["available", "operating", "maintenance", "fault"]:
         raise HTTPException(status_code=400, detail="Invalid status")
         
    vehicle.status = vehicle_update.status
    db.commit()
    db.refresh(vehicle)
    return vehicle
