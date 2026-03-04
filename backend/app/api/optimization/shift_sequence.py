
from fastapi import APIRouter, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse, FileResponse
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import pandas as pd
import io
import os
import shutil
import uuid
import traceback
from datetime import datetime
from backend.app.services.shift_sequence_optimization import ShiftSequenceOptimizer

router = APIRouter()
optimizer = ShiftSequenceOptimizer()

# Task Status Store
# Key: task_id
# Value: { 'status': 'PENDING'|'RUNNING'|'COMPLETED'|'FAILED', 'result': ..., 'error': ..., 'created_at': ... }
tasks_store: Dict[str, Dict[str, Any]] = {}

# Directory for temp files
TEMP_DIR = "temp_optimization"
os.makedirs(TEMP_DIR, exist_ok=True)

def run_optimization_task(task_id: str, schedule_data: List[Dict], sepoint_data: List[Dict]):
    """Background task wrapper"""
    try:
        tasks_store[task_id]['status'] = 'RUNNING'
        
        # Run optimization
        # This is synchronous CPU bound, but running in a thread via BackgroundTasks logic (FastAPI handles it if async def is not used, 
        # but since we are calling it from a normal def, it runs in threadpool)
        # Actually BackgroundTasks runs in the background after response.
        
        result = optimizer.optimize(schedule_data, sepoint_data)
        
        tasks_store[task_id]['status'] = 'COMPLETED'
        tasks_store[task_id]['result'] = result
        tasks_store[task_id]['completed_at'] = datetime.now()
        
    except Exception as e:
        traceback.print_exc()
        tasks_store[task_id]['status'] = 'FAILED'
        tasks_store[task_id]['error'] = str(e)

@router.post("/run")
async def run_optimization(
    background_tasks: BackgroundTasks,
    schedule_file: UploadFile = File(...),
    sepoint_file: UploadFile = File(...)
):
    try:
        # Read files
        schedule_content = await schedule_file.read()
        sepoint_content = await sepoint_file.read()
        
        def read_file(file: UploadFile, content: bytes):
            filename = file.filename.lower()
            if filename.endswith('.xlsx') or filename.endswith('.xls'):
                return pd.read_excel(io.BytesIO(content))
            return pd.read_csv(io.BytesIO(content))

        # Parse files
        try:
            schedule_df = read_file(schedule_file, schedule_content)
            sepoint_df = read_file(sepoint_file, sepoint_content)
        except Exception as e:
            print(f"DEBUG: File Parsing Error: {e}")
            traceback.print_exc()
            return JSONResponse(
                status_code=400,
                content={"message": f"Error parsing input files: {str(e)}"}
            )
            
        schedule_data = schedule_df.to_dict(orient='records')
        sepoint_data = sepoint_df.to_dict(orient='records')
        
        # Create Task
        task_id = str(uuid.uuid4())
        tasks_store[task_id] = {
            'status': 'PENDING',
            'created_at': datetime.now()
        }
        
        # Dispatch Background Task
        background_tasks.add_task(run_optimization_task, task_id, schedule_data, sepoint_data)
        
        return {
            "message": "Optimization started",
            "task_id": task_id,
            "status": "PENDING"
        }
        
    except Exception as e:
        traceback.print_exc()
        return JSONResponse(
            status_code=500,
            content={"message": f"Failed to start optimization: {str(e)}"}
        )

@router.get("/status/{task_id}")
async def get_task_status(task_id: str):
    if task_id not in tasks_store:
        raise HTTPException(status_code=404, detail="Task not found")
        
    task = tasks_store[task_id]
    response = {
        "task_id": task_id,
        "status": task['status'],
        "created_at": task['created_at']
    }
    
    if task['status'] == 'FAILED':
        response['error'] = task.get('error')
        
    if task['status'] == 'COMPLETED':
        result = task['result']
        response['summary'] = {
            "total_cost": result['total_cost'],
            "unassigned_tasks": len(result['unassigned_tasks']),
            "routes_count": len(result['routes'])
        }
        # Don't send full routes in status check to keep it light, unless requested?
        # Frontend expects resultData to have routes.
        # Let's send routes here for simplicity as the result size isn't massive (50 vehicles)
        response['routes'] = result['routes']
        
    return response

@router.get("/export/{task_id}")
async def export_results(task_id: str, format: str = "xlsx"):
    if task_id not in tasks_store:
        raise HTTPException(status_code=404, detail="Task not found")
        
    task = tasks_store[task_id]
    
    if task['status'] != 'COMPLETED':
        raise HTTPException(status_code=400, detail=f"Task is {task['status']}, cannot export")
        
    result = task['result']
    
    rows = []
    for route in result['routes']:
        q = route['route_id']
        
        # Basic Route Info
        rows.append({
            'RouteID': q,
            'VehicleID': route['vehicle_id'],
            'Type': 'RouteSummary',
            'Start': route['start_time'],
            'End': route['end_time'],
            'StartLoc': route['start_loc'],
            'EndLoc': route['end_loc'],
            'Duration': route['duration'],
            'TaskID': None,
            'TaskOrder': None
        })
        
        # Tasks
        for idx, task_item in enumerate(route.get('tasks', [])):
            rows.append({
                'RouteID': q,
                'VehicleID': route['vehicle_id'],
                'Type': 'Task',
                'Start': task_item['start'],
                'End': task_item['end'],
                'StartLoc': None,
                'EndLoc': task_item['loc'],
                'Duration': task_item['end'] - task_item['start'],
                'TaskID': task_item['task_id'],
                'TaskOrder': idx + 1
            })
            
    df = pd.DataFrame(rows)
    
    if format == "csv":
        filename = f"shift_sequence_result_{task_id}.csv"
        filepath = os.path.join(TEMP_DIR, filename)
        df.to_csv(filepath, index=False, encoding='utf-8-sig')
        return FileResponse(filepath, filename=filename, media_type='text/csv')
    else:
        filename = f"shift_sequence_result_{task_id}.xlsx"
        filepath = os.path.join(TEMP_DIR, filename)
        df.to_excel(filepath, index=False)
        return FileResponse(filepath, filename=filename, media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

