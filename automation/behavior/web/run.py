"""Run two fresh local trials and report their separate observations."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from install import deps, install
from pins import pins

HERE = Path(__file__).resolve().parent
WORK = Path(os.environ.get('CHECKS_WORK', Path.cwd()/'web-fixtures')).resolve()
OUT = Path(os.environ.get('CHECKS_OUT', 'web-results.json')).resolve()

def run(tool):
    root = WORK/tool
    packages = deps(tool)
    if not (root/'node_modules').exists():
        install(root, tool)
    for name, version in packages.items():
        actual = json.loads((root/'node_modules'/name/'package.json').read_text())['version']
        if actual != version:
            raise ValueError(f'{tool} needs {name}@{version}, found {actual}')
    version = '2.3.3' if tool=='fresh' else next(iter(packages.values()))
    shutil.copyfile(HERE/'probes/check.mjs',root/'check.mjs')
    shutil.copyfile(HERE/f'probes/{tool}.mjs',root/'probe.mjs')
    shutil.copyfile(HERE/'probes/fixture.mjs',root/'fixture.mjs')
    env = {**os.environ, 'DENO_DIR':str(root/'.deno'), 'CI':'1',
           'NEXT_TELEMETRY_DISABLED':'1','NUXT_TELEMETRY_DISABLED':'1',
           'GATSBY_TELEMETRY_DISABLED':'1','ASTRO_TELEMETRY_DISABLED':'1',
           'NG_CLI_ANALYTICS':'false', 'NO_UPDATE_NOTIFIER':'1'}
    command = ['node','probe.mjs']
    if tool=='fresh':
        command = ['node_modules/.bin/deno','run','--cached-only','--node-modules-dir=auto',
                   '--allow-read=.', '--allow-env', 'probe.mjs']
    observations = {}
    for trial in range(2):
        print(f'{tool} {version} trial {trial+1}',file=sys.stderr,flush=True)
        proc = subprocess.run(command,cwd=root,env=env,stdout=subprocess.PIPE,text=True,timeout=240)
        if proc.returncode:
            print(proc.stdout[-2800:],file=sys.stderr)
            proc.check_returncode()
        seen = set()
        for line in proc.stdout.splitlines():
            if not line.startswith('CHECK '):continue
            row = json.loads(line[6:])
            sample = row.pop('observed')
            key = (row['track'],row['name'])
            if key in seen:raise ValueError(f'{tool} duplicate {key}')
            seen.add(key)
            if trial==0:
                observations[key] = dict(id=tool,version=version,**row,actual=[])
            if key not in observations or any(observations[key][k]!=v for k,v in row.items()):
                raise ValueError(f'{tool} inconsistent trial {key}')
            observations[key]['actual'].append(sample)
        if not seen or seen!=set(observations):
            raise ValueError(f'{tool} missing trial data')
    return list(observations.values())

def main(tools):
    rows = []
    errors = []
    for tool in tools:
        try:
            rows.extend(run(tool))
        except Exception as exc:
            print(f'{tool} failed: {exc}',file=sys.stderr)
            errors.append(tool)
    OUT.parent.mkdir(parents=True,exist_ok=True)
    OUT.write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n')
    failures = [r for r in rows if r['actual']!=[r['expected']]*2]
    for r in failures: print(r,file=sys.stderr)
    print(len(rows),'checks,',len(failures),'mismatches,',len(errors),'incomplete fixtures')
    if failures or errors: raise SystemExit(1)

if __name__=='__main__':
    main(sys.argv[1:] or list(pins))
