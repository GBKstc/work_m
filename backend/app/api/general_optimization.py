from fastapi import APIRouter, HTTPException, BackgroundTasks, File, UploadFile, Response, Form
from pydantic import BaseModel
from typing import Dict, Any, Optional
from backend.app.services.algorithm_service import algorithm_service
from backend.app.services.optimization.marginal_revenue import marginal_revenue_service
from backend.app.services.optimization.existing_timetable import existing_timetable_optimizer
from backend.app.services.data_processing.schedule_processor import schedule_processor
from backend.app.db import SessionLocal
from sqlalchemy.orm import Session
from fastapi import Depends
import pandas as pd
import io
import glob
import os
import shutil

router = APIRouter()

class RunOptimizationRequest(BaseModel):
    algo_id: str
    params: Dict[str, Any] = {}
    data_set_id: Optional[str] = None  # 指定使用的数据集版本

@router.get("/algorithms")
async def get_algorithms():
    """List available algorithms"""
    return algorithm_service.list_algorithms()

@router.post("/run")
async def run_optimization(request: RunOptimizationRequest):
    """
    Trigger an optimization task.
    """
    try:
        task_id = algorithm_service.run_algorithm(request.algo_id, request.params, request.data_set_id)
        return {"task_id": task_id, "status": "SUBMITTED"}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/tasks/{task_id}")
async def get_task_status(task_id: str):
    """
    Get status of a running task.
    """
    status = algorithm_service.get_task_status(task_id)
    if status.get("status") == "NOT_FOUND":
        raise HTTPException(status_code=404, detail="Task not found")
    return status

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@router.get("/analysis/vehicle-allocation")
async def get_vehicle_allocation_analysis(db: Session = Depends(get_db)):
    """
    Get vehicle allocation analysis based on marginal revenue.
    """
    return marginal_revenue_service.calculate(db)

