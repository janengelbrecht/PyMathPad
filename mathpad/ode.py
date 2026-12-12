"""Differentialligninger i Mathcad-stil.

    y := odesolve(y''(t) + 2*ζ*ω*y'(t) + ω^2*y(t) = 0, y, t, 0, 10, y(0) = 1, y'(0) = 0)
    y(2.5) =                        (løsningen er en funktion, der kan evalueres og plottes)

    S := odesolve([x'(t) = a*x(t) - b*x(t)*y(t); y'(t) = -c*y(t) + d*x(t)*y(t)], [x; y], t, 0, 50,
                  x(0) = 10, y(0) = 5)          -> S(t) giver vektoren [x(t); y(t)]

    Randværdiproblem: betingelser i begge endepunkter, fx y(0) = 0, y(1) = 2.
    Metode som sidste argument: "rk45" (standard), "dop853", "radau", "bdf", "lsoda", "rk23".

    dsolve(y''(t) + y(t) = 0, y, t, y(0) = 1, y'(0) = 0) →     symbolsk løsning
    u := pdesolve(diff(u(x, t), t) = D*diff(u(x, t), x, 2), u, x, t, 0, 1, 0, 0.5,
                  u(x, 0) = sin(π*x), u(0, t) = 0, u(1, t) = 0)  -> u(x, t)
"""
from __future__ import annotations

import dataclasses

import numpy as np
import sympy as sp

from .parser import Num, Id, Str, Bin, Neg, Fact, Call, Index, Range, Matrix, Abs, walk
from . import units as U


class NumFunc:
    """Numerisk funktion (resultat af odesolve/pdesolve/interpolation) som kan kaldes som y(t)."""

    def __init__(self, name, fn, nargs=1, desc=''):
        self.name, self.fn, self.nargs, self.desc = name, fn, nargs, desc

    def __call__(self, *args):
        return self.fn(*args)


def _err(msg):
    from .engine import EvalError
    return EvalError(msg)


def _mag(x):
    return x.subs({b: 1 for b in U.BASE_SYMS}) if hasattr(x, 'subs') else x


def _float(engine, node, env, local):
    v = sp.N(_mag(engine.ev(node, env, local)))
    try:
        return float(sp.re(v))
    except TypeError:
        raise _err('Grænser og betingelser skal være numeriske')


# ------------------------------------------------------------ AST-omskrivning
def transform(n, fn):
    """Generisk bottom-up omskrivning af AST."""
    r = fn(n)
    if r is not None:
        return r
    if isinstance(n, Bin):
        return Bin(n.op, transform(n.a, fn), transform(n.b, fn))
    if isinstance(n, (Neg, Fact, Abs)):
        return type(n)(transform(n.a, fn))
    if isinstance(n, Call):
        return Call(n.name, [transform(a, fn) for a in n.args])
    if isinstance(n, Index):
        return Index(transform(n.base, fn), [transform(a, fn) for a in n.idx])
    if isinstance(n, Matrix):
        return Matrix([[transform(e, fn) for e in r] for r in n.rows])
    if isinstance(n, Range):
        return Range(transform(n.start, fn), transform(n.end, fn),
                     transform(n.second, fn) if n.second is not None else None)
    return n


def _deriv_of(node, funcs, tvar):
    """(funktion, orden) hvis node er f(t), f'(t), f''(t) eller diff(f(t), t, n); ellers None."""
    if isinstance(node, Call):
        base = node.name.rstrip("'")
        if base in funcs and len(node.args) == 1:
            return base, len(node.name) - len(base), node.args[0]
        if node.name in ('diff', 'pdiff') and len(node.args) in (2, 3) and isinstance(node.args[0], Call):
            inner = node.args[0]
            if inner.name in funcs and isinstance(node.args[1], Id) and node.args[1].name == tvar:
                k = int(node.args[2].text) if len(node.args) == 3 and isinstance(node.args[2], Num) else 1
                return inner.name, k, inner.args[0]
    return None


