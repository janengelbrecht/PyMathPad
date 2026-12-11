"""FFT, transformationer, filterdesign, komplekse integraler, Mathcad-ODE-løsere og specialfunktioner.
Referenceværdierne er beregnet uafhængigt med numpy/scipy eller lukkede udtryk.

    python tests/t_mcfuncs.py
"""
import sys
from _check import check, Sym, Approx

CASES = [
    # FFT – Mathcad: fft = 1/√n·Σ v·e^(+2πijk/n), halvt spektrum; FFT = 1/n·Σ v·e^(−2πijk/n)
    ('v := [1; 2; 0; -1; 3; 1; 0; 2]', None),
    ('fft(v) =', '[2.828427124746; 0.292893218813 - 0.5i; 1.414213562373 + 0.707106781187i;'
                 ' -1.707106781187 - 0.5i; 0]'),
    ('ifft(fft(v)) =', 'v'),
    ('FFT(v) =', '[1; 0.103553390593 + 0.176776695297i; 0.5 - 0.25i; -0.603553390593 + 0.176776695297i; 0]'),
    ('IFFT(FFT(v)) =', 'v'),
    ('icfft(cfft(v)) =', 'v'),
    ('length(cfft(v)) =', '8'),
    ('ICFFT(CFFT([1, 2; 3, 4])) =', '[1, 2; 3, 4]'),
    # Laplace, Fourier, z
    ('laplace(exp(-a*t)*sin(w*t), t, s) →', Sym('w/((s + a)**2 + w**2)')),
    ('laplace(t^2) →', Sym('2/s**3')),
    ('ilaplace(1/(s*(s + 1))) →', Sym('1 - exp(-t)')),
    ('invlaplace(1/(s^2 + 4), s, t) →', Sym('sin(2*t)/2')),
    ('fourier(exp(-t^2), t, ω) →', Sym('sqrt(pi)*exp(-ω**2/4)')),
    ('ifourier(sqrt(π)*exp(-ω^2/4)) →', Sym('exp(-t**2)')),
    ('ztrans(a^n) →', Sym('z/(z - a)')),
    ('iztrans(z/(z - a)) →', Sym('a**n')),
    ('iztrans(z/(z - 1)^2) →', Sym('n')),
    # analoge filtre: −Ac dB ved fc, mindst As dB dæmpning ved fs
    ('B := butterworth(1 kHz, 3 kHz, 1, 40)', None),
    ('filterorder("butter", 1 kHz, 3 kHz, 1, 40) =', '5'),
    ('rows(B) =', '6'),
    ('20*log10(|freqs(B, 1 kHz)|) =', '-1', 1e-6),
    ('20*log10(|freqs(B, 3 kHz)|) =', Approx(lambda v: v.real <= -40, '≤ −40 dB')),
    ('C := chebyshev(1000, 2000, 0.5, 40)', None),
    ('filterorder("cheby", 1000, 2000, 0.5, 40) =', '5'),
    ('20*log10(|freqs(C, 1000)|) =', '-0.5', 1e-6),
    ('20*log10(|freqs(C, 2000)|) =', Approx(lambda v: v.real <= -40, '≤ −40 dB')),
    ('S := chebyshev(1000, 2000, 0.5, 40, "sos")', None),
    ('cols(S) =', '6'),
    ('20*log10(|freqs(S, 1000)|) =', '-0.5', 1e-6),
    ('|freqs(S, 1234)| =', '|freqs(C, 1234)|', 1e-6),   # sos og tf beskriver samme filter
    ('HP := butterworth(3000, 1000, 1, 40)', None),
    ('20*log10(|freqs(HP, 3000)|) =', '-1', 1e-6),
    ('20*log10(|freqs(HP, 1000)|) =', Approx(lambda v: v.real <= -40, '≤ −40 dB')),
    ('D := bilinear(B, 48000)', None),
    ('20*log10(|freqz(D, 1000, 48000)|) =', '-1', 0.02),  # bilineær forvrængning ved 1/48 af Fs er lille
    ('20*log10(|freqz(D, 0, 48000)|) =', Approx(lambda v: abs(v) < 1e-6, '≈ 0 dB ved DC')),
    ('rows(polyroots(submatrix(B, 0, last(B), 1, 1))) =', '5'),
    # komplekse integraler
    ('int(1/z, z, 1, 1i) =', 'π/2*1i'),
    ('cint(1/z, z, 0, 1) =', '2*π*1i'),
    ('cint(1/z, z, 0, 1) →', Sym('2*pi*I')),
    ('cint(exp(z)/(z^2 + 1), z, 0, 2) =', '2*π*1i*sin(1)'),
    ('cint(exp(z)/(z^2 + 1), z, 1i, 1) =', 'π*exp(1i)'),
    ('cint(z^2, z, 0, 1) =', Approx(lambda v: abs(v) < 1e-9, '≈ 0')),
    ('pathint(conj(z), z, [0; 1; 1 + 1i; 1i; 0]) =', '2i'),
    ('residue(exp(z)/z^3, z, 0) →', Sym('1/2')),
    # Mathcad-ODE-løsere: y'' = −y, y(0) = 0, y'(0) = 1  ⇒  [x, sin x, cos x]
    ('D1(x, y) := [y[1]; -y[0]]', None),
    ('rkfixed([0; 1], 0, π, 4, D1) =', '[0, 0, 1; π/4, sin(π/4), cos(π/4); π/2, 1, 0;'
                                       ' 3*π/4, sin(π/4), -cos(π/4); π, 0, -1]', 5e-3),
    ('D2(x, y) := -y', None),
    ('Rkadapt(1, 0, 1, 2, D2) =', '[0, 1; 0.5, exp(-0.5); 1, exp(-1)]', 1e-5),
    # specialfunktioner
    ('erf(1) =', '0.8427007929497148'),
    ('J0(2.404825557695773) =', Approx(lambda v: abs(v) < 1e-12, '≈ 0 (første nulpunkt)')),
    ('Jn(2, 1) =', '0.1149034849319005'),
    ('Gamma(5) =', '24'),
    ('Gamma(0.5) =', 'sqrt(π)'),
    ('Φ(0) =', '1'),
    ('Φ(-1) =', '0'),
]

if __name__ == '__main__':
    sys.exit(check(CASES, 't_mcfuncs'))
