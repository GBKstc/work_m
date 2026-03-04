from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel
import datetime

from backend.app.db import get_db
from backend.app.models.base_models import Driver

router = APIRouter()

# --- Pydantic Schemas ---
class DriverResponse(BaseModel):
    id: str
    name: str
    employee_id: str
    phone: Optional[str] = None
    license_number: Optional[str] = None
    company: Optional[str] = None
    fleet: Optional[str] = None
    status: str
    created_at: datetime.datetime
    
    class Config:
        from_attributes = True

class DriverUpdate(BaseModel):
    status: Optional[str] = None
    phone: Optional[str] = None
    # Add other updatable fields as needed

# --- Endpoints ---

@router.get("/drivers", response_model=List[DriverResponse])
async def list_drivers(
    skip: int = 0, 
    limit: int = 100,
    name: Optional[str] = None,
    employee_id: Optional[str] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """
    List drivers with pagination and filtering
    """
    query = db.query(Driver).filter(Driver.is_active == True)
    
    if name:
        query = query.filter(Driver.name.contains(name))
    if employee_id:
        query = query.filter(Driver.employee_id.contains(employee_id))
    if status:
        query = query.filter(Driver.status == status)
        
    return query.offset(skip).limit(limit).all()

@router.patch("/drivers/{driver_id}", response_model=DriverResponse)
async def update_driver(
    driver_id: str,
    driver_update: DriverUpdate,
    db: Session = Depends(get_db)
):
    """
    Update driver info
    """
    driver = db.query(Driver).filter(Driver.id == driver_id).first()
    if not driver:
        raise HTTPException(status_code=404, detail="Driver not found")
        
    if driver_update.status:
        driver.status = driver_update.status
    if driver_update.phone:
        driver.phone = driver_update.phone
        
    db.commit()
    db.refresh(driver)
    return driver
