"""Qt Quick control tests on the software-rendered offscreen platform."""
import json,os,tempfile
from pathlib import Path
os.environ.update(QT_QPA_PLATFORM='offscreen',QT_QUICK_BACKEND='software',QT_QUICK_CONTROLS_STYLE='Basic')
from PySide6.QtCore import QUrl,Qt,QPoint,QMetaObject,qVersion
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickView
from PySide6.QtTest import QTest
app=QGuiApplication(['fixture'])
if app.platformName()!='offscreen' or qVersion()!='6.12.1': raise RuntimeError('wrong platform or version')
rows={}
def record(name,scenario,result):
    row=rows.setdefault(name,dict(id='qt',track='native',name=name,version=qVersion(),scenario='Qt Quick software rendering offscreen. '+scenario,expected='true',actual=[]))
    row['actual'].append(str(result).lower())
source="""
import QtQuick
import QtQuick.Controls
Item {
    id: root
    width: 300; height: 280
    property bool checked: toggle.checked
    property string edited: field.text
    property int markerX: marker.x
    property int count: 0
    property int lastRow: 0
    function jump() { list.positionViewAtIndex(970,ListView.Beginning) }
    function mirror() { mirrored.LayoutMirroring.enabled = true }
    Switch { id: toggle; x: 10; y: 10; width: 120; height: 40; text: "On" }
    TextField { id: field; x:10; y:60; width:180; height:40 }
    Item {
        id: mirrored; x:10; y:110; width:200; height:24
        LayoutMirroring.childrenInherit: true
        Rectangle { id: marker; width:24; height:24; anchors.left: parent.left; color:"red" }
    }
    ListView {
        id: list; width:200; height:100; x:10; y:150; model:1000; clip:true; cacheBuffer:0
        delegate: Rectangle {
            required property int index
            height:20; width:200
            color:index % 2 == 0 ? "#aaaaaa" : "#ffffff"
            Component.onCompleted: { root.count++; root.lastRow=Math.max(root.lastRow,index) }
        }
    }
}
"""
with tempfile.TemporaryDirectory() as temp:
    path=Path(temp)/'Controls.qml'
    path.write_text(source)
    for i in range(2):
        view=QQuickView()
        view.setSource(QUrl.fromLocalFile(str(path)))
        view.show()
        view.requestActivate()
        QTest.qWait(110)
        item=view.rootObject()
        if item is None: raise RuntimeError(str(view.errors()))
        QTest.mouseClick(view,Qt.LeftButton,Qt.NoModifier,QPoint(32,30))
        record('Switch controls','Click a Switch control and read back its checked state.',item.property('checked')==True)
        QTest.mouseClick(view,Qt.LeftButton,Qt.NoModifier,QPoint(42,80))
        for key in (Qt.Key_A,Qt.Key_B,Qt.Key_C,Qt.Key_Backspace):
            QTest.keyClick(view,key)
        record('Text input','Type three characters into TextField and remove the last character with Backspace.',item.property('edited')=='ab')
        before=item.property('markerX')
        QMetaObject.invokeMethod(item,'mirror')
        QTest.qWait(30)
        record('Right-to-left layout','Enable inherited LayoutMirroring and check a left-anchored 24-pixel child moves to the right edge of a 200-pixel container.',before==0 and item.property('markerX')==176)
        initial=item.property('count')
        QMetaObject.invokeMethod(item,'jump')
        QTest.qWait(70)
        record('Virtualized lists','Jump to row 970 in a 1,000-item ListView and verify only a small subset of delegates was created.',0<initial<40 and item.property('lastRow')>=970 and item.property('count')<90)
        view.close()
        view.deleteLater()
        app.processEvents()
Path(os.environ['CHECKS_OUT']).write_text(json.dumps(list(rows.values()),indent=2)+'\n')
