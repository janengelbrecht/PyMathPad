"""Sallen-Key aktive filtre, 1. til 10. orden, lavpas og højpas.

Butterworth eller Chebyshev (0,1 / 1 / 3 dB rippel). Ordenen findes ud fra fc, fs, Ac og As;
derefter poler, filterkoefficienter, komponentværdier normaliseret til E-rækker, Bode-diagram,
pol/nulpunktsdiagram, Nyquist-diagram for hvert trins sløjfeforstærkning og en stykliste.
"""
from sheetbuilder import Sheet

NMAX_ST = 5      # højst 5 trin (10. orden)
NMAX = 10

E6 = 'E6 := [1.0; 1.5; 2.2; 3.3; 4.7; 6.8]'
E12 = 'E12 := [1.0; 1.2; 1.5; 1.8; 2.2; 2.7; 3.3; 3.9; 4.7; 5.6; 6.8; 8.2]'
E24 = ('E24 := [1.0; 1.1; 1.2; 1.3; 1.5; 1.6; 1.8; 2.0; 2.2; 2.4; 2.7; 3.0; 3.3; 3.6; 3.9; 4.3; 4.7; 5.1; '
       '5.6; 6.2; 6.8; 7.5; 8.2; 9.1]')
E48 = ('E48 := [1.00; 1.05; 1.10; 1.15; 1.21; 1.27; 1.33; 1.40; 1.47; 1.54; 1.62; 1.69; 1.78; 1.87; 1.96; '
       '2.05; 2.15; 2.26; 2.37; 2.49; 2.61; 2.74; 2.87; 3.01; 3.16; 3.32; 3.48; 3.65; 3.83; 4.02; 4.22; 4.42; '
       '4.64; 4.87; 5.11; 5.36; 5.62; 5.90; 6.19; 6.49; 6.81; 7.15; 7.50; 7.87; 8.25; 8.66; 9.09; 9.53]')


