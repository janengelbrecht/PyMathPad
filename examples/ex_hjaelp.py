"""Komplet hjælpefil til PyMathPad – alle regioner er levende eksempler."""
from sheetbuilder import Sheet


def G(S, text, *lines):
    """Gruppe: forklarende tekst efterfulgt af eksempler på én række."""
    S.t(text)
    if lines:
        S.r(*lines)


def sheet():
    S = Sheet('PyMathPad – komplet hjælp',
              'Dette ark er programmets hjælpefil. Alle formler herunder er levende: ret i dem og se resultatet '
              'ændre sig. Åbn arket fra menuen Hjælp → Hjælpefil (F1 viser en kort oversigt). Eksempelarkene '
              'Elektronik, Fysik, Kemi, Statik, Statistik og Matematik viser funktionerne brugt i sammenhæng.')

    # ------------------------------------------------------------------ 1
    S.h('1. Sådan arbejder du i arket')
    S.t('• Klik et sted på arket: det røde kors viser hvor næste region placeres. Begynd at skrive.\n'
        '• Mens du skriver, vises udtrykket straks i matematisk notation (2^x bliver til en potens, a/b til en '
        'brøk, sqrt( til et rodtegn). Manglende dele vises som □, og den lineære tekst står i feltet nedenunder.\n'
        '• Enter afslutter, Esc fortryder, dobbeltklik redigerer en region. Træk regioner for at flytte dem.\n'
        '• Et " (anførselstegn) som første tegn laver et tekstområde.\n'
        '• Arket beregnes oppefra og ned og fra venstre mod højre – som i Mathcad og SMath.\n'
        '• Genveje:  :  giver :=   \\  giver √   Ctrl+.  giver →   Ctrl+M matematik   Ctrl+T tekst   '
        'Ctrl+2 X-Y-graf   Ctrl+E funktion   Ctrl+U enhed   F9 genberegn   Ctrl+hjul zoom   F1 hjælp.\n'
        '• Paletterne til højre indsætter skabeloner; menuen Indsæt → Graf indsætter alle graftyper.')

    # ------------------------------------------------------------------ 2
    S.h('2. Definitioner og evaluering')
    G(S, 'Definition med := (tast kolon). Global definition med ≡ (eller ~) gælder i hele arket, også over '
         'definitionen.', 'a := 3', 'b := a^2 + 1', 'g.loc ≡ 9.82')
    G(S, 'Numerisk evaluering med =. Skriv en enhed efter = for at vise resultatet i den enhed.',
      'b =', 'g.loc =', '1500 m = km')
    G(S, 'Symbolsk evaluering med → (skriv -> eller Ctrl+.). Udefinerede navne forbliver symboler.',
      '(p + q)^2 - p^2 →', 'diff(sin(p)*p, p) →')
    G(S, 'Brugerfunktioner med en eller flere parametre; rekursion er tilladt.',
      'f(x) := x^2 + 1', 'f(3) =', 'h(x, y) := x*y + 1', 'h(2, 5) =', 'fak(n) := if(n < 2, 1, n*fak(n - 1))', 'fak(6) =')
    G(S, 'Literal subscript skrives med punktum: x.max vises som x med "max" sænket.',
      'x.max := 10', 'x.max^2 =')
    G(S, 'Strenge skrives i anførselstegn og bruges fx som valg-argumenter.', 's.t := "tekst"', 's.t =')

    # ------------------------------------------------------------------ 3
    S.h('3. Operatorer og konstanter')
    G(S, 'Regnearterne + − · / ^, fakultet !, absolutværdi |x| (determinant for matricer). Implicit '
         'multiplikation: 2x, 3(x+1), 5 m.', '2 + 3*4 =', '2^10 =', '7/2 =', '5! =', '|-4| =', '2(3 + 1) =')
    G(S, 'Sammenligninger giver 1 (sand) eller 0 (falsk). Inde i funktionskald betyder = også lighed.',
      '3 < 4 =', '3 >= 4 =', '2 == 2 =', '2 != 3 =', '3 <= 3 =', '5 > 1 =')
    G(S, 'Konstanter: π (pi), e, ∞ og den imaginære enhed skrevet efter et tal: 1i eller 2j.',
      'π =', 'e =', '1i^2 =', '(2 + 3i)*(1 - 1i) =')

    # ------------------------------------------------------------------ 4
    S.h('4. Enheder')
    S.t('SI-enheder med præfikser: m mm cm km um nm, s ms us ns min hr day, kg g mg tonne lb, N kN MN mN lbf, '
        'Pa kPa MPa GPa bar atm psi, J kJ MJ GJ eV Wh kWh, W mW kW MW GW, V mV uV kV MV, A mA uA nA pA kA, '
        'Ω kΩ MΩ GΩ mΩ (ohm kohm), F uF nF pF mF, H mH uH nH, Hz kHz MHz GHz, C mC uC nC, S mS uS, T mT uT, '
        'Wb, K, mol mmol, L mL, cd, rad, deg (°), in, ft. Resultater omregnes automatisk, og forkerte '
        'dimensioner giver en fejl.')
    S.r('F.u := 3 kg*9.82 m/s^2', 'F.u =', 'F.u = kN', 'v.u := 90 km/hr', 'v.u = m/s')
    S.r('P.u := 230 V*10 A', 'P.u = kW', 'E.u := P.u*2 hr', 'E.u = kWh', '30 deg = rad')

    # ------------------------------------------------------------------ 5
    S.h('5. Områdevariable, indeks og vektorer')
    G(S, 'Område: k := 0 .. 10, med skridt: t := 0, 0.1 .. 1. Et udtryk med en områdevariabel giver en '
         'vektor; indekserede tildelinger bygger vektorer og matricer. ORIGIN (første indeks) er 0 og kan '
         'ændres under Format → Resultat.', 'k := 0 .. 4', 'v[k] := k^2', 'v =', 'k^2 + 1 =')
    G(S, 'Indeks: v[2], M[række, søjle]. Indeks må være udtryk.', 'v[2] =', 'M.i := [1, 2; 3, 4]', 'M.i[1, 0] =',
      'v[last(v)] =')

    # ------------------------------------------------------------------ 6
    S.h('6. Matricer')
    G(S, 'Matricer skrives med [ ] – kommaer mellem søjler og semikolon mellem rækker. Transponering ^T, '
         'invers ^-1, determinant |M|. Store numeriske matricer regnes med numpy.',
      'M := [2, 1; 1, 3]', 'M^T =', 'M^-1 =', '|M| =', 'M*[1; 2] =')
    G(S, 'Konstruktion og udtræk: identity, zeros, matrix(m, n, f), augment, stack, submatrix, rows, cols, '
         'length, last.', 'identity(2) =', 'zeros(2, 2) =', 'q(i, j) := i*j', 'matrix(2, 3, q) =')
    S.r('augment(M, [5; 6]) =', 'stack(M, [7, 8]) =', 'submatrix(M, 0, 0, 0, 1) =', 'rows(M) =', 'cols(M) =',
        'length([1; 2; 3]) =')
    G(S, 'Lineær algebra: det, inverse, transpose, tr (spor), rank, lsolve (løs Mx = b), eigenvals, '
         'eigenvecs, recip (invers af matrix eller 1/x).',
      'det(M) =', 'inverse(M) =', 'transpose([1; 2]) =', 'tr(M) =', 'rank(M) =', 'recip(M) =')
    S.r('lsolve(M, [3; 5]) =', 'eigenvals(M) =', 'eigenvecs(M) =')
    G(S, 'Vektorer: cross (krydsprodukt), dot (prikprodukt, også a·b), norme (længde), sort, reverse, csort/rsort '
         '(sorter matrix efter søjle/række).',
      'cross([1; 0; 0], [0; 1; 0]) =', 'dot([1; 2], [3; 4]) =', 'norme([3; 4]) =', 'sort([3; 1; 2]) =',
      'reverse([1; 2; 3]) =')
    S.r('csort([2, 9; 1, 8], 0) =', 'rsort([2, 1; 9, 8], 0) =')

    # ------------------------------------------------------------------ 7
    S.h('7. Elementære funktioner')
    G(S, 'Trigonometri (radianer; brug deg for grader): sin cos tan cot sec csc og inverse asin acos atan acot. '
         'atan2(x, y) giver vinklen til punktet (x, y) som i Mathcad.',
      'sin(30 deg) =', 'cos(π) =', 'tan(π/4) =', 'cot(1) =', 'sec(1) =', 'csc(1) =')
    S.r('asin(1) =', 'acos(0) =', 'atan(1) =', 'acot(1) =', 'atan2(1, 1) =')
    G(S, 'Hyperbolske funktioner og deres inverse.', 'sinh(1) =', 'cosh(1) =', 'tanh(1) =', 'asinh(1) =',
      'acosh(2) =', 'atanh(0.5) =')
    G(S, 'Eksponential- og logaritmefunktioner: exp, ln, log10, log(x, b).', 'exp(2) =', 'ln(e^3) =',
      'log10(100) =', 'log(81, 3) =')
    G(S, 'Rødder og reciprok: sqrt, cbrt (reel kubikrod), nthroot(n, x), recip.', 'sqrt(16) =', 'cbrt(-8) =',
      'nthroot(5, 32) =', 'recip(4) =')
    G(S, 'Afrunding og heltal: floor, ceil, round(x, n), trunc, mod, sign, abs, max, min.',
      'floor(-2.5) =', 'ceil(-2.5) =', 'round(3.14159, 3) =', 'trunc(2.9) =', 'mod(10, 3) =', 'sign(-2) =')
    S.r('abs(-7) =', 'max(1, 5, 3) =', 'min([4; 9; 2]) =')
    G(S, 'Betingelse: if(betingelse, værdi_hvis_sand, værdi_hvis_falsk).', 'if(3 > 2, "ja", "nej") =')

    # ------------------------------------------------------------------ 8
    S.h('8. Komplekse tal')
    G(S, 'Re, Im, |z|, arg, conj (vises med streg over), csgn (fortegn af realdelen).',
      'z.c := 1 + 1i', 'Re(z.c) =', 'Im(z.c) =', '|z.c| =', 'arg(z.c) = deg', 'conj(z.c) =', 'csgn(z.c) =')

    # ------------------------------------------------------------------ 9
    S.h('9. Ligninger og polynomier')
    G(S, 'solve(f, x) finder alle rødder – også komplekse – af f = 0 (eller en ligning a = b). root(f, x) '
         'bruger x\'s værdi som gæt; root(f, x, a, b) søger i intervallet [a, b]. polyroots(v) finder rødderne '
         'af polynomiet med koefficientvektoren v (laveste grad først).',
      'solve(t^2 - 2, t) =', 'solve(t^2 == 4*t - 5, t) =', 'root(t^3 - t - 1, t, 1, 2) =')
    S.r('t.g := 1', 'root(cos(t.g) - t.g, t.g) =', 'polyroots([2; -3; 1]) =')
    G(S, 'Polynomiedivision: polydiv(p, q, x) → giver [kvotient; rest]; polydiv(vp, vq) med koefficientvektorer.',
      'polydiv(t^3 + 1, t + 1, t) →', 'polydiv([1; 0; 0; 1], [1; 1]) =')

    # ------------------------------------------------------------------ 10
    S.h('10. Differential- og integralregning')
    G(S, 'diff(f, x) og diff(f, x, n) differentierer; pdiff vises som partiel afledt. Med en defineret x giver '
         '= værdien af den afledte i punktet.', 'diff(t^3, t) →', 'diff(sin(t), t, 2) →', 'pdiff(t^2*y, y) →',
      'x.d := 2', 'diff(x.d^3, x.d) =')
    G(S, 'int(f, x, a, b): symbolsk med →, numerisk med = (også uendelige grænser og enheder).',
      'int(t^2, t, 0, 1) →', 'int(exp(-t), t, 0, ∞) =', 'int(5 N, s, 0 m, 2 m) = J')
    G(S, 'Summer og produkter: sum(f, i, a, b), product(f, i, a, b); sum(v) summerer en vektor.',
      'sum(i^2, i, 1, 10) =', 'sum(1/2^k, k, 0, ∞) →', 'product(k, k, 1, 5) =', 'sum([1; 2; 3]) =')
    G(S, 'Grænseværdier: limit(f, x, a) og ensidede limit(f, x, a, "right"/"left").',
      'limit(sin(t)/t, t, 0) →', 'limit(1/t, t, 0, "right") →')

    # ------------------------------------------------------------------ 11
    S.h('11. Komplekse integraler')
    G(S, 'int med komplekse grænser integrerer langs en ret linje. cint(f, z, z0, r) integrerer mod uret '
         'langs cirklen |z − z0| = r (symbolsk via residuer). pathint(f, z, v) integrerer langs polygonen gennem '
         'punkterne i v. residue(f, z, z0) giver residuet.',
      'int(w^2, w, 0, 1 + 1i) =', 'cint(1/w, w, 0, 1) →', 'pathint(w, w, [0; 1; 1i]) =', 'residue(1/(w^2 + 1), w, 1i) →')

    # ------------------------------------------------------------------ 12
    S.h('12. Transformationer')
    G(S, 'Laplace: laplace(f, t, s) og ilaplace/invlaplace(F, s, t). Variablene kan udelades (t og s).',
      'laplace(t*exp(-t)) →', 'ilaplace(1/(s^2 + 1)) →', 'invlaplace(1/(s + 2), s, t) →')
    G(S, 'Fourier (Mathcad-konvention F(ω) = ∫f(t)e^(−iωt)dt): fourier(f, t, ω), ifourier/invfourier(F, ω, t).',
      'fourier(exp(-t^2), t, ω) →', 'ifourier(sqrt(π)*exp(-ω^2/4), ω, t) →', 'invfourier(2/(ω^2 + 1), ω, t) →')
    G(S, 'z-transformation: ztrans(f, n, z), iztrans/invztrans(F, z, n).',
      'ztrans(2^n, n, z) →', 'iztrans(z/(z - 3), z, n) →', 'invztrans(z/(z - 1)^2, z, n) →')
    G(S, 'Trin- og impulsfunktioner: Heaviside(x) (= Φ(x), Mathcads trinfunktion), Dirac(x), Kronecker(m, n).',
      'Heaviside(2) =', 'Φ(-1) =', 'Kronecker(1, 1) =', 'laplace(Dirac(t), t, s) →')

    # ------------------------------------------------------------------ 13
    S.h('13. FFT og signalbehandling')
    G(S, 'Mathcad-konventioner: fft/ifft (reelle data, faktor 1/√n, halvt spektrum), FFT/IFFT (faktor 1/n), '
         'cfft/icfft og CFFT/ICFFT (komplekse vektorer/matricer, fuldt spektrum), npfft/npifft (numpy-konvention).',
      'u.f := [1; 0; -1; 0; 1; 0; -1; 0]', 'fft(u.f) =', 'ifft(fft(u.f))[2] =', 'FFT(u.f)[2] =',
      'IFFT(FFT(u.f))[0] =')
    S.r('cfft(u.f)[2] =', 'Re(icfft(cfft(u.f))[2]) =', 'CFFT(u.f)[2] =', 'Re(ICFFT(CFFT(u.f))[0]) =',
        'npfft(u.f)[2] =', 'Re(npifft(npfft(u.f))[0]) =')

    # ------------------------------------------------------------------ 14
    S.h('14. Analoge og digitale filtre')
    G(S, 'butterworth(fc, fs, Ac, As) og chebyshev(fc, fs, Ac, As): fc = pasbåndskant [Hz] med dæmpning Ac [dB], '
         'fs = stopbåndskant [Hz] med mindst As [dB]. fs > fc giver lavpas, fs < fc højpas. Resultatet er '
         'matricen [b, a]; række k er koefficienten til s^k (s i rad/s). Med "sos" som 5. argument: én række '
         '[b0 b1 b2 a0 a1 a2] pr. 2. ordens sektion. filterorder giver ordenen.',
      'B.f := butterworth(1000, 2000, 3, 30)', 'filterorder("butter", 1000, 2000, 3, 30) =',
      'C.f := chebyshev(1000, 2000, 3, 30)')
    S.r('B.f =', 'chebyshev(1000, 2000, 3, 30, "sos") =')
    G(S, 'tf(M, s) → viser H(s); freqs(M, f) giver H(j2πf); bilinear(M, Fs) giver et digitalt filter '
         '(række k = koefficient til z^−k); freqz(D, f, Fs) giver dets respons.',
      'tf(C.f, s) →', '|freqs(B.f, 1000)| =', 'D.f := bilinear(B.f, 44100)', '|freqz(D.f, 1000, 44100)| =')

    # ------------------------------------------------------------------ 15
    S.h('15. Differentialligninger')
    G(S, "odesolve(ligning(er), y, t, t1, t2, betingelser..., [metode]) løser begyndelsesværdiproblemer "
         "(alle betingelser i samme punkt) og randværdiproblemer (betingelser i t1 og t2). Afledte skrives "
         "y'(t), y''(t) ... eller diff(y(t), t). Resultatet er en funktion, der kan evalueres og plottes. "
         'Metoder: "rk45" (standard), "rk23", "dop853", "radau", "bdf", "lsoda" (stive ligninger: radau/bdf). '
         'Odesolve er et synonym.',
      "y.o := odesolve(y''(t) + y(t) = 0, y, t, 0, 10, y(0) = 0, y'(0) = 1)", 'y.o(π/2) =')
    S.r("y.r := Odesolve(y'(t) = -50*(y(t) - sin(t)), y, t, 0, 2, y(0) = 0, \"bdf\")", 'y.r(2) =')
    S.r("y.b := odesolve(y''(x) = 6*x, y, x, 0, 1, y(0) = 0, y(1) = 1)", 'y.b(0.5) =')
    G(S, 'Systemer: ligninger og funktioner som vektorer. Resultatet S(t) er vektoren af løsningerne.',
      "S.o := odesolve([p'(t) = q(t); q'(t) = -p(t)], [p; q], t, 0, 5, p(0) = 1, q(0) = 0)", 'S.o(π) =')
    G(S, 'Symbolsk løsning med dsolve(ligning, y, t, betingelser...) →.',
      "dsolve(y''(t) - y(t) = 0, y, t, y(0) = 1, y'(0) = 0) →", "dsolve(y'(t) = t*y(t), y, t) →")
    G(S, 'Mathcad-løsere med 1. ordens system D(x, Y) og signaturen (y0, x1, x2, punkter, D): rkfixed '
         '(RK4, fast skridt), Rkadapt (adaptiv), Bulstoer (høj præcision), Radau, Stiffb og Stiffr (stive, '
         'Jacobi-argumentet beregnes automatisk), AdamsBDF og BDF. Resultatet er matricen [x, y0, y1, ...].',
      'D.o(x, Y) := [Y[1]; -Y[0]]', 'rkfixed([0; 1], 0, π, 2, D.o) =')
    S.r('Rkadapt([0; 1], 0, π, 2, D.o)[2, 1] =', 'Bulstoer([0; 1], 0, π, 2, D.o)[2, 1] =',
        'Radau([0; 1], 0, π, 2, D.o)[2, 1] =')
    S.r('Stiffb([0; 1], 0, π, 2, D.o)[2, 1] =', 'Stiffr([0; 1], 0, π, 2, D.o)[2, 1] =',
        'AdamsBDF([0; 1], 0, π, 2, D.o)[2, 1] =', 'BDF([0; 1], 0, π, 2, D.o)[2, 1] =')
    G(S, 'Partielle differentialligninger i én rumvariabel med pdesolve (linjemetoden), 1. eller 2. orden i tid: '
         'pdesolve(ligning, u, x, t, x1, x2, t1, t2, u(x, t1) = ..., [diff(u(x, t1), t) = ...], randbetingelser '
         'u(x1, t) = ... eller diff(u(x1, t), x) = ...). Resultatet er funktionen u(x, t).',
      'u.p := pdesolve(diff(u(x, t), t) = diff(u(x, t), x, 2), u, x, t, 0, 1, 0, 0.1, u(x, 0) = sin(π*x), u(0, t) = 0, u(1, t) = 0)')
    S.r('u.p(0.5, 0.1) =', 'exp(-π^2*0.1) =')
    G(S, 'Poissons ligning på et gitter (Mathcad): multigrid(M, ncycle) løser ∇²u = M på enhedskvadratet '
         'med u = 0 på randen; relax(a, b, c, d, e, f, u, rjac) løser den generelle 5-punkts differensligning.',
      'k.m(i, j) := -1', 'max(multigrid(matrix(9, 9, k.m), 2)) =',
      'o.m(i, j) := 1', 'e.m(i, j) := -4', 'u.m(i, j) := if(j = 4, 1, 0)')
    S.r('relax(matrix(5, 5, o.m), matrix(5, 5, o.m), matrix(5, 5, o.m), matrix(5, 5, o.m), matrix(5, 5, e.m), zeros(5, 5), matrix(5, 5, u.m), 0.9)[2, 2] =')

    # ------------------------------------------------------------------ 16
    S.h('16. Statistik')
    G(S, 'Beskrivende statistik: mean, median, mode, gmean, hmean, var og stdev (population), Var og Stdev '
         '(stikprøve), skew, kurt, percentile/quantile, range, cumsum, corr, cvar.',
      'D.s := [2; 4; 4; 4; 5; 5; 7; 9]', 'mean(D.s) =', 'median(D.s) =', 'mode(D.s) =', 'gmean(D.s) =', 'hmean(D.s) =')
    S.r('var(D.s) =', 'Var(D.s) =', 'stdev(D.s) =', 'Stdev(D.s) =', 'skew(D.s) =', 'kurt(D.s) =')
    S.r('percentile(D.s, 0.25) =', 'quantile(D.s, 0.75) =', 'range(D.s) =', 'cumsum([1; 2; 3]) =',
        'corr(D.s, [1; 3; 2; 5; 4; 6; 8; 9]) =', 'cvar(D.s, D.s) =')
    G(S, 'Histogrammer: hist(n eller grænser, data) giver antal; histogram(n, data) giver [midtpunkter, antal].',
      'hist(3, D.s) =', 'histogram(3, D.s) =')
    G(S, 'Kombinatorik: combin(n, k) (binomialkoefficient), permut(n, k), n!.',
      'combin(6, 2) =', 'permut(6, 2) =', '4! =')
    G(S, 'Konfidensinterval og test: tconf(v, α) giver [nedre; øvre] for middelværdien; ttest1(v, μ0), '
         'ttest2(v1, v2) (Welch) og chisqtest(observeret, forventet) giver p-værdier.',
      'tconf(D.s, 0.05) =', 'ttest1(D.s, 4) =', 'ttest2(D.s, [6; 7; 8; 7]) =', 'chisqtest([10; 20], [15; 15]) =')

    # ------------------------------------------------------------------ 17
    S.h('17. Sandsynlighedsfordelinger')
    S.t('For hver fordeling findes fire funktioner: d… = tæthed (sandsynlighed for diskrete), p… = '
        'fordelingsfunktion P(X ≤ x), q… = fraktil (invers af p…) og r…(m, …) = m tilfældige tal. '
        'seed(n) sætter startværdien for tilfældige tal; rnd(x) giver ét tal mellem 0 og x; rand(m, n) en '
        'matrix med tal mellem 0 og 1.')
    S.r('seed(1)', 'rnd(1) < 1 =', 'rows(rand(2, 3)) =')
    dists = [('norm', 'normal(μ, σ)', '0, 0, 1', '0.975, 0, 1', '0, 1'),
             ('lnorm', 'lognormal(μ, σ)', '1, 0, 1', '0.5, 0, 1', '0, 1'),
             ('unif', 'ligefordeling(a, b)', '0.5, 0, 1', '0.5, 0, 1', '0, 1'),
             ('exp', 'eksponential(r)', '1, 1', '0.5, 1', '1'),
             ('t', 't(d)', '0, 10', '0.975, 10', '10'),
             ('chisq', 'χ²(d)', '1, 2', '0.95, 2', '2'),
             ('F', 'F(d1, d2)', '1, 5, 5', '0.95, 5, 5', '5, 5'),
             ('gamma', 'gamma(s)', '1, 2', '0.5, 2', '2'),
             ('beta', 'beta(s1, s2)', '0.5, 2, 2', '0.5, 2, 2', '2, 2'),
             ('weibull', 'Weibull(s)', '1, 1.5', '0.5, 1.5', '1.5'),
             ('logis', 'logistisk(l, s)', '0, 0, 1', '0.5, 0, 1', '0, 1'),
             ('cauchy', 'Cauchy(l, s)', '0, 0, 1', '0.5, 0, 1', '0, 1'),
             ('binom', 'binomial(n, p)', '2, 4, 0.5', '0.5, 4, 0.5', '4, 0.5'),
             ('pois', 'Poisson(λ)', '1, 2', '0.5, 2', '2'),
             ('geom', 'geometrisk(p)', '1, 0.5', '0.5, 0.5', '0.5'),
             ('nbinom', 'negativ binomial(n, p)', '1, 2, 0.5', '0.5, 2, 0.5', '2, 0.5'),
             ('hypergeom', 'hypergeometrisk(a, b, n)', '1, 3, 5, 2', '0.5, 3, 5, 2', '3, 5, 2')]
    for nm, desc, da, qa, ra in dists:
        S.t(desc)
        S.r(f'd{nm}({da}) =', f'p{nm}({da}) =', f'q{nm}({qa}) =', f'length(r{nm}(5, {ra})) =')

    # ------------------------------------------------------------------ 18
    S.h('18. Regression, kurvetilpasning og interpolation')
    S.r('X.r := [1; 2; 3; 4; 5]', 'Y.r := [1.9; 4.2; 5.8; 8.1; 9.9]')
    G(S, 'Lineær regression: slope, intercept, line ([skæring; hældning]), stderr, rsquared (R²).',
      'slope(X.r, Y.r) =', 'intercept(X.r, Y.r) =', 'line(X.r, Y.r) =', 'stderr(X.r, Y.r) =', 'rsquared(X.r, Y.r) =')
    G(S, 'Polynomier: regress/polyfit(vx, vy, k) giver koefficienterne (laveste grad først), polyval(c, x) '
         'evaluerer. linfit(vx, vy, F) tilpasser en linearkombination af funktionerne i vektoren F(x).',
      'c.r := regress(X.r, Y.r, 2)', 'polyfit(X.r, Y.r, 1) =', 'polyval(c.r, 2.5) =', 'F.l(x) := [1; x]',
      'linfit(X.r, Y.r, F.l) =')
    G(S, 'Ikke-lineære modeller (valgfri gætvektor): expfit a·e^(bx)+c, lnfit a·ln(x)+b, logfit a·ln(x+b)+c, '
         'pwrfit a·x^b+c, sinfit a·sin(x+b)+c, lgsfit a/(1+b·e^(−cx)); genfit(vx, vy, gæt, F) med F(x, p).',
      'expfit(X.r, [2.7; 7.4; 20; 55; 148]) =', 'lnfit(X.r, [0; 0.7; 1.1; 1.4; 1.6]) =',
      'logfit(X.r, [0.7; 1.1; 1.4; 1.6; 1.8], [1; 1; 0]) =')
    S.r('pwrfit(X.r, [1; 4; 9; 16; 25], [1; 2; 0]) =', 'sinfit(X.r, [0.8; 0.9; 0.1; -0.8; -1], [1; 0; 0]) =',
        'lgsfit(X.r, [1; 3; 6; 8; 9], [10; 20; 1]) =')
    S.r('M.g(x, p) := p[0]*x^p[1]', 'genfit(X.r, [2; 8; 18; 32; 50], [1; 1], M.g) =')
    G(S, 'Interpolation: linterp(vx, vy, x) lineært; lspline/pspline/cspline(vx, vy) giver andenafledte til '
         'kubiske splines (lineære/parabolske/kubiske endebetingelser), som bruges med interp(vs, vx, vy, x). '
         'interp accepterer også koefficienter fra regress.',
      'linterp(X.r, Y.r, 2.5) =', 'interp(cspline(X.r, Y.r), X.r, Y.r, 2.5) =', 'interp(lspline(X.r, Y.r), X.r, Y.r, 2.5) =')
    S.r('interp(pspline(X.r, Y.r), X.r, Y.r, 2.5) =', 'interp(c.r, X.r, Y.r, 2.5) =')
    G(S, 'Udglatning og prediktion: ksmooth(vx, vy, b) (Gauss-kerne), medsmooth(vy, n) (median, ulige n), '
         'predict(v, m, n) (n nye værdier ud fra en lineær model af de m seneste).',
      'ksmooth(X.r, Y.r, 2)[2] =', 'medsmooth([1; 9; 2; 3; 8], 3) =', 'predict([1; 2; 4; 8; 16; 32], 2, 2) =')

    # ------------------------------------------------------------------ 19
    S.h('19. Specialfunktioner')
    G(S, 'Gamma(x) = Γ(x) = gamma(x), Beta(a, b), fejlfunktionerne erf og erfc.',
      'Gamma(5) =', 'Γ(0.5) =', 'gamma(3) =', 'Beta(2, 2) =', 'erf(0.5) =', 'erfc(0.5) =')
    G(S, 'Bessel-funktioner (Mathcad-navne): J0, J1, Jn(m, x), Y0, Y1, Yn(m, x) og de modificerede I0, I1, '
         'In(m, x), K0, K1, Kn(m, x).', 'J0(2) =', 'J1(2) =', 'Jn(3, 2) =', 'Y0(2) =', 'Y1(2) =', 'Yn(3, 2) =')
    S.r('I0(2) =', 'I1(2) =', 'In(3, 2) =', 'K0(2) =', 'K1(2) =', 'Kn(3, 2) =')

    # ------------------------------------------------------------------ 20
    S.h('20. Grafer')
    S.t('Indsæt grafer fra menuen Indsæt → Graf, paletten Grafer eller Ctrl+2. Dobbeltklik på en graf for at '
        'ændre type, udtryk, variabel, interval, stil (linje, punkter, trappe, stolper, søjler, flade), '
        'logaritmiske akser, aksegrænser, gitter, forklaring og størrelse. Er variablen en områdevariabel, '
        'bruges dens værdier. Et X-udtryk giver parametriske kurver eller vektor mod vektor.')
    S.pp(('xy', dict(ys=['sin(x)', 'cos(x)'], title='X-Y-graf', width=225, height=190)),
         ('polar', dict(ys=['sin(2*θ)'], title='Polargraf', width=215, height=190)),
         ('complex', dict(title='Kompleks plan', width=215, height=190)))
    S.pp(('nyquist', dict(title='Nyquist-diagram', width=225, height=200)),
         ('bode', dict(title='Bode-diagram', width=225, height=200)),
         ('smith', dict(title='Smith-kort (impedans Z)', width=215, height=200)))
    S.pp(('surface', dict(title='3D-overflade', width=225, height=210)),
         ('contour', dict(title='Konturplot', width=225, height=210)),
         ('curve3d', dict(title='3D-kurve', width=215, height=210)))
    S.pp(('vector', dict(title='Vektorfelt', width=225, height=210)),
         ('bar', dict(title='Søjlediagram', width=225, height=210)),
         ('hist', dict(ys=['rnorm(300, 0, 1)'], title='Histogram', width=215, height=210)))

    # ------------------------------------------------------------------ 21
    S.h('21. Programmer, solve-blokke og strenge')
    G(S, 'program(...) er en programblok (Mathcads lodrette streg, SMath line). Sætningerne udføres i '
         'rækkefølge; lokale tildelinger skrives med := og lækker ikke ud af en definition. Værdien er den '
         'sidste sætnings. if(betingelse, værdi) uden else og otherwise(værdi) danner en if-kæde.',
      'sg(x) := program(if(x < 0, -1), if(x > 0, 1), otherwise(0))', 'sg(-4) =', 'sg(0) =')
    G(S, 'Løkker: for(i, område eller vektor, krop), while(betingelse, krop). break og continue styrer '
         'løkken, return(x) afslutter programmet. Flere sætninger i en krop samles i program(...).',
      'sk(n) := program(s := 0, for(k, 1 .. n, s := s + k), s)', 'sk(100) =',
      'gcd2(a, b) := program(while(b != 0, program(t := b, b := mod(a, b), a := t)), a)', 'gcd2(84, 36) =')
    G(S, 'break/continue og return. Vektorer kan bygges element for element i en løkke.',
      'fb(n) := program(s := 0, for(k, 1 .. 100, program(if(k > n, break), s := s + k)), s)', 'fb(4) =',
      'kv(n) := program(for(i, 0 .. n - 1, w[i] := i^2), w)', 'kv(4) =')
    G(S, 'onerror(alternativ, udtryk) giver alternativet, hvis udtrykket fejler. Logik: and, or, xor, not '
         'og kædede uligheder som 0 <= x <= 1.',
      'fe(x) := onerror(-1, 1/x)', 'fe(0) =', 'ret(x) := program(if(x > 1, return(100)), 2*x)', 'ret(5) =')
    S.r('and(1, 0) =', 'or(1, 0) =', 'xor(1, 1) =', 'not(0) =', '2 <= 3 <= 4 =')
    G(S, 'Solve-blok: Given efterfulgt af ligninger (==) og uligheder; Find(x, y) løser med gættene som '
         'startværdier. Minerr giver mindste kvadraters løsning, Maximize/Minimize(f, x) optimerer f.')
    S.r('xs := 1', 'ys := 1')
    S.m('Given')
    S.r('xs^2 + ys^2 == 4', 'xs - ys == 0')
    S.r('sol := Find(xs, ys)', 'sol =')
    S.r('ws := 1', 'Given', 'ws >= 0')
    S.r('fw(ws) := 5 - (ws - 2)^2', 'Maximize(fw, ws) =')
    S.r('fq(w) := (w - 1)^2', 'wm := 5', 'Given', 'wm >= 3', 'Minimize(fq, wm) =')
    S.r('xm := 1', 'Given', 'xm^2 == -1')
    S.r('Minerr(xm) =')
    G(S, 'Odesolve i en solve-blok (Mathcad-form): differentialligning og begyndelsesbetingelse efter Given. '
         'Resultatet er en funktion.')
    S.m('Given')
    S.r("y'(t) == -2*y(t)", 'y(0) == 1')
    S.r('y := Odesolve(t, 3)', 'y(0.5) =', 'exp(-1) =')
    G(S, 'Strenge: concat, strlen, substr(s, start, antal), num2str, str2num, error(tekst) og testene '
         'IsString, IsScalar, IsArray. Matricer kan indeholde strenge. eval(x) beregner x numerisk (SMath).',
      'concat("Py", "Math") =', 'strlen("abc") =', 'substr("PyMathPad", 2, 4) =', 'num2str(42) =')
    S.r('str2num("2.5") * 2 =', 'eval(2/3) =', 'IsString("a") =', 'IsScalar(5) =', 'IsArray([1; 2]) =')
    S.r('fx(x) := if(x < 0, error("x skal være positiv"), sqrt(x))', 'fx(9) =')
    G(S, 'Søjle og række af en matrix: col(M, j) og row(M, i). Sortering: csort(M, j) og rsort(M, i). '
         'Flere variable på én gang: [a; b] := vektor.',
      'Ms := [3, 1; 1, 2; 2, 0]', 'col(Ms, 0) =', 'row(Ms, 1) =', 'csort(Ms, 0) =', 'rsort(Ms, 0) =')
    S.r('[pa; pb] := [5; 7]', 'pa + pb =')

    # ------------------------------------------------------------------ 22
    S.h('22. Filformater og begrænsninger')
    S.t('PyMathPad gemmer i sit eget format .mpad og kan læse og skrive SMath Studio (.sm) og Mathcad 15 '
        '(.xmcd). Mathcad Prime (.mcdx) kan læses. Grafer gemmes med alle indstillinger i .sm- og .xmcd-filerne '
        '(SMath viser dem som 2D/3D-grafer, Mathcad som en tekstnote). Funktioner, der kun findes i PyMathPad '
        '(fx odesolve med betingelser som argumenter, pdesolve og filterdesign), beregnes ikke af SMath eller '
        'Mathcad selv. Programmer og solve-blokke læses og skrives i begge formater. Grafer og billeder i '
        'Mathcad-filer importeres ikke, og deaktiverede Mathcad-formler vises som tekst.')
    return S


if __name__ == '__main__':
    import os
    from mathpad.engine import ALL_FUNCS
    s = sheet()
    doc, errs = s.build(os.path.dirname(os.path.abspath(__file__)), 'Hjaelp')
    texts = ' '.join(r.text for r in doc.regions if r.kind == 'math')
    missing = [f for f in ALL_FUNCS if f + '(' not in texts]
    print('Funktioner uden eksempel i hjælpefilen:', missing or 'ingen')
