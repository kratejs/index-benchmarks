"""Recheck the full roster against the version 0.6 grammar set. Rubric unchanged."""
import hashlib
import json
from pathlib import Path
import re
import sys
from automation.quality.extended import COMPONENTS as INITIAL, PRACTICES, score, derive

VERSION='structure-0.6'
COMPONENTS={**INITIAL, 'remix':{**INITIAL['remix'],'paths':['packages/remix/src','packages/fetch-router/src']}}
METHODS={'tree-sitter','srcML 1.2.0','TypeScript 6.0.3',
         'tree-sitter with rust syntax adapter','tree-sitter with go syntax adapter',
         'tree-sitter with dart syntax adapter','Babel Flow 7.28.5'}


def validate(key,row,payload=None):
    if (row['version']!=VERSION or row['product']!=key or row['source']!=COMPONENTS[key] or
        row['ranked'] is not False or row['index_weight']!=0):
        raise ValueError('Unexpected source selection')
    stats=row['summary']
    if (score(stats)!=row['result'] or stats['eligible']!=stats['files']+len(row['rejected']) or
        stats['files']!=sum(row['languages'].values()) or not set(row['practices'])<=PRACTICES.keys() or
        set(row['parsers'])-METHODS or sum(row['parsers'].values())!=stats['files']):
        raise ValueError('Incorrect quality record')
    if payload is not None:
        if hashlib.sha256(payload).hexdigest()!=row['details_sha256']:
            raise ValueError('Function data mismatch')
        files=json.loads(payload)
        if (len({f['path'] for f in files})!=len(files) or
            any(not re.fullmatch('[a-f0-9]{40}',f['blob']) for f in files) or
            derive(files,stats['eligible'])!=(stats,row['result'],row['example'])):
            raise ValueError('Function summary does not reproduce')


def main(shard):
    from automation.quality.scan import collect
    if shard not in {str(i) for i in range(8)}:
        raise ValueError('Invalid shard')
    for product in sorted(COMPONENTS)[int(shard)::8]:
        print('Inspecting',product,flush=True)
        dest=Path('inspections')/product
        dest.mkdir(parents=True)
        collect(product,extended=True,destination=dest)
        validate(product,json.loads((dest/'quality.json').read_text()),(dest/'functions.json').read_bytes())


if __name__=='__main__':
    main(sys.argv[1])
