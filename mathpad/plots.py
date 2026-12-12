"""Grafer i stil med Mathcad og SMath: X-Y, polar, kompleks plan, Nyquist, Bode, Smith-kort,
3D-overflade, kontur, 3D-kurve, vektorfelt, søjlediagram og histogram.

En graf beskrives af et spec-dict (gemmes i Region.plot):
    type     : se PLOT_TYPES
    ys       : liste af udtryk (y-akse / r / kompleks størrelse / z(x,y) / u-komponent ...)
    xs       : liste af x-udtryk (valgfri – ellers bruges x-variablen)
    zs       : liste af z-udtryk (3D-kurve)
    x, xmin, xmax : uafhængig variabel og interval (områdevariabel bruges direkte)
    y, ymin, ymax : anden variabel (overflade, kontur, vektorfelt)
    npts     : antal punkter
    style    : line | points | linepoints | dash | step | stem | bar | area
    xlog, ylog, grid, legend, equal : bool
    axmin, axmax, aymin, aymax : aksegrænser ('' = automatisk)
    title, xlabel, ylabel, width, height
    smith    : 'z' (ys er impedanser, normeres med z0) eller 'gamma' (refleksionskoefficient)
    z0       : karakteristisk impedans for Smith-kort
    bins     : antal klasser i histogram
"""
from __future__ import annotations

import numpy as np
import sympy as sp
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from PySide6.QtGui import QImage

from .parser import parse_expr, walk, Id
from .latexfmt import node_latex
from . import units as U

PLOT_TYPES = [
    ('xy', 'X-Y-graf'), ('polar', 'Polargraf'), ('complex', 'Kompleks plan (Argand)'),
    ('nyquist', 'Nyquist-diagram'), ('bode', 'Bode-diagram'), ('smith', 'Smith-kort'),
    ('surface', '3D-overflade'), ('contour', 'Konturplot'), ('curve3d', '3D-kurve / punkter'),
    ('vector', 'Vektorfelt'), ('bar', 'Søjlediagram'), ('hist', 'Histogram'),
]
TYPE_NAMES = dict(PLOT_TYPES)
STYLES = ['line', 'points', 'linepoints', 'dash', 'step', 'stem', 'bar', 'area']
COLORS = ['#c0392b', '#2471a3', '#1e8449', '#7d3c98', '#d68910', '#17202a', '#148f77', '#a04000']
DPI = 100


class PlotError(Exception):
    pass


def default_spec(kind='xy'):
    s = {'type': kind, 'ys': ['sin(x)'], 'xs': [], 'zs': [], 'x': 'x', 'xmin': '-10', 'xmax': '10',
         'y': 'y', 'ymin': '-5', 'ymax': '5', 'npts': 400, 'style': 'line',
         'xlog': False, 'ylog': False, 'grid': True, 'legend': True, 'equal': False,
         'axmin': '', 'axmax': '', 'aymin': '', 'aymax': '',
         'title': '', 'xlabel': '', 'ylabel': '', 'width': 380, 'height': 260,
         'smith': 'z', 'z0': '50', 'bins': 10}
    presets = {
        'polar': {'ys': ['1 + cos(θ)'], 'x': 'θ', 'xmin': '0', 'xmax': '2*π', 'width': 300, 'height': 300},
        'complex': {'ys': ['exp(1i*t)*(1 + t/10)'], 'x': 't', 'xmin': '0', 'xmax': '6*π', 'equal': True},
        'nyquist': {'ys': ['1/((1i*ω)^3 + 2*(1i*ω)^2 + 2*1i*ω + 1)'], 'x': 'ω', 'xmin': '0.01',
                    'xmax': '100', 'xlog': True, 'equal': True},
        'bode': {'ys': ['1/(1 + 1i*f/1000)'], 'x': 'f', 'xmin': '10', 'xmax': '1e6', 'xlog': True,
                 'height': 320},
        'smith': {'ys': ['50 + 1i*2*π*f*1e-8 + 1/(1i*2*π*f*1e-11)'], 'x': 'f', 'xmin': '1e8',
                  'xmax': '1e10', 'xlog': True, 'width': 320, 'height': 320},
        'surface': {'ys': ['sin(x)*cos(y)'], 'xmin': '-3', 'xmax': '3', 'ymin': '-3', 'ymax': '3',
                    'npts': 40, 'height': 300},
        'contour': {'ys': ['x^2 - y^2'], 'xmin': '-2', 'xmax': '2', 'ymin': '-2', 'ymax': '2',
                    'npts': 60, 'height': 300, 'equal': True},
        'curve3d': {'xs': ['cos(t)'], 'ys': ['sin(t)'], 'zs': ['t/10'], 'x': 't', 'xmin': '0',
                    'xmax': '6*π', 'height': 300},
        'vector': {'ys': ['-y', 'x'], 'xmin': '-2', 'xmax': '2', 'ymin': '-2', 'ymax': '2',
                   'npts': 15, 'equal': True, 'width': 300, 'height': 300},
        'bar': {'ys': ['[3; 5; 2; 7]'], 'style': 'bar'},
        'hist': {'ys': ['rnorm(500, 0, 1)'], 'bins': 20},
    }
    s.update(presets.get(kind, {}))
    return s


