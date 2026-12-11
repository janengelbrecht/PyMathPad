"""Differentialligninger og grænseværdier, sammenlignet med eksakte løsninger eller scipy med høj præcision.

    python tests/t_ode.py
"""
import sys
from _check import check, Sym, Approx

CASES = [
    # dæmpet svingning – eksakt løsning
    ('ω := 2', None),
    ('ζ := 0.1', None),
    ("y := odesolve(y''(t) + 2*ζ*ω*y'(t) + ω^2*y(t) = 0, y, t, 0, 10, y(0) = 1, y'(0) = 0)", None),
    ('y(1) =', 'exp(-ζ*ω)*(cos(ω*sqrt(1 - ζ^2)) + ζ/sqrt(1 - ζ^2)*sin(ω*sqrt(1 - ζ^2)))', 1e-4),
    ('y(7.3) =', 'exp(-ζ*ω*7.3)*(cos(ω*sqrt(1 - ζ^2)*7.3) + ζ/sqrt(1 - ζ^2)*sin(ω*sqrt(1 - ζ^2)*7.3))', 1e-3),
    # system (Lotka–Volterra), reference: scipy DOP853 med rtol 1e-12
    ("S := odesolve([x'(t) = 1.1*x(t) - 0.4*x(t)*v(t); v'(t) = -0.4*v(t) + 0.1*x(t)*v(t)], [x; v], t, 0, 20,"
     " x(0) = 10, v(0) = 5)", None),
    ('S(5) =', '[0.682668660739; 1.736166487971]', 1e-3),
    ('S(5)[0] =', '0.682668660739', 1e-3),
    # randværdiproblem: z'' = −z, z(0) = 0, z(π/2) = 1  ⇒  z = sin s
    ("z := odesolve(z''(s) = -z(s), z, s, 0, π/2, z(0) = 0, z(π/2) = 1)", None),
    ('z(π/4) =', 'sin(π/4)', 1e-3),
    # stiv ligning, reference: scipy Radau med rtol 1e-12
    ('w := odesolve(diff(w(t), t) = -1000*(w(t) - cos(t)), w, t, 0, 1, w(0) = 0, "radau")', None),
    ('w(1) =', '0.5411432357097384', 1e-4),
    # integration baglæns fra begyndelsespunktet
    ("q := odesolve(q'(t) = q(t), q, t, -1, 1, q(0) = 1)", None),
    ('q(-1) =', 'exp(-1)', 1e-4),
    ('q(1) =', 'e', 1e-4),
    # symbolsk
    ("dsolve(y''(t) + 4*y(t) = 0, y, t, y(0) = 1, y'(0) = 0) →", Sym('cos(2*t)')),
    ("dsolve(y'(t) = t*y(t), y, t, y(0) = 2) →", Sym('2*exp(t**2/2)')),
    # Mathcad-løsere: y'' = −y  ⇒  [x, sin x, cos x] i 0, π/2, π
    ('D(x, Y) := [Y[1]; -Y[0]]', None),
    ('Bulstoer([0; 1], 0, π, 2, D) =', '[0, 0, 1; π/2, 1, 0; π, 0, -1]', 1e-5),
    ('Radau([0; 1], 0, π, 2, D) =', '[0, 0, 1; π/2, 1, 0; π, 0, -1]', 1e-4),
    ('Stiffb([0; 1], 0, π, 2, D) =', '[0, 0, 1; π/2, 1, 0; π, 0, -1]', 1e-4),
    ('BDF([0; 1], 0, π, 2, D) =', '[0, 0, 1; π/2, 1, 0; π, 0, -1]', 1e-3),
    # varmeledning: u = e^(−0,1·π²·t)·sin(πx)
    ('u := pdesolve(diff(u(x, t), t) = 0.1*diff(u(x, t), x, 2), u, x, t, 0, 1, 0, 0.5, u(x, 0) = sin(π*x),'
     ' u(0, t) = 0, u(1, t) = 0)', None),
    ('u(0.5, 0.5) =', 'exp(-0.1*π^2*0.5)', 5e-3),
    ('u(0.25, 0.3) =', 'exp(-0.1*π^2*0.3)*sin(π/4)', 5e-3),
    # bølgeligning: c = sin(πx)·cos(πt)
    ('c := pdesolve(diff(c(x, t), t, 2) = diff(c(x, t), x, 2), c, x, t, 0, 1, 0, 1, c(x, 0) = sin(π*x),'
     ' diff(c(x, 0), t) = 0, c(0, t) = 0, c(1, t) = 0)', None),
    ('c(0.5, 0.25) =', 'cos(π/4)', 1e-2),
    ('c(0.5, 0.5) =', Approx(lambda v: abs(v) < 0.02, '≈ 0')),
    # Poisson med multigrid: ∇²u = −2 på enhedskvadratet; maksimum ≈ 0,1473
    ('src(i, j) := -2', None),
    ('max(multigrid(matrix(33, 33, src), 2)) =', '0.14734', 1e-2),
    # grænseværdier
    ('limit(sin(x)/x, x, 0) →', Sym('1')),
    ('limit(1/x, x, 0, "right") →', Sym('oo')),
    ('limit(1/x, x, 0, "left") →', Sym('-oo')),
    ('limit((1 + 1/n)^n, n, ∞) →', Sym('E')),
]

if __name__ == '__main__':
    sys.exit(check(CASES, 't_ode'))
