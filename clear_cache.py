import os
import subprocess

from pathlib import Path
ROOT_DIR = Path(__file__).resolve().parent
frontend_dir = ROOT_DIR / 'frontend'

# Clear .next directory
next_dir = frontend_dir / '.next'
if next_dir.exists():
    import shutil
    shutil.rmtree(next_dir, ignore_errors=True)
    print('Cleared .next directory')

# Run TypeScript check
result = subprocess.run(
    ['npx', 'tsc', '--noEmit'],
    capture_output=True,
    text=True,
    cwd=str(frontend_dir)
)
print('STDOUT:', result.stdout[-500:] if result.stdout else 'none')
print('STDERR:', result.stderr[-500:] if result.stderr else 'none')
print('Return code:', result.returncode)