def normalize(spec):
    """Gamle grafer (kun ys/x/xmin/xmax) -> fuldt spec."""
    s = default_spec(spec.get('type', 'xy'))
    s.update({k: v for k, v in spec.items() if v is not None})
    for k in ('ys', 'xs', 'zs'):
        s[k] = [t for t in (s.get(k) or []) if str(t).strip()]
    return s


# --------------------------------------------------------------- evaluering
def _mag(x):
    return x.subs({b: 1 for b in U.BASE_SYMS})


def _num(engine, env, text, default=None):
    if text is None or str(text).strip() == '':
        if default is None:
            raise PlotError('Manglende grænse')
        return default, sp.Integer(1)
    v = sp.N(engine.ev(parse_expr(str(text)), env, {}))
    num, unit = U.split_unit(v)
    return float(sp.re(num)), unit


def _uses(node, var):
    return any(isinstance(n, Id) and n.name == var for n in walk(node))


def _flat(v):
    if isinstance(v, sp.MatrixBase):
        return np.array([complex(sp.N(_mag(e))) for e in v], dtype=complex)
    return np.array([complex(sp.N(_mag(v)))], dtype=complex)


def sample_var(engine, env, spec, which='x'):
    """Værdier for den uafhængige variabel: områdevariabel, ellers lin/log-fordelte punkter."""
    from .engine import RangeVal
    var = spec[which]
    rv = env.get(var)
    if isinstance(rv, RangeVal):
        vals = rv.values
        unit = next((U.split_unit(sp.N(v))[1] for v in vals if v != 0), sp.Integer(1))
        return np.array([float(sp.re(_mag(sp.N(v)))) for v in vals]), unit, vals
    lo, unit = _num(engine, env, spec[which + 'min'])
    hi, _ = _num(engine, env, spec[which + 'max'])
    n = int(spec.get('npts') or 400)
    if which == 'x' and spec.get('xlog') and lo > 0 and hi > 0:
        xs = np.logspace(np.log10(lo), np.log10(hi), n)
    else:
        xs = np.linspace(lo, hi, n)
    return xs, unit, None


def _vec_modules(expr):
    """numpy-udgaver af de uevaluerede (rent numeriske) funktionskald i expr, til lambdify."""
    from sympy.core.function import AppliedUndef
    from .engine import BUILTIN
    from . import stats as ST
    mods = {}
    for f in expr.atoms(AppliedUndef):
        name = f.func.__name__
        fn = BUILTIN.get(name)
        if fn is None:
            raise ValueError(name)

        def one(*a, _fn=fn):
            args = [sp.Matrix(x) if isinstance(x, np.ndarray) else sp.sympify(complex(x) if np.iscomplexobj(x)
                                                                            and complex(x).imag else float(x))
                    for x in a]
            return complex(sp.N(_mag(_fn(*args))))
        slow = np.vectorize(one, otypes=[complex])
        fast = ST.VEC.get(name)
        if fast is None:
            mods[name] = slow
        else:
            def both(*a, _fast=fast, _slow=slow):
                try:                       # hele arrayet på én gang via scipy
                    return np.asarray(_fast(*a), dtype=complex)
                except Exception:
                    return _slow(*a)
            mods[name] = both
    return [mods, 'numpy', 'scipy'] if mods else ['numpy', 'scipy']


def _sym_eval(engine, node, env, local, syms):
    engine.plot_symbols = set(syms)
    try:
        return sp.N(engine.ev_piecewise(node, env, local))
    finally:
        engine.plot_symbols = None