def _sym_name(f, k):
    return f'_ode_{f}_{k}'


def _eq_parts(node):
    if isinstance(node, Bin) and node.op == '==':
        return node.a, node.b
    return node, Num('0')


def _func_names(node):
    if isinstance(node, Id):
        return [node.name]
    if isinstance(node, Matrix):
        out = []
        for r in node.rows:
            for e in r:
                if not isinstance(e, Id):
                    raise _err('Funktionslisten skal indeholde navne, fx [x; y]')
                out.append(e.name)
        return out
    raise _err('Angiv den ukendte funktion som et navn, fx y')


def _equations(node):
    if isinstance(node, Matrix):
        return [e for r in node.rows for e in r]
    return [node]


# --------------------------------------------------------------- odesolve
def _solve_linear(exprs, top):
    """Isolér de højeste afledte, når ligningerne er lineære i dem (også med Piecewise-led,
    som sp.solve ikke altid klarer). None, hvis systemet ikke er lineært."""
    tops = set(top)
    A = sp.zeros(len(exprs), len(top))
    rhs = sp.zeros(len(exprs), 1)
    for i, e in enumerate(exprs):
        for j, s in enumerate(top):
            c = sp.diff(e, s)
            if c.free_symbols & tops:
                return None
            A[i, j] = c
        rest = e.subs({s: 0 for s in top})
        if rest.free_symbols & tops:
            return None
        rhs[i] = -rest
    if not all(A[i, j].is_number for i in range(A.rows) for j in range(A.cols)):
        return None
    if A.det() == 0:
        return None
    x = A.LUsolve(rhs)
    return [dict(zip(top, x))]


def _build_system(engine, eq_nodes, funcs, tvar, env, local):
    """Returnér (orders, rhs(t, Y) -> dY) for et system af ODE'er."""
    orders = {f: 0 for f in funcs}
    T = sp.Symbol('_ode_t')
    rewritten = []
    for eq in eq_nodes:
        def rep(n):
            d = _deriv_of(n, funcs, tvar)
            if d is not None:
                f, k, arg = d
                if not (isinstance(arg, Id) and arg.name == tvar):
                    raise _err(f"{f} skal kaldes med variablen {tvar} i ligningen")
                orders[f] = max(orders[f], k)
                return Id(_sym_name(f, k))
            return None
        rewritten.append(transform(eq, rep))
    if any(o == 0 for o in orders.values()):
        missing = [f for f, o in orders.items() if o == 0]
        raise _err(f"Ingen afledte af {', '.join(missing)} i ligningerne")
    syms = {_sym_name(f, k): sp.Symbol(_sym_name(f, k)) for f in funcs for k in range(orders[f] + 1)}
    loc = {**local, **syms, tvar: T}
    from .engine import EvalError
    exprs = []
    for eq in rewritten:
        a, b = _eq_parts(eq)
        try:
            e = engine.ev(a, env, loc, 'num') - engine.ev(b, env, loc, 'num')
        except EvalError:
            # if-programmer i ligningen (fx  Flow(t, y) := if ... otherwise ...) → Piecewise
            e = engine.ev_piecewise(a, env, loc, 'num') - engine.ev_piecewise(b, env, loc, 'num')
        e = _mag(e)
        try:
            e = sp.N(e)
        except Exception:
            pass
        exprs.append(e)
    top = [syms[_sym_name(f, orders[f])] for f in funcs]
    if len(exprs) != len(funcs):
        raise _err(f'{len(exprs)} ligning(er) men {len(funcs)} ukendt(e) funktion(er)')
    try:
        sol = _solve_linear(exprs, top)
        if sol is None:
            sol = sp.solve(exprs, top, dict=True)
    except Exception as ex:
        raise _err(f'Kunne ikke isolere de højeste afledte: {ex}')
    if not sol:
        raise _err('Kunne ikke isolere de højeste afledte')
    sol = sol[0]
    state = [syms[_sym_name(f, k)] for f in funcs for k in range(orders[f])]
    allowed = set(state) | {T}
    rhs = []
    for f in funcs:
        for k in range(orders[f]):
            if k < orders[f] - 1:
                rhs.append(syms[_sym_name(f, k + 1)])
            else:
                e = sp.N(sol[syms[_sym_name(f, orders[f])]])
                free = e.free_symbols - allowed
                if free:
                    raise _err(f"{', '.join(sorted(str(s) for s in free))} er ikke defineret")
                rhs.append(e)
    g = sp.lambdify([T] + state, rhs, ['numpy', 'scipy'])
    F = _fast_scalar(g, [T] + state, rhs)
    return orders, state, F


