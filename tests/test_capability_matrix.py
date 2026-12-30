import hashlib
import json
from pathlib import Path
import unittest
from automation.capabilities.catalogue import catalogue,ROOT,COMPONENTS
from automation.capabilities.sources import claims
from automation.capabilities.probe import TESTS,HOST_ONLY,environment

class CapabilityTests(unittest.TestCase):
    def test_catalogue(self):
        data=catalogue()
        self.assertEqual(data,json.loads(Path('results/checklist.json').read_text()))
        self.assertEqual(data,catalogue())
        supported=set()
        kinds=set()
        roster=json.loads(Path('data/roster.json').read_text())['tools']
        for k,group in data["groups"].items():
            self.assertEqual(set(group['records']),{p['id'] for p in roster if k in p['tabs']})
            for field in ['features','platforms']:
                self.assertEqual(len(group[field]),len(set(group[field])))
            for tool,r in group['records'].items():
                expected=set(r['baseline']).union(*(obs['passed'] for obs in r['observations'].values()))
                self.assertCountEqual(r['verified'],expected,(k,tool))
                self.assertTrue(set(r['verified'])<=set(group['features']))
                self.assertTrue(set(r['platforms'])<=set(group['platforms']))
                self.assertFalse(set(r['platforms'])&set(r['partial']))
                if r['providers']:
                    supported.add(tool)
                for t,p in r['providers'].items():
                    kinds.add(p['kind'])
                    self.assertTrue(p['url'].startswith('https://') and p['scope'])
                    if p['kind']=='unsupported':
                        self.assertNotIn(t,r['verified'])
                        self.assertIn(t,{'Dart isolates in a web build','Direct dart:io file access in a web build'} if tool=='flutter'
                                      else {x['feature'] for x in claims() if x['product']==tool and x['provider']=='unsupported'})
                for env,x in r['observations'].items():
                    self.assertEqual(bool(x['failures']),env in r['partial'])
                    self.assertFalse(set(x['passed'])&x['failures'].keys())
                    self.assertTrue(Path(x['evidence']).is_file())
        self.assertEqual(kinds,{'built-in','official extension','third party','unsupported'})
        self.assertEqual(supported,set(COMPONENTS))

    def test_evidence(self):
        seen=set()
        hosts={'ubuntu-24.04':'linux-x64','ubuntu-24.04-arm':'linux-arm64',
               'macos-15':'mac-arm64','windows-2025':'windows-x64'}
        binaries=json.loads(Path('automation/capabilities/runtime-pins.json').read_text())
        for file in ROOT.glob('*.json'):
            r=json.loads(file.read_text())
            self.assertEqual(r['github']['revision'],r['revision'])
            self.assertRegex(r['github']['artifact_digest'],'^sha256:[a-f0-9]{64}$')
            if file.stem=='source-receipts':
                self.assertEqual(len(r['records']),len(claims()))
                for x,receipt in zip(claims(),r['records']):
                    self.assertTrue(x.items()<=receipt.items())
                    self.assertIn(COMPONENTS[x['product']]['revision'],receipt['url'])
                    self.assertGreater(receipt['line'],0)
                continue
            kind=file.stem.split('-')[0]
            expected={'browser':{'v8','javascriptcore','spidermonkey'},'node':{'node-js'},
                      'cli':{'bun','opon','deno'},'opon':{'opon'},'runtimes':{'bun','deno'},
                      'quick':{'quickjs','quickjs-ng'},'http':{'express','hono','fastify'}}
            self.assertEqual(set(r['reports']),expected[kind])
            if kind!='http':
                env=environment(r)
                self.assertEqual(hosts[file.stem.split('-',1)[1]],env)
                for product in r['reports']:
                    self.assertNotIn((product,env),seen)
                    seen.add((product,env))
                if kind=='runtimes':
                    for product,(_,version,_) in binaries[env].items():
                        self.assertEqual(r['reports'][product]['version'],version)
            if kind=='http':
                self.assertEqual(r['lock'],hashlib.sha256(Path('automation/capabilities/package-lock.json').read_bytes()).hexdigest())
            for host,row in r['reports'].items():
                if kind=='http':
                    self.assertEqual(len(row['tests']),9)
                else:
                    self.assertEqual(set(row['tests']),set(TESTS)-(set(HOST_ONLY) if kind in ('browser','quick') else set()))
                for runs in row['tests'].values():
                    self.assertEqual(len(runs),2)
                    self.assertTrue(set(runs)<={'pass','timeout','mismatch','error'})

    def test_experience_sources(self):
        entries=json.loads(Path('data/developer-experience.json').read_text())
        self.assertEqual(set(entries),set(COMPONENTS))
        for row in entries.values():
            self.assertTrue(row['summary'] and row['sources'])
            if 'rating' in row:
                self.assertTrue(row['scope'])
            for link in row['sources']:
                self.assertTrue(link['title'] and link['url'].startswith('https://'))
