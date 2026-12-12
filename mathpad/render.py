"""Gengivelse af matematik (matplotlib mathtext) og grafer til QImage."""
import io
import matplotlib
matplotlib.use('Agg')
from matplotlib import rcParams
from matplotlib.mathtext import math_to_image
from matplotlib.font_manager import FontProperties
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg

from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QImage, QPainter, QPen, QColor, QFont, QFontMetrics

rcParams['mathtext.fontset'] = 'dejavusans'
FONT_SIZE = 12
DPI = 100
_cache = {}


def _text_image(text, color='#000000', size=FONT_SIZE, mono=False):
    f = QFont('DejaVu Sans Mono' if mono else 'DejaVu Sans')
    f.setPixelSize(int(size * DPI / 72))
    fm = QFontMetrics(f)
    w = max(4, fm.horizontalAdvance(text) + 4)
    h = fm.height() + 2
    img = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.TextAntialiasing)
    p.setFont(f)
    p.setPen(QColor(color))
    p.drawText(2, fm.ascent() + 1, text)
    p.end()
    return img


def latex_image(tex, color='#000000', size=FONT_SIZE):
    key = (tex, color, size)
    if key in _cache:
        return _cache[key]
    buf = io.BytesIO()
    try:
        fig = Figure(figsize=(0.01, 0.01))
        FigureCanvasAgg(fig)
        fig.text(0, 0, f'${tex}$', fontsize=size, color=color)
        fig.savefig(buf, dpi=DPI, format='png', transparent=True, bbox_inches='tight', pad_inches=0.04)
        img = QImage.fromData(buf.getvalue(), 'PNG')
        if img.isNull():
            raise ValueError
    except Exception:
        img = _text_image(tex, color, size)
    if len(_cache) > 4000:
        _cache.clear()
    _cache[key] = img
    return img


