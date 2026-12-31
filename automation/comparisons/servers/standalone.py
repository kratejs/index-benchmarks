"""Fit the published reference servers to a parent-selected loopback port."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from .adapter import Server
from common import ROOT

ORIGINAL=ROOT/'automation/server'
SUPPORT=ROOT/'automation/behavior/services'
FRAMEWORKS=['express','fastify','hono','elysia']
COMPILED=['axum','actix-web','gin','go-net-http']


def exec_setup(root,*cmd,env=None):
    subprocess.run(list(cmd),cwd=root,env=env,check=True,timeout=1000)


def js(base):
    root=base/'js-fixtures'
    root.mkdir(parents=True)
    for filename in ('package.json','package-lock.json'):
        shutil.copy2(ORIGINAL/filename,root/filename)
    exec_setup(root,'npm','ci','--prefix',root,'--ignore-scripts','--no-fund','--no-audit')
    env=dict(os.environ,NODE_ENV='production')
    codes=(ORIGINAL/'fixture.mjs').read_text().replace('port=0','port=Number(process.argv[3])')
    (root/'launch.mjs').write_text(codes.replace('process.send(','console.log('))
    versions=json.loads((root/'package.json').read_text())['dependencies']
    servers={t:Server(root,env,versions[t],['node','launch.mjs',t,'__PORT__']) for t in FRAMEWORKS[:-1]}
    elysia=base/'bun-fixture'
    elysia.mkdir()
    for filename in ('package.json','package-lock.json'):
        shutil.copy2(SUPPORT/filename,elysia/filename)
    exec_setup(elysia,'npm','ci','--prefix',elysia,'--legacy-peer-deps','--ignore-scripts','--no-fund','--no-audit')
    exec_setup(elysia,sys.executable,'-B',SUPPORT/'install.py',elysia/'tools','js')
    (elysia/'launch.mjs').write_text("""import { Elysia } from 'elysia';
const record = """+codes.split('function record',1)[1].split('function ready',1)[0].replace('(key){','(key)=>{')+""";
new Elysia().get('/records/:key',({params,set})=>{
  const [status,payload]=record(params.key);
  set.status=status;
  return payload;
}).listen({hostname:'127.0.0.1',port:Number(process.argv[2])});
""")
    servers['elysia']=Server(elysia,env,'1.4.34 / Bun 1.5.0',['./tools/bun','launch.mjs','__PORT__'])
    return servers


def compiled(base):
    root=base/'compiled'
    shutil.copytree(ORIGINAL/'compiled',root)
    for file in (root/'src/bin').glob('*.rs'):
        source=file.read_text()
        if source.count('"127.0.0.1:0"')!=1: raise ValueError('Unexpected bind address')
        file.write_text(source.replace('"127.0.0.1:0"','format!("127.0.0.1:{}",std::env::args().nth(1).unwrap())'))
    file=root/'main.go'
    file.write_text(file.read_text().replace('"127.0.0.1:0"','"127.0.0.1:"+os.Args[2]'))
    exec_setup(root,sys.executable,'-B',SUPPORT/'install.py',root/'tools','compiled')
    go=root/'tools/go/bin/go'
    env=dict(os.environ,GOTOOLCHAIN='local',GOMAXPROCS='1',GOTELEMETRY='off')
    exec_setup(root,go,'build','-mod=readonly','-o','records','.',env=dict(env,GOMAXPROCS='3'))
    exec_setup(root,go,'mod','verify',env=env)
    exec_setup(root,'cargo','build','--release','--locked','-j3')
    versions={'axum':'0.8.9','actix-web':'4.25.2','gin':'1.13.0 / Go 1.26.12','go-net-http':'1.26.12'}
    return {tool:Server(root,env,versions[tool],
                        (['./records',tool] if tool in ['gin','go-net-http'] else ['./target/release/'+tool])
                        +['__PORT__']) for tool in versions}
