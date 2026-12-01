import os
import sys
os.chdir(r'F:\TMS'B\frontend')
if os.path.exists('.next'):
    import shutil
    shutil.rmtree('.next')
    print('Cleared .next')
else:
    print('no .next dir')