from fastapi import APIRouter, Depends, HTTPException, status
from datetime import datetime
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel
from backend.app.db import get_db
from backend.app.services.plan_service import plan_service, Plan
from backend.app.models.plan_models import Plan as PlanModel # Alias to avoid confusion if needed
# Need Pydantic models for response

router = APIRouter()

# --- Pydantic Schemas ---
class PlanBase(BaseModel):
    name: Optional[str] = None

class PlanCreateImport(PlanBase):
    csv_path: str
    algo_task_id: Optional[str] = None
    data_set_id: Optional[str] = None

class PlanResponse(PlanBase):
    id: str
    type: Optional[str] = None
    status: Optional[str] = None
    created_at: Optional[datetime] = None 
    data_set_id: Optional[str] = None
    
    class Config:
        from_attributes = True

# Gantt Chart Schemas
class GanttTaskResponse(BaseModel):
    id: int
    resourceId: str
    name: str
    startTime: str
    endTime: str
    color: Optional[str] = None

class GanttResourceResponse(BaseModel):
    id: str
    name: str
    group: Optional[str] = None

class GanttDataResponse(BaseModel):
    resources: List[GanttResourceResponse]
    tasks: List[GanttTaskResponse]

# --- Endpoints ---

@router.post("/import", response_model=PlanResponse)
async def import_plan(plan_in: PlanCreateImport, db: Session = Depends(get_db)):
    """
    Create a new plan by importing an algorithm result CSV.
    """
    try:
        new_plan = plan_service.create_plan_from_csv(
            db=db,
            name=plan_in.name,
            csv_path=plan_in.csv_path,
            algo_task_id=plan_in.algo_task_id,
            data_set_id=plan_in.data_set_id
        )
        return new_plan
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/", response_model=List[PlanResponse])
async def list_plans(db: Session = Depends(get_db)):
    """
    List all plans.
    """
    return plan_service.list_plans(db)

@router.get("/{plan_id}", response_model=PlanResponse)
async def get_plan(plan_id: str, db: Session = Depends(get_db)):
    """
    Get a specific plan by ID.
    """
    plan = plan_service.get_plan(db, plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    return plan

@router.get("/{plan_id}/tasks", response_model=GanttDataResponse)
async def get_plan_tasks(plan_id: str, db: Session = Depends(get_db)):
    """
    获取方案对应的甘特图数据 (Gantt chart data for a plan)
    """
    plan = plan_service.get_plan(db, plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    
    # 从 plan.tasks 转换为前端 Gantt 格式
    resources = []
    tasks = []
    vehicle_set = set()
    
    for t in plan.tasks:
        if t.vehicle_id not in vehicle_set:
            resources.append(GanttResourceResponse(
                id=t.vehicle_id,
                name=t.vehicle_id,
                group=t.line_no
            ))
            vehicle_set.add(t.vehicle_id)
        tasks.append(GanttTaskResponse(
            id=t.id,
            resourceId=t.vehicle_id,
            name=f"{t.line_no} - {t.task_type}",
            startTime=t.start_time.isoformat() if t.start_time else "",
            endTime=t.end_time.isoformat() if t.end_time else "",
            color="#3B82F6" if t.task_type == "RUN" else "#10B981"
        ))
    
    return GanttDataResponse(resources=resources, tasks=tasks)
