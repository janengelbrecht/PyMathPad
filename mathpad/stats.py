"""Statistik og sandsynlighedsregning (Mathcad-navne hvor de findes).

Fordelinger: d<navn> = tæthed/sandsynlighed, p<navn> = fordelingsfunktion,
q<navn> = fraktil (invers), r<navn>(m, ...) = m tilfældige tal.
"""
from __future__ import annotations

import math

import numpy as np
import sympy as sp

from .mcfuncs import FuncError, _num, _arr, _col, _out

_rng = np.random.default_rng()


def _vec(v, what='Data'):
    if isinstance(v, sp.MatrixBase):
        a = _arr(v, what)
        if np.any(np.abs(a.imag) > 1e-14 * (1 + np.abs(a.real))):
            raise FuncError(f'{what} skal være reelle')
        return a.real.reshape(-1)
    return np.array([_num(v, what)])


def _f(x):
    x = float(x)
    if math.isinf(x):
        return sp.oo if x > 0 else -sp.oo
    return sp.Float(x)


def _int(v, what='Antal'):
    x = _num(v, what)
    if abs(x - round(x)) > 1e-9:
        raise FuncError(f'{what} skal være et heltal')
    return int(round(x))


def seed(n):
    global _rng
    _rng = np.random.default_rng(_int(n, 'Seed'))
    return sp.Integer(_int(n))


# ------------------------------------------------------------- fordelinger
def _dist(name):
    from scipy import stats as S
    return {
        'norm': (lambda mu=0, s=1: S.norm(_num(mu), _num(s)), 2),
        'lnorm': (lambda mu=0, s=1: S.lognorm(_num(s), scale=math.exp(_num(mu))), 2),
        'unif': (lambda a=0, b=1: S.uniform(_num(a), _num(b) - _num(a)), 2),
        'exp': (lambda r=1: S.expon(scale=1 / _num(r)), 1),
        't': (lambda d=1: S.t(_num(d)), 1),
        'chisq': (lambda d=1: S.chi2(_num(d)), 1),
        'F': (lambda d1=1, d2=1: S.f(_num(d1), _num(d2)), 2),
        'gamma': (lambda s=1, sc=1: S.gamma(_num(s), scale=_num(sc)), 2),
        'beta': (lambda a=1, b=1: S.beta(_num(a), _num(b)), 2),
        'weibull': (lambda s=1, sc=1: S.weibull_min(_num(s), scale=_num(sc)), 2),
        'logis': (lambda l=0, s=1: S.logistic(_num(l), _num(s)), 2),
        'cauchy': (lambda l=0, s=1: S.cauchy(_num(l), _num(s)), 2),
        'binom': (lambda n=1, p=0.5: S.binom(_int(n, 'n'), _num(p)), 2),
        'pois': (lambda lam=1: S.poisson(_num(lam)), 1),
        'geom': (lambda p=0.5: S.geom(_num(p), loc=-1), 1),          # Mathcad: antal fiaskoer før 1. succes
        'nbinom': (lambda n=1, p=0.5: S.nbinom(_num(n), _num(p)), 2),
        'hypergeom': (lambda a=1, b=1, n=1: S.hypergeom(_int(a) + _int(b), _int(a), _int(n)), 3),
    }[name]


VEC = {}          # vektoriserede numpy-udgaver (navn -> funktion), bruges af plots.py
DISCRETE = {'binom', 'pois', 'geom', 'nbinom', 'hypergeom'}
DIST_NAMES = ['norm', 'lnorm', 'unif', 'exp', 't', 'chisq', 'F', 'gamma', 'beta', 'weibull',
              'logis', 'cauchy', 'binom', 'pois', 'geom', 'nbinom', 'hypergeom']


def _make(name):
    make, _ = _dist(name)
    disc = name in DISCRETE

    def d(x, *p):
        D = make(*p)
        return _f(D.pmf(_num(x)) if disc else D.pdf(_num(x)))

    def pf(x, *p):
        return _f(make(*p).cdf(_num(x)))

    def q(pr, *p):
        v = _num(pr, 'Sandsynligheden')
        if not 0 <= v <= 1:
            raise FuncError('Sandsynligheden skal ligge mellem 0 og 1')
        return _f(make(*p).ppf(v))

    def r(m, *p):
        a = make(*p).rvs(size=_int(m), random_state=_rng)
        return _col(np.asarray(a, dtype=float))

    # numpy-udgaver til grafer: x er et helt array, parametrene skalarer
    VEC['d' + name] = lambda x, *p: (make(*p).pmf if disc else make(*p).pdf)(np.real(np.asarray(x)))
    VEC['p' + name] = lambda x, *p: make(*p).cdf(np.real(np.asarray(x)))
    VEC['q' + name] = lambda x, *p: make(*p).ppf(np.real(np.asarray(x)))
    return {'d' + name: d, 'p' + name: pf, 'q' + name: q, 'r' + name: r}


