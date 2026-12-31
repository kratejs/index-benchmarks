"""Run the additional tasks using the production web probe runner."""
import os
from pathlib import Path
import shutil
import sys
import run
from install import install
from pins import pins
targets = {
    'angular': '',
    'fresh':'',
    'gatsby': 'gatsby-source-filesystem@5.16.1 gatsby-transformer-remark@6.16.1 gatsby-plugin-sitemap@6.16.1',
    'solidstart': '',
    'tanstack-start': 'zod@4.6.7',
    'react-router': 'vite@8.4.6 @react-router/dev@8.5.5 @react-router/fs-routes@8.5.5 @react-router/node@8.5.5 typescript@6.0.3',
    'remix': '',
    'vite-react': 'typescript@6.0.3 @types/react@19.3.4 @types/react-dom@19.3.0 react-router@8.5.5',
}
run.OUT = Path(os.environ.get('CHECKS_OUT','journey-results.json')).resolve()
run.WORK = Path(os.environ.get('CHECKS_WORK','journey-fixtures')).resolve()
for name, extra in targets.items():
    if name not in ('fresh','vite-react'): pins[name] += ' playwright@1.66.1'
    pins[name] += ' '+extra

def main(tools):
    tools = tools or list(targets)
    if not set(tools).issubset(targets): raise ValueError(tools)
    staged = run.WORK/'.journey-tests'
    probes = staged/'probes'
    probes.mkdir(parents=True,exist_ok=True)
    for name in ['fixture.mjs','check.mjs']:
        shutil.copyfile(run.HERE/'probes'/name, probes/name)
    for tool in tools:
        root = run.WORK/tool
        if not (root/'node_modules').exists(): install(root,tool)
        for helper in ['host.mjs','client.mjs']:
            shutil.copyfile(run.HERE/'journeys'/helper,root/helper)
        shutil.copyfile(run.HERE/'journeys'/f'{tool}.mjs',probes/f'{tool}.mjs')
    run.HERE = staged
    run.main(tools)

if __name__ == '__main__': main(sys.argv[1:])