def sheet():
    S = Sheet('Sallen-Key aktive filtre – 1. til 10. orden, lavpas og højpas',
              'Arket dimensionerer et aktivt filter som en kaskade af Sallen-Key-trin med enhedsforstærkning '
              '(op-amp som spændingsfølger). Vælg filtertype, approksimation, specifikation og '
              'komponentstrategi i afsnit 1 – resten beregnes automatisk: nødvendig orden, poler og nulpunkter, '
              'filterkoefficienter, komponentværdier normaliseret til E-rækker, frekvensgang med de valgte '
              'komponenter og en reel op-amp, stabilitet (Nyquist) og stykliste.')

    # ------------------------------------------------------------------ 1
    S.h('1. Specifikation og valg')
    S.t('typ: "LP" (lavpas) eller "HP" (højpas).   approx: "butter" (Butterworth), "cheb0.1", "cheb1" '
        'eller "cheb3" (Chebyshev med 0,1 / 1 / 3 dB rippel).')
    S.r('typ := "LP"', 'approx := "cheb1"')
    S.t('Pasbåndskant f.c [Hz] med højst A.c [dB] dæmpning, stopbåndskant f.s [Hz] med mindst A.s [dB]. '
        'LP kræver f.s > f.c, HP kræver f.s < f.c. n.fix = 0 giver automatisk orden; 1 … 10 tvinger ordenen.')
    S.r('f.c := 1000', 'f.s := 3000', 'A.c := 1', 'A.s := 40', 'n.fix := 0')
    S.t('Komponentstrategi mode: "R" = fast modstandsværdi R.fix (kondensatorer beregnes), "C" = fast '
        'kondensatorværdi C.fix (modstande beregnes), "fri" = alt vælges automatisk (C ≈ 10 µF/f0, '
        'modstande beregnes). E-række for kondensatorer E.C: "E6" eller "E12"; for modstande E.R: '
        '"E12", "E24" eller "E48".')
    S.r('mode := "fri"', 'R.fix := 10000', 'C.fix := 10e-9', 'E.C := "E12"', 'E.R := "E24"')
    S.t('Op-amp-model: DC-forstærkning A.0, forstærkning-båndbredde-produkt GBW [Hz] og en 2. pol f.p2 [Hz] '
        '(typisk 2–5·GBW; den giver fasemarginen under 90°).')
    S.r('A.0 := 100000', 'GBW := 10e6', 'f.p2 := 30e6')

    # ------------------------------------------------------------------ 2
    S.h('2. Kontrol af input og normalisering')
    S.r('R.p := if(approx == "butter", 0, if(approx == "cheb0.1", 0.1, if(approx == "cheb1", 1, '
        'if(approx == "cheb3", 3, error("approx skal være butter, cheb0.1, cheb1 eller cheb3")))))', 'R.p =')
    S.m('kontrol := if(typ == "LP", if(f.s > f.c, "OK – lavpas", error("LP kræver f.s > f.c")), '
        'if(typ == "HP", if(f.s < f.c, "OK – højpas", error("HP kræver f.s < f.c")), '
        'error("typ skal være LP eller HP")))')
    S.r('kontrol =', 'hp := if(typ == "HP", 1, 0)')
    S.t('Højpasfilteret designes ud fra en lavpas-prototype med transformationen s → ωc/s. Den normaliserede '
        'stopbåndsfrekvens for prototypen er derfor:')
    S.r('k.s := if(hp == 0, f.s/f.c, f.c/f.s)', 'k.s =', 'ω.c := 2*π*f.c')

    # ------------------------------------------------------------------ 3
    S.h('3. Nødvendig filterorden')
    S.t('Butterworth: |H|² = 1/(1 + ε²Ω^(2n)) med ε² = 10^(Ac/10) − 1, så dæmpningen er præcis Ac ved fc. '
        'Chebyshev: |H|² = 1/(1 + εr²·Tn²(Ω·kc)) med rippel-ε fra R.p. Rippelbåndet lægges, så dæmpningen '
        'ved fc er max(Ac, R.p); kc = fc/f.rippel. Tn er Chebyshev-polynomiet. Ordenen er den mindste n, '
        'hvor dæmpningen ved k.s er mindst A.s.')
    S.r('ε.c := sqrt(10^(A.c/10) - 1)', 'ε.r := sqrt(10^(R.p/10) - 1)', 'A.ce := max(A.c, R.p)')
    S.m('T.n(m, x) := if(x <= 1, cos(m*acos(x)), cosh(m*acosh(x)))')
    S.m('k.c(m) := if(R.p == 0, 1, cosh(acosh(sqrt(10^(A.ce/10) - 1)/ε.r)/m))')
    S.m('A.n(Ω, m) := if(R.p == 0, 10*log10(1 + ε.c^2*Ω^(2*m)), 10*log10(1 + ε.r^2*T.n(m, Ω*k.c(m))^2))')
    S.m('n.req := program(m := 1, while(and(A.n(k.s, m) < A.s, m < 10), m := m + 1), m)')
    S.r('n := if(n.fix > 0, min(n.fix, 10), n.req)', 'n.req =', 'n =')
    S.t('Til sammenligning de lukkede formler for Butterworth og for Chebyshev med rippel = Ac:')
    S.r('n.B := ceil(log10((10^(A.s/10) - 1)/(10^(A.c/10) - 1))/(2*log10(k.s)))', 'n.B =',
        'n.C := ceil(acosh(sqrt((10^(A.s/10) - 1)/(10^(A.c/10) - 1)))/acosh(k.s))', 'n.C =')
    S.r('A.n(1, n) =', 'A.n(k.s, n) =')
    S.m('krav := if(A.n(k.s, n) >= A.s, "Stopbåndskravet er opfyldt", '
        '"ADVARSEL: kravet kan ikke opfyldes med den valgte orden (max 10)")')
    S.m('krav =')
    S.p('xy', ys=['A.n(Ω, 2)', 'A.n(Ω, 4)', 'A.n(Ω, 6)', 'A.n(Ω, 8)', 'A.n(Ω, 10)', 'A.s'], x='Ω', xmin='0.2',
        xmax='10', xlog=True, aymin='0', aymax='120', npts=250,
        title='Prototypens dæmpning [dB] mod Ω = f/fc (LP) for n = 2, 4, 6, 8, 10 og kravet A.s',
        width=520, height=260)

    # ------------------------------------------------------------------ 4
    S.h('4. Poler og nulpunkter')
    S.t('Prototypens poler normeret til ωc (k = 1 … n, θk = (2k − 1)π/(2n)): Butterworth på en cirkel med '
        'radius ε^(−1/n); Chebyshev på en ellipse med a = asinh(1/εr)/n, skaleret med 1/kc. '
        'Højpaspolerne er de reciprokke værdier. Lavpas har n nulpunkter i ∞, højpas n nulpunkter i s = 0.')
    S.r('a.ch := if(R.p == 0, 0, asinh(1/ε.r)/n)', 'θ(k) := (2*k - 1)*π/(2*n)')
    S.m('p.lp(k) := if(R.p == 0, ε.c^(-1/n)*(-sin(θ(k)) + 1i*cos(θ(k))), '
        '(-sinh(a.ch)*sin(θ(k)) + 1i*cosh(a.ch)*cos(θ(k)))/k.c(n))')
    S.m('p.n(k) := if(hp == 0, p.lp(k), 1/p.lp(k))')
    S.r('j := 0 .. n - 1', 'P.n[j] := p.n(j + 1)', 'P := ω.c*P.n')
    S.r('P.n =', 'P =')
    S.r('Z.n := if(hp == 1, 0*P.n, (∞ - ∞)*P.n)')
    S.t('Prototypens nævnerpolynomium (normeret s, laveste grad først) og overføringsfunktionen H(s) med '
        's normeret til ωc. Ved lige orden Chebyshev er DC-forstærkningen 1/√(1 + εr²).')
    S.m('polyP(v) := program(c[0] := 1, for(k, 0 .. rows(v) - 1, program(c[k + 1] := 0, for(m, k + 1 .. 1, '
        'c[m] := c[m] - v[k]*c[m - 1]))), reverse(Re(c)))')
    S.r('a.den := polyP(P.n)', 'G.0 := if(and(R.p > 0, mod(n, 2) == 0), 1/sqrt(1 + ε.r^2), 1)')
    S.m('b.num := program(for(k, 0 .. n, c[k] := 0), c[if(hp == 0, 0, n)] := G.0*if(hp == 0, a.den[0], 1), c)')
    S.r('a.den^T =', 'G.0 =')
    S.m('tf(augment(b.num, a.den), s) →')

    # ------------------------------------------------------------------ 5
    S.h('5. Opdeling i trin og filterkoefficienter')
    S.t('Hvert konjugeret polpar giver et 2. ordens Sallen-Key-trin; ved ulige orden giver den reelle pol et '
        '1. ordens RC-led med buffer. Trinnene ordnes med stigende Q (lavest Q først mindsker risikoen '
        'for overstyring). Koefficienterne er på formen (TI/Tietze-Schenk) for lavpas '
        'H.i(s) = 1/(1 + a.i·s + b.i·s²) med s normeret til ωc; for højpas erstattes s med 1/s.')
    S.r('N.st := ceil(n/2)', 'i := 0 .. N.st - 1', 'k.st[i] := N.st - i', 'nr[i] := i + 1')
    S.r('ord[i] := if(2*k.st[i] <= n, 2, 1)', 'w.n[i] := |p.lp(k.st[i])|')
    S.r('Q.st[i] := if(ord[i] == 2, w.n[i]/(-2*Re(p.lp(k.st[i]))), 0)',
        'f.0[i] := if(hp == 0, f.c*w.n[i], f.c/w.n[i])')
    S.r('a.1[i] := if(ord[i] == 2, 1/(Q.st[i]*w.n[i]), 1/w.n[i])', 'b.1[i] := if(ord[i] == 2, 1/w.n[i]^2, 0)')
    S.t('Tabel: trin nr., orden, f0 [Hz], Q, a.i, b.i (Q = 0 betyder 1. ordens led):')
    S.m('Tab.koef := augment(nr, ord, f.0, Q.st, a.1, b.1)')
    S.m('Tab.koef =')

    # ------------------------------------------------------------------ 6
    S.h('6. Komponentværdier')
    S.t('Lavpastrin: R1 i serie fra indgang til knude A, R2 fra A til +in, C1 fra A til udgangen '
        '(tilbagekobling), C2 fra +in til stel. ω0² = 1/(R1R2C1C2), Q = √(R1R2C1C2)/(C2(R1 + R2)). '
        'Reelle modstande kræver C1 ≥ 4Q²·C2.')
    S.t('Højpastrin: C1 i serie fra indgang til A, C2 fra A til +in, R1 fra A til udgangen, R2 fra +in til '
        'stel. Q = √(R1R2C1C2)/(R1(C1 + C2)). Reelle kondensatorer kræver R2 ≥ 4Q²·R1.')
    S.t('Strategier:  LP/"R": R1 = R2 = R.fix, C1 = 2Q/(ω0R), C2 = 1/(2Qω0R).  LP/"C" og "fri": C2 = C, '
        'C1 = nærmeste E-værdi ≥ 4Q²C, R1 og R2 løses af andengradsligningen.  HP/"C" og "fri": '
        'C1 = C2 = C, R1 = 1/(2Qω0C), R2 = 2Q/(ω0C).  HP/"R": R1 = R.fix, R2 = nærmeste E-værdi ≥ 4Q²R1, '
        'C1 og C2 løses.  1. ordens led: R·C = 1/ω0.')
    S.r(E6, E12)
    S.r(E24)
    S.m(E48)
    S.m('EC := if(E.C == "E6", E6, if(E.C == "E12", E12, error("E.C skal være E6 eller E12")))')
    S.m('ER := if(E.R == "E12", E12, if(E.R == "E24", E24, if(E.R == "E48", E48, '
        'error("E.R skal være E12, E24 eller E48"))))')
    S.t('Enorm afrunder til nærmeste E-værdi (logaritmisk afstand); Eop runder op til nærmeste E-værdi.')
    S.m('Enorm(x, E) := program(d := floor(log10(x)), m := x/10^d, b := 10, for(k, 0 .. rows(E) - 1, '
        'b := if(abs(ln(m/E[k])) < abs(ln(m/b)), E[k], b)), b*10^d)')
    S.m('Eop(x, E) := program(d := floor(log10(x)), m := x/10^d, b := 10, for(k, rows(E) - 1 .. 0, '
        'b := if(E[k] >= m*(1 - 1e-9), E[k], b)), b*10^d)')
    S.r('Enorm(4567, E24) =', 'Eop(4567, E24) =', 'Enorm(0.0123, E6) =')
    S.m('C.b(w) := if(mode == "C", C.fix, Enorm(2*π*10e-6/w, EC))')
    S.m('comp(w, Q, o) := program('
        'if(o == 1, return(if(mode == "R", [R.fix; 0; 1/(w*R.fix); 0], [1/(w*C.b(w)); 0; C.b(w); 0]))), '
        'if(hp == 0, if(mode == "R", return([R.fix; R.fix; 2*Q/(w*R.fix); 1/(2*Q*w*R.fix)]), '
        'program(c2 := C.b(w), c1 := Eop(4*Q^2*c2, EC), S := 1/(w*Q*c2), P := 1/(w^2*c1*c2), '
        'D := sqrt(max(S^2 - 4*P, 0)), return([(S + D)/2; (S - D)/2; c1; c2]))), '
        'if(mode == "R", program(r1 := R.fix, r2 := Eop(4*Q^2*r1, ER), S := 1/(w*Q*r1), P := 1/(w^2*r1*r2), '
        'D := sqrt(max(S^2 - 4*P, 0)), return([r1; r2; (S + D)/2; (S - D)/2])), '
        'program(c := C.b(w), return([1/(2*Q*w*c); 2*Q/(w*c); c; c])))))')
    S.t('Beregnede (ideelle) værdier pr. trin – søjlerne er R1 [Ω], R2 [Ω], C1 [F], C2 [F]:')
    S.m('K.id := program(for(q, 0 .. N.st - 1, program(v := comp(2*π*f.0[q], Q.st[q], ord[q]), '
        'for(c, 0 .. 3, M[q, c] := v[c]))), M)')
    S.m('K.id =')
    S.t('Normaliseret til E-rækkerne (modstande til E.R, kondensatorer til E.C):')
    S.m('En(x, E) := if(x > 0, Enorm(x, E), 0)')
    S.m('K.re := program(for(q, 0 .. N.st - 1, program(for(c, 0 .. 1, M[q, c] := En(K.id[q, c], ER)), '
        'for(c, 2 .. 3, M[q, c] := En(K.id[q, c], EC)))), M)')
    S.m('K.re =')
    S.t('Efterregning med de normaliserede værdier: faktisk f0 og Q pr. trin og afvigelsen fra det ideelle.')
    S.m('ω.re[i] := if(ord[i] == 2, 1/sqrt(K.re[i, 0]*K.re[i, 1]*K.re[i, 2]*K.re[i, 3]), '
        '1/(K.re[i, 0]*K.re[i, 2]))')
    S.m('Q.re[i] := if(ord[i] == 1, 0, if(hp == 0, sqrt(K.re[i, 0]*K.re[i, 1]*K.re[i, 2]*K.re[i, 3])/'
        '(K.re[i, 3]*(K.re[i, 0] + K.re[i, 1])), sqrt(K.re[i, 0]*K.re[i, 1]*K.re[i, 2]*K.re[i, 3])/'
        '(K.re[i, 0]*(K.re[i, 2] + K.re[i, 3]))))')
    S.r('f.re[i] := ω.re[i]/(2*π)', 'Δf.pct[i] := 100*(f.re[i]/f.0[i] - 1)',
        'ΔQ.pct[i] := if(ord[i] == 2, 100*(Q.re[i]/Q.st[i] - 1), 0)')
    S.t('Tabel: trin, f0 ideel, f0 faktisk, afvigelse [%], Q ideel, Q faktisk, afvigelse [%]:')
    S.m('Tab.akt := augment(nr, f.0, f.re, Δf.pct, Q.st, Q.re, ΔQ.pct)')
    S.m('Tab.akt =')

    # ------------------------------------------------------------------ 7
    S.h('7. Overføringsfunktion med valgte komponenter og reel op-amp')
    S.t('For hvert 2. ordens trin skrives knudeligningerne med admittanserne Y1 (indgangselement), Yf '
        '(tilbagekobling), Ys (serie til +in) og Yg (+in til stel). Med Δ = (Y1 + Yf)(Ys + Yg) + Ys·Yg '
        'bliver T1 = Y1Ys/Δ (indgang → +in) og T2 = YfYs/Δ (udgang → +in). Med op-amp-forstærkningen A(s) er '
        'sløjfeforstærkningen L = A(1 − T2) og trinnets overføring H = A·T1/(1 + L). Polynomierne '
        'ganges igennem med R1R2, så koefficienterne kan regnes på forhånd (rækker = trin, søjler: '
        'Δ0 Δ1 Δ2, T1-tæller 0 1 2, T2-tæller 0 1 2, aktiv).')
    S.m('A.ol(s) := A.0/((1 + s*A.0/(2*π*GBW))*(1 + s/(2*π*f.p2)))')
    S.m('coefs(K) := program(for(q, 0 .. 4, program(for(c, 0 .. 9, M[q, c] := 0), M[q, 0] := 1, M[q, 3] := 1, '
        'if(q < N.st, program(R1 := K[q, 0], R2 := K[q, 1], C1 := K[q, 2], C2 := K[q, 3], M[q, 9] := 1, '
        'if(ord[q] == 1, program(M[q, 1] := R1*C1, M[q, 3] := 1 - hp, M[q, 4] := hp*R1*C1), '
        'program(M[q, 1] := R1*C1 + R2*C2 + R1*C2, M[q, 2] := R1*R2*C1*C2, M[q, 3] := 1 - hp, '
        'M[q, 5] := hp*R1*R2*C1*C2, M[q, 7] := if(hp == 1, R2*C2, R1*C1))))))), M)')
    S.r('C.re := coefs(K.re)', 'C.id := coefs(K.id)')
    S.m('D.q(Cf, q, s) := Cf[q, 0] + Cf[q, 1]*s + Cf[q, 2]*s^2')
    S.m('L.q(Cf, q, s) := A.ol(s)*(D.q(Cf, q, s) - Cf[q, 6] - Cf[q, 7]*s - Cf[q, 8]*s^2)/D.q(Cf, q, s)')
    S.m('H.q(Cf, q, s) := (A.ol(s)*(Cf[q, 3] + Cf[q, 4]*s + Cf[q, 5]*s^2)/(D.q(Cf, q, s)*(1 + L.q(Cf, q, s))))'
        '^Cf[q, 9]')
    hq = '*'.join(f'H.q(Cf, {q}, 2*π*1i*f)' for q in range(NMAX_ST))
    S.m(f'H.c(Cf, f) := {hq}')
    S.r('H.re(f) := H.c(C.re, f)', 'H.ik(f) := H.c(C.id, f)')
    S.t('Den ideelle overføringsfunktion direkte fra polerne (ideelle komponenter og ideel op-amp):')
    S.r('k.10 := 0 .. 9', 'P.10[k.10] := if(k.10 < n, P.n[k.10], -1)')
    S.m('h.k(k, x) := (((1 - hp)*(-P.10[k]) + hp*x)/(x - P.10[k]))^if(k < n, 1, 0)')
    hk = '*'.join(f'h.k({k}, 1i*f/f.c)' for k in range(NMAX))
    S.m(f'H.id(f) := G.0*{hk}')
    S.t('Forstærkning i dB uden absolutværdi-funktion (hurtigere grafer): |H(f)|² = H(f)·H(−f), da alle '
        'koefficienter er reelle.')
    S.r('G.id(f) := 10*log10(H.id(f)*H.id(-f))', 'G.re(f) := 10*log10(H.re(f)*H.re(-f))')
    S.t('Dæmpning ved fc og fs – ideel og med de valgte komponenter:')
    S.r('20*log10(|H.id(f.c)|) =', '20*log10(|H.re(f.c)|) =', '20*log10(|H.id(f.s)|) =',
        '20*log10(|H.re(f.s)|) =')
    S.t('Bemærk: Sallen-Key-trin med enhedsforstærkning har DC-forstærkning 1 (højpas: 1 ved høje '
        'frekvenser). Ved lige orden Chebyshev ligger kurven med de valgte komponenter derfor R.p dB over '
        'den normerede kurve (rippel mellem 0 og +R.p dB). Ønskes 0 dB maksimum, kan indgangen dæmpes '
        'med faktoren G.0, fx ved at dele R1 i første lavpastrin op i en spændingsdeler.')
    S.pp(('bode', dict(ys=['H.id(f)', 'H.re(f)'], x='f', xmin='f.c/100', xmax='f.c*100', npts=300,
                       title='Bode: ideel (rød), E-komponenter + reel op-amp (blå)', width=420, height=340)),
         ('xy', dict(ys=['G.id(f)', 'G.re(f)', '-A.c', '-A.s'], x='f', xmin='if(hp == 0, f.c/5, f.s/3)',
                     xmax='if(hp == 0, f.s*3, f.c*5)', xlog=True, npts=300, aymin='-A.s - 30', aymax='5',
                     title='Toleranceskema [dB]: −A.c (grøn), −A.s (lilla)', width=330, height=340)))
    S.p('xy', ys=['G.id(f)', 'G.re(f)', '-A.c', 'R.p'], x='f', xmin='if(hp == 0, f.c/10, f.c/1.5)',
        xmax='if(hp == 0, f.c*1.5, f.c*10)', xlog=True, npts=300, aymin='-A.c - 3', aymax='R.p + 1',
        title='Zoom på pasbåndet [dB]', width=440, height=240)

    # ------------------------------------------------------------------ 8
    S.h('8. Pol/nulpunktsdiagram')
    S.t('Poler normeret til ωc: ideelle (rød) og med E-komponenter (blå), nulpunkter (grøn – kun højpas, '
        'alle i s = 0), enhedscirklen (lilla) som reference.')
    S.m('P.re := program(for(q, 0 .. N.st - 1, program(w := ω.re[q]/ω.c, if(ord[q] == 1, program(V[2*q] := -w, '
        'V[2*q + 1] := -w), program(V[2*q] := w*(-1/(2*Q.re[q]) + sqrt(1/(4*Q.re[q]^2) - 1)), '
        'V[2*q + 1] := w*(-1/(2*Q.re[q]) - sqrt(1/(4*Q.re[q]^2) - 1)))))), V)')
    S.m('P.re =')
    S.p('complex', ys=['P.n', 'P.re', 'Z.n', 'exp(1i*φ)'], x='φ', xmin='0', xmax='2*π', npts=120, style='points',
        title='Poler (×ωc) i s-planen', width=380, height=380)

    # ------------------------------------------------------------------ 9
    S.h('9. Stabilitet – Nyquist-diagram for trinnenes sløjfeforstærkning')
    S.t('Et Sallen-Key-trin er en op-amp med positiv tilbagekobling gennem C1 (LP) eller R1 (HP). '
        'Sløjfeforstærkningen L(jω) = A(jω)·(1 − T2(jω)) må ikke omkredse −1. Diagrammet viser trinnet med '
        'lavest Q (rød) og højest Q (blå) fra fc/100 til 10·GBW (zoomet ind omkring −1). '
        'Fasemargin og overkrydsningsfrekvens findes for hvert trin.')
    S.p('nyquist', ys=['L.q(C.re, 0, 2*π*1i*f)', 'L.q(C.re, N.st - 1, 2*π*1i*f)'], x='f', xmin='f.c/100',
        xmax='10*GBW', npts=500, equal=False, axmin='-2', axmax='2', aymin='-2', aymax='2',
        title='Nyquist: L(jω) for trin 1 (rød) og sidste trin (blå)', width=400, height=380)
    S.t('Ved overkrydsningsfrekvensen (|L| = 1) er 1 − T2 ≈ 1, så den findes af |A(jω)| = 1 for '
        'op-amp-modellen: f.u² = f.p2²·(√(1 + 4·GBW²/f.p2²) − 1)/2 (for A.0 ≫ 1). Fasemarginen beregnes '
        'derefter med den fulde sløjfeforstærkning.')
    S.r('f.u0 := f.p2*sqrt((sqrt(1 + 4*GBW^2/f.p2^2) - 1)/2)', 'f.u[i] := f.u0')
    S.r('φ.m[i] := 180 + arg(L.q(C.re, i, 2*π*1i*f.u[i]))/deg', 'GBW.min[i] := 100*max(Q.re[i], 0.5)*f.re[i]')
    S.t('Tabel: trin, overkrydsningsfrekvens [Hz], fasemargin [°], anbefalet mindste GBW [Hz] '
        '(tommelfingerregel GBW ≥ 100·Q·f0):')
    S.m('Tab.stab := augment(nr, f.u, φ.m, GBW.min)')
    S.m('Tab.stab =')
    S.m('opamp := if(GBW >= max(GBW.min), "Op-ampens GBW er tilstrækkelig", '
        '"ADVARSEL: vælg en op-amp med større GBW")')
    S.m('opamp =')

    # ------------------------------------------------------------------ 10
    S.h('10. Stykliste')
    S.t('Komponenterne nummereres trinvis: trin q har R(2q−1), R(2q), C(2q−1), C(2q) og U(q). '
        'Modstande: metalfilm 1 % (E24/E48) eller 5 % (E12). Kondensatorer: C0G/NP0 keramik eller '
        'polypropylen-film for lav forvrængning og stabil værdi.')
    S.m('PF := ["p"; "n"; "µ"; "m"; ""; "k"; "M"; "G"]')
    S.t('eng(x, enhed) skriver en værdi med SI-præfiks og højst tre betydende cifre, fx "8.2 kΩ".')
    S.m('eng(x, u) := program(e3 := floor(log10(x)/3 + 1e-9), k := round(x/10^(3*e3)*100), '
        'ip := floor(k/100 + 1e-9), fr := k - 100*ip, fs := if(fr == 0, "", if(mod(fr, 10) == 0, '
        'concat(".", num2str(fr/10)), if(fr < 10, concat(".0", num2str(fr)), concat(".", num2str(fr))))), '
        'concat(num2str(ip), fs, " ", PF[e3 + 4], u))')
    S.r('eng(8200, "Ω") =', 'eng(4.7e-9, "F") =', 'eng(0.0953, "Ω") =')
    S.m('PL2 := ["serie: ind → A"; "serie: A → +in"; "A → udgang"; "+in → GND"]')
    S.m('PH2 := ["A → udgang"; "+in → GND"; "serie: ind → A"; "serie: A → +in"]')
    S.r('PL1 := ["serie: ind → +in"; ""; "+in → GND"; ""]', 'PH1 := ["+in → GND"; ""; "serie: ind → +in"; ""]')
    S.m('pos(o, c) := if(o == 1, if(hp == 1, PH1[c], PL1[c]), if(hp == 1, PH2[c], PL2[c]))')
    S.r('tolR := if(E.R == "E12", " 5 %", " 1 %")', 'ref(p, k) := concat(p, num2str(k))')
    S.m('BOM := program(B := ["Ref", "Værdi", "Type", "Trin", "Placering"], for(q, 0 .. N.st - 1, program('
        'B := stack(B, [ref("R", 2*q + 1), eng(K.re[q, 0], "Ω"), concat(E.R, tolR, " metalfilm"), q + 1, '
        'pos(ord[q], 0)]), '
        'B := if(ord[q] == 2, stack(B, [ref("R", 2*q + 2), eng(K.re[q, 1], "Ω"), concat(E.R, tolR, " metalfilm"), '
        'q + 1, pos(ord[q], 1)]), B), '
        'B := stack(B, [ref("C", 2*q + 1), eng(K.re[q, 2], "F"), concat(E.C, " C0G/film"), q + 1, '
        'pos(ord[q], 2)]), '
        'B := if(ord[q] == 2, stack(B, [ref("C", 2*q + 2), eng(K.re[q, 3], "F"), concat(E.C, " C0G/film"), '
        'q + 1, pos(ord[q], 3)]), B), '
        'B := stack(B, [ref("U", q + 1), concat("op-amp, GBW ≥ ", eng(GBW.min[q], "Hz")), "spændingsfølger", '
        'q + 1, "ud = −in"]))), B)')
    S.m('BOM =')
    S.r('N.R := sum(ord)', 'N.C := sum(ord)', 'N.U := N.st', 'N.R =', 'N.U =')
    S.t('Trinnene kobles i kaskade i tabellens rækkefølge (trin 1 nærmest indgangen). Brug en dobbelt eller '
        'firedobbelt op-amp for kompakt layout, og afkobl forsyningen med 100 nF ved hver kapsel.')
    return S


if __name__ == '__main__':
    import os
    sheet().build(os.path.dirname(os.path.abspath(__file__)), 'SallenKey_Filter', formats=('mpad',))
