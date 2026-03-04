
"""
Import Operation Detail to Plans
--------------------------------
Scans `data/单车运营明细` folder.
Extracts: Trip No (趟次), Plan Time (计划时间), Start Time (开始时间), End Time (结束时间), Driver (司机), Vehicle (自编号).
Groups by Date.
Creates Plans: "Operation {Date}" (e.g., Operation 2024-12-08).
Creates ScheduleTasks for each plan.
"""
import sys
import os
import pandas as pd
import glob
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
import uuid

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.app.db import SessionLocal
from backend.app.models.plan_models import Plan, ScheduleTask, PlanType, PlanStatus, TaskType
from backend.app.models.dataset_models import DataSet # Import to ensure it's registered

DATA_DIR = r"c:\Users\admin\Desktop\scheduling\data\单车运营明细"

def find_header_row(file_path):
    """Dynamically find header row by looking for key columns"""
    try:
        # Read first 10 rows without header
        df = pd.read_excel(file_path, header=None, nrows=10)
        for i, row in df.iterrows():
            row_values = [str(v).strip() for v in row.values]
            if "线路" in row_values and ("车号" in row_values or "自编号" in row_values):
                return i
    except:
        pass
    return 1 # Default

def parse_excel_file(file_path):
    print(f"Processing {os.path.basename(file_path)}...")
    try:
        header_row = find_header_row(file_path)
        df = pd.read_excel(file_path, header=header_row)
        
        # Normalize columns
        df.columns = [str(c).strip() for c in df.columns]
        
        # Check columns
        required = ['线路', '趟次', '开始时间', '结束时间', '司机']
        missing = [c for c in required if c not in df.columns]
        
        if missing:
            print(f"  Skipping {os.path.basename(file_path)}: Missing columns {missing}. Found: {list(df.columns)}")
            return []

        # '自编号' often used as vehicle ID, fallback to '车号'
        if '自编号' in df.columns:
            df['vehicle_id'] = df['自编号']
        elif '车号' in df.columns:
            df['vehicle_id'] = df['车号']
        else:
            print(f"  Skipping {os.path.basename(file_path)}: Missing vehicle column. Found: {list(df.columns)}")
            return []

        # Convert times
        df['开始时间'] = pd.to_datetime(df['开始时间'], errors='coerce')
        df['结束时间'] = pd.to_datetime(df['结束时间'], errors='coerce')
        # Filter valid times
        original_count = len(df)
        df = df.dropna(subset=['开始时间', '结束时间'])
        
        tasks = []
        for _, row in df.iterrows():
            if pd.isna(row['开始时间']) or pd.isna(row['结束时间']):
                continue
                
            task = {
                "line_no": str(row['线路']),
                "trip_no": row['趟次'],
                "start_time": row['开始时间'],
                "end_time": row['结束时间'],
                "driver_id": str(row['司机']) if not pd.isna(row['司机']) else "Unknown",
                "vehicle_id": str(row['vehicle_id']) if not pd.isna(row['vehicle_id']) else "Unknown"
            }
            tasks.append(task)
            
        print(f"  Found {len(tasks)} tasks (from {original_count} rows).")
        return tasks
        
    except Exception as e:
        print(f"  Error reading {os.path.basename(file_path)}: {e}")
        return []

def import_operation_data():
    db = SessionLocal()
    files = glob.glob(os.path.join(DATA_DIR, "*.xlsx"))
    all_tasks = []
    
    # 1. Collect all tasks
    for f in files:
        all_tasks.extend(parse_excel_file(f))
        
    if not all_tasks:
        print("No tasks found.")
        return

    # 2. Group by Date
    tasks_by_date = {}
    for t in all_tasks:
        d_str = t['start_time'].date().isoformat()
        if d_str not in tasks_by_date:
            tasks_by_date[d_str] = []
        tasks_by_date[d_str].append(t)
            
    print(f"Collected {len(all_tasks)} total tasks across {len(tasks_by_date)} dates.")
    
    # 3. Create Plans
    for date_str, tasks in tasks_by_date.items():
        with SessionLocal() as db:
            print(f"Creating plan for {date_str} with {len(tasks)} tasks...")
            plan_name = f"Operation {date_str} (Imported)"
            
            try:
                # Check existing
                plan = db.query(Plan).filter(Plan.name == plan_name).first()
                if not plan:
                    plan = Plan(
                        name=plan_name,
                        type="OPERATION", # Custom type
                        status=PlanStatus.PUBLISHED,
                        data_set_id="operation_detail_files"
                    )
                    db.add(plan)
                    db.commit()
                    db.refresh(plan)
                    print(f"Created Plan: {plan_name}")
                else:
                    print(f"Updating Plan: {plan_name}")
                    # Clear existing tasks? Or append? Clearing is safer for re-import
                    db.query(ScheduleTask).filter(ScheduleTask.plan_id == plan.id).delete()
                    
                # Insert Tasks
                db_tasks = []
                for t in tasks:
                    db_tasks.append(ScheduleTask(
                        plan_id=plan.id,
                        line_no=t['line_no'],
                        vehicle_id=t['vehicle_id'],
                        driver_id=t['driver_id'],
                        task_type="RUN", # Operation tasks are usually RUN
                        start_time=t['start_time'],
                        end_time=t['end_time'],
                        start_station="Start", # Placeholder
                        end_station="End" # Placeholder
                    ))
                
                db.bulk_save_objects(db_tasks)
                db.commit()
                print(f"  SUCCESSFULLY SAVED {len(db_tasks)} tasks for {date_str}")
                
            except Exception as e:
                db.rollback()
                print(f"Error processing {date_str}: {e}")
                import traceback
                traceback.print_exc()
            
    db.close()
if __name__ == "__main__":
    print(f"CWD: {os.getcwd()}")
    from backend.config.settings import settings
    print(f"DB URL: {settings.DATABASE_URL}")
    import_operation_data()