@router.get("/analysis/vehicle-allocation/export")
async def export_vehicle_allocation_analysis(db: Session = Depends(get_db)):
    """
    Export vehicle allocation analysis results to Excel.
    """
    excel_file = marginal_revenue_service.export_excel(db)
    timestamp = pd.Timestamp.now().strftime('%Y%m%d%H%M%S')
    filename = f"vehicle_allocation_analysis_{timestamp}.xlsx"
    
    return Response(
        content=excel_file.read(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@router.post("/existing-timetable/upload-supply-demand")
async def upload_supply_demand(
    file: UploadFile = File(...)
):
    """
    Upload Supply Demand Analysis file to system data directory.
    """
    try:
        # Validate excel
        if not file.filename.endswith(('.xls', '.xlsx')):
             raise HTTPException(status_code=400, detail="Only Excel files are supported")

        # Save to data directory
        output_dir = os.path.join(os.getcwd(), "data", "supply_demand")
        os.makedirs(output_dir, exist_ok=True)
        
        # Keep original name or append timestamp if exists?
        # Let's clean filename and prepend/append something if needed.
        # Simple: use original filename, overwrite if user wants? Or rename.
        # Better: original_name + timestamp to avoid collision but keep recognizable.
        
        timestamp = pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')
        name, ext = os.path.splitext(file.filename)
        filename = f"{name}_imported_{timestamp}{ext}"
        
        save_path = os.path.join(output_dir, filename)
        
        with open(save_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
            
        rel_path = os.path.join("supply_demand", filename)
        
        return {
            "status": "success",
            "filename": filename,
            "path": rel_path
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/existing-timetable/process-schedule")
async def process_schedule_data(
    file: UploadFile = File(...)
):
    """
    Process operational details (raw excel) into Processed Schedule Data.
    Saves the result to system data directory for management.
    """
    try:
        content = await file.read()
        df = pd.read_excel(io.BytesIO(content))
        
        processed_df = schedule_processor.process_operational_details(df)
        
        # Save to data directory
        # Ensure data/processed_schedules exists
        output_dir = os.path.join(os.getcwd(), "data", "processed_schedules")
        os.makedirs(output_dir, exist_ok=True)
        
        # Use original filename prefix if possible, or timestamp
        original_name = file.filename.rsplit('.', 1)[0]
        timestamp = pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{original_name}_processed_{timestamp}.xlsx"
        save_path = os.path.join(output_dir, filename)
        
        processed_df.to_excel(save_path, index=False)
        
        # Return path relative to 'data' directory for the file list API
        # The list_files api lists 'data' dir recursively.
        # path relative to 'data' should be 'processed_schedules/filename'
        # But list_files implementation: rel_path = os.path.relpath(full_path, target_dir)
        # target_dir is settings.DATA_DIR.
        # So it should be correct.
        
        rel_path = os.path.join("processed_schedules", filename)
        
        return {
            "status": "success",
            "filename": filename,
            "path": rel_path
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/existing-timetable/run")
async def optimize_existing_timetable(
    schedule_file: Optional[UploadFile] = File(None),
    supply_demand_file: Optional[UploadFile] = File(None),
    vehicle_file: Optional[UploadFile] = File(None),
    schedule_path: Optional[str] = Form(None),
    supply_demand_path: Optional[str] = Form(None),
    vehicle_path: Optional[str] = Form(None)
):
    """
    Optimize existing timetable.
    Supports both file upload (for new files) and file path (for system managed files).
    """
    try:
        base_dir = os.getcwd() # Project root usually
        
        # 1. Load Schedule DF
        schedule_df = None
        if schedule_file:
            content = await schedule_file.read()
            schedule_df = pd.read_excel(io.BytesIO(content))
        elif schedule_path:
            # Resolve path
            full_path = os.path.join(base_dir, schedule_path)
            if os.path.exists(full_path):
                schedule_df = pd.read_excel(full_path)
            else:
                 # Check 'data'
                 full_path_data = os.path.join(base_dir, "data", schedule_path)
                 if os.path.exists(full_path_data):
                     schedule_df = pd.read_excel(full_path_data)
        
        if schedule_df is None:
            raise HTTPException(status_code=400, detail="Schedule data is required (file or path)")

        # 2. Load Supply Demand DF
        supply_demand_df = None
        if supply_demand_file:
            content = await supply_demand_file.read()
            supply_demand_df = pd.read_excel(io.BytesIO(content), sheet_name=None)
        elif supply_demand_path:
            full_path = os.path.join(base_dir, supply_demand_path)
            if os.path.exists(full_path):
                 supply_demand_df = pd.read_excel(full_path, sheet_name=None)
            else:
                 full_path_data = os.path.join(base_dir, "data", supply_demand_path)
                 if os.path.exists(full_path_data):
                     supply_demand_df = pd.read_excel(full_path_data, sheet_name=None)
        
        if supply_demand_df is None:
             raise HTTPException(status_code=400, detail="Supply Demand data is required")

        if isinstance(supply_demand_df, dict):
            if '需求峰平时段' in supply_demand_df:
                supply_demand_df = supply_demand_df['需求峰平时段']
            else:
                supply_demand_df = list(supply_demand_df.values())[0]

        # 3. Load Vehicle Ledger (Optional)
        taizhang_df = None
        if vehicle_file:
            v_content = await vehicle_file.read()
            taizhang_df = pd.read_excel(io.BytesIO(v_content))
        elif vehicle_path:
             full_path = os.path.join(base_dir, vehicle_path)
             if os.path.exists(full_path):
                 taizhang_df = pd.read_excel(full_path)
             else:
                 full_path_data = os.path.join(base_dir, "data", vehicle_path)
                 if os.path.exists(full_path_data):
                     taizhang_df = pd.read_excel(full_path_data)
        
        if taizhang_df is None:
             # Default logic fallback
             search_paths = [
                r"solver\03-时刻表调整-xjh\盘锦排班优化-时刻表调整-xjh\集团车辆台账20251015(1).xlsx",
                "data/集团车辆台账*.xlsx"
             ]
             for p in search_paths:
                 if '*' in p:
                     files = glob.glob(p)
                     if files:
                         taizhang_df = pd.read_excel(files[-1])
                         break
                 else:
                     fp = os.path.join(base_dir, p)
                     if os.path.exists(fp):
                         taizhang_df = pd.read_excel(fp)
                         break
        
        # Execute
        result = existing_timetable_optimizer.run_optimization(schedule_df, supply_demand_df, taizhang_df)
        
        # Save output
        output_dir = os.path.join("backend", "static", "outputs")
        os.makedirs(output_dir, exist_ok=True)
        filename = f"optimized_schedule_{pd.Timestamp.now().strftime('%Y%m%d%H%M%S')}.xlsx"
        output_path = os.path.join(output_dir, filename)
        
        with open(output_path, "wb") as f:
            f.write(result["excel_file"].read())
            
        return {
            "stats": result["stats"],
            "details": result.get("details", []),
            "download_url": f"/api/v1/optimization/existing-timetable/download/{filename}",
            "message": result.get("message")
        }

    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Optimization failed: {str(e)}")

@router.get("/existing-timetable/download/{filename}")
async def download_optimized_result(filename: str):
    """Download the optimized result file"""
    file_path = os.path.join("backend", "static", "outputs", filename)
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="File not found")
        
    return Response(
        content=open(file_path, "rb").read(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )
