from sheetbuilder import Sheet


def sheet():
    S = Sheet('Fysik – mekanik, svingninger, felter, varme og bølger',
              'Skrå kast, ikke-lineært pendul, dæmpet svingning, planetbane, elektriske felter, '
              'varmeledning og bølgeligningen. Viser odesolve, rkfixed, Rkadapt, pdesolve, relax, '
              'integraler med enheder samt polar-, vektor-, kontur-, 3D-flade- og 3D-kurvegrafer.')

    S.h('1. Skråt kast uden luftmodstand (med enheder)')
    S.r('v.0 := 25 m/s', 'θ.0 := 40 deg', 'g.0 := 9.82 m/s^2')
    S.r('t.f := 2*v.0*sin(θ.0)/g.0', 't.f =', 'x.max := v.0^2*sin(2*θ.0)/g.0', 'x.max = m')
    S.r('h.max := (v.0*sin(θ.0))^2/(2*g.0)', 'h.max = m')
    S.t('Banekurven tegnes parametrisk: x(t) som X-udtryk og y(t) som Y-udtryk.')
    S.p('xy', xs=['v.0*cos(θ.0)*t'], ys=['v.0*sin(θ.0)*t - g.0*t^2/2'], x='t', xmin='0 s', xmax='t.f',
        title='Kastebane y(x) [m]', width=440, height=220)

    S.h('2. Ikke-lineært pendul – odesolve')
    S.t("Ligningen θ'' + (g/L)·sin θ = 0 løses numerisk og sammenlignes med den lineariserede løsning.")
    S.r('g.n := 9.82', 'L.p := 1', 'φ.0 := 1.2')
    S.m("θ := odesolve(θ''(t) + g.n/L.p*sin(θ(t)) = 0, θ, t, 0, 10, θ(0) = φ.0, θ'(0) = 0)")
    S.r('θ(2.5) =', 'θ.lin(t) := φ.0*cos(sqrt(g.n/L.p)*t)', 'θ.lin(2.5) =')
    S.p('xy', ys=['θ(t)', 'θ.lin(t)'], x='t', xmin='0', xmax='10', npts=300,
        title='Pendulvinkel: ikke-lineær (rød) og lineariseret (blå)', width=480, height=230)

    S.h('3. Dæmpet fjeder-masse-system – rkfixed og Rkadapt (Mathcad-stil)')
    S.t('Systemet skrives på 1. ordens form Y = [x; v] med D(t, Y) = [v; −(c·v + k·x)/m].')
    S.r('m.s := 1', 'k.s := 40', 'c.s := 1.2')
    S.m('D(t, Y) := [Y[1]; -(c.s*Y[1] + k.s*Y[0])/m.s]')
    S.m('Z := rkfixed([0.1; 0], 0, 5, 200, D)')
    S.r('rows(Z) =', 'Z[200, 1] =', 'Rkadapt([0.1; 0], 0, 5, 5, D)[5, 1] =')
    S.r('i := 0 .. 200', 'tt[i] := Z[i, 0]', 'xx[i] := Z[i, 1]', 'vv[i] := Z[i, 2]')
    S.pp(('xy', dict(xs=['tt'], ys=['xx'], title='Udsving x(t)', width=340, height=220)),
         ('xy', dict(xs=['xx'], ys=['vv'], title='Faseplan (x, v)', width=340, height=220)))

    S.h('4. Planetbane – system af ODE\'er')
    S.m("P := odesolve([x''(t) = -x(t)/(x(t)^2 + y(t)^2)^(3/2); y''(t) = -y(t)/(x(t)^2 + y(t)^2)^(3/2)], [x; y], t, 0, 12, x(0) = 1, x'(0) = 0, y(0) = 0, y'(0) = 1.2, \"dop853\")")
    S.r('P(3) =', '|P(12)| =')
    S.p('xy', xs=['P(t)[0]'], ys=['P(t)[1]'], x='t', xmin='0', xmax='12', npts=300, equal=True,
        title='Ellipsebane om solen (x, y)', width=380, height=260)

    S.h('5. Arbejde og inertimoment som integraler (med enheder)')
    S.r('k.f := 200 N/m', 'W := int(k.f*s, s, 0 m, 0.3 m)', 'W = J')
    S.r('ρ.l := 2 kg/m', 'L.s := 1.5 m', 'J.s := int(ρ.l*r^2, r, 0 m, L.s)', 'J.s =')

    S.h('6. Antennediagram – polargraf')
    S.m('F.d(θ) := |cos(π/2*cos(θ))/sin(θ)|')
    S.pp(('polar', dict(ys=['F.d(θ)'], x='θ', xmin='0.01', xmax='2*π - 0.01', title='Halvbølgedipol',
                        width=300, height=300)),
         ('polar', dict(ys=['|cos(3*θ)|', '1 + cos(θ)'], x='θ', xmin='0', xmax='2*π', title='Rose og kardioide',
                        width=300, height=300)))

    S.h('7. Elektrisk felt fra to punktladninger')
    S.m('V(x, y) := 1/sqrt((x - 1)^2 + y^2) - 1/sqrt((x + 1)^2 + y^2)')
    S.r('E.x(x, y) := -diff(V(x, y), x)', 'E.y(x, y) := -diff(V(x, y), y)', 'E.x(0, 0) =')
    S.pp(('contour', dict(ys=['V(x, y)'], xmin='-2.5', xmax='2.5', ymin='-2', ymax='2', npts=80, title='Potential V(x, y)',
                          width=360, height=300)),
         ('vector', dict(ys=['E.x(x, y)/sqrt(E.x(x, y)^2 + E.y(x, y)^2)', 'E.y(x, y)/sqrt(E.x(x, y)^2 + E.y(x, y)^2)'],
                         xmin='-2.4', xmax='2.4', ymin='-2', ymax='2', npts=17, title='Feltretning E', width=330, height=300)))

    S.h('8. Varmeledning i en stang – pdesolve')
    S.t('∂u/∂t = α·∂²u/∂x² med u(x,0) = sin(πx) og u = 0 i begge ender. Eksakt: u = e^(−απ²t)·sin(πx).')
    S.r('α := 0.1')
    S.m('u := pdesolve(diff(u(x, t), t) = α*diff(u(x, t), x, 2), u, x, t, 0, 1, 0, 2, u(x, 0) = sin(π*x), u(0, t) = 0, u(1, t) = 0)')
    S.r('u(0.5, 1) =', 'exp(-α*π^2*1) =')
    S.p('surface', ys=['u(x, y)'], x='x', xmin='0', xmax='1', y='y', ymin='0', ymax='2', npts=25,
        title='Temperatur u(x, t)', xlabel='x', ylabel='t', width=420, height=320)

    S.h('9. Svingende streng – bølgeligningen')
    S.m('w := pdesolve(diff(w(x, t), t, 2) = diff(w(x, t), x, 2), w, x, t, 0, 1, 0, 2, w(x, 0) = sin(π*x) + 0.5*sin(3*π*x), diff(w(x, 0), t) = 0, w(0, t) = 0, w(1, t) = 0)')
    S.r('w(0.5, 0.25) =', 'cos(π*0.25) - 0.5*cos(3*π*0.25) =')
    S.p('xy', ys=['w(x, 0)', 'w(x, 0.25)', 'w(x, 0.5)', 'w(x, 0.75)'], x='x', xmin='0', xmax='1', npts=60,
        title='Strengens form til t = 0; 0,25; 0,5; 0,75', width=460, height=230)

    S.h('10. Laplace-ligningen på en plade – relax (Mathcad)')
    S.t('relax(a, b, c, d, e, f, u, rjac) løser a·u[i+1,j] + b·u[i−1,j] + c·u[i,j+1] + d·u[i,j−1] + e·u[i,j] = f '
        'med randværdier fra u. Her er pladens overkant holdt på 100 grader.')
    S.r('n.g := 21', 'o(i, j) := 1', 'e4(i, j) := -4', 'z0(i, j) := 0', 'top(i, j) := if(i = 0, 100, 0)')
    S.r('A.1 := matrix(n.g, n.g, o)', 'E.4 := matrix(n.g, n.g, e4)', 'F.0 := matrix(n.g, n.g, z0)', 'U.0 := matrix(n.g, n.g, top)')
    S.m('T.p := relax(A.1, A.1, A.1, A.1, E.4, F.0, U.0, 0.95)')
    S.r('T.p[10, 10] =', 'T.p[1, 10] =')
    S.pp(('contour', dict(ys=['T.p'], title='Temperaturfordeling', width=340, height=280)),
         ('surface', dict(ys=['T.p'], title='Som 3D-flade', width=340, height=280)))

    S.h('11. Ladet partikel i magnetfelt – 3D-kurve')
    S.p('curve3d', xs=['cos(t)'], ys=['sin(t)'], zs=['0.08*t'], x='t', xmin='0', xmax='8*π', npts=400,
        title='Skruelinje', width=380, height=300)

    S.h('12. Diffusion og fejlfunktionen')
    S.r('D.c := 1e-9', 'c.s(x, t) := erfc(x/(2*sqrt(D.c*t)))', 'c.s(1e-3, 3600) =', 'erf(0.5) =')
    S.p('xy', ys=['c.s(x, 600)', 'c.s(x, 3600)', 'c.s(x, 36000)'], x='x', xmin='0', xmax='0.01',
        title='Koncentrationsprofil efter 10 min, 1 t og 10 t', width=460, height=220)
    return S


if __name__ == '__main__':
    import os
    sheet().build(os.path.dirname(os.path.abspath(__file__)), 'Fysik')
