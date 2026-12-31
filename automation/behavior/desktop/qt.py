"""Qt 6.12.1 through PySide6-Essentials. All rendering and input are isolated in the offscreen platform plugin."""
from pathlib import Path
import os, sys, json, tempfile
os.environ['QT_QPA_PLATFORM']='offscreen'
os.environ['QT_SCALE_FACTOR']='2'
from PySide6.QtCore import (qVersion,Qt,QTimer,QThread,QEventLoop,QFile,QSettings,QIODevice,QProcess,QUrl,QPropertyAnimation,QAbstractAnimation,QSize,QMimeData,QPoint)
from PySide6.QtWidgets import (QApplication,QMainWindow,QLineEdit,QDockWidget,QScrollArea,QWidget,QVBoxLayout,QLabel,QFileDialog)
from PySide6.QtGui import (QImage,QColor,QAccessible,QInputMethodEvent,QPainter,QPdfWriter,QDragEnterEvent,QDropEvent)
from PySide6.QtSql import QSqlDatabase,QSqlQuery
from PySide6.QtPrintSupport import QPrinter
from PySide6.QtTest import QTest
from PySide6.QtNetwork import QNetworkAccessManager,QNetworkRequest
import http.server,threading
app=QApplication(['verify'])
assert app.platformName()=='offscreen' and qVersion()=='6.12.1'
rows={}
def check(name,scenario,expected,actual):
    rows.setdefault(name,dict(id='qt',track='native',name=name,version=qVersion(),scenario='Qt offscreen via PySide6. '+scenario,expected=str(expected),actual=[]))['actual'].append(str(actual))
