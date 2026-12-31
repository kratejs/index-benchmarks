"""Use a dedicated hosted Windows desktop with a fixed visible marker."""
from pathlib import Path
import os
import subprocess
import sys
import time
from PIL import ImageGrab
import psutil

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from common import collect
base=Path.cwd()
react=Path('react-path.txt').read_text().strip()
apps={
    'react-native-windows': ([react], '0.85.4'),
    'electron': ([str(base/'electron/node_modules/electron/dist/electron.exe'),str(base/'electron/electron.cjs')], '45.8.3')
}


def visible():
    screen=ImageGrab.grab().convert('RGB')
    return sum(n for n,(r,g,b) in screen.getcolors(screen.width*screen.height)
               if abs(r-32)<6 and abs(g-176)<6 and abs(b-112)<6)>30000


def measure(name,block):
    if visible():
        raise ValueError('stale window')
    cmd,version=apps[name]
    start=time.monotonic()
    proc=subprocess.Popen(cmd,cwd=Path(cmd[0]).parent)
    try:
        while not visible():
            if proc.poll() is not None or time.monotonic()-start>50:
                raise RuntimeError((name,'no marker',proc.poll()))
            time.sleep(.01)
        duration=(time.monotonic()-start)*1000
        time.sleep(2)
        if not visible() or proc.poll() is not None:
            raise ValueError('unstable window')
        parent=psutil.Process(proc.pid)
        members=[parent]+parent.children(recursive=True)
        size=sum(x.memory_info().rss for x in members if x.is_running())
        return dict(marker_ms=duration,working_set_mib=size/1048576),dict(stable=True,processes=len(members))
    finally:
        if proc.poll() is None:
            subprocess.run(['taskkill','/pid',str(proc.pid),'/T','/F'],stdout=subprocess.DEVNULL,check=True)
            proc.wait(timeout=10)
        time.sleep(1)
        if visible():
            raise ValueError('window still visible')


if __name__=='__main__':
    if os.getenv('CI')!='true' or os.name!='nt':
        raise RuntimeError('Requires isolated Windows CI')
    collect('win32',{t:v for t,(_,v) in apps.items()},measure,dict(marker='#20b070',pixels=30000,settle=2))
