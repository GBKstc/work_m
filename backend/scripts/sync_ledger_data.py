"""
Sync Routes, Companies, and Fleets from authoritative Ledger.
Files: data/分公司车辆台账/集团车辆台账20251210.xlsx
Columns: '所属公司' -> Company, '所属部门' -> Fleet, '所属线路' -> Route
"""
import os
import sys
import pandas as pd
from sqlalchemy.orm import Session

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.app.db import SessionLocal
from backend.app.models.base_models import Route

def normalize_key(name):
    """Normalize for matching (remove '路', strip)"""
    if pd.isna(name):
        return ""
    s = str(name).strip()
    if s.endswith('路'):
        return s[:-1]
    return s

def sync_ledger_data():
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ledger_path = os.path.join(base_dir, 'data', '分公司车辆台账', '集团车辆台账20251210.xlsx')
    
    print(f"Reading ledger: {ledger_path}")
    df = pd.read_excel(ledger_path)
    df.columns = [str(c).strip() for c in df.columns]
    
    col_route = '所属线路'
    col_company = '所属公司'
    col_fleet = '所属部门'
    
    if col_route not in df.columns:
        print(f"❌ Critical: Column '{col_route}' not found. Cols: {df.columns.tolist()}")
        return

    # Build Authoritative Map
    # Strategy: 
    # 1. We want to update DB Route Name to match Ledger Route Name.
    # 2. We want to update DB Company/Fleet to match Ledger.
    
    # Map: NormalizedKey -> {name: RealName, company: ..., fleet: ...}
    route_map = {}
    
    for _, row in df.iterrows():
        r_name = row[col_route]
        if pd.isna(r_name): continue
        r_name = str(r_name).strip()
        
        comp = str(row[col_company]).strip() if pd.notna(row.get(col_company)) else None
        fleet = str(row[col_fleet]).strip() if pd.notna(row.get(col_fleet)) else None
        
        norm = normalize_key(r_name)
        
        # Store. If duplicates/multiple vehicles, we just overwrite (assuming consistent for same route)
        if norm not in route_map:
             route_map[norm] = {'name': r_name, 'company': comp, 'fleet': fleet}
             
    print(f"Loaded {len(route_map)} routes from ledger.")
    
    db = SessionLocal()
    try:
        routes = db.query(Route).all()
        updated_count = 0
        
        for r in routes:
            curr_no = str(r.route_no).strip()
            norm = normalize_key(curr_no)
            
            if norm in route_map:
                info = route_map[norm]
                
                # Update logic
                target_name = info['name']
                target_comp = info['company']
                target_fleet = info['fleet']
                
                # Check if update needed
                changed = False
                
                # Update Route Name/No to match Ledger
                if r.route_no != target_name:
                    r.route_no = target_name
                    # r.route_name = target_name # Also update name? Yes.
                    changed = True
                    
                if r.route_name != target_name:
                    r.route_name = target_name
                    changed = True
                    
                if target_comp and r.company != target_comp:
                    r.company = target_comp
                    changed = True
                    
                if target_fleet and r.fleet != target_fleet:
                    r.fleet = target_fleet
                    changed = True
                
                if changed:
                    updated_count += 1
            else:
                # No match in ledger
                pass
                
        db.commit()
        print(f"✅ Synced {updated_count} routes with ledger.")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()

if __name__ == "__main__":
    sync_ledger_data()