def eval_1d(engine, env, text, var, xs, unit, raw=None):
    """Udtryk som funktion af var -> kompleks numpy-array (eller vektor hvis udtrykket er en vektor)."""
    node = parse_expr(text)
    if not _uses(node, var):
        v = engine.ev(node, env, {})
        a = _flat(v)
        return a if a.size > 1 else np.full(len(xs), a[0])
    X = sp.Symbol('_px_')
    if raw is None:
        try:
            e = _sym_eval(engine, node, env, {var: X * unit}, {X})
            if not isinstance(e, sp.MatrixBase):
                m = _mag(e)
                if m.free_symbols <= {X}:
                    f = sp.lambdify(X, m, _vec_modules(m))
                    with np.errstate(all='ignore'):
                        r = np.asarray(f(xs.astype(complex) if np.iscomplexobj(xs) else xs), dtype=complex)
                    return np.broadcast_to(r, xs.shape).copy()
        except Exception:
            pass
    out = np.empty(len(xs), dtype=complex)
    for k, xv in enumerate(xs):
        try:
            val = raw[k] if raw is not None else sp.Float(xv) * unit
            r = sp.N(engine.ev(node, env, {var: val}))
            out[k] = complex(_mag(r))
        except Exception:
            out[k] = np.nan
    return out


def eval_2d(engine, env, text, spec):
    node = parse_expr(text)
    xv, yv = spec['x'], spec['y']
    if not _uses(node, xv) and not _uses(node, yv):
        v = engine.ev(node, env, {})
        if isinstance(v, sp.MatrixBase):
            Z = np.array([[complex(sp.N(_mag(v[i, j]))) for j in range(v.cols)] for i in range(v.rows)])
            ny, nx = Z.shape
            return np.arange(nx), np.arange(ny), Z.real
    xs, ux, _ = sample_var(engine, env, {**spec, 'xlog': False}, 'x')
    ys, uy, _ = sample_var(engine, env, spec, 'y')
    XX, YY = np.meshgrid(xs, ys)
    X, Y = sp.Symbol('_px_'), sp.Symbol('_py_')
    try:
        e = _sym_eval(engine, node, env, {xv: X * ux, yv: Y * uy}, {X, Y})
        m = _mag(e)
        if not isinstance(e, sp.MatrixBase) and m.free_symbols <= {X, Y}:
            f = sp.lambdify((X, Y), m, _vec_modules(m))
            with np.errstate(all='ignore'):
                Z = np.broadcast_to(np.asarray(f(XX, YY), dtype=complex), XX.shape)
            return xs, ys, Z.real
    except Exception:
        pass
    Z = np.full(XX.shape, np.nan)
    for i in range(len(ys)):
        for j in range(len(xs)):
            try:
                r = sp.N(engine.ev(node, env, {xv: sp.Float(xs[j]) * ux, yv: sp.Float(ys[i]) * uy}))
                Z[i, j] = complex(_mag(r)).real
            except Exception:
                pass
    return xs, ys, Z


def _label(text, defined):
    try:
        return '$' + node_latex(parse_expr(text), frozenset(defined)) + '$'
    except Exception:
        return text


def _real(a):
    a = np.asarray(a)
    if np.iscomplexobj(a):
        return np.where(np.abs(a.imag) <= 1e-9 * (1 + np.abs(a.real)), a.real, np.nan)
    return a


def _limits(engine, env, spec, ax, x=True, y=True):
    def g(k):
        t = str(spec.get(k, '')).strip()
        return _num(engine, env, t)[0] if t else None
    if x:
        lo, hi = g('axmin'), g('axmax')
        if lo is not None or hi is not None:
            ax.set_xlim(lo, hi)
    if y:
        lo, hi = g('aymin'), g('aymax')
        if lo is not None or hi is not None:
            ax.set_ylim(lo, hi)


def _draw(ax, x, y, style, color, label):
    kw = dict(color=color, label=label)
    if style == 'points':
        ax.plot(x, y, 'o', ms=3.5, **kw)
    elif style == 'linepoints':
        ax.plot(x, y, '-o', lw=1.2, ms=3, **kw)
    elif style == 'dash':
        ax.plot(x, y, '--', lw=1.4, **kw)
    elif style == 'step':
        ax.step(x, y, where='post', lw=1.4, **kw)
    elif style == 'stem':
        m, s, b = ax.stem(x, y, label=label)
        for a in (m, s):
            a.set_color(color)
        b.set_color('#888')
    elif style == 'bar':
        w = np.min(np.diff(np.sort(x))) * 0.8 if len(x) > 1 else 0.8
        ax.bar(x, y, width=w, **kw, alpha=0.85)
    elif style == 'area':
        ax.fill_between(x, y, alpha=0.35, color=color)
        ax.plot(x, y, lw=1.2, **kw)
    else:
        ax.plot(x, y, lw=1.4, **kw)


