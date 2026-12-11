from sheetbuilder import Sheet

DISTS = [
    ('norm', 'Normalfordeling N(μ, σ)', '1.2, 0, 1', '0.9, 0, 1', '0, 1'),
    ('lnorm', 'Lognormal (μ, σ for ln X)', '1.5, 0, 0.5', '0.5, 0, 0.5', '0, 0.5'),
    ('unif', 'Ligefordeling på [a, b]', '0.3, 0, 2', '0.25, 0, 2', '0, 2'),
    ('exp', 'Eksponentialfordeling (rate r)', '1, 2', '0.5, 2', '2'),
    ('t', "Students t (d frihedsgrader)", '1, 5', '0.975, 5', '5'),
    ('chisq', 'χ²-fordeling (d frihedsgrader)', '2, 3', '0.95, 3', '3'),
    ('F', 'F-fordeling (d1, d2)', '1, 4, 10', '0.95, 4, 10', '4, 10'),
    ('gamma', 'Gammafordeling (form s)', '2, 3', '0.5, 3', '3'),
    ('beta', 'Betafordeling (s1, s2)', '0.3, 2, 5', '0.5, 2, 5', '2, 5'),
    ('weibull', 'Weibull (form s)', '1, 2', '0.5, 2', '2'),
    ('logis', 'Logistisk (l, s)', '0, 0, 1', '0.9, 0, 1', '0, 1'),
    ('cauchy', 'Cauchy (l, s)', '0, 0, 1', '0.75, 0, 1', '0, 1'),
    ('binom', 'Binomial (n, p)', '3, 10, 0.4', '0.5, 10, 0.4', '10, 0.4'),
    ('pois', 'Poisson (λ)', '2, 3', '0.5, 3', '3'),
    ('geom', 'Geometrisk (p) – fiaskoer før 1. succes', '2, 0.3', '0.5, 0.3', '0.3'),
    ('nbinom', 'Negativ binomial (n, p)', '2, 3, 0.5', '0.5, 3, 0.5', '3, 0.5'),
    ('hypergeom', 'Hypergeometrisk (a hvide, b sorte, n trukket)', '1, 5, 10, 4', '0.5, 5, 10, 4', '5, 10, 4'),
]


