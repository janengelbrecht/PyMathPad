"""Grundlæggende beregninger: enheder, funktioner, områder, matricer, calculus og symbolsk.

    python tests/t_engine.py
"""
import sys
from _check import check, Sym, Err

CASES = [
    # enheder
    ('a := 5 m', None),
    ('b := 2 s', None),
    ('v := a/b', None),
    ('v =', '2.5 m/s'),
    ('v = km/hr', '9 km/hr'),
    ('F := 10 kg * g', None),
    ('F = kN', '98.0665 N'),
    ('a + b =', Err('')),                         # meter + sekund giver fejl
    ('P := 230 V * 2 A', None),
    ('P =', '460 W'),
    ('R := 4.7 kΩ', None),
    ('C1 := 100 nF', None),
    ('C1 = nF', '0.1 uF'),
    ('1/(2*π*R*C1) =', '338.6275384933 Hz'),
    ('30 deg = rad', 'π/6'),
    ('sin(30 deg) =', '0.5'),
    # brugerfunktioner og rekursion
    ('f(x) := x^2 + 1', None),
    ('f(3) =', '10'),
    ('fak(n) := if(n < 2, 1, n*fak(n - 1))', None),
    ('fak(6) =', '720'),
    # områder og indeks
    ('i := 0 .. 4', None),
    ('i^2 =', '[0; 1; 4; 9; 16]'),
    ('w[i] := 2*i', None),
    ('w =', '[0; 2; 4; 6; 8]'),
    ('w[3] =', '6'),
    ('t := 0, 0.25 .. 1', None),
    ('t =', '[0; 0.25; 0.5; 0.75; 1]'),
    # matricer
    ('M := [1, 2; 3, 4]', None),
    ('M^-1 =', '[-2, 1; 1.5, -0.5]'),
    ('|M| =', '-2'),
    ('M^T =', '[1, 3; 2, 4]'),
    ('M*[1; 1] =', '[3; 7]'),
    ('M^2 =', '[7, 10; 15, 22]'),
    ('lsolve(M, [5; 6]) =', '[-4; 4.5]'),
    ('|[3; 4]| =', '5'),
    # calculus
    ('int(x^2, x, 0, 1) =', '1/3'),
    ('int(exp(-x), x, 0, ∞) =', '1'),
    ('int(5 N, s, 0 m, 2 m) =', '10 J'),
    ('diff(x^3, x) →', Sym('3*x**2')),
    ('diff(sin(x), x) →', Sym('cos(x)')),
    ('sum(k, k, 1, 100) =', '5050'),
    ('product(k, k, 1, 5) =', '120'),
    ('sum(1/k^2, k, 1, ∞) →', Sym('pi**2/6')),
    # ligninger
    ('root(x^2 - 2, x, 0, 2) =', 'sqrt(2)'),
    ('solve(x^2 - 5*x + 6, x) =', '[2; 3]'),
    ('sort(polyroots([-6; 11; -6; 1])) =', '[1; 2; 3]'),
    # symbolsk og komplekst
    ('(x + 1)^2 - x^2 →', Sym('2*x + 1')),
    ('sqrt(-4) =', '2i'),
    ('z := 3 + 4i', None),
    ('|z| =', '5'),
    ('conj(z) =', '3 - 4i'),
    ('Z := 4.7 kΩ + 1j*100 Ω', None),
    ('|Z| = kΩ', 'sqrt(4700^2 + 100^2) Ω'),       # |kompleks størrelse| bevarer enheden
    ('udefineret =', Err('ikke defineret')),
]

if __name__ == '__main__':
    sys.exit(check(CASES, 't_engine'))
