from sqlalchemy.orm import Session
from backend.app.models.plan_models import Plan, ScheduleTask, PlanType, PlanStatus
from backend.app.models.dataset_models import DataSet
from backend.app.db import SessionLocal
from backend.config.settings import settings
import uuid
import pandas as pd
import os
from datetime import datetime
from typing import Optional

class PlanService:
    def __init__(self):
        pass

    def create_plan_from_csv(
        self, 
        db: Session, 
        name: str, 
        csv_path: str, 
        algo_task_id: str = None,
        data_set_id: Optional[str] = None
    ) -> Plan:
        """
        Import ALNS result CSV into the database as a new Plan.
        
        Args:
            db: Database session
            name: Plan name
            csv_path: Path to algorithm result CSV
            algo_task_id: Optional algorithm task ID for traceability
            data_set_id: Optional DataSet ID to associate with this plan
        """
        if not os.path.exists(csv_path):
            raise FileNotFoundError(f"CSV file not found: {csv_path}")

        plan_id = str(uuid.uuid4())
        new_plan = Plan(
            id=plan_id,
            name=name,
            type=PlanType.ALGO_GENERATED,
            status=PlanStatus.EDITING,
            data_set_id=data_set_id,  # 关联数据集版本
            metadata_json=f'{{"source_task_id": "{algo_task_id}"}}' if algo_task_id else "{}"
        )
        db.add(new_plan)
        
        # Parse CSV
        # Expected columns from ALNS output: variable, q (vehicle?), i (task?), value, etc.
        # Based on refactored alns_main export_results:
        # Columns: variable, q, value, [i, i1, i2, s0, e0, depart, return]
        df = pd.read_csv(csv_path)
        
        # Strategy: reconstruct tasks from 's0', 'e0', 'x' variables
        # The CSV format is 'long' format (one row per variable).
        # We need to pivot or iterate to build objects.
        
        # 1. Group by vehicle (q)
        vehicles = df[df['variable'] == 'x']['q'].unique()
        
        tasks_to_add = []
        
        # Resolve input data file path from DataSet
        sc_path = None
        if data_set_id:
            dataset = db.query(DataSet).filter(DataSet.id == data_set_id).first()
            if dataset:
                sc_path = os.path.join(settings.DATA_DIR, dataset.file_path)
        
        # Fallback to legacy hardcoded path for backward compatibility
        if not sc_path or not os.path.exists(sc_path):
            legacy_path = os.path.join("data", "sc.CSV")
            if os.path.exists(legacy_path):
                sc_path = legacy_path
        
        if sc_path and os.path.exists(sc_path):
            try:
                # Load SC to a dict {id: {start, end, ...}}
                # SC.csv columns usually: ID, Run, Start, End, ...
                sc_df = pd.read_csv(sc_path)
                # Ensure columns. Let's assume standard names or index.
                # Inspecting alns_main might reveal column usage.
                # Assuming ID is first col or named 'ID'.
                # Let's try to find 'ID' or 'TaskID'
                id_col = 'TaskID' if 'TaskID' in sc_df.columns else sc_df.columns[0]
                # Build lookup
                task_lookup = sc_df.set_index(id_col).to_dict(orient='index')
                
                # Now Parse Assignment
                # Filter 'x' variables: variable='x', value=1 -> q (vehicle), i (task)
                assignments = df[(df['variable'] == 'x') & (df['value'] == 1)]
                
                for _, row in assignments.iterrows():
                    vehicle_id = str(row['q'])
                    task_id_val = row['i']
                    
                    # Resolve details
                    task_info = task_lookup.get(task_id_val) or task_lookup.get(int(task_id_val))
                    
                    if task_info:
                        # Parse times. SC.csv usually has times in minutes or HH:MM.
                        # ALNS uses minutes from 0.
                        # We need to standardize. For MVP, store text or try integer cast.
                        start_time_val = task_info.get('StartTime') or task_info.get('Start')
                        end_time_val = task_info.get('EndTime') or task_info.get('End')
                        
                        # Convert to DateTime if possible, or store relative minutes. A generic start date is needed.
                        # Let's use a dummy base date 2024-01-01 for now or 2026-01-01
                        base_date = datetime(2026, 1, 1)
                        # Helper to convert min to datetime
                        def min_to_dt(m):
                            if isinstance(m, str): return base_date # Fallback
                            return base_date + datetime.timedelta(minutes=int(m))

                        # If sc.csv has minutes (integer), great.
                        # ScheduleTask model expects DateTime.
                        
                        st = PlanService._parse_time(start_time_val)
                        et = PlanService._parse_time(end_time_val)
                        
                        new_task = ScheduleTask(
                            plan_id=plan_id,
                            line_no="1", # Placeholder, needs to be in input
                            vehicle_id=vehicle_id,
                            task_type="RUN",
                            start_time=st,
                            end_time=et,
                            start_station=str(task_info.get('StartStation', '')),
                            end_station=str(task_info.get('EndStation', ''))
                        )
                        tasks_to_add.append(new_task)
            except Exception as e:
                print(f"Warning: Failed to enrich task details: {e}")
        
        db.add_all(tasks_to_add)
        db.commit()
        db.refresh(new_plan)
        return new_plan

    @staticmethod
    def _parse_time(val):
        # Implementation of time parsing logic
        # For now return None or dummy
        return datetime.utcnow()

    def get_plan(self, db: Session, plan_id: str):
        return db.query(Plan).filter(Plan.id == plan_id).first()
        
    def list_plans(self, db: Session):
        return db.query(Plan).all()

plan_service = PlanService()