# --------------------------------------------------------- beskrivende stat.
def _data(*a):
    parts = [_vec(x) for x in a]
    return np.concatenate(parts) if parts else np.array([])


def mean(*a): return _f(np.mean(_data(*a)))
def median(*a): return _f(np.median(_data(*a)))
def gmean(*a):
    d = _data(*a)
    if np.any(d <= 0):
        raise FuncError('gmean kræver positive data')
    return _f(np.exp(np.mean(np.log(d))))
def hmean(*a):
    d = _data(*a)
    if np.any(d <= 0):
        raise FuncError('hmean kræver positive data')
    return _f(len(d) / np.sum(1 / d))
def var(*a): return _f(np.var(_data(*a)))                  # populationsvarians (Mathcad var)
def Var(*a): return _f(np.var(_data(*a), ddof=1))          # stikprøvevarians (Mathcad Var)
def stdev(*a): return _f(np.std(_data(*a)))
def Stdev(*a): return _f(np.std(_data(*a), ddof=1))
def skew(*a):
    from scipy import stats as S
    return _f(S.skew(_data(*a), bias=False))
def kurt(*a):
    from scipy import stats as S
    return _f(S.kurtosis(_data(*a), bias=False))           # overskydende kurtosis (Mathcad kurt)
def mode(*a):
    d = _data(*a)
    vals, cnt = np.unique(d, return_counts=True)
    if cnt.max() == 1 and len(d) > 1:
        raise FuncError('Ingen værdi forekommer mere end én gang')
    return _f(vals[np.argmax(cnt)])
def corr(a, b):
    x, y = _vec(a), _vec(b)
    return _f(np.corrcoef(x, y)[0, 1])
def cvar(a, b):
    x, y = _vec(a), _vec(b)
    return _f(np.mean((x - x.mean()) * (y - y.mean())))
def percentile(v, p):
    q = _num(p)
    if q > 1:
        q /= 100
    return _f(np.quantile(_vec(v), q))
def cumsum(v): return _col(np.cumsum(_vec(v)))
def vsum(v): return _f(np.sum(_vec(v))) if isinstance(v, sp.MatrixBase) else v
def rng_(v): d = _vec(v); return _f(d.max() - d.min())


def hist(intvls, data):
    """Mathcad hist: antal data i hvert interval. intvls = antal klasser eller vektor af klassegrænser."""
    d = _vec(data)
    if isinstance(intvls, sp.MatrixBase):
        edges = _vec(intvls)
    else:
        edges = np.linspace(d.min(), d.max(), _int(intvls) + 1)
    c, _ = np.histogram(d, bins=edges)
    return _col(c.astype(float))


def histogram(intvls, data):
    """Mathcad histogram: matrix [klassemidtpunkter, antal]."""
    d = _vec(data)
    edges = _vec(intvls) if isinstance(intvls, sp.MatrixBase) else np.linspace(d.min(), d.max(), _int(intvls) + 1)
    c, e = np.histogram(d, bins=edges)
    return _out(np.column_stack([(e[:-1] + e[1:]) / 2, c.astype(float)]))


# ------------------------------------------------------------- kombinatorik
def combin(n, k):
    return sp.binomial(n, k)


def permut(n, k):
    return sp.factorial(n) / sp.factorial(n - k)


# ------------------------------------------------------------- regression
def slope(vx, vy):
    return _f(np.polyfit(_vec(vx), _vec(vy), 1)[0])


def intercept(vx, vy):
    return _f(np.polyfit(_vec(vx), _vec(vy), 1)[1])


def line(vx, vy):
    b, a = np.polyfit(_vec(vx), _vec(vy), 1)
    return _col([a, b])


def stderr(vx, vy):
    x, y = _vec(vx), _vec(vy)
    b, a = np.polyfit(x, y, 1)
    r = y - (a + b * x)
    return _f(np.sqrt(np.sum(r ** 2) / (len(x) - 2)))


