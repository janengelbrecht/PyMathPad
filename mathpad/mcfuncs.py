"""Mathcad/SMath-lignende ekstrafunktioner: FFT-familien, analoge filtre,
specialfunktioner. Alle tager/returnerer sympy-objekter."""
from __future__ import annotations

import numpy as np
import sympy as sp

from . import units as U


class FuncError(Exception):
    pass


# ------------------------------------------------------------------ hjælpere
def _mag(x):
    if isinstance(x, (sp.Number, int, float, complex, np.number)) or \
            (isinstance(x, sp.Basic) and not x.free_symbols):
        return x                       # hurtig vej: rene tal har ingen enheder at fjerne
    return x.subs({b: 1 for b in U.BASE_SYMS}) if hasattr(x, 'subs') else x


def _num(x, what='Argumentet'):
    """Skalar -> float (SI-størrelse, enheder fjernes)."""
    if isinstance(x, (int, float, np.integer, np.floating)) and not isinstance(x, bool):
        return float(x)                # hurtig vej (bruges fx når grafer vektoriseres)
    if isinstance(x, (sp.Float, sp.Integer, sp.Rational)):
        return float(x)
    if isinstance(x, sp.MatrixBase):
        raise FuncError(f'{what} skal være skalar')
    v = sp.N(_mag(sp.sympify(x)))
    if not v.is_number:
        raise FuncError(f'{what} skal være numerisk')
    c = complex(v)
    if abs(c.imag) > 1e-12 * (1 + abs(c.real)):
        raise FuncError(f'{what} skal være reel')
    return c.real


def _arr(M, what='Argumentet'):
    """sympy-matrix -> numpy-array (kompleks hvis nødvendigt)."""
    if not isinstance(M, sp.MatrixBase):
        raise FuncError(f'{what} skal være en vektor eller matrix')
    try:
        a = np.array(sp.N(_mag(M)).tolist(), dtype=complex)
    except (TypeError, ValueError):
        raise FuncError(f'{what} skal være numerisk')
    return a


def _out(a):
    """numpy-array -> sympy-matrix; reelle tal hvis imaginærdelen er ubetydelig."""
    a = np.atleast_2d(np.asarray(a))
    if np.iscomplexobj(a):
        if np.all(np.abs(a.imag) <= 1e-13 * (1 + np.abs(a.real))):
            a = a.real
    if np.iscomplexobj(a):
        return sp.Matrix(a.shape[0], a.shape[1],
                         lambda i, j: sp.Float(a[i, j].real) + sp.I * sp.Float(a[i, j].imag))
    return sp.Matrix(a.shape[0], a.shape[1], lambda i, j: sp.Float(float(a[i, j])))


def _col(a):
    return _out(np.asarray(a).reshape(-1, 1))


def _is_vec(a):
    return a.ndim == 2 and 1 in a.shape


# ------------------------------------------------------------------- FFT
# Mathcad-konventioner:
#   fft / ifft   : reelle data, 1/sqrt(n), +i i eksponenten, halvt spektrum (n/2+1)
#   FFT / IFFT   : reelle data, 1/n,      -i i eksponenten, halvt spektrum
#   cfft / icfft : komplekse data (vektor eller matrix), 1/sqrt(n), +i, fuldt spektrum
#   CFFT / ICFFT : komplekse data, 1/n, -i, fuldt spektrum
def _real_vec(v, name):
    a = _arr(v)
    if not _is_vec(a):
        raise FuncError(f'{name} kræver en vektor')
    a = a.reshape(-1)
    if np.any(np.abs(a.imag) > 1e-14 * (1 + np.abs(a.real))):
        raise FuncError(f'{name} kræver reelle data – brug c{name}')
    if len(a) < 2 or len(a) % 2:
        raise FuncError(f'{name} kræver et lige antal elementer (helst 2^m)')
    return a.real


