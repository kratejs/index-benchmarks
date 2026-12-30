"""Source review v0.5. Retain enough statistics to reproduce all six axes offline."""
from collections import Counter
import json
import re
from pathlib import Path
from automation.quality.model import points

COMPONENTS=json.loads(Path(__file__).with_name('components.json').read_text())
VERSION='structure-0.5'
TARGETS={'branching':10,'nesting':3,'length':50,'parameters':4,'fileSize':400}
PRACTICES={
    'Readme':r'(^|/)readme(?:\.\w+)?$',
    'Licence file':r'(^|/)(?:licen[sc]e|copying)(?:\.\w+)?$',
    'Contribution guide':r'(^|/)contributing(?:\.\w+)?$',
    'Security policy':r'(^|/)security\.md$',
    'Change log':r'(^|/)(?:changelog|changes)(?:\.\w+)?$',
    'Code owners':r'(^|/)codeowners$',
    'CI configuration':r'(^\.github/workflows/.+\.ya?ml$|^\.gitlab-ci.yml$|^\.circleci/config.yml$|^azure-pipelines.yml$)',
    'Test files':r'(?:[_./-](?:spec|test)|(?:^|/)tests?/[^/]+)\.(?:[cm]?[jt]sx?|go|rs|py|cpp|c|cs|dart)$',
    'Formatter configuration':r'(^|/)(?:\.prettierrc.*|prettier\.config\..*|rustfmt.toml|\.clang-format|biome.json|\.editorconfig)$',
    'Linter configuration':r'(^|/)(?:eslint.config\..*|\.eslintrc.*|clippy.toml|\.golangci\..*|\.clang-tidy|analysis_options.yaml|biome.json)$',
    'Dependency lockfile':r'(^|/)(?:Cargo.lock|pnpm-lock.yaml|go.sum|yarn.lock|package-lock.json|pubspec.lock|bun.lock)$',
}


def practices(paths):
    out={}
    # Only the first matching first-party path is needed. Prefer shorter root-level evidence.
    rules={name:re.compile(pattern,re.I) for name,pattern in PRACTICES.items()}
    for p in sorted(paths,key=lambda s:(s.count('/'),len(s),s)):
        if re.search(r'(^|/)(third[_-]?party|vendor|deps|out|examples|fixtures|node_modules|dist|compiled|external)/',p,re.I):
            continue
        for name in tuple(rules):
            if rules[name].search(p):
                out[name]=p
                del rules[name]
        if not rules:
            break
    return out


def derive(files,eligible):
    # Rows carry branching, depth, length, start line, parameter count and a body fingerprint.
    routines=[(f,row) for f in files for row in f['rows']]
    clones=Counter(row[5] for _,row in routines if row[5])
    bins={key:Counter() for key in TARGETS}
    duplicates=0
    candidates={}
    for f,row in routines:
        c,d,n,line,args,signature=row
        clone=bool(signature and clones[signature]>1)
        duplicates+=n if clone else 0
        for key,value in zip(TARGETS,[c,d,n,args,f['lines']]):
            if value is None:
                continue
            bins[key][value]+=n
            loss=n*(100-points(value,TARGETS[key]))
            if loss>candidates.get(key,(0,None))[0]:
                candidates[key]=(loss,dict(axis=key,path=f['path'],start=line,value=value,lines=n))
        if clone and n>candidates.get('duplication',(0,None))[0]:
            candidates['duplication']=(n,dict(axis='duplication',path=f['path'],start=line,value=n,lines=n))
    summary=dict(files=len(files),eligible=eligible,routines=len(routines),duplicateLines=duplicates,
                 bins={key:sorted([list(item) for item in counts.items()]) for key,counts in bins.items()})
    result=score(summary)
    weakest=min(result['axes'],key=result['axes'].get) if result['score'] is not None else None
    return summary,result,candidates.get(weakest,(0,None))[1]


def score(summary):
    bins=summary['bins']
    if set(bins)!=set(TARGETS) or not 0<=summary['files']<=summary['eligible']:
        raise ValueError('Wrong source coverage')
    volume=sum(n for x,n in bins['length'])
    axes={}
    for key,limit in TARGETS.items():
        rows=bins[key]
        total=sum(n for x,n in rows)
        if (any(type(x)!=int or type(n)!=int or x<0 or n<=0 for x,n in rows)
            or total>volume or (key!='parameters' and total!=volume)):
            raise ValueError('Invalid line weights')
        if total:
            axes[key]=sum(n*points(x,limit) for x,n in rows)/total
    if not 0<=summary['duplicateLines']<=volume:
        raise ValueError('Invalid duplication')
    if volume:
        axes['duplication']=100*(1-summary['duplicateLines']/volume)
    reasons=[]
    if not summary['eligible'] or summary['files']*100<summary['eligible']*95:
        reasons.append('Fewer than 95% of eligible files parsed')
    if summary['routines']<20:
        reasons.append('Fewer than 20 routines')
    if not volume or sum(n for _,n in bins['parameters'])*100<volume*95:
        reasons.append('Fewer than 95% of routine lines have known arity')
    return dict(score=None if reasons else round(sum(axes.values())/6,1),reasons=reasons,
                axes={k:round(v,1) for k,v in axes.items()},lines=volume,routines=summary['routines'])


def validate(key,row):
    if row['version']!=VERSION or row['product']!=key or row['source']!=COMPONENTS[key] or row['ranked'] is not False:
        raise ValueError('Unexpected source selection')
    stats=row['summary']
    if (score(stats)!=row['result'] or stats['eligible']!=stats['files']+len(row['rejected']) or
        stats['files']!=sum(row['languages'].values()) or not set(row['practices'])<=PRACTICES.keys()):
        raise ValueError('Incorrect quality record')
