from sheetbuilder import Sheet


def sheet():
    S = Sheet('Matematik – algebra, analyse, komplekse tal, transformationer og matricer',
              'Ligningsløsning, grænseværdier, differential- og integralregning, komplekse funktioner og '
              'kurveintegraler, Laplace-, Fourier- og z-transformationer, lineær algebra og specialfunktioner.')

    S.h('1. Elementære funktioner')
    S.r('sin(π/6) =', 'cos(π/3) =', 'tan(π/4) =', 'cot(π/4) =', 'sec(0) =', 'csc(π/2) =')
    S.r('asin(0.5) = deg', 'acos(0.5) = deg', 'atan(1) = deg', 'acot(1) = deg', 'atan2(-1, 1) = deg')
    S.r('sinh(1) =', 'cosh(1) =', 'tanh(1) =', 'asinh(1) =', 'acosh(2) =', 'atanh(0.5) =')
    S.r('exp(1) =', 'ln(10) =', 'log10(1000) =', 'log(8, 2) =', 'e^2 =')
    S.r('sqrt(2) =', 'cbrt(-27) =', 'nthroot(4, 81) =', 'recip(8) =', '|-3.5| =', 'abs(-2) =')
    S.r('floor(2.7) =', 'ceil(2.2) =', 'round(2.567, 2) =', 'trunc(-2.7) =', 'mod(17, 5) =', 'sign(-4) =')
    S.r('max(3, 7, 1) =', 'min([4; 2; 8]) =', 'if(2 > 1, 10, 20) =', '5! =')

    S.h('2. Ligninger og polynomier')
    S.r('solve(x^3 - 6*x^2 + 11*x - 6, x) =', 'solve(x^4 + 1, x) =')
    S.r('solve(a*x^2 + b*x + c, x) →')
    S.r('solve(exp(x) == 3*x, x) =', 'root(cos(x) - x, x, 0, 1) =')
    S.r('x := 2', 'root(x^3 - 2*x - 5, x) =')
    S.r('polyroots([-6; 11; -6; 1]) =', 'polydiv(x^3 - 1, x - 1, x) →', 'polydiv([-1; 0; 0; 1], [-1; 1]) =')

    S.h('3. Grænseværdier, differentiation og integration')
    S.r('limit(sin(t)/t, t, 0) →', 'limit((1 + 1/n)^n, n, ∞) →', 'limit(1/t, t, 0, "left") →')
    S.r('diff(sin(t)^2, t) →', 'diff(t^5, t, 3) →', 'pdiff(u^2*v^3, v) →')
    S.r('f(t) := t^3 - 2*t', 'diff(f(t), t) →')
    S.r('int(t^2*exp(-t), t, 0, ∞) →', 'int(exp(-t^2), t, -∞, ∞) →', 'int(1/(1 + t^2), t, 0, 1) =')
    S.r('sum(1/k^2, k, 1, ∞) →', 'sum(k, k, 1, 100) =', 'product(k, k, 1, 6) =', 'product(1 + 1/k^2, k, 1, 50) =')

    S.h('4. Komplekse tal')
    S.r('z := 3 + 4i', 'Re(z) =', 'Im(z) =', '|z| =', 'arg(z) = deg', 'conj(z) =')
    S.r('z^2 =', 'sqrt(z) =', 'exp(1i*π) =', 'ln(-1) =', 'csgn(-2 + 1i) =')
    S.t('Komplekse rødder af enheden vist i den komplekse plan:')
    S.m('ρ := solve(w^7 - 1, w)')
    S.pp(('complex', dict(ys=['ρ', 'exp(1i*t)'], x='t', xmin='0', xmax='2*π', style='linepoints',
                          title='Syvende enhedsrødder', width=300, height=300)),
         ('complex', dict(ys=['(1 + 1i*t)^2', 'exp((0.2 + 1i)*t)'], x='t', xmin='-2', xmax='3',
                          title='Kurver i den komplekse plan', width=360, height=300)))

    S.h('5. Komplekse kurveintegraler og residuer')
    S.t('int med komplekse grænser integrerer langs den rette linje; cint integrerer mod uret rundt om en '
        'cirkel; pathint følger en polygon gennem punkterne i en vektor.')
    S.r('int(1/w, w, 1, 1i) =', 'int(1/w, w, 1, 1i) →')
    S.r('cint(1/w, w, 0, 1) →', 'cint(exp(w)/(w^2 + 1), w, 0, 2) →', 'cint(exp(w)/(w^2 + 1), w, 0, 2) =')
    S.r('cint(w^2, w, 0, 1) =', 'pathint(conj(w), w, [0; 1; 1 + 1i; 1i; 0]) =')
    S.r('residue(exp(w)/w^3, w, 0) →', 'residue(1/(w^2 + 4), w, 2i) →')

    S.h('6. Integraltransformationer')
    S.r('laplace(t^2*exp(-a*t), t, s) →', 'ilaplace((s + 3)/((s + 1)*(s + 2)), s, t) →')
    S.r('invlaplace(1/(s^2 + 2*s + 5), s, t) →', 'laplace(sin(ω.0*t)) →')
    S.r('fourier(exp(-|t|), t, ω) →', 'ifourier(2/(ω^2 + 1), ω, t) →')
    S.r('invfourier(sqrt(π)*exp(-ω^2/4), ω, t) →', 'fourier(exp(-t^2)) →')
    S.r('ztrans(n, n, z) →', 'ztrans(0.5^n) →', 'iztrans(z/(z - 0.5), z, n) →', 'invztrans(z^2/((z - 1)*(z - 2)), z, n) →')
    S.r('Heaviside(0) =', 'Φ(-1) =', 'Kronecker(2, 2) =', 'laplace(Dirac(t - 2), t, s) →')

    S.h('7. Matricer og lineær algebra')
    S.r('A := [4, -2, 1; -2, 4, -2; 1, -2, 4]', 'v := [11; -16; 17]')
    S.r('A^T =', 'transpose(v) =', 'A^-1 =', 'inverse(A)*A =')
    S.r('det(A) =', '|A| =', 'tr(A) =', 'rank(A) =', 'rows(A) =', 'cols(A) =')
    S.r('lsolve(A, v) =', 'eigenvals(A) =', 'eigenvecs(A) =')
    S.r('identity(3) =', 'zeros(2, 3) =', 'g(i, j) := i + j', 'matrix(3, 3, g) =')
    S.r('augment(A, v) =', 'stack(A, [1, 1, 1]) =', 'submatrix(A, 0, 1, 1, 2) =')
    S.r('a := [1; 2; 3]', 'b := [4; 5; 6]', 'cross(a, b) =', 'dot(a, b) =', 'a*b =', 'norme(a) =')
    S.r('length(a) =', 'last(a) =', 'sort([3; 1; 2]) =', 'reverse(a) =', 'A^3 =', 'inverse(A)[0, 0] =')

    S.h('8. Specialfunktioner')
    S.r('Gamma(0.5)^2 =', 'Γ(4) =', 'gamma(5) =', 'Beta(2, 3) =', 'erf(1) =', 'erfc(1) =')
    S.r('J0(1) =', 'J1(1) =', 'Jn(2, 1) =', 'Y0(1) =', 'Y1(1) =', 'Yn(2, 1) =')
    S.r('I0(1) =', 'I1(1) =', 'In(2, 1) =', 'K0(1) =', 'K1(1) =', 'Kn(2, 1) =')
    S.pp(('xy', dict(ys=['J0(x)', 'J1(x)', 'Jn(2, x)', 'Y0(x)'], x='x', xmin='0.1', xmax='15', aymin='-1', aymax='1.1',
                     title='Bessel-funktioner', width=340, height=230)),
         ('xy', dict(ys=['Gamma(x)', 'erf(x)'], x='x', xmin='0.05', xmax='4', aymin='-1', aymax='6',
                     title='Γ(x) og erf(x)', width=340, height=230)))

    S.h('9. Funktioner af to variable: flade, konturer og gradientfelt')
    S.m('F(x, y) := (x^2 + y^2 - 1)^2 + x*y')
    S.r('diff(F(x, y), x) →', 'diff(F(x, y), y) →')
    S.pp(('surface', dict(ys=['F(x, y)'], xmin='-1.5', xmax='1.5', ymin='-1.5', ymax='1.5', npts=40, title='F(x, y)',
                          width=330, height=290)),
         ('contour', dict(ys=['F(x, y)'], xmin='-1.5', xmax='1.5', ymin='-1.5', ymax='1.5', npts=80, title='Niveaukurver',
                          width=360, height=290)))
    S.p('vector', ys=['-(4*x*(x^2 + y^2 - 1) + y)', '-(4*y*(x^2 + y^2 - 1) + x)'], xmin='-1.5', xmax='1.5', ymin='-1.5',
        ymax='1.5', npts=17, title='−∇F (retning mod minimum)', width=330, height=300)
    return S


if __name__ == '__main__':
    import os
    sheet().build(os.path.dirname(os.path.abspath(__file__)), 'Matematik')