def fft(v):
    a = _real_vec(v, 'fft')
    n = len(a)
    return _col((np.fft.ifft(a) * np.sqrt(n))[:n // 2 + 1])


def FFT(v):
    a = _real_vec(v, 'FFT')
    n = len(a)
    return _col((np.fft.fft(a) / n)[:n // 2 + 1])


def _full_spectrum(c, name):
    a = _arr(c)
    if not _is_vec(a):
        raise FuncError(f'{name} kræver en vektor')
    a = a.reshape(-1)
    if len(a) < 2:
        raise FuncError(f'{name} kræver mindst 2 elementer')
    return np.concatenate([a, np.conj(a[-2:0:-1])])


def ifft(c):
    full = _full_spectrum(c, 'ifft')
    return _col((np.fft.fft(full) / np.sqrt(len(full))).real)


def IFFT(c):
    full = _full_spectrum(c, 'IFFT')
    return _col((np.fft.ifft(full) * len(full)).real)


def _cfft_core(A, inverse, mathcad_lower):
    a = _arr(A)
    vec = _is_vec(a)
    shape = a.shape
    if vec:
        a = a.reshape(-1)
    n = a.size
    if mathcad_lower:            # 1/sqrt(n), +i fremad
        r = np.fft.fftn(a) / np.sqrt(n) if inverse else np.fft.ifftn(a) * np.sqrt(n)
    else:                        # 1/n, -i fremad
        r = np.fft.ifftn(a) * n if inverse else np.fft.fftn(a) / n
    return _out(r.reshape(shape))


def cfft(A):
    return _cfft_core(A, False, True)


def icfft(A):
    return _cfft_core(A, True, True)


def CFFT(A):
    return _cfft_core(A, False, False)


def ICFFT(A):
    return _cfft_core(A, True, False)


# ---------------------------------------------------------------- filtre
# Koefficienter i "tf"-form: (n+1)x2-matrix, kolonne 0 = tæller b, kolonne 1 = nævner a,
# række k = koefficient til s^k (laveste grad først, som polyroots/polydiv).
#   H(s) = (b0 + b1 s + ... + bn s^n) / (a0 + a1 s + ... + an s^n),  s i rad/s
# "sos"-form: én række pr. 2. ordens sektion: [b0 b1 b2 a0 a1 a2] (laveste grad først).
def _design(kind, fc, fs, Ac, As, form='tf'):
    from scipy import signal
    fc, fs = _num(fc, 'fc'), _num(fs, 'fs')
    Ac, As = _num(Ac, 'Ac'), _num(As, 'As')
    if fc <= 0 or fs <= 0 or fc == fs:
        raise FuncError('fc og fs skal være positive og forskellige')
    if not 0 < Ac < As:
        raise FuncError('Kræver 0 < Ac < As (dæmpning i dB)')
    form = str(form).strip().lower()
    if form not in ('tf', 'sos'):
        raise FuncError('Form skal være "tf" eller "sos"')
    wp, ws = 2 * np.pi * fc, 2 * np.pi * fs
    btype = 'lowpass' if fs > fc else 'highpass'
    if kind == 'butter':
        n, wn = signal.buttord(wp, ws, Ac, As, analog=True)
        z, p, k = signal.butter(n, wn, btype, analog=True, output='zpk')
    else:
        n, wn = signal.cheb1ord(wp, ws, Ac, As, analog=True)
        z, p, k = signal.cheby1(n, Ac, wn, btype, analog=True, output='zpk')
    if form == 'sos':
        return _sos(p, k, btype)
    b, a = signal.zpk2tf(z, p, k)
    b = np.concatenate([np.zeros(len(a) - len(b)), b])
    return _out(np.column_stack([b[::-1], a[::-1]]).real)


def _sos(p, k, btype):
    """Kaskade af 1./2. ordens sektioner. Lavpas: hver sektion har DC-forstærkning 1,
    højpas: HF-forstærkning 1; restforstærkningen lægges på første sektion."""
    p = list(p)
    used = [False] * len(p)
    sections = []
    for i in sorted(range(len(p)), key=lambda i: -abs(p[i].imag)):
        if used[i]:
            continue
        used[i] = True
        if abs(p[i].imag) > 1e-9 * abs(p[i]):
            j = min((j for j in range(len(p)) if not used[j]), key=lambda j: abs(p[j] - np.conj(p[i])))
            used[j] = True
            den = [abs(p[i]) ** 2, -2 * p[i].real, 1.0]          # monisk s^2 - 2Re(p)s + |p|^2
            mon = [0.0, 0.0, 1.0]                                  # højpas-nulpunkter: s^2
        else:
            den = [-p[i].real, 1.0, 0.0]                           # monisk s - p
            mon = [0.0, 1.0, 0.0]
        sections.append((mon if btype == 'highpass' else [1.0, 0.0, 0.0], den))
    # nu gælder H = k * prod(num/den) med moniske polynomier
    g = float(np.real(k))
    out = []
    for num, den in sections:
        if btype == 'lowpass':
            num = [den[0], 0.0, 0.0]
            g /= den[0]
        out.append(list(num) + list(den))
    out[0][:3] = [c * g for c in out[0][:3]]
    return _out(np.array(out, dtype=float))

def butterworth(fc, fs, Ac, As, form='tf'):
    return _design('butter', fc, fs, Ac, As, form)


def chebyshev(fc, fs, Ac, As, form='tf'):
    return _design('cheby1', fc, fs, Ac, As, form)


def _ba_from_matrix(M):
    a = _arr(M, 'Koefficientmatricen').real
    if a.ndim != 2 or a.shape[1] not in (2, 6):
        raise FuncError('Forventer tf-matrix (2 kolonner: b, a) eller sos-matrix (6 kolonner)')
    if a.shape[1] == 2:
        return [(a[:, 0], a[:, 1])]
    return [(r[:3], r[3:]) for r in a]


def _coef(c):
    c = float(c)
    return sp.Integer(int(c)) if c.is_integer() and abs(c) < 1e15 else sp.Float(c)


def tf(M, s):
    """Overføringsfunktion H(s) ud fra tf- eller sos-matrix."""
    H = sp.Integer(1)
    for b, a in _ba_from_matrix(M):
        num = sum(_coef(c) * s ** k for k, c in enumerate(b) if c != 0)
        den = sum(_coef(c) * s ** k for k, c in enumerate(a) if c != 0)
        H = H * num / den
    return H


def _symfreq(f):
    """Symbolsk frekvens (fx når en graf vektoriserer) -> SI-størrelse uden enhedssymboler, ellers None."""
    from . import units as U
    if isinstance(f, sp.Basic) and (f.free_symbols - U.BASE_SYMS):
        return sp.sympify(f).subs({b: 1 for b in U.BASE_SYMS})
    return None


def _sym_ratio(secs, x):
    H = sp.Integer(1)
    for b, a in secs:
        num = sum(sp.Float(float(c)) * x ** k for k, c in enumerate(b) if c != 0)
        den = sum(sp.Float(float(c)) * x ** k for k, c in enumerate(a) if c != 0)
        H = H * num / den
    return H


def freqs(M, f):
    """Kompleks frekvensrespons H(j·2π·f) for analog tf/sos-matrix, f i Hz."""
    fs_ = _symfreq(f)
    if fs_ is not None:
        return _sym_ratio(_ba_from_matrix(M), 2 * sp.pi * sp.I * fs_)
    w = 2 * np.pi * _num(f, 'f')
    s = 1j * w
    H = 1 + 0j
    for b, a in _ba_from_matrix(M):
        H *= np.polyval(b[::-1], s) / np.polyval(a[::-1], s)
    return sp.Float(H.real) + sp.I * sp.Float(H.imag)


def freqz(M, f, Fs):
    """Kompleks frekvensrespons for digital tf-matrix (koef. til z^-k), f og Fs i Hz."""
    fs_ = _symfreq(f)
    if fs_ is not None:
        return _sym_ratio(_ba_from_matrix(M), sp.exp(-2 * sp.pi * sp.I * fs_ / _num(Fs, 'Fs')))
    zi = np.exp(-2j * np.pi * _num(f, 'f') / _num(Fs, 'Fs'))   # z^-1
    H = 1 + 0j
    for b, a in _ba_from_matrix(M):
        H *= np.polyval(b[::-1], zi) / np.polyval(a[::-1], zi)
    return sp.Float(H.real) + sp.I * sp.Float(H.imag)


def bilinear(M, Fs):
    """Analog tf-matrix -> digital tf-matrix via bilineær transformation.
    Resultat: kolonne 0 = b, kolonne 1 = a, række k = koefficient til z^-k."""
    from scipy import signal
    secs = _ba_from_matrix(M)
    if len(secs) != 1:
        raise FuncError('bilinear kræver tf-form (2 kolonner)')
    b, a = secs[0]
    bd, ad = signal.bilinear(b[::-1], a[::-1], fs=_num(Fs, 'Fs'))
    bd = np.concatenate([bd, np.zeros(len(ad) - len(bd))]) if len(bd) < len(ad) else bd
    return _out(np.column_stack([bd, ad]))


def filterorder(kind, fc, fs, Ac, As):
    from scipy import signal
    wp, ws = 2 * np.pi * _num(fc), 2 * np.pi * _num(fs)
    f = signal.buttord if str(kind).lower().startswith('b') else signal.cheb1ord
    return sp.Integer(int(f(wp, ws, _num(Ac), _num(As), analog=True)[0]))


# ------------------------------------------------------- specialfunktioner
def _bessel(kind, order=None):
    fn = {'J': sp.besselj, 'Y': sp.bessely, 'I': sp.besseli, 'K': sp.besselk}[kind]
    if order is None:
        return lambda m, x: fn(m, x)
    return lambda x: fn(order, x)


SPECIAL_FUNCS = {
    'erf': sp.erf, 'erfc': sp.erfc, 'Gamma': sp.gamma, 'Γ': sp.gamma, 'gamma': sp.gamma,
    'Beta': sp.beta,
    'Heaviside': lambda x: sp.Heaviside(x, 1), 'Φ': lambda x: sp.Heaviside(x, 1),
    'Dirac': sp.DiracDelta, 'Kronecker': sp.KroneckerDelta,
    'J0': _bessel('J', 0), 'J1': _bessel('J', 1), 'Jn': _bessel('J'),
    'Y0': _bessel('Y', 0), 'Y1': _bessel('Y', 1), 'Yn': _bessel('Y'),
    'I0': _bessel('I', 0), 'I1': _bessel('I', 1), 'In': _bessel('I'),
    'K0': _bessel('K', 0), 'K1': _bessel('K', 1), 'Kn': _bessel('K'),
    'csgn': lambda z: sp.sign(sp.re(z)) if sp.re(z) != 0 else sp.sign(sp.im(z)),
}

FUNCS = {
    'fft': fft, 'ifft': ifft, 'FFT': FFT, 'IFFT': IFFT,
    'cfft': cfft, 'icfft': icfft, 'CFFT': CFFT, 'ICFFT': ICFFT,
    'butterworth': butterworth, 'chebyshev': chebyshev,
    'tf': tf, 'freqs': freqs, 'freqz': freqz, 'bilinear': bilinear, 'filterorder': filterorder,
    **SPECIAL_FUNCS,
}
