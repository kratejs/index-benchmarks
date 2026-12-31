"""Replay the full protocol from checked raw receipts. No platform dependencies."""
import argparse
import hashlib
import json
import math
from datetime import datetime
from pathlib import Path
import re
from statistics import median,mean
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from common import schedule,ROOT,RULES
from shells import CASES,FIXTURES,PRINT

DEST=ROOT/'results/comparisons'
ROSTER=json.loads((ROOT/'data/roster.json').read_text())['tools']
TRACKS={'engine':['engine'],'runtime':['runtime'],'articles':['tooling'],'win32':['native'],
        'desktop':['native'],'catalogue':['web','tooling'],'api':['server']}
LIMITED={'articles':{'hugo','zola','eleventy'},'win32':{'react-native-windows','electron'}}
COLORS=['20b070','c46235','406fcd','7b42c2','d63470','427382','cb2d43','3979ba','53682d','9d8561','685194','bf408c']
RENDERERS={'krate-native-cpu':'renderer=native window=cpu','krate-native-gpui':'renderer=native window=gpui',
           'krate-webview':'renderer=webview window=system'}


def require(condition,reason):
    if not condition: raise ValueError(reason)


def positive(value):
    return type(value) in (int,float) and math.isfinite(value) and value>0


def members(track):
    return {r['id'] for r in ROSTER if track in r['tabs']}


def same(a,b):
    return positive(a) and positive(b) and math.isclose(a,b,rel_tol=1e-10)


def points(values,weights):
    require(sum(w for ref,w in weights.values())==100 and
            all(positive(ref) and w>=0 for ref,w in weights.values()),'Invalid weights')
    return RULES['reference_score'] + RULES['points_per_doubling'] * math.fsum(
        weight/100*math.log2(ref/values[metric]) for metric,(ref,weight) in weights.items() if weight)


def verify_api(row,details):
    m,c=row['metrics'],row['checks']
    n=1024
    require(details['count']==n and details['warmup']==256 and details['concurrency']==1
            and details['headers']['Accept-Encoding']=='identity','Changed API settings')
    require(c['responses']==n and c['invalid']==64 and c['reused'] is True and c['processes']>=1,'Bad API coverage')
    digest=hashlib.sha256()
    for i in range(n):
        key=((i+n*row['block'])*137+19)%1000
        body=({'id':key,'label':f'Record {key}','group':key%7} if (i+1)%16 else {'error':'Invalid record'})
        digest.update(json.dumps(body,separators=(',',':')).encode())
    require(c['body_sha256']==digest.hexdigest(),'Response digest changed')
    times=c['request_ns']
    require(len(times)==n and all(positive(t) for t in times) and sum(times)<=c['interval_ns'],'Bad latencies')
    require(same(m['request_p95_ms'],sorted(times)[math.ceil(n*.95)-1]/1e6)
            and same(m['requests_per_second'],n*1e9/c['interval_ns'])
            and same(m['cpu_ms_per_response'],c['cpu_ns']/1e6/n)
            and same(m['idle_rss_mib'],c['rss_bytes']/1048576),'API value did not replay')


def verify_row(group,row,details):
    metrics,c=row['metrics'],row['checks']
    tool=row['tool']
    require(set(metrics)==set(RULES['groups'][group]['metrics']) and all(map(positive,metrics.values())),
            f'Invalid metrics for {tool}')
    if group in ('engine','runtime'):
        cases=FIXTURES if group=='runtime' else {k:(src+PRINT,v) for k,(src,v) in CASES.items()}
        require(set(c)==set(cases)==set(details['cases']),'Wrong case list')
        for name,(code,want) in cases.items():
            info=details['cases'][name]
            require(info['sha256']==hashlib.sha256(code.encode()).hexdigest() and
                    info['expected']==str(want)==c[name]['stdout'] and positive(c[name]['rss_mib']),
                    'Output or script changed')
        require(same(metrics['peak_rss_mib'],max(v['rss_mib'] for v in c.values())),'Peak RSS mismatch')
    elif group=='articles':
        require(details['documents']==c['pages']==100 and re.fullmatch('[a-f0-9]{64}',c['sha256']),
                'Not all articles were checked')
    elif group in ('win32','desktop'):
        require(c['stable'] is True and type(c['processes']) is int and c['processes']>=1
                and details['settle']==2,'No stable window')
        if group=='win32':
            require(details['marker']=='#20b070' and details['pixels']==30000,'Wrong window marker')
        else:
            action=details['actions'].get(tool)
            require(details['colors']==COLORS and details['minimumPixels']==30000 and
                    isinstance(action,str) and action.strip() and c['color']==COLORS[row['block']] and
                    c['renderer']==RENDERERS.get(tool) and type(c['rss_bytes']) is int and
                    same(metrics['working_set_mib'],c['rss_bytes']/1048576),
                    'Desktop edit or rendering backend mismatch')
            if tool=='krate-native-gpui':
                require(isinstance(c.get('adapter'),str) and
                        re.search(r'gpui d3d11 adapter=.+ software=(true|false)\b',c['adapter']),
                        'No Direct3D adapter or software flag')
            else:
                require(c.get('adapter') is None,'Unexpected GPU trace')
    elif group=='catalogue':
        queries=['Product 04','Product 042','','PRODUCT 08','zzz','']
        counts=[10,1,100,10,0,100]
        require(details['queries']==queries and details['counts']==counts and details['viewport']==[1280,800] and
                details['hosts'][tool] in ('server','static') and details['browser'],'Different catalogue settings')
        require(c['products']==100 and c['counts']==counts and c['round']==str(row['block']) and c['errors']==[]
                and c['requests']>0 and len(c['actions_ms'])==6 and all(map(positive,c['actions_ms'])),
                'Edited catalogue or search result mismatch')
        require(same(metrics['input_ms'],median(c['actions_ms'])) and same(metrics['heap_mib'],c['heap_bytes']/1048576)
                and same(metrics['total_transfer_kib'],c['bytes']/1024),'Invalid browser metric')
    elif group=='api':
        verify_api(row,details)
    else: raise ValueError(group)


