import os
import subprocess

# Clear .next directory
next_dir = os.path.join(os.getcwd(), '.next')
if os.path.exists(next_dir):
    subprocess.run(['rm', '-rf', next_dir], check=True)
    print('Cleared .next directory')

# Run TypeScript check
result = subprocess.run(
    ['npx', 'tsc', '--noEmit'],
    capture_output=True,
    text=True,
    cwd=r'F:\TMS'B\frontend'
)
print('STDOUT:', result.stdout[-500:] if result.stdout else 'none')
print('STDERR:', result.stderr[-500:] if result.stderr else 'none')
print('Return code:', result.returncode)