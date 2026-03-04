
from fastapi import APIRouter, HTTPException, Response, Body
from pydantic import BaseModel
from typing import Dict, Any, Optional
from backend.app.services.optimization.new_route import new_route_optimizer
import pandas as pd
import os
import io

router = APIRouter()

class NewTimetableRequest(BaseModel):
    single_trip_duration: int
    vehicle_count: int
    start_time: str
    end_time: str

@router.post("/run")
async def generate_new_timetable(request: NewTimetableRequest):
    """
    Generate a new timetable based on parameters.
    """
    try:
        result = new_route_optimizer.run_optimization(
            single_trip_duration=request.single_trip_duration,
            vehicle_count=request.vehicle_count,
            start_time=request.start_time,
            end_time=request.end_time
        )
        
        # Save output
        output_dir = os.path.join("backend", "static", "outputs")
        os.makedirs(output_dir, exist_ok=True)
        filename = f"new_timetable_{pd.Timestamp.now().strftime('%Y%m%d%H%M%S')}.xlsx"
        output_path = os.path.join(output_dir, filename)
        
        with open(output_path, "wb") as f:
            f.write(result["excel_file"].read())
            
        return {
            "stats": result["stats"],
            "timetables": result["timetables"],
            "download_url": f"/api/v1/optimization/new-timetable/download/{filename}",
            "message": "Optimization completed successfully"
        }

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Generation failed: {str(e)}")

@router.get("/download/{filename}")
async def download_result(filename: str):
    """Download the generated timetable"""
    file_path = os.path.join("backend", "static", "outputs", filename)
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="File not found")
        
    return Response(
        content=open(file_path, "rb").read(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )
