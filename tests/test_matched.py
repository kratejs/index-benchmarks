import json
import unittest
from automation.comparisons.verify import DEST,points,verify,replay


def load(name):
    return json.loads((DEST/(name+'.json')).read_bytes())


class MatchedStudies(unittest.TestCase):
    def test_published_summary(self):
        self.assertEqual((DEST/'summary.json').read_text(),replay())

    def test_build_and_memory_weights(self):
        from automation.comparisons.verify import RULES
        for name,key in [('desktop','rebuild_ms'),('catalogue','rebuild_ms')]:
            weights=RULES['groups'][name]['metrics']
            reference={metric:value for metric,(value,weight) in weights.items()}
            self.assertEqual(points(reference,weights),100)
            self.assertEqual(points({**reference,key:reference[key]*2},weights),95)
            self.assertEqual(points({**reference,key:reference[key]/2},weights),105)
        weights=RULES['groups']['catalogue']['tooling']
        reference={metric:value for metric,(value,weight) in weights.items()}
        self.assertEqual(points({**reference,'rebuild_ms':reference['rebuild_ms']*2},weights),81.25)

    def test_desktop_marker_and_memory(self):
        from automation.comparisons.verify import COLORS, RENDERERS, verify_row
        tool='krate-native-gpui'
        details=dict(actions={tool:'build'},colors=COLORS,minimumPixels=30000,settle=2)
        checks=dict(stable=True,processes=1,color=COLORS[1],renderer=RENDERERS[tool],
                    adapter='gpui d3d11 adapter="Test device" software=true',rss_bytes=1048576)
        row=dict(tool=tool,block=1,metrics=dict(rebuild_ms=1,marker_ms=1,working_set_mib=1),checks=checks)
        verify_row('desktop',row,details)
        for field,value in (
            ('color',COLORS[0]),('stable',False),('processes',0),('rss_bytes',2048),
            ('renderer',RENDERERS['krate-native-cpu']),('adapter',None),
            ('adapter','gpui d3d11 adapter="Test device" software=unknown'),
        ):
            with self.subTest(field=field,value=value), self.assertRaises(ValueError):
                verify_row('desktop',dict(row,checks={**checks,field:value}),details)
        with self.assertRaises(ValueError):
            verify_row('desktop',row,dict(details,actions={}))

    def test_catalogue_edit_and_browser_checks(self):
        for mutate in (
            lambda r:r['checks'].update(round='0'),
            lambda r:r['checks'].update(products=99),
            lambda r:r['checks'].update(counts=[100]*6),
            lambda r:r['checks'].update(errors=['load']),
            lambda r:r['metrics'].update(input_ms=0.5),
            lambda r:r['metrics'].update(total_transfer_kib=1),
            lambda r:r['metrics'].update(heap_mib=1),
        ):
            report=load('catalogue')
            mutate(report['trials'][0])
            with self.assertRaises(ValueError):
                verify('catalogue',report)

    def test_api_replays_request_stream(self):
        report=load('api')
        row=report['trials'][0]
        for group,key,invalid in (
            ('checks','request_ns',[1]*1024),
            ('checks','body_sha256','0'*64),
            ('checks','invalid',0),
            ('checks','reused',False),
            ('metrics','idle_rss_mib',0.25),
            ('metrics','cpu_ms_per_response',0.25),
            ('metrics','requests_per_second',1),
        ):
            old=row[group][key]
            row[group][key]=invalid
            with self.assertRaises(ValueError):
                verify('api',report)
            row[group][key]=old

    def test_no_imputation_or_relabeling(self):
        for mutate in (
            lambda r:r['trials'].pop(),
            lambda r:r['trials'][0].update(tool='invalid'),
            lambda r:r['trials'][0]['metrics'].update(sort_ms=0),
            lambda r:r['trials'][0]['metrics'].update(sort_ms=float('nan')),
            lambda r:r['trials'][0]['checks']['json'].update(stdout='0'),
            lambda r:r['contract']['metrics'].update(sort_ms=[30,31]),
            lambda r:r['warmup'][0].update(block=3),
            lambda r:r['system'].update(os='Darwin'),
            lambda r:r['github'].update(run=2),
        ):
            report=load('engine')
            mutate(report)
            with self.assertRaises(ValueError):
                verify('engine',report)

    def test_every_position(self):
        for path in DEST.glob('*.json'):
            if path.stem=='summary': continue
            report=load(path.stem)
            for tool in report['order']:
                observed=[r['position'] for r in report['trials'] if r['tool']==tool]
                n=len(report['order'])
                self.assertEqual(sorted(observed),sorted(list(range(1,n+1))*(len(observed)//n)))
