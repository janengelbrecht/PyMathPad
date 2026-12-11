import sys, os, traceback, time; sys.path.insert(0,'.')
os.environ['QT_QPA_PLATFORM']='offscreen'
from PySide6.QtWidgets import QApplication
import mathpad.gui as G
from mathpad.document import Region
app = QApplication(sys.argv)
w = G.MainWindow(); w.show()
w.doc.regions.append(Region('math', 40, 40, 'f(x) := x^2 - 4')); w.load_document(w.doc)
for full in ['solve(f(x)=0;x) =', 'solve(f(x)=0;x)', 'solve(x^2+1=0;x) =', 'solve(f(x)=0;x)→']:
    for k in range(1, len(full)+1):
        t = full[:k]
        try:
            w._open_editor(Region('math', 40, 200, ''), t, new=True)
            w._update_preview(t)
            t0=time.time()
            w._commit_edit(t); app.processEvents()
            if time.time()-t0 > 2: print('LANGSOM', repr(t), time.time()-t0)
        except Exception:
            print('EXC ved', repr(t)); traceback.print_exc(); break
        # fjern regionen igen
        for r in list(w.doc.regions)[1:]:
            w.remove_regions([w.items[r.id]]) if r.id in w.items else None
print('færdig')
os._exit(0)
