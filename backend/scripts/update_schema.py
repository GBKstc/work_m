import sys
import os
from sqlalchemy import text

# Add root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.app.db import engine, Base
# Import models to ensure they are registered
from backend.app.models.base_models import PunctualitySummary, StandbySummary

def update_schema():
    print("Updating schema...")
    with engine.connect() as conn:
        # Drop tables to force recreation
        print("Dropping PunctualitySummary...")
        conn.execute(text("DROP TABLE IF EXISTS punctuality_summary"))
        print("Dropping StandbySummary...")
        conn.execute(text("DROP TABLE IF EXISTS standby_summary"))
        print("Dropping DeadheadSummary...")
        conn.execute(text("DROP TABLE IF EXISTS deadhead_summary"))
        print("Dropping TravelSummary...")
        conn.execute(text("DROP TABLE IF EXISTS travel_summary"))
        print("Dropping DriverTimeSummary...")
        conn.execute(text("DROP TABLE IF EXISTS driver_time_summary"))
        print("Dropping OptimizationResult...")
        conn.execute(text("DROP TABLE IF EXISTS optimization_result"))
        conn.commit()
    
    print("Recreating tables...")
    Base.metadata.create_all(bind=engine)
    print("Done.")

if __name__ == "__main__":
    update_schema()
