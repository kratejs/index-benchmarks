"""Keep a reproducible record of a two-trial application feature check."""
from pathlib import Path
import datetime
import json
import os
import platform
import re

ROOT = Path(__file__).resolve().parents[2]
TABS = {r['id']:r['tabs'] for r in json.loads((ROOT/'data/roster.json').read_text())['tools']}


def validate(report):
    if not report['rows'] or not re.fullmatch('[0-9a-f]{40}',report['revision']):
        raise ValueError('No results or missing source revision')
    if not re.fullmatch('[a-z0-9-]+',report['suite']) or report['protocol']!='feature-check-1':
        raise ValueError('Incorrect protocol')
    if not report['run'].isdigit() or int(report['attempt'])<1 or not report['platform']:
        raise ValueError('Missing CI provenance')
    datetime.datetime.fromisoformat(report['time'])
    seen = set()
    for row in report['rows']:
        key = row['id'],row['track'],row['name']
        if key in seen or key[1] not in TABS[key[0]]:
            raise ValueError(('Unknown role or duplicate',key))
        seen.add(key)
        for field in ('name','scenario','version','expected'):
            if not isinstance(row[field],str) or not row[field].strip():
                raise ValueError((key,field))
        if (not isinstance(row['actual'],list) or len(row['actual'])!=2
                or not all(isinstance(x,str) for x in row['actual'])):
            raise ValueError((key,'Incomplete trial',row))
        if row.get('passed',True) is not (row['actual']==[row['expected']]*2):
            raise ValueError((key,'Misclassified trial',row))


def main():
    rows = json.loads(Path(os.environ['CHECKS_OUT']).read_text(encoding='utf-8'))
    report = dict(protocol='feature-check-1',suite=os.environ['SUITE'],
                  revision=os.environ['GITHUB_SHA'], run=os.environ['GITHUB_RUN_ID'],
                  attempt=os.environ['GITHUB_RUN_ATTEMPT'],platform=platform.system()+' '+platform.machine(),
                  time=datetime.datetime.now(datetime.timezone.utc).isoformat(),rows=rows)
    for row in rows:
        row['passed']=row['actual']==[row['expected']]*2
    validate(report)
    (Path(os.environ['OUT'])/(report['suite']+'.json')).write_text(json.dumps(report, indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print(sum(row['passed'] for row in rows),'of',len(rows),'checks passed twice')


if __name__ == '__main__':
    main()
