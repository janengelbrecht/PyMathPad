"""Fælles hjælper til tests med forventede værdier.

Et testtilfælde er en tuple (formel, forventet[, tolerance]):

    ('F := 10 kg*g', None)           definition – må bare ikke fejle
    ('F = kN', '98.0665 N')          numerisk: forventet værdi som PyMathPad-udtryk (enheden tjekkes også)
    ('M^-1 =', '[-2, 1; 1.5, -0.5]') matricer/vektorer sammenlignes element for element
    ('y(1) =', '-0.258', 1e-3)       relativ tolerance (standard 1e-6)
    ('(a+1)^2 - a^2 →', Sym('2*a + 1'))   symbolsk: matematisk lig med udtrykket (sympy-syntaks)
    ('ttest2(d, d + 0.5) =', Err('skalar'))  skal give en fejl, der indeholder teksten
    ('f.c =', Approx(lambda v: v > 0))       vilkårlig kontrol af den komplekse SI-værdi

Alle formler regnes i ét ark i rækkefølge (som i programmet). check() udskriver en linje pr. fejl og
afslutter med "RESULTAT: OK" (exit 0) eller "RESULTAT: n fejl" (exit 1).
"""
import os
import random
import sys
import warnings

warnings.simplefilter('ignore')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import sympy as sp  # noqa: E402
from mathpad.parser import parse_statement, ParseError  # noqa: E402
from mathpad.engine import Engine  # noqa: E402


class Sym:
    def __init__(self, text):
        self.text = text


class Err:
    def __init__(self, text=''):
        self.text = text


class Approx:
    def __init__(self, pred, desc='betingelse'):
        self.pred, self.desc = pred, desc


def _value(text, env=None):
    """Evaluer et forventet udtryk -> Result. Det regnes i arkets miljø lige efter formlen,
    så det må bruge arkets variable (fx 'v' eller 'exp(-ζ*ω)')."""
    eng = Engine()
    try:
        return eng.execute(parse_statement(text + ' ='), dict(env or {}))
    except Exception as ex:
        from mathpad.engine import Result
        return Result(ok=False, error=str(ex))


def _close(a, b, tol):
    a, b = complex(a), complex(b)
    if a != a or b != b:                  # nan
        return False
    return abs(a - b) <= tol * max(abs(b), 1e-9) or abs(a - b) <= 1e-12


def _same_unit(ua, ub):
    try:
        return sp.simplify(sp.sympify(ua) / sp.sympify(ub)) == 1
    except Exception:
        return False


def _cells(res):
    if res.matrix is not None:
        return [[c for c in row] for row in res.matrix]
    if res.scalar is not None:
        return [[res.scalar]]
    return None


def _sym_equal(got, text):
    loc = {s.name: s for s in got.free_symbols}
    loc.update({'pi': sp.pi, 'E': sp.E, 'I': sp.I, 'oo': sp.oo})
    exp = sp.sympify(text, locals=loc)
    diff = got - exp
    try:
        if sp.simplify(diff) == 0:
            return True
    except Exception:
        pass
    # numerisk kontrol i tilfældige punkter
    syms = sorted(diff.free_symbols, key=str)
    for _ in range(4):
        pt = {s: sp.Float(random.uniform(0.3, 1.7)) for s in syms}
        try:
            if abs(complex(sp.N(diff.subs(pt)))) > 1e-9 * (1 + abs(complex(sp.N(exp.subs(pt))))):
                return False
        except Exception:
            return False
    return True


def check(cases, title):
    items = []
    for k, case in enumerate(cases):
        try:
            items.append((k, parse_statement(case[0]), None))
        except ParseError as ex:
            items.append((k, None, str(ex)))
    res = Engine().run(items)
    fails = 0
    for k, case in enumerate(cases):
        line, exp = case[0], case[1]
        tol = case[2] if len(case) > 2 else 1e-6
        r = res[k]
        msg = None
        if isinstance(exp, Err):
            if r.ok:
                msg = f'forventede fejl, fik {r.blocks}'
            elif exp.text not in r.error:
                msg = f'forventede fejl med "{exp.text}", fik "{r.error}"'
        elif not r.ok:
            msg = f'fejl: {r.error}'
        elif exp is None:
            pass
        elif isinstance(exp, Sym):
            if r.sym is None:
                msg = f'intet symbolsk resultat: {r.blocks}'
            elif not _sym_equal(sp.sympify(r.sym), exp.text):
                msg = f'fik {r.sym}, forventede {exp.text}'
        elif isinstance(exp, Approx):
            if r.scalar is None or not exp.pred(r.scalar[0]):
                msg = f'{exp.desc} ikke opfyldt: {r.scalar}'
        else:
            want = _value(exp, getattr(r, 'env_snapshot', None))
            got_c, want_c = _cells(r), _cells(want)
            if not want.ok or want_c is None:
                msg = f'kunne ikke evaluere forventet værdi "{exp}": {want.error}'
            elif got_c is None:
                msg = f'intet numerisk resultat: {r.blocks}'
            elif len(got_c) != len(want_c) or any(len(a) != len(b) for a, b in zip(got_c, want_c)):
                msg = f'forkert størrelse: fik {len(got_c)}×{len(got_c[0])}, ' \
                      f'forventede {len(want_c)}×{len(want_c[0])}'
            else:
                scale = max(abs(complex(v)) for row in want_c for v, _ in row)
                for ra, rb in zip(got_c, want_c):
                    for (va, ua), (vb, ub) in zip(ra, rb):
                        ok = _close(va, vb, tol) or (len(want_c) * len(want_c[0]) > 1 and
                                                     abs(complex(va) - complex(vb)) <= tol * scale)
                        if not ok:
                            msg = f'fik {got_c if len(got_c) * len(got_c[0]) > 1 else va}, forventede {exp}'
                            break
                        if not _same_unit(ua, ub):
                            msg = f'forkert enhed: fik {ua}, forventede {ub}'
                            break
                    if msg:
                        break
        if msg:
            fails += 1
            print(f'  FEJL  {line[:70]:70s} {msg}')
    print(f'{title}: {len(cases) - fails} af {len(cases)} formler korrekte')
    print('RESULTAT: OK' if not fails else f'RESULTAT: {fails} fejl')
    return 0 if not fails else 1
