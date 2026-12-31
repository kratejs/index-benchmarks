import copy
import json
from pathlib import Path
import unittest
from automation.quality import audit
from automation.behavior.receipt import validate


class Rechecks(unittest.TestCase):
    def verify_origin(self, report):
        github = report['github']
        self.assertRegex(github['revision'], r'^[a-f0-9]{40}$')
        self.assertRegex(github['artifact_digest'], r'^sha256:[a-f0-9]{64}$')
        self.assertTrue(all(type(github[k]) is int and github[k]>0 for k in ('artifact','job','run')))

    def test_structure(self):
        root=Path('results/quality')/audit.VERSION
        self.assertEqual({p.stem for p in root.glob('*.json')},set(audit.COMPONENTS))
        for p in root.glob('*.json'):
            row=json.loads(p.read_text())
            audit.validate(p.stem,row)
            self.verify_origin(row)
            self.assertIsNotNone(row['result']['score'])
            self.assertEqual(row['summary']['files'],row['summary']['eligible'])

    def test_features(self):
        paths=list(Path('results/behavior').glob('*.json'))
        self.assertTrue(paths)
        seen=set()
        for path in paths:
            report=json.loads(path.read_text())
            validate(report)
            self.verify_origin(report)
            self.assertEqual(report['suite'],path.stem)
            self.assertEqual(report['github']['revision'],report['revision'])
            self.assertEqual(str(report['github']['run']),report['run'])
            for row in report['rows']:
                key=row['id'],row['track'],row['name']
                self.assertNotIn(key,seen)
                seen.add(key)

    def test_mismatch_cannot_pass(self):
        report=json.loads(Path('results/behavior/engines.json').read_text())
        row=copy.deepcopy(report['rows'][0])
        row.update(passed=True,actual=[row['expected'],'error'])
        with self.assertRaises(ValueError):
            validate({**report,'rows':[row]})
        row.update(passed=False)
        validate({**report,'rows':[row]})