def sheet():
    S = Sheet('Statistik og sandsynlighedsregning',
              'Beskrivende statistik, alle sandsynlighedsfordelinger (tæthed d…, fordelingsfunktion p…, '
              'fraktil q… og tilfældige tal r…), kombinatorik, konfidensintervaller og test, lineær og '
              'ikke-lineær regression, splines, udglatning og prediktion.')

    S.h('1. Datasæt: trykstyrke af 20 betonprøver [MPa]')
    S.m('d := [31.2; 29.8; 33.5; 30.1; 32.7; 28.9; 31.9; 30.6; 34.2; 29.5; 31.1; 32.3; 30.0; 33.1; 31.7; 29.2; 32.8; 30.9; 31.4; 31.1]')
    S.r('length(d) =', 'sum(d) =', 'max(d) =', 'min(d) =', 'range(d) =')
    S.r('mean(d) =', 'median(d) =', 'mode(d) =', 'gmean(d) =', 'hmean(d) =')
    S.r('var(d) =', 'Var(d) =', 'stdev(d) =', 'Stdev(d) =')
    S.r('skew(d) =', 'kurt(d) =', 'percentile(d, 0.05) =', 'quantile(d, 0.95) =')
    S.r('sort(d)[0] =', 'reverse(sort(d))[0] =', 'cumsum(d)[19] =')
    S.r('hist(5, d) =', 'histogram(5, d) =')
    S.pp(('hist', dict(ys=['d'], bins=7, title='Histogram over trykstyrke', xlabel='MPa', width=340, height=220)),
         ('xy', dict(ys=['dnorm(x, mean(d), Stdev(d))'], x='x', xmin='27', xmax='36', style='area',
                     title='Tilpasset normalfordeling', width=340, height=220)))

    S.h('2. Konfidensinterval og hypotesetest')
    S.r('tconf(d, 0.05) =', 'ttest1(d, 30) =')
    S.r('d2 := [30.1; 31.0; 29.4; 30.8; 29.9; 30.2; 31.3; 29.7]', 'ttest2(d, d2) =')
    S.t('Karakteristisk styrke (5 %-fraktil, normalfordelt): f.k = μ − 1,645·s:')
    S.r('f.k := mean(d) + qnorm(0.05, 0, 1)*Stdev(d)', 'f.k =')
    S.r('obs := [18; 22; 20; 40]', 'forv := [25; 25; 25; 25]', 'chisqtest(obs, forv) =')

    S.h('3. Alle fordelinger: tæthed, fordelingsfunktion, fraktil og tilfældige tal')
    S.t('Navngivning som i Mathcad: dnorm(x, μ, σ), pnorm(x, μ, σ), qnorm(p, μ, σ), rnorm(m, μ, σ) osv. '
        'seed(n) gør tilfældige tal reproducerbare.')
    S.m('seed(42)')
    for name, desc, dargs, qargs, rargs in DISTS:
        S.t(desc)
        S.r(f'd{name}({dargs}) =', f'p{name}({dargs}) =', f'q{name}({qargs}) =',
            f'mean(r{name}(2000, {rargs})) =')
    S.pp(('xy', dict(ys=['dnorm(x, 0, 1)', 'dt(x, 2)', 'dlogis(x, 0, 0.6)', 'dcauchy(x, 0, 1)'], x='x', xmin='-5',
                     xmax='5', title='Tætheder: normal, t, logistisk, Cauchy', width=340, height=230)),
         ('xy', dict(ys=['pnorm(x, 0, 1)', 'pt(x, 2)', 'pexp(x, 1)', 'pchisq(x, 3)'], x='x', xmin='-4', xmax='8',
                     title='Fordelingsfunktioner', width=340, height=230)))
    S.r('k := 0 .. 15')
    S.pp(('bar', dict(ys=['dbinom(k, 15, 0.3)'], x='k', title='Binomial(15; 0,3)', width=340, height=210)),
         ('bar', dict(ys=['dpois(k, 4)'], x='k', title='Poisson(4)', width=340, height=210)))

    S.h('4. Kombinatorik')
    S.r('combin(10, 3) =', 'permut(10, 3) =', '6! =', 'Gamma(5.5) =')
    S.t('Sandsynlighed for præcis 2 seksere i 5 kast med en terning:')
    S.r('combin(5, 2)*(1/6)^2*(5/6)^3 =', 'dbinom(2, 5, 1/6) =')

    S.h('5. Monte Carlo-estimat af π')
    S.r('seed(7)', 'n.mc := 4000', 'U.x := runif(n.mc, 0, 1)', 'U.y := runif(n.mc, 0, 1)')
    S.r('j := 0 .. n.mc - 1', 'inde[j] := if(U.x[j]^2 + U.y[j]^2 < 1, 1, 0)', 'π.mc := 4*mean(inde)', 'π.mc =')
    S.r('rnd(10) < 10 =', 'rows(rand(3, 2)) =')

    S.h('6. Lineær regression')
    S.r('x := [1; 2; 3; 4; 5; 6; 7; 8]', 'y := [2.3; 4.1; 6.2; 7.8; 10.3; 11.9; 14.2; 15.8]')
    S.r('slope(x, y) =', 'intercept(x, y) =', 'line(x, y) =', 'stderr(x, y) =')
    S.r('corr(x, y) =', 'rsquared(x, y) =', 'cvar(x, y) =')
    S.p('xy', xs=['x', 't'], ys=['y', 'intercept(x, y) + slope(x, y)*t'], x='t', xmin='0', xmax='9', style='linepoints',
        title='Data og regressionslinje', width=420, height=220)

    S.h('7. Polynomiel og generel regression')
    S.r('y2 := [1.2; 3.9; 9.1; 16.2; 24.8; 36.1; 49.3; 63.8]')
    S.r('c.p := regress(x, y2, 2)', 'c.p =', 'polyfit(x, y2, 2) =', 'polyval(c.p, 4.5) =', 'interp(c.p, x, y2, 4.5) =')
    S.r('rsquared(x, y2, c.p) =')
    S.r('f.b(t) := [1; t; t^2]', 'linfit(x, y2, f.b) =')
    S.r('y.e := [2.7; 7.3; 20.2; 54.5; 148.6; 403.1; 1097.2; 2981.5]', 'expfit(x, y.e) =')
    S.r('y.ln := [0.1; 1.5; 2.3; 2.8; 3.2; 3.6; 3.9; 4.2]', 'lnfit(x, y.ln) =', 'logfit(x, y.ln, [2; 0.1; 0]) =')
    S.r('y.pw := [3.1; 11.9; 27.2; 47.8; 75.3; 107.9; 147.2; 191.8]', 'pwrfit(x, y.pw, [3; 2; 0]) =')
    S.r('y.s := [1.8; 1.9; 1.1; -0.1; -1.0; -1.3; -0.6; 0.6]', 'sinfit(x, y.s, [1.5; 0; 0.3]) =')
    S.r('y.g := [1.0; 2.6; 6.1; 12.1; 17.9; 21.4; 23.0; 23.6]', 'lgsfit(x, y.g, [24; 50; 1]) =')
    S.r('M(t, p) := p[0]*t/(p[1] + t)', 'genfit(x, [1.6; 2.5; 3.0; 3.3; 3.6; 3.7; 3.8; 3.9], [4; 1], M) =')

    S.h('8. Interpolation, splines, udglatning og prediktion')
    S.r('v.x := [0; 1; 2; 3; 4; 5]', 'v.y := [0; 0.8; 0.9; 0.1; -0.8; -1.0]')
    S.r('v.s := cspline(v.x, v.y)', 'interp(v.s, v.x, v.y, 2.5) =', 'linterp(v.x, v.y, 2.5) =')
    S.r('interp(lspline(v.x, v.y), v.x, v.y, 2.5) =', 'interp(pspline(v.x, v.y), v.x, v.y, 2.5) =')
    S.p('xy', xs=['v.x', 't', 't'], ys=['v.y', 'interp(v.s, v.x, v.y, t)', 'linterp(v.x, v.y, t)'], x='t', xmin='0',
        xmax='5', npts=120, style='linepoints', title='Kubisk spline (blå) og lineær interpolation (grøn)', width=440,
        height=220)
    S.r('seed(3)', 'n.s := 0 .. 59', 't.s[n.s] := n.s/6', 's.n[n.s] := sin(t.s[n.s]) + rnorm(1, 0, 0.25)[0]')
    S.r('s.k := ksmooth(t.s, s.n, 1.5)', 's.m := medsmooth(s.n, 5)')
    S.p('xy', xs=['t.s', 't.s', 't.s'], ys=['s.n', 's.k', 's.m'], style='line',
        title='Støjfyldt signal, ksmooth (blå) og medsmooth (grøn)', width=440, height=220)
    S.r('predict([1; 2; 3; 4; 5; 6; 7; 8], 2, 3) =')
    S.r('csort([3, 9; 1, 7; 2, 8], 0) =', 'rsort([3, 1, 2; 9, 7, 8], 0) =')
    return S


if __name__ == '__main__':
    import os
    sheet().build(os.path.dirname(os.path.abspath(__file__)), 'Statistik')
