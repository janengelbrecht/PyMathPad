"""AST -> LaTeX (matplotlib mathtext-kompatibel delmængde) og talformatering."""
import math
import sympy as sp
from .parser import (Num, Id, Str, Bin, Neg, Fact, Call, Index, Range, Matrix, Abs, Assign,
                     prec, PREC, CMP)
from . import units as U

GREEK = {
    'alpha': r'\alpha', 'beta': r'\beta', 'gamma': r'\gamma', 'delta': r'\delta',
    'epsilon': r'\epsilon', 'zeta': r'\zeta', 'eta': r'\eta', 'theta': r'\theta',
    'iota': r'\iota', 'kappa': r'\kappa', 'lambda': r'\lambda', 'mu': r'\mu', 'nu': r'\nu',
    'xi': r'\xi', 'pi': r'\pi', 'rho': r'\rho', 'sigma': r'\sigma', 'tau': r'\tau',
    'phi': r'\phi', 'chi': r'\chi', 'psi': r'\psi', 'omega': r'\omega',
    'Gamma': r'\Gamma', 'Delta': r'\Delta', 'Theta': r'\Theta', 'Lambda': r'\Lambda',
    'Xi': r'\Xi', 'Pi': r'\Pi', 'Sigma': r'\Sigma', 'Phi': r'\Phi', 'Psi': r'\Psi',
    'Omega': r'\Omega',
}
UNICODE_GREEK = {'α': 'alpha', 'β': 'beta', 'γ': 'gamma', 'δ': 'delta', 'ε': 'epsilon',
                 'ζ': 'zeta', 'η': 'eta', 'θ': 'theta', 'ι': 'iota', 'κ': 'kappa',
                 'λ': 'lambda', 'μ': 'mu', 'ν': 'nu', 'ξ': 'xi', 'π': 'pi', 'ρ': 'rho',
                 'σ': 'sigma', 'τ': 'tau', 'φ': 'phi', 'χ': 'chi', 'ψ': 'psi', 'ω': 'omega',
                 'Γ': 'Gamma', 'Δ': 'Delta', 'Θ': 'Theta', 'Λ': 'Lambda', 'Ξ': 'Xi',
                 'Π': 'Pi', 'Σ': 'Sigma', 'Φ': 'Phi', 'Ψ': 'Psi', 'Ω': 'Omega'}

def _esc(s):
    primes = len(s) - len(s.rstrip("'"))
    if primes:                       # y'' -> y^{\prime\prime} (ét samlet hævet tegn)
        return _esc(s.rstrip("'")) + '^{' + r'\prime' * primes + '}'
    out = []
    for ch in s:
        if ch in UNICODE_GREEK:
            out.append(GREEK[UNICODE_GREEK[ch]] + ' ')
        elif ch in '_#%&${}':
            out.append('\\' + ch)
        elif ch == "'":
            out.append(r'^{\prime}')
        elif ch == '°':
            out.append(r'^{\circ}')
        else:
            out.append(ch)
    return ''.join(out).strip()

def name_latex(name, unit=False):
    base, _, sub = name.partition('.')
    if base in GREEK:
        b = GREEK[base]
    else:
        b = _esc(base)
        if unit:
            b = (r'\mu\mathrm{%s}' % b[1:]) if base[:1] == 'u' and len(base) > 1 else r'\mathrm{%s}' % b
        elif len(base) > 1 and not any(c in UNICODE_GREEK for c in base):
            b = r'\mathit{%s}' % b
    if sub:
        return b + r'_{\mathrm{%s}}' % _esc(sub)
    return b

def func_latex(name):
    """Funktionsnavn: kendte funktioner opret, brugerfunktioner kursiv, f.x -> f med subscript."""
    if name in FUNC_NAMES:
        return '\\' + name
    if '.' in name:
        return name_latex(name)
    base = name.rstrip("'")
    if len(base) > 1 and base not in GREEK and not any(c in UNICODE_GREEK for c in base):
        return r'\mathrm{%s}' % _esc(name)
    return name_latex(name)


