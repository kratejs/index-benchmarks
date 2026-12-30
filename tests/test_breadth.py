import json
from pathlib import Path
import unittest

from automation.breadth import build, bounds


class BreadthTests(unittest.TestCase):
    def test_unknowns(self):
        self.assertIsNone(bounds(0,0,10,5))
        self.assertEqual(bounds(5,2,10,4),50)
        self.assertEqual(bounds(10,4,10,4),100)
        with self.assertRaises(ValueError):
            bounds(11,1,10,5)

    def test_evidence(self):
        data=build()
        self.assertEqual(json.loads(Path('results/breadth.json').read_text()),data)
        roster={t['id']:t['tabs'] for t in json.loads(Path('data/roster.json').read_text())['tools']}
        for key,group in data['groups'].items():
            for tool,r in group['records'].items():
                self.assertIn(key,roster[tool])
                self.assertTrue(set(r['verified'])<=set(group['features']))
                self.assertTrue(set(r['platforms'])<=set(group['platforms']))
                self.assertFalse(set(r['partial'])&set(r['platforms']))
                self.assertTrue(all(Path(p).is_file() for p in r['evidence']))
                self.assertEqual(len(r['evidence']),len(r['verified']) if key=='web' else 1)
