import sys, os; sys.path.insert(0,'.')
import tempfile as _tf; TMP = _tf.gettempdir()
os.environ['QT_QPA_PLATFORM']='offscreen'
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QPalette, QColor
from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
import mathpad.gui as G
app = QApplication(sys.argv)
# simulér mørkt Windows-tema før vores palette
pal=QPalette(); pal.setColor(QPalette.Text, QColor('#ffffff')); pal.setColor(QPalette.Base, QColor('#202020')); app.setPalette(pal)
w = G.MainWindow(); w.resize(900,600); w.show()
def go():
    w.view.setFocus()
    QTest.keyClicks(w.view.viewport() if False else w.view, 'a')
    QTest.keyClicks(w.editor, ' := 5 m')
    print('editor-tekst:', repr(w.editor.text()), 'fokus:', w.editor.hasFocus())
    app.processEvents(); w.grab().save(os.path.join(TMP, 'typing.png'))
    QTest.keyClick(w.editor, Qt.Key_Return); app.processEvents()
    QTest.keyClicks(w.view, 'a =')
    QTest.keyClick(w.editor, Qt.Key_Return); app.processEvents()
    print('regioner:', [r.text for r in w.doc.regions], [w.doc.results[r.id].blocks for r in w.doc.regions])
    os._exit(0)
QTimer.singleShot(300, go); app.exec()
