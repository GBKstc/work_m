import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.app.db import engine, Base
from backend.app.models.plan_models import Plan, ScheduleTask
from backend.app.models.dataset_models import DataSet

def init_plans_db():
    print("Dropping old tables...")
    Plan.__table__.drop(engine, checkfirst=True)
    ScheduleTask.__table__.drop(engine, checkfirst=True)
    
    print("Creating tables for Plan and ScheduleTask...")
    Base.metadata.create_all(bind=engine)
    print("Tables created.")

if __name__ == "__main__":
    init_plans_db()
