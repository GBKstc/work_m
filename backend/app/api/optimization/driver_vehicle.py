
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse, StreamingResponse
from backend.app.services.driver_vehicle_bind_service import DriverVehicleBindService
import uuid
import os
import shutil

router = APIRouter()
service = DriverVehicleBindService()

# Temporary storage for results (in memory for simplicity, or disk)
RESULTS_DIR = "data/optimization_results"
os.makedirs(RESULTS_DIR, exist_ok=True)

@router.post("/driver-vehicle/run")
async def run_driver_vehicle_optimization(
    file: UploadFile = File(...),
    num_drivers: int = Form(...)
):
    try:
        content = await file.read()
        result = service.optimize(content, num_drivers)
        
        # Generator Excel
        excel_io = service.generate_excel(
            result['entries'], 
            result['drivers'], 
            result['shifts']
        )
        
        # Generator CSV
        csv_str = service.generate_csv(
            result['entries'], 
            result['drivers'], 
            result['shifts']
        )
        
        # Save Excel to disk
        result_id = str(uuid.uuid4())
        excel_path = os.path.join(RESULTS_DIR, f"{result_id}.xlsx")
        with open(excel_path, "wb") as f:
            f.write(excel_io.getvalue())
            
        # Save CSV to disk
        csv_path = os.path.join(RESULTS_DIR, f"{result_id}.csv")
        with open(csv_path, "w", encoding='utf-8') as f:
            f.write(csv_str)
            
        # Build schedule list for Gantt chart
        # shift_data holds {shift_id, start_time, end_time} for each shift
        shift_info_map = {s['shift_id']: s for s in result['shift_data']}
        schedule = []
        for v, d, i in result['entries']:
            shift = shift_info_map.get(i, {})
            schedule.append({
                "driver": v,
                "day": d,
                "shift_id": i,
                "start_time": shift.get('start_time', ''),
                "end_time": shift.get('end_time', '')
            })

        return JSONResponse(content={
            "result_id": result_id,
            "stats": result['stats'],
            "schedule": schedule,
            "message": "Optimization successful"
        })
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/driver-vehicle/download/{result_id}")
async def download_driver_vehicle_result(result_id: str, format: str = 'xlsx'):
    if format == 'csv':
        file_path = os.path.join(RESULTS_DIR, f"{result_id}.csv")
        media_type = "text/csv"
        ext = "csv"
    else:
        file_path = os.path.join(RESULTS_DIR, f"{result_id}.xlsx")
        media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ext = "xlsx"
        
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Result not found")
        
    def iterfile():
        with open(file_path, mode="rb") as file_like:
            yield from file_like

    return StreamingResponse(
        iterfile(),
        media_type=media_type,
        headers={"Content-Disposition": f"attachment; filename=driver_vehicle_schedule_{result_id}.{ext}"}
    )
