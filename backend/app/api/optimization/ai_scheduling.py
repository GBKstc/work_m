from fastapi import APIRouter, UploadFile, File, Form, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse, FileResponse
import shutil
import os
import uuid
from typing import Optional, Dict
from backend.config.settings import settings
from backend.app.services.ai_scheduling_service import AISchedulingService
import logging

router = APIRouter()
logger = logging.getLogger(__name__)

# Simple in-memory task store (Use Redis/DB in prod)
TASKS: Dict[str, Dict] = {}

def run_ai_optimization_task(task_id: str, schedule_path: str, timetable_path: str, line_info_path: str, initial_positions: str, api_key: str):
    TASKS[task_id]['status'] = 'running'
    TASKS[task_id]['progress'] = 0
    TASKS[task_id]['logs'] = []
    
    try:
        service = AISchedulingService(api_key=api_key)
        
        # The service returns a generator. We iterate it.
        gen = service.run_optimization(schedule_path, timetable_path, line_info_path, initial_positions)
        
        for update in gen:
            TASKS[task_id]['last_update'] = update
            if 'progress' in update:
                TASKS[task_id]['progress'] = update['progress']
            if 'message' in update:
                TASKS[task_id]['logs'].append(update['message'])
            if 'last_decision' in update:
                TASKS[task_id]['logs'].append(f"Decision: {update['last_decision']}")
            
            if update['status'] == 'completed':
                TASKS[task_id]['status'] = 'completed'
                TASKS[task_id]['result'] = update
            elif update['status'] == 'failed':
                TASKS[task_id]['status'] = 'failed'
                TASKS[task_id]['error'] = update['message']
                
    except Exception as e:
        TASKS[task_id]['status'] = 'failed'
        TASKS[task_id]['error'] = str(e)
        logger.error(f"Task {task_id} failed: {e}")

@router.post("/analyze")
async def start_ai_analysis(
    background_tasks: BackgroundTasks,
    schedule_file: Optional[UploadFile] = File(None),
    timetable_file: Optional[UploadFile] = File(None),
    line_info_file: Optional[UploadFile] = File(None),
    schedule_path: Optional[str] = Form(None),
    timetable_path: Optional[str] = Form(None),
    line_info_path: Optional[str] = Form(None),
    initial_positions: str = Form(...),
    api_key: str = Form(...)
):
    task_id = str(uuid.uuid4())
    
    # Helper to save upload or use path
    def get_file_path(file: Optional[UploadFile], path: Optional[str], sub_dir: str) -> str:
        if file:
            save_dir = os.path.join(settings.UPLOAD_DIR, sub_dir)
            os.makedirs(save_dir, exist_ok=True)
            file_path = os.path.join(save_dir, f"{uuid.uuid4()}_{file.filename}")
            with open(file_path, "wb") as buffer:
                shutil.copyfileobj(file.file, buffer)
            return file_path
        elif path:
             # Validate path exists in data dir to prevent abuse
             # Assuming internal paths are trusted for now or verified elsewhere
             full_path = os.path.join(settings.DATA_DIR, path) if not os.path.isabs(path) else path
             if not os.path.exists(full_path):
                 raise HTTPException(status_code=400, detail=f"File not found: {path}")
             return full_path
        else:
            raise HTTPException(status_code=400, detail=f"Missing file or path for {sub_dir}")

    try:
        s_path = get_file_path(schedule_file, schedule_path, "schedules")
        t_path = get_file_path(timetable_file, timetable_path, "timetables")
        l_path = get_file_path(line_info_file, line_info_path, "lines")
        
        TASKS[task_id] = {
            "status": "pending",
            "created_at": str(os.path.getctime(s_path)) # Just a dummy timestamp
        }
        
        background_tasks.add_task(
            run_ai_optimization_task, 
            task_id, 
            s_path, 
            t_path, 
            l_path, 
            initial_positions, 
            api_key
        )
        
        return {"task_id": task_id, "status": "started"}
        
    except HTTPException as he:
        raise he
    except Exception as e:
        logger.error(e)
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/status/{task_id}")
async def get_task_status(task_id: str):
    if task_id not in TASKS:
        raise HTTPException(status_code=404, detail="Task not found")
    return TASKS[task_id]

@router.get("/download/{task_id}")
async def download_result(task_id: str):
    if task_id not in TASKS:
        raise HTTPException(status_code=404, detail="Task not found")
    
    task = TASKS[task_id]
    if task['status'] != 'completed' or 'result' not in task:
        raise HTTPException(status_code=400, detail="Task not completed or no result")
    
    result_file = task['result'].get('result_file')
    if not result_file or not os.path.exists(result_file):
        raise HTTPException(status_code=404, detail="Result file not found")
        
    return FileResponse(result_file, filename=f"optimization_result_{task_id}.csv")