FUNC_NAMES = {'sin', 'cos', 'tan', 'cot', 'sec', 'csc', 'sinh', 'cosh', 'tanh', 'exp',
              'ln', 'log', 'arg', 'det', 'max', 'min'}

def node_latex(n, defined=frozenset()):
    L = lambda c: node_latex(c, defined)

    def wrap(c, p, strict=False):
        s = L(c)
        cp = prec(c)
        return r'\left(%s\right)' % s if (cp < p or (strict and cp == p)) else s

    if isinstance(n, Num):
        t = n.text
        if 'e' in t.lower():
            mnt, ex = t.lower().split('e')
            t = r'%s\times10^{%s}' % (mnt, int(ex))
        return t + (r'\mathrm{i}' if n.imag else '')
    if isinstance(n, Id):
        is_unit = n.name in U.UNITS and n.name not in defined
        if n.name in ('π', 'pi') and n.name not in defined:
            return r'\pi'
        if n.name == '∞':
            return r'\infty'
        if n.name == '□':
            return '□'
        return name_latex(n.name, is_unit)
    if isinstance(n, Str):
        return '“' + r'\mathrm{%s}' % _esc(n.text).replace(' ', r'\ ') + '”'
    if isinstance(n, Bin):
        p = prec(n)
        if n.op == '/':
            return r'\frac{%s}{%s}' % (L(n.a), L(n.b))
        if n.op == '^':
            if isinstance(n.b, Id) and n.b.name == 'T':
                return r'{%s}^{\mathrm{T}}' % wrap(n.a, p + 1)
            return r'{%s}^{%s}' % (wrap(n.a, p + 1), L(n.b))
        if n.op == '*':
            a, b = wrap(n.a, p), wrap(n.b, p)
            if isinstance(n.b, Id) and n.b.name in U.UNITS and n.b.name not in defined:
                return a + r'\ ' + b
            return a + r'\cdot ' + b
        opmap = {'+': '+', '-': '-', '<': '<', '>': '>', '<=': r'\leq', '>=': r'\geq',
                 '==': r'=', '!=': r'\neq'}
        return '%s %s %s' % (wrap(n.a, p), opmap[n.op], wrap(n.b, p, n.op == '-'))
    if isinstance(n, Neg):
        return '-' + wrap(n.a, PREC['neg'] + 1)
    if isinstance(n, Fact):
        return wrap(n.a, PREC['post']) + '!'
    if isinstance(n, Abs):
        return r'\left|%s\right|' % L(n.a)
    if isinstance(n, Index):
        return r'{%s}_{%s}' % (wrap(n.base, PREC['post']), ','.join(L(a) for a in n.idx))
    if isinstance(n, Range):
        if n.second is not None:
            return r'%s,%s\,..\,%s' % (L(n.start), L(n.second), L(n.end))
        return r'%s\,..\,%s' % (L(n.start), L(n.end))
    if isinstance(n, Matrix):
        return r'\left[%s\right]' % r';\ '.join(','.join(L(e) for e in r) for r in n.rows)
    if isinstance(n, Assign):
        return r'%s \leftarrow %s' % (L(n.lhs), L(n.rhs))
    if isinstance(n, Call):
        a = n.args
        if n.name == 'sqrt' and len(a) == 1:
            return r'\sqrt{%s}' % L(a[0])
        if n.name == 'nthroot' and len(a) == 2:
            return r'\sqrt[%s]{%s}' % (L(a[0]), L(a[1]))
        if n.name == 'abs' and len(a) == 1:
            return r'\left|%s\right|' % L(a[0])
        if n.name == 'int' and len(a) == 4:
            return r'\int_{%s}^{%s}%s\,\mathrm{d}%s' % (L(a[2]), L(a[3]), L(a[0]), L(a[1]))
        if n.name == 'diff' and len(a) in (2, 3):
            if len(a) == 3:
                return r'\frac{\mathrm{d}^{%s}}{\mathrm{d}%s^{%s}}%s' % (L(a[2]), L(a[1]), L(a[2]), wrap(a[0], PREC['post']))
            return r'\frac{\mathrm{d}}{\mathrm{d}%s}%s' % (L(a[1]), wrap(a[0], PREC['post']))
        if n.name == 'cint' and len(a) == 4:
            return r'\oint_{|%s-%s|=%s}%s\,\mathrm{d}%s' % (L(a[1]), L(a[2]), L(a[3]), L(a[0]), L(a[1]))
        if n.name in ('laplace', 'invlaplace', 'ilaplace') and 1 <= len(a) <= 3:
            inv = '^{-1}' if n.name != 'laplace' else ''
            return r'\mathcal{L}%s\left\{%s\right\}' % (inv, L(a[0]))
        if n.name in ('sum', 'product') and len(a) == 4:
            sym = r'\sum' if n.name == 'sum' else r'\prod'
            return r'%s_{%s=%s}^{%s}%s' % (sym, L(a[1]), L(a[2]), L(a[3]), wrap(a[0], PREC['mul'] if 'mul' in PREC else 3))
        special = _call_latex(n, a, L, wrap)
        if special is not None:
            return special
        fname = func_latex(n.name)
        return r'%s\left(%s\right)' % (fname, ','.join(L(x) for x in a))
    raise TypeError(n)