def trial(root):
    window=QMainWindow()
    edit=QLineEdit()
    edit.setAccessibleName('Title')
    window.setCentralWidget(edit)
    dock=QDockWidget('Tools')
    dock.setObjectName('tools')
    window.addDockWidget(Qt.LeftDockWidgetArea,dock)
    window.resize(440,270)
    window.show()
    win2=QWidget();win2.resize(200,120);win2.show()
    app.processEvents()
    check('Multiple windows','Show two independent top-level windows and count visible windows.',2,sum(w.isVisible() for w in app.topLevelWidgets()))
    window.resize(420,260);app.processEvents()
    check('Window management','Resize a visible window and read its logical size.', '420x260', f'{window.width()}x{window.height()}')
    saved=window.saveState()
    window.addDockWidget(Qt.RightDockWidgetArea,dock)
    moved=window.dockWidgetArea(dock)==Qt.RightDockWidgetArea
    restored=window.restoreState(saved)
    check('Window state restore','Move a dock panel and restore its saved position.',True,moved and restored and window.dockWidgetArea(dock)==Qt.LeftDockWidgetArea)
    window.activateWindow();edit.setFocus();app.processEvents()
    check('Focus management','Activate the first window and focus its text editor.',True,app.focusWidget() is edit)
    QTest.keyClicks(edit,'abc')
    QTest.keyClick(edit,Qt.Key_Backspace)
    check('Keyboard events','Type abc into a line edit and send Backspace with QTest.','ab',edit.text())
    QTest.keyClick(edit,Qt.Key_A,Qt.ControlModifier)
    edit.selectAll()
    QTest.keyClicks(edit,'box')
    check('UI testing','Replace selected text through simulated Qt Test keystrokes.','box',edit.text())
    e=QInputMethodEvent('é',[])
    QApplication.sendEvent(edit,e)
    commit=QInputMethodEvent();commit.setCommitString('é')
    QApplication.sendEvent(edit,commit)
    check('IME composition','Dispatch synthetic preedit and commit events to the editor. This does not exercise an OS input method.','boxé',edit.text())
    iface=QAccessible.queryAccessibleInterface(edit)
    check('Accessible roles','Read the accessible role and name of a labelled line editor.','EditableText:Title',f'{iface.role().name}:{iface.text(QAccessible.Name)}')
    image=window.grab()
    check('High DPI','Render a 420-pixel logical window at a configured scale of two.', '840:2',f'{image.width()}:{image.devicePixelRatio():g}')
    check('Display information','Read the dimensions of the virtual screen and its scaled pixel ratio.',True,app.primaryScreen().size().isValid() and app.primaryScreen().devicePixelRatio()==2)
    sample=QImage(32,16,QImage.Format_ARGB32);sample.fill(QColor('#22AA55'))
    sample.save(str(root/'image.png'));loaded=QImage(str(root/'image.png'))
    check('Images','Save a coloured QImage as PNG and reload a pixel.','#22aa55',loaded.pixelColor(5,5).name())
    sample=QWidget();sample.resize(100,80);sample.setStyleSheet('background:#22aa55');sample.show();app.processEvents()
    capture=app.primaryScreen().grabWindow(int(sample.winId()))
    check('Screenshot automation','Capture an isolated offscreen window through QScreen.grabWindow and inspect its colour.','#22aa55',capture.toImage().pixelColor(20,20).name() if not capture.isNull() else 'empty capture')
    scroller=QScrollArea();large=QWidget();large.resize(800,700);scroller.setWidget(large);scroller.resize(150,160);scroller.show()
    app.processEvents();scroller.verticalScrollBar().setValue(101)
    check('Scroll views','Scroll a child widget down by 101 logical pixels.',-101,large.y())
    animation=QPropertyAnimation(scroller.verticalScrollBar(),b'value')
    animation.setStartValue(0);animation.setEndValue(100);animation.setDuration(100)
    animation.start();animation.pause();animation.setCurrentTime(50)
    check('Animation','Advance a property animation halfway through its 0 to 100 range.',50,scroller.verticalScrollBar().value())
    edit.clear()
    mime=QMimeData();mime.setText('moved')
    pos=QPoint(3,4)
    enter=QDragEnterEvent(pos, Qt.CopyAction,mime,Qt.LeftButton,Qt.NoModifier)
    drop=QDropEvent(pos,Qt.CopyAction,mime,Qt.LeftButton,Qt.NoModifier)
    QApplication.sendEvent(edit,enter);QApplication.sendEvent(edit,drop)
    check('Drag and drop','Send synthetic drag-enter and drop events carrying MIME text to a Qt text field.','moved',edit.text())
    cb=app.clipboard();cb.setText('mock clipboard')
    check('Clipboard access','Round-trip text through the offscreen platform clipboard. The OS clipboard is outside this test.','mock clipboard',cb.text())
    dialog=QFileDialog();dialog.setOption(QFileDialog.DontUseNativeDialog,True);dialog.setDirectory(str(root));dialog.selectFile('image.png')
    check('File dialogs','Select an image in an offscreen Qt file dialog without a platform picker.','image.png',Path(dialog.selectedFiles()[0]).name)
    settings_path=str(root/'test.ini')
    s=QSettings(settings_path,QSettings.IniFormat);s.setValue('view/theme','blue');s.sync();del s
    check('Persistent settings','Write a setting to an INI file and read it from a new QSettings instance.','blue',QSettings(settings_path,QSettings.IniFormat).value('view/theme'))
    f=QFile(str(root/'demo.txt'));f.open(QIODevice.WriteOnly);f.write(b'payload');f.close();f.open(QIODevice.ReadOnly)
    check('File system API','Write and reopen a temporary file using QFile.','payload',bytes(f.readAll()).decode());f.close()
    db=QSqlDatabase.addDatabase('QSQLITE','test')
    db.setDatabaseName(':memory:');db.open()
    query=QSqlQuery(db);query.exec('CREATE TABLE t(i INT)');query.exec('INSERT INTO t VALUES(10),(32)');query.exec('SELECT sum(i) FROM t');query.next()
    check('SQLite client','Create an in-memory table, insert two numbers and select their sum.',42,query.value(0))
    del query;db.close();del db;QSqlDatabase.removeDatabase('test')
    for label in ['PDF export','Printing']:
        dest=root/(label+'.pdf')
        if label=='PDF export':
            device=QPdfWriter(str(dest));method='QPdfWriter'
        else:
            device=QPrinter();device.setOutputFormat(QPrinter.PdfFormat);device.setOutputFileName(str(dest));method='QPrinter in PDF mode'
        painter=QPainter(device);painter.drawText(2,80,'Page One');device.newPage();painter.drawText(2,80,'Page Two');painter.end();del device
        data=dest.read_bytes()
        import re
        check(label,'Draw to '+method+' and count page objects in the file. No physical printer is involved.','PDF:2',('PDF' if data.startswith(b'%PDF-') else 'missing')+':'+str(len(re.findall(rb'/Type\s*/Page\b',data))))
    class Worker(QThread):
        def run(self):
            self.ok=QThread.currentThread()!=app.thread() and sum([10,32])==42
    worker=Worker();worker.start();worker.wait(2500)
    check('Background tasks','Compute a result on a worker and verify its thread differs from the application thread.',True,getattr(worker,'ok',False))
    loop=QEventLoop();timer=QTimer();timer.setInterval(5);ticks=[]
    def tick():
        ticks.append(True)
        if len(ticks)==3:loop.quit()
    timer.timeout.connect(tick);timer.start()
    QTimer.singleShot(1000,loop.quit);loop.exec();timer.stop()
    check('UI timers','Run a repeating QTimer until three UI event loop callbacks arrive.',3,len(ticks))
    proc=QProcess();proc.start(sys.executable,['-c','print(6*7)']);proc.waitForFinished(3000)
    check('Child processes','Launch Python as a child and collect its standard output.','42',bytes(proc.readAllStandardOutput()).decode().strip())
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200);self.end_headers();self.wfile.write(b'loopback')
        def log_message(self,*args):pass
    with http.server.HTTPServer(('127.0.0.1',0),Handler) as server:
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        manager=QNetworkAccessManager()
        req=manager.get(QNetworkRequest(QUrl('http://127.0.0.1:'+str(server.server_port)+'/')))
        wait=QEventLoop();req.finished.connect(wait.quit);QTimer.singleShot(4000,wait.quit);wait.exec()
        check('HTTP client','Fetch a fixture from a loopback HTTP server with QNetworkAccessManager.','loopback',bytes(req.readAll()).decode())
        server.shutdown();thread.join()
    for w in app.topLevelWidgets():w.close()
    app.processEvents()
for _ in range(2):
    with tempfile.TemporaryDirectory() as d:trial(Path(d))
Path(os.environ['CHECKS_OUT']).write_text(json.dumps(list(rows.values()),indent=2,ensure_ascii=False)+'\n')