def _fast_scalar(g, args, exprs):
    """Hurtig skalar-evaluering af en lambdify'et højreside: math-modulet er langt hurtigere end numpy
    på enkelttal og evaluerer kun den valgte gren af en Piecewise. Fejler math (fx kvadratrod af et
    negativt tal), bruges numpy-udgaven g."""
    try:
        gm = sp.lambdify(args, exprs, 'math')
    except Exception:
        gm = None

    def F(t, Y):
        if gm is not None:
            try:
                return np.array(gm(t, *Y), dtype=float)
            except (ValueError, ZeroDivisionError, OverflowError, TypeError, NameError):
                pass
        with np.errstate(all='ignore'):
            return np.array(g(t, *Y), dtype=float)
    return F


def _conditions(engine, cond_nodes, funcs, env, local):
    out = []
    for c in cond_nodes:
        if not (isinstance(c, Bin) and c.op == '=='):
            raise _err('Betingelser skrives som y(0) = 1 eller y\'(0) = 0')
        lhs = c.a
        if not isinstance(lhs, Call) or lhs.name.rstrip("'") not in funcs or len(lhs.args) != 1:
            raise _err('Betingelser skrives som y(0) = 1 eller y\'(0) = 0')
        f = lhs.name.rstrip("'")
        k = len(lhs.name) - len(f)
        out.append((f, k, _float(engine, lhs.args[0], env, local), _float(engine, c.b, env, local)))
    return out


METHODS = {'rk45': 'RK45', 'rk23': 'RK23', 'dop853': 'DOP853', 'radau': 'Radau', 'bdf': 'BDF',
           'lsoda': 'LSODA', 'stiff': 'Radau', 'adams': 'LSODA'}


class _TooMany(Exception):
    pass


def _ivp(F, span, y0, method):
    """solve_ivp med værn mod at gå i stå: ikke-glatte højresider (fx sqrt(|Δp|) med fortegnsskift)
    kan give uendeligt små skridt ved høj præcision. Så prøves lavere præcision og en stiv løser."""
    from scipy.integrate import solve_ivp
    from scipy.interpolate import CubicHermiteSpline
    attempts = [(method, 1e-9, 1e-11, 20000), ('LSODA', 1e-6, 1e-9, 300000)]
    last = None
    for meth, rtol, atol, cap in attempts:
        count = [0]

        def G(t, y, cap=cap):
            count[0] += 1
            if count[0] > cap:
                raise _TooMany()
            return F(t, y)
        try:
            r = solve_ivp(G, span, y0, method=meth, dense_output=True, rtol=rtol, atol=atol)
        except _TooMany:
            last = 'for mange skridt (ligningen er stiv eller ikke glat)'
            continue
        if r.success:
            return r.sol
        last = r.message
    # sidste udvej: fast skridtlængde (RK4, som Mathcads rkfixed) med kubisk interpolation
    n = 4000
    ts = np.linspace(span[0], span[1], n + 1)
    h = ts[1] - ts[0]
    Y = np.zeros((n + 1, len(y0)))
    D = np.zeros_like(Y)
    Y[0] = y0
    for i in range(n):
        y = Y[i]
        k1 = np.asarray(F(ts[i], y), dtype=float)
        k2 = np.asarray(F(ts[i] + h / 2, y + h / 2 * k1), dtype=float)
        k3 = np.asarray(F(ts[i] + h / 2, y + h / 2 * k2), dtype=float)
        k4 = np.asarray(F(ts[i] + h, y + h * k3), dtype=float)
        D[i] = k1
        Y[i + 1] = y + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
    D[n] = np.asarray(F(ts[n], Y[n]), dtype=float)
    if not np.all(np.isfinite(Y)):
        raise _err(f'odesolve: {last}')
    if h < 0:
        ts, Y, D = ts[::-1], Y[::-1], D[::-1]
    spl = CubicHermiteSpline(ts, Y, D, axis=0)
    return lambda t: spl(t)


