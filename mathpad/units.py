"""Enhedssystem: alle enheder udtrykkes som skala * monomium af SI-grundenheder."""
import sympy as sp

BASE = ['kg', 'm', 's', 'A', 'K', 'mol', 'cd']
BS = {b: sp.Symbol(f'U_{b}', positive=True) for b in BASE}
BASE_SYMS = set(BS.values())
SYM_TO_NAME = {v: k for k, v in BS.items()}

m, kg, s, A, K, mol, cd = (BS[x] for x in ['m', 'kg', 's', 'A', 'K', 'mol', 'cd'])
N = kg * m / s**2
J = N * m
W = J / s
Pa = N / m**2
C = A * s
V = W / A
Ohm = V / A
F = C / V
H = V * s / A
Wb = V * s
T = Wb / m**2
S = 1 / Ohm
Hz = 1 / s

UNITS = {
    'm': m, 'kg': kg, 's': s, 'A': A, 'K': K, 'mol': mol, 'cd': cd,
    'N': N, 'J': J, 'W': W, 'Pa': Pa, 'C': C, 'V': V, 'Ω': Ohm, 'ohm': Ohm,
    'F': F, 'H': H, 'Wb': Wb, 'T': T, 'S': S, 'Hz': Hz,
    'gm': sp.Rational(1, 1000) * kg, 'mg': sp.Rational(1, 10**6) * kg, 'tonne': 1000 * kg,
    'min': 60 * s, 'hr': 3600 * s, 'day': 86400 * s,
    'L': sp.Rational(1, 1000) * m**3, 'mL': sp.Rational(1, 10**6) * m**3,
    'bar': 10**5 * Pa, 'atm': 101325 * Pa, 'psi': sp.Float('6894.757293168') * Pa,
    'in': sp.Float('0.0254') * m, 'ft': sp.Float('0.3048') * m,
    'lb': sp.Float('0.45359237') * kg, 'lbf': sp.Float('4.4482216152605') * N,
    'kWh': 3600000 * J, 'Wh': 3600 * J, 'eV': sp.Float('1.602176634e-19') * J,
    'rad': sp.Integer(1), 'deg': sp.pi / 180, '°': sp.pi / 180,
    'g': sp.Float('9.80665') * m / s**2,     # Mathcad: g = tyngdeacceleration
}

PREFIX = {'p': sp.Rational(1, 10**12), 'n': sp.Rational(1, 10**9), 'u': sp.Rational(1, 10**6),
          'μ': sp.Rational(1, 10**6), 'm': sp.Rational(1, 1000), 'c': sp.Rational(1, 100),
          'd': sp.Rational(1, 10), 'k': 1000, 'M': 10**6, 'G': 10**9}
PREFIXABLE = {
    'm': 'pnuμmcdk', 's': 'pnuμm', 'A': 'pnuμmk', 'V': 'nuμmkM', 'W': 'uμmkMG', 'Ω': 'mkMG',
    'ohm': 'mkMG', 'F': 'pnuμm', 'H': 'nuμm', 'Hz': 'kMG', 'N': 'mkM', 'J': 'kMG',
    'Pa': 'kMG', 'C': 'nuμm', 'S': 'uμm', 'T': 'uμm', 'mol': 'm',
}
for base, prefs in PREFIXABLE.items():
    for p in prefs:
        name = p + base
        if name not in UNITS:
            UNITS[name] = PREFIX[p] * UNITS[base]

CONSTANTS = {'π': sp.pi, 'pi': sp.pi, 'e': sp.E, '∞': sp.oo}

# Afledte enheder der vises automatisk når dimensionen matcher præcist
DERIVED_DISPLAY = [('N', N), ('J', J), ('W', W), ('Pa', Pa), ('V', V), ('Ω', Ohm),
                   ('F', F), ('H', H), ('C', C), ('S', S), ('T', T), ('Wb', Wb)]


def dims_of(expr):
    """Returnér dict grundenhed->eksponent for et monomium."""
    d = {}
    for b, e in sp.Mul(expr).as_powers_dict().items():
        if b in BASE_SYMS:
            d[SYM_TO_NAME[b]] = d.get(SYM_TO_NAME[b], 0) + e
    return {k: v for k, v in d.items() if v != 0}


DERIVED_DIMS = [(n, dims_of(u)) for n, u in DERIVED_DISPLAY]


def split_unit(expr):
    """expr (skalar, evalueret) -> (tal, enhedsmonomium). Rejser ValueError ved inkompatible enheder."""
    expr = sp.expand(expr)
    num_total = 0
    unit_ref = None
    for term in sp.Add.make_args(expr):
        sub = {b: 1 for b in BASE_SYMS}
        num = term.subs(sub)
        if num == 0:
            continue
        rest = sp.simplify(term / num)
        if rest.free_symbols - BASE_SYMS:
            raise ValueError("ikke-numerisk")
        d = dims_of(rest)
        unit = sp.Mul(*[BS[k] ** e for k, e in d.items()])
        coef = sp.simplify(rest / unit)
        if coef != 1:
            num = num * coef
        if unit_ref is None:
            unit_ref = unit
        elif dims_of(unit) != dims_of(unit_ref):
            raise ValueError("Enhederne stemmer ikke overens")
        num_total += num
    return sp.N(num_total), (unit_ref if unit_ref is not None else sp.Integer(1))


def unit_latex(unit):
    """Latex for et enhedsmonomium, med afledte enheder hvis muligt."""
    d = dims_of(unit)
    if not d:
        return ''
    for name, dd in DERIVED_DIMS:
        if dd == d:
            return r'\mathrm{%s}' % name
    num = [(k, v) for k, v in d.items() if v > 0]
    den = [(k, -v) for k, v in d.items() if v < 0]

    def part(lst):
        out = []
        for k, v in lst:
            out.append(r'\mathrm{%s}' % k + ('' if v == 1 else '^{%s}' % sp.latex(v)))
        return r'\cdot '.join(out)
    if not num:
        return r'\frac{1}{%s}' % part(den)
    if not den:
        return part(num)
    return r'\frac{%s}{%s}' % (part(num), part(den))


def unit_text(unit):
    d = dims_of(unit)
    if not d:
        return ''
    for name, dd in DERIVED_DIMS:
        if dd == d:
            return name
    return '*'.join(k + ('' if v == 1 else f'^{v}') for k, v in d.items())
