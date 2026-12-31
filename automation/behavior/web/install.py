"""Prepare one isolated directory per target. Only setup needs network access."""
from pathlib import Path
import json
import os
import subprocess
import sys
from pins import pins

def deps(tool):
    return dict(item.rsplit('@', 1) for item in pins[tool].split())

def install(root, tool):
    packages = deps(tool)
    root.mkdir(parents=True,exist_ok=True)
    package = dict(name='feature-check-'+tool, version='1.0.0', private=True, dependencies=packages)
    if tool not in ('gatsby', 'krate', 'next-js'):
        package.update(type='module')
    manifest = root/'package.json'
    if manifest.exists() and json.loads(manifest.read_text()) != package:
        raise ValueError(f'Choose an empty working directory instead of {root}')
    manifest.write_text(json.dumps(package,indent=2)+'\n')
    subprocess.run(['npm','install','--prefix',str(root.resolve()),'--legacy-peer-deps',
                    '--no-fund','--no-audit'],cwd=root,check=True,timeout=450)
    if tool=='fresh':
        subprocess.run(['node_modules/.bin/deno','cache','--node-modules-dir=auto',
                        'jsr:@fresh/core@2.3.3'],cwd=root,check=True,
                       env={**os.environ,'DENO_DIR':str((root/'.deno').resolve())},timeout=180)

if __name__=='__main__':
    for tool in sys.argv[1:] or list(pins):
        install(Path.cwd()/tool, tool)