def verify(name,report):
    require(name==report['group'] and report['protocol']==RULES['version'],'Wrong study')
    contract=RULES['groups'][name]
    require(contract==report['contract'],'Changed study contract')
    require(re.fullmatch('[a-f0-9]{40}',report['revision']),'Missing source pin')
    start,end=(datetime.fromisoformat(report[k]) for k in ('started','ended'))
    require(start.tzinfo and end.tzinfo and end>start,'Invalid time')
    system=report['system']
    host={'articles':'Darwin','win32':'Windows','desktop':'Windows'}.get(name,'Linux')
    require(system['os']==host and system['arch'].lower() in ('x86_64','amd64') and
            system['threads']>0 and system['cpu'] and system['release'],'Unexpected host')
    if name=='articles':
        require('Intel' in system['cpu'] and report['run'] is None,'Expected Intel Mac')
    else:
        ci=report['github']
        require(ci['revision']==report['revision'] and str(ci['run'])==report['run'] and
                re.fullmatch('sha256:[a-f0-9]{64}',ci['artifact_digest']) and int(report['attempt'])>=1
                and all(type(ci[k]) is int and ci[k]>0 for k in ['run','job','artifact']),'Invalid CI evidence')
    ids=report['order']
    expected=LIMITED.get(name,members(TRACKS[name][-1]))
    require(set(ids)==set(report['versions'])==expected and len(ids)==len(expected) and
            all(type(v) is str and v.strip() for v in report['versions'].values()),'Wrong roster')
    rounds=contract['rounds']
    require(rounds%len(ids)==0 and len(report['trials'])==rounds*len(ids)
            and len(report['warmup'])==len(ids),'Incomplete or unbalanced run')
    ordered=report['warmup']+report['trials']
    for block,tools in enumerate([ids]+schedule(ids,rounds)):
        for i,tool in enumerate(tools):
            row=ordered[block*len(ids)+i]
            require((row['tool'],row['position'],row['block'])==(tool,i+1,block),'Incorrect execution order')
            verify_row(name,row,report['details'])
    if 'peak_rss_mib' in contract['metrics']:
        require(len({r['metrics']['peak_rss_mib'] for r in report['trials']})>1,'Identical memory readings')
    if name=='articles':
        for tool in ids:
            require(len({(r['checks']['sha256'],r['metrics']['html_kib']) for r in ordered if r['tool']==tool})==1,
                    'Different article output')


def summaries(name,report):
    verify(name,report)
    spec=report['contract']
    for track in TRACKS[name]:
        weights=spec.get(track,spec['metrics'])
        entries={}
        for tool,version in report['versions'].items():
            if tool not in members(track):continue
            rows=[r['metrics'] for r in report['trials'] if r['tool']==tool]
            scores=[points(m,weights) for m in rows]
            def aggregate(fn):
                return {k:round(fn(m[k] for m in rows),7) for k in weights}
            entries[tool]=dict(version=version,samples=len(rows),index=round(median(scores),5),
                               averageIndex=round(mean(scores),5),metrics=aggregate(median),
                               averages=aggregate(mean),minimum=round(min(scores),5),maximum=round(max(scores),5))
        data=dict(group=name,track=track,title=spec['title'],scope=spec['contract'],system=report['system'],
                  date=report['ended'][:10],rounds=spec['rounds'],weights=weights,entries=entries,
                  path=f'results/comparisons/{name}.json',revision=report['revision'])
        if 'github' in report:data['job']=report['github']['job']
        if name=='catalogue':
            data.update(browser=report['details']['browser'],hosts=report['details']['hosts'])
        if name=='desktop':
            data['gpui']=sorted({r['checks']['adapter'] for r in report['trials'] if r['tool']=='krate-native-gpui'})
        yield data


def replay():
    groups=[]
    for file in sorted(DEST.glob('*.json')):
        if file.name=='summary.json':continue
        groups.extend(summaries(file.stem,json.loads(file.read_bytes())))
    require(groups,'No matched studies')
    return json.dumps(dict(protocol=RULES['version'],groups=groups),indent=2,ensure_ascii=False)+'\n'


if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('--write',action='store_true')
    options=args.parse_args()
    target=DEST/'summary.json'
    content=replay()
    if options.write:target.write_text(content)
    elif content!=target.read_text():raise SystemExit('Published comparison summaries do not reproduce')
    for group in json.loads(content)['groups']:
        print(group['group'],group['track'],len(group['entries']),'products',group['rounds'],'rounds')