def odesolve(engine, args, env, local):
    from scipy.integrate import solve_ivp, solve_bvp
    method = 'RK45'
    if args and isinstance(args[-1], Str):
        m = args[-1].text.lower()
        if m not in METHODS:
            raise _err(f"Ukendt metode '{m}' – brug {', '.join(METHODS)}")
        method = METHODS[m]
        args = args[:-1]
    if len(args) < 6 or not isinstance(args[2], Id):
        raise _err('odesolve(ligning(er), y, t, t1, t2, betingelser...)')
    funcs = _func_names(args[1])
    tvar = args[2].name
    t1, t2 = _float(engine, args[3], env, local), _float(engine, args[4], env, local)
    if t2 <= t1:
        raise _err('t2 skal være større end t1')
    orders, state, F = _build_system(engine, _equations(args[0]), funcs, tvar, env, local)
    conds = _conditions(engine, args[5:], funcs, env, local)
    nstate = len(state)
    if len(conds) != nstate:
        raise _err(f'Der kræves {nstate} betingelse(r), der er {len(conds)}')
    idx = {}
    pos = 0
    for f in funcs:
        for k in range(orders[f]):
            idx[(f, k)] = pos
            pos += 1
    for f, k, _, _ in conds:
        if (f, k) not in idx:
            raise _err(f"Betingelse på {f}{chr(39) * k} er for høj orden")
    points = {round(p, 12) for _, _, p, _ in conds}
    if len(points) == 1:
        t0 = conds[0][2]
        y0 = np.zeros(nstate)
        for f, k, _, v in conds:
            y0[idx[(f, k)]] = v
        pieces = []
        if t0 < t2:
            pieces.append((t0, t2, _ivp(F, (t0, t2), y0, method)))
        if t0 > t1:
            pieces.append((t1, t0, _ivp(F, (t0, t1), y0, method)))

        def solution(t):
            for a, b, s in pieces:
                if a - 1e-12 <= t <= b + 1e-12:
                    return s(t)
            raise _err(f'{tvar} = {t:g} ligger uden for løsningsintervallet [{t1:g}, {t2:g}]')
    else:
        # randværdiproblem (solve_bvp) – betingelser i endepunkterne
        for _, _, p, _ in conds:
            if not (abs(p - t1) < 1e-12 or abs(p - t2) < 1e-12):
                raise _err('Randbetingelser skal ligge i t1 eller t2')
        mesh = np.linspace(t1, t2, 101)
        guess = np.zeros((nstate, mesh.size))
        for f, k, p, v in conds:
            if k == 0:
                guess[idx[(f, 0)]] += v / 2

        def Fv(t, Y):
            return np.array([F(t[j], Y[:, j]) for j in range(len(t))]).T

        def bc(ya, yb):
            return np.array([(ya if abs(p - t1) < 1e-12 else yb)[idx[(f, k)]] - v for f, k, p, v in conds])
        r = solve_bvp(Fv, bc, mesh, guess, tol=1e-8, max_nodes=100000)
        if not r.success:
            raise _err(f'odesolve (randværdi): {r.message}')

        def solution(t):
            if not (t1 - 1e-12 <= t <= t2 + 1e-12):
                raise _err(f'{tvar} = {t:g} ligger uden for løsningsintervallet [{t1:g}, {t2:g}]')
            return r.sol(t)

    comp = [idx[(f, 0)] for f in funcs]

    def fn(t):
        Y = solution(float(t))
        if len(funcs) == 1:
            return sp.Float(float(Y[comp[0]]))
        return sp.Matrix([sp.Float(float(Y[c])) for c in comp])
    return NumFunc(funcs[0] if len(funcs) == 1 else 'odesolve', fn, 1, 'odesolve')


