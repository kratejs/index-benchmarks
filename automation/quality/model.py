"""Structural maintainability pilot. No dependency on benchmark scores."""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCES = json.loads((ROOT / 'sources.json').read_text())
VERSION = 'structure-0.4'
AXES = ('branching', 'nesting', 'length')
LIMITS = (10, 3, 50)


def points(value, limit):
    """Full credit to the target, half at 2x, none from 4x."""
    return max(0.0, 100 - 50 * math.log2(max(1, value / limit)))


def summarize(histogram, eligible, parsed):
    if not 0 < parsed <= eligible or not histogram:
        raise ValueError('Empty or invalid scan')
    n = volume = 0
    totals = [0.0] * 3
    for complexity, depth, lines, count in histogram:
        if not all(type(x) is int and x >= 0 for x in (complexity, depth, lines, count)) or not min(complexity, lines, count):
            raise ValueError('Invalid routine')
        n += count
        volume += lines * count
        for i, value in enumerate((complexity, depth, lines)):
            totals[i] += lines * count * points(value, LIMITS[i])
    metrics = [total / volume for total in totals]
    qualified = n >= 20 and parsed * 100 >= eligible * 95
    return dict(routines=n, lines=volume, axes=dict(zip(AXES, map(lambda v: round(v, 1), metrics))),
                score=round(sum(metrics)/3, 1) if qualified else None)


def review_example(record, details):
    """Locate the biggest contribution to the weakest axis, breaking ties by path then line."""
    result = record["result"]
    if result["score"] is None:
        return None
    i = min(range(len(AXES)), key=lambda axis: result["axes"][AXES[axis]])
    options = ((-row[2]*(100-points(row[i], LIMITS[i])), f["path"], row[3], row)
               for f in details for row in f["rows"])
    loss, path, start, row = min(options)
    if not loss:
        return None
    return dict(axis=AXES[i], path=path, start=start, branching=row[0], nesting=row[1], length=row[2])


def validate(k, record, version=VERSION):
    if (record['product'] != k or record['version'] != version or record['source'] != SOURCES[k]
            or record['index_weight'] != 0 or record['ranked'] is not False):
        raise ValueError('Unexpected quality source or scope')
    files = record['files']
    if files['eligible'] != files['parsed'] + len(record['rejected']):
        raise ValueError('Incomplete source accounting')
    if record['result'] != summarize(record['histogram'], files['eligible'], files['parsed']):
        raise ValueError('Score does not reproduce')
