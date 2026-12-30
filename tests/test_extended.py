from pathlib import Path
import unittest
import json

from automation.quality.extended import COMPONENTS, derive, score, validate, VERSION


class ExtendedTests(unittest.TestCase):
    def test_sources(self):
        roster={t['id']:t['repo'] for t in json.loads(Path("data/roster.json").read_text())['tools']}
        self.assertEqual(roster,{k:v['repo'] for k,v in COMPONENTS.items()})
        files=list((Path('results/quality')/VERSION).glob('*.json'))
        self.assertEqual({p.stem for p in files},set(roster))
        for p in files:
            validate(p.stem,json.loads(p.read_text()))

    def test_quality(self):
        rows=[[1,0,20,i,1,str(i)] for i in range(20)]
        f=dict(lines=400,path='example.ts',rows=rows)
        self.assertEqual(derive([f],1)[1]['score'],100)
        self.assertIsNone(derive([f],2)[1]['score'])
        rows[0][5]=rows[1][5]
        stats,result,_=derive([f],1)
        self.assertEqual(result['axes']['duplication'],90)
        stats['duplicateLines']=1000
        with self.assertRaises(ValueError):
            score(stats)
