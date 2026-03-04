from backend.app.db import engine, Base
from backend.app.models.plan_models import Plan, ScheduleTask
from backend.app.models.dataset_models import DataSet
from backend.app.models.base_models import Route, Station, Vehicle, Departure, Driver, Depot

def init_db():
    print("Creating database tables...")
    Base.metadata.create_all(bind=engine)
    print("Tables created successfully.")

if __name__ == "__main__":
    init_db()
