"""Single client, verified JSON responses, stable process tree and process CPU clocks."""
from contextlib import contextmanager
import ctypes
import hashlib
import http.client
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import tempfile
import time
import traceback
import psutil
from common import ROOT,collect
from servers import adapter,standalone

ROSTER=[t['id'] for t in json.loads((ROOT/'data/roster.json').read_text())['tools'] if 'server' in t['tabs']]
WARM=256
COUNT=1024
HEADERS={'Accept-Encoding':'identity','Accept':'application/json','Cache-Control':'no-cache'}
LIBC=ctypes.CDLL(None)
BASE=Path.cwd()/'records'


def expected(n):
    i=(n*137+19)%1000
    if n%16==15:
        return ['bad','-1','1000','invalid'][(n//16)%4],400,b'{"error":"Invalid record"}'
    data=dict(id=i,label='Record '+str(i),group=i%7)
    return str(i),200,json.dumps(data,separators=(',',':')).encode()


def cpu_ns(pid):
    clock=ctypes.c_int()
    if LIBC.clock_getcpuclockid(pid,ctypes.byref(clock))!=0:
        raise RuntimeError('No process CPU clock')
    return time.clock_gettime_ns(clock.value)


@contextmanager
def launch(app):
    with socket.socket() as probe:
        probe.bind(('127.0.0.1',0))
        port=probe.getsockname()[1]
    with tempfile.TemporaryFile() as log:
        server=subprocess.Popen(app.serve(port),env=app.env,cwd=app.root,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        try:
            for _ in range(600):
                if server.poll() is not None:raise RuntimeError('Server exited')
                try:
                    with socket.create_connection(('127.0.0.1',port),timeout=.25):pass
                    break
                except OSError:
                    time.sleep(.05)
            else:raise RuntimeError('No listening socket')
            yield psutil.Process(server.pid),port
        except BaseException:
            log.seek(0)
            print(log.read().decode('utf-8','replace')[-1000:],flush=True)
            raise
        finally:
            try:
                os.killpg(server.pid,signal.SIGTERM)
                server.wait(timeout=2)
            except subprocess.TimeoutExpired:
                os.killpg(server.pid,signal.SIGKILL)
                server.wait()
            except ProcessLookupError:pass


def validate_response(key,expected_status,expected_body,response,body):
    if (response.status!=expected_status or body!=expected_body
        or response.getheader('Content-Type','').split(';')[0].strip().lower()!='application/json'
        or response.getheader('Content-Encoding','identity').lower()!='identity'):
        raise ValueError((key,response.status,body[:120],response.getheaders()[:6]))


def sample(app,block):
    plan=[expected(i+block*COUNT) for i in range(-WARM,COUNT)]
    digest=hashlib.sha256()
    samples=[]
    with launch(app) as (server,port):
        client=http.client.HTTPConnection('127.0.0.1',port,timeout=5)
        try:
            client.connect()
            initial=client.sock
            def read(row):
                key,status,body=row
                t=time.perf_counter_ns()
                client.request('GET','/records/'+key,headers=HEADERS)
                response=client.getresponse()
                got=response.read()
                elapsed=time.perf_counter_ns()-t
                validate_response(key,status,body,response,got)
                if client.sock is not initial:raise ValueError('No connection reuse')
                return elapsed,got
            for row in plan[:WARM]:read(row)
            time.sleep(.1)
            procs=[server]+server.children(recursive=True)
            ids=sorted(p.pid for p in procs)
            rss=sum(p.memory_info().rss for p in procs)
            before=sum(cpu_ns(i) for i in ids)
            began=time.perf_counter_ns()
            for row in plan[WARM:]:
                ns,body=read(row)
                digest.update(body)
                samples.append(ns)
            interval=time.perf_counter_ns()-began
            used=sum(cpu_ns(i) for i in ids)-before
            if sorted(p.pid for p in [server]+server.children(recursive=True))!=ids:
                raise RuntimeError('Process set changed during CPU measurement')
        finally:
            client.close()
    metrics=dict(request_p95_ms=sorted(samples)[(95*COUNT+99)//100-1]/1e6,
                 requests_per_second=COUNT*1e9/interval,idle_rss_mib=rss/1048576,
                 cpu_ms_per_response=used/1e6/COUNT)
    return metrics,dict(responses=COUNT,invalid=COUNT//16,body_sha256=digest.hexdigest(),
                        request_ns=samples,interval_ns=interval,cpu_ns=used,processes=len(ids),
                        rss_bytes=rss,reused=True)


def main(key):
    apps={}
    if key in ('all','js'):apps.update(standalone.js(BASE))
    if key in ('all','compiled'):apps.update(standalone.compiled(BASE))
    if key not in ('js','compiled'):
        group=adapter.TOOLS if key=='all' else adapter.TOOLS[int(key)::3]
        for tool in group:
            print('Preparing',tool,flush=True)
            apps[tool]=adapter.prepare(tool,BASE)
    def run(tool,n):
        print('Checking',tool,n,flush=True)
        return sample(apps[tool],n)
    if key=='all':
        collect('api',{k:a.version for k,a in apps.items()},run,
                dict(node=subprocess.check_output(['node','-v'],text=True).strip(),
                     count=COUNT,warmup=WARM,headers=HEADERS,concurrency=1),ids=ROSTER)
    else:
        failed=[]
        for tool in apps:
            try:run(tool,0)
            except Exception:
                traceback.print_exc()
                failed.append(tool)
        dest=Path(os.environ['OUT'])
        dest.mkdir(exist_ok=True,parents=True)
        (dest/'check.json').write_text(json.dumps(dict(tools=list(apps),failed=failed)))
        if failed: raise RuntimeError(failed)


if __name__=='__main__':
    main(sys.argv[1])