# ------------------------------------------------- Mathcad-løsere (y, x1, x2, n, D)
def mathcad_solver(engine, name, args, env, local):
    """rkfixed-signatur: Bulstoer, Stiffb, Stiffr, Radau, AdamsBDF, BDF."""
    from scipy.integrate import solve_ivp
    if len(args) == 6:      # Stiffb/Stiffr med Jacobi-funktion J – den beregnes automatisk
        args = args[:5]
    if len(args) != 5 or not isinstance(args[4], Id):
        raise _err(f'{name}(y, x1, x2, npoints, D)')
    from .engine import UserFunc
    f = local.get(args[4].name, env.get(args[4].name))
    if not isinstance(f, UserFunc) or len(f.params) != 2:
        raise _err(f"'{args[4].name}' skal være en funktion D(x, y)")
    y0 = engine.ev(args[0], env, local)
    scalar = not isinstance(y0, sp.MatrixBase)
    y0v = np.array([float(sp.re(sp.N(_mag(v)))) for v in ([y0] if scalar else list(y0))])
    x1, x2 = (_float(engine, a, env, local) for a in args[1:3])
    from .engine import _to_int
    npts = _to_int(engine.ev(args[3], env, local), 'npoints')
    n = len(y0v)
    fenv = dict(f.env)
    fenv[f.name] = f

    def F(x, y):
        yv = sp.Float(y[0]) if scalar else sp.Matrix([sp.Float(v) for v in y])
        r = engine.ev(f.body, fenv, {f.params[0]: sp.Float(x), f.params[1]: yv}, 'num')
        rl = [r] if not isinstance(r, sp.MatrixBase) else list(r)
        return np.array([float(sp.re(sp.N(_mag(e)))) for e in rl])
    method = {'Bulstoer': 'DOP853', 'Stiffb': 'Radau', 'Stiffr': 'Radau', 'Radau': 'Radau',
              'AdamsBDF': 'LSODA', 'BDF': 'BDF'}[name]
    xs = np.linspace(x1, x2, npts + 1)
    sol = solve_ivp(F, (x1, x2), y0v, method=method, t_eval=xs, rtol=1e-9, atol=1e-12)
    if not sol.success:
        raise _err(f'{name}: {sol.message}')
    from .engine import _from_np
    return _from_np(np.column_stack([xs, sol.y.T]))