def _finish(fig):
    fig.tight_layout(pad=0.5)
    fig.canvas.draw()
    w, h = fig.canvas.get_width_height()
    return QImage(bytes(fig.canvas.buffer_rgba()), w, h, QImage.Format_RGBA8888).copy()


def _smith_grid(ax):
    t = np.linspace(0, 2 * np.pi, 400)
    ax.plot(np.cos(t), np.sin(t), color='#444', lw=1.0)
    ax.plot([-1, 1], [0, 0], color='#999', lw=0.6)
    for r in (0.2, 0.5, 1, 2, 5):
        c, rad = r / (1 + r), 1 / (1 + r)
        ax.plot(c + rad * np.cos(t), rad * np.sin(t), color='#bbb', lw=0.6)
        ax.text(c - rad + 0.01, 0.015, f'{r:g}', fontsize=6, color='#777')
    for x in (0.2, 0.5, 1, 2, 5):
        for sgn in (1, -1):
            zz = 1j * sgn * x + np.concatenate([np.linspace(0, 1, 50), np.logspace(0, 3, 150)])
            g = (zz - 1) / (zz + 1)
            ax.plot(g.real, g.imag, color='#bbb', lw=0.6)
        g0 = (1j * x - 1) / (1j * x + 1)
        ax.text(g0.real * 1.06, g0.imag * 1.06, f'{x:g}', fontsize=6, color='#777', ha='center')
    ax.set_xlim(-1.08, 1.08)
    ax.set_ylim(-1.08, 1.08)
    ax.set_aspect('equal')
    ax.axis('off')


