"""Hjælpeværktøj til at bygge eksempelark: rækker af regioner, automatisk layout
(regionerne måles i den rigtige brugerflade, så intet overlapper) og gem som .sm/.xmcd/.mpad."""
import os
import sys
import textwrap

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtWidgets import QApplication  # noqa: E402

from mathpad.document import Document, Region  # noqa: E402
from mathpad.plots import default_spec  # noqa: E402

LEFT = 40
GAP = 10
_app = None


class Sheet:
    def __init__(self, title, intro=''):
        self.rows = []          # [(gap_before, [(kind, x, payload)])]
        self.title = title
        self.h(title.upper(), big=True)
        if intro:
            self.t(intro)

    # --------------------------------------------------------- byggeklodser
    def h(self, text, big=False):
        line = '═' * min(60, len(text) + 4) if big else '─' * min(70, len(text) + 2)
        self.rows.append((26 if self.rows else 0, [('text', LEFT, f'{text}\n{line}')]))

    def t(self, text, width=100, x=LEFT):
        paras = [textwrap.fill(p, width) for p in text.split('\n')]
        self.rows.append((GAP, [('text', x, '\n'.join(paras))]))

    def m(self, *lines):
        for ln in lines:
            self.rows.append((GAP, [('math', LEFT, ln)]))

    def r(self, *lines, xs=None):
        """Flere matematikregioner side om side på samme række."""
        xs = xs or [LEFT + k * (720 // len(lines)) for k in range(len(lines))]
        self.rows.append((GAP, [('math', x, ln) for x, ln in zip(xs, lines)]))

    def tm(self, text, line, width=46):
        """Forklarende tekst til venstre, matematik til højre (bruges i hjælpefilen)."""
        self.rows.append((GAP, [('text', LEFT, textwrap.fill(text, width)), ('math', 380, line)]))

    def p(self, kind, **kw):
        spec = default_spec(kind)
        spec.update(kw)
        self.rows.append((GAP, [('plot', LEFT, spec)]))

    def pp(self, *specs):
        row = []
        x = LEFT
        for kind, kw in specs:
            spec = default_spec(kind)
            spec.update(kw)
            row.append(('plot', x, spec))
            x += int(spec['width']) + 20
        self.rows.append((GAP, row))

    def mp(self, lines, kind, **kw):
        """Matematik i venstre kolonne og en graf til højre i samme blok."""
        spec = default_spec(kind)
        spec.update(kw)
        self.rows.append((GAP, [('block', LEFT, list(lines)), ('plot', 400, spec)]))

    # ---------------------------------------------------------------- byg
    def document(self):
        doc = Document()
        self._regions = []
        y = 20
        for gap, row in self.rows:
            y += gap
            regs = []
            for kind, x, payload in row:
                if kind == 'plot':
                    regs.append([Region('plot', x, y, plot=payload)])
                elif kind == 'block':
                    regs.append([Region('math', x, y + 30 * k, ln) for k, ln in enumerate(payload)])
                else:
                    regs.append([Region(kind, x, y, payload)])
            self._regions.append((gap, regs))
            for col in regs:
                doc.regions.extend(col)
            y += 40 * max(len(c) for c in regs) + 200     # foreløbig position – bevarer rækkefølgen
        return doc

    def build(self, outdir, basename, formats=('sm', 'xmcd', 'mpad'), verbose=True):
        global _app
        from mathpad.gui import MainWindow
        if _app is None:
            _app = QApplication.instance() or QApplication(sys.argv)
        doc = self.document()
        w = MainWindow()
        w.load_document(doc)
        # endeligt layout ud fra de målte størrelser
        size = lambda r: w.items[r.id].size() if r.id in w.items else (100, 24)
        y = 20
        for gap, regs in self._regions:
            y += gap
            line_y, line_h, cursor = y, 0, 0
            for k, col in enumerate(regs):
                cw = max(size(r)[0] for r in col)
                x = max(col[0].x, cursor + 28 if k else col[0].x)
                if k and x + cw > 790:          # for bred – fortsæt på en ny linje
                    line_y += line_h + 10
                    line_h, x = 0, LEFT
                cy = line_y
                for r in col:
                    r.x, r.y = x, cy
                    cy += size(r)[1] + 8
                line_h = max(line_h, cy - line_y - 8)
                cursor = x + cw
            y = line_y + line_h
        doc2 = Document(regions=doc.regions, settings=doc.settings)
        w.load_document(doc2)
        errors = []
        for r in doc2.regions:
            it = w.items.get(r.id)
            if it is not None and getattr(it, 'error', ''):
                errors.append((r.kind, r.text if r.kind != 'plot' else r.plot.get('ys'), it.error))
        os.makedirs(outdir, exist_ok=True)
        for ext in formats:
            w._save_to(os.path.join(outdir, f'{basename}.{ext}'))
        if verbose:
            print(f'{basename}: {len(doc2.regions)} regioner, {len(errors)} fejl')
            for e in errors:
                print('   FEJL:', e)
        if os.environ.get('SHEET_PNG'):
            w.export_png(os.path.join(os.environ['SHEET_PNG'], basename + '.png'))
        w.dirty = False
        w.close()
        return doc2, errors