# ----------------------------------------------------------------- dsolve
def dsolve(engine, args, env, local):
    if len(args) < 3 or not isinstance(args[2], Id):
        raise _err('dsolve(ligning, y, t, betingelser...)')
    funcs = _func_names(args[1])
    tvar = args[2].name
    T = sp.Symbol(tvar)
    F = {f: sp.Function(f) for f in funcs}

    def rep(n):
        d = _deriv_of(n, funcs, tvar)
        if d is not None:
            f, k, _ = d
            return Id(_sym_name(f, k))
        return None
    maxk = max((len(n.name) - len(n.name.rstrip("'")) for n in walk(args[0]) if isinstance(n, Call)), default=0)
    syms = {_sym_name(f, k): (F[f](T) if k == 0 else sp.Derivative(F[f](T), (T, k)))
            for f in funcs for k in range(0, maxk + 4)}
    loc = {**local, **syms, tvar: T}
    eqs = []
    for eq in _equations(args[0]):
        a, b = _eq_parts(transform(eq, rep))
        eqs.append(sp.Eq(engine.ev(a, env, loc, 'sym'), engine.ev(b, env, loc, 'sym')))
    ics = {}
    for c in args[3:]:
        if not (isinstance(c, Bin) and c.op == '==' and isinstance(c.a, Call)):
            raise _err("Betingelser skrives som y(0) = 1 eller y'(0) = 0")
        f = c.a.name.rstrip("'")
        k = len(c.a.name) - len(f)
        p = engine.ev(c.a.args[0], env, local, 'sym')
        v = engine.ev(c.b, env, local, 'sym')
        key = F[f](p) if k == 0 else sp.Derivative(F[f](T), (T, k)).subs(T, p)
        ics[key] = v
    try:
        sol = sp.dsolve(eqs[0] if len(eqs) == 1 else eqs,
                        F[funcs[0]](T) if len(funcs) == 1 else [F[f](T) for f in funcs], ics=ics or None)
    except Exception as ex:
        raise _err(f'dsolve: {ex}')
    if isinstance(sol, list):
        if len(funcs) == 1:
            return sp.Matrix([s.rhs for s in sol])
        return sp.Matrix([s.rhs for s in sol])
    return sol.rhs