def regress(vx, vy, k):
    """Polynomiel regression af grad k: koefficienter, laveste grad først."""
    c = np.polyfit(_vec(vx), _vec(vy), _int(k, 'Graden'))
    return _col(c[::-1])


def polyfit(vx, vy, k):
    return regress(vx, vy, k)


def polyval(c, x):
    cf = _vec(c)[::-1]
    return _f(np.polyval(cf, _num(x)))


def rsquared(vx, vy, c=None):
    """Forklaringsgrad R² for lineær (eller polynomiel med koefficienter c) regression."""
    x, y = _vec(vx), _vec(vy)
    cf = _vec(c)[::-1] if c is not None else np.polyfit(x, y, 1)
    yh = np.polyval(cf, x)
    return _f(1 - np.sum((y - yh) ** 2) / np.sum((y - y.mean()) ** 2))


def _curve(model, p0):
    def fit(vx, vy, vg=None):
        from scipy.optimize import curve_fit
        x, y = _vec(vx), _vec(vy)
        g = _vec(vg) if vg is not None else p0(x, y)
        try:
            p, _ = curve_fit(model, x, y, p0=g, maxfev=20000)
        except Exception as ex:
            raise FuncError(f'Tilpasningen konvergerede ikke: {ex}')
        return _col(p)
    return fit


expfit = _curve(lambda x, a, b, c: a * np.exp(b * x) + c,
                lambda x, y: [y[-1] - y[0] if y[-1] != y[0] else 1, 0.1, 0])
logfit = _curve(lambda x, a, b, c: a * np.log(x + b) + c, lambda x, y: [1, 1, 0])
lnfit = _curve(lambda x, a, b: a * np.log(x) + b, lambda x, y: [1, 0])
pwrfit = _curve(lambda x, a, b, c: a * np.power(x, b) + c, lambda x, y: [1, 1, 0])
sinfit = _curve(lambda x, a, b, c: a * np.sin(x + b) + c, lambda x, y: [np.ptp(y) / 2, 0, np.mean(y)])
lgsfit = _curve(lambda x, a, b, c: a / (1 + b * np.exp(-c * x)), lambda x, y: [np.max(y), 1, 1])


# ------------------------------------------------------------- interpolation
def _spline2(vx, vy, bc):
    from scipy.interpolate import CubicSpline
    x, y = _vec(vx), _vec(vy)
    return _col(CubicSpline(x, y, bc_type=bc)(x, 2))


def lspline(vx, vy): return _spline2(vx, vy, 'natural')
def pspline(vx, vy):
    x, y = _vec(vx), _vec(vy)
    from scipy.interpolate import CubicSpline
    s = CubicSpline(x, y, bc_type='not-a-knot')(x, 2)
    s[0], s[-1] = s[1], s[-2]
    return _col(s)
def cspline(vx, vy): return _spline2(vx, vy, 'not-a-knot')


def interp(vs, vx, vy, x):
    """Mathcad interp: kubisk spline ud fra andenafledte vs (fra l/p/cspline),
    eller polynomium hvis vs er regressionskoefficienter (fra regress)."""
    s, X, Y, t = _vec(vs), _vec(vx), _vec(vy), _num(x)
    if len(s) != len(X):
        return _f(np.polyval(s[::-1], t))
    k = int(np.clip(np.searchsorted(X, t) - 1, 0, len(X) - 2))
    h = X[k + 1] - X[k]
    A, B = (X[k + 1] - t) / h, (t - X[k]) / h
    return _f(A * Y[k] + B * Y[k + 1] + ((A ** 3 - A) * s[k] + (B ** 3 - B) * s[k + 1]) * h ** 2 / 6)


def linterp(vx, vy, x):
    return _f(np.interp(_num(x), _vec(vx), _vec(vy)))


def _interp_np(vs, vx, vy, t):
    """interp for et helt array t (til grafer); vektorerne kommer som numpy-arrays."""
    s, X, Y = (np.real(np.asarray(a, dtype=complex)).reshape(-1) for a in (vs, vx, vy))
    t = np.real(np.asarray(t, dtype=complex))
    if len(s) != len(X):
        return np.polyval(s[::-1], t)
    k = np.clip(np.searchsorted(X, t) - 1, 0, len(X) - 2)
    h = X[k + 1] - X[k]
    A, B = (X[k + 1] - t) / h, (t - X[k]) / h
    return A * Y[k] + B * Y[k + 1] + ((A ** 3 - A) * s[k] + (B ** 3 - B) * s[k + 1]) * h ** 2 / 6


