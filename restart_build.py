import subprocess
import os
import sys

# Stop servers
try:
    subprocess.run(["taskkill", "/F", "/IM", "node.exe"], check=False, capture_output=True)
    subprocess.run(["taskkill", "/F", "/IM", "python.exe"], check=False, capture_output=True)
    print("Servers stopped")
except Exception as e:
    print(f"Error stopping servers: {e}")

# Clear .next directory
next_dir = os.path.join(os.getcwd(), "frontend", ".next")
if os.path.exists(next_dir):
    try:
        subprocess.run(["rm", "-rf", next_dir], check=True)
        print("Cleared .next directory")
    except Exception as e:
        print(f"Error clearing .next: {e}")
else:
    print(".next directory does not exist")

# Build frontend
print("Building frontend...")
os.chdir(os.path.join(os.getcwd(), "frontend"))
result = subprocess.run(["npm", "run", "build"], capture_output=True, text=True, timeout=300)
print(f"Build stdout: {result.stdout[-500:]}")
print(f"Build stderr: {result.stderr[-500:]}")
print(f"Build return code: {result.returncode}")