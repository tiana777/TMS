import os
import sys
from pathlib import Path
ROOT_DIR = Path(__file__).resolve().parent
os.chdir(ROOT_DIR / 'frontend')
if os.path.exists('.next'):
    import shutil
    shutil.rmtree('.next')
    print('Cleared .next')
else:
    print('no .next dir')