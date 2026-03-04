import os
import sys

# Add the project root to sys.path so that modules like 'backend' can be found
current_file_path = os.path.abspath(__file__)
project_root = os.path.dirname(os.path.dirname(os.path.dirname(current_file_path)))
sys.path.insert(0, project_root)
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
app = FastAPI(
    title="Bus Scheduling System Backend",
    description="API for Scheduling Optimization, Analysis, and Plan Management",
    version="1.0.0"
)

# CORS Configuration
origins = ["*"]  # In production, specify frontend URL
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from backend.app.api import files, general_optimization, plans, datasets, dashboard, routes, vehicles, analysis, drivers, depots, stations

app.include_router(files.router, prefix="/api/v1", tags=["files"])
app.include_router(general_optimization.router, prefix="/api/v1/optimization", tags=["optimization"])
app.include_router(plans.router, prefix="/api/v1/plans", tags=["plans"])
app.include_router(datasets.router, prefix="/api/v1", tags=["datasets"])
app.include_router(dashboard.router, prefix="/api/v1", tags=["dashboard"])
app.include_router(routes.router, prefix="/api/v1", tags=["routes"])
app.include_router(vehicles.router, prefix="/api/v1", tags=["vehicles"])
app.include_router(drivers.router, prefix="/api/v1", tags=["drivers"])
app.include_router(depots.router, prefix="/api/v1", tags=["depots"])
app.include_router(stations.router, prefix="/api/v1", tags=["stations"])
app.include_router(analysis.router, prefix="/api/v1", tags=["analysis"])

from backend.app.api.optimization import driver_vehicle
app.include_router(driver_vehicle.router, prefix="/api/v1/optimization", tags=["driver-vehicle-optimization"])

from backend.app.api.optimization import multi_route
app.include_router(multi_route.router, prefix="/api/v1/optimization", tags=["multi-route-optimization"])

from backend.app.api.optimization import shift_sequence
app.include_router(shift_sequence.router, prefix="/api/v1/optimization/shift-sequence", tags=["shift-sequence-optimization"])

from backend.app.api.optimization import new_timetable
app.include_router(new_timetable.router, prefix="/api/v1/optimization/new-timetable", tags=["new-timetable-optimization"])

from backend.app.api.optimization import ai_scheduling
app.include_router(ai_scheduling.router, prefix="/api/v1/optimization/ai-scheduling", tags=["ai-scheduling"])

@app.get("/system/health")
async def health_check():
    """
    Health Check Endpoint
    """
    return {
        "status": "online",
        "version": "1.0.0",
        "cwd": os.getcwd()
    }

if __name__ == "__main__":
    import uvicorn
    # Run with reloader for development
    uvicorn.run("backend.app.main:app", host="0.0.0.0", port=8000, reload=True)
