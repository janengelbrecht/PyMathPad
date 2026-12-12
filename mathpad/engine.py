"""Beregningsmotor: evaluerer regioner i Mathcad-rækkefølge (top->bund, venstre->højre)."""
from __future__ import annotations
import itertools
from collections import ChainMap
from dataclasses import dataclass, field
from typing import Any, List, Optional

import numpy as np
import sympy as sp

from .parser import (Num, Id, Str, Bin, Neg, Fact, Call, Index, Range, Matrix, Abs, Assign, Stmt,
                     walk, children, parse_statement, parse_expr, ParseError, is_program, CMP)
from . import units as U
from . import mcfuncs as MC
from . import ode as ODE
from . import stats as ST
from .latexfmt import node_latex, fmt_number


class EvalError(Exception):
    pass


class UserFunc:
    def __init__(self, name, params, body, env):
        self.name, self.params, self.body, self.env = name, params, body, env


# Kontrolsignaler i programmer (BaseException, så brede 'except Exception' ikke sluger dem)
class _Break(BaseException):
    pass


class _Continue(BaseException):
    pass


class _Return(BaseException):
    def __init__(self, value):
        self.value = value


_OWNED = '\x00owned'          # nøgle i et lokalt miljø: matricer programmet selv ejer (må ændres på stedet)
MAX_LOOP = 1_000_000


class StrSym(sp.Symbol):
    """En tekststreng som element i en matrix (sympy-matricer kan kun rumme sympy-objekter)."""
    is_string = True

    def __new__(cls, text):
        return super().__new__(cls, '\x01' + text)

    @property
    def text(self):
        return self.name[1:]

    def __getnewargs__(self):
        return (self.text,)


def _to_cell(v):
    return StrSym(str(v)) if isinstance(v, str) else v


def _from_cell(v):
    return SStr(v.text) if isinstance(v, StrSym) else v


def _real_syms(v):
    """Frie symboler bortset fra enheder og strenge."""
    return {s for s in v.free_symbols if not isinstance(s, StrSym)} - U.BASE_SYMS


class RangeVal:
    def __init__(self, values):
        self.values = values


class SStr(str):
    pass


@dataclass
class Settings:
    decimals: int = 3
    exp_threshold: int = 3
    origin: int = 0
    mathcad_constants: bool = False      # ark importeret fra Mathcad: γ = Eulers konstant, når γ er udefineret


@dataclass
class Result:
    ok: bool = True
    error: str = ''
    blocks: list = field(default_factory=list)   # [('latex', s) | ('matrix', [[s]])]
    scalar: Optional[tuple] = None                # (complex, unit_monomial)
    matrix: Optional[list] = None                 # [[(complex, unit)]]
    sym: Any = None


def _is_num(x):
    try:
        return not isinstance(x, (sp.MatrixBase, UserFunc, RangeVal, str)) and \
            sp.sympify(x).is_number
    except Exception:
        return False


def _to_int(v, what='Indeks'):
    v = sp.N(v)
    if not v.is_number or abs(float(sp.re(v)) - round(float(sp.re(v)))) > 1e-9:
        raise EvalError(f'{what} skal være et heltal')
    return int(round(float(sp.re(v))))


from sympy.functions.elementary.piecewise import ExprCondPair as _ECP  # noqa: E402


class _FastPair(_ECP):
    """Som sympys ExprCondPair, men uden at folde Piecewise i betingelsen om til ITE
    (det løser uligheder symbolsk og kan tage minutter)."""
    def __new__(cls, expr, cond):
        cond = sp.true if cond is True or cond == True else sp.false if cond is False or cond == False else cond
        return sp.Tuple.__new__(cls, sp.sympify(expr), cond)


class FastPiecewise(sp.Piecewise):
    """Piecewise fra if-programmer: kun de enkleste forenklinger (falske betingelser fjernes,
    en sand betingelse afslutter), så store betingelser ikke analyseres symbolsk."""
    def __new__(cls, *args, **kw):
        pairs = []
        for a in args:
            e, c = (a.args if isinstance(a, _ECP) else a)
            p = _FastPair(e, c)
            if p.cond is sp.false:
                continue
            pairs.append(p)
            if p.cond is sp.true:
                break
        if not pairs:
            return sp.nan
        if pairs[0].cond is sp.true:
            return pairs[0].expr
        return sp.Basic.__new__(cls, *pairs)

    def _eval_evalf(self, prec):
        from mpmath.libmp import prec_to_dps
        n = prec_to_dps(prec)
        return self.func(*[(sp.N(a.expr, n), a.cond) for a in self.args])


# sympys printere (lambdify, LaTeX) vælger metode efter klassenavnet: samme navn som Piecewise
FastPiecewise.__name__ = 'Piecewise'


def _numeric_derivatives(body, x):
    """Erstat uevaluerede afledte (af numeriske funktioner, fx fra Odesolve) med implementerede
    funktioner, der regner en differenskvotient – så kan udtrykket stadig lambdify'es.
    None, hvis en afledt ikke kan håndteres."""
    from sympy.utilities.lambdify import implemented_function
    rep = {}
    for d in body.atoms(sp.Derivative):
        vc = d.variable_count
        if len(vc) != 1 or vc[0][0] != x or vc[0][1] not in (1, 2) or (d.expr.free_symbols - {x}):
            return None
        k = vc[0][1]
        try:
            g1 = sp.lambdify(x, d.expr, 'math')
            g2 = sp.lambdify(x, d.expr, 'numpy')
        except Exception:
            return None

        def gm(t, _a=g1, _b=g2):
            try:
                return _a(t)
            except (ValueError, ZeroDivisionError, OverflowError, TypeError):
                with np.errstate(all='ignore'):
                    v = complex(_b(t))
                if not np.isfinite(v):
                    raise ValueError('ikke defineret')
                return v.real

        def deriv(t, _g=gm, _k=k):
            t = float(t)
            h = (1e-4 if _k == 1 else 1e-3) * max(1.0, abs(t))
            try:
                f = [float(_g(t + j * h)) for j in (-2, -1, 1, 2)]
                if _k == 1:
                    return (f[0] - 8 * f[1] + 8 * f[2] - f[3]) / (12 * h)
                return (-f[0] + 16 * f[1] - 30 * float(_g(t)) + 16 * f[2] - f[3]) / (12 * h * h)
            except Exception:          # ved kanten af definitionsområdet: ensidet
                try:
                    s, f = 1, [float(_g(t + j * h)) for j in (0, 1, 2)]
                except Exception:
                    s, f = -1, [float(_g(t - j * h)) for j in (0, 1, 2)]
                if _k == 1:
                    return s * (-3 * f[0] + 4 * f[1] - f[2]) / (2 * h)
                return (f[0] - 2 * f[1] + f[2]) / (h * h)
        rep[d] = implemented_function(f'_nd_{id(d)}_{len(rep)}', deriv)(x)
    return body.xreplace(rep)


def _mag(x):
    """Numerisk størrelse i SI (enheder sat til 1)."""
    return x.subs({b: 1 for b in U.BASE_SYMS})


def _flat(args):
    out = []
    for a in args:
        if isinstance(a, sp.MatrixBase):
            out.extend(list(a))
        elif isinstance(a, RangeVal):
            out.extend(a.values)
        else:
            out.append(a)
    return out


def _vec(x):
    if not isinstance(x, sp.MatrixBase):
        raise EvalError('Argumentet skal være en vektor')
    return x


def _linterp(vx, vy, x):
    xs = np.array([float(_mag(v)) for v in _vec(vx)])
    ys = np.array([float(_mag(v)) for v in _vec(vy)])
    return sp.Float(np.interp(float(_mag(x)), xs, ys))


def _submatrix(M, r1, r2, c1, c2, o):
    return M[_to_int(r1) - o:_to_int(r2) - o + 1, _to_int(c1) - o:_to_int(c2) - o + 1]


def _stdev(*a):
    v = _flat(a)
    mu = sum(v) / len(v)
    return sp.sqrt(sum((x - mu) ** 2 for x in v) / len(v))


def _Stdev(*a):
    v = _flat(a)
    mu = sum(v) / len(v)
    return sp.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))


def _median(*a):
    v = sorted(_flat(a), key=lambda t: float(_mag(sp.N(t))))
    n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


def _sort(v):
    v = _vec(v)
    return sp.Matrix(sorted(list(v), key=lambda t: float(_mag(sp.N(t)))))



def _np_numeric(M):
    """sympy-matrix -> numpy-array hvis alle elementer er rene tal (uden enheder), ellers None."""
    if not isinstance(M, sp.MatrixBase):
        return None
    cached = getattr(M, '_np', None)
    if cached is not None and cached.shape == (M.rows, M.cols):
        return cached
    try:
        a = np.array(M.tolist(), dtype=float)
    except (TypeError, ValueError):
        try:
            a = np.array(M.evalf().tolist(), dtype=complex)
        except (TypeError, ValueError):
            return None
        if np.all(a.imag == 0):
            a = a.real
    try:
        M._np = a
    except AttributeError:
        pass
    return a


def _from_np(a):
    a = np.atleast_2d(a) if np.ndim(a) else a
    if np.ndim(a) == 0:
        return sp.sympify(complex(a)) if np.iscomplexobj(a) else sp.Float(float(a))
    if np.iscomplexobj(a):
        if np.all(np.abs(a.imag) < 1e-14 * (1 + np.abs(a.real))):
            a = a.real
        else:
            return sp.Matrix(a.shape[0], a.shape[1],
                             lambda i, j: sp.Float(a[i, j].real) + sp.I * sp.Float(a[i, j].imag))
    from mpmath.libmp import from_float
    a = np.asarray(a, dtype=float)
    M = sp.MutableDenseMatrix._new(a.shape[0], a.shape[1],
                                   [sp.Float._new(from_float(float(x)), 53) for x in a.flat], copy=False)
    try:
        M._np = np.array(a, dtype=float)
    except AttributeError:
        pass
    return M


def _np_scalar(x):
    try:
        if isinstance(x, sp.MatrixBase):
            return None
        v = complex(x)
        return v.real if v.imag == 0 else v
    except TypeError:
        return None


BIG = 8   # over denne størrelse bruges numpy til matrixalgebra


def _det(M):
    M = _vec(M)
    a = _np_numeric(M)
    if a is not None and M.rows > BIG:
        sign, logdet = np.linalg.slogdet(a)
        if np.isneginf(logdet):
            return sp.Integer(0)
        sg = sp.Float(float(np.real(sign))) if np.isreal(sign) else sp.sympify(complex(sign))
        return sg * sp.exp(sp.Float(float(logdet), 17))
    return M.det()


def _inv(M):
    a = _np_numeric(M)
    if a is not None and M.rows > BIG:
        return _from_np(np.linalg.inv(a))
    return M.inv()


def _lsolve(M, v):
    a, b = _np_numeric(_vec(M)), _np_numeric(_vec(v))
    if a is not None and b is not None and M.rows > BIG:
        return _from_np(np.linalg.solve(a, b))
    return M.LUsolve(v)


def _matmul(a, b):
    A, B = _np_numeric(a), _np_numeric(b)
    if A is not None and B is not None and max(a.rows, a.cols, b.cols) > BIG:
        return _from_np(A @ B)
    return a * b


def _eig(M):
    a = _np_numeric(_vec(M))
    if a is None:
        return sp.Matrix(list(_vec(M).eigenvals(multiple=True)))
    return _from_np(np.linalg.eigvals(a).reshape(-1, 1))


def _eigvecs(M):
    a = _np_numeric(_vec(M))
    if a is None:
        raise EvalError('eigenvecs kræver en numerisk matrix')
    return _from_np(np.linalg.eig(a)[1])


def _fft(v, inverse=False):
    a = _np_numeric(_vec(v))
    if a is None:
        raise EvalError('FFT kræver en numerisk vektor (uden enheder)')
    a = a.reshape(-1)
    r = np.fft.ifft(a) if inverse else np.fft.fft(a)
    return _from_np(r.reshape(-1, 1))


def _cbrt(x):
    x = sp.sympify(x)
    if x.is_real is not False and sp.N(x).is_real:
        return sp.real_root(x, 3)
    return x ** sp.Rational(1, 3)


def _rand(r, c=None):
    r = _to_int(r); c = _to_int(c) if c is not None else 1
    return _from_np(np.random.default_rng().random((r, c)))

def _nonreal(v):
    if isinstance(v, (sp.MatrixBase, UserFunc, RangeVal, str)):
        return False
    try:
        return sp.N(_mag(v)).is_extended_real is False      # ±∞ tæller som reelle grænser
    except Exception:
        return False


def _cnum(c):
    c = complex(c)
    if abs(c.imag) <= 1e-13 * (1 + abs(c.real)):
        return sp.Float(c.real)
    if abs(c.real) <= 1e-13 * abs(c.imag):
        return sp.I * sp.Float(c.imag)
    return sp.Float(c.real) + sp.I * sp.Float(c.imag)


def _iztrans(F, z, n):
    """Invers z-transformation: f(n) = Σ Res[F(z)·z^(n-1)], n >= 0 (rationale F)."""
    G = sp.cancel(sp.together(F / z))
    num, den = sp.fraction(G)
    P = sp.Poly(den, z)
    poles = sp.roots(P)
    if sum(poles.values()) != P.degree():
        raise EvalError('iztrans: kunne ikke finde alle poler (kræver rationalt F(z))')
    r = sp.Integer(0)
    for a, m in poles.items():
        if a == 0:
            h = sp.cancel(G * z ** m)
            ser = sp.series(h, z, 0, m).removeO() if m > 0 else 0
            for k in range(1, m + 1):
                r += sp.expand(ser).coeff(z, m - k) * sp.KroneckerDelta(n, k - 1)
        else:
            h = sp.cancel(G * (z - a) ** m) * z ** n
            r += sp.diff(h, z, m - 1).subs(z, a) / sp.factorial(m - 1)
    return r


