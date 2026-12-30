"""Validate reviewed source citations. A matching file alone does not establish working behaviour."""
import csv
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import time
import urllib.request
from automation.quality.extended import COMPONENTS

ROOT=Path(__file__).parent
REVIEWED="2026-12-30"


def claims():
    with (ROOT/'providers.tsv').open() as f:
        return list(csv.DictReader(f,delimiter='\t'))


def resolve(item):
    component=COMPONENTS[item['product']]
    path='/'.join([component['repo'],component['revision'],item['file']])
    for attempt in range(3):
        try:
            with urllib.request.urlopen('https://raw.githubusercontent.com/'+path,timeout=30) as response:
                raw=response.read(6_000_000)
            break
        except OSError:
            if attempt==2:
                raise
            time.sleep(attempt+1)
    lines=raw.decode('utf-8').splitlines()
    start=0
    if item['provider']=='unsupported':
        start=lines.index('## Unsupported Features')
        if 'static export' not in item['feature']:
            raise ValueError("Unscoped limitation")
    index=next(i for i in range(start,len(lines)) if item['marker'].lower() in lines[i].lower())
    if item['provider']=='unsupported' and any(s.startswith('## ') for s in lines[start+1:index]):
        raise ValueError('Outside unsupported section')
    return dict(**item,line=index+1,url='https://github.com/'+path.replace('/'+component['revision']+'/', '/blob/'+component['revision']+'/')+'#L'+str(index+1),
                sha256=hashlib.sha256(raw).hexdigest())


if __name__=="__main__":
    with ThreadPoolExecutor(5) as pool:
        records=list(pool.map(resolve,claims()))
    Path('sources.json').write_text(json.dumps(dict(revision=os.environ['GITHUB_SHA'],records=records),indent=2))
    print(len(records),'reviewed source citations confirmed')
