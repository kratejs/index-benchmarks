"""One production edit and one verified browser session per tool and round."""
from contextlib import contextmanager
from pathlib import Path
import hashlib
import json
import os
import signal
import socket
import statistics
import subprocess
import sys
import tempfile
import time
import traceback
from playwright.sync_api import sync_playwright
from common import collect, recorded_process, ROOT
from web import adapter, static

TOOLS=[p['id'] for p in json.loads((ROOT/'data/roster.json').read_text())['tools'] if 'tooling' in p['tabs']]
EXPECTED=[f'Product {n:03d}' for n in range(100)]
STEPS=['Product 04','Product 042','','PRODUCT 08','zzz','']
COUNTS=[sum(q.lower() in row.lower() for row in EXPECTED) for q in STEPS]
PROBE="""(() => {
  const afterFrames = fn => requestAnimationFrame(() => requestAnimationFrame(fn));
  const audit = window.__catalogue = { view: null, actions: [] };
  let painted = false;
  const observe = new MutationObserver(() => {
    if (!painted && document.querySelectorAll('#results li').length === 100) {
      painted = true;
      observe.disconnect();
      afterFrames(() => audit.view = performance.now());
    }
  });
  observe.observe(document, {childList:true,subtree:true});
  addEventListener('input', event => {
    if (event.target.id !== 'query') return;
    const start = performance.now();
    const q = event.target.value.toLowerCase();
    const want = window.expectedRows.filter(x => x.toLowerCase().includes(q));
    const match = () => {
      const rows = [...document.querySelectorAll('#results li')];
      if (rows.length === want.length && rows.every((row,i) => row.textContent.trim() === want[i])) {
        afterFrames(() => audit.actions.push(performance.now()-start));
      } else if (performance.now()-start < 8500) requestAnimationFrame(match);
    };
    queueMicrotask(match);
  }, true);
})();"""


@contextmanager
def serve(app):
    with socket.socket() as probe:
        probe.bind(('127.0.0.1',0))
        port=probe.getsockname()[1]
    with tempfile.TemporaryFile() as log:
        proc=subprocess.Popen(app.serve(port),env=app.env,cwd=app.root,
                              stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        try:
            deadline=time.monotonic()+35
            while proc.poll() is None and time.monotonic()<deadline:
                try:
                    with socket.create_connection(('127.0.0.1',port),timeout=.2):pass
                    break
                except OSError:
                    time.sleep(.05)
            else:
                raise RuntimeError('No listening server')
            yield f'http://127.0.0.1:{port}/'
        except BaseException:
            log.seek(0)
            print(log.read().decode('utf-8','replace')[-1300:])
            raise
        finally:
            try:
                os.killpg(proc.pid,signal.SIGTERM)
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid,signal.SIGKILL)
                proc.wait()
            except ProcessLookupError:
                pass


def exercise(browser,url,n):
    context=browser.new_context(viewport={'width':1280,'height':800},device_scale_factor=1,
                                locale='en-US',timezone_id='UTC',service_workers='block')
    try:
        page=context.new_page()
        page.set_default_timeout(12000)
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)[:220]))
        page.on('response',lambda r:errors.append([r.status,r.url]) if r.status>=400 else None)
        page.on('request',lambda r:errors.append(r.url) if r.url.startswith('http') and not r.url.startswith(url) else None)
        page.add_init_script(script='window.expectedRows='+json.dumps(EXPECTED)+';'+PROBE)
        session=context.new_cdp_session(page)
        response=page.goto(url,wait_until='load')
        if response.status!=200: raise ValueError(response.status)
        page.wait_for_function('window.__catalogue.view>0')
        page.wait_for_load_state('networkidle')
        heading=page.locator('h1').inner_text().strip()
        edited=page.locator('#results').get_attribute('data-round')
        rows=page.locator('#results li').all_text_contents()
        if heading!='Web catalogue' or edited!=str(n) or [x.strip() for x in rows]!=EXPECTED:
            raise ValueError((heading,edited,n,rows[:3],len(rows)))
        counts=[]
        for i,query in enumerate(STEPS,1):
            page.locator('#query').fill(query)
            page.wait_for_function('n => window.__catalogue.actions.length===n',arg=i)
            counts.append(page.locator('#results li').count())
        if counts!=COUNTS or errors:raise ValueError((counts,COUNTS,errors))
        info=page.evaluate("""() => {
            const items = [...performance.getEntriesByType('navigation'),...performance.getEntriesByType('resource')]
              .filter(x => x.name.startsWith(location.origin+'/') && x.transferSize>0);
            return { ...window.__catalogue, requests:items.length, bytes:items.reduce((n,x)=>n+x.transferSize,0) };
        }""")
        session.send('HeapProfiler.collectGarbage')
        used=session.send('Runtime.getHeapUsage')['usedSize']
        metrics=dict(first_view_ms=info['view'],input_ms=statistics.median(info['actions']),
                     total_transfer_kib=info['bytes']/1024,heap_mib=used/1048576)
        return metrics,dict(round=edited,products=len(rows),counts=counts,actions_ms=info['actions'],
                            requests=info['requests'],bytes=info['bytes'],heap_bytes=used,errors=errors)
    finally:
        context.close()


def main(key):
    ids=TOOLS
    if key!='all':
        ids=TOOLS[int(key)::4]
    base=Path.cwd()/'catalogue-apps'
    apps={}
    for tool in ids:
        print('Preparing',tool,flush=True)
        apps[tool]=(static if tool in static.GENERATORS else adapter).prepare(tool,base)
    with sync_playwright() as p:
        browser=p.chromium.launch()
        def run(tool,n):
            print('Checking',tool,n,flush=True)
            app=apps[tool]
            app.edit(n)
            elapsed,peak,_=recorded_process(app.build,cwd=app.root,env=app.env,limit=240,quiet=True)
            with serve(app) as url:
                metrics,checks=exercise(browser,url,n)
            return dict(rebuild_ms=elapsed,peak_rss_mib=peak,**metrics),checks
        if key!='all':
            failures=[]
            for name in apps:
                try:
                    for n in (0,1):run(name,n)
                except Exception:
                    traceback.print_exc()
                    failures.append(name)
            output=Path(os.environ['OUT'])
            output.mkdir(exist_ok=True,parents=True)
            (output/'check.json').write_text(json.dumps(dict(tools=ids,failed=failures)))
            if failures: raise RuntimeError(failures)
        else:
            collect('catalogue',{tool:app.version for tool,app in apps.items()},run,
                    dict(browser=browser.version,node=subprocess.check_output(['node','-v'],text=True).strip(),
                         queries=STEPS,counts=COUNTS,viewport=[1280,800],products=100,
                         hosts={t:'static' if a.static else 'server' for t,a in apps.items()}))
        browser.close()


if __name__=='__main__':
    main(sys.argv[1])
