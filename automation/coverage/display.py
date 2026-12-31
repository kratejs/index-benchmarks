"""Poll the X display for a rendered marker. Capture the session RSS after settling."""
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from PIL import ImageGrab
from record import save

_,tool,version,*cmd=sys.argv
rows=[]
for i in range(4):
    start=time.monotonic()
    proc=subprocess.Popen(cmd,start_new_session=True)
    try:
        def visible():
            image=ImageGrab.grab(xdisplay=os.environ['DISPLAY']).convert('RGB')
            return sum(n for n,(r,g,b) in image.getcolors(2000000)
                       if abs(r-32)<5 and abs(g-176)<5 and abs(b-112)<5)>30000
        while not visible():
            if proc.poll() is not None or time.monotonic()-start>45:
                raise RuntimeError('missing rendered marker '+tool)
            time.sleep(.01)
        elapsed=(time.monotonic()-start)*1000
        time.sleep(2)
        if not visible() or proc.poll() is not None:
            raise ValueError('unstable window')
        rss=sum(int(row.split()[1]) for row in subprocess.check_output(
            ['ps','-eo','sid=,rss='],text=True).splitlines() if int(row.split()[0])==proc.pid)
        if i:
            rows.append(dict(marker_ms=elapsed,session_rss_mib=rss/1024))
    finally:
        try:
            os.killpg(proc.pid,signal.SIGTERM)
            proc.wait(timeout=5)
        except ProcessLookupError:
            pass
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid,signal.SIGKILL)
            proc.wait()
        time.sleep(.5)
    if visible():
        raise RuntimeError('stale window')
save('native','window',tool,version,
     'Linux Xvfb software rendering. Median of three launches after warmup. Includes screenshot polling until 30,000 green pixels appear, then total session RSS after two seconds. Shared pages can count twice. Independent runners.',rows)
