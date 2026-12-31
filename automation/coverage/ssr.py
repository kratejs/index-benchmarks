"""Use the pilot's actual dynamic adapters and verified request barrier."""
from pathlib import Path
import json
import sys
from tools.lab.apps import compile_project, project
from tools.lab.spec import configuration, PACKAGES
from tools.lab.hosting import serve, burst
from record import save

tool=sys.argv[1]
root=project(Path.cwd()/'app',tool,configuration('dynamic'))
version=json.loads((root/'package.json').read_text())['dependencies'][PACKAGES[tool]]
compile_project(root,install=True)
rows=[]
with serve(root,tool,True) as (url,pid):
    for n in range(6):
        r=burst(url,pid,40)
        if r['verified_users']!=list(range(1,41)):
            raise ValueError('missing personalisation')
        if n:
            rows.append(dict(request_p95_ms=sorted(t-s for t,s in zip(r['complete_ms'],r['issued_ms']))[37],
                             first_byte_p95_ms=sorted(t-s for t,s in zip(r['first_ms'],r['issued_ms']))[37],
                             burst_ms=max(r['complete_ms'])))
save('server','dynamic',tool,version,
     'Production SSR on separate Linux runners. Five 40-user bursts after warmup. The client checks all personalized responses. P95 from request issue, burst time from the shared start barrier.',rows,verified=240)
