"""PyMathPad – PySide6-brugerflade i stil med Mathcad 15 / SMath Studio."""
from __future__ import annotations
import copy
import json
import os
import sys
import threading
import time

from PySide6.QtCore import Qt, QRectF, QPointF, QSizeF, QTimer, QMimeData, Signal
from PySide6.QtGui import (QAction, QKeySequence, QPainter, QPen, QColor, QBrush, QFont, QImage,
                           QPdfWriter, QPageSize, QTextCursor, QIcon, QPixmap)
from PySide6.QtWidgets import (QApplication, QMainWindow, QGraphicsScene, QGraphicsView,
                               QGraphicsItem, QGraphicsTextItem, QGraphicsProxyWidget, QLineEdit,
                               QFileDialog, QMessageBox, QDockWidget, QToolBox, QWidget,
                               QGridLayout, QToolButton, QDialog, QFormLayout, QSpinBox,
                               QDialogButtonBox, QPlainTextEdit, QListWidget, QVBoxLayout, QLabel,
                               QStyle, QComboBox)

from .document import Document, Region, default_plot
from .engine import Engine, ALL_FUNCS
from .parser import parse_statement, ParseError, Stmt, Range, Call
from .latexfmt import node_latex
from . import render, formats, plots
from . import units as U

APP = 'PyMathPad'
GRID = 8
PAGE_W = 794          # A4-bredde ved 96 dpi
CUR = '§'             # markør i skabeloner

FILE_FILTER = ('Alle understøttede (*.mpad *.sm *.xmcd *.mcdx);;PyMathPad (*.mpad);;'
               'SMath Studio (*.sm);;Mathcad 15 (*.xmcd);;Mathcad Prime (*.mcdx)')
SAVE_FILTER = 'PyMathPad (*.mpad);;SMath Studio (*.sm);;Mathcad 15 (*.xmcd)'


def snap(v):
    return round(v / GRID) * GRID


# ====================================================================== items
class RegionItem(QGraphicsItem):
    def __init__(self, region: Region, window):
        super().__init__()
        self.region = region
        self.win = window
        self.image = QImage(1, 1, QImage.Format_ARGB32_Premultiplied)
        self.error = ''
        self.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable |
                      QGraphicsItem.ItemSendsGeometryChanges)
        self.setPos(region.x, region.y)
        self.setAcceptHoverEvents(True)
        self._hover = False

    def boundingRect(self):
        w = max(self.image.width(), 12) + 4
        h = max(self.image.height(), 12) + 4
        if self.error:
            w = max(w, 8 + 7 * len(self.error))
            h += 18
        return QRectF(-2, -2, w, h)

    def paint(self, p: QPainter, opt, widget=None):
        p.drawImage(0, 0, self.image)
        r = QRectF(-2, -2, self.image.width() + 4, self.image.height() + 4)
        if self.isSelected():
            p.setPen(QPen(QColor('#1f5fbf'), 1, Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            p.drawRect(r)
        elif self._hover:
            p.setPen(QPen(QColor('#b0b0b0'), 1, Qt.DotLine))
            p.drawRect(r)
        if self.error:
            p.setPen(QPen(QColor('#d00000'), 1))
            p.drawLine(QPointF(0, r.bottom()), QPointF(self.image.width(), r.bottom()))
            f = QFont('DejaVu Sans')
            f.setPixelSize(11)
            p.setFont(f)
            p.drawText(QPointF(0, r.bottom() + 14), self.error)

    def hoverEnterEvent(self, e):
        self._hover = True
        self.update()

    def hoverLeaveEvent(self, e):
        self._hover = False
        self.update()

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionChange and self.win.snap_to_grid:
            return QPointF(snap(value.x()), snap(value.y()))
        if change == QGraphicsItem.ItemPositionHasChanged:
            self.region.x, self.region.y = self.pos().x(), self.pos().y()
        return super().itemChange(change, value)

    def mousePressEvent(self, e):
        self._press = self.pos()
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        super().mouseReleaseEvent(e)
        if getattr(self, '_press', None) is not None and self._press != self.pos():
            self.win.changed('Flyt')

    def mouseDoubleClickEvent(self, e):
        self.win.edit_region(self)

    def size(self):
        return self.image.width(), self.image.height()


class MathItem(RegionItem):
    def refresh(self, doc: Document, defined):
        r = self.region
        res = doc.results.get(r.id)
        key = (r.text, None if res is None else (res.ok, res.error, repr(res.blocks)), hash(frozenset(defined)))
        if key == getattr(self, '_key', None):
            return                            # uændret – genbrug billedet
        self._key = key
        self.prepareGeometryChange()
        try:
            st = parse_statement(r.text)
        except ParseError as ex:
            self.image = render._text_image(r.text, '#d00000', mono=True)
            self.error = str(ex)
            self.update()
            return
        ok = res is None or res.ok
        color = '#000000' if ok else '#d00000'
        self.image = stmt_image(st, defined, color, res if ok else None)
        self.error = '' if ok else res.error
        self.update()


def live_image(text, defined):
    """Det halvt indtastede udtryk i matematisk notation mens der skrives (2^ -> 2^□)."""
    from .parser import complete_partial
    t = text.strip()
    if t.startswith('"'):
        return render._text_image(t.strip('"') or ' ', '#000000')
    try:
        st = parse_statement(complete_partial(t))
        return stmt_image(st, defined, '#000000', None, live=True)
    except Exception:
        return render._text_image(t or ' ', '#d00000', mono=True)


def stmt_image(st, defined, color='#000000', res=None, live=False):
    """Hele sætningen som billede i matematisk notation (bruges både til visning og live-redigering)."""
    L = lambda n: node_latex(n, frozenset(defined))
    N = lambda n: render.node_image(n, L, color)
    sym = lambda t: render.latex_image(t, color)
    imgs = []
    if st.kind in ('define', 'gdefine'):
        imgs += [N(st.lhs), sym(r'\ :\!=\ ' if st.kind == 'define' else r'\ \equiv\ '), N(st.rhs)]
    elif st.kind == 'eval':
        imgs += [N(st.rhs), sym(r'\ =\ ')]
        if res is not None:
            imgs.append(render.blocks_image(res.blocks))
        elif st.unit is not None:
            imgs += [sym(r'\blacksquare\ ' if live else ''), N(st.unit)]
        else:
            imgs.append(render.latex_image(r'\blacksquare', '#d00000' if not live else '#9a9a9a'))
    elif st.kind == 'symeval':
        imgs += [N(st.rhs), sym(r'\ \rightarrow\ ')]
        if res is not None:
            imgs.append(render.blocks_image(res.blocks))
    else:
        imgs.append(N(st.rhs))
    return render.hconcat(imgs, gap=0)


class PlotItem(RegionItem):
    def refresh(self, doc: Document, defined):
        p = self.region.plot or default_plot()
        # grafen afhænger kun af sin egen opsætning og af det, der står over den
        key = (json.dumps(p, sort_keys=True, default=str), getattr(self, 'env_sig', None))
        if key == getattr(self, '_key', None):
            return
        self._key = key
        self.prepareGeometryChange()
        self.error = ''
        try:
            eng = Engine(doc.settings)
            env = doc.env_at(self.region.id)
            self.image = plots.plot_image(p, eng, env, frozenset(defined))
        except Exception as ex:
            self.image = plots.empty_image(p)
            self.error = f'Graf: {ex}'
        self.update()


class TextItem(QGraphicsTextItem):
    def __init__(self, region: Region, window):
        super().__init__(region.text)
        self.region = region
        self.win = window
        f = QFont('DejaVu Sans')
        f.setPixelSize(14)
        self.setFont(f)
        self.setDefaultTextColor(QColor('#000000'))
        self.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable |
                      QGraphicsItem.ItemSendsGeometryChanges | QGraphicsItem.ItemIsFocusable)
        self.setPos(region.x, region.y)
        self.setTextInteractionFlags(Qt.NoTextInteraction)
        self.error = ''

    def refresh(self, doc, defined):
        pass

    def size(self):
        b = self.boundingRect()
        return b.width(), b.height()

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionChange and self.win.snap_to_grid:
            return QPointF(snap(value.x()), snap(value.y()))
        if change == QGraphicsItem.ItemPositionHasChanged:
            self.region.x, self.region.y = self.pos().x(), self.pos().y()
        return super().itemChange(change, value)

    def mousePressEvent(self, e):
        self._press = self.pos()
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        super().mouseReleaseEvent(e)
        if getattr(self, '_press', None) is not None and self._press != self.pos():
            self.win.changed('Flyt')

    def start_edit(self):
        self.setTextInteractionFlags(Qt.TextEditorInteraction)
        self.setFocus(Qt.MouseFocusReason)
        c = self.textCursor()
        c.movePosition(QTextCursor.End)
        self.setTextCursor(c)

    def mouseDoubleClickEvent(self, e):
        if self.textInteractionFlags() == Qt.NoTextInteraction:
            self.start_edit()
        super().mouseDoubleClickEvent(e)

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        self.finish_edit()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.clearFocus()
            return
        super().keyPressEvent(e)

    def finish_edit(self):
        if self.textInteractionFlags() == Qt.NoTextInteraction:
            return
        self.setTextInteractionFlags(Qt.NoTextInteraction)
        txt = self.toPlainText()
        if txt != self.region.text:
            self.region.text = txt
            if not txt.strip():
                self.win.remove_regions([self])
                return
            self.win.changed('Tekst')

    def paint(self, p, opt, w=None):
        if self.textInteractionFlags() != Qt.NoTextInteraction:
            p.setPen(QPen(QColor('#3a7d3a'), 1))
            p.drawRect(self.boundingRect())
        super().paint(p, opt, w)


# ===================================================================== editor
class MathEditor(QLineEdit):
    committed = Signal(str)
    cancelled = Signal()

    def __init__(self):
        super().__init__()
        # Indtastningslinjen ligger under den live-gengivne matematik (som en formellinje)
        self.setFont(QFont('DejaVu Sans Mono', 9))
        self.setMinimumWidth(220)
        self.setStyleSheet('QLineEdit{border:1px solid #c8d4ea;background:#f7f9fd;color:#30415f;'
                           'selection-background-color:#9cc3f5;selection-color:#000000;padding:0px 3px;}')
        self.textChanged.connect(self._fit)

    def _fit(self, t):
        fm = self.fontMetrics()
        self.setFixedWidth(max(220, fm.horizontalAdvance(t) + 30))
        self._done = False

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter):
            self._done = True
            t = self.text()
            QTimer.singleShot(0, lambda: self.committed.emit(t))
            return
        if e.key() == Qt.Key_Escape:
            self._done = True
            QTimer.singleShot(0, self.cancelled.emit)
            return
        # Mathcad-genveje
        before = self.text()[:self.cursorPosition()]
        if e.text() == '=' and before.endswith(':= '):
            return   # brugeren skrev ":=" – ":" er allerede udvidet
        if e.text() == ':' and self.cursorPosition() == len(self.text()):
            self.insert(' := ')
            return
        if e.text() == '\\':
            self.insert('sqrt(' + ')')
            self.cursorBackward(False, 1)
            return
        if e.key() == Qt.Key_Period and e.modifiers() & Qt.ControlModifier:
            self.insert(' → ')
            return
        super().keyPressEvent(e)

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        if not self._done:
            self._done = True
            t = self.text()
            QTimer.singleShot(0, lambda: self.committed.emit(t))

    def insert_template(self, tpl):
        if CUR in tpl:
            pos = tpl.index(CUR)
            self.insert(tpl.replace(CUR, ''))
            self.setCursorPosition(self.cursorPosition() - (len(tpl) - 1 - pos))
        else:
            self.insert(tpl)
        self.setFocus()