TRANSFORM_TEX = {'fourier': (r'\mathcal{F}', ''), 'invfourier': (r'\mathcal{F}', '^{-1}'),
                 'ifourier': (r'\mathcal{F}', '^{-1}'), 'ztrans': (r'\mathcal{Z}', ''),
                 'invztrans': (r'\mathcal{Z}', '^{-1}'), 'iztrans': (r'\mathcal{Z}', '^{-1}')}


def _call_latex(n, a, L, wrap):
    """Matematisk notation for kendte funktioner (som Mathcad/SMath viser dem)."""
    name, k = n.name, len(a)
    P = PREC['post']
    if name == 'exp' and k == 1:
        return r'\mathrm{e}^{%s}' % L(a[0])
    if name == 'conj' and k == 1:
        return r'\overline{%s}' % L(a[0])
    if name in ('Re', 'Im') and k == 1:
        return r'\mathrm{%s}\left(%s\right)' % (name, L(a[0]))
    if name == 'log' and k == 2:
        return r'\log_{%s}\left(%s\right)' % (L(a[1]), L(a[0]))
    if name == 'log10' and k == 1:
        return r'\log_{10}\left(%s\right)' % L(a[0])
    if name == 'cbrt' and k == 1:
        return r'\sqrt[3]{%s}' % L(a[0])
    if name == 'floor' and k == 1:
        return r'\left\lfloor %s\right\rfloor' % L(a[0])
    if name == 'ceil' and k == 1:
        return r'\left\lceil %s\right\rceil' % L(a[0])
    if name == 'norme' and k == 1:
        return r'\left\Vert %s\right\Vert' % L(a[0])
    if name == 'transpose' and k == 1:
        return r'{%s}^{\mathrm{T}}' % wrap(a[0], P)
    if name == 'inverse' and k == 1:
        return r'{%s}^{-1}' % wrap(a[0], P)
    if name == 'recip' and k == 1:
        return r'\frac{1}{%s}' % L(a[0])
    if name == 'mod' and k == 2:
        return r'%s\ \mathrm{mod}\ %s' % (wrap(a[0], P), wrap(a[1], P))
    if name == 'factorial' and k == 1:
        return wrap(a[0], P) + '!'
    if name == 'combin' and k == 2:
        return r'\binom{%s}{%s}' % (L(a[0]), L(a[1]))
    if name in ('Heaviside', 'Φ') and k == 1:
        return r'\Phi\left(%s\right)' % L(a[0])
    if name == 'Gamma' and k == 1:
        return r'\Gamma\left(%s\right)' % L(a[0])
    if name == 'limit' and k in (3, 4):
        side = ''
        if k == 4 and isinstance(a[3], Str):
            side = {'right': '^{+}', 'left': '^{-}'}.get(a[3].text.lower(), '')
        return r'\lim_{%s\to %s%s}%s' % (L(a[1]), L(a[2]), side, wrap(a[0], PREC['*']))
    if name in TRANSFORM_TEX and 1 <= k <= 3:
        sym, inv = TRANSFORM_TEX[name]
        return r'%s%s\left\{%s\right\}' % (sym, inv, L(a[0]))
    if name == 'pathint' and k == 3:
        return r'\int_{%s}%s\,\mathrm{d}%s' % (L(a[2]), L(a[0]), L(a[1]))
    if name == 'residue' and k == 3:
        return r'\mathrm{Res}_{%s=%s}%s' % (L(a[1]), L(a[2]), wrap(a[0], P))
    if name == 'pdiff' and k in (2, 3):     # partiel afledt
        if k == 3:
            return r'\frac{\partial^{%s}}{\partial %s^{%s}}%s' % (L(a[2]), L(a[1]), L(a[2]), wrap(a[0], P))
        return r'\frac{\partial}{\partial %s}%s' % (L(a[1]), wrap(a[0], P))
    return None


