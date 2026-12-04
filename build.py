import os
import sys
from pathlib import Path
ROOT_DIR = Path(__file__).resolve().parent
os.chdir(ROOT_DIR)
print("Current dir:", os.getcwd())
print("Clearing .next...")
if os.path.exists("frontend/.next"):
    import shutil
    shutil.rmtree("frontend/.next")
    print(".next cleared")
else:
    print(".next does not exist")
print("Building frontend...")
os.chdir("frontend")
import subprocess
result = subprocess.run(["npm", "run", "build"], capture_output=True, text=True, timeout=300)
print("Build result:", result.returncode)
if result.returncode == 0:
    print("Build successful!")
else:
    print("Build failed")
    print(result.stdout[-1000:])
    print(result.stderr[-1000:])