# ================================================================ canvas
class Scene(QGraphicsScene):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.cross = QPointF(48, 48)

    def drawBackground(self, p: QPainter, rect: QRectF):
        p.fillRect(rect, QColor('#ffffff'))
        if self.win.show_grid:
            p.setPen(QPen(QColor('#d8d8d8'), 1))
            x0 = int(rect.left()) - int(rect.left()) % (GRID * 2)
            y0 = int(rect.top()) - int(rect.top()) % (GRID * 2)
            pts = []
            for x in range(x0, int(rect.right()) + 1, GRID * 2):
                for y in range(y0, int(rect.bottom()) + 1, GRID * 2):
                    pts.append(QPointF(x, y))
            p.drawPoints(pts)
        p.setPen(QPen(QColor('#9aa7c7'), 1, Qt.DashLine))
        p.drawLine(QPointF(PAGE_W, rect.top()), QPointF(PAGE_W, rect.bottom()))

    def drawForeground(self, p: QPainter, rect: QRectF):
        if self.win.editor_proxy is None:
            c = self.cross
            p.setPen(QPen(QColor('#e00000'), 1.5))
            p.drawLine(QPointF(c.x() - 6, c.y()), QPointF(c.x() + 6, c.y()))
            p.drawLine(QPointF(c.x(), c.y() - 6), QPointF(c.x(), c.y() + 6))

    def mousePressEvent(self, e):
        item = self.itemAt(e.scenePos(), self.views()[0].transform())
        if item is None and e.button() == Qt.LeftButton:
            if self.win.editor_proxy is not None:
                self.win.editor.clearFocus()
            pos = e.scenePos()
            self.cross = QPointF(snap(pos.x()), snap(pos.y())) if self.win.snap_to_grid else pos
            self.update()
        super().mousePressEvent(e)


class View(QGraphicsView):
    def __init__(self, scene, win):
        super().__init__(scene)
        self.win = win
        self.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
        self.setDragMode(QGraphicsView.RubberBandDrag)
        self.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.setViewportUpdateMode(QGraphicsView.FullViewportUpdate)

    def keyPressEvent(self, e):
        fi = self.scene().focusItem()
        if self.win.editor_proxy is not None or (isinstance(fi, TextItem) and
                                                 fi.textInteractionFlags() != Qt.NoTextInteraction):
            return super().keyPressEvent(e)
        k = e.key()
        if k in (Qt.Key_Delete, Qt.Key_Backspace):
            self.win.delete_selected()
            return
        if k in (Qt.Key_Return, Qt.Key_Enter):
            sel = self.scene().selectedItems()
            if len(sel) == 1:
                self.win.edit_region(sel[0])
                return
            c = self.scene().cross
            self.scene().cross = QPointF(c.x(), c.y() + 4 * GRID)
            self.scene().update()
            return
        step = {Qt.Key_Left: (-GRID, 0), Qt.Key_Right: (GRID, 0), Qt.Key_Up: (0, -GRID), Qt.Key_Down: (0, GRID)}
        if k in step and not e.modifiers():
            c = self.scene().cross
            self.scene().cross = QPointF(max(0, c.x() + step[k][0]), max(0, c.y() + step[k][1]))
            self.scene().update()
            return
        t = e.text()
        if t and t.isprintable() and not (e.modifiers() & (Qt.ControlModifier | Qt.AltModifier)):
            if t == '"':
                self.win.new_text_region()
            else:
                self.win.new_math_region(t)
            return
        super().keyPressEvent(e)

    def wheelEvent(self, e):
        if e.modifiers() & Qt.ControlModifier:
            f = 1.15 if e.angleDelta().y() > 0 else 1 / 1.15
            self.win.set_zoom(self.win.zoom * f)
            return
        super().wheelEvent(e)


