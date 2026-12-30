import json
from pathlib import Path
import unittest

from automation.quality.model import SOURCES, points, summarize, validate, review_example


class StructureTests(unittest.TestCase):
    def test_log_bounds(self):
        self.assertEqual([points(n,10) for n in (0,10,20,40,100)],[100,100,50,0,0])
        self.assertEqual(summarize([[20,6,100,20]],20,19)['score'],50)
        self.assertEqual(summarize([[1,0,50,10],[40,12,200,10]],5,5)['score'],20)

    def test_example(self):
        item = dict(result=summarize([[1,0,200,20]],1,1))
        example = review_example(item,[dict(path="a.ts",rows=[[1,0,200,7],[1,0,100,1]])])
        self.assertEqual((example["axis"],example["start"]),("length",7))
        self.assertIsNone(review_example(dict(result=dict(score=None)),[]))

    def test_coverage(self):
        self.assertIsNone(summarize([[1,0,1,19]],1,1)['score'])
        self.assertIsNone(summarize([[1,0,1,150]],100,94)['score'])
        with self.assertRaises(ValueError):
            summarize([[1,0,0,20]],1,1)

    def test_source_and_records(self):
        roster={t['id']:t['repo'] for t in json.loads(Path('data/roster.json').read_text())['tools']}
        for k,source in SOURCES.items():
            self.assertEqual(source['repo'],roster[k])
            self.assertRegex(source['revision'],'^[0-9a-f]{40}$')
        current=Path("results/quality/structure-0.4")
        self.assertEqual({p.stem for p in current.glob('*.json')}, set(SOURCES))
        for p in current.glob('*.json'):
            row=json.loads(p.read_text())
            self.assertRegex(row['details_sha256'],'^[0-9a-f]{64}$')
            self.assertEqual(row['files']['parsed'],sum(row['files']['languages'].values()))
            example=row['example']
            if example:
                self.assertIsNotNone(row['result']['score'])
                self.assertNotIn('compiled',Path(example['path']).parts)
                self.assertNotIn(example['path'],row['skipped_headers'])
                self.assertIn([example['branching'],example['nesting'],example['length']],
                              [v[:3] for v in row['histogram']])
        for version in ('structure-0.1','structure-0.4'):
            for p in (Path('results/quality')/version).glob('*.json'):
                validate(p.stem,json.loads(p.read_text()),version)
