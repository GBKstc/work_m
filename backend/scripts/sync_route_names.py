"""
Update route names in the database to match the authoritative ledger file.
User Requirement: "下拉列表中的线路名仍然与车辆台账中对不上" -> We must sync DB route names to Ledger.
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

def sync_route_names():
    # File configuration
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ledger_path = os.path.join(base_dir, 'data', '分公司车辆台账', '集团车辆台账20251210.xlsx')
    
    if not os.path.exists(ledger_path):
        print(f"❌ Ledger file not found: {ledger_path}")
        return

    print(f"Reading ledger from: {ledger_path}")
    try:
        df = pd.read_excel(ledger_path)
        # Clean column names
        df.columns = [str(c).strip() for c in df.columns]
        
        with open('debug_cols.txt', 'w', encoding='utf-8') as f:
            f.write(f"Columns found: {df.columns.tolist()}\n")
        
        target_col = '线路'
        if target_col not in df.columns:
            print(f"❌ Column '{target_col}' not found. Available: {df.columns.tolist()}")
            return

        # Get unique authoritative route names
        ledger_names = df[target_col].dropna().unique().tolist()
        ledger_names = [str(n).strip() for n in ledger_names if str(n).strip()]
        
        # Build map: Normalized -> Authoritative Name
        # e.g. "1" -> "1路", "10A" -> "10A"
        norm_map = {normalize_key(n): n for n in ledger_names}
        
        with open('debug_sync.txt', 'w', encoding='utf-8') as f:
            f.write(f"Found {len(ledger_names)} unique authoritative routes in ledger.\n")
            f.write(f"Sample Ledger keys (norm -> raw): {list(norm_map.items())[:5]}\n")
            
            db = SessionLocal()
            try:
                routes = db.query(Route).all()
                f.write(f"Checking {len(routes)} routes from DB.\n")
                
                updated_count = 0
                debug_check = 0
                
                for r in routes:
                    current_no = str(r.route_no).strip()
                    # 1. Try exact match
                    if current_no in ledger_names:
                        if debug_check < 20: f.write(f"SKIP (Exact match): {current_no}\n")
                        debug_check += 1
                        continue 
                        
                    # 2. Try normalized match
                    key = normalize_key(current_no)
                    if key in norm_map:
                        new_name = norm_map[key]
                        f.write(f"Update: {current_no} -> {new_name}\n")
                        r.route_no = new_name
                        r.route_name = new_name
                        updated_count += 1
                    else:
                        if debug_check < 20:
                             f.write(f"NO MATCH: DB='{current_no}' (key='{key}') not in Ledger keys\n")
                        debug_check += 1
                
                db.commit()
                f.write(f"✅ Successfully updated {updated_count} route names to match ledger.\n")
            finally:
                db.close()
                
        db.commit()
        print(f"✅ Successfully updated {updated_count} route names to match ledger.")
        
    except Exception as e:
        print(f"❌ Error: {e}")
    finally:
        if 'db' in locals():
            db.close()

if __name__ == "__main__":
    sync_route_names()
