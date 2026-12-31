"""Keep individual readings, the validation contract and execution context together."""
import datetime
import json
import math
import os
import platform
import re
from pathlib import Path


def save(track, cohort, tool, version, scope, rows, **info):
    if not all(re.fullmatch('[a-z0-9-]+', s) for s in (track, cohort, tool)):
        raise ValueError('Invalid identifier')
    if len(rows) < 3 or not all(set(row) == set(rows[0]) and
            all(math.isfinite(n) and n > 0 for n in row.values()) for row in rows):
        raise ValueError('Missing or invalid samples')
    target = Path(os.environ.get('OUT', 'readings'))
    target.mkdir(parents=True, exist_ok=True)
    record = dict(ranked=False, track=track, cohort=cohort, tool=tool, version=version,
                  scope=scope, samples=rows, details=info,
                  date=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  os=platform.system(), arch=platform.machine(), release=platform.release(),
                  run=os.getenv('GITHUB_RUN_ID'), revision=os.getenv('GITHUB_SHA'))
    (target / f'{cohort}-{tool}.json').write_text(json.dumps(record, indent=2, allow_nan=False)+'\n')
    print('Verified', tool, len(rows), rows[-1], flush=True)
