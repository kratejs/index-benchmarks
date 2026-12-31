"""Exercise Qt WebEngine with a loopback server and an ephemeral profile in a virtual X11 session."""
from pathlib import Path
import http.server
import json
import os
import subprocess
import sys
import tempfile
import threading
import time

if sys.platform!='linux' or os.environ.get('GITHUB_ACTIONS')!='true':
    raise RuntimeError('GUI launch reserved for isolated Linux CI')
cases={
 'Remote web content':'Navigate to a loopback HTTP origin and inspect its DOM. External requests are blocked.',
 'Process isolation':'Check that the rendered page has a positive process ID distinct from the Qt GUI process.',
 'Host process messaging':'Call a Qt WebChannel slot from JavaScript after loading the page and inspect the argument received.',
 'Page zoom':'Set a 2× page zoom and check that the CSS viewport width halves.',
 'Find in page':'Search for a word and inspect the number of matches Qt reports.',
 'Cookie management':'Receive a cookie from the loopback server, delete it through the WebEngine cookie store and check the document no longer sees it.',
 'Downloads':'Accept a WebEngine download from loopback, set its destination and inspect the written bytes.'
}

def run():
    from PySide6.QtCore import Qt, QUrl, QFile, QIODevice, QObject, Slot, qVersion
    from PySide6.QtWebEngineCore import QWebEnginePage,QWebEngineProfile,QWebEngineUrlRequestInterceptor
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWebChannel import QWebChannel
    from PySide6.QtWidgets import QApplication
    app=QApplication(['test'])
    if qVersion()!='6.12.1':raise RuntimeError('wrong Qt version')
    def wait(condition,seconds=6):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            app.processEvents()
            if condition(): return True
            time.sleep(.015)
        return False
    class LocalOnly(QWebEngineUrlRequestInterceptor):
        def interceptRequest(self,info):
            url=info.requestUrl()
            if url.scheme()=='http' and url.host()=='127.0.0.1' and url.port()==server.server_port: return
            if url.scheme() not in ('data','qrc','about','blob'): info.block(True)
    bridge=QFile(':/qtwebchannel/qwebchannel.js')
    if not bridge.open(QIODevice.ReadOnly): raise RuntimeError('missing Qt WebChannel script')
    bridge_js=bytes(bridge.readAll())
    bridge.close()
    class Server(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            if self.path=='/file':
                self.send_header('Content-Type','application/octet-stream')
                self.send_header('Content-Disposition','attachment; filename="fixture.txt"')
                body=b'local download'
            elif self.path=='/bridge.js':
                body=bridge_js
                self.send_header('Content-Type','application/javascript')
            elif self.path=='/':
                body=b"""<!doctype html><title>Fixture</title>
                <output id="field">21</output>
                <p>Orchard orchard orchard</p>
                <script src="/bridge.js"></script>
                <script>new QWebChannel(qt.webChannelTransport,function(channel){
                channel.objects.client.report(2*Number(document.getElementById('field').value));});</script>"""
                self.send_header('Content-Type','text/html')
                self.send_header('Set-Cookie','sample=present; Path=/')
            else:
                body=b''
            self.send_header('Content-Length',str(len(body)))
            self.end_headers()
            self.wfile.write(body)
    class Client(QObject):
        answer=0
        @Slot(int)
        def report(self,value):self.answer=value
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Server)
    thread=threading.Thread(target=server.serve_forever,daemon=True)
    thread.start()
    url='http://127.0.0.1:'+str(server.server_port)
    profile=QWebEngineProfile(app)
    interceptor=LocalOnly(profile)
    profile.setUrlRequestInterceptor(interceptor)
    view=QWebEngineView()
    page=QWebEnginePage(profile,view)
    view.setPage(page)
    view.resize(640,380)
    channel=QWebChannel(page)
    client=Client(channel)
    channel.registerObject('client',client)
    page.setWebChannel(channel)
    loaded=[]
    page.loadFinished.connect(loaded.append)
    def js(code):
        result=[]
        page.runJavaScript(code,result.append)
        wait(lambda:len(result)>0)
        return result[0] if result else None
    cookies=[]
    store=profile.cookieStore()
    store.cookieAdded.connect(lambda c:cookies.append(c) if bytes(c.name())==b'sample' else None)
    view.show()
    page.load(QUrl(url+'/'))
    wait(lambda:len(loaded)>0,12)
    results={}
    results['Remote web content']=bool(loaded and loaded[0] and js('document.title')=='Fixture')
    results['Process isolation']=page.renderProcessPid()>0 and page.renderProcessPid()!=os.getpid()
    results['Host process messaging']=wait(lambda:client.answer==42)
    before=js('window.innerWidth')
    page.setZoomFactor(2.)
    wait(lambda:False,.35)
    after=js('window.innerWidth')
    results['Page zoom']=bool(before and after and before>100 and abs(before-2*after)<=2)
    hits=[]
    page.findTextFinished.connect(lambda r:hits.append(r.numberOfMatches()))
    page.findText('orchard')
    results['Find in page']=wait(lambda:3 in hits)
    seen=js('document.cookie')=='sample=present'
    if cookies:store.deleteCookie(cookies[0],QUrl(url+'/'))
    wait(lambda:False,.35)
    results['Cookie management']=seen and bool(cookies) and js('document.cookie')==''
    file=Path.cwd()/'fixture.txt'
    def save(request):
        request.setDownloadDirectory(str(file.parent))
        request.setDownloadFileName(file.name)
        request.accept()
    profile.downloadRequested.connect(save)
    page.download(QUrl(url+'/file'))
    results['Downloads']=wait(lambda:file.exists() and file.read_bytes()==b'local download')
    server.shutdown()
    view.close()
    view.deleteLater()
    app.processEvents()
    Path('trial.json').write_text(json.dumps(results))

if __name__=='__main__':
    if '--trial' in sys.argv:
        run()
    else:
        rows={name:dict(id='qt',track='native',name=name,version='6.12.1',scenario='Qt WebEngine on Xvfb. '+scope,expected='true',actual=[]) for name,scope in cases.items()}
        for i in (1,2):
            with tempfile.TemporaryDirectory() as src:
                env=dict(os.environ,HOME=src,XDG_CONFIG_HOME=src+'/config',XDG_CACHE_HOME=src+'/cache',XDG_DATA_HOME=src+'/data',
                         QTWEBENGINE_CHROMIUM_FLAGS='--disable-gpu --disable-background-networking --disable-component-update',
                         QT_QPA_PLATFORM='xcb',LIBGL_ALWAYS_SOFTWARE='1')
                p=subprocess.run(['timeout','80','xvfb-run','-a','dbus-run-session','--',sys.executable,Path(__file__).resolve(),'--trial'],cwd=src,env=env)
                output=Path(src)/'trial.json'
                values=json.loads(output.read_text()) if output.exists() else {}
                for name in cases:
                    result=values.get(name,'missing') if not p.returncode else f'exit {p.returncode}'
                    rows[name]['actual'].append(str(result).lower())
        Path(os.environ['CHECKS_OUT']).write_text(json.dumps(list(rows.values()),indent=2)+'\n')