# ---------------------------------------------------------------- pdesolve
def pdesolve(engine, args, env, local):
    """Linjemetoden (method of lines) for 1D-PDE'er i rum og tid, 1. eller 2. orden i tid."""
    from scipy.integrate import solve_ivp
    from scipy.interpolate import RegularGridInterpolator
    nx, nt = 61, 101
    while args and isinstance(args[-1], Num) is False and isinstance(args[-1], Str):
        args = args[:-1]
    if len(args) < 9 or not (isinstance(args[1], Id) and isinstance(args[2], Id) and isinstance(args[3], Id)):
        raise _err('pdesolve(ligning, u, x, t, x1, x2, t1, t2, betingelser...)')
    uname, xv, tv = args[1].name, args[2].name, args[3].name
    x1, x2, t1, t2 = (_float(engine, a, env, local) for a in args[4:8])
    conds = list(args[8:])
    if conds and not isinstance(conds[-1], Bin):
        nx = int(_float(engine, conds.pop(), env, local))
    X = np.linspace(x1, x2, nx)
    h = X[1] - X[0]
    syms = {k: sp.Symbol('_pde_' + k) for k in ('u', 'ux', 'uxx', 'ut', 'utt', 'x', 't')}

    def kind_of(n):
        """Genkend u(x,t), diff(u(x,t), x[, n]) og diff(u(x,t), t[, n])."""
        if isinstance(n, Call) and n.name == uname and len(n.args) == 2:
            return 'u'
        if isinstance(n, Call) and n.name in ('diff', 'pdiff') and len(n.args) in (2, 3) \
                and isinstance(n.args[0], Call) and n.args[0].name == uname and isinstance(n.args[1], Id):
            k = int(n.args[2].text) if len(n.args) == 3 and isinstance(n.args[2], Num) else 1
            v = n.args[1].name
            if v == xv and k in (1, 2):
                return 'ux' if k == 1 else 'uxx'
            if v == tv and k in (1, 2):
                return 'ut' if k == 1 else 'utt'
        return None

    def rep(n):
        k = kind_of(n)
        return Id('_pde_' + k) if k else None
    eq = transform(args[0], rep)
    a, b = _eq_parts(eq)
    loc = {**local, xv: syms['x'], tv: syms['t'], **{'_pde_' + k: s for k, s in syms.items()}}
    expr = sp.N(_mag(engine.ev(a, env, loc) - engine.ev(b, env, loc)))
    order_t = 2 if expr.has(syms['utt']) else 1
    top = syms['utt'] if order_t == 2 else syms['ut']
    sol = sp.solve(expr, top)
    if not sol:
        raise _err('Kunne ikke isolere den tidsafledte')
    allowed = {syms[k] for k in ('u', 'ux', 'uxx', 'x', 't')} | ({syms['ut']} if order_t == 2 else set())
    free = sol[0].free_symbols - allowed
    if free:
        raise _err(f"{', '.join(sorted(str(s) for s in free))} er ikke defineret")
    args_l = [syms[k] for k in ('u', 'ux', 'uxx', 'x', 't', 'ut')]
    g = sp.lambdify(args_l, sol[0], ['numpy', 'scipy'])

    # betingelser
    init = {}
    left = right = None
    for c in conds:
        if not (isinstance(c, Bin) and c.op == '=='):
            raise _err('Betingelser: u(x, t1) = f(x), u(x1, t) = a(t), diff(u(x1, t), x) = b(t)')
        lhs = c.a
        k = kind_of(lhs) if isinstance(lhs, Call) and lhs.name != uname else 'u'
        inner = lhs if k == 'u' else lhs.args[0]
        if not (isinstance(inner, Call) and inner.name == uname and len(inner.args) == 2):
            raise _err('Betingelser: u(x, t1) = f(x), u(x1, t) = a(t), diff(u(x1, t), x) = b(t)')
        px, pt = inner.args
        rhs = c.b
        if isinstance(px, Id) and px.name == xv:            # begyndelsesbetingelse u(x, t1) / u_t(x, t1)
            init['ut' if k == 'ut' else 'u'] = rhs
        else:
            xp = _float(engine, px, env, local)
            typ = 'D' if k == 'u' else 'N'
            entry = (typ, rhs)
            if abs(xp - x1) < 1e-12:
                left = entry
            elif abs(xp - x2) < 1e-12:
                right = entry
            else:
                raise _err('Randbetingelser skal ligge i x1 eller x2')
    if 'u' not in init:
        raise _err(f'Mangler begyndelsesbetingelse {uname}({xv}, {t1:g}) = ...')
    if left is None or right is None:
        raise _err('Der kræves en randbetingelse i både x1 og x2')

    def fun_of(node, var):
        s = sp.Symbol('_pde_v')
        e = sp.N(_mag(engine.ev(node, env, {**local, var: s})))
        f = sp.lambdify(s, e, ['numpy', 'scipy'])
        return lambda v: np.broadcast_to(np.asarray(f(v), dtype=float), np.shape(v)).copy()
    u0 = fun_of(init['u'], xv)(X)
    v0 = fun_of(init['ut'], xv)(X) if 'ut' in init else np.zeros_like(X)
    bl, br = (left[0], fun_of(left[1], tv)), (right[0], fun_of(right[1], tv))

    def full(U, t):
        V = U.copy()
        if bl[0] == 'D':
            V[0] = bl[1](t)
        else:
            V[0] = (4 * V[1] - V[2] - 2 * h * bl[1](t)) / 3
        if br[0] == 'D':
            V[-1] = br[1](t)
        else:
            V[-1] = (4 * V[-2] - V[-3] + 2 * h * br[1](t)) / 3
        return V

    def spatial(V):
        ux = np.gradient(V, h)
        uxx = np.zeros_like(V)
        uxx[1:-1] = (V[2:] - 2 * V[1:-1] + V[:-2]) / h ** 2
        uxx[0], uxx[-1] = uxx[1], uxx[-2]
        return ux, uxx

    def rhs(t, Y):
        if order_t == 1:
            V = full(Y, t)
            ux, uxx = spatial(V)
            d = np.asarray(g(V, ux, uxx, X, t, 0.0), dtype=float) * np.ones_like(V)
            d[0] = d[-1] = 0.0
            return d
        V = full(Y[:nx], t)
        W = Y[nx:]
        ux, uxx = spatial(V)
        acc = np.asarray(g(V, ux, uxx, X, t, W), dtype=float) * np.ones_like(V)
        acc[0] = acc[-1] = 0.0
        W = W.copy(); W[0] = W[-1] = 0.0
        return np.concatenate([W, acc])
    y0 = u0 if order_t == 1 else np.concatenate([u0, v0])
    ts = np.linspace(t1, t2, nt)
    r = solve_ivp(rhs, (t1, t2), y0, method='BDF' if order_t == 1 else 'RK45', t_eval=ts,
                  rtol=1e-6, atol=1e-9)
    if not r.success:
        raise _err(f'pdesolve: {r.message}')
    Ugrid = np.array([full(r.y[:nx, j], ts[j]) for j in range(len(ts))]).T    # (nx, nt)
    ip = RegularGridInterpolator((X, ts), Ugrid, bounds_error=False, fill_value=np.nan)

    def fn(x, t):
        v = float(ip([[float(x), float(t)]])[0])
        if np.isnan(v):
            raise _err(f'({x:g}, {t:g}) ligger uden for løsningsområdet')
        return sp.Float(v)
    return NumFunc(uname, fn, 2, 'pdesolve')


