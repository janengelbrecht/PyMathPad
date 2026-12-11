"""Åbn alle eksempelark med baggrundsberegning og mål, hvor længe brugerfladen højst er
blokeret (tiden mellem to ticks af en 20 ms-timer), og hvor lang tid det tager, før alt er tegnet.

    python tests/t_responsive.py [Navn ...]
"""
import os, sys, time, warnings
warnings.simplefilter('ignore')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
import mathpad.gui as G

app = QApplication(sys.argv)
w = G.MainWindow()
w.async_calc = True
w.show()

gaps = []
last = [time.time()]


def tick():
    now = time.time()
    gaps.append(now - last[0])
    last[0] = now


timer = QTimer()
timer.timeout.connect(tick)
timer.start(20)

names = sys.argv[1:] or ['Elektronik', 'Fysik', 'Kemi', 'Statik', 'Statistik', 'Matematik', 'Hjaelp']
for name in names:
    gaps.clear()
    w.dirty = False
    t0 = time.time()
    w.file_open(os.path.join(ROOT, 'examples', name + '.mpad'))
    t_open = time.time() - t0
    last[0] = time.time()
    while True:
        app.processEvents()
        msg = w.statusBar().currentMessage()
        if msg.startswith('Klar') and w._calc_engine is None and not w._render_queue:
            break
        if time.time() - t0 > 600:
            print('TIMEOUT', msg)
            break
        time.sleep(0.005)
    total = time.time() - t0
    # første svartid efter åbning + længste blokering derefter
    print(f'{name:11} åbnet på {t_open:5.2f} s, færdig efter {total:6.1f} s, '
          f'længste blokering {max(gaps + [t_open]):5.2f} s, status: {w.statusBar().currentMessage()}',
          flush=True)
sys.stdout.flush()
os._exit(0)