TRANSFORMS = {'laplace': ('t', 's'), 'invlaplace': ('s', 't'), 'ilaplace': ('s', 't'),
              'fourier': ('t', 'ω'), 'invfourier': ('ω', 't'), 'ifourier': ('ω', 't'),
              'ztrans': ('n', 'z'), 'invztrans': ('z', 'n'), 'iztrans': ('z', 'n')}


BUILTIN = {
    'sin': sp.sin, 'cos': sp.cos, 'tan': sp.tan, 'cot': sp.cot, 'sec': sp.sec, 'csc': sp.csc,
    'asin': sp.asin, 'acos': sp.acos, 'atan': sp.atan, 'acot': sp.acot,
    'sinh': sp.sinh, 'cosh': sp.cosh, 'tanh': sp.tanh, 'asinh': sp.asinh, 'acosh': sp.acosh,
    'atanh': sp.atanh, 'exp': sp.exp, 'ln': sp.log,
    'log': lambda x, b=10: sp.log(x, b), 'log10': lambda x: sp.log(x, 10),
    'cbrt': _cbrt, 'recip': lambda x: 1 / x if not isinstance(x, sp.MatrixBase) else _inv(x), 'sqrt': sp.sqrt, 'nthroot': lambda n, x: sp.root(x, n),
    'abs': sp.Abs, 'floor': sp.floor, 'ceil': sp.ceiling, 'trunc': lambda x: sp.sign(x) * sp.floor(sp.Abs(x)),
    'round': lambda x, n=0: sp.Float(round(float(sp.N(x)), int(n))),
    'mod': sp.Mod, 'Re': sp.re, 'Im': sp.im, 'arg': sp.arg, 'conj': sp.conjugate,
    'sign': sp.sign, 'atan2': lambda x, y: sp.atan2(y, x),       # Mathcad: atan2(x, y)
    'max': lambda *a: sp.Max(*_flat(a)), 'min': lambda *a: sp.Min(*_flat(a)),
    'mean': lambda *a: sum(_flat(a)) / len(_flat(a)), 'median': _median,
    'stdev': _stdev, 'Stdev': _Stdev,
    'length': lambda v: sp.Integer(len(_vec(v))), 'rows': lambda M: sp.Integer(_vec(M).rows),
    'cols': lambda M: sp.Integer(_vec(M).cols),
    'transpose': lambda M: _vec(M).T, 'identity': lambda n: _from_np(np.eye(_to_int(n))) if _to_int(n) > BIG else sp.eye(_to_int(n)),
    'det': _det, 'inverse': lambda M: _inv(_vec(M)), 'eigenvecs': _eigvecs,
    'npfft': lambda v: _fft(v), 'npifft': lambda v: _fft(v, True), 'rand': _rand, 'tr': lambda M: _vec(M).trace(), 'rank': lambda M: sp.Integer(_vec(M).rank()),
    'eigenvals': _eig,
    'lsolve': _lsolve,
    'augment': lambda *a: sp.Matrix.hstack(*[_vec(x) for x in a]),
    'stack': lambda *a: sp.Matrix.vstack(*[_vec(x) for x in a]),
    'cross': lambda a, b: _vec(a).cross(_vec(b)), 'dot': lambda a, b: _vec(a).dot(_vec(b)),
    'norme': lambda v: _vec(v).norm(), 'sort': _sort,
    'reverse': lambda v: sp.Matrix(list(reversed(list(_vec(v))))),
    'linterp': _linterp,
    'matrix': None,   # specialform
    'zeros': lambda r, c=None: sp.zeros(_to_int(r), _to_int(c if c is not None else r)),
}
BUILTIN.update(MC.FUNCS)
BUILTIN.update(ST.FUNCS)
BUILTIN.update({'multigrid': lambda M, n=None: ODE.multigrid(M, n), 'relax': ODE.relax})
SPECIAL = {'solve', 'laplace', 'invlaplace', 'ilaplace', 'fourier', 'invfourier', 'ifourier',
           'ztrans', 'invztrans', 'iztrans', 'residue', 'cint', 'pathint', 'rkfixed', 'Rkadapt',
           'odesolve', 'Odesolve', 'dsolve', 'pdesolve', 'Bulstoer', 'Stiffb', 'Stiffr', 'Radau',
           'AdamsBDF', 'BDF', 'limit', 'pdiff', 'linfit', 'genfit',
           'polydiv', 'if', 'sum', 'product', 'int', 'diff', 'root', 'submatrix', 'last', 'matrix', 'polyroots',
           'program', 'while', 'for', 'otherwise', 'return', 'onerror', 'and', 'or', 'xor', 'not',
           'col', 'row', 'Find', 'Minerr', 'Maximize', 'Minimize', 'concat', 'strlen', 'substr', 'num2str',
           'str2num', 'eval', 'error', 'IsString', 'IsScalar', 'IsArray'}
ALL_FUNCS = sorted(set(BUILTIN) | SPECIAL)
# skalarfunktioner, som Mathcad anvender elementvis på vektorer og matricer
ELEMENTWISE = {'sin', 'cos', 'tan', 'cot', 'sec', 'csc', 'asin', 'acos', 'atan', 'acot', 'sinh', 'cosh',
               'tanh', 'asinh', 'acosh', 'atanh', 'exp', 'ln', 'log', 'log10', 'cbrt', 'sqrt', 'nthroot',
               'floor', 'ceil', 'trunc', 'round', 'mod', 'Re', 'Im', 'arg', 'conj', 'sign', 'atan2'}


