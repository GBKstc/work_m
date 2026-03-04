import os
import subprocess
import sys

# Ensure we are in root
root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(root_dir)

data_dir = os.path.join(root_dir, "data", "单车运营明细")
script = os.path.join(root_dir, "backend", "scripts", "import_standby.py")

if not os.path.exists(data_dir):
    print(f"Data dir not found: {data_dir}")
    sys.exit(1)

files = [f for f in os.listdir(data_dir) if f.endswith(".xlsx")]
print(f"Found {len(files)} files. Importing first 20...")

for f in files[:20]:
    path = os.path.join(data_dir, f)
    print(f"Importing {f}...")
    subprocess.run(["python", script, path])