VEC['interp'] = _interp_np
VEC['linterp'] = lambda vx, vy, t: np.interp(np.real(np.asarray(t, dtype=complex)),
                                             np.real(np.asarray(vx, dtype=complex)).reshape(-1),
                                             np.real(np.asarray(vy, dtype=complex)).reshape(-1))


def predict(v, m, n):
    """Mathcad predict: forudsig n nye værdier ud fra de sidste m (lineær prediktion, AR-model)."""
    d, m, n = _vec(v), _int(m), _int(n)
    if len(d) <= 2 * m:
        raise FuncError('For få data til den valgte model')
    A = np.array([d[i:i + m] for i in range(len(d) - m)])
    b = d[m:]
    coef, *_ = np.linalg.lstsq(A, b, rcond=None)
    out = list(d)
    for _ in range(n):
        out.append(float(np.dot(coef, out[-m:])))
    return _col(out[len(d):])


def ksmooth(vx, vy, b):
    x, y, bw = _vec(vx), _vec(vy), _num(b)
    w = np.exp(-0.5 * ((x[:, None] - x[None, :]) / (0.37 * bw)) ** 2)
    return _col((w @ y) / w.sum(axis=1))


def medsmooth(vy, n):
    from scipy.signal import medfilt
    k = _int(n)
    if k % 2 == 0:
        raise FuncError('Vinduet skal være ulige')
    return _col(medfilt(_vec(vy), k))


# --------------------------------------------------------------- test/konfidens
def tconf(v, alpha=0.05):
    """Konfidensinterval for middelværdien (t-fordeling): [nedre; øvre]."""
    from scipy import stats as S
    d = _vec(v)
    a = _num(alpha)
    m, se = d.mean(), d.std(ddof=1) / np.sqrt(len(d))
    tq = S.t.ppf(1 - a / 2, len(d) - 1)
    return _col([m - tq * se, m + tq * se])


def ttest1(v, mu0):
    from scipy import stats as S
    return _f(S.ttest_1samp(_vec(v), _num(mu0)).pvalue)


def ttest2(v1, v2):
    from scipy import stats as S
    return _f(S.ttest_ind(_vec(v1), _vec(v2), equal_var=False).pvalue)


def chisqtest(obs, exp_):
    from scipy import stats as S
    o, e = _vec(obs), _vec(exp_)
    e = e * o.sum() / e.sum()
    return _f(S.chisquare(o, e).pvalue)


def rnd(x):
    return _f(_rng.random() * _num(x))


def csort(M, j):
    a = _arr(M).real
    return _out(a[np.argsort(a[:, _int(j)], kind='stable')])


def rsort(M, i):
    a = _arr(M).real
    return _out(a[:, np.argsort(a[_int(i), :], kind='stable')])


FUNCS = {
    'gmean': gmean, 'hmean': hmean, 'var': var, 'Var': Var, 'skew': skew, 'kurt': kurt, 'mode': mode, 'corr': corr,
    'cvar': cvar, 'percentile': percentile, 'quantile': percentile, 'cumsum': cumsum, 'sum': vsum,
    'range': rng_, 'hist': hist, 'histogram': histogram, 'combin': combin, 'permut': permut,
    'slope': slope, 'intercept': intercept, 'line': line, 'stderr': stderr, 'regress': regress,
    'polyfit': polyfit, 'polyval': polyval, 'rsquared': rsquared, 'expfit': expfit, 'logfit': logfit,
    'lnfit': lnfit, 'pwrfit': pwrfit, 'sinfit': sinfit, 'lgsfit': lgsfit,
    'lspline': lspline, 'pspline': pspline, 'cspline': cspline, 'interp': interp, 'linterp': linterp,
    'predict': predict, 'ksmooth': ksmooth, 'medsmooth': medsmooth,
    'tconf': tconf, 'ttest1': ttest1, 'ttest2': ttest2, 'chisqtest': chisqtest,
    'rnd': rnd, 'seed': seed, 'csort': csort, 'rsort': rsort,
}
for _n in DIST_NAMES:
    FUNCS.update(_make(_n))