# ================================================================ dialogs
PLOT_HINTS = {
    'xy': 'Y-udtryk som funktion af X-variablen. X-udtryk (valgfrit) giver parametriske kurver eller vektor-mod-vektor.',
    'polar': 'r(θ) – X-variablen er vinklen i radianer.',
    'complex': 'Komplekse udtryk vises i den komplekse plan (Re vandret, Im lodret). En vektor af komplekse tal giver punkter.',
    'nyquist': 'H(jω) som funktion af ω. Spejlbilledet (negative ω) stiples, og −1 markeres.',
    'bode': 'H som funktion af frekvensen. Amplitude i dB og fase i grader, logaritmisk akse.',
    'smith': 'Impedans Z (normeres med Z0) eller refleksionskoefficient Γ som funktion af X-variablen.',
    'surface': 'z(x, y) – eller en matrix M (uden variable).',
    'contour': 'z(x, y) – eller en matrix M (uden variable).',
    'curve3d': 'Parametrisk 3D-kurve: X-, Y- og Z-udtryk i parameteren.',
    'vector': 'To linjer: u(x, y) og v(x, y).',
    'bar': 'Vektorer (én pr. linje); X-udtryk kan give positionerne.',
    'hist': 'Datavektor(er); vælg antal klasser.',
}


class PlotDialog(QDialog):
    def __init__(self, plot, parent=None):
        super().__init__(parent)
        p = plots.normalize(plot)
        self.setWindowTitle('Graf')
        lay = QFormLayout(self)
        self.kind = QComboBox()
        for k, name in plots.PLOT_TYPES:
            self.kind.addItem(name, k)
        self.kind.setCurrentIndex([k for k, _ in plots.PLOT_TYPES].index(p['type']))
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        self.hint.setStyleSheet('color:#555')
        mk = lambda key: QLineEdit(str(p.get(key, '')))
        self.ys = QPlainTextEdit('\n'.join(p['ys'])); self.ys.setFixedHeight(70)
        self.xs = QPlainTextEdit('\n'.join(p['xs'])); self.xs.setFixedHeight(44)
        self.zs = QPlainTextEdit('\n'.join(p['zs'])); self.zs.setFixedHeight(44)
        self.x, self.xmin, self.xmax = mk('x'), mk('xmin'), mk('xmax')
        self.y, self.ymin, self.ymax = mk('y'), mk('ymin'), mk('ymax')
        self.axmin, self.axmax, self.aymin, self.aymax = mk('axmin'), mk('axmax'), mk('aymin'), mk('aymax')
        self.npts = QSpinBox(); self.npts.setRange(5, 5000); self.npts.setValue(int(p.get('npts', 400)))
        self.style_ = QComboBox(); self.style_.addItems(plots.STYLES)
        self.style_.setCurrentText(p.get('style', 'line'))
        from PySide6.QtWidgets import QCheckBox, QHBoxLayout
        self.xlog, self.ylog = QCheckBox('Log X'), QCheckBox('Log Y')
        self.grid, self.legend, self.equal = QCheckBox('Gitter'), QCheckBox('Forklaring'), QCheckBox('Lige akser')
        for cb, key in ((self.xlog, 'xlog'), (self.ylog, 'ylog'), (self.grid, 'grid'),
                        (self.legend, 'legend'), (self.equal, 'equal')):
            cb.setChecked(bool(p.get(key)))
        checks = QWidget(); hl = QHBoxLayout(checks); hl.setContentsMargins(0, 0, 0, 0)
        for cb in (self.xlog, self.ylog, self.grid, self.legend, self.equal):
            hl.addWidget(cb)
        self.smith = QComboBox(); self.smith.addItem('Impedans Z', 'z'); self.smith.addItem('Refleksion Γ', 'gamma')
        self.smith.setCurrentIndex(0 if p.get('smith', 'z') == 'z' else 1)
        self.z0 = mk('z0')
        self.bins = QSpinBox(); self.bins.setRange(1, 500); self.bins.setValue(int(p.get('bins', 10)))
        self.title, self.xlabel, self.ylabel = mk('title'), mk('xlabel'), mk('ylabel')
        self.w = QSpinBox(); self.w.setRange(120, 1600); self.w.setValue(int(p.get('width', 380)))
        self.h = QSpinBox(); self.h.setRange(90, 1200); self.h.setValue(int(p.get('height', 260)))
        self.rows = {}

        def row(label, w, key):
            lay.addRow(label, w)
            self.rows[key] = (lay.labelForField(w), w)
        lay.addRow('Graftype:', self.kind)
        lay.addRow(self.hint)
        row('Y-udtryk (ét pr. linje):', self.ys, 'ys')
        row('X-udtryk (valgfrit):', self.xs, 'xs')
        row('Z-udtryk:', self.zs, 'zs')
        row('Variabel:', self.x, 'x')
        row('Fra:', self.xmin, 'xmin')
        row('Til:', self.xmax, 'xmax')
        row('2. variabel:', self.y, 'y')
        row('2. fra:', self.ymin, 'ymin')
        row('2. til:', self.ymax, 'ymax')
        row('Punkter:', self.npts, 'npts')
        row('Stil:', self.style_, 'style')
        row('', checks, 'checks')
        row('Akse X min/max:', self._pair(self.axmin, self.axmax), 'ax')
        row('Akse Y min/max:', self._pair(self.aymin, self.aymax), 'ay')
        row('Smith-input:', self.smith, 'smith')
        row('Z0:', self.z0, 'z0')
        row('Klasser:', self.bins, 'bins')
        row('Titel:', self.title, 'title')
        row('X-aksetekst:', self.xlabel, 'xlabel')
        row('Y-aksetekst:', self.ylabel, 'ylabel')
        row('Bredde:', self.w, 'w')
        row('Højde:', self.h, 'h')
        lay.addRow(QLabel('Er variablen en områdevariabel (fx i := 0 .. 10), bruges dens værdier.'))
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addRow(bb)
        self._orig_type = p['type']
        self.kind.currentIndexChanged.connect(self._type_changed)
        self._update_visible()

    @staticmethod
    def _pair(a, b):
        from PySide6.QtWidgets import QHBoxLayout
        w = QWidget(); h = QHBoxLayout(w); h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(a); h.addWidget(b)
        return w

    def _type_changed(self):
        k = self.kind.currentData()
        d = plots.default_spec(k)
        # nye standardværdier når typen skiftes
        self.ys.setPlainText('\n'.join(d['ys'])); self.xs.setPlainText('\n'.join(d['xs']))
        self.zs.setPlainText('\n'.join(d['zs']))
        for key in ('x', 'xmin', 'xmax', 'y', 'ymin', 'ymax'):
            getattr(self, key).setText(str(d[key]))
        self.npts.setValue(int(d['npts'])); self.style_.setCurrentText(d['style'])
        self.xlog.setChecked(d['xlog']); self.equal.setChecked(d['equal'])
        self.w.setValue(int(d['width'])); self.h.setValue(int(d['height']))
        self._update_visible()

    def _update_visible(self):
        k = self.kind.currentData()
        self.hint.setText(PLOT_HINTS.get(k, ''))
        two_d = k in ('surface', 'contour', 'vector')
        show = {
            'xs': k in ('xy', 'polar', 'curve3d', 'bar'), 'zs': k == 'curve3d',
            'x': k != 'hist', 'xmin': k != 'hist', 'xmax': k != 'hist',
            'y': two_d, 'ymin': two_d, 'ymax': two_d, 'npts': k not in ('hist', 'bar'),
            'style': k in ('xy', 'polar', 'complex', 'nyquist', 'smith', 'curve3d'),
            'ax': k in ('xy', 'complex', 'nyquist', 'bar', 'hist'), 'ay': k in ('xy', 'complex', 'nyquist', 'bar', 'hist'),
            'smith': k == 'smith', 'z0': k == 'smith', 'bins': k == 'hist',
        }
        for key, (lbl, w) in self.rows.items():
            vis = show.get(key, True)
            w.setVisible(vis)
            if lbl is not None:
                lbl.setVisible(vis)

    def value(self):
        lines = lambda w: [l.strip() for l in w.toPlainText().split('\n') if l.strip()]
        return {'type': self.kind.currentData(), 'ys': lines(self.ys), 'xs': lines(self.xs), 'zs': lines(self.zs),
                'x': self.x.text().strip() or 'x', 'xmin': self.xmin.text().strip() or '-10',
                'xmax': self.xmax.text().strip() or '10', 'y': self.y.text().strip() or 'y',
                'ymin': self.ymin.text().strip() or '-5', 'ymax': self.ymax.text().strip() or '5',
                'npts': self.npts.value(), 'style': self.style_.currentText(),
                'xlog': self.xlog.isChecked(), 'ylog': self.ylog.isChecked(), 'grid': self.grid.isChecked(),
                'legend': self.legend.isChecked(), 'equal': self.equal.isChecked(),
                'axmin': self.axmin.text().strip(), 'axmax': self.axmax.text().strip(),
                'aymin': self.aymin.text().strip(), 'aymax': self.aymax.text().strip(),
                'smith': self.smith.currentData(), 'z0': self.z0.text().strip() or '50', 'bins': self.bins.value(),
                'title': self.title.text(), 'xlabel': self.xlabel.text(), 'ylabel': self.ylabel.text(),
                'width': self.w.value(), 'height': self.h.value()}