class Engine:
    def __init__(self, settings: Settings = None):
        self.settings = settings or Settings()
        self.env = {}

    # ------------------------------------------------------------ lookup
    def lookup(self, name, env, local, mode):
        if name in local:
            return local[name]
        if name in env:
            v = env[name]
            if isinstance(v, RangeVal) and mode != 'range':
                raise EvalError(f"Områdevariablen '{name}' kan ikke bruges her")
            return v
        if name in U.CONSTANTS:
            return U.CONSTANTS[name]
        if name in U.UNITS:
            return U.UNITS[name]
        if name == 'γ' and self.settings.mathcad_constants:
            return sp.EulerGamma
        return sp.Symbol(name)

    # ------------------------------------------------------------- AST->sympy
    def ev(self, n, env, local, mode='num'):
        E = lambda c, loc=local: self.ev(c, env, loc, mode)
        o = self.settings.origin
        if isinstance(n, Num):
            t = n.text
            v = sp.Float(t, 15) if any(c in t for c in '.eE') else sp.Integer(t)
            return v * sp.I if n.imag else v
        if isinstance(n, Str):
            return SStr(n.text)
        if isinstance(n, Id):
            if n.name in ('break', 'continue') and n.name not in local and n.name not in env:
                raise _Break() if n.name == 'break' else _Continue()
            return self.lookup(n.name, env, local, mode)
        if isinstance(n, Assign):
            return self._assign(n, env, local, mode)
        if isinstance(n, Neg):
            return -E(n.a)
        if isinstance(n, Fact):
            return sp.factorial(E(n.a))
        if isinstance(n, Abs):
            a = E(n.a)
            if isinstance(a, sp.MatrixBase):
                if a.cols == 1 or a.rows == 1:
                    return a.norm()
                if a.rows != a.cols:
                    raise EvalError('Determinant kræver en kvadratisk matrix')
                return _det(a)
            if a.free_symbols and a.is_number is not True:
                try:                       # komplekst tal med enhed: |a·u| = |a|·u (bevarer enheden)
                    num, unit = U.split_unit(a)
                    if unit != 1 and not num.free_symbols:
                        return sp.Abs(num) * unit
                except (ValueError, TypeError, AttributeError):
                    pass
            return sp.Abs(a)
        if isinstance(n, Matrix):
            rows = []
            for r in n.rows:
                row = []
                for e in r:
                    v = E(e)
                    if isinstance(v, (sp.MatrixBase, UserFunc, RangeVal)):
                        raise EvalError('Indlejrede matricer understøttes ikke')
                    row.append(_to_cell(v))
                rows.append(row)
            return sp.Matrix(rows)
        if isinstance(n, Range):
            return RangeVal(self.range_values(n, env, local))
        if isinstance(n, Index):
            base = E(n.base)
            if not isinstance(base, sp.MatrixBase):
                raise EvalError('Kun vektorer og matricer kan indekseres')
            idx = [_to_int(E(i)) - o for i in n.idx]
            try:
                if len(idx) == 1:
                    if base.cols != 1 and base.rows != 1:
                        raise EvalError('Matricer kræver to indeks')
                    return _from_cell(base[idx[0]]) if idx[0] >= 0 else _raise('Indeks uden for området')
                return _from_cell(base[idx[0], idx[1]]) if min(idx) >= 0 else _raise('Indeks uden for området')
            except IndexError:
                raise EvalError('Indeks uden for området')
        if isinstance(n, Bin) and n.op in CMP and isinstance(n.a, Bin) and n.a.op in CMP:
            # kædet ulighed  a <= x <= b  =  (a <= x) og (x <= b)
            c1 = self._cond(E(n.a))
            if c1 is False:
                return sp.Integer(0)
            c2 = self._cond(self.binop(n.op, E(n.a.b), E(n.b)))
            if c2 is False:
                return sp.Integer(0)
            cs = [c for c in (c1, c2) if c is not True]
            return sp.And(*cs) if cs else sp.Integer(1)
        if isinstance(n, Bin):
            if n.op == '^' and isinstance(n.b, Id) and n.b.name == 'T' and 'T' not in env:
                a = E(n.a)
                if isinstance(a, sp.MatrixBase):
                    return a.T
            a, b = E(n.a), E(n.b)
            for x in (a, b):
                if isinstance(x, UserFunc):
                    raise EvalError(f"'{x.name}' er en funktion – angiv argumenter")
                if isinstance(x, str):
                    if n.op in ('==', '!='):
                        continue
                    raise EvalError('Strenge kan ikke indgå i beregninger')
            try:
                return self.binop(n.op, a, b)
            except EvalError:
                raise
            except (sp.ShapeError, sp.NonSquareMatrixError, ValueError, TypeError) as ex:
                raise EvalError(f'Dimensionerne passer ikke ({ex.__class__.__name__})')
        if isinstance(n, Call):
            return self.call(n, env, local, mode)
        raise EvalError(f'Ukendt node {n}')

    def binop(self, op, a, b):
        AM, BM = isinstance(a, sp.MatrixBase), isinstance(b, sp.MatrixBase)
        # hurtig numpy-vej for store numeriske matricer
        if (AM and a.rows * a.cols > 64) or (BM and b.rows * b.cols > 64):
            A = _np_numeric(a) if AM else _np_scalar(a)
            B = _np_numeric(b) if BM else _np_scalar(b)
            if A is not None and B is not None:
                if op == '+' and (AM != BM or A.shape == B.shape):
                    return _from_np(A + B)
                if op == '-' and (AM != BM or A.shape == B.shape):
                    return _from_np(A - B)
                if op == '*' and AM and BM and A.shape[1] == B.shape[0]:
                    return _from_np(A @ B)
                if op == '*' and (AM != BM):
                    return _from_np(A * B)
                if op == '/' and (not BM or not AM or A.shape == B.shape):
                    return _from_np(A / B)
                if op == '^' and AM and not BM and A.shape[0] != A.shape[1]:
                    return _from_np(A ** B)
        if op in ('+', '-') and AM != BM:
            # Mathcad: en skalar lægges til / trækkes fra hvert element
            if isinstance(a, (str, UserFunc, RangeVal)) or isinstance(b, (str, UserFunc, RangeVal)):
                raise EvalError('Kan ikke lægge skalar og matrix sammen')
            sgn = 1 if op == '+' else -1
            return a.applyfunc(lambda x: x + sgn * b) if AM else b.applyfunc(lambda x: a + sgn * x)
        if op == '+':
            return a + b
        if op == '-':
            return a - b
        if op == '*':
            if AM and BM and a.cols == 1 and b.cols == 1 and a.rows == b.rows:
                return a.dot(b)  # Mathcad: prikprodukt af to vektorer
            if AM and BM:
                return _matmul(a, b)
            return a * b
        if op == '/':
            if BM:
                # Mathcad vektoriserer automatisk: skalar/vektor og vektor/vektor elementvis
                if not AM:
                    return b.applyfunc(lambda x: a / x)
                if a.shape == b.shape:
                    return sp.Matrix(a.rows, a.cols, lambda i, j: a[i, j] / b[i, j])
                raise EvalError('Kan ikke dividere med en matrix')
            return a / b
        if op == '^':
            if BM:
                if not AM:
                    return b.applyfunc(lambda x: a ** x)
                raise EvalError('Eksponenten skal være skalar')
            if AM:
                if a.rows != a.cols:
                    if b.is_number:                  # Mathcad: vektor^n regnes elementvis
                        return a.applyfunc(lambda x: x ** b)
                    raise EvalError('Potens kræver kvadratisk matrix')
                k = _to_int(b, 'Matrixeksponent')
                return _inv(a) ** (-k) if k < 0 else a ** k
            return a ** b
        if isinstance(a, str) or isinstance(b, str):
            eq = str(a) == str(b)
            return sp.Integer(int(eq if op == '==' else not eq))
        if AM or BM:
            raise EvalError('Sammenligning af matricer understøttes ikke')
        av, bv = sp.N(a), sp.N(b)
        if getattr(self, 'allow_piecewise', False) and (_real_syms(av) or _real_syms(bv)) and \
                not (av - bv).is_number:
            # symbolsk betingelse (bliver til Piecewise): sp.simplify er alt for langsom på store udtryk
            rel = {'<': sp.Lt, '>': sp.Gt, '<=': sp.Le, '>=': sp.Ge, '==': sp.Eq, '!=': sp.Ne}[op]
            return rel(_mag(av), _mag(bv)) if op not in ('==', '!=') else rel(av, bv)
        if av.is_number and bv.is_number or (sp.simplify(av - bv).is_number):
            d = sp.N(_mag(av - bv)) if not (av - bv).is_number else sp.N(av - bv)
            if not d.is_real:
                if op in ('==', '!='):
                    r = abs(complex(d)) < 1e-12
                    return sp.Integer(int(r if op == '==' else not r))
                raise EvalError('Komplekse tal kan ikke ordnes')
            d = float(d)
            r = {'<': d < 0, '>': d > 0, '<=': d <= 0, '>=': d >= 0,
                 '==': abs(d) < 1e-12, '!=': abs(d) >= 1e-12}[op]
            return sp.Integer(int(r))
        rel = {'<': sp.Lt, '>': sp.Gt, '<=': sp.Le, '>=': sp.Ge, '==': sp.Eq, '!=': sp.Ne}[op]
        return rel(a, b)

    def range_values(self, n: Range, env, local):
        a = sp.N(self.ev(n.start, env, local))
        b = sp.N(self.ev(n.end, env, local))
        if n.second is not None:
            step = sp.N(self.ev(n.second, env, local)) - a
        else:
            step = sp.Integer(1) if float(_mag(b)) >= float(_mag(a)) else sp.Integer(-1)
        try:
            fa, fb, fs = float(_mag(a)), float(_mag(b)), float(_mag(step))
        except TypeError:
            raise EvalError('Områdegrænser skal være reelle tal')
        if fs == 0 or (fb - fa) * fs < 0:
            raise EvalError('Ugyldigt skridt i område')
        cnt = int(np.floor((fb - fa) / fs + 1e-9)) + 1
        if cnt > 250000:
            raise EvalError('Området er for stort (maks 250000)')
        unit = sp.simplify(a / fa) if fa != 0 else sp.simplify(b / fb) if fb != 0 else 1
        is_int = all(float(x).is_integer() for x in (fa, fs))
        vals = []
        for k in range(cnt):
            v = fa + k * fs
            vals.append((sp.Integer(int(round(v))) if is_int else sp.Float(v)) * unit)
        return vals

    def call(self, n: Call, env, local, mode):
        name, args = n.name, n.args
        E = lambda c, loc=local: self.ev(c, env, loc, mode)
        o = self.settings.origin
        # brugerdefineret funktion har forrang (også når en variabel af samme navn er lokal – SMath
        # har adskilte navnerum for f og f(x))
        f = local.get(name)
        if not isinstance(f, UserFunc):
            f = env.get(name)
        if isinstance(f, UserFunc):
            if len(args) != len(f.params):
                raise EvalError(f"'{name}' forventer {len(f.params)} argument(er)")
            vals = [E(a) for a in args]
            loc = dict(zip(f.params, vals))
            # navne, der var defineret, da funktionen blev defineret, har forrang; senere definerede
            # (SMath tillader at bruge en variabel defineret efter funktionen) findes i arket
            fenv = ChainMap({name: f}, f.env, getattr(self, 'global_env', {}))
            block = getattr(f, 'block', None)
            if block is not None:                  # funktion af en solve-blok: F(p) := Find(x)
                saved = (getattr(self, 'given', None), getattr(self, 'block_active', False))
                self.given, self.block_active = block, True
            try:
                return self.ev(f.body, fenv, loc, mode)
            except _Return as r:
                return r.value
            finally:
                if block is not None:
                    self.given, self.block_active = saved
        if name in self.PROGRAM:
            return self.PROGRAM[name](self, args, env, local, mode)
        fobj = local.get(name) if name in local else env.get(name)
        if isinstance(fobj, ODE.NumFunc):
            if len(args) != fobj.nargs:
                raise EvalError(f"'{name}' forventer {fobj.nargs} argument(er)")
            vals = []
            symbolic = False
            for a in args:
                v = sp.N(_mag(E(a)))
                if not v.is_number:
                    if not getattr(self, 'allow_piecewise', False):
                        raise EvalError(f"'{name}' er en numerisk funktion og kræver talværdier")
                    symbolic = True
                vals.append(v if symbolic or not v.is_number else float(sp.re(v)))
            if symbolic:
                # under kompilering (Piecewise/lambdify): en implementeret funktion, som lambdify
                # kalder direkte – fx  int(Flow(z, y(z)), z, 0, 1)  med y fra Odesolve
                imp = getattr(fobj, '_implemented', None)
                if imp is None:
                    from sympy.utilities.lambdify import implemented_function
                    imp = implemented_function(f'_nf_{fobj.nargs}_{id(fobj)}',
                                               lambda *xs, _f=fobj: float(sp.re(sp.N(_f(*[float(x) for x in xs])))))
                    fobj._implemented = imp
                return imp(*vals)
            return fobj(*vals)
        if name in ('odesolve', 'Odesolve'):
            if self._mathcad_odesolve_form(args):
                return self._odesolve_block(args, env, local)
            return ODE.odesolve(self, args, env, local)
        if name == 'dsolve':
            return ODE.dsolve(self, args, env, local)
        if name == 'pdesolve':
            return ODE.pdesolve(self, args, env, local)
        if name in ('Bulstoer', 'Stiffb', 'Stiffr', 'Radau', 'AdamsBDF', 'BDF'):
            return ODE.mathcad_solver(self, name, args, env, local)
        if name == 'limit':
            if len(args) not in (3, 4):
                raise EvalError('limit(f, x, a)  eller  limit(f, x, a, "right"/"left")')
            var = self._bound(args[1])
            x = sp.Symbol(var)
            f = self.ev(args[0], env, {**local, var: x}, 'sym')
            a = E(args[2])
            d = '+-'
            if len(args) == 4:
                d = {'right': '+', 'left': '-'}.get(str(E(args[3])).lower(), '+-')
            r = sp.limit(f, x, a, d) if d != '+-' else sp.limit(f, x, a)
            return r if mode == 'sym' else sp.N(r)
        if name in ('linfit', 'genfit'):
            return self._fit(name, args, env, local)
        if name == 'pdiff':
            n = Call('diff', args)
            return self.call(n, env, local, mode)
        if name == 'if' and len(args) == 2:          # Mathcad-program: "a if c" uden else
            if self._truth(E(args[0])):
                return E(args[1])
            raise EvalError('Ingen værdi: betingelsen er falsk, og der er intet "otherwise"')
        if name == 'if':
            if len(args) != 3:
                raise EvalError('if(betingelse, sand, falsk)')
            c = E(args[0])
            if c is sp.true or c is sp.false:
                return E(args[1]) if c is sp.true else E(args[2])
            c = sp.N(c)
            if isinstance(c, (sp.Integer, sp.Float, sp.Rational)):
                return E(args[1]) if c != 0 else E(args[2])
            if not c.is_number:
                if mode == 'sym':
                    return FastPiecewise((E(args[1]), c), (E(args[2]), True))
                cc = self._cond(c)
                if not isinstance(cc, bool):
                    a1, a2 = E(args[1]), E(args[2])
                    if any(isinstance(v, (sp.MatrixBase, str, UserFunc, RangeVal)) for v in (a1, a2)):
                        raise EvalError('Betingelsen afhænger af en variabel uden værdi')
                    return FastPiecewise((a1, cc), (a2, True))
                return E(args[1]) if cc else E(args[2])
            return E(args[1]) if c != 0 else E(args[2])
        if name in ('sum', 'product') and len(args) == 4:
            var = self._bound(args[1])
            a, b = E(args[2]), E(args[3])
            if mode == 'sym' or not (sp.N(a).is_number and sp.N(b).is_number):
                x = sp.Symbol(var)
                body = E(args[0], {**local, var: x})
                f = sp.summation if name == 'sum' else sp.product
                return f(body, (x, a, b))
            ia, ib = _to_int(a), _to_int(b)
            acc = None                     # første led som startværdi: så kan leddene være matricer
            for k in range(ia, ib + 1):
                v = E(args[0], {**local, var: sp.Integer(k)})
                acc = v if acc is None else (self.binop('+', acc, v) if name == 'sum' else self.binop('*', acc, v))
            if acc is None:
                return sp.Integer(0 if name == 'sum' else 1)
            return acc
        if name == 'int' and len(args) == 4:
            var = self._bound(args[1])
            x = sp.Symbol(var, real=True)
            a, b = E(args[2]), E(args[3])
            try:
                body = E(args[0], {**local, var: x})
            except EvalError:
                if mode == 'sym' or _nonreal(a) or _nonreal(b):
                    raise
                try:            # if-programmer i integranden → Piecewise
                    body = self.ev_piecewise(args[0], env, {**local, var: x}, mode)
                except EvalError:
                    return self._pointwise_integral(args[0], var, a, b, env, local, mode)
            if _nonreal(a) or _nonreal(b):
                # kompleks linjeintegral langs ret linje fra a til b
                z = sp.Symbol(var)
                body = E(args[0], {**local, var: z})
                return self._path_integral(body, z, [a, b], mode)
            if mode == 'sym':
                return sp.integrate(body, (x, a, b))
            if body.has(sp.Derivative):     # fx afledt af en numerisk funktion: differenskvotient
                body = _numeric_derivatives(body, x)
                if body is None:
                    return self._pointwise_integral(args[0], var, a, b, env, local, mode)
            return self._num_integral(body, x, a, b)
        if name == 'diff' and len(args) in (2, 3):
            var = self._bound(args[1])
            order = _to_int(E(args[2])) if len(args) == 3 else 1
            # inden i fx int(..., z, ...) er z allerede et symbol: differentiér efter netop det
            x = local[var] if isinstance(local.get(var), sp.Symbol) else sp.Symbol(var)
            try:
                body = E(args[0], {**local, var: x})
            except EvalError:
                x0 = local.get(var, env.get(var))
                if mode == 'sym' or x0 is None or isinstance(x0, (sp.Symbol, sp.MatrixBase, UserFunc, RangeVal)):
                    raise
                # løkker, betingelser eller numeriske funktioner: differenskvotient i punktet
                return self._num_derivative(args[0], var, x0, order, env, local, mode)
            d = sp.diff(body, x, order)
            if d.has(sp.Derivative) and mode != 'sym':
                # fx en numerisk funktion (Odesolve) i udtrykket: kan ikke differentieres symbolsk
                x0 = local.get(var, env.get(var))
                if x0 is not None and not isinstance(x0, (sp.Symbol, sp.MatrixBase, UserFunc, RangeVal)):
                    return self._num_derivative(args[0], var, x0, order, env, local, mode)
            if var in local and not isinstance(local[var], sp.Symbol):
                return d.subs(x, local[var])
            if var in env and mode != 'sym':
                return d.subs(x, env[var])
            if var in env and mode == 'sym':
                return d.subs(x, env[var])
            return d
        if name == 'abs' and len(args) == 1:
            return self.ev(Abs(args[0]), env, local, mode)
        if name == 'root':
            return self._root(args, env, local, mode)
        if name == 'solve':
            return self._solve(args, env, local, mode)
        if name in TRANSFORMS:
            return self._transform(name, args, env, local)
        if name == 'residue':
            if len(args) != 3:
                raise EvalError('residue(f, z, z0)')
            var = self._bound(args[1])
            z = sp.Symbol(var)
            f = self.ev(args[0], env, {**local, var: z}, 'sym')
            z0 = E(args[2])
            r = sp.residue(sp.together(f), z, z0)
            return r if mode == 'sym' else sp.N(r)
        if name == 'cint':
            if len(args) != 4:
                raise EvalError('cint(f, z, z0, r): kurveintegral mod uret langs cirklen |z - z0| = r')
            var = self._bound(args[1])
            z = sp.Symbol(var)
            body = E(args[0], {**local, var: z})
            return self._circle_integral(body, z, E(args[2]), E(args[3]), mode)
        if name == 'pathint':
            if len(args) != 3:
                raise EvalError('pathint(f, z, v): integral langs polygonen gennem punkterne i v')
            var = self._bound(args[1])
            z = sp.Symbol(var)
            body = E(args[0], {**local, var: z})
            pts = list(_vec(E(args[2])))
            if len(pts) < 2:
                raise EvalError('pathint kræver mindst to punkter')
            return self._path_integral(body, z, pts, mode)
        if name in ('rkfixed', 'Rkadapt'):
            return self._ode(name, args, env, local)
        if name == 'tf' and len(args) == 2 and isinstance(args[1], Id) \
                and args[1].name not in local and args[1].name not in env:
            # tf(M, s): s er en fri variabel her, ikke enheden sekund
            try:
                H = MC.tf(E(args[0]), sp.Symbol(args[1].name))
            except MC.FuncError as ex:
                raise EvalError(f'tf: {ex}')
            return H.xreplace({f: (sp.Integer(int(f)) if f == int(f) else sp.Float(f, 6))
                               for f in H.atoms(sp.Float)})
        if name == 'polydiv':
            if len(args) not in (2, 3):
                raise EvalError('polydiv(p, q, x)  eller  polydiv(vp, vq) med koefficientvektorer')
            if len(args) == 2:
                a = _np_numeric(_vec(E(args[0])))
                b = _np_numeric(_vec(E(args[1])))
                if a is None or b is None:
                    raise EvalError('Koefficientvektorer skal være numeriske')
                q, r = np.polydiv(a.reshape(-1)[::-1], b.reshape(-1)[::-1])  # Mathcad: laveste grad først
                return sp.Matrix.vstack(_from_np(q[::-1].reshape(-1, 1)), _from_np(r[::-1].reshape(-1, 1)))
            var = self._bound(args[2])
            x = sp.Symbol(var)
            p = self.ev(args[0], env, {**local, var: x}, 'sym')
            qd = self.ev(args[1], env, {**local, var: x}, 'sym')
            q, r = sp.div(sp.expand(p), sp.expand(qd), x)
            return sp.Matrix([q, r])
        if name == 'polyroots':
            v = _vec(E(args[0]))
            coeffs = [complex(sp.N(c)) for c in reversed(list(v))]
            r = np.roots(coeffs)
            return sp.Matrix([sp.sympify(complex(z)) if abs(z.imag) > 1e-12 else sp.Float(z.real) for z in r])
        if name == 'submatrix':
            return _submatrix(*[E(a) for a in args], o)
        if name == 'last':
            return sp.Integer(len(_vec(E(args[0]))) - 1 + o)
        if name in ('csort', 'rsort') and len(args) == 2:  # sortér rækker/kolonner efter kolonne/række k
            M = _vec(E(args[0]))
            k = _to_int(E(args[1])) - o
            if not 0 <= k < (M.cols if name == 'csort' else M.rows):
                raise EvalError('Indeks uden for området')

            def key(x):
                if isinstance(x, StrSym):
                    return (1, 0.0, x.text)
                try:
                    return (0, float(sp.re(sp.N(_mag(x)))), '')
                except TypeError:
                    raise EvalError(f'{name}: sorteringskolonnen skal være numerisk')
            if name == 'csort':
                order = sorted(range(M.rows), key=lambda i: key(M[i, k]))
                return sp.Matrix([list(M.row(i)) for i in order])
            order = sorted(range(M.cols), key=lambda j: key(M[k, j]))
            return sp.Matrix.hstack(*[M.col(j) for j in order])
        if name in ('col', 'row') and len(args) == 2:     # Mathcad M⟨j⟩ / SMath col(M, j), row(M, i)
            M = _vec(E(args[0]))
            k = _to_int(E(args[1])) - o
            lim = M.cols if name == 'col' else M.rows
            if not 0 <= k < lim:
                raise EvalError('Indeks uden for området')
            return M[:, k] if name == 'col' else M[k, :]
        if name in ('Find', 'Minerr', 'Maximize', 'Minimize'):
            return self._solve_block(name, args, env, local)
        if name == 'eval' and len(args) == 1:
            v = E(args[0])
            return v.evalf() if isinstance(v, (sp.Basic, sp.MatrixBase)) else v
        if name == 'concat':
            vals = [E(a) for a in args]
            if not all(isinstance(v, str) for v in vals):
                raise EvalError('concat: alle argumenter skal være strenge')
            return SStr(''.join(vals))
        if name == 'strlen' and len(args) == 1:
            s = E(args[0])
            if not isinstance(s, str):
                raise EvalError('strlen: argumentet skal være en streng')
            return sp.Integer(len(s))
        if name == 'substr' and len(args) == 3:
            s = E(args[0])
            if not isinstance(s, str):
                raise EvalError('substr: første argument skal være en streng')
            a, k = _to_int(E(args[1])), _to_int(E(args[2]))
            a -= 0 if not getattr(self, 'string_origin_one', False) else 1
            return SStr(s[a:a + k])
        if name == 'num2str' and len(args) == 1:
            v = E(args[0])
            num, unit = self.scalar_value(v)
            return SStr(fmt_number(num, 15, 15).replace(r'\mathrm{i}', 'i').replace(r'\times10^{', 'e').rstrip('}'))
        if name == 'str2num' and len(args) == 1:
            s = E(args[0])
            try:
                return self.ev(parse_expr(str(s)), env, {}, 'num')
            except (ParseError, EvalError):
                raise EvalError('str2num: strengen er ikke et tal')
        if name == 'error' and len(args) == 1:
            raise EvalError(str(E(args[0])))
        if name in ('IsString', 'IsScalar', 'IsArray') and len(args) == 1:
            v = E(args[0])
            r = {'IsString': isinstance(v, str), 'IsArray': isinstance(v, sp.MatrixBase),
                 'IsScalar': not isinstance(v, (str, sp.MatrixBase, UserFunc, RangeVal))}[name]
            return sp.Integer(int(r))
        if name == 'matrix' and len(args) == 3:
            r, c = _to_int(E(args[0])), _to_int(E(args[1]))
            f = args[2]
            if not isinstance(f, Id):
                raise EvalError('matrix(m, n, f): f skal være et funktionsnavn')
            return sp.Matrix(r, c, lambda i, j: self.call(Call(f.name, [Num(str(i + o)), Num(str(j + o))]), env, local, mode))
        if name in BUILTIN and BUILTIN[name] is not None:
            vals = [E(a) for a in args]
            if name in ELEMENTWISE and any(isinstance(v, sp.MatrixBase) for v in vals):
                # Mathcad vektoriserer skalarfunktioner automatisk over vektorer og matricer
                M = next(v for v in vals if isinstance(v, sp.MatrixBase))
                f = BUILTIN[name]
                pick = lambda v, i, j: v[i, j] if isinstance(v, sp.MatrixBase) else v
                try:
                    return sp.Matrix(M.rows, M.cols, lambda i, j: f(*[pick(v, i, j) for v in vals]))
                except (IndexError, TypeError, ValueError) as ex:
                    raise EvalError(f"Fejl i '{name}': {ex}")
            try:
                res = BUILTIN[name](*vals)
                if mode != 'sym' and name in ('tan', 'cot', 'sec', 'csc') and res.has(sp.zoo) and \
                        len(vals) == 1 and getattr(vals[0], 'is_number', False):
                    # eksakt pol, fx tan(π/2): Mathcad regner med kommatal og får et stort endeligt
                    # tal (atan(tan(π/2)) = π/2); det samme gør vi
                    import mpmath
                    fm = {'tan': mpmath.tan, 'cot': mpmath.cot, 'sec': mpmath.sec, 'csc': mpmath.csc}[name]
                    res = sp.Float(fm(mpmath.mpf(float(sp.N(vals[0])))), 15)
                return res
            except EvalError:
                if self._plot_deferrable(vals):
                    return sp.Function(name)(*vals)
                raise
            except Exception:
                # Under vektoriseret grafberegning: rent numeriske funktioner med grafvariablen som
                # argument gemmes som uevalueret kald, som plots.py evaluerer direkte med numpy.
                if self._plot_deferrable(vals):
                    return sp.Function(name)(*vals)
            try:
                return BUILTIN[name](*vals)
            except EvalError:
                raise
            except MC.FuncError as ex:
                raise EvalError(f'{name}: {ex}')
            except TypeError:
                raise EvalError(f"Forkert antal argumenter til '{name}'")
            except Exception as ex:
                raise EvalError(f"Fejl i '{name}': {ex}")
        if mode == 'sym':
            return sp.Function(name)(*[E(a) for a in args])
        raise EvalError(f"Funktionen '{name}' er ikke defineret")

    # ------------------------------------------------------------ programmer
    def _cond(self, v):
        """Som _truth, men under symbolsk forberedelse (allow_piecewise) returneres en sympy-betingelse,
        hvis værdien afhænger af en fri variabel – så kan if-programmer blive til Piecewise."""
        if getattr(self, 'allow_piecewise', False) and isinstance(v, sp.Basic) and \
                not isinstance(v, sp.MatrixBase) and _real_syms(v):
            if isinstance(v, (sp.logic.boolalg.Boolean, sp.core.relational.Relational)):
                return v
            return sp.Ne(v, 0)
        return self._truth(v)

    def _truth(self, v):
        """Sandhedsværdi af en betingelse (tal ≠ 0 er sand)."""
        if isinstance(v, (sp.MatrixBase, UserFunc, RangeVal, str)):
            raise EvalError('Betingelsen skal være en skalar')
        if v is sp.true or v is True:
            return True
        if v is sp.false or v is False:
            return False
        c = sp.N(v)
        if not c.is_number:
            c = sp.N(_mag(c))
            if not c.is_number:
                free = _real_syms(c) if isinstance(c, sp.Basic) else set()
                if free:
                    raise EvalError(f"{', '.join(sorted(str(s) for s in free))} er ikke defineret")
                raise EvalError('Betingelsen skal være numerisk')
        return c != 0

    def _assign(self, n, env, local, mode):
        lhs = n.lhs
        owned = local.setdefault(_OWNED, {})
        if isinstance(lhs, Call):                   # lokal funktion  f(x) ← ...
            local[lhs.name] = UserFunc(lhs.name, [a.name for a in lhs.args], n.rhs,
                                       {**env, **{k: v for k, v in local.items() if k != _OWNED}})
            return sp.Integer(0)
        val = self.ev(n.rhs, env, local, mode)
        if mode == 'num' and isinstance(val, sp.Expr) and not val.is_Integer and val.has(sp.Rational, sp.Pow):
            # numerisk program: kommatal som i Mathcad/SMath – eksakte brøker vokser eksplosivt i løkker
            val = val.evalf(15)
        if isinstance(lhs, Id):
            if isinstance(val, sp.MatrixBase):
                owned.pop(id(val), None)            # delt objekt: kopiér før næste ændring
            local[lhs.name] = val
            return val
        if isinstance(lhs, Matrix):
            names = [e.name for r in lhs.rows for e in r]
            for nm, v in zip(names, self._split_multi(val, len(names))):
                local[nm] = v
            return val
        if isinstance(lhs, Index):
            if not isinstance(lhs.base, Id):
                raise EvalError('Ugyldig indekseret tildeling')
            name = lhs.base.name
            o = self.settings.origin
            idx = [_to_int(self.ev(i, env, local, mode)) - o for i in lhs.idx]
            if min(idx) < 0:
                raise EvalError('Indeks uden for området')
            if isinstance(val, (sp.MatrixBase, UserFunc, RangeVal)):
                raise EvalError('Elementet skal være skalar')
            M = local.get(name) if name in local else env.get(name)
            if not isinstance(M, sp.MatrixBase):
                M = None
            if len(idx) == 1:
                r, c = (0, idx[0]) if (M is not None and M.rows == 1 and M.cols > 1) else (idx[0], 0)
            else:
                r, c = idx[0], idx[1]
            if M is None:
                M = sp.zeros(r + 1, c + 1)
            elif name not in local or owned.get(id(M)) is not M:
                M = sp.Matrix(M)
            if r >= M.rows or c >= M.cols:
                G = sp.zeros(max(M.rows, r + 1), max(M.cols, c + 1))
                G[:M.rows, :M.cols] = M
                M = G
            M[r, c] = _to_cell(val)
            try:
                M._np = None
            except AttributeError:
                pass
            owned[id(M)] = M
            local[name] = M
            return val
        raise EvalError('Ugyldig tildeling')

    def _split_multi(self, val, k):
        """Værdier til flervariabel-tildeling [a; b] := v."""
        if isinstance(val, ODE.NumFunc) and k > 1:
            return [ODE.NumFunc(f'{val.name}[{j}]', (lambda *a, j=j, f=val: _vec(f(*a))[j]), val.nargs)
                    for j in range(k)]
        if isinstance(val, ODE.NumFunc) and k == 1:
            return [val]
        if not isinstance(val, sp.MatrixBase):
            if k == 1:
                return [val]
            raise EvalError('Højresiden skal være en vektor')
        if len(val) != k:
            raise EvalError(f'Højresiden har {len(val)} elementer, venstresiden {k}')
        return [_from_cell(x) for x in val]

    def _p_line(self, args, env, local, mode):
        val = None
        chain = None              # None: ingen if-kæde; False: kæde uden opfyldt betingelse; True: opfyldt
        for k, s in enumerate(args):
            if isinstance(s, Call) and s.name == 'if' and len(s.args) == 2:
                if chain is None:
                    chain = False
                c = self._cond(self.ev(s.args[0], env, local, mode))
                if not isinstance(c, bool):
                    return self._piecewise_chain(args, k, val if chain else None, env, local, mode,
                                                 fallback=None if chain else val)
                if c:
                    val = self.ev(s.args[1], env, local, mode)
                    chain = True
                continue
            if isinstance(s, Call) and s.name == 'otherwise' and len(s.args) == 1:
                if not chain:
                    val = self.ev(s.args[0], env, local, mode)
                chain = None
                continue
            chain = None
            val = self.ev(s, env, local, mode)
        return sp.Integer(0) if val is None else val

    def _piecewise_chain(self, stmts, k, fired_val, env, local, mode, fallback=None):
        """Resten af et program fra sætning k, når en if-betingelse er symbolsk: kun rene
        if/otherwise-kæder til sidst i programmet kan skrives som Piecewise."""
        rest = stmts[k:]
        conds = []
        other = None
        for j, s in enumerate(rest):
            if isinstance(s, Call) and s.name == 'if' and len(s.args) == 2:
                conds.append(s)
            elif isinstance(s, Call) and s.name == 'otherwise' and len(s.args) == 1 and j == len(rest) - 1:
                other = s.args[0]
            else:
                raise EvalError('Betingelsen afhænger af en variabel uden værdi')
        if any(isinstance(x, Assign) for s in rest for x in walk(s)):
            raise EvalError('Betingelsen afhænger af en variabel uden værdi')
        def piece(node):
            # break/continue uden for en løkke i en gren (fx  otherwise(break)  som 'ikke defineret
            # her'): grenen bliver nan – den vælges kun, hvis den faktisk nås
            try:
                return self.ev(node, env, local, mode)
            except (_Break, _Continue):
                return sp.nan

        pieces = []
        for s in reversed(conds):          # en senere opfyldt if overskriver en tidligere
            c = self._cond(self.ev(s.args[0], env, local, mode))
            if c is True:
                c = sp.true
            elif c is False:
                continue
            pieces.append((piece(s.args[1]), c))
        if fired_val is not None:
            pieces.append((fired_val, sp.true))
        elif other is not None:
            pieces.append((piece(other), sp.true))
        else:                      # som den numeriske udførelse: forrige værdi, ellers 0
            pieces.append((fallback if fallback is not None else sp.Integer(0), sp.true))
        if any(isinstance(v, (sp.MatrixBase, str, UserFunc, RangeVal)) for v, _ in pieces):
            raise EvalError('Betingelsen afhænger af en variabel uden værdi')
        return FastPiecewise(*pieces)

    def _p_body(self, body, env, local, mode):
        """Udfør løkkekrop; returnér (værdi, brudt)."""
        try:
            return self.ev(body, env, local, mode), False
        except _Continue:
            return None, False
        except _Break:
            return None, True

    def _p_while(self, args, env, local, mode):
        if len(args) != 2:
            raise EvalError('while(betingelse, krop)')
        val, k = None, 0
        while self._truth(self.ev(args[0], env, local, mode)):
            k += 1
            if k > MAX_LOOP:
                raise EvalError('while-løkken stopper ikke')
            if getattr(self, 'cancelled', False):
                raise EvalError('Afbrudt')
            v, brk = self._p_body(args[1], env, local, mode)
            if v is not None:
                val = v
            if brk:
                break
        return sp.Integer(0) if val is None else val

    def _p_for(self, args, env, local, mode):
        val = None
        if len(args) == 4:                        # SMath: for(init, betingelse, skridt, krop)
            self.ev(args[0], env, local, mode)
            k = 0
            while self._truth(self.ev(args[1], env, local, mode)):
                k += 1
                if k > MAX_LOOP:
                    raise EvalError('for-løkken stopper ikke')
                v, brk = self._p_body(args[3], env, local, mode)
                if v is not None:
                    val = v
                if brk:
                    break
                self.ev(args[2], env, local, mode)
            return sp.Integer(0) if val is None else val
        if len(args) != 3:
            raise EvalError('for(i, område, krop)')
        var = args[0]
        if isinstance(var, Assign):               # SMath: for(i := 1 .. n, krop) skrives undertiden sådan
            var, rng = var.lhs, var.rhs
        else:
            rng = args[1]
        if not isinstance(var, Id):
            raise EvalError('for: løkkevariablen skal være et navn')
        if isinstance(rng, Range):
            values = self.range_values(rng, env, local)
        else:
            r = self.ev(rng, env, local, mode)
            if isinstance(r, RangeVal):
                values = r.values
            elif isinstance(r, sp.MatrixBase):
                values = [_from_cell(x) for x in r]
            else:
                values = [r]
        for x in values:
            if getattr(self, 'cancelled', False):
                raise EvalError('Afbrudt')
            local[var.name] = x
            v, brk = self._p_body(args[-1], env, local, mode)
            if v is not None:
                val = v
            if brk:
                break
        return sp.Integer(0) if val is None else val

    def _p_otherwise(self, args, env, local, mode):
        if len(args) != 1:
            raise EvalError('otherwise(udtryk)')
        return self.ev(args[0], env, local, mode)

    def _p_return(self, args, env, local, mode):
        raise _Return(self.ev(args[0], env, local, mode) if args else sp.Integer(0))

    def _p_onerror(self, args, env, local, mode):
        if len(args) != 2:
            raise EvalError('onerror(alternativ, udtryk)')
        try:
            v = self.ev(args[1], env, local, mode)
            if isinstance(v, sp.Basic) and (v.has(sp.zoo, sp.nan) or v in (sp.oo, -sp.oo)):
                raise EvalError('Division med nul')
            return v
        except Exception:                          # _Break/_Return er BaseException og slipper igennem
            return self.ev(args[0], env, local, mode)

    def _p_and(self, args, env, local, mode):
        cs = []
        for a in args:
            c = self._cond(self.ev(a, env, local, mode))
            if c is False:
                return sp.Integer(0)
            if c is not True:
                cs.append(c)
        return sp.And(*cs) if cs else sp.Integer(1)

    def _p_or(self, args, env, local, mode):
        cs = []
        for a in args:
            c = self._cond(self.ev(a, env, local, mode))
            if c is True:
                return sp.Integer(1)
            if c is not False:
                cs.append(c)
        return sp.Or(*cs) if cs else sp.Integer(0)

    def _p_xor(self, args, env, local, mode):
        return sp.Integer(int(sum(self._truth(self.ev(a, env, local, mode)) for a in args) % 2 == 1))

    def _p_not(self, args, env, local, mode):
        if len(args) != 1:
            raise EvalError('not(betingelse)')
        return sp.Integer(int(not self._truth(self.ev(args[0], env, local, mode))))

    # ------------------------------------------------------ solve-blokke (Given ...)
    def _block_constraints(self):
        given = getattr(self, 'given', None)
        if given is None or not getattr(self, 'block_active', False):
            return []
        return list(given)

    def _solve_block(self, name, args, env, local):
        from scipy import optimize as so
        cons = self._block_constraints()
        if name in ('Find', 'Minerr'):
            if not cons:
                raise EvalError(f'{name} kræver en solve-blok: Given efterfulgt af ligninger')
            vnodes, obj = args, None
        else:
            if not args or not isinstance(args[0], Id):
                raise EvalError(f'{name}(f, x, ...): f skal være et funktionsnavn')
            vnodes, obj = args[1:], args[0]
        if not vnodes:
            raise EvalError(f'{name}: angiv de ubekendte')
        specs = []                      # (navn, form, [enheder])
        x0 = []
        for vn in vnodes:
            if not isinstance(vn, Id):
                raise EvalError(f'{name}: de ubekendte skal være navne')
            g = local[vn.name] if vn.name in local else env.get(vn.name)
            if g is None or isinstance(g, (UserFunc, RangeVal, str)):
                raise EvalError(f'{vn.name} skal have en startværdi (gæt) før Given')
            comps = list(g) if isinstance(g, sp.MatrixBase) else [g]
            units = []
            for c in comps:
                num, unit = self.scalar_value(c)
                if abs(complex(num).imag) > 1e-12:
                    raise EvalError(f'{name}: komplekse gæt understøttes ikke')
                x0.append(complex(num).real)
                units.append(unit)
            specs.append((vn.name, (g.rows, g.cols) if isinstance(g, sp.MatrixBase) else None, units))
        x0 = np.array(x0, dtype=float)

        def build(x):
            loc = dict(local)
            k = 0
            for nm, shape, units in specs:
                vals = [sp.Float(float(x[k + j])) * units[j] for j in range(len(units))]
                k += len(units)
                loc[nm] = sp.Matrix(shape[0], shape[1], vals) if shape else vals[0]
            loc.pop(_OWNED, None)
            return loc

        def num(v):
            if isinstance(v, sp.MatrixBase):
                return [num(e)[0] for e in v]
            m = sp.N(_mag(v))
            if not m.is_number:
                raise EvalError(f"{', '.join(sorted(map(str, _real_syms(m))))} er ikke defineret")
            return [float(sp.re(m))]

        eqs, ineqs = [], []
        for c in cons:
            if isinstance(c, Bin) and c.op == '==':
                eqs.append((c.a, c.b))
            elif isinstance(c, Bin) and c.op in ('<', '>', '<=', '>='):
                chain = []
                n = c
                while isinstance(n, Bin) and n.op in ('<', '>', '<=', '>='):
                    chain.append((n.op, n.b))
                    n = n.a
                lo = n
                for op, hi in reversed(chain):
                    ineqs.append((lo, hi) if op in ('<', '<=') else (hi, lo))   # hi - lo >= 0
                    lo = hi

        def eq_res(x, scaled=False):
            loc = build(x)
            out = []
            for a, b in eqs:
                va, vb = num(self.ev(a, env, loc)), num(self.ev(b, env, loc))
                if len(va) != len(vb):
                    raise EvalError('Ligningens sider har forskellig størrelse')
                for p, q in zip(va, vb):
                    out.append((p - q) / (abs(p) + abs(q) + 1e-300) if scaled else p - q)
            return np.array(out, dtype=float)

        def ineq_res(x):
            loc = build(x)
            out = []
            for lo, hi in ineqs:
                vl, vh = num(self.ev(lo, env, loc)), num(self.ev(hi, env, loc))
                out.extend(h - l for l, h in zip(vl, vh))
            return np.array(out, dtype=float)

        def ok(x):
            try:
                r = eq_res(x)
                rs = eq_res(x, True)
                good = all(abs(a) < 1e-10 or abs(b) < 1e-6 for a, b in zip(r, rs))
                if ineqs:
                    good = good and np.all(ineq_res(x) >= -1e-8)
                return good
            except (EvalError, ZeroDivisionError):
                return False

        def result(x):
            out = []
            k = 0
            for nm, shape, units in specs:
                vals = [sp.Float(float(x[k + j])) * units[j] for j in range(len(units))]
                k += len(units)
                out.append(sp.Matrix(shape[0], shape[1], vals) if shape else vals[0])
            if len(out) == 1:
                return out[0]
            if any(isinstance(v, sp.MatrixBase) for v in out):
                raise EvalError(f'{name}: flere ubekendte, hvoraf nogle er vektorer, understøttes ikke')
            return sp.Matrix(out)

        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            if obj is not None:
                sign = -1.0 if name == 'Maximize' else 1.0

                def F(x):
                    loc = build(x)
                    vals = [loc[nm] for nm, _, _ in specs]
                    v = self.ev(Call(obj.name, [Id('\x00a%d' % k) for k in range(len(vals))]), env,
                                {**loc, **{'\x00a%d' % k: v for k, v in enumerate(vals)}})
                    return sign * num(v)[0]
                cl = []
                if eqs:
                    cl.append({'type': 'eq', 'fun': eq_res})
                if ineqs:
                    cl.append({'type': 'ineq', 'fun': ineq_res})
                if cl:
                    # SLSQP's ftol er absolut: målfunktionen skaleres med sin størrelse i startpunktet, så
                    # flade funktioner (lille gradient) ikke stopper straks, og dyre ikke itereres i det uendelige
                    try:
                        f0 = abs(F(x0))
                    except (EvalError, ZeroDivisionError):
                        f0 = 1.0
                    scale = 1.0 / f0 if np.isfinite(f0) and f0 > 1e-300 else 1.0
                    # tidsbudget: meget dyre målfunktioner (fx med integraler og root indeni) giver det
                    # bedste tilladte punkt efter 60 s i stedet for at regne i timevis
                    import time as _time
                    t_end = _time.time() + 60
                    best = [None, np.inf]

                    class _Budget(Exception):
                        pass

                    def Fb(z):
                        try:
                            v = scale * F(z)
                        except EvalError:
                            # målfunktionen kan ikke beregnes her (fx root uden løsning i et prøvepunkt):
                            # strafværdi, så SLSQP går tilbage i stedet for at give op
                            if best[0] is None and _time.time() > t_end:
                                raise
                            v = abs(best[1]) * 10 + 1e6 if np.isfinite(best[1]) else 1e6
                            if _time.time() > t_end:
                                raise _Budget()
                            return v
                        if v < best[1] and (not ineqs or np.all(ineq_res(z) >= -1e-8)) and \
                                (not eqs or np.all(np.abs(eq_res(z)) < 1e-8)):
                            best[0], best[1] = np.array(z, dtype=float), v
                        if _time.time() > t_end:
                            raise _Budget()
                        return v
                    r = None
                    try:
                        r = so.minimize(Fb, x0, method='SLSQP', constraints=cl,
                                        options={'maxiter': 200, 'ftol': 1e-10})
                        if not eqs and best[0] is not None:
                            # ikke-glatte målfunktioner (root, if-programmer): SLSQP's differens-
                            # gradient er upålidelig – efterpolér gradientfrit og behold det bedste
                            # tilladte punkt (Fb registrerer kun punkter, der overholder betingelserne)
                            def Fp(z):
                                viol = np.minimum(ineq_res(z), 0.0)
                                return Fb(z) + 1e6 * float(np.sum(viol ** 2)) + (1e6 if np.any(viol < 0) else 0)
                            so.minimize(Fp, best[0], method='Nelder-Mead',
                                        options={'maxfev': 300 * len(x0), 'xatol': 1e-10, 'fatol': 1e-14})
                    except _Budget:
                        pass
                    if best[0] is None:
                        if r is None:
                            raise EvalError(f'{name}: ingen løsning fundet inden for tidsgrænsen')
                    else:
                        return result(best[0])
                else:
                    r = so.minimize(F, x0, method='BFGS')
                    if not r.success:
                        r2 = so.minimize(F, x0, method='Nelder-Mead', options={'maxiter': 4000})
                        r = r2 if r2.fun <= r.fun else r
                if not np.all(np.isfinite(r.x)):
                    raise EvalError(f'{name}: ingen løsning fundet')
                return result(r.x)
            x = None
            nres = len(eq_res(x0)) if eqs else 0
            if eqs and not ineqs and nres == len(x0):
                try:
                    r = so.root(eq_res, x0, method='hybr')
                    if ok(r.x):
                        x = r.x
                except (EvalError, ValueError, ZeroDivisionError):
                    pass
            if x is None and eqs and not ineqs:
                try:
                    r = so.least_squares(lambda z: eq_res(z, name == 'Find'), x0, xtol=1e-14, ftol=1e-14, gtol=1e-14)
                    x = r.x
                except (EvalError, ValueError, ZeroDivisionError):
                    x = None
            if x is None or (ineqs and not ok(x)):
                cl = [{'type': 'ineq', 'fun': ineq_res}] if ineqs else []
                r = so.minimize(lambda z: float(np.sum(eq_res(z, name == 'Find') ** 2)) if eqs else 0.0, x0,
                                method='SLSQP', constraints=cl, options={'maxiter': 1000, 'ftol': 1e-16})
                x = r.x
            if name == 'Find' and not ok(x):
                raise EvalError('Find: ingen løsning fundet – prøv andre gæt eller brug Minerr')
            return result(x)

    def _mathcad_odesolve_form(self, args):
        return 1 <= len(args) <= 4 and not any(isinstance(a, Bin) and a.op == '==' for a in args)

    def _odesolve_block(self, args, env, local):
        cons = self._block_constraints()
        if not cons:
            raise EvalError('Odesolve kræver en solve-blok: Given, differentialligning(er) og betingelser')
        called = {x.name.rstrip("'") for c in cons for x in walk(c) if isinstance(x, Call)}
        args = list(args)
        if isinstance(args[0], Matrix) or (len(args) >= 3 and isinstance(args[0], Id) and
                                          args[0].name in called and isinstance(args[1], Id)):
            fnode, args = args[0], args[1:]
            funcs = ODE._func_names(fnode)
        else:
            lhs = getattr(self, 'cur_lhs', None)
            if isinstance(lhs, Id):
                funcs = [lhs.name]
            elif isinstance(lhs, Matrix):
                funcs = [e.name for r in lhs.rows for e in r]
            else:
                funcs = sorted({x.name.rstrip("'") for c in cons for x in walk(c)
                                if isinstance(x, Call) and x.name.endswith("'")})
            funcs = [f for f in funcs if f in called] or funcs
        if len(args) < 2 or not isinstance(args[0], Id):
            raise EvalError('Odesolve(x, b)  eller  Odesolve([y1; y2], x, b)')
        tvar, bnode = args[0].name, args[1]
        eqs, conds = [], []
        for c in cons:
            if not (isinstance(c, Bin) and c.op == '=='):
                continue
            derivs = [ODE._deriv_of(x, funcs, tvar) for x in walk(c) if isinstance(x, Call)]
            if any(d is not None and d[1] >= 1 and isinstance(d[2], Id) and d[2].name == tvar
                   for d in derivs):
                eqs.append(c)
            elif isinstance(c.a, Call) and c.a.name.rstrip("'") in funcs and len(c.a.args) == 1:
                conds.append(c)
        if not eqs:
            raise EvalError('Odesolve: ingen differentialligning i solve-blokken')
        if not conds:
            raise EvalError('Odesolve: ingen begyndelsesbetingelser i solve-blokken')
        pts = [ODE._float(self, c.a.args[0], env, local) for c in conds]
        b = ODE._float(self, bnode, env, local)
        t1, t2 = min(pts + [b]), max(pts + [b])
        if t1 == t2:
            raise EvalError('Odesolve: slutpunktet er lig med begyndelsespunktet')
        eqn = eqs[0] if len(eqs) == 1 else Matrix([[e] for e in eqs])
        fn = Id(funcs[0]) if len(funcs) == 1 else Matrix([[Id(f)] for f in funcs])
        oargs = [eqn, fn, Id(tvar), Num(repr(t1)), Num(repr(t2))] + conds
        return ODE.odesolve(self, oargs, env, local)

    def ev_piecewise(self, node, env, local, mode='num'):
        """Evaluer med frie variable, hvor if-programmer må blive til Piecewise (til lambdify)."""
        old = getattr(self, 'allow_piecewise', False)
        self.allow_piecewise = True
        try:
            return self.ev(node, env, local, mode)
        finally:
            self.allow_piecewise = old

    def _plot_deferrable(self, vals):
        syms = getattr(self, 'plot_symbols', None)
        return bool(syms) and any(isinstance(v, sp.Basic) and (v.free_symbols & syms) for v in vals)

    def _apply(self, f, vals):
        """Kald en brugerfunktion med færdigberegnede argumenter."""
        fenv = dict(f.env)
        fenv[f.name] = f
        return self.ev(f.body, fenv, dict(zip(f.params, vals)), 'num')

    def _fit(self, name, args, env, local):
        n_need = 3 if name == 'linfit' else 4
        if len(args) != n_need or not isinstance(args[-1], Id):
            raise EvalError('linfit(vx, vy, F)  med F(x) := [f1(x); f2(x); ...]' if name == 'linfit'
                            else 'genfit(vx, vy, vg, F)  med F(x, p) := model med parametervektor p')
        f = local.get(args[-1].name, env.get(args[-1].name))
        if not isinstance(f, UserFunc):
            raise EvalError(f"'{args[-1].name}' skal være en brugerdefineret funktion")
        vx = [float(sp.re(sp.N(_mag(v)))) for v in _vec(self.ev(args[0], env, local))]
        vy = np.array([float(sp.re(sp.N(_mag(v)))) for v in _vec(self.ev(args[1], env, local))])
        if name == 'linfit':
            rows = []
            for x in vx:
                r = self._apply(f, [sp.Float(x)])
                rows.append([float(sp.re(sp.N(_mag(e)))) for e in (r if isinstance(r, sp.MatrixBase) else [r])])
            coef, *_ = np.linalg.lstsq(np.array(rows), vy, rcond=None)
            return _from_np(coef.reshape(-1, 1))
        from scipy.optimize import curve_fit
        g = [float(sp.re(sp.N(_mag(v)))) for v in _vec(self.ev(args[2], env, local))]

        def model(x, *p):
            P = sp.Matrix([sp.Float(v) for v in p])
            return np.array([float(sp.re(sp.N(_mag(self._apply(f, [sp.Float(xx), P]))))) for xx in x])
        try:
            p, _ = curve_fit(model, np.array(vx), vy, p0=g, maxfev=5000)
        except Exception as ex:
            raise EvalError(f'genfit konvergerede ikke: {ex}')
        return _from_np(p.reshape(-1, 1))

    def _bound(self, node):
        if not isinstance(node, Id):
            raise EvalError('Integrations-/summationsvariablen skal være et navn')
        return node.name

    # ------------------------------------------------- symbolske transformationer
    def _transform(self, name, args, env, local):
        dv1, dv2 = TRANSFORMS[name]
        if not 1 <= len(args) <= 3:
            raise EvalError(f'{name}(f, {dv1}, {dv2})')
        v1 = self._bound(args[1]) if len(args) >= 2 else dv1
        v2 = self._bound(args[2]) if len(args) == 3 else dv2
        if v1 == v2:
            raise EvalError('De to variable skal være forskellige')
        kind = name.replace('inv', 'i') if name.startswith('inv') else name
        x = {'laplace': sp.Symbol(v1, positive=True), 'ilaplace': sp.Symbol(v1),
             'fourier': sp.Symbol(v1, real=True), 'ifourier': sp.Symbol(v1, real=True),
             'ztrans': sp.Symbol(v1, integer=True, nonnegative=True), 'iztrans': sp.Symbol(v1)}[kind]
        y = {'laplace': sp.Symbol(v2), 'ilaplace': sp.Symbol(v2, positive=True),
             'fourier': sp.Symbol(v2, real=True), 'ifourier': sp.Symbol(v2, real=True),
             'ztrans': sp.Symbol(v2), 'iztrans': sp.Symbol(v2, integer=True, nonnegative=True)}[kind]
        f = self.ev(args[0], env, {**local, v1: x, v2: y}, 'sym')
        if isinstance(f, (sp.MatrixBase, UserFunc, RangeVal, str)):
            raise EvalError(f'{name} kræver et skalart udtryk')
        try:
            if kind == 'laplace':
                r = sp.laplace_transform(f, x, y, noconds=True)
            elif kind == 'ilaplace':
                r = sp.inverse_laplace_transform(f, x, y).subs(sp.Heaviside(y), 1)
            elif kind == 'fourier':        # Mathcad: F(ω) = ∫ f(t)·e^(-iωt) dt
                k = sp.Dummy('k', real=True)
                r = sp.fourier_transform(f, x, k).subs(k, y / (2 * sp.pi))
            elif kind == 'ifourier':       # f(t) = 1/(2π) ∫ F(ω)·e^(iωt) dω
                k = sp.Dummy('k', real=True)
                r = sp.inverse_fourier_transform(f.subs(x, 2 * sp.pi * k), k, y)
            elif kind == 'ztrans':         # F(z) = Σ f(n)·z^-n, n = 0..∞
                if f.has(sp.Float):
                    f = sp.nsimplify(f, rational=True)
                r = sp.summation(f * y ** (-x), (x, 0, sp.oo))
                if isinstance(r, sp.Piecewise):
                    r = r.args[0][0]
                if r.has(sp.Sum):
                    raise EvalError('ztrans: summen kunne ikke bestemmes')
            else:
                if f.has(sp.Float):
                    f = sp.nsimplify(f, rational=True)
                r = _iztrans(f, x, y)
        except EvalError:
            raise
        except Exception as ex:
            raise EvalError(f'{name}: {ex}')
        if r.has(sp.LaplaceTransform, sp.InverseLaplaceTransform, sp.FourierTransform,
                 sp.InverseFourierTransform):
            raise EvalError(f'{name}: ingen lukket form fundet')
        r = sp.simplify(r)
        return r.xreplace({x: sp.Symbol(v1), y: sp.Symbol(v2)})

    # ------------------------------------------------------ komplekse integraler
    def _cfunc(self, body, z):
        expr = sp.N(_mag(body))
        free = expr.free_symbols - {z}
        if free:
            raise EvalError(f"{', '.join(sorted(str(s) for s in free))} er ikke defineret")
        g = sp.lambdify(z, expr, 'numpy')
        return lambda w: complex(g(np.complex128(w)))

    def _cquad(self, h, lo, hi):
        import warnings
        from scipy.integrate import quad
        try:
            with warnings.catch_warnings():
                warnings.simplefilter('ignore')
                re_, _ = quad(lambda t: h(t).real, lo, hi, limit=400)
                im_, _ = quad(lambda t: h(t).imag, lo, hi, limit=400)
        except Exception as ex:
            raise EvalError(f'Integralet kunne ikke beregnes: {ex}')
        return complex(re_, im_)

    def _path_integral(self, body, z, pts, mode):
        """∫ f(z) dz langs de rette linjestykker pts[0] -> pts[1] -> ..."""
        if mode == 'sym':
            t = sp.Dummy('t', real=True)
            tot = sp.Integer(0)
            for a, b in zip(pts, pts[1:]):
                tot += sp.integrate(body.subs(z, a + (b - a) * t) * (b - a), (t, 0, 1))
            if not tot.has(sp.Integral):
                return sp.simplify(tot)
        f = self._cfunc(body, z)
        tot = 0j
        for a, b in zip(pts, pts[1:]):
            a, b = complex(sp.N(_mag(a))), complex(sp.N(_mag(b)))
            tot += self._cquad(lambda t: f(a + (b - a) * t) * (b - a), 0.0, 1.0)
        return _cnum(tot)

    def _circle_integral(self, body, z, z0, r, mode):
        """∮ f(z) dz mod uret langs |z - z0| = r."""
        z0n, rn = complex(sp.N(_mag(z0))), float(sp.re(sp.N(_mag(r))))
        if rn <= 0:
            raise EvalError('Radius skal være positiv')
        if mode == 'sym':
            try:
                num, den = sp.fraction(sp.together(body))
                poles = sp.roots(sp.Poly(den, z))
                if poles and sum(poles.values()) == sp.Poly(den, z).degree():
                    tot = sp.Integer(0)
                    for a in poles:
                        d = abs(complex(sp.N(a)) - z0n)
                        if abs(d - rn) < 1e-12 * (1 + rn):
                            raise EvalError(f'Pol på integrationsvejen (z = {a})')
                        if d < rn:
                            tot += sp.residue(body, z, a)
                    r1 = sp.simplify(2 * sp.pi * sp.I * tot)
                    r2 = sp.simplify(sp.expand_complex(r1)) if r1.is_number else r1
                    return r2 if sp.count_ops(r2) < sp.count_ops(r1) else r1
                if not den.has(z):
                    return sp.Integer(0)       # analytisk (Cauchy)
            except EvalError:
                raise
            except Exception:
                pass
        f = self._cfunc(body, z)

        def h(th):
            e = np.exp(1j * th)
            return f(z0n + rn * e) * 1j * rn * e
        return _cnum(self._cquad(h, 0.0, 2 * np.pi))

    # ------------------------------------------------------ ODE (Mathcad-stil)
    def _ode(self, name, args, env, local):
        if len(args) != 5 or not isinstance(args[4], Id):
            raise EvalError(f'{name}(y, x1, x2, npoints, D) hvor D(x, y) er en funktion')
        f = local.get(args[4].name, env.get(args[4].name))
        if not isinstance(f, UserFunc) or len(f.params) != 2:
            raise EvalError(f"'{args[4].name}' skal være en funktion D(x, y)")
        E = lambda c: self.ev(c, env, local)
        y0 = E(args[0])
        scalar = not isinstance(y0, sp.MatrixBase)
        y0v = np.array([float(sp.re(sp.N(_mag(v)))) for v in ([y0] if scalar else list(y0))])
        x1, x2 = (float(sp.re(sp.N(_mag(E(a))))) for a in args[1:3])
        npts = _to_int(E(args[3]), 'npoints')
        if npts < 1:
            raise EvalError('npoints skal være mindst 1')
        n = len(y0v)
        fenv = dict(f.env)
        fenv[f.name] = f
        # forsøg hurtig vej: symbolsk udtryk -> numpy
        X = sp.Symbol('_odex_')
        Ys = [sp.Symbol(f'_odey{k}_') for k in range(n)]
        Yarg = Ys[0] if scalar else sp.Matrix(Ys)
        def F_slow(x, y):
            yv = sp.Float(y[0]) if scalar else sp.Matrix([sp.Float(v) for v in y])
            r = self.ev(f.body, fenv, {f.params[0]: sp.Float(x), f.params[1]: yv}, 'num')
            rl = [r] if not isinstance(r, sp.MatrixBase) else list(r)
            if len(rl) != n:
                raise EvalError('D(x, y) skal returnere en vektor af samme længde som y')
            return np.array([float(sp.re(sp.N(_mag(e)))) for e in rl])

        F = F_slow
        try:
            r = self.ev_piecewise(f.body, fenv, {f.params[0]: X, f.params[1]: Yarg}, 'num')
            rl = [r] if not isinstance(r, sp.MatrixBase) else list(r)
            if len(rl) == n:
                rl = [sp.N(_mag(e)) for e in rl]
                if all(e.free_symbols <= {X, *Ys} for e in rl):
                    g = ODE._fast_scalar(sp.lambdify([X] + Ys, rl, 'numpy'), [X] + Ys, rl)

                    def F(x, y):
                        v = g(x, y)
                        if np.isnan(v).any() and not np.isnan(y).any():
                            # fx negativt tal i brøkpotens: numpy giver nan, Mathcad regner komplekst
                            return F_slow(x, y)
                        return v
        except Exception:
            F = F_slow
        xs = np.linspace(x1, x2, npts + 1)
        if name == 'rkfixed':
            Y = np.zeros((npts + 1, n))
            Y[0] = y0v
            hstep = (x2 - x1) / npts
            for i in range(npts):
                x, y = xs[i], Y[i]
                k1 = F(x, y)
                k2 = F(x + hstep / 2, y + hstep / 2 * k1)
                k3 = F(x + hstep / 2, y + hstep / 2 * k2)
                k4 = F(x + hstep, y + hstep * k3)
                Y[i + 1] = y + hstep / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        else:
            from scipy.integrate import solve_ivp
            sol = solve_ivp(F, (x1, x2), y0v, method='RK45', t_eval=xs, rtol=1e-9, atol=1e-12)
            if not sol.success:
                raise EvalError(f'Rkadapt: {sol.message}')
            Y = sol.y.T
        return _from_np(np.column_stack([xs, Y]))

    def _num_derivative(self, node, var, x0, order, env, local, mode):
        """Numerisk afledt (5-punkts differenskvotient), når udtrykket ikke kan differentieres symbolsk."""
        if order not in (1, 2):
            raise EvalError('Numerisk differentiation understøtter kun 1. og 2. afledte')
        m0, ux = U.split_unit(sp.N(x0))
        if not m0.is_number:
            raise EvalError(f'{var} skal have en talværdi')
        c = float(sp.re(m0))
        h = 1e-3 * max(1.0, abs(c)) if order == 1 else 1e-2 * max(1.0, abs(c))

        def g(t):
            return self.ev(node, env, {**local, var: sp.Float(t) * ux}, mode)
        try:
            f = [g(c + k * h) for k in (-2, -1, 1, 2)]
            if order == 1:
                d = (f[0] - 8 * f[1] + 8 * f[2] - f[3]) / (12 * h)
            else:
                d = (-f[0] + 16 * f[1] - 30 * g(c) + 16 * f[2] - f[3]) / (12 * h * h)
        except EvalError:
            # ved kanten af et definitionsområde (fx Odesolve-intervallet): ensidet differens
            try:
                s, f = 1, [g(c), g(c + h), g(c + 2 * h)]
            except EvalError:
                s, f = -1, [g(c), g(c - h), g(c - 2 * h)]
            if order == 1:
                d = s * (-3 * f[0] + 4 * f[1] - f[2]) / (2 * h)
            else:
                d = (f[0] - 2 * f[1] + f[2]) / (h * h)
        return d / ux ** order

    def _pointwise_integral(self, node, var, a, b, env, local, mode):
        """Numerisk integral, hvor integranden beregnes punktvis (fx løkker og betingelser,
        der ikke kan skrives som et udtryk). Grænser og integrand regnes i SI."""
        from scipy.integrate import quad
        na, ua = U.split_unit(sp.N(a))
        nb, ub = U.split_unit(sp.N(b))
        unit_x = ua if ua != 1 else ub
        unit_f = [None]

        def g(t):
            v = self.ev(node, env, {**local, var: sp.Float(t) * unit_x}, mode)
            if isinstance(v, (sp.MatrixBase, UserFunc, RangeVal, str)):
                raise EvalError('Integranden skal være en skalar')
            m, u = U.split_unit(sp.N(v))
            if unit_f[0] is None and m != 0:
                unit_f[0] = u
            if not m.is_number:
                free = _real_syms(m)
                raise EvalError(f"{', '.join(sorted(str(s) for s in free))} er ikke defineret" if free
                                else 'Integranden skal være numerisk')
            return complex(m)

        lo = -np.inf if na == -sp.oo else float(na)
        hi = np.inf if nb == sp.oo else float(nb)
        cache = {}

        def gc(t):
            if t not in cache:
                cache[t] = g(t)
            return cache[t]
        # punktvis beregning er dyr: Mathcads standardtolerance (TOL = 0,001) er langt grovere end dette
        opts = dict(limit=50, epsabs=1e-12, epsrel=1e-7)
        re, _ = quad(lambda t: gc(t).real, lo, hi, **opts)
        im = 0.0
        if any(abs(v.imag) > 1e-14 * max(1.0, abs(v.real)) for v in cache.values()):
            im, _ = quad(lambda t: gc(t).imag, lo, hi, **opts)
        val = sp.Float(re) + (sp.I * sp.Float(im) if abs(im) > 1e-14 * max(1.0, abs(re)) else 0)
        return val * (unit_f[0] if unit_f[0] is not None else 1) * unit_x

    def _num_integral(self, body, x, a, b):
        from scipy.integrate import quad
        a, b = sp.N(a), sp.N(b)
        na, ua = U.split_unit(a) if a.is_finite is not False else (a, 1)
        nb, ub = U.split_unit(b) if b.is_finite is not False else (b, 1)
        unit_x = ua if ua != 1 else ub
        # integrand vurderet i SI; x-variablen bærer enhed
        fx = body.subs(x, x * unit_x)
        free = sp.N(fx).free_symbols - U.BASE_SYMS - {x}
        if free:
            raise EvalError(f"{', '.join(sorted(str(s) for s in free))} er ikke defineret")
        fa_, fb_ = float(sp.re(na)), float(sp.re(nb))
        if np.isfinite(fa_) and np.isfinite(fb_):
            probes = [fa_ + c * (fb_ - fa_) for c in (0.5, 0.3719, 0.8137, 0.1234)]
        else:
            probes = [1.0, 0.5, 2.0, -1.0]
        unit_f = sp.Integer(1)
        try:
            for pt in probes:         # enheden aflæses i et punkt hvor integranden ikke er 0
                val = sp.N(fx.subs(x, pt))
                if val != 0:
                    _, unit_f = U.split_unit(val)
                    break
        except ValueError as ex:
            raise EvalError(str(ex))
        mag = sp.lambdify(x, _mag(fx), 'numpy')
        lo = -np.inf if na == -sp.oo else float(na)
        hi = np.inf if nb == sp.oo else float(nb)
        try:
            re, _ = quad(lambda t: float(np.real(mag(t))), lo, hi, limit=200)
            im, _ = quad(lambda t: float(np.imag(mag(t))), lo, hi, limit=200)
        except Exception as ex:
            raise EvalError(f'Integralet kunne ikke beregnes: {ex}')
        return (sp.Float(re) + sp.I * sp.Float(im)) * unit_f * unit_x

    def _root(self, args, env, local, mode):
        from scipy.optimize import brentq
        if len(args) not in (2, 4):
            raise EvalError('root(f(x), x) eller root(f(x), x, a, b)')
        var = self._bound(args[1])
        x = sp.Symbol(var)
        loc0 = {k: v for k, v in local.items() if k != _OWNED}
        try:                                   # symbolsk udtryk i x (hurtigt) ...
            body = sp.N(self.ev_piecewise(args[0], env, {**loc0, var: x}, mode))
            if isinstance(body, (sp.MatrixBase, UserFunc, RangeVal, str)) or \
                    not isinstance(body, sp.Basic) or (_real_syms(body) - {x}):
                body = None
        except (EvalError, TypeError, ValueError, AttributeError):
            body = None                        # ... ellers punktvis (programmer, if, integraler i f)

        def numfun(unit):
            if body is not None:
                g = sp.lambdify(x, _mag(body.subs(x, x * unit)), 'numpy')
                return lambda t: float(np.real(g(t)))

            def h(t):
                v = self.ev(args[0], env, {**loc0, var: sp.Float(float(t)) * unit}, 'num')
                m = sp.N(_mag(v))
                if not m.is_number:
                    raise EvalError(f"{', '.join(sorted(map(str, _real_syms(m))))} er ikke defineret")
                return float(sp.re(m))
            return h
        if len(args) == 4:
            a = sp.N(self.ev(args[2], env, local, mode))
            b = sp.N(self.ev(args[3], env, local, mode))
            na, ua = U.split_unit(a)
            nb, _ = U.split_unit(b)
            g = numfun(ua)
            try:
                r = brentq(g, float(na), float(nb), xtol=1e-14)
            except ValueError:
                raise EvalError('f(a) og f(b) skal have forskelligt fortegn')
            return sp.Float(r) * ua
        guess = local[var] if var in local else env.get(var, sp.Integer(1))
        if isinstance(guess, (sp.MatrixBase, RangeVal, UserFunc)):
            raise EvalError('Gættet skal være skalar')
        ng, ug = U.split_unit(sp.N(guess))
        try:                                   # gættet er allerede en rod (som i Mathcad)
            m0 = sp.N(_mag(self.ev(args[0], env, {**loc0, var: guess}, 'num')))
            if getattr(m0, 'is_number', False) and abs(complex(m0)) < 1e-12:
                return sp.N(guess)
        except (EvalError, TypeError, ValueError, ArithmeticError, AttributeError):
            pass
        if body is not None:
            expr = _mag(body.subs(x, x * ug))
            if sp.N(ng).is_real is not False:
                # hurtig vej: sekantmetode på en math-lambdify (nsolve er ~10× langsommere, og root
                # kaldes ofte tusindvis af gange inde i integraler og løkker)
                try:
                    fl = sp.lambdify(x, expr, 'math')
                    x0 = float(ng)
                    with np.errstate(all='ignore'):
                        from scipy.optimize import newton as _newton
                        r = float(_newton(lambda t: float(fl(t)), x0, x1=x0 * 1.001 + 1e-4,
                                          tol=1e-14, maxiter=100))
                    f0 = abs(float(fl(x0)))
                    fr = abs(float(fl(r)))
                    if np.isfinite(r) and np.isfinite(fr) and (fr <= 1e-10 * max(1.0, f0) or fr < 1e-13):
                        return sp.Float(r) * ug
                except Exception:
                    pass
            try:
                r = sp.nsolve(expr, x, complex(ng) if sp.N(ng).is_real is False else float(ng))
                return sp.N(r) * ug
            except Exception:
                pass
        if sp.N(ng).is_real is False:
            raise EvalError('root fandt ingen løsning – prøv et andet gæt')
        g = numfun(ug)
        x0 = float(sp.re(ng))
        import warnings
        from scipy import optimize as so
        f0 = None

        def good(r):
            nonlocal f0
            if f0 is None:
                try:
                    f0 = abs(g(x0)) if np.isfinite(x0) else 1.0
                except (EvalError, ArithmeticError, ValueError):
                    f0 = 1.0
            try:
                fr = abs(g(r))
            except (EvalError, ArithmeticError, ValueError):
                return False
            return bool(np.isfinite(r) and np.isfinite(fr) and (fr <= 1e-9 * max(1.0, f0) or fr < 1e-12))
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            # sekantmetoden, som Mathcad; fsolve kun hvis den ikke giver en rod
            solvers = (lambda: so.newton(g, x0, x1=x0 * 1.001 + 1e-4, tol=1e-13, maxiter=200),
                       lambda: float(so.fsolve(lambda z: [g(z[0])], [x0], xtol=1e-13)[0]))
            for solver in solvers:
                try:
                    r = float(solver())
                except (RuntimeError, ArithmeticError, ValueError, OverflowError, EvalError, TypeError):
                    continue
                if good(r):
                    return sp.Float(r) * ug
        raise EvalError('root fandt ingen løsning – prøv et andet gæt')

    def _solve(self, args, env, local, mode):
        """solve(f(x), x): alle rødder (også komplekse) af f(x) = 0. Ligning: solve(a == b, x)."""
        if len(args) != 2:
            raise EvalError('solve(f(x), x)')
        var = self._bound(args[1])
        x = sp.Symbol(var)
        f = self.ev(args[0], env, {**local, var: x}, mode)
        if isinstance(f, sp.Equality):
            f = f.lhs - f.rhs
        if mode != 'sym':
            f = sp.nsimplify(f, rational=True) if not f.has(*U.BASE_SYMS) and f.free_symbols <= {x} else f
        try:
            poly = sp.Poly(f, x)
            if poly.degree() >= 1 and not (poly.free_symbols - {x}) and mode != 'sym':
                roots = [sp.N(r) for r in sp.Poly(sp.N(f), x).nroots(n=15, maxsteps=200)]
                return sp.Matrix(roots)
        except (sp.PolynomialError, sp.GeneratorsNeeded):
            pass
        try:
            sols = sp.solve(f, x)
        except NotImplementedError:
            sols = []
        if not sols and mode != 'sym':
            return sp.Matrix([self._root([args[0], args[1]], env, local, mode)])
        if not sols:
            raise EvalError('Ingen løsning fundet')
        return sp.Matrix(sols if mode == 'sym' else [sp.N(r) for r in sols])

    # ---------------------------------------------------- range-iteration
    def range_names(self, node, env, local=()):
        names = []

        def visit(n, bound):
            # bundne variable (sum(f, n, a, b), int, diff, root, ...) er ikke områdevariable i udtrykket
            if isinstance(n, Call) and len(n.args) >= 2 and isinstance(n.args[1], Id) and (
                    (n.name in ('sum', 'product', 'int') and len(n.args) >= 4) or
                    n.name in ('diff', 'root', 'limit', 'pdiff')):
                bound = bound | {n.args[1].name}
            if isinstance(n, Id) and n.name not in local and n.name not in bound and \
                    isinstance(env.get(n.name), RangeVal) and n.name not in names:
                names.append(n.name)
            for c in children(n):
                visit(c, bound)

        visit(node, frozenset())
        return names

    def eval_iter(self, node, env, mode='num'):
        try:
            return self._eval_iter(node, env, mode)
        except _Return as r:              # return i et program på øverste niveau
            return r.value

    def _eval_iter(self, node, env, mode='num'):
        rn = self.range_names(node, env)
        if not rn:
            return self.ev(node, env, {}, mode)
        if len(rn) > 2:
            raise EvalError('Højst to områdevariable pr. udtryk')
        lists = [env[r].values for r in rn]
        if len(rn) == 1:
            vals = [self.ev(node, env, {rn[0]: v}, mode) for v in lists[0]]
            if any(isinstance(v, sp.MatrixBase) for v in vals):
                raise EvalError('Resultatet skal være skalar for hver værdi af områdevariablen')
            return sp.Matrix(vals)
        return sp.Matrix(len(lists[0]), len(lists[1]),
                         lambda i, j: self.ev(node, env, {rn[0]: lists[0][i], rn[1]: lists[1][j]}, mode))

    # ------------------------------------------------------- statements
    def check_defined(self, v):
        if isinstance(v, sp.MatrixBase) and getattr(v, '_np', None) is not None:
            return
        if isinstance(v, sp.MatrixBase):
            for e in v:
                self.check_defined(e)
            return
        if isinstance(v, (UserFunc, RangeVal, str, ODE.NumFunc)):
            return
        free = _real_syms(sp.sympify(v))
        if free:
            names = ', '.join(sorted(str(s) for s in free))
            raise EvalError(f'{names} er ikke defineret')

    def _run_program(self, node, env, mode='num'):
        """Program på øverste niveau (SMath: line/while/for direkte i arket): lokale tildelinger
        bliver til arkvariable, som i SMath."""
        loc = {}
        try:
            v = self.ev(node, env, loc, mode)
        except _Return as r:
            v = r.value
        targets = set()
        for x in walk(node):
            if isinstance(x, Assign):
                t = x.lhs
                if isinstance(t, Index):
                    t = t.base
                if isinstance(t, (Id, Call)):
                    targets.add(t.name)
                elif isinstance(t, Matrix):
                    targets.update(e.name for r in t.rows for e in r)
            elif isinstance(x, Call) and x.name == 'for' and x.args and isinstance(x.args[0], Id):
                targets.add(x.args[0].name)
        for t in targets:
            if t in loc:
                env[t] = loc[t]
        return v

    def execute(self, stmt: Stmt, env) -> Result:
        s = self.settings
        self.cur_lhs = stmt.lhs
        if stmt.kind in ('define', 'gdefine'):
            lhs = stmt.lhs
            if isinstance(lhs, Matrix):            # [a; b] := v
                names = [e.name for r in lhs.rows for e in r]
                v = self.eval_iter(stmt.rhs, env)
                for nm, x in zip(names, self._split_multi(v, len(names))):
                    self.check_defined(x)
                    env[nm] = x
                return Result()
            if isinstance(lhs, Call):
                f = UserFunc(lhs.name, [a.name for a in lhs.args], stmt.rhs, dict(env))
                if getattr(self, 'block_active', False):
                    f.block = list(self.given)
                env[lhs.name] = f
                return Result()
            if isinstance(lhs, Id):
                if isinstance(stmt.rhs, Range):
                    env[lhs.name] = RangeVal(self.range_values(stmt.rhs, env, {}))
                    return Result()
                v = self.eval_iter(stmt.rhs, env)
                self.check_defined(v)
                env[lhs.name] = v
                return Result()
            if isinstance(lhs, Index):
                return self._indexed_assign(lhs, stmt.rhs, env)
        if stmt.kind == 'expr' and isinstance(stmt.rhs, Bin) and stmt.rhs.op in CMP:
            # en ligning vist som notation (fx  f(x) = 0  i en SMath-forklaring): ingen fejl for
            # udefinerede navne – værdien vises alligevel ikke
            try:
                self.eval_iter(stmt.rhs, env)
            except EvalError as ex:
                if 'ikke defineret' not in str(ex):
                    raise
            return Result()
        if stmt.kind == 'eval' or stmt.kind == 'expr':
            if is_program(stmt.rhs) and not self.range_names(stmt.rhs, env):
                v = self._run_program(stmt.rhs, env)
            elif stmt.kind == 'expr':
                # et udtryk uden '=' vises kun (fx en funktionsskabelon  f(x, a, b)  som forklaring);
                # som i Mathcad er navne uden værdi her ikke en fejl
                try:
                    self.eval_iter(stmt.rhs, env)
                except EvalError as ex:
                    msg = str(ex)
                    if 'ikke defineret' not in msg and 'er en funktion' not in msg and \
                            'kræver talværdier' not in msg and 'argument(er)' not in msg:
                        raise
                return Result()
            else:
                v = self.eval_iter(stmt.rhs, env)
            if stmt.kind == 'expr':
                return Result()
            return self.present(v, stmt.unit, env)
        if stmt.kind == 'symeval':
            loc = {}
            v = self.ev(stmt.rhs, env, loc, 'sym')
            if isinstance(v, (UserFunc, RangeVal)):
                raise EvalError('Kan ikke evaluere symbolsk')
            if isinstance(v, sp.MatrixBase):
                v = v.applyfunc(sp.simplify)
                return Result(blocks=[('matrix', [[self.sym_latex(v[i, j]) for j in range(v.cols)]
                                                   for i in range(v.rows)])], sym=v)
            v = sp.simplify(v)
            return Result(blocks=[('latex', self.sym_latex(v))], sym=v)
        raise EvalError('Ukendt sætning')

    def _indexed_assign(self, lhs: Index, rhs, env):
        if not isinstance(lhs.base, Id):
            raise EvalError('Ugyldig indekseret tildeling')
        name = lhs.base.name
        o = self.settings.origin
        cur = env.get(name)
        M = cur.copy() if isinstance(cur, sp.MatrixBase) else sp.zeros(0, 0)
        rn = []
        for ix in lhs.idx:
            for r in self.range_names(ix, env):
                if r not in rn:
                    rn.append(r)
        combos = itertools.product(*[env[r].values for r in rn]) if rn else [()]
        cells = {}                         # saml først alle elementer – matricen bygges én gang
        for combo in combos:
            loc = dict(zip(rn, combo))
            idx = [_to_int(self.ev(i, env, loc)) - o for i in lhs.idx]
            if min(idx) < 0:
                raise EvalError('Indeks uden for området')
            val = self.ev(rhs, env, loc)
            if isinstance(val, (sp.MatrixBase, UserFunc, RangeVal)):
                raise EvalError('Elementet skal være skalar')
            self.check_defined(val)
            cells[(idx[0], 0) if len(idx) == 1 else (idx[0], idx[1])] = val
        if cells:
            nr = max(M.rows, max(r for r, _ in cells) + 1)
            nc = max(M.cols, max(c for _, c in cells) + 1)
            data = [[M[r, c] if r < M.rows and c < M.cols else sp.Integer(0) for c in range(nc)]
                    for r in range(nr)]
            for (r, c), val in cells.items():
                data[r][c] = val
            M = sp.Matrix(data)
        env[name] = M
        return Result()

    def sym_latex(self, v):
        names = {b: r'\mathrm{%s}' % k for b, k in U.SYM_TO_NAME.items()}
        try:
            t = sp.latex(v, symbol_names=names, mul_symbol='dot', inv_trig_style='full')
        except Exception:
            t = str(v)
        return t.replace(r'\operatorname', r'\mathrm')

    def scalar_value(self, v):
        v = sp.N(v, 15)
        free = v.free_symbols - U.BASE_SYMS
        if free:
            raise EvalError(f"{', '.join(sorted(str(x) for x in free))} er ikke defineret")
        try:
            num, unit = U.split_unit(v)
        except ValueError as ex:
            raise EvalError(str(ex))
        if not sp.N(num).is_number:
            raise EvalError('Resultatet er ikke numerisk')
        try:
            return complex(num), unit
        except (TypeError, OverflowError):
            return sp.N(num), unit

    def present(self, v, unit_node, env) -> Result:
        s = self.settings
        if isinstance(v, (UserFunc, ODE.NumFunc)):
            raise EvalError(f"'{v.name}' er en funktion – angiv argumenter, fx {v.name}(1)")
        if isinstance(v, str):
            return Result(blocks=[('latex', node_latex(Str(v)))])
        override = None
        if unit_node is not None:
            uv = sp.N(self.ev(unit_node, env, {}))
            try:
                un, uu = U.split_unit(uv)
            except ValueError as ex:
                raise EvalError(str(ex))
            override = (complex(un), uu, node_latex(unit_node, frozenset(env)))

        def cell(x):
            if isinstance(x, StrSym):
                return node_latex(Str(x.text)), (0j, sp.Integer(1))
            num, unit = self.scalar_value(x)
            if override:
                if U.dims_of(unit) != U.dims_of(override[1]) and num != 0:
                    raise EvalError('Enheden passer ikke til resultatet')
                return fmt_number(num / override[0], s.decimals, s.exp_threshold), (num, unit)
            ul = U.unit_latex(unit)
            t = fmt_number(num, s.decimals, s.exp_threshold)
            return (t + (r'\ ' + ul if ul else '')), (num, unit)

        if isinstance(v, sp.MatrixBase):
            cells, raw = [], []
            R, Cn = min(v.rows, 24), min(v.cols, 12)
            for i in range(R):
                row, rrow = [], []
                for j in range(Cn):
                    t, r = cell(v[i, j])
                    row.append(t)
                    rrow.append(r)
                if Cn < v.cols:
                    row.append(r'\cdots')
                cells.append(row)
                raw.append(rrow)
            if R < v.rows:
                cells.append([r'\vdots'] * len(cells[0]))
            blocks = [('matrix', cells)]
            if v.rows > 24 or v.cols > 12:
                blocks.append(('latex', r'\ \ (%d\times%d)' % (v.rows, v.cols)))
            if override:
                blocks.append(('latex', r'\ ' + override[2]))
            return Result(blocks=blocks, matrix=raw)
        t, r = cell(v)
        blocks = [('latex', t + (r'\ ' + override[2] if override else ''))]
        return Result(blocks=blocks, scalar=r)

    # ----------------------------------------------------------- dokument
    def run(self, items):
        """items: liste af (key, Stmt|None, parse_error) i dokumentrækkefølge.
        Returnerer dict key->Result. Globale definitioner udføres først."""
        env = {}
        self.global_env = env
        results = {}
        ordered = [it for it in items if it[1] is not None and it[1].kind == 'gdefine'] + \
                  [it for it in items if not (it[1] is not None and it[1].kind == 'gdefine')]
        self.given = None              # aktiv solve-blok (Given): liste af betingelser
        given_used = False
        for key, stmt, perr in ordered:
            if getattr(self, 'cancelled', False):     # afbrudt af GUI'en (arket er ændret)
                break
            if stmt is None:
                results[key] = Result(ok=False, error=perr or 'Syntaksfejl')
                continue
            if stmt.kind == 'expr' and isinstance(stmt.rhs, Id) and stmt.rhs.name in ('Given', 'given'):
                self.given, given_used = [], False
                results[key] = Result()
                results[key].env_snapshot = dict(env)
                continue
            if self.given is not None and not given_used and stmt.kind == 'expr' and \
                    isinstance(stmt.rhs, Bin) and stmt.rhs.op in CMP:
                self.given.append(stmt.rhs)           # betingelse i solve-blokken – regnes af Find m.fl.
                results[key] = Result()
                results[key].env_snapshot = dict(env)
                continue
            self.block_active = False
            if self.given is not None and any(isinstance(x, Call) and x.name in
                                              ('Find', 'Minerr', 'Maximize', 'Minimize', 'Odesolve')
                                              for x in walk(stmt.rhs)):
                self.block_active = not given_used   # en solve-blok afsluttes af sin første Find
                given_used = True
            try:
                results[key] = self.execute(stmt, env)
            except EvalError as ex:
                results[key] = Result(ok=False, error=str(ex))
            except (_Break, _Continue):
                results[key] = Result(ok=False, error='break/continue uden for en løkke')
            except _Return as r:
                results[key] = Result(ok=False, error='return uden for et program')
            except RecursionError:
                results[key] = Result(ok=False, error='For dyb rekursion')
            except Exception as ex:  # sympy-fejl m.m.
                results[key] = Result(ok=False, error=f'{ex.__class__.__name__}: {ex}')
            results[key].env_snapshot = dict(env)
        self.env = env
        return results

    # ------------------------------------------------------------ plot
    def plot_data(self, ys, xname, xmin, xmax, env, npts=400):
        """Returnér (xs, [ys...]) som numpy-arrays i SI-størrelser."""
        if isinstance(env.get(xname), RangeVal):
            vals = [sp.N(v) for v in env[xname].values]
            ux = next((U.split_unit(v)[1] for v in vals if v != 0), sp.Integer(1))
            xs = np.array([float(sp.re(_mag(v))) for v in vals])
            from_range = True
        else:
            a = sp.N(self.ev(parse_expr(xmin), env, {}))
            b = sp.N(self.ev(parse_expr(xmax), env, {}))
            na, ux = U.split_unit(a)
            nb, _ = U.split_unit(b)
            xs = np.linspace(float(sp.re(na)), float(sp.re(nb)), npts)
            from_range = False
        X = sp.Symbol('_xplot_', real=True)
        out = []
        for ytext in ys:
            node = parse_expr(ytext)
            yv = None
            if not from_range:
                try:
                    e = sp.N(self.ev_piecewise(node, env, {xname: X * ux}))
                    if not isinstance(e, sp.MatrixBase):
                        m = _mag(e)
                        if m.free_symbols <= {X}:
                            f = sp.lambdify(X, m, 'numpy')
                            with np.errstate(all='ignore'):
                                r = np.asarray(f(xs), dtype=complex)
                            r = np.broadcast_to(r, xs.shape)
                            yv = np.where(np.abs(r.imag) < 1e-9 * (1 + np.abs(r.real)), r.real, np.nan)
                except Exception:
                    yv = None
            if yv is None:
                yl = []
                for xv in xs:
                    try:
                        r = sp.N(self.ev(node, env, {xname: sp.Float(xv) * ux if not from_range or not float(xv).is_integer() else sp.Integer(int(xv)) * ux}))
                        m = _mag(r)
                        yl.append(float(m) if m.is_real else np.nan)
                    except Exception:
                        yl.append(np.nan)
                yv = np.array(yl, dtype=float)
            out.append(yv)
        return xs, out


Engine.PROGRAM = {'program': Engine._p_line, 'while': Engine._p_while, 'for': Engine._p_for,
                  'otherwise': Engine._p_otherwise, 'return': Engine._p_return,
                  'onerror': Engine._p_onerror, 'and': Engine._p_and, 'or': Engine._p_or,
                  'xor': Engine._p_xor, 'not': Engine._p_not}


def _raise(msg):
    raise EvalError(msg)
