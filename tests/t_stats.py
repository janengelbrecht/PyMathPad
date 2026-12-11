"""Statistik og sandsynlighed. Referenceværdier fra numpy/scipy; Mathcads konventioner hvor de findes
(var = populationsvarians, Var/Stdev = stikprøve, skew/kurt biaskorrigerede, kurt = overskudskurtosis).

    python tests/t_stats.py
"""
import sys
from _check import check, Err

CASES = [
    ('d := [2.1; 2.5; 1.9; 3.2; 2.8; 2.5; 3.0; 2.2]', None),
    ('mean(d) =', '2.525'),
    ('median(d) =', '2.5'),
    ('mode(d) =', '2.5'),
    ('var(d) =', '0.179375'),
    ('Var(d) =', '0.205'),
    ('stdev(d) =', 'sqrt(0.179375)'),
    ('Stdev(d) =', '0.45276925690687087'),
    ('skew(d) =', '0.16468534202102672'),
    ('kurt(d) =', '-1.1423132489164591'),
    ('gmean(d) =', '2.4893622952081116'),
    ('hmean(d) =', '2.4539667202778817'),
    ('percentile(d, 0.9) =', '3.06'),
    ('range(d) =', '1.3'),
    ('cumsum([1; 2; 3]) =', '[1; 3; 6]'),
    ('sum([1; 2; 3]) =', '6'),
    ('hist(3, d) =', '[3; 2; 3]'),
    # fordelinger
    ('dnorm(0, 0, 1) =', '0.3989422804014327'),
    ('pnorm(1.96, 0, 1) =', '0.9750021048517795'),
    ('qnorm(0.975, 0, 1) =', '1.959963984540054'),
    ('qt(0.975, 7) =', '2.364624251592784'),
    ('pchisq(3.84, 1) =', '0.9499564787512949'),
    ('dbinom(3, 10, 0.5) =', '0.1171875'),
    ('pbinom(3, 10, 0.5) =', '0.171875'),
    ('dpois(2, 3) =', '0.22404180765538775'),
    ('pexp(1, 2) =', '1 - exp(-2)'),
    ('qF(0.95, 2, 10) =', '4.1028210151304'),
    ('dweibull(1, 2) =', '2*exp(-1)'),
    ('dhypergeom(1, 5, 10, 3) =', '0.4945054945054945'),
    ('qnorm(1.5, 0, 1) =', Err('mellem 0 og 1')),
    ('seed(1)', None),
    ('r := rnorm(2000, 10, 2)', None),
    ('length(r) =', '2000'),
    ('mean(r) =', '10', 0.02),
    ('Stdev(r) =', '2', 0.05),
    # kombinatorik
    ('combin(10, 3) =', '120'),
    ('permut(10, 3) =', '720'),
    # regression (y ≈ 0,22 + 1,96x)
    ('x := [1; 2; 3; 4; 5]', None),
    ('y := [2.2; 4.1; 6.2; 7.9; 10.1]', None),
    ('slope(x, y) =', '1.96'),
    ('intercept(x, y) =', '0.22'),
    ('line(x, y) =', '[0.22; 1.96]'),
    ('corr(x, y) =', '0.999427813420344'),
    ('rsquared(x, y) =', '0.99885595423817'),
    ('stderr(x, y) =', '0.12110601416389909'),
    ('regress(x, y, 2) =', '[0.32; 1.874285714286; 0.014285714286]'),
    ('c := regress(x, y, 2)', None),
    ('polyval(c, 2.5) =', '5.095'),
    ('interp(c, x, y, 2.5) =', '5.095'),
    ('F.b(t) := [1; t; t^2]', None),
    ('linfit(x, y, F.b) =', '[0.32; 1.874285714286; 0.014285714286]'),
    ('interp(cspline(x, y), x, y, 2.5) =', '5.1859375'),
    ('interp(lspline(x, y), x, y, 2.5) =', '5.177455357142857'),
    ('linterp(x, y, 2.5) =', '5.15'),
    ('G(t, p) := p[0]*exp(p[1]*t)', None),
    ('genfit(x, [2.7; 7.4; 20.1; 54.6; 148.4], [1; 1], G) =', '[1.000960386423; 0.999789416038]', 1e-5),
    # konfidensinterval og test
    ('tconf(d, 0.05) =', '[2.146475428555118; 2.9035245714448816]'),
    ('ttest1(d, 2) =', '0.013493585567599877'),
    ('ttest2(d, d + 0.5) =', Err('')),              # matrix + skalar er bevidst ikke tilladt (som Mathcad)
    ('csort([3, 1; 1, 2; 2, 3], 0) =', '[1, 2; 2, 3; 3, 1]'),
    ('predict([1; 2; 3; 4; 5; 6; 7; 8], 2, 2) =', '[9; 10]', 1e-6),
]

if __name__ == '__main__':
    sys.exit(check(CASES, 't_stats'))