# ------------------------------------------------------------ Poisson (Mathcad)
def multigrid(M, ncycle=None):
    """Mathcad multigrid(M, ncycle): løser ∇²u = M på enhedskvadratet, u = 0 på randen."""
    from scipy.sparse import diags, kron, identity
    from scipy.sparse.linalg import spsolve
    A = np.array(M.evalf().tolist(), dtype=float)
    n = A.shape[0]
    if A.shape[0] != A.shape[1] or n < 3:
        raise _err('multigrid kræver en kvadratisk matrix (mindst 3x3)')
    h = 1.0 / (n - 1)
    m = n - 2
    T = diags([1.0, -2.0, 1.0], [-1, 0, 1], shape=(m, m))
    L = (kron(identity(m), T) + kron(T, identity(m))) / h ** 2
    u = spsolve(L.tocsc(), A[1:-1, 1:-1].reshape(-1))
    out = np.zeros((n, n))
    out[1:-1, 1:-1] = u.reshape(m, m)
    from .engine import _from_np
    return _from_np(out)


def relax(a, b, c, d, e, f, u, rjac=None):
    """Mathcad relax: a·u[i+1,j] + b·u[i-1,j] + c·u[i,j+1] + d·u[i,j-1] + e·u[i,j] = f[i,j];
    randværdierne tages fra u. Løses direkte (sparse), rjac ignoreres."""
    from scipy.sparse import lil_matrix
    from scipy.sparse.linalg import spsolve
    P = [np.array(m.evalf().tolist(), dtype=float) for m in (a, b, c, d, e, f, u)]
    A_, B_, C_, D_, E_, F_, U0 = P
    n1, n2 = U0.shape
    ids = -np.ones((n1, n2), dtype=int)
    k = 0
    for i in range(1, n1 - 1):
        for j in range(1, n2 - 1):
            ids[i, j] = k
            k += 1
    S = lil_matrix((k, k))
    rhs = np.zeros(k)
    for i in range(1, n1 - 1):
        for j in range(1, n2 - 1):
            r = ids[i, j]
            rhs[r] = F_[i, j]
            S[r, r] = E_[i, j]
            for (ii, jj), coef in (((i + 1, j), A_[i, j]), ((i - 1, j), B_[i, j]),
                                   ((i, j + 1), C_[i, j]), ((i, j - 1), D_[i, j])):
                if ids[ii, jj] >= 0:
                    S[r, ids[ii, jj]] = coef
                else:
                    rhs[r] -= coef * U0[ii, jj]
    sol = spsolve(S.tocsc(), rhs)
    out = U0.copy()
    for i in range(1, n1 - 1):
        for j in range(1, n2 - 1):
            out[i, j] = sol[ids[i, j]]
    from .engine import _from_np
    return _from_np(out)
