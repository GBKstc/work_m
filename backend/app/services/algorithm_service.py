import yaml
import os
import subprocess
import uuid
import json
import psutil
import time
from typing import Dict, Any, Optional
from datetime import datetime
from backend.config.settings import settings

class AlgorithmService:
    def __init__(self):
        self.config_path = os.path.join(settings.DATA_DIR, "../backend/config/algorithms.yaml")
        self.algorithms = self._load_algorithms()
        self.active_tasks: Dict[str, Dict] = {} # In-memory task store for MVP

    def _load_algorithms(self) -> Dict[str, Dict]:
        if not os.path.exists(self.config_path):
            return {}
        with open(self.config_path, 'r', encoding='utf-8') as f:
            data = yaml.safe_load(f)
            return {algo['id']: algo for algo in data.get('algorithms', [])}

    def list_algorithms(self):
        return list(self.algorithms.values())

    def run_algorithm(self, algo_id: str, params: Dict[str, Any], data_set_id: Optional[str] = None) -> str:
        if algo_id not in self.algorithms:
            raise ValueError(f"Algorithm {algo_id} not found")

        algo_conf = self.algorithms[algo_id]
        task_id = str(uuid.uuid4())
        
        # Resolve paths
        script_path = os.path.join(settings.SOLVER_DIR, "../", algo_conf['script_path'])
        script_path = os.path.normpath(script_path)
        
        # Ensure output directory exists for this task (Artifact Isolation)
        task_output_dir = os.path.join(settings.OUTPUT_DIR, task_id)
        os.makedirs(task_output_dir, exist_ok=True)
        
        output_file = os.path.join(task_output_dir, algo_conf.get('default_output', 'result.csv'))
        
        # Resolve Input File
        # Default: data/sc.CSV
        input_file = os.path.join(settings.DATA_DIR, "sc.CSV")
        
        # If data_set_id provided, resolve path from DB
        if data_set_id:
            from backend.app.db import SessionLocal
            from backend.app.models.dataset_models import DataSet
            db = SessionLocal()
            try:
                dataset = db.query(DataSet).filter(DataSet.id == data_set_id).first()
                if dataset:
                    input_file = os.path.join(settings.DATA_DIR, dataset.file_path)
                else:
                    print(f"Warning: DataSet {data_set_id} not found, using default input.")
            finally:
                db.close()
        elif params.get('input_file'):
            input_file = params.get('input_file')
        
        # --- Command Formatting ---
        # Robust construction
        final_cmd_args = [
            "python", script_path,
            "--input_file", input_file,
            "--output_file", output_file,
            "--iterations", str(params.get('iterations', 1000))
        ]

        # Start Subprocess
        log_file = open(os.path.join(task_output_dir, "run.log"), "w")
        process = subprocess.Popen(
            final_cmd_args,
            stdout=log_file,
            stderr=subprocess.STDOUT,
            cwd=os.getcwd() # Run from project root
        )

        self.active_tasks[task_id] = {
            "id": task_id,
            "algo_id": algo_id,
            "status": "RUNNING",
            "pid": process.pid,
            "start_time": datetime.now(),
            "output_dir": task_output_dir,
            "log_file": log_file.name,
            "data_set_id": data_set_id  # Keep track of used dataset
        }
        
        return task_id

    def get_task_status(self, task_id: str) -> Dict:
        task = self.active_tasks.get(task_id)
        if not task:
            return {"status": "NOT_FOUND"}
            
        # Check if process is still running
        if task['status'] == "RUNNING":
            if not psutil.pid_exists(task['pid']):
                task['status'] = "FAILED" # Should be DONE or FAILED, need to check exit code
                # For MVP, assume if PID gone without we marking it, it might be done logic missing
                # But we can't easily check exit code if we didn't keep Popen obj (we didn't store it)
                # Improvement: Store Popen object or poll usage.
                pass
            else:
                proc = psutil.Process(task['pid'])
                if proc.status() == psutil.STATUS_ZOMBIE:
                     task['status'] = "COMPLETED" # Simplification
        
        # Read latest log line for progress
        progress = 0
        message = ""
        try:
            with open(task['log_file'], 'r') as f:
                lines = f.readlines()
                for line in reversed(lines):
                    try:
                        log = json.loads(line)
                        if log.get('type') == 'progress': # Assuming wrapper outputs this
                             pass # Extract val
                        if log.get('type') == 'success':
                            task['status'] = "COMPLETED"
                    except:
                        continue
        except:
             pass
             
        return task

algorithm_service = AlgorithmService()
