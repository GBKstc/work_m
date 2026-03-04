
from fastapi import APIRouter, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse, StreamingResponse
from backend.app.services.multi_route_optimization_service import MultiRouteOptimizationService
import os

router = APIRouter()
service = MultiRouteOptimizationService()

@router.post("/multi-route/validate")
async def validate_multi_route_inputs(
    schedule_file: UploadFile = File(...),
    deadhead_file: UploadFile = File(...)
):
    try:
        sc_content = await schedule_file.read()
        dh_content = await deadhead_file.read()
        
        result = service.validate_inputs(sc_content, dh_content)
        return JSONResponse(content=result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/multi-route/run")
async def run_multi_route_optimization(
    schedule_file: UploadFile = File(...),
    deadhead_file: UploadFile = File(...)
):
    try:
        sc_content = await schedule_file.read()
        dh_content = await deadhead_file.read()
        
        # Double check validation before running
        val_result = service.validate_inputs(sc_content, dh_content)
        if not val_result["is_valid"]:
            raise HTTPException(status_code=400, detail={"errors": val_result["errors"]})

        result = service.run_optimization(sc_content, dh_content)
        return JSONResponse(content=result)
    except HTTPException as he:
        raise he
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/multi-route/download/{result_id}")
async def download_multi_route_result(result_id: str):
    file_path = os.path.join(service.results_dir, f"{result_id}.xlsx")
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Result not found")
        
    def iterfile():
        with open(file_path, mode="rb") as file_like:
            yield from file_like

    return StreamingResponse(
        iterfile(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename=multi_route_schedule_{result_id}.xlsx"}
    )
