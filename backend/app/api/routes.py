"""
Routes API - 线路管理接口
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Optional
from pydantic import BaseModel

from backend.app.db import SessionLocal
from backend.app.models.base_models import Route, Station, Vehicle, Departure


router = APIRouter()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# Pydantic Schemas
class RouteResponse(BaseModel):
    id: str
    route_no: str
    route_name: Optional[str]
    company: Optional[str]
    fleet: Optional[str]
    route_type: Optional[str]
    line_status: Optional[str]
    start_station: Optional[str]
    end_station: Optional[str]
    upstream_length: Optional[float]
    down_length: Optional[float]
    total_stations: Optional[int]
    total_vehicles: Optional[int]
    total_departures: Optional[int]
    
    class Config:
        from_attributes = True


class StationResponse(BaseModel):
    id: str
    station_name: str
    station_order: int
    direction: Optional[str]
    
    class Config:
        from_attributes = True


class DepartureResponse(BaseModel):
    id: str
    departure_time: str
    direction: Optional[str]
    day_type: Optional[str]
    shift_type: Optional[str]
    
    class Config:
        from_attributes = True


@router.get("/routes")
async def list_routes(
    company: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """
    列出所有线路
    """
    query = db.query(Route).filter(Route.is_active == True)
    
    if company:
        query = query.filter(Route.company == company)
    
    routes = query.offset(skip).limit(limit).all()
    total = query.count()
    
    result = []
    for route in routes:
        # 统计站点数和车辆数
        station_count = db.query(func.count(Station.id)).filter(Station.route_id == route.id).scalar() or 0
        vehicle_count = db.query(func.count(Vehicle.id)).filter(Vehicle.route_id == route.id).scalar() or 0
        departure_count = db.query(func.count(Departure.id)).filter(Departure.route_id == route.id).scalar() or 0
        
        result.append({
            "id": route.id,
            "route_no": route.route_no,
            "route_name": route.route_name,
            "company": route.company,
            "fleet": route.fleet,
            "route_type": route.route_type,
            "line_status": route.line_status,
            "start_station": route.start_station,
            "end_station": route.end_station,
            "upstream_length": route.upstream_length,
            "down_length": route.down_length,
            "total_stations": station_count,
            "total_vehicles": vehicle_count,
            "total_departures": departure_count
        })
    
    return {
        "code": 200,
        "data": {
            "items": result,
            "total": total
        }
    }


@router.get("/routes/{route_id}")
async def get_route(route_id: str, db: Session = Depends(get_db)):
    """
    获取线路详情
    """
    route = db.query(Route).filter(Route.id == route_id, Route.is_active == True).first()
    if not route:
        raise HTTPException(status_code=404, detail="Route not found")
    
    station_count = db.query(func.count(Station.id)).filter(Station.route_id == route.id).scalar() or 0
    vehicle_count = db.query(func.count(Vehicle.id)).filter(Vehicle.route_id == route.id).scalar() or 0
    departure_count = db.query(func.count(Departure.id)).filter(Departure.route_id == route.id).scalar() or 0
    
    return {
        "code": 200,
        "data": {
            "id": route.id,
            "route_no": route.route_no,
            "route_name": route.route_name,
            "company": route.company,
            "fleet": route.fleet,
            "route_type": route.route_type,
            "total_length": route.total_length,
            "first_departure": route.first_departure,
            "last_departure": route.last_departure,
            "peak_interval": route.peak_interval,
            "offpeak_interval": route.offpeak_interval,
            "total_stations": station_count,
            "total_vehicles": vehicle_count,
            "total_departures": departure_count
        }
    }


@router.get("/routes/{route_id}/stations")
async def get_route_stations(route_id: str, db: Session = Depends(get_db)):
    """
    获取线路站点列表
    """
    route = db.query(Route).filter(Route.id == route_id).first()
    if not route:
        raise HTTPException(status_code=404, detail="Route not found")
    
    stations = db.query(Station).filter(Station.route_id == route_id).order_by(Station.station_order).all()
    
    return {
        "code": 200,
        "data": {
            "route_no": route.route_no,
            "stations": [
                {
                    "id": s.id,
                    "station_name": s.station_name,
                    "station_order": s.station_order,
                    "direction": s.direction,
                    "is_terminal": s.is_terminal
                }
                for s in stations
            ]
        }
    }


@router.get("/routes/{route_id}/departures")
async def get_route_departures(
    route_id: str,
    day_type: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """
    获取线路发车表
    """
    route = db.query(Route).filter(Route.id == route_id).first()
    if not route:
        raise HTTPException(status_code=404, detail="Route not found")
    
    query = db.query(Departure).filter(Departure.route_id == route_id, Departure.is_active == True)
    
    if day_type:
        query = query.filter(Departure.day_type == day_type)
    
    departures = query.order_by(Departure.departure_time).all()
    
    return {
        "code": 200,
        "data": {
            "route_no": route.route_no,
            "departures": [
                {
                    "id": d.id,
                    "departure_time": d.departure_time,
                    "direction": d.direction,
                    "day_type": d.day_type,
                    "shift_type": d.shift_type,
                    "run_no": d.run_no
                }
                for d in departures
            ],
            "total": len(departures)
        }
    }
