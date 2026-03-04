"""
Update routes table using data from '集团车辆台账20251210.xlsx'.
This file is the source of truth for Company and Fleet information.
"""
import os
import sys
import pandas as pd
from sqlalchemy.orm import Session

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.app.db import SessionLocal
from backend.app.models.base_models import Route

def normalize_route_name(name):
    """Normalize route name for matching (e.g. '1路' -> '1')"""
    if pd.isna(name):
        return ""
    name = str(name).strip()
    if name.endswith('路'):
        return name[:-1]
    return name

def update_routes_from_ledger():
    # File configuration
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ledger_path = os.path.join(base_dir, 'data', '分公司车辆台账', '集团车辆台账20251210.xlsx')
    
    if not os.path.exists(ledger_path):
        print(f"❌ Ledger file not found: {ledger_path}")
        return

    print(f"Reading ledger from: {ledger_path}")
    try:
        df = pd.read_excel(ledger_path)
        
        # Identify columns (based on previous inspection)
        # Columns seen: '分公司', '路队', '线路', ...
        company_col = '分公司'
        fleet_col = '路队'
        route_col = '线路'
        
        if not all(col in df.columns for col in [company_col, fleet_col, route_col]):
             print(f"❌ Missing required columns. Found: {df.columns.tolist()}")
             return

        # Create a map: Normalized Route Name -> {Company, Fleet}
        # We need to handle duplicates (multiple vehicles per route). 
        # use the first non-empty occurrence or mode? 
        # Let's drop duplicates by route first.
        
        route_info_map = {}
        
        # Iterate and build map
        for _, row in df.iterrows():
            r_name = row[route_col]
            if pd.isna(r_name): continue
            
            r_name_str = str(r_name).strip()
             # Normalize for matching key
            norm_key = normalize_route_name(r_name_str) # e.g. "1"
            full_key = r_name_str # e.g. "1路"
            
            company = str(row[company_col]).strip() if pd.notna(row[company_col]) else None
            fleet = str(row[fleet_col]).strip() if pd.notna(row[fleet_col]) else None
            
            if not company or not fleet:
                continue

            # Prioritize: Store by normalized key
            if norm_key not in route_info_map:
                route_info_map[norm_key] = {'company': company, 'fleet': fleet, 'raw_route': full_key}
            
            # Also store by full raw key just in case
            if full_key not in route_info_map:
                 route_info_map[full_key] = {'company': company, 'fleet': fleet, 'raw_route': full_key}


        print(f"Loaded info for {len(route_info_map)} unique route keys.")
        
        # Update DB
        db = SessionLocal()
        routes = db.query(Route).all()
        
        updated_count = 0
        not_found_count = 0
        
        for r in routes:
            # Try exact match first (route_no usually doesn't have '路')
            key1 = r.route_no
            # Try route_name
            key2 = r.route_name
            # Try normalized version
            key3 = normalize_route_name(r.route_no)
            
            match_info = None
            
            if key1 in route_info_map:
                match_info = route_info_map[key1]
            elif key2 in route_info_map:
                match_info = route_info_map[key2]
            elif key3 in route_info_map:
                 match_info = route_info_map[key3]
            elif f"{key1}路" in route_info_map:
                 match_info = route_info_map[f"{key1}路"]
            
            if match_info:
                r.company = match_info['company']
                r.fleet = match_info['fleet']
                updated_count += 1
            else:
                # print(f"⚠️ Warning: No ledger info for route: {r.route_no} ({r.route_name})")
                not_found_count += 1
                
        db.commit()
        print(f"✅ Updated {updated_count} routes.")
        print(f"⚠️ Skipped {not_found_count} routes (not found in ledger).")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        if 'db' in locals():
            db.close()

if __name__ == "__main__":
    update_routes_from_ledger()
