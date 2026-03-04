"""
修复 routes 表数据 - 重新导入正确的线路编号
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.app.db import SessionLocal
from backend.app.models.base_models import Route, Station

def fix_routes():
    db = SessionLocal()
    
    try:
        # 1. 清空旧数据
        print("Clearing old routes and stations...")
        db.query(Station).delete()
        db.query(Route).delete()
        db.commit()
        print("Cleared.")
        
        # 2. 重新导入
        print("Re-importing routes...")
        from backend.scripts.import_data import import_routes
        
        data_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data")
        routes_file = os.path.join(data_dir, "线路站点信息2026年1月12日.xlsx")
        
        if os.path.exists(routes_file):
            import_routes(routes_file)
            print("✅ Routes re-imported successfully")
        else:
            print(f"❌ File not found: {routes_file}")
            
    except Exception as e:
        print(f"Error: {e}")
        db.rollback()
        import traceback
        traceback.print_exc()
    finally:
        db.close()

if __name__ == "__main__":
    fix_routes()
