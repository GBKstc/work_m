"""
Deactivate routes in the database that are not present in the authoritative ledger.
User Requirement: "删除下拉列表中，不在车辆台账中的线路" -> set is_active = False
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

def prune_routes():
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ledger_path = os.path.join(base_dir, 'data', '分公司车辆台账', '集团车辆台账20251210.xlsx')
    
    print(f"Reading ledger: {ledger_path}")
    if not os.path.exists(ledger_path):
        print("❌ Ledger file not found.")
        return

    df = pd.read_excel(ledger_path)
    df.columns = [str(c).strip() for c in df.columns]
    
    col_route = '所属线路'
    if col_route not in df.columns:
        print(f"❌ Key column '{col_route}' not found.")
        return

    # Build Authoritative Set of Normalized Keys
    valid_keys = set()
    raw_names = set()
    
    for _, row in df.iterrows():
        r_name = row[col_route]
        if pd.isna(r_name): continue
        r_name = str(r_name).strip()
        
        valid_keys.add(normalize_key(r_name))
        raw_names.add(r_name)
             
    print(f"Loaded {len(valid_keys)} unique routes from ledger.")
    
    db = SessionLocal()
    try:
        # Get all ACTIVE routes
        routes = db.query(Route).filter(Route.is_active == True).all()
        print(f"Checking {len(routes)} active routes in DB.")
        
        deactivated_count = 0
        kept_count = 0
        
        for r in routes:
            curr_no = str(r.route_no).strip()
            norm = normalize_key(curr_no)
            
            if norm in valid_keys:
                kept_count += 1
            else:
                # Double check exact match just in case normalization is weird
                if curr_no in raw_names:
                    kept_count += 1
                else:
                    print(f"Deactivating route: {curr_no} ({r.route_name}) - Not in ledger")
                    r.is_active = False
                    deactivated_count += 1
                
        db.commit()
        print(f"✅ Deactivated {deactivated_count} routes.")
        print(f"✅ Kept {kept_count} routes.")
        
    except Exception as e:
        print(f"❌ Error: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    prune_routes()
