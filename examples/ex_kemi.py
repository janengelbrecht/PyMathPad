from sheetbuilder import Sheet


def sheet():
    S = Sheet('Kemi – gasser, ligevægte, kinetik og titrering',
              'Idealgasloven med enheder, pH i svage syrer, afstemning af reaktionsskemaer med lsolve, '
              'reaktionskinetik med odesolve og dsolve, Arrhenius-analyse med regression samt kurvetilpasning '
              'af måledata (expfit, genfit, lgsfit).')

    S.h('1. Idealgasloven (med enheder)')
    S.r('R.g := 8.314 J/(mol*K)', 'n.g := 2 mol', 'T.g := 298 K', 'V.g := 50 L')
    S.r('p.g := n.g*R.g*T.g/V.g', 'p.g = kPa', 'p.g = bar', 'p.g = atm')
    S.t('Volumen ved normaltilstand (0 °C, 1 atm) for 1 mol:')
    S.r('V.m := 1 mol*R.g*273.15 K/(1 atm)', 'V.m = L')

    S.h('2. pH i en svag syre (eddikesyre)')
    S.r('K.a := 1.8e-5', 'c.a := 0.1')
    S.m('solve(x^2 + K.a*x - K.a*c.a, x) =')
    S.r('h := max(solve(x^2 + K.a*x - K.a*c.a, x))', 'pH := -log10(h)', 'pH =')
    S.t('Symbolsk: koncentrationen af H3O+ som funktion af Ka og c:')
    S.m('solve(x^2 + K*x - K*c, x) →')

    S.h('3. Afstemning af reaktionsskema: C3H8 + a O2 → b CO2 + c H2O')
    S.t('Atombalancer for C, H og O giver et lineært ligningssystem i (a, b, c):  3 = b,  8 = 2c,  2a = 2b + c.')
    S.r('A.s := [0, 1, 0; 0, 0, 2; 2, -2, -1]', 'v.s := [3; 8; 0]')
    S.r('lsolve(A.s, v.s) =', 'A.s^-1*v.s =', '|A.s| =')

    S.h('4. Følgereaktion A → B → C – odesolve')
    S.r('k.1 := 0.5', 'k.2 := 0.2')
    S.m("Kin := odesolve([a'(t) = -k.1*a(t); b'(t) = k.1*a(t) - k.2*b(t); c'(t) = k.2*b(t)], [a; b; c], t, 0, 30, a(0) = 1, b(0) = 0, c(0) = 0)")
    S.r('Kin(5) =', 't.max := ln(k.1/k.2)/(k.1 - k.2)', 't.max =', 'Kin(t.max)[1] =')
    S.p('xy', ys=['Kin(t)[0]', 'Kin(t)[1]', 'Kin(t)[2]'], x='t', xmin='0', xmax='30', npts=150,
        title='Koncentrationer [A] (rød), [B] (blå), [C] (grøn)', width=460, height=230)

    S.h('5. Radioaktivt henfald og 1. ordens kinetik – dsolve')
    S.m("dsolve(N'(t) = -λ*N(t), N, t, N(0) = N.0) →")
    S.m("dsolve(c'(t) = -k*c(t)^2, c, t, c(0) = c.0) →")
    S.r('T.half := 5730', 'λ.C := ln(2)/T.half', 'λ.C =')
    S.r('alder(r) := -ln(r)/λ.C', 'alder(0.25) =')

    S.h('6. Arrhenius-plot: aktiveringsenergi fra målte hastighedskonstanter')
    S.r('T.k := [300; 310; 320; 330; 340]', 'k.m := [0.0012; 0.0029; 0.0066; 0.0141; 0.0287]')
    S.r('i := 0 .. 4', 'X[i] := 1/T.k[i]', 'Y[i] := ln(k.m[i])')
    S.r('E.a := -slope(X, Y)*8.314', 'E.a =', 'A.f := exp(intercept(X, Y))', 'A.f =')
    S.r('corr(X, Y) =', 'rsquared(X, Y) =')
    S.p('xy', xs=['X', 'x'], ys=['Y', 'intercept(X, Y) + slope(X, Y)*x'], x='x', xmin='0.0029', xmax='0.0034', style='linepoints',
        title='ln k mod 1/T', width=420, height=220)

    S.h('7. Kurvetilpasning af måledata')
    S.t('Henfaldskurve tilpasses a·e^(b·t) + c med expfit; enzymkinetik (Michaelis-Menten) med genfit; '
        'vækstkurve med logistisk funktion (lgsfit).')
    S.r('t.d := [0; 1; 2; 3; 4; 5; 6]', 'y.d := [10.1; 6.2; 3.8; 2.4; 1.6; 1.1; 0.8]')
    S.r('p.e := expfit(t.d, y.d, [10; -0.5; 0])', 'p.e =')
    S.r('S.c := [0.5; 1; 2; 4; 8; 16]', 'v.r := [0.9; 1.5; 2.3; 3.0; 3.5; 3.8]')
    S.r('MM(s, p) := p[0]*s/(p[1] + s)', 'p.m := genfit(S.c, v.r, [4; 2], MM)', 'p.m =')
    S.r('t.g := [0; 2; 4; 6; 8; 10; 12]', 'n.b := [2; 6; 17; 38; 60; 72; 77]', 'p.l := lgsfit(t.g, n.b, [80; 40; 0.6])', 'p.l =')
    S.pp(('xy', dict(xs=['t.d', 'x'], ys=['y.d', 'p.e[0]*exp(p.e[1]*x) + p.e[2]'], x='x', xmin='0', xmax='6',
                     style='linepoints', title='Henfald: data og expfit', width=330, height=220)),
         ('xy', dict(xs=['S.c', 'x'], ys=['v.r', 'MM(x, p.m)'], x='x', xmin='0.5', xmax='16', style='linepoints',
                     title='Michaelis-Menten: genfit', width=330, height=220)))

    S.h('8. Titrerkurve: 25 mL 0,1 M HCl titreres med 0,1 M NaOH')
    S.r('c.HCl := 0.1', 'V.a := 25', 'c.b := 0.1')
    S.m('pH.t(V) := if(V < V.a, -log10((c.HCl*V.a - c.b*V)/(V.a + V)), if(V > V.a, 14 + log10((c.b*V - c.HCl*V.a)/(V.a + V)), 7))')
    S.r('pH.t(10) =', 'pH.t(24.9) =', 'pH.t(25) =', 'pH.t(30) =')
    S.p('xy', ys=['pH.t(V)'], x='V', xmin='0', xmax='50', npts=500, title='pH som funktion af tilsat NaOH [mL]',
        width=440, height=230)

    S.h('9. Gibbs fri energi og ligevægtstemperatur (med enheder)')
    S.r('ΔH := -92.2 kJ/mol', 'ΔS := -198.7 J/(mol*K)')
    S.r('ΔG(T) := ΔH - T*ΔS', 'ΔG(298 K) = kJ/mol', 'T.eq := ΔH/ΔS', 'T.eq = K')
    S.r('K.eq(T) := exp(-ΔG(T)/(R.g*T))', 'K.eq(298 K) =', 'K.eq(700 K) =')

    S.h('10. Ligevægt: tredjegradsligning for opløselighed')
    S.t('For en opløsning med fælles ion fører ligevægten til et polynomium; polyroots finder alle rødder '
        '(koefficienter med laveste grad først).')
    S.r('K.sp := 1.6e-10', 'c.0 := 0.01')
    S.m('r.s := polyroots([-K.sp; c.0; 1])')
    S.r('r.s =', 'max(r.s) =')
    return S


if __name__ == '__main__':
    import os
    sheet().build(os.path.dirname(os.path.abspath(__file__)), 'Kemi')
