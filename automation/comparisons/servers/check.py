"""Check response bytes over one reused connection. No performance measurements."""
from __future__ import annotations
import http.client
import json
import socket
import subprocess
import sys
import time
from pathlib import Path
if __package__:
    from .adapter import prepare, TOOLS
else:
    from adapter import prepare, TOOLS

CASES=[
    ('bad',None),('-1',None),('1000',None),('invalid',None),
    ('0',0),('1',1),('7',7),('42',42),('999',999),('500',500),
    ('1.5',None),('123x',None),('42',42),('Infinity',None),
    ('1e2',100),('0x10',16),('0007',7),('7.0',7),('-0',0),('0',0)
]

def check(port):
    conn=http.client.HTTPConnection('127.0.0.1',port,timeout=10)
    previous=None
    try:
        for key,value in CASES:
            conn.request('GET','/records/'+key,headers={'Accept-Encoding':'identity'})
            if previous is not None and conn.sock is not previous:
                raise ValueError('Connection changed between record requests')
            previous=conn.sock
            response=conn.getresponse()
            body=response.read()
            valid=value is not None
            status=200 if valid else 400
            data=({'id':value,'label':f'Record {value}','group':value%7}
                  if valid else {'error':'Invalid record'})
            expected=json.dumps(data,separators=(',',':')).encode('utf-8')
            media=response.getheader('content-type','').partition(';')[0].strip().lower()
            if response.status!=status or media!='application/json' or body!=expected:
                raise ValueError((key,status,expected,response.status,media,body[:200]))
            if response.getheader('content-encoding','identity').lower()!='identity':
                raise ValueError((key,'encoded payload'))
            if 'no-store' not in response.getheader('cache-control','').lower():
                raise ValueError((key,'missing no-store',response.getheaders()))
    finally:
        conn.close()

def run(app):
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port=sock.getsockname()[1]
    server=subprocess.Popen(app.serve(port),cwd=app.root,env=app.env)
    try:
        for i in range(250):
            if server.poll() is not None: raise RuntimeError('Server exited unexpectedly')
            try:
                with socket.create_connection(('127.0.0.1',port),timeout=.25): pass
                break
            except OSError:
                if i==249: raise
                time.sleep(.1)
        check(port)
        if server.poll() is not None: raise RuntimeError('Server exited during check')
    finally:
        if server.poll() is None:
            server.terminate()
            try: server.wait(6)
            except subprocess.TimeoutExpired: server.kill();server.wait()

if __name__=='__main__':
    for name in sys.argv[1:] or TOOLS:
        app=prepare(name,Path('record-fixtures'))
        run(app)
        print(name,app.version,len(CASES),'matching JSON responses')
