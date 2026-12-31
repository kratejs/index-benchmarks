"""Use the same two-trial runner with a separate set of storefront fixtures."""
import os
from pathlib import Path
import shutil
import sys
import run
from install import install
from pins import pins, react
targets = {
    'krate': '',
    'astro': f'@astrojs/react@7.1.11 {react} oxc-transform-react@0.156.0',
    'next-js': '',
    'qwik-city': '',
    'nuxt': '',
    'sveltekit': '',
}
run.OUT = Path(os.environ.get('CHECKS_OUT','store-results.json')).resolve()
run.WORK = Path(os.environ.get('CHECKS_WORK', 'store-fixtures')).resolve()
for name, extra in targets.items():
    pins[name] += ' playwright@1.66.1 ' + extra

def main(tools):
    tools = tools or list(targets)
    if not set(tools).issubset(targets): raise ValueError(tools)
    staged = run.WORK/'.store-tests'
    probes = staged/'probes'
    probes.mkdir(parents=True,exist_ok=True)
    for name in ['fixture.mjs','check.mjs']:
        shutil.copyfile(run.HERE/'probes'/name, probes/name)
    for tool in tools:
        root = run.WORK/tool
        if not (root/'node_modules').exists(): install(root,tool)
        for helper in ['browser.mjs','forms.mjs']:
            shutil.copyfile(run.HERE/'store'/helper,root/helper)
        shutil.copyfile(run.HERE/'store'/f'{tool}.mjs',probes/f'{tool}.mjs')
    run.HERE = staged
    run.main(tools)

if __name__ == '__main__': main(sys.argv[1:])