# -------------------------------------------------------------- hovedfunktion
def plot_image(spec, engine, env, defined=frozenset()):
    s = normalize(spec)
    kind = s['type']
    W, H = int(s.get('width', 380)), int(s.get('height', 260))
    fig = Figure(figsize=(W / DPI, H / DPI), dpi=DPI)
    FigureCanvasAgg(fig)
    lab = lambda t: _label(t, defined)

    if kind in ('surface', 'contour', 'vector'):
        if kind == 'vector':
            if len(s['ys']) < 2:
                raise PlotError('Vektorfelt kræver to udtryk: u(x, y) og v(x, y)')
            xs, ys, Uv = eval_2d(engine, env, s['ys'][0], s)
            _, _, Vv = eval_2d(engine, env, s['ys'][1], s)
            ax = fig.add_subplot(111)
            XX, YY = np.meshgrid(xs, ys)
            M = np.hypot(Uv, Vv)
            ax.quiver(XX, YY, Uv, Vv, M, cmap='viridis', angles='xy', pivot='mid')
            ax.set_aspect('equal') if s.get('equal') else None
            ax.grid(bool(s.get('grid')), color='#ddd', lw=0.5)
            ax.set_xlabel(s.get('xlabel') or s['x'], fontsize=8)
            ax.set_ylabel(s.get('ylabel') or s['y'], fontsize=8)
        else:
            xs, ys, Z = eval_2d(engine, env, s['ys'][0], s)
            XX, YY = np.meshgrid(xs, ys)
            if kind == 'surface':
                ax = fig.add_subplot(111, projection='3d')
                ax.plot_surface(XX, YY, Z, cmap='viridis', linewidth=0.2, edgecolor='#555', alpha=0.95)
                ax.set_xlabel(s.get('xlabel') or s['x'], fontsize=8)
                ax.set_ylabel(s.get('ylabel') or s['y'], fontsize=8)
                ax.set_zlabel(lab(s['ys'][0]), fontsize=8)
            else:
                ax = fig.add_subplot(111)
                cf = ax.contourf(XX, YY, Z, levels=20, cmap='viridis')
                cs = ax.contour(XX, YY, Z, levels=10, colors='k', linewidths=0.5)
                ax.clabel(cs, fontsize=6)
                fig.colorbar(cf, ax=ax, shrink=0.9)
                if s.get('equal'):
                    ax.set_aspect('equal')
                ax.set_xlabel(s.get('xlabel') or s['x'], fontsize=8)
                ax.set_ylabel(s.get('ylabel') or s['y'], fontsize=8)
        ax.tick_params(labelsize=7)
        if s.get('title'):
            ax.set_title(s['title'], fontsize=9)
        return _finish(fig)

    if kind == 'curve3d':
        ax = fig.add_subplot(111, projection='3d')
        xs, ux, raw = sample_var(engine, env, s, 'x')
        for k, yt in enumerate(s['ys']):
            X = _real(eval_1d(engine, env, s['xs'][k] if k < len(s['xs']) else s['x'], s['x'], xs, ux, raw))
            Y = _real(eval_1d(engine, env, yt, s['x'], xs, ux, raw))
            Z = _real(eval_1d(engine, env, s['zs'][k] if k < len(s['zs']) else '0', s['x'], xs, ux, raw))
            c = COLORS[k % len(COLORS)]
            if s.get('style') in ('points', 'linepoints'):
                ax.scatter(X, Y, Z, color=c, s=8)
            if s.get('style') != 'points':
                ax.plot(X, Y, Z, color=c, lw=1.3)
        ax.tick_params(labelsize=7)
        if s.get('title'):
            ax.set_title(s['title'], fontsize=9)
        return _finish(fig)

    if kind == 'hist':
        ax = fig.add_subplot(111)
        for k, yt in enumerate(s['ys']):
            data = _real(_flat(engine.ev(parse_expr(yt), env, {})))
            ax.hist(data[np.isfinite(data)], bins=int(s.get('bins') or 10), alpha=0.75,
                    color=COLORS[k % len(COLORS)], edgecolor='white', label=lab(yt))
        ax.grid(bool(s.get('grid')), color='#ddd', lw=0.5)
        if s.get('legend') and len(s['ys']) > 1:
            ax.legend(fontsize=7)
        ax.set_xlabel(s.get('xlabel', ''), fontsize=8)
        ax.set_ylabel(s.get('ylabel') or 'Antal', fontsize=8)
        _limits(engine, env, s, ax)
        ax.tick_params(labelsize=7)
        if s.get('title'):
            ax.set_title(s['title'], fontsize=9)
        return _finish(fig)

    xs, ux, raw = sample_var(engine, env, s, 'x')
    traces = []
    for k, yt in enumerate(s['ys']):
        Y = eval_1d(engine, env, yt, s['x'], xs, ux, raw)
        if k < len(s['xs']):
            X = eval_1d(engine, env, s['xs'][k], s['x'], xs, ux, raw)
        elif len(Y) != len(xs):
            X = np.arange(len(Y), dtype=float)
        else:
            X = xs
        traces.append((yt, X, Y))

    if kind == 'bode':
        ax1 = fig.add_subplot(211)
        ax2 = fig.add_subplot(212, sharex=ax1)
        for k, (yt, X, Y) in enumerate(traces):
            c = COLORS[k % len(COLORS)]
            with np.errstate(all='ignore'):
                ax1.plot(_real(X), 20 * np.log10(np.abs(Y)), color=c, lw=1.4, label=lab(yt))
                ax2.plot(_real(X), np.degrees(np.unwrap(np.angle(Y))), color=c, lw=1.4)
        for ax in (ax1, ax2):
            ax.set_xscale('log' if s.get('xlog', True) else 'linear')
            ax.grid(True, which='both', color='#ddd', lw=0.5)
            ax.tick_params(labelsize=7)
        ax1.set_ylabel('|H| [dB]', fontsize=8)
        ax2.set_ylabel('∠H [°]', fontsize=8)
        ax2.set_xlabel(s.get('xlabel') or s['x'], fontsize=8)
        if s.get('legend') and len(traces) > 1:
            ax1.legend(fontsize=7)
        if s.get('title'):
            ax1.set_title(s['title'], fontsize=9)
        return _finish(fig)

    if kind == 'polar':
        ax = fig.add_subplot(111, projection='polar')
        for k, (yt, X, Y) in enumerate(traces):
            _draw(ax, _real(X), _real(Y), s.get('style', 'line'), COLORS[k % len(COLORS)], lab(yt))
        ax.tick_params(labelsize=7)
        if s.get('legend') and len(traces) > 1:
            ax.legend(fontsize=7, loc='lower left', bbox_to_anchor=(0.85, 0.9))
        if s.get('title'):
            ax.set_title(s['title'], fontsize=9)
        return _finish(fig)

    if kind == 'smith':
        ax = fig.add_subplot(111)
        _smith_grid(ax)
        z0, _ = _num(engine, env, s.get('z0') or '50')
        for k, (yt, X, Y) in enumerate(traces):
            G = Y if s.get('smith') == 'gamma' else (Y / z0 - 1) / (Y / z0 + 1)
            st = s.get('style', 'line')
            _draw(ax, G.real, G.imag, st if st in ('line', 'points', 'linepoints', 'dash') else 'line',
                  COLORS[k % len(COLORS)], lab(yt))
            ok = np.isfinite(G)
            if ok.any():
                ax.plot(G.real[ok][0], G.imag[ok][0], 'o', color=COLORS[k % len(COLORS)], ms=4)
        if s.get('legend') and len(traces) > 1:
            ax.legend(fontsize=7, loc='upper right')
        if s.get('title'):
            ax.set_title(s['title'], fontsize=9)
        return _finish(fig)

    ax = fig.add_subplot(111)
    if kind in ('complex', 'nyquist'):
        for k, (yt, X, Y) in enumerate(traces):
            c = COLORS[k % len(COLORS)]
            _draw(ax, Y.real, Y.imag, s.get('style', 'line'), c, lab(yt))
            if kind == 'nyquist':
                ax.plot(Y.real, -Y.imag, '--', color=c, lw=0.9, alpha=0.6)
                ok = np.where(np.isfinite(Y))[0]
                if len(ok) > 2:
                    i = ok[len(ok) // 3]
                    ax.annotate('', xy=(Y.real[i + 1], Y.imag[i + 1]), xytext=(Y.real[i], Y.imag[i]),
                                arrowprops=dict(arrowstyle='->', color=c))
        if kind == 'nyquist':
            ax.plot([-1], [0], 'r+', ms=10, mew=1.5)
        ax.set_xlabel(s.get('xlabel') or 'Re', fontsize=8)
        ax.set_ylabel(s.get('ylabel') or 'Im', fontsize=8)
        if s.get('equal', True):
            ax.set_aspect('equal', adjustable='datalim')
    elif kind == 'bar':
        n = len(traces)
        for k, (yt, X, Y) in enumerate(traces):
            Xr = _real(X)
            w = 0.8 / n
            ax.bar(Xr + (k - (n - 1) / 2) * w, _real(Y), width=w, color=COLORS[k % len(COLORS)],
                   label=lab(yt), alpha=0.9)
        ax.set_xlabel(s.get('xlabel') or '', fontsize=8)
        ax.set_ylabel(s.get('ylabel') or '', fontsize=8)
    else:   # xy
        for k, (yt, X, Y) in enumerate(traces):
            _draw(ax, _real(X), _real(Y), s.get('style', 'line'), COLORS[k % len(COLORS)], lab(yt))
        ax.set_xlabel(s.get('xlabel') or (lab(s['xs'][0]) if s['xs'] else s['x']), fontsize=8)
        if s.get('ylabel'):
            ax.set_ylabel(s['ylabel'], fontsize=8)
        if s.get('xlog'):
            ax.set_xscale('log')
        if s.get('ylog'):
            ax.set_yscale('log')
        if s.get('equal'):
            ax.set_aspect('equal', adjustable='datalim')
    if not s.get('xlog') and not s.get('ylog'):
        ax.axhline(0, color='#888', lw=0.6)
        ax.axvline(0, color='#888', lw=0.6)
    if s.get('grid', True):
        ax.grid(True, which='both', color='#ddd', lw=0.5)
    if s.get('legend') and len(traces) > 1:
        ax.legend(fontsize=7)
    if s.get('title'):
        ax.set_title(s['title'], fontsize=9)
    _limits(engine, env, s, ax)
    ax.tick_params(labelsize=7)
    return _finish(fig)


def empty_image(spec, msg=''):
    s = normalize(spec)
    fig = Figure(figsize=(int(s['width']) / DPI, int(s['height']) / DPI), dpi=DPI)
    FigureCanvasAgg(fig)
    ax = fig.add_subplot(111)
    ax.text(0.5, 0.5, TYPE_NAMES.get(s['type'], 'Graf'), ha='center', va='center', color='#999')
    ax.set_xticks([]); ax.set_yticks([])
    return _finish(fig)
