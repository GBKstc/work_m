
import sys
import os
from sqlalchemy import text

# Add root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.app.db import engine, Base
# Import models to ensure they are registered
from backend.app.models.base_models import SupplyDemandAnalysis

def init_table():
    print("Initializing SupplyDemandAnalysis table...")
    Base.metadata.create_all(bind=engine)
    print("Done.")

if __name__ == "__main__":
    init_table()
