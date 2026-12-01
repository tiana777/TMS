with open(r'F:\TMS'B\frontend\src\app\dispatch\page.tsx', 'r') as f:
    lines = f.readlines()[:30]
for i, line in enumerate(lines[:30], 1):
    print(f'{i}: {line.rstrip()}')
"