# ------------------------------------------------------------- tal
def fmt_real(x, decimals=3, thr=3):
    x = float(x)
    if x == 0:
        return '0'
    if math.isinf(x):
        return r'\infty' if x > 0 else r'-\infty'
    if math.isnan(x):
        return r'\mathrm{NaN}'
    ax = abs(x)
    if ax >= 10 ** thr or ax < 10 ** (-thr):
        ex = int(math.floor(math.log10(ax)))
        mant = round(x / 10 ** ex, decimals)
        if abs(mant) >= 10:
            mant /= 10
            ex += 1
        ms = f'{mant:.{decimals}f}'.rstrip('0').rstrip('.')
        return r'%s\times10^{%d}' % (ms, ex)
    s = f'{round(x, decimals):.{decimals}f}'.rstrip('0').rstrip('.')
    return '0' if s in ('-0', '') else s

def _big(v, decimals):
    """Formatering af tal uden for double-området (fx store determinanter)."""
    v = sp.N(v, 30)
    if v == 0:
        return '0'
    if v.is_real or sp.im(v) == 0:
        v = sp.re(v)
        sign = '-' if v < 0 else ''
        ex = int(sp.floor(sp.log(abs(v), 10)))
        mant = sp.N(abs(v) / sp.Integer(10) ** ex, decimals + 2)
        ms = f'{float(mant):.{decimals}f}'.rstrip('0').rstrip('.')
        return r'%s%s\times10^{%d}' % (sign, ms, ex)
    return _big(sp.re(v), decimals) + ' + ' + _big(sp.im(v), decimals) + r'\mathrm{i}'


def fmt_number(v, decimals=3, thr=3):
    orig = v
    try:
        v = complex(v)
        if abs(v) == float('inf') and not (isinstance(orig, (complex, float)) or orig == sp.oo):
            raise OverflowError
    except (OverflowError, TypeError):
        return _big(orig, decimals)
    re, im = v.real, v.imag
    tol = 10 ** (-(decimals + 6))
    scale = max(abs(re), abs(im), 1e-300)
    if abs(im) <= tol * scale:
        return fmt_real(re, decimals, thr)
    if abs(re) <= tol * scale:
        return fmt_real(im, decimals, thr) + r'\mathrm{i}'
    sign = '+' if im >= 0 else '-'
    return r'%s %s %s\mathrm{i}' % (fmt_real(re, decimals, thr), sign, fmt_real(abs(im), decimals, thr))

def plain_number(v, digits=15):
    v = complex(v)
    if v.imag == 0:
        return repr(float(f'{v.real:.{digits}g}'))
    return f'{v.real:.{digits}g}{v.imag:+.{digits}g}i'
