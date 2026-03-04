import sys
import os
from sqlalchemy import text

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from backend.app.db import SessionLocal, engine
from backend.app.models.base_models import Route, OptimizationResult

def check_db():
    db = SessionLocal()
    print("Checking DB...")
    
    # Check Tables
    try:
        with engine.connect() as conn:
            result = conn.execute(text("SELECT name FROM sqlite_master WHERE type='table';"))
            tables = [row[0] for row in result]
            print(f"Tables found: {tables}")
            
            if 'routes' not in tables:
                print("❌ Table 'routes' MISSING!")
            if 'optimization_result' not in tables:
                print("❌ Table 'optimization_result' MISSING!")
                
    except Exception as e:
        print(f"Error checking tables: {e}")

    # Check Route Query
    try:
        print("Querying Routes...")
        routes = db.query(Route.route_no).distinct().order_by(Route.route_no).all()
        print(f"Route count: {len(routes)}")
        print(f"Sample: {[r[0] for r in routes[:5]]}")
    except Exception as e:
        print(f"❌ Route Query Failed: {e}")

    # Check OptimizationResult Query
    try:
        print("Querying OptimizationResult...")
        res = db.query(OptimizationResult).all()
        print(f"OptimizationResult count: {len(res)}")
    except Exception as e:
        print(f"❌ OptimizationResult Query Failed: {e}")
        
    db.close()

if __name__ == "__main__":
    check_db()
