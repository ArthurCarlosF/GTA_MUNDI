"""Every large project download/build must preserve the user's 50 GiB reserve."""
import shutil
from pathlib import Path
MIN_FREE = 50 * 1024**3
ROOT = Path(__file__).resolve().parents[1]
def check(required_bytes=0, path=ROOT):
    free=shutil.disk_usage(path).free
    if free-required_bytes <= MIN_FREE:
        raise RuntimeError(f'Storage reserve: {free/1024**3:.2f} GiB free; need {required_bytes/1024**3:.2f} GiB plus 50 GiB reserve. No files deleted.')
    return free
if __name__=='__main__':
    print(f'{check()/1024**3:.2f} GiB free; 50 GiB protected')