def hconcat(images, gap=2):
    images = [i for i in images if i is not None and not i.isNull()]
    if not images:
        return QImage(1, 1, QImage.Format_ARGB32_Premultiplied)
    w = sum(i.width() for i in images) + gap * (len(images) - 1)
    h = max(i.height() for i in images)
    out = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
    out.fill(Qt.transparent)
    p = QPainter(out)
    x = 0
    for i in images:
        p.drawImage(x, (h - i.height()) // 2, i)
        x += i.width() + gap
    p.end()
    return out


def matrix_image(cells, color='#000000', max_rows=24, max_cols=12):
    trunc_r = len(cells) > max_rows
    trunc_c = len(cells[0]) > max_cols
    cells = [row[:max_cols] + ([r'\cdots'] if trunc_c else []) for row in cells[:max_rows]]
    if trunc_r:
        cells.append([r'\vdots'] * len(cells[0]))
    imgs = [[latex_image(c, color) for c in row] for row in cells]
    padx, pady, br = 6, -2, 6
    colw = [max(imgs[r][c].width() for r in range(len(imgs))) for c in range(len(imgs[0]))]
    rowh = [max(i.height() for i in row) for row in imgs]
    W = sum(colw) + padx * (len(colw) - 1) + 2 * br + 8
    H = sum(rowh) + pady * (len(rowh) + 1)
    out = QImage(W, H, QImage.Format_ARGB32_Premultiplied)
    out.fill(Qt.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.Antialiasing)
    y = pady
    for r, row in enumerate(imgs):
        x = br + 4
        for c, img in enumerate(row):
            p.drawImage(x + colw[c] - img.width(), y + (rowh[r] - img.height()) // 2, img)  # højrejusteret
            x += colw[c] + padx
        y += rowh[r] + pady
    pen = QPen(QColor(color), 1.3)
    p.setPen(pen)
    for xa, xb in ((1, br), (W - 2, W - 1 - br)):
        p.drawLine(QPointF(xa, 1), QPointF(xa, H - 1))
        p.drawLine(QPointF(xa, 1), QPointF(xb, 1))
        p.drawLine(QPointF(xa, H - 1), QPointF(xb, H - 1))
    p.end()
    return out


def blocks_image(blocks, color='#000000'):
    imgs = []
    for kind, val in blocks:
        if kind == 'latex':
            imgs.append(latex_image(val, color))
        elif kind == 'matrix':
            imgs.append(matrix_image(val, color))
    return hconcat(imgs)


COLORS = ['#c0392b', '#2471a3', '#1e8449', '#7d3c98', '#d68910', '#17202a']


def plot_image(xs, ys_list, labels, width=360, height=240, title='', xlabel='', grid=True):
    fig = Figure(figsize=(width / DPI, height / DPI), dpi=DPI)
    FigureCanvasAgg(fig)
    ax = fig.add_subplot(111)
    for k, (ys, lab) in enumerate(zip(ys_list, labels)):
        ax.plot(xs, ys, color=COLORS[k % len(COLORS)], lw=1.4, label=lab)
    ax.axhline(0, color='#888', lw=0.6)
    ax.axvline(0, color='#888', lw=0.6)
    if grid:
        ax.grid(True, color='#ddd', lw=0.5)
    if xlabel:
        ax.set_xlabel(xlabel, fontsize=9)
    if title:
        ax.set_title(title, fontsize=10)
    if len(labels) > 1:
        ax.legend(fontsize=8)
    ax.tick_params(labelsize=8)
    fig.tight_layout(pad=0.4)
    fig.canvas.draw()
    w, h = fig.canvas.get_width_height()
    buf = bytes(fig.canvas.buffer_rgba())
    return QImage(buf, w, h, QImage.Format_RGBA8888).copy()


# ----------------------------------------------- AST -> billede (med matricer)
def _has_matrix(n):
    from .parser import walk, Matrix
    return any(isinstance(x, Matrix) for x in walk(n))


def _bracket_image(inner, color, kind='()'):
    """Omslut et billede med parenteser/lodrette streger i fuld højde."""
    h = inner.height() + 4
    bw = 7 if kind != '||' else 4
    out = QImage(inner.width() + 2 * bw + 2, h, QImage.Format_ARGB32_Premultiplied)
    out.fill(Qt.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor(color), 1.2))
    p.drawImage(bw + 1, 2, inner)
    W = out.width()
    if kind == '||':
        p.drawLine(QPointF(2, 1), QPointF(2, h - 1))
        p.drawLine(QPointF(W - 3, 1), QPointF(W - 3, h - 1))
    else:
        p.drawArc(QRectF(2, 1, 10, h - 2), 100 * 16, 160 * 16)
        p.drawArc(QRectF(W - 12, 1, 10, h - 2), -80 * 16, 160 * 16)
    p.end()
    return out


def _sup_image(base, sup):
    W = base.width() + sup.width()
    rise = max(sup.height() - base.height() // 3, 0)
    H = base.height() + rise
    out = QImage(W, H, QImage.Format_ARGB32_Premultiplied)
    out.fill(Qt.transparent)
    p = QPainter(out)
    p.drawImage(0, rise, base)
    p.drawImage(base.width(), 0, sup)
    p.end()
    return out


def _frac_image(num, den, color):
    W = max(num.width(), den.width()) + 6
    H = num.height() + den.height() + 5
    out = QImage(W, H, QImage.Format_ARGB32_Premultiplied)
    out.fill(Qt.transparent)
    p = QPainter(out)
    p.drawImage((W - num.width()) // 2, 0, num)
    p.setPen(QPen(QColor(color), 1.1))
    p.drawLine(QPointF(1, num.height() + 2), QPointF(W - 1, num.height() + 2))
    p.drawImage((W - den.width()) // 2, num.height() + 5, den)
    p.end()
    return out


_OPTEX = {'+': '+', '-': '-', '*': r'\cdot', '<': '<', '>': '>', '<=': r'\leq', '>=': r'\geq',
          '==': '=', '!=': r'\neq'}


def vstack(images, gap=3, indent=0):
    images = [i for i in images if i is not None and not i.isNull()]
    if not images:
        return QImage(1, 1, QImage.Format_ARGB32_Premultiplied)
    W = max(i.width() for i in images) + indent
    H = sum(i.height() for i in images) + gap * (len(images) - 1)
    out = QImage(W, H, QImage.Format_ARGB32_Premultiplied)
    out.fill(Qt.transparent)
    p = QPainter(out)
    y = 0
    for i in images:
        p.drawImage(indent, y, i)
        y += i.height() + gap
    p.end()
    return out


def _bar_image(inner, color):
    """Mathcad-programblok: lodret streg til venstre for sætningerne."""
    out = QImage(inner.width() + 8, inner.height() + 4, QImage.Format_ARGB32_Premultiplied)
    out.fill(Qt.transparent)
    p = QPainter(out)
    p.setPen(QPen(QColor(color), 1.4))
    p.drawLine(QPointF(2, 1), QPointF(2, out.height() - 1))
    p.drawImage(7, 2, inner)
    p.end()
    return out


def _is_prog(n):
    from .parser import Call, Assign, Id, PROGRAM_FUNCS
    return isinstance(n, Assign) or (isinstance(n, Call) and (n.name in PROGRAM_FUNCS or (
        n.name == 'if' and (len(n.args) == 2 or any(_has_prog(a) for a in n.args[1:]))))) or \
        (isinstance(n, Id) and n.name in ('break', 'continue'))


def _has_prog(n):
    from .parser import walk
    return any(_is_prog(x) for x in walk(n))


def program_image(n, L, color='#000000'):
    """Programkonstruktioner som i Mathcad: blokke med lodret streg, ←, if/otherwise, for, while."""
    from .parser import Call, Assign, Id
    img = lambda c: program_image(c, L, color) if _has_prog(c) else node_image(c, L, color)
    kw = lambda t: latex_image(r'\ \mathbf{%s}\ ' % t, color)

    def block(c):
        i = img(c)
        return _bar_image(i, color) if isinstance(c, Call) and c.name == 'program' else i
    if isinstance(n, Assign):
        return hconcat([img(n.lhs), latex_image(r'\ \leftarrow\ ', color), img(n.rhs)], gap=0)
    if isinstance(n, Id):
        return latex_image(r'\mathbf{%s}' % n.name, color)
    a = n.args
    if n.name == 'program':
        return _bar_image(vstack([img(s) for s in a]), color)
    if n.name == 'if' and len(a) == 2:
        return hconcat([block(a[1]), kw('if'), img(a[0])], gap=0)
    if n.name == 'if' and len(a) == 3:
        return vstack([hconcat([block(a[1]), kw('if'), img(a[0])], gap=0),
                       hconcat([block(a[2]), kw('otherwise')], gap=0)])
    if n.name == 'otherwise' and len(a) == 1:
        return hconcat([block(a[0]), kw('otherwise')], gap=0)
    if n.name == 'while' and len(a) == 2:
        return vstack([hconcat([kw('while'), img(a[0])], gap=0), _bar_image(img(a[1]), color)], indent=0)
    if n.name == 'for' and len(a) == 3:
        head = hconcat([kw('for'), img(a[0]), latex_image(r'\ \in\ ', color), img(a[1])], gap=0)
        return vstack([head, _bar_image(img(a[2]), color)])
    if n.name == 'for' and len(a) == 4:
        head = hconcat([kw('for'), img(a[0]), latex_image(r';\ ', color), img(a[1]),
                        latex_image(r';\ ', color), img(a[2])], gap=0)
        return vstack([head, _bar_image(img(a[3]), color)])
    if n.name == 'return':
        return hconcat([kw('return')] + [img(x) for x in a], gap=0)
    if n.name == 'onerror' and len(a) == 2:
        return hconcat([block(a[0]), kw(r'on\ error'), block(a[1])], gap=0)
    if isinstance(n, Call):                     # fx sum(...) med et program inde i
        from .latexfmt import func_latex
        parts = []
        for k, x in enumerate(a):
            if k:
                parts.append(latex_image(',', color))
            parts.append(img(x))
        return hconcat([latex_image(func_latex(n.name), color), _bracket_image(hconcat(parts), color)], gap=0)
    return latex_image(L(n), color)


def node_image(n, L, color='#000000'):
    """Gengiv en AST-node. Udtryk uden matricer -> mathtext; med matricer sammensættes
    billedet, så matricer vises som rigtige matricer (som i Mathcad)."""
    from .parser import Matrix, Bin, Neg, Call, Index, Abs, prec, PREC
    if _has_prog(n):
        if _is_prog(n) or isinstance(n, Call):
            return program_image(n, L, color)
    if not _has_matrix(n) and not _has_prog(n):
        return latex_image(L(n), color)
    img = lambda c: node_image(c, L, color)

    def wrapped(c, p, strict=False):
        cp = prec(c)
        i = img(c)
        return _bracket_image(i, color) if (cp < p or (strict and cp == p)) else i

    if isinstance(n, Matrix):
        if any(_has_matrix(e) for r in n.rows for e in r):
            return latex_image(L(n), color)
        return matrix_image([[L(c) for c in row] for row in n.rows], color)
    if isinstance(n, Bin):
        p = prec(n)
        if n.op == '/':
            return _frac_image(img(n.a), img(n.b), color)
        if n.op == '^':
            from .parser import Id
            sup = r'\mathrm{T}' if isinstance(n.b, Id) and n.b.name == 'T' else L(n.b)
            return _sup_image(wrapped(n.a, p + 1), latex_image(sup, color, size=FONT_SIZE - 3))
        return hconcat([wrapped(n.a, p), latex_image(_OPTEX.get(n.op, n.op), color),
                        wrapped(n.b, p, n.op == '-')])
    if isinstance(n, Neg):
        return hconcat([latex_image('-', color), wrapped(n.a, PREC['neg'] + 1)], gap=0)
    if isinstance(n, Abs):
        return _bracket_image(img(n.a), color, '||')
    if isinstance(n, Index):
        return hconcat([wrapped(n.base, PREC['post']),
                        latex_image(r'_{%s}' % ','.join(L(a) for a in n.idx), color)], gap=0)
    if isinstance(n, Call):
        from .latexfmt import func_latex
        fn = func_latex(n.name)
        parts = []
        for k, a in enumerate(n.args):
            if k:
                parts.append(latex_image(',', color))
            parts.append(img(a))
        return hconcat([latex_image(fn, color), _bracket_image(hconcat(parts), color)], gap=0)
    return latex_image(L(n), color)