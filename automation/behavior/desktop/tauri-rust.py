"""Exercise Tauri commands and plugins under MockRuntime, with fresh application state on each invocation."""
import sqlite3
import json
import os
from pathlib import Path
import subprocess
import tempfile
with tempfile.TemporaryDirectory() as temp:
    root=Path(temp).resolve()
    target=Path(os.environ.get('CARGO_TARGET_DIR',root/'target')).resolve()
    manifest=Path(__file__).with_name('tauri-rust')/'Cargo.toml'
    subprocess.run(['cargo','build','--locked','--manifest-path',manifest,'-j3'],env=dict(os.environ,CARGO_TARGET_DIR=str(target),CARGO_PROFILE_DEV_DEBUG='0',CARGO_INCREMENTAL='0'),check=True)
    rows={}
    for n in (1,2):
        dir=root/str(n)
        dir.mkdir()
        env=dict(os.environ,HOME=str(dir),XDG_CONFIG_HOME=str(dir/'config'),XDG_DATA_HOME=str(dir/'data'),XDG_CACHE_HOME=str(dir/'cache'))
        p=subprocess.run([target/'debug/index-tauri-commands'],env=env,cwd=dir,timeout=30)
        path=dir/'out.json'
        if not path.exists():
            raise RuntimeError('Tauri checks did not produce results')
        result=json.loads(path.read_text())
        databases=list(dir.rglob('sample.db'))
        sql_ok=False
        if len(databases)==1:
            with sqlite3.connect(databases[0].as_uri()+'?mode=ro',uri=True) as con:
                sql_ok=con.execute('SELECT name FROM sample').fetchall()==[('receipt',)]
        result['SQLite client']=('Preload a temporary SQLite database through SQL plugin 2.7.0 and run a migration. Independently verify the stored row.',sql_ok)
        for name,(scenario,passed) in result.items():
            row=rows.setdefault(name,dict(id='tauri',track='native',name=name,version='2.13.1',scenario='Tauri Rust MockRuntime without OS windows. '+scenario,expected='true',actual=[]))
            if name=='Child processes':
                child=json.loads((dir/'child.json').read_text())
                row['expected']='exit 0, stdout '+json.dumps('ok\n')
                row['actual'].append('exit '+str(child['code'])+', stdout '+json.dumps(child['stdout']))
            else:
                row['actual'].append(str(passed).lower() if p.returncode==0 else 'failed')
Path(os.environ['CHECKS_OUT']).write_text(json.dumps(list(rows.values()),indent=2)+'\n')
