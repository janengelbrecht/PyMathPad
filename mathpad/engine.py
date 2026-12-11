"""Beregningsmotor: evaluerer regioner i Mathcad-rækkefølge (top->bund, venstre->højre)."""
from __future__ import annotations
import itertools
from dataclasses import dataclass, field
from typing import Any, List, Optional

import numpy as np
import sympy as sp

from .parser import (Num, Id, Str, Bin, Neg, Fact, Call, Index, Range, Matrix, Abs, Stmt,
                     walk, parse_statement, parse_expr, ParseError)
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
           'polydiv', 'if', 'sum', 'product', 'int', 'diff', 'root', 'submatrix', 'last', 'matrix', 'polyroots'}
ALL_FUNCS = sorted(set(BUILTIN) | SPECIAL)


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
            return self.lookup(n.name, env, local, mode)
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
                    row.append(v)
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
                    return base[idx[0]] if idx[0] >= 0 else _raise('Indeks uden for området')
                return base[idx[0], idx[1]] if min(idx) >= 0 else _raise('Indeks uden for området')
            except IndexError:
                raise EvalError('Indeks uden for området')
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
                if op == '+' and AM and BM and A.shape == B.shape:
                    return _from_np(A + B)
                if op == '-' and AM and BM and A.shape == B.shape:
                    return _from_np(A - B)
                if op == '*' and AM and BM and A.shape[1] == B.shape[0]:
                    return _from_np(A @ B)
                if op == '*' and (AM != BM):
                    return _from_np(A * B)
                if op == '/' and AM and not BM:
                    return _from_np(A / B)
        if op == '+':
            if AM != BM:
                raise EvalError('Kan ikke lægge skalar og matrix sammen')
            return a + b
        if op == '-':
            if AM != BM:
                raise EvalError('Kan ikke trække skalar og matrix fra hinanden')
            return a - b
        if op == '*':
            if AM and BM and a.cols == 1 and b.cols == 1 and a.rows == b.rows:
                return a.dot(b)  # Mathcad: prikprodukt af to vektorer
            if AM and BM:
                return _matmul(a, b)
            return a * b
        if op == '/':
            if BM:
                raise EvalError('Kan ikke dividere med en matrix')
            return a / b
        if op == '^':
            if BM:
                raise EvalError('Eksponenten skal være skalar')
            if AM:
                if a.rows != a.cols:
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
        if cnt > 100000:
            raise EvalError('Området er for stort (maks 100000)')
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
        # brugerdefineret funktion har forrang
        if name in local and isinstance(local[name], UserFunc) or \
           (name not in local and name in env and isinstance(env[name], UserFunc)):
            f = local.get(name) or env[name]
            if len(args) != len(f.params):
                raise EvalError(f"'{name}' forventer {len(f.params)} argument(er)")
            vals = [E(a) for a in args]
            loc = dict(zip(f.params, vals))
            fenv = dict(f.env)
            fenv[name] = f   # tillad rekursion
            return self.ev(f.body, fenv, loc, mode)
        fobj = local.get(name) if name in local else env.get(name)
        if isinstance(fobj, ODE.NumFunc):
            if len(args) != fobj.nargs:
                raise EvalError(f"'{name}' forventer {fobj.nargs} argument(er)")
            vals = []
            for a in args:
                v = sp.N(_mag(E(a)))
                if not v.is_number:
                    raise EvalError(f"'{name}' er en numerisk funktion og kræver talværdier")
                vals.append(float(sp.re(v)))
            return fobj(*vals)
        if name in ('odesolve', 'Odesolve'):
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
        if name == 'if':
            if len(args) != 3:
                raise EvalError('if(betingelse, sand, falsk)')
            c = sp.N(E(args[0]))
            if not c.is_number:
                if mode == 'sym':
                    return sp.Piecewise((E(args[1]), c), (E(args[2]), True))
                raise EvalError('Betingelsen skal være numerisk')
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
            acc = sp.Integer(0 if name == 'sum' else 1)
            for k in range(ia, ib + 1):
                v = E(args[0], {**local, var: sp.Integer(k)})
                acc = acc + v if name == 'sum' else acc * v
            return acc
        if name == 'int' and len(args) == 4:
            var = self._bound(args[1])
            x = sp.Symbol(var, real=True)
            body = E(args[0], {**local, var: x})
            a, b = E(args[2]), E(args[3])
            if _nonreal(a) or _nonreal(b):
                # kompleks linjeintegral langs ret linje fra a til b
                z = sp.Symbol(var)
                body = E(args[0], {**local, var: z})
                return self._path_integral(body, z, [a, b], mode)
            if mode == 'sym':
                return sp.integrate(body, (x, a, b))
            return self._num_integral(body, x, a, b)
        if name == 'diff' and len(args) in (2, 3):
            var = self._bound(args[1])
            order = _to_int(E(args[2])) if len(args) == 3 else 1
            x = sp.Symbol(var)
            body = E(args[0], {**local, var: x})
            d = sp.diff(body, x, order)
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
        if name == 'matrix' and len(args) == 3:
            r, c = _to_int(E(args[0])), _to_int(E(args[1]))
            f = args[2]
            if not isinstance(f, Id):
                raise EvalError('matrix(m, n, f): f skal være et funktionsnavn')
            return sp.Matrix(r, c, lambda i, j: self.call(Call(f.name, [Num(str(i + o)), Num(str(j + o))]), env, local, mode))
        if name in BUILTIN and BUILTIN[name] is not None:
            vals = [E(a) for a in args]
            try:
                return BUILTIN[name](*vals)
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
        F = None
        try:
            r = self.ev(f.body, fenv, {f.params[0]: X, f.params[1]: Yarg}, 'num')
            rl = [r] if not isinstance(r, sp.MatrixBase) else list(r)
            if len(rl) == n:
                rl = [sp.N(_mag(e)) for e in rl]
                if all(e.free_symbols <= {X, *Ys} for e in rl):
                    g = sp.lambdify([X] + Ys, rl, 'numpy')
                    F = lambda x, y: np.array(g(x, *y), dtype=float)
        except Exception:
            F = None
        if F is None:
            def F(x, y):
                yv = sp.Float(y[0]) if scalar else sp.Matrix([sp.Float(v) for v in y])
                r = self.ev(f.body, fenv, {f.params[0]: sp.Float(x), f.params[1]: yv}, 'num')
                rl = [r] if not isinstance(r, sp.MatrixBase) else list(r)
                if len(rl) != n:
                    raise EvalError('D(x, y) skal returnere en vektor af samme længde som y')
                return np.array([float(sp.re(sp.N(_mag(e)))) for e in rl])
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
        body = sp.N(self.ev(args[0], env, {**local, var: x}, mode))
        if len(args) == 4:
            a = sp.N(self.ev(args[2], env, local, mode))
            b = sp.N(self.ev(args[3], env, local, mode))
            na, ua = U.split_unit(a)
            nb, _ = U.split_unit(b)
            g = sp.lambdify(x, _mag(body.subs(x, x * ua)), 'numpy')
            try:
                r = brentq(lambda t: float(np.real(g(t))), float(na), float(nb), xtol=1e-14)
            except ValueError:
                raise EvalError('f(a) og f(b) skal have forskelligt fortegn')
            return sp.Float(r) * ua
        guess = env.get(var, sp.Integer(1))
        if isinstance(guess, (sp.MatrixBase, RangeVal, UserFunc)):
            raise EvalError('Gættet skal være skalar')
        ng, ug = U.split_unit(sp.N(guess))
        expr = _mag(body.subs(x, x * ug))
        try:
            r = sp.nsolve(expr, x, complex(ng) if sp.N(ng).is_real is False else float(ng))
        except Exception:
            raise EvalError('root fandt ingen løsning – prøv et andet gæt')
        return sp.N(r) * ug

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
        for x in walk(node):
            if isinstance(x, Id) and x.name not in local and isinstance(env.get(x.name), RangeVal) \
                    and x.name not in names:
                names.append(x.name)
        return names

    def eval_iter(self, node, env, mode='num'):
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
        free = sp.sympify(v).free_symbols - U.BASE_SYMS
        if free:
            names = ', '.join(sorted(str(s) for s in free))
            raise EvalError(f'{names} er ikke defineret')

    def execute(self, stmt: Stmt, env) -> Result:
        s = self.settings
        if stmt.kind in ('define', 'gdefine'):
            lhs = stmt.lhs
            if isinstance(lhs, Call):
                env[lhs.name] = UserFunc(lhs.name, [a.name for a in lhs.args], stmt.rhs, dict(env))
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
        if stmt.kind == 'eval' or stmt.kind == 'expr':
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
        results = {}
        ordered = [it for it in items if it[1] is not None and it[1].kind == 'gdefine'] + \
                  [it for it in items if not (it[1] is not None and it[1].kind == 'gdefine')]
        for key, stmt, perr in ordered:
            if getattr(self, 'cancelled', False):     # afbrudt af GUI'en (arket er ændret)
                break
            if stmt is None:
                results[key] = Result(ok=False, error=perr or 'Syntaksfejl')
                continue
            try:
                results[key] = self.execute(stmt, env)
            except EvalError as ex:
                results[key] = Result(ok=False, error=str(ex))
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
                    e = sp.N(self.ev(node, env, {xname: X * ux}))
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


def _raise(msg):
    raise EvalError(msg)
