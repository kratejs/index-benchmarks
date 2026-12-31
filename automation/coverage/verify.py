"""Fail closed on mislabeled products, duplicate observations and partial samples."""
from datetime import datetime
import json
import math
from pathlib import Path
import re

CONTRACTS = {
    'article': ('web', 'Linux', 5, 'ttfb_ms fcp_ms dom_loaded_ms'),
    'articles': ('tooling', 'Darwin', 5, 'build_ms pages_per_second html_kib'),
    'page-build': ('tooling', 'Linux', 3, 'build_ms output_kib files'),
    'shell': ('engine', 'Linux', 8, 'launch_ms json_ms sort_ms'),
    'http-page': ('server', 'Linux', 5, 'request_p95_ms request_median_ms body_kib'),
    'dynamic': ('server', 'Linux', 5, 'request_p95_ms first_byte_p95_ms burst_ms'),
    'window': ('native', 'Linux', 3, 'marker_ms session_rss_mib'),
    'metro': ('native', 'Windows', 3, 'build_ms output_kib gzip_kib'),
    'gpui': ('native', 'Windows', 3, 'first_paint_ms working_set_mib input_ms'),
}


def verify(folder):
    roster = {t['id']: t['tabs'] for t in json.loads(Path('data/roster.json').read_text())['tools']}
    seen = set()
    count = 0
    shell_runs = set()
    shells = list(folder.glob('shell-*.json'))
    for path in sorted(folder.glob('*.json')):
        d = json.loads(path.read_text())
        cohort, tool = d['cohort'], d['tool']
        track, system, size, fields = CONTRACTS[cohort]
        if cohort == 'shell':
            size = len(shells)
            shell_runs.add(d['run'])
            if size not in (8, 9) or len(shell_runs) != 1:
                raise ValueError('All shells must share one complete rotation')
        if tool == 'elysia':
            system = 'Darwin'
        key = (tool, track)
        if (path.name != f'{cohort}-{tool}.json' or d['ranked'] is not False or
                track != d['track'] or track not in roster[tool] or key in seen or
                not d['scope'] or not d['version'] or system != d['os'] or
                d['arch'] not in ('AMD64','x86_64') or
                datetime.fromisoformat(d['date']).date().isoformat() != folder.name):
            raise ValueError(f'Invalid identity or duplicate {path}')
        seen.add(key)
        if system != 'Darwin' and not (re.fullmatch('[0-9]+',d['run']) and
                                       re.fullmatch('[0-9a-f]{40}',d['revision'])):
            raise ValueError('Missing CI provenance')
        if len(d['samples']) != size:
            raise ValueError(f'Incomplete {path}')
        for row in d['samples']:
            if set(row) != set(fields.split()) or not all(
                type(n) in (int,float) and math.isfinite(n) and n>0 for n in row.values()
            ):
                raise ValueError(f'Invalid sample {path}')
            if cohort == 'http-page' and row['request_median_ms'] > row['request_p95_ms']:
                raise ValueError('Reversed percentiles')
            if cohort == 'articles' and not math.isclose(row['build_ms'] * row['pages_per_second'],100000):
                raise ValueError('Article count mismatch')
            if cohort == 'metro' and row['gzip_kib'] > row['output_kib']:
                raise ValueError('Unexpected compressed size')
        details = d['details']
        if cohort == 'shell' and details['checksums'] != dict(launch_ms=42,json_ms=505500,sort_ms=22906490880):
            raise ValueError('Shell output mismatch')
        if cohort in ('http-page', 'dynamic') and details['verified'] != (600 if cohort=='http-page' else 240):
            raise ValueError('Missing requests')
        if cohort == 'article' and not details['browser']:
            raise ValueError('Missing browser')
        count += size
    if not seen:
        raise ValueError('Empty batch')
    print(folder, len(seen), 'product roles,', count, 'measured samples')
    return seen


if __name__ == '__main__':
    for folder in sorted(Path('results/coverage').iterdir()):
        if folder.is_dir():
            verify(folder)
