import os
import subprocess
import sys

root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(root_dir)

data_dir = os.path.join(root_dir, "data", "单车运营明细")
scripts = [
    "backend/scripts/import_punctuality.py",
    "backend/scripts/import_standby.py",
    "backend/scripts/import_deadhead.py",
    "backend/scripts/import_travel.py",
    "backend/scripts/import_driver_time.py",
    "backend/scripts/calculate_optimization.py"
]

if not os.path.exists(data_dir):
    print("Data dir not found")
    sys.exit(1)

files = [f for f in os.listdir(data_dir) if f.endswith(".xlsx")][:20]

print(f"Importing data for {len(files)} files into 3 tables...")

for f in files:
    path = os.path.join(data_dir, f)
    print(f"Processing {f}...")
    for script in scripts:
        subprocess.run(["python", script, path], check=False)

print("Done.")
