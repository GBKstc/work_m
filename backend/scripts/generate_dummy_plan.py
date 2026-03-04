
import sys
import os
import random
from datetime import datetime, timedelta
import uuid

# Add project root to path
sys.path.append(os.getcwd())

from backend.app.db import SessionLocal
from backend.app.models import dataset_models # Ensure registered
from backend.app.models.plan_models import Plan, ScheduleTask, PlanType, PlanStatus, TaskType

def create_dummy_plan():
    db = SessionLocal()
    try:
        # 1. Create Plan
        plan_id = str(uuid.uuid4())
        plan = Plan(
            id=plan_id,
            name=f"Generated Plan {datetime.now().strftime('%m-%d %H:%M')}",
            type=PlanType.ALGO_GENERATED,
            status=PlanStatus.EDITING,
            created_at=datetime.now()
        )
        db.add(plan)
        print(f"Created Plan: {plan.name} ({plan.id})")

        # 2. Create Tasks
        # Vehicles: 101, 102, 103...
        # Routes: 101路, 102路
        
        base_time = datetime.now().replace(hour=6, minute=0, second=0, microsecond=0)
        
        vehicles = [f"Bus-{i}" for i in range(1, 6)]
        
        tasks = []
        for v_idx, vehicle_id in enumerate(vehicles):
            current_time = base_time + timedelta(minutes=random.randint(0, 30))
            
            # Create 3-5 trips per vehicle
            for i in range(random.randint(3, 5)):
                # Run task
                duration = random.randint(40, 60)
                end_time = current_time + timedelta(minutes=duration)
                
                task = ScheduleTask(
                    plan_id=plan_id,
                    line_no="101路" if v_idx % 2 == 0 else "102路",
                    vehicle_id=vehicle_id,
                    driver_id=f"Driver-{v_idx+1}",
                    task_type=TaskType.RUN,
                    start_time=current_time,
                    end_time=end_time,
                    start_station="Station A",
                    end_station="Station B"
                )
                tasks.append(task)
                
                # Rest task
                current_time = end_time + timedelta(minutes=random.randint(5, 15))
                
                # Check if next trip
                
        db.add_all(tasks)
        db.commit()
        print(f"Created {len(tasks)} tasks.")
        
    except Exception as e:
        print(f"Error: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    create_dummy_plan()
