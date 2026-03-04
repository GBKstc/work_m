"""
Populate sample fleet and company data for routes to fix the "no data" filter issue.
"""
import os
import sys

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.app.db import SessionLocal
from backend.app.models.base_models import Route

def populate_sample_data():
    db = SessionLocal()
    try:
        routes = db.query(Route).all()
        print(f"Found {len(routes)} routes in database.")
        
        # Sample mapping logic:
        # 1-20路 -> 一车队
        # 21-50路 -> 二车队
        # 51-80路 -> 三车队
        # 81+ 路 -> 五车队
        # 大洼XX路 -> 大洼分公司/某车队
        
        updated_count = 0
        for r in routes:
            route_no = r.route_no
            company = "盘锦公交公司"
            fleet = "默认车队"
            
            # Simple heuristic
            try:
                # Remove non-numeric chars for range check
                num_part = "".join(filter(str.isdigit, route_no))
                if num_part:
                    num = int(num_part)
                    if num <= 20: 
                        fleet = "一车队"
                        company = "一分公司"
                    elif num <= 50: 
                        fleet = "二车队"
                        company = "二分公司"
                    elif num <= 80: 
                        fleet = "三车队"
                        company = "三分公司"
                    else: 
                        fleet = "五车队"
                        company = "五分公司"
                
                if "大洼" in (r.route_name or "") or route_no.startswith("DW"):
                    company = "大洼分公司"
                    fleet = "大洼车队"
                elif "辽" in (r.route_name or ""):
                    company = "辽东湾分公司"
                    fleet = "辽东湾车队"
                elif route_no.startswith("T"):
                    company = "一分公司"
                    fleet = "T线车队"
                
            except:
                pass
            
            # Update only if currently NULL (or force update for demo)
            r.company = company
            r.fleet = fleet
            updated_count += 1
            
        db.commit()
        print(f"✅ Successfully updated {updated_count} routes with sample fleet/company data.")
        
    except Exception as e:
        print(f"❌ Error updating routes: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    populate_sample_data()
