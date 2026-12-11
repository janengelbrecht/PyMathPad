from sheetbuilder import Sheet


def sheet():
    S = Sheet('Statik – bjælker, tværsnit, gitterkonstruktioner og søjler',
              'Simpelt understøttet bjælke med jævnt fordelt last (snitkræfter, spændinger og nedbøjning som '
              'randværdiproblem), tværsnitskonstanter ved integration, gitterkonstruktion og fjedersystem med '
              'matrixregning, Eulers søjleformel, Mohrs cirkel og torsion med multigrid.')

    S.h('1. Simpelt understøttet bjælke – snitkræfter (med enheder)')
    S.r('q := 12 kN/m', 'L.b := 6 m')
    S.r('R.A := q*L.b/2', 'R.A = kN', 'M(x) := R.A*x - q*x^2/2', 'V(x) := R.A - q*x')
    S.r('M.max := M(L.b/2)', 'M.max = kN*m', 'V(0 m) = kN')
    S.pp(('xy', dict(ys=['M(x)/(kN*m)'], x='x', xmin='0 m', xmax='L.b', style='area', title='Moment M(x) [kNm]',
                     width=340, height=210)),
         ('xy', dict(ys=['V(x)/kN'], x='x', xmin='0 m', xmax='L.b', style='area', title='Forskydning V(x) [kN]',
                     width=340, height=210)))

    S.h('2. Tværsnit: rektangel 120 × 300 mm')
    S.r('b := 120 mm', 'h.t := 300 mm')
    S.r('A.t := b*h.t', 'A.t = cm^2', 'I.y := int(b*z^2, z, -h.t/2, h.t/2)', 'I.y = mm^4')
    S.r('W.y := I.y/(h.t/2)', 'W.y = cm^3', 'σ.max := M.max/W.y', 'σ.max = MPa')
    S.r('τ.max := 3/2*R.A/A.t', 'τ.max = MPa')

    S.h('3. Nedbøjning som randværdiproblem: E·I·w\'\'\'\' = q')
    S.t('Simpel understøtning: w = 0 og w\'\' = 0 i begge ender. odesolve løser randværdiproblemet numerisk '
        '(SI-værdier uden enheder); resultatet sammenlignes med 5qL⁴/(384EI).')
    S.r('E.v := 11e9', 'I.v := 2.7e-4', 'q.v := 12000', 'L.v := 6')
    S.m("w := odesolve(E.v*I.v*w''''(x) = -q.v, w, x, 0, L.v, w(0) = 0, w''(0) = 0, w(L.v) = 0, w''(L.v) = 0)")
    S.r('w(L.v/2) =', '-5*q.v*L.v^4/(384*E.v*I.v) =', 'L.v/(w(L.v/2)) =')
    S.p('xy', ys=['1000*w(x)'], x='x', xmin='0', xmax='6', npts=120, title='Nedbøjning w(x) [mm]', width=440, height=200)
    S.t('Symbolsk løsning af den samme differentialligning med dsolve:')
    S.m("dsolve(w''''(x) = -q.0/(E*I), w, x, w(0) = 0, w''(0) = 0, w(l) = 0, w''(l) = 0) →")

    S.h('4. Gitterkonstruktion: knudeligevægt løst med lsolve')
    S.t('Trekantgitter med last P i toppen. Ukendte: stangkræfterne N1, N2 og N3 (træk positiv). '
        'Ligevægt i knuderne giver tre ligninger.')
    S.r('P := 50 kN', 'α := 35 deg')
    S.m('A.g := [cos(α), -cos(α), 0; sin(α), sin(α), 0; cos(α), 0, 1]')
    S.r('N := lsolve(A.g, [0 kN; -P; 0 kN])', 'N = kN')

    S.h('5. Fjedersystem: stivhedsmatrix, egenfrekvenser og egensvingninger')
    S.r('k.1 := 2000', 'k.2 := 1500', 'k.3 := 1000', 'm.1 := 10', 'm.2 := 8')
    S.r('K.s := [k.1 + k.2, -k.2; -k.2, k.2 + k.3]', 'M.s := [m.1, 0; 0, m.2]')
    S.r('u.s := lsolve(K.s, [100; 50])', 'u.s =', 'det(K.s) =', 'K.s^-1 =')
    S.r('λ.e := eigenvals(M.s^-1*K.s)', 'λ.e =', 'f.e := [sqrt(λ.e[0]); sqrt(λ.e[1])]/(2*π)', 'f.e =')
    S.r('eigenvecs(M.s^-1*K.s) =', 'tr(K.s) =', 'rank(K.s) =')

    S.h('6. Eulers søjleformel (knæklast)')
    S.r('E.s := 210 GPa', 'I.s := 8.36e6 mm^4', 'L.k := 3.5 m')
    S.r('P.cr := π^2*E.s*I.s/L.k^2', 'P.cr = kN')
    S.p('xy', ys=['π^2*E.s*I.s/l^2/kN'], x='l', xmin='1 m', xmax='8 m', ylog=True,
        title='Knæklast [kN] som funktion af knæklængden', width=440, height=220)

    S.h('7. Plan spændingstilstand – hovedspændinger og Mohrs cirkel')
    S.r('σ.x := 80', 'σ.y := -20', 'τ.xy := 30')
    S.r('σ.m := (σ.x + σ.y)/2', 'R.m := sqrt(((σ.x - σ.y)/2)^2 + τ.xy^2)')
    S.r('σ.1 := σ.m + R.m', 'σ.1 =', 'σ.2 := σ.m - R.m', 'σ.2 =')
    S.r('θ.p := atan2(σ.x - σ.y, 2*τ.xy)/2', 'θ.p = deg')
    S.p('xy', xs=['σ.m + R.m*cos(φ)', '[σ.x; σ.y]'], ys=['R.m*sin(φ)', '[τ.xy; -τ.xy]'], x='φ', xmin='0', xmax='2*π',
        equal=True, title='Mohrs cirkel [MPa]', width=360, height=280)

    S.h('8. Torsion af kvadratisk tværsnit – Prandtls spændingsfunktion med multigrid')
    S.t('∇²φ = −2 på enhedskvadratet med φ = 0 på randen. multigrid(M, ncycle) løser Poissons ligning '
        'på et (2ⁿ+1)×(2ⁿ+1)-gitter (Mathcad-funktion).')
    S.r('n.m := 33', 'src(i, j) := -2', 'M.src := matrix(n.m, n.m, src)')
    S.r('φ.t := multigrid(M.src, 2)', 'max(φ.t) =')
    S.t('Torsionsstivhed J = 2∫∫φ dA (enhedskvadrat, eksakt 0,1406):')
    S.m('J.t := 2*sum(sum(φ.t[i, j], j, 0, n.m - 1), i, 0, n.m - 1)/(n.m - 1)^2')
    S.m('J.t =')
    S.pp(('contour', dict(ys=['φ.t'], title='Spændingsfunktion φ', width=330, height=280)),
         ('surface', dict(ys=['φ.t'], title='Prandtls "sæbehinde"', width=330, height=280)))
    return S


if __name__ == '__main__':
    import os
    sheet().build(os.path.dirname(os.path.abspath(__file__)), 'Statik')