class ResultFormatDialog(QDialog):
    def __init__(self, s, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Resultatformat')
        lay = QFormLayout(self)
        self.dec = QSpinBox(); self.dec.setRange(0, 15); self.dec.setValue(s.decimals)
        self.thr = QSpinBox(); self.thr.setRange(0, 15); self.thr.setValue(s.exp_threshold)
        self.org = QComboBox(); self.org.addItems(['0', '1']); self.org.setCurrentIndex(s.origin)
        lay.addRow('Antal decimaler:', self.dec)
        lay.addRow('Eksponentiel tærskel:', self.thr)
        lay.addRow('ORIGIN (første indeks):', self.org)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addRow(bb)


class ListDialog(QDialog):
    def __init__(self, title, items, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        lay = QVBoxLayout(self)
        self.lst = QListWidget()
        self.lst.addItems(items)
        self.lst.itemDoubleClicked.connect(self.accept)
        lay.addWidget(self.lst)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self.resize(300, 420)

    def choice(self):
        it = self.lst.currentItem()
        return it.text() if it else None


# ================================================================ paletter
PALETTES = [
    ('Aritmetik', [('+', ' + '), ('−', ' - '), ('×', ' * '), ('÷', ' / '), ('xʸ', '^'), ('x²', '^2'),
                   ('√', f'sqrt({CUR})'), ('ⁿ√', f'nthroot({CUR}, )'), ('|x|', f'|{CUR}|'), ('n!', '!'),
                   ('( )', f'({CUR})'), ('π', 'π'), ('e', 'e'), ('i', '1i'), ('∞', '∞'), ('xₐ', '.'),
                   ('∛', f'cbrt({CUR})'), ('1/x', f'recip({CUR})'), ('ln', f'ln({CUR})'), ('log₁₀', f'log10({CUR})')]),
    ('Trigonometri', [(f, f'{f}({CUR})') for f in ['sin', 'cos', 'tan', 'cot', 'asin', 'acos', 'atan',
                                                   'acot', 'sinh', 'cosh', 'tanh', 'atan2']] + [('deg', ' deg')]),
    ('Evaluering', [(':=', ' := '), ('≡', ' ≡ '), ('=', ' ='), ('→', ' →'), ('<', ' < '), ('>', ' > '),
                    ('≤', ' <= '), ('≥', ' >= '), ('≠', ' != '), ('= (bool)', ' == ')]),
    ('Matrix', [('2×2', f'[{CUR}, ; , ]'), ('3×3', f'[{CUR}, , ; , , ; , , ]'), ('Vektor', f'[{CUR}; ; ]'),
                ('Mᵀ', '^T'), ('M⁻¹', '^-1'), ('|M|', f'|{CUR}|'), ('xₙ', f'[{CUR}]'), ('m..n', ' .. '),
                ('m,n..p', f', {CUR} .. '), ('augment', f'augment({CUR}, )'), ('stack', f'stack({CUR}, )'),
                ('lsolve', f'lsolve({CUR}, )')]),
    ('Calculus', [('∫', f'int({CUR}, x, a, b)'), ('d/dx', f'diff({CUR}, x)'), ('dⁿ/dxⁿ', f'diff({CUR}, x, 2)'),
                  ('Σ', f'sum({CUR}, i, 1, n)'), ('Π', f'product({CUR}, i, 1, n)'), ('root', f'root({CUR}, x, a, b)'),
                  ('if', f'if({CUR}, , )'), ('polyroots', f'polyroots({CUR})')]),
    ('Løsere/transf.', [('solve', f'solve({CUR}, x)'), ('root', f'root({CUR}, x)'),
                        ('polyroots', f'polyroots({CUR})'), ('polydiv', f'polydiv({CUR}, , x)'),
                        ('ℒ', f'laplace({CUR}, t, s) →'), ('ℒ⁻¹', f'ilaplace({CUR}, s, t) →'),
                        ('ℱ', f'fourier({CUR}, t, ω) →'), ('ℱ⁻¹', f'ifourier({CUR}, ω, t) →'),
                        ('Z', f'ztrans({CUR}, n, z) →'), ('Z⁻¹', f'iztrans({CUR}, z, n) →'),
                        ('eigenvals', f'eigenvals({CUR})'), ('eigenvecs', f'eigenvecs({CUR})'),
                        ('lsolve', f'lsolve({CUR}, )'), ('rand', f'rand({CUR}, )'),
                        ('rkfixed', f'rkfixed({CUR}, x1, x2, n, D)'), ('Rkadapt', f'Rkadapt({CUR}, x1, x2, n, D)')]),
    ('Signal', [('fft', f'fft({CUR})'), ('ifft', f'ifft({CUR})'), ('FFT', f'FFT({CUR})'), ('IFFT', f'IFFT({CUR})'),
                ('cfft', f'cfft({CUR})'), ('icfft', f'icfft({CUR})'),
                ('Butterworth', f'butterworth({CUR}, fs, Ac, As)'), ('Chebyshev', f'chebyshev({CUR}, fs, Ac, As)'),
                ('H(s)', f'tf({CUR}, s) →'), ('H(jω)', f'freqs({CUR}, f)'), ('bilinear', f'bilinear({CUR}, Fs)'),
                ('H(z)', f'freqz({CUR}, f, Fs)')]),
    ('Kompleks', [('∫ a→b', f'int({CUR}, z, a, b)'), ('∮', f'cint({CUR}, z, z0, r)'),
                  ('∫ sti', f'pathint({CUR}, z, v)'), ('Res', f'residue({CUR}, z, z0)'),
                  ('Re', f'Re({CUR})'), ('Im', f'Im({CUR})'), ('arg', f'arg({CUR})'), ('z̄', f'conj({CUR})'),
                  ('csgn', f'csgn({CUR})')]),
    ('Specielle', [(f, f'{f}({CUR})') for f in ['erf', 'erfc', 'Gamma', 'Φ', 'J0', 'J1', 'Y0', 'Y1',
                                                'I0', 'I1', 'K0', 'K1']] +
                  [(f, f'{f}({CUR}, x)') for f in ['Jn', 'Yn', 'In', 'Kn']]),
    ('Grafer', [(name.split(' (')[0], '@plot:' + k) for k, name in [
        ('xy', 'X-Y'), ('polar', 'Polar'), ('complex', 'Kompleks'), ('nyquist', 'Nyquist'),
        ('bode', 'Bode'), ('smith', 'Smith'), ('surface', '3D-flade'), ('contour', 'Kontur'),
        ('curve3d', '3D-kurve'), ('vector', 'Vektorfelt'), ('bar', 'Søjler'), ('hist', 'Histogram')]]),
    ('Græsk', [(c, c) for c in 'αβγδεζηθικλμνξρστυφχψωΓΔΘΛΞΠΣΦΨΩ']),
    ('Enheder', [(u, u) for u in ['m', 'mm', 'cm', 'km', 's', 'ms', 'min', 'hr', 'kg', 'gm', 'N', 'kN',
                                  'Pa', 'kPa', 'MPa', 'bar', 'J', 'kJ', 'W', 'kW', 'V', 'mV', 'A', 'mA',
                                  'Ω', 'kΩ', 'MΩ', 'F', 'uF', 'nF', 'pF', 'H', 'mH', 'uH', 'Hz', 'kHz',
                                  'MHz', 'K', 'mol', 'deg', 'rad', 'L']]),
]


# ================================================================== window
class MainWindow(QMainWindow):
    calc_done = Signal(int, object)        # (generation, beregnet kopi af dokumentet)

    def __init__(self):
        super().__init__()
        self.doc = Document()
        self.engine = Engine(self.doc.settings)
        self.path = None
        self.dirty = False
        self.items = {}
        self.editor_proxy = None
        self.editor = None
        self.editing_item = None
        self.preview = None
        self.snap_to_grid = True
        self.show_grid = True
        self.auto_calc = True
        # baggrundsberegning (synkront uden skærm, så tests og eksempelbyggeren får resultaterne straks)
        self.async_calc = os.environ.get('QT_QPA_PLATFORM', '') != 'offscreen'
        self._calc_gen = 0
        self._calc_engine = None
        self._render_gen = 0
        self._render_queue = []
        self._defined = set()
        self.calc_done.connect(self._on_calc_done, Qt.QueuedConnection)
        self.zoom = 1.0
        self.undo_stack, self.redo_stack = [], []

        self.scene = Scene(self)
        self.scene.setSceneRect(0, 0, PAGE_W + 200, 2400)
        self.view = View(self.scene, self)
        self.setCentralWidget(self.view)
        self._build_menus()
        self._build_palettes()
        self.statusBar().showMessage('Klar')
        self.resize(1200, 820)
        self._update_title()
        self._snapshot()
        QTimer.singleShot(0, self._scroll_home)

    def _scroll_home(self):
        self.view.horizontalScrollBar().setValue(0)
        self.view.verticalScrollBar().setValue(0)

    # ---------------------------------------------------------- UI build
    def _act(self, menu, text, slot, shortcut=None, icon=None, checkable=False, checked=False):
        a = QAction(text, self)
        if icon is not None:
            a.setIcon(self.style().standardIcon(icon))
        if shortcut:
            a.setShortcut(QKeySequence(shortcut))
        a.setCheckable(checkable)
        if checkable:
            a.setChecked(checked)
            a.toggled.connect(slot)
        else:
            a.triggered.connect(slot)
        menu.addAction(a)
        return a

    def _build_menus(self):
        mb = self.menuBar()
        S = QStyle.StandardPixmap
        f = mb.addMenu('&Fil')
        a_new = self._act(f, '&Ny', self.file_new, QKeySequence.New, S.SP_FileIcon)
        a_open = self._act(f, '&Åbn…', self.file_open, QKeySequence.Open, S.SP_DialogOpenButton)
        a_save = self._act(f, '&Gem', self.file_save, QKeySequence.Save, S.SP_DialogSaveButton)
        self._act(f, 'Gem &som…', self.file_save_as, QKeySequence.SaveAs)
        f.addSeparator()
        self._act(f, 'Eksportér som &PDF…', self.export_pdf)
        self._act(f, 'Eksportér som P&NG…', self.export_png)
        f.addSeparator()
        self._act(f, '&Afslut', self.close, QKeySequence.Quit)

        e = mb.addMenu('&Rediger')
        a_undo = self._act(e, '&Fortryd', self.undo, QKeySequence.Undo, S.SP_ArrowBack)
        a_redo = self._act(e, '&Gentag', self.redo, QKeySequence.Redo, S.SP_ArrowForward)
        e.addSeparator()
        self._act(e, '&Klip', self.cut, QKeySequence.Cut)
        self._act(e, 'K&opier', self.copy, QKeySequence.Copy)
        self._act(e, '&Sæt ind', self.paste, QKeySequence.Paste)
        self._act(e, 'S&let', self.delete_selected)
        self._act(e, 'Markér &alt', lambda: [i.setSelected(True) for i in self.items.values()],
                  QKeySequence.SelectAll)

        v = mb.addMenu('&Vis')
        self._act(v, 'Gitter', self._toggle_grid, checkable=True, checked=True)
        self._act(v, 'Fastgør til gitter', self._toggle_snap, checkable=True, checked=True)
        self._act(v, 'Zoom ind', lambda: self.set_zoom(self.zoom * 1.15), 'Ctrl++')
        self._act(v, 'Zoom ud', lambda: self.set_zoom(self.zoom / 1.15), 'Ctrl+-')
        self._act(v, 'Zoom 100 %', lambda: self.set_zoom(1.0), 'Ctrl+0')

        i = mb.addMenu('&Indsæt')
        self._act(i, '&Matematikområde', lambda: self.new_math_region(''), 'Ctrl+M')
        self._act(i, '&Tekstområde', self.new_text_region, 'Ctrl+T')
        self._act(i, 'X-Y-&graf', lambda: self.new_plot_region('xy'), 'Ctrl+2')
        gm = i.addMenu('&Graf')
        for k, name in plots.PLOT_TYPES:
            self._act(gm, name, lambda _=False, k=k: self.new_plot_region(k))
        self._act(i, 'M&atrix…', self.insert_matrix, 'Ctrl+Shift+M')
        self._act(i, '&Funktion…', self.insert_function, 'Ctrl+E')
        self._act(i, '&Enhed…', self.insert_unit, 'Ctrl+U')

        fm = mb.addMenu('F&ormat')
        self._act(fm, '&Resultat…', self.format_result)

        c = mb.addMenu('&Beregning')
        self._act(c, '&Genberegn alt', self.recalc, 'F9', S.SP_BrowserReload)
        self._act(c, '&Automatisk beregning', self._toggle_auto, checkable=True, checked=True)

        h = mb.addMenu('&Hjælp')
        self._act(h, '&Syntaks og genveje', self.show_help, 'F1', S.SP_DialogHelpButton)
        self._act(h, '&Hjælpefil (alle funktioner med eksempler)', lambda: self.open_example('Hjaelp'), 'Shift+F1')
        ex = h.addMenu('&Eksempler')
        for name in ('Elektronik', 'Fysik', 'Kemi', 'Statik', 'Statistik', 'Matematik'):
            self._act(ex, name, lambda _=False, n=name: self.open_example(n))
        h.addSeparator()
        self._act(h, '&Om PyMathPad', self.show_about)

        tb = self.addToolBar('Standard')
        tb.setObjectName('standard')
        for a in (a_new, a_open, a_save, None, a_undo, a_redo):
            tb.addSeparator() if a is None else tb.addAction(a)
        tb.addSeparator()
        for text, tpl in [(':=', ' := '), ('=', ' ='), ('→', ' →'), ('√', f'sqrt({CUR})'),
                          ('∫', f'int({CUR}, x, a, b)'), ('Σ', f'sum({CUR}, i, 1, n)'),
                          ('[ ]', f'[{CUR}, ; , ]')]:
            a = QAction(text, self)
            a.triggered.connect(lambda _=False, t=tpl: self.insert_template(t))
            tb.addAction(a)
        a = QAction('Graf', self)
        a.triggered.connect(self.new_plot_region)
        tb.addAction(a)

    def _build_palettes(self):
        dock = QDockWidget('Paletter', self)
        dock.setObjectName('paletter')
        box = QToolBox()
        for name, buttons in PALETTES:
            w = QWidget()
            g = QGridLayout(w)
            g.setSpacing(2)
            for k, (label, tpl) in enumerate(buttons):
                b = QToolButton()
                b.setText(label)
                b.setToolTip(tpl.replace(CUR, '▪') if not tpl.startswith('@plot:') else 'Indsæt graf: ' + plots.TYPE_NAMES[tpl[6:]])
                b.setMinimumSize(46, 28)
                b.setFocusPolicy(Qt.NoFocus)
                if tpl.startswith('@plot:'):
                    b.clicked.connect(lambda _=False, k=tpl[6:]: self.new_plot_region(k))
                else:
                    b.clicked.connect(lambda _=False, t=tpl: self.insert_template(t))
                g.addWidget(b, k // 4, k % 4)
            g.setRowStretch(len(buttons) // 4 + 1, 1)
            box.addItem(w, name)
        dock.setWidget(box)
        self.addDockWidget(Qt.RightDockWidgetArea, dock)

    # --------------------------------------------------------- state
    def _update_title(self):
        name = os.path.basename(self.path) if self.path else 'Uden titel'
        self.setWindowTitle(f'{name}{" *" if self.dirty else ""} – {APP}')

    def _snapshot(self):
        self.undo_stack.append(self.doc.to_json())
        if len(self.undo_stack) > 200:
            self.undo_stack.pop(0)

    def changed(self, what=''):
        self.dirty = True
        self.redo_stack.clear()
        self._snapshot()
        self._update_title()
        if self.auto_calc:
            self.recalc()

    def load_document(self, doc: Document):
        self.cancel_edit()
        self.scene.clearSelection()
        for it in list(self.items.values()):
            self.scene.removeItem(it)
        self.items.clear()
        self.doc = doc
        for r in doc.regions:
            self._add_item(r)
        self.recalc()
        self.view.verticalScrollBar().setValue(0)
        self.view.horizontalScrollBar().setValue(0)

    def _add_item(self, r: Region):
        cls = {'math': MathItem, 'plot': PlotItem, 'text': TextItem}[r.kind]
        it = cls(r, self)
        self.scene.addItem(it)
        self.items[r.id] = it
        return it

    def recalc(self):
        """Beregn arket. Normalt i en baggrundstråd, så vinduet hele tiden svarer; regionerne
        tegnes bagefter i små bidder (de synlige først). En ny ændring afbryder en igangværende
        beregning. Uden skærm (offscreen, tests og eksempelbygger) sker alt synkront."""
        self._calc_gen += 1
        if not self.async_calc:
            self.doc.calculate(Engine(self.doc.settings))
            self._start_render(sync=True)
            return
        self.statusBar().showMessage('Beregner…')
        # nye eller rettede formler vises straks (uden resultat), så de ikke er usynlige imens
        nores = type('NoResults', (), {'results': {}})()
        fresh = [it for it in self.items.values()
                 if isinstance(it, MathItem) and getattr(it, '_key', (None,))[0] != it.region.text]
        if len(fresh) <= 5:                        # kun ved redigering – ikke når et helt ark åbnes
            for it in fresh:
                it.refresh(nores, self._defined)
                it.region.w, it.region.h = it.size()
        if self._calc_engine is not None:          # afbryd den igangværende beregning
            self._calc_engine.cancelled = True
            return                                  # _on_calc_done starter en ny
        self._launch_calc()

    def _launch_calc(self):
        gen = self._calc_gen
        shadow = Document()
        shadow.settings = self.doc.settings
        shadow.regions = [copy.copy(r) for r in self.doc.regions]
        eng = Engine(shadow.settings)
        self._calc_engine = eng
        self._calc_t0 = time.time()

        def work():
            try:
                shadow.calculate(eng)
                ok = True
            except Exception as ex:               # må aldrig vælte programmet
                shadow.calc_error = str(ex)
                ok = False
            self.calc_done.emit(gen, shadow if ok else None)

        threading.Thread(target=work, daemon=True).start()

    def _on_calc_done(self, gen, shadow):
        self._calc_engine = None
        if gen != self._calc_gen:                  # arket er ændret undervejs – regn igen
            self._launch_calc()
            return
        if shadow is None:
            self.statusBar().showMessage('Beregningen fejlede')
            return
        self.doc.results = shadow.results
        self.doc.env = shadow.env
        self.doc._snapshots = shadow._snapshots
        self._start_render()

    def _start_render(self, sync=False):
        """Opdatér regionernes billeder; synlige regioner først, resten i bidder via en timer."""
        self._render_gen += 1
        self._defined = self.doc.defined_names()
        # signatur af alt over hver graf, så uændrede grafer ikke tegnes igen
        sig = 0
        for r in self.doc.ordered():
            if r.kind == 'math':
                res = self.doc.results.get(r.id)
                sig = hash((sig, r.text, None if res is None else repr(res.blocks)))
            elif r.kind == 'plot' and r.id in self.items:
                self.items[r.id].env_sig = sig
        vis = self.view.mapToScene(self.view.viewport().rect()).boundingRect().adjusted(0, -200, 0, 400)
        ids = [r.id for r in self.doc.regions if r.id in self.items]
        ids.sort(key=lambda i: (not vis.intersects(self.items[i].sceneBoundingRect())
                                and not vis.contains(QPointF(self.items[i].region.x, self.items[i].region.y)),
                                self.items[i].region.y))
        self._render_queue = ids
        if sync:
            self._render_step(self._render_gen, budget=None)
        else:
            QTimer.singleShot(0, lambda g=self._render_gen: self._render_step(g))

    def _render_step(self, gen, budget=0.04):
        if gen != self._render_gen:
            return                                  # en nyere tegning har overtaget
        t0 = time.time()
        regs = {r.id: r for r in self.doc.regions}
        while self._render_queue:
            rid = self._render_queue.pop(0)
            it, r = self.items.get(rid), regs.get(rid)
            if it is None or r is None:
                continue
            it.refresh(self.doc, self._defined)
            r.w, r.h = it.size()
            if budget is not None and time.time() - t0 > budget:
                left = len(self._render_queue)
                self.statusBar().showMessage(f'Tegner… {left} regioner tilbage')
                QTimer.singleShot(0, lambda g=gen: self._render_step(g, budget))
                return
        bottom = max([r.y + r.h for r in self.doc.regions] + [0])
        self.scene.setSceneRect(0, 0, PAGE_W + 200, max(2400, bottom + 800))
        errs = sum(bool(getattr(it, 'error', '')) for it in self.items.values())
        self.statusBar().showMessage('Klar' if not errs else f'Klar – {errs} fejl')

    # ------------------------------------------------------- editing
    def new_math_region(self, initial=''):
        pos = self.scene.cross
        r = Region('math', pos.x(), pos.y(), '')
        self._open_editor(r, initial, new=True)

    def edit_region(self, item):
        if isinstance(item, MathItem):
            item.hide()
            self._open_editor(item.region, item.region.text, new=False, item=item)
        elif isinstance(item, PlotItem):
            d = PlotDialog(item.region.plot or default_plot(), self)
            if d.exec():
                item.region.plot = d.value()
                self.changed('Graf')
        elif isinstance(item, TextItem):
            item.start_edit()

    def _open_editor(self, region, text, new, item=None):
        self.cancel_edit()
        ed = MathEditor()
        ed.setText(text)
        ed.setCursorPosition(len(text))
        proxy = self.scene.addWidget(ed)
        proxy.setPos(region.x, region.y)
        proxy.setZValue(1000)
        self.editor, self.editor_proxy = ed, proxy
        self.editing = (region, new, item)
        ed.committed.connect(self._commit_edit)
        ed.cancelled.connect(self.cancel_edit)
        ed.textChanged.connect(self._update_preview)
        self.view.ensureVisible(proxy, 20, 20)
        self.view.setFocus()
        self.scene.setFocusItem(proxy)
        ed.setFocus(Qt.OtherFocusReason)
        QTimer.singleShot(0, lambda: ed.setFocus(Qt.OtherFocusReason) if self.editor is ed else None)
        self._update_preview(text)
        self.scene.update()

    def _update_preview(self, text):
        if self.preview is not None:
            self.scene.removeItem(self.preview)
            self.preview = None
        if self.editor_proxy is None:
            return
        region = self.editing[0]
        img = live_image(text, self.doc.defined_names())
        # ramme som Mathcads blå redigeringsfelt
        framed = QImage(img.width() + 8, img.height() + 6, QImage.Format_ARGB32_Premultiplied)
        framed.fill(QColor('#ffffff'))
        p = QPainter(framed)
        p.drawImage(4, 3, img)
        p.setPen(QPen(QColor('#1f5fbf'), 1))
        p.drawRect(0, 0, framed.width() - 1, framed.height() - 1)
        p.end()
        self.preview = self.scene.addPixmap(QPixmap.fromImage(framed))
        self.preview.setZValue(999)
        self.preview.setPos(region.x - 4, region.y - 3)
        self.editor_proxy.setPos(region.x - 4, region.y - 3 + framed.height() + 3)

    def _close_editor(self):
        if self.preview is not None:
            self.scene.removeItem(self.preview)
            self.preview = None
        if self.editor_proxy is not None:
            proxy = self.editor_proxy
            self.editor_proxy = None
            self.editor = None
            proxy.hide()
            proxy.deleteLater()
        self.view.setFocus()
        self.scene.update()

    def _commit_edit(self, text):
        if self.editor_proxy is None:
            return
        region, new, item = self.editing
        self._close_editor()
        text = text.strip()
        if text.startswith('"'):
            # Mathcad: " starter et tekstområde
            region.kind = 'text'
            region.text = text.strip('"')
            if item is not None:
                self.scene.removeItem(item)
                self.items.pop(region.id, None)
            if new:
                self.doc.regions.append(region)
            else:
                pass
            self._add_item(region)
            self.changed('Tekst')
            return
        if not text:
            if item is not None:
                self.remove_regions([item])
            return
        region.text = text
        if new:
            self.doc.regions.append(region)
            self._add_item(region)
            self.scene.cross = QPointF(region.x, region.y + 4 * GRID)
        elif item is not None:
            item.show()
        self.changed('Rediger')
        if new:
            it = self.items[region.id]
            self.scene.cross = QPointF(region.x, snap(region.y + it.boundingRect().height() + GRID * 2))

    def cancel_edit(self):
        if self.editor_proxy is None:
            return
        region, new, item = self.editing
        self._close_editor()
        if item is not None:
            item.show()

    def insert_template(self, tpl):
        if self.editor is not None:
            self.editor.insert_template(tpl)
        else:
            self.new_math_region('')
            self.editor.insert_template(tpl)

    def new_text_region(self):
        self.cancel_edit()
        pos = self.scene.cross
        r = Region('text', pos.x(), pos.y(), ' ')
        self.doc.regions.append(r)
        it = self._add_item(r)
        it.setPlainText('')
        it.start_edit()

    def new_plot_region(self, kind='xy'):
        self.cancel_edit()
        pos = self.scene.cross
        p = plots.default_spec(kind if isinstance(kind, str) else 'xy')
        d = PlotDialog(p, self)
        if not d.exec():
            return
        r = Region('plot', pos.x(), pos.y(), plot=d.value())
        self.doc.regions.append(r)
        self._add_item(r)
        self.changed('Graf')

    def insert_matrix(self):
        d = QDialog(self)
        d.setWindowTitle('Indsæt matrix')
        lay = QFormLayout(d)
        rs, cs = QSpinBox(), QSpinBox()
        rs.setRange(1, 50); cs.setRange(1, 50); rs.setValue(3); cs.setValue(3)
        lay.addRow('Rækker:', rs)
        lay.addRow('Kolonner:', cs)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(d.accept); bb.rejected.connect(d.reject)
        lay.addRow(bb)
        if d.exec():
            rows = ['; '.join([]) for _ in range(rs.value())]
            body = '; '.join(', '.join(['0'] * cs.value()) for _ in range(rs.value()))
            self.insert_template('[' + body + ']')

    def insert_function(self):
        d = ListDialog('Indsæt funktion', ALL_FUNCS, self)
        if d.exec() and d.choice():
            self.insert_template(d.choice() + f'({CUR})')

    def insert_unit(self):
        d = ListDialog('Indsæt enhed', sorted(U.UNITS, key=str.lower), self)
        if d.exec() and d.choice():
            self.insert_template(d.choice())

    def remove_regions(self, items):
        for it in items:
            if it.region in self.doc.regions:
                self.doc.regions.remove(it.region)
            self.items.pop(it.region.id, None)
            if it.scene():
                self.scene.removeItem(it)
        self.changed('Slet')

    def delete_selected(self):
        sel = [i for i in self.scene.selectedItems() if hasattr(i, 'region')]
        if sel:
            self.remove_regions(sel)

    # ------------------------------------------------------ clipboard
    def copy(self):
        if self.editor is not None:
            self.editor.copy()
            return
        sel = [i.region for i in self.scene.selectedItems() if hasattr(i, 'region')]
        if not sel:
            return
        x0 = min(r.x for r in sel); y0 = min(r.y for r in sel)
        data = [{'kind': r.kind, 'x': r.x - x0, 'y': r.y - y0, 'text': r.text, 'plot': r.plot} for r in sel]
        md = QMimeData()
        md.setData('application/x-pymathpad', json.dumps(data).encode())
        md.setText('\n'.join(r.text for r in sel if r.kind != 'plot'))
        QApplication.clipboard().setMimeData(md)

    def cut(self):
        if self.editor is not None:
            self.editor.cut()
            return
        self.copy()
        self.delete_selected()

    def paste(self):
        if self.editor is not None:
            self.editor.paste()
            return
        md = QApplication.clipboard().mimeData()
        c = self.scene.cross
        if md.hasFormat('application/x-pymathpad'):
            data = json.loads(bytes(md.data('application/x-pymathpad')).decode())
            self.scene.clearSelection()
            for d in data:
                r = Region(d['kind'], c.x() + d['x'], c.y() + d['y'], d['text'], d['plot'])
                self.doc.regions.append(r)
                self._add_item(r).setSelected(True)
            self.changed('Indsæt')
        elif md.hasText():
            y = c.y()
            for line in md.text().splitlines():
                if line.strip():
                    self.doc.regions.append(Region('math', c.x(), y, line.strip()))
                    self._add_item(self.doc.regions[-1])
                    y += 4 * GRID
            self.changed('Indsæt')

    # -------------------------------------------------------- undo
    def undo(self):
        if self.editor is not None:
            self.editor.undo()
            return
        if len(self.undo_stack) < 2:
            return
        self.redo_stack.append(self.undo_stack.pop())
        self._restore(self.undo_stack[-1])

    def redo(self):
        if self.editor is not None:
            self.editor.redo()
            return
        if not self.redo_stack:
            return
        s = self.redo_stack.pop()
        self.undo_stack.append(s)
        self._restore(s)

    def _restore(self, s):
        doc = Document.from_json(s)
        self.load_document(doc)
        self.dirty = True
        self._update_title()

    # ---------------------------------------------------------- files
    def maybe_save(self):
        if not self.dirty:
            return True
        r = QMessageBox.question(self, APP, 'Dokumentet er ændret. Vil du gemme det?',
                                 QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
        if r == QMessageBox.Save:
            return self.file_save()
        return r == QMessageBox.Discard

    def file_new(self):
        if not self.maybe_save():
            return
        self.path = None
        self.load_document(Document())
        self.undo_stack = []
        self._snapshot()
        self.dirty = False
        self._update_title()

    def file_open(self, path=None):
        if not self.maybe_save():
            return
        if not path:
            path, _ = QFileDialog.getOpenFileName(self, 'Åbn', '', FILE_FILTER)
        if not path:
            return
        try:
            doc = formats.load(path)
        except Exception as ex:
            QMessageBox.critical(self, APP, f'Kunne ikke åbne filen:\n{ex}')
            return
        self.path = path if path.lower().endswith(('.mpad', '.sm', '.xmcd')) else None
        self.load_document(doc)
        self.undo_stack = []
        self._snapshot()
        self.dirty = False
        self._update_title()

    def file_save(self):
        if not self.path:
            return self.file_save_as()
        return self._save_to(self.path)

    def file_save_as(self):
        path, flt = QFileDialog.getSaveFileName(self, 'Gem som', self.path or 'Uden titel.mpad', SAVE_FILTER)
        if not path:
            return False
        ext = {'SMath': '.sm', 'Mathcad': '.xmcd', 'PyMathPad': '.mpad'}
        if not os.path.splitext(path)[1]:
            path += next((v for k, v in ext.items() if flt.startswith(k)), '.mpad')
        if self._save_to(path):
            self.path = path
            self._update_title()
            return True
        return False

    def _save_to(self, path):
        self.cancel_edit()
        sizes = {r.id: self.items[r.id].size() for r in self.doc.regions if r.id in self.items}
        try:
            formats.save(self.doc, path, sizes)
        except Exception as ex:
            QMessageBox.critical(self, APP, f'Kunne ikke gemme:\n{ex}')
            return False
        self.dirty = False
        self._update_title()
        self.statusBar().showMessage(f'Gemt: {path}', 4000)
        return True

    def _content_rect(self):
        rect = self.scene.itemsBoundingRect()
        return QRectF(0, 0, PAGE_W, max(rect.bottom() + 40, 200))

    def export_pdf(self):
        path, _ = QFileDialog.getSaveFileName(self, 'Eksportér PDF', 'regneark.pdf', 'PDF (*.pdf)')
        if not path:
            return
        self.scene.clearSelection()
        w = QPdfWriter(path)
        w.setPageSize(QPageSize(QPageSize.A4))
        w.setResolution(96)
        p = QPainter(w)
        src = self._content_rect()
        page_h = w.height()
        scale = w.width() / PAGE_W
        y = 0
        g, self.show_grid = self.show_grid, False
        while y < src.bottom():
            h = page_h / scale
            self.scene.render(p, QRectF(0, 0, w.width(), page_h), QRectF(0, y, PAGE_W, h))
            y += h
            if y < src.bottom():
                w.newPage()
        p.end()
        self.show_grid = g
        self.statusBar().showMessage(f'PDF eksporteret: {path}', 4000)

    def export_png(self, path=None):
        if not path:
            path, _ = QFileDialog.getSaveFileName(self, 'Eksportér PNG', 'regneark.png', 'PNG (*.png)')
        if not path:
            return
        self.scene.clearSelection()
        src = self._content_rect()
        img = QImage(int(src.width()), int(src.height()), QImage.Format_ARGB32)
        img.fill(Qt.white)
        g, self.show_grid = self.show_grid, False
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        self.scene.render(p, QRectF(img.rect()), src)
        p.end()
        self.show_grid = g
        img.save(path)

    # ---------------------------------------------------------- misc
    def format_result(self):
        d = ResultFormatDialog(self.doc.settings, self)
        if d.exec():
            s = self.doc.settings
            s.decimals, s.exp_threshold, s.origin = d.dec.value(), d.thr.value(), d.org.currentIndex()
            self.changed('Format')

    def set_zoom(self, z):
        z = max(0.3, min(4.0, z))
        self.view.scale(z / self.zoom, z / self.zoom)
        self.zoom = z
        self.statusBar().showMessage(f'Zoom {int(z * 100)} %', 1500)

    def _toggle_grid(self, on):
        self.show_grid = on
        self.scene.update()

    def _toggle_snap(self, on):
        self.snap_to_grid = on

    def _toggle_auto(self, on):
        self.auto_calc = on
        if on:
            self.recalc()

    def open_example(self, name):
        base = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'examples')
        for ext in ('.mpad', '.sm', '.xmcd'):
            path = os.path.join(base, name + ext)
            if os.path.exists(path):
                self.file_open(path)
                return
        QMessageBox.warning(self, APP, f'Eksemplet {name} blev ikke fundet i {base}.\n'
                                       'Byg eksemplerne med:  python examples/build_all.py')

    def show_help(self):
        QMessageBox.information(self, 'Syntaks og genveje', HELP_TEXT)

    def show_about(self):
        QMessageBox.about(self, f'Om {APP}',
                          f'<b>{APP}</b><br>Matematisk regneark i Python/PySide6.<br>'
                          'Læser SMath Studio (.sm), Mathcad 15 (.xmcd) og Mathcad Prime (.mcdx).<br>'
                          'Skriver .mpad, .sm og .xmcd.')

    def closeEvent(self, e):
        if self.maybe_save():
            e.accept()
        else:
            e.ignore()


HELP_TEXT = """Klik på arket for at placere korset, og begynd at skrive – udtrykket vises
straks i matematisk notation (2^x som potens, a/b som brøk, □ for manglende dele).
Enter afslutter, Esc fortryder. Dobbeltklik for at redigere. " starter et tekstområde.
Den komplette hjælpefil med levende eksempler på alle funktioner: Hjælp → Hjælpefil (Shift+F1).

Definition:          x := 5 m       (tast  :  for  := )        global:  g1 ≡ 9.82
Funktion:            f(x) := x^2 + 1
Evaluering:          x =      F = kN (vis i enhed)      symbolsk:  (x+1)^2 →  (Ctrl+.)
Område / indeks:     i := 0 .. 10    t := 0, 0.1 .. 1    v[i] := i^2    M[1, 0]
Matrix:              M := [1, 2; 3, 4]   M^T   M^-1   |M|
Calculus:            int  diff  pdiff  sum  product  limit     ligninger: solve  root  polyroots
Komplekse integraler: int med komplekse grænser   cint(f, z, z0, r)   pathint   residue
Transformationer:    laplace ilaplace  fourier ifourier  ztrans iztrans
Differentialligninger: odesolve(y''(t) + y(t) = 0, y, t, 0, 10, y(0) = 1, y'(0) = 0)
                     dsolve  pdesolve  rkfixed  Rkadapt  Bulstoer  Radau  Stiffb  BDF  multigrid  relax
Signal/filtre:       fft ifft FFT IFFT cfft  butterworth  chebyshev  tf  freqs  bilinear  freqz
Statistik:           mean median var Stdev skew kurt  regress linfit genfit expfit  cspline interp
Fordelinger:         dnorm pnorm qnorm rnorm  (også t, chisq, F, binom, pois, exp, gamma, beta …)
Grafer (Indsæt → Graf): X-Y, polar, kompleks plan, Nyquist, Bode, Smith, 3D-flade, kontur,
                     3D-kurve, vektorfelt, søjler, histogram
Genveje:             \\  √    Ctrl+M matematik   Ctrl+T tekst   Ctrl+2 graf   Ctrl+E funktion
                     Ctrl+U enhed   F9 genberegn   Ctrl+hjul zoom"""


def main(argv=None):
    argv = argv or sys.argv
    app = QApplication(argv)
    app.setApplicationName(APP)
    # Lyst tema uanset Windows' mørke tilstand (som Mathcad/SMath)
    from PySide6.QtGui import QPalette
    app.setStyle('Fusion')
    pal = QPalette()
    for role, col in [(QPalette.Window, '#f0f0f0'), (QPalette.WindowText, '#000000'),
                      (QPalette.Base, '#ffffff'), (QPalette.AlternateBase, '#f5f5f5'),
                      (QPalette.Text, '#000000'), (QPalette.Button, '#f0f0f0'),
                      (QPalette.ButtonText, '#000000'), (QPalette.ToolTipBase, '#ffffdc'),
                      (QPalette.ToolTipText, '#000000'), (QPalette.Highlight, '#3070c0'),
                      (QPalette.HighlightedText, '#ffffff'), (QPalette.PlaceholderText, '#808080')]:
        pal.setColor(role, QColor(col))
    app.setPalette(pal)
    w = MainWindow()
    w.show()

    def excepthook(et, ev, tb):
        import traceback
        msg = ''.join(traceback.format_exception(et, ev, tb))
        sys.stderr.write(msg)
        try:
            QMessageBox.warning(w, APP, f'Der opstod en intern fejl:\n{ev}\n\nArket er ikke lukket.')
        except Exception:
            pass
    sys.excepthook = excepthook
    if len(argv) > 1 and os.path.exists(argv[1]):
        w.file_open(argv[1])
    return app.exec()
