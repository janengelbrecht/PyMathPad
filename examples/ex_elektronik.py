from sheetbuilder import Sheet


def sheet():
    S = Sheet('Elektronik – kredsløb, impedans, filtre og signaler',
              'Eksemplet gennemgår typiske elektronikberegninger: Ohms lov med enheder, komplekse impedanser, '
              'RC- og RLC-kredsløb, Bode-, Nyquist- og Smith-diagrammer, analoge og digitale filtre, '
              'transientanalyse med Laplace og odesolve samt FFT af signaler.')

    S.h('1. Ohms lov, effekt og spændingsdeler (med enheder)')
    S.r('U.0 := 12 V', 'R.1 := 4.7 kΩ', 'R.2 := 10 kΩ')
    S.r('I.0 := U.0/(R.1 + R.2)', 'I.0 = mA', 'P.0 := U.0*I.0', 'P.0 = mW')
    S.r('U.ud := U.0*R.2/(R.1 + R.2)', 'U.ud =', 'R.p := recip(1/R.1 + 1/R.2)', 'R.p = kΩ')

    S.h('2. RC-lavpasfilter – kompleks overføringsfunktion')
    S.r('C.1 := 100 nF', 'f.c := 1/(2*π*R.1*C.1)', 'f.c = Hz')
    S.m('H.RC(f) := 1/(1 + 1i*2*π*f*R.1*C.1)')
    S.r('|H.RC(f.c)| =', 'arg(H.RC(f.c)) = deg', '20*log10(|H.RC(10*f.c)|) =')
    S.r('H.RC(f.c) =', 'Re(H.RC(f.c)) =', 'Im(H.RC(f.c)) =')
    S.t('Den kompleks konjugerede (skrives med streg over – i palette/tekst: conj) og fortegnet af realdelen:')
    S.r('conj(H.RC(f.c)) =', 'csgn(H.RC(f.c)) =')
    S.pp(('bode', dict(ys=['H.RC(f)'], x='f', xmin='10', xmax='1e5', title='Bode-diagram for RC-led', width=360, height=300)),
         ('complex', dict(ys=['H.RC(f)'], x='f', xmin='1', xmax='1e6', xlog=True, title='H(jω) i den komplekse plan',
                          width=330, height=300)))

    S.h('3. Serie-RLC: resonans, godhed og impedans')
    S.r('R.3 := 20 Ω', 'L.1 := 10 mH', 'C.2 := 10 uF')
    S.m('Z(f) := R.3 + 1i*2*π*f*L.1 + 1/(1i*2*π*f*C.2)')
    S.r('f.0 := 1/(2*π*sqrt(L.1*C.2))', 'f.0 = Hz', 'Q := 1/R.3*sqrt(L.1/C.2)', 'Q =')
    S.r('|Z(f.0)| =', '|Z(2*f.0)| =', 'arg(Z(2*f.0)) = deg')
    S.t('Smith-kortet viser impedansen normeret til Z0 = 50 Ω, når frekvensen gennemløbes. '
        'Polargrafen viser |Z| som funktion af fasevinklen.')
    S.pp(('smith', dict(ys=['Z(f)'], x='f', xmin='200', xmax='10000', xlog=True, z0='50', title='Smith-kort, serie-RLC',
                        width=320, height=320)),
         ('xy', dict(ys=['|Z(f)|'], x='f', xmin='100', xmax='1e4', xlog=True, ylog=True, title='|Z(f)| [Ω]',
                     width=380, height=320)))

    S.h('4. Transientrespons med Laplace-transformation')
    S.t('Et 2. ordens system med ω0 = 2 rad/s og ζ = 0,25. Trinresponset findes ved invers Laplace-transformation.')
    S.m('G(s) := 4/(s^2 + s + 4)')
    S.m('ilaplace(G(s)/s, s, t) →')
    S.m('laplace(exp(-2*t)*cos(3*t), t, s) →')
    S.m('invlaplace(1/(s*(s + 1)), s, t) →')
    S.m('y.step(t) := 1 - exp(-t/2)*(cos(sqrt(15)*t/2) + sin(sqrt(15)*t/2)/sqrt(15))')
    S.p('xy', ys=['y.step(t)', '1'], x='t', xmin='0', xmax='15', title='Trinrespons', width=420, height=240,
        style='line')

    S.h('5. RLC-transient med odesolve (SI-værdier uden enheder)')
    S.t('Kondensatorladningen q(t) i en serie-RLC-kreds efter at 12 V tilsluttes: L·q\'\' + R·q\' + q/C = U.')
    S.r('L.v := 0.01', 'R.v := 20', 'C.v := 10e-6', 'U.v := 12')
    S.m("q := odesolve(L.v*q''(t) + R.v*q'(t) + q(t)/C.v = U.v, q, t, 0, 0.01, q(0) = 0, q'(0) = 0)")
    S.r('u.C(t) := q(t)/C.v', 'u.C(0.002) =', 'u.C(0.01) =')
    S.p('xy', ys=['u.C(t)'], x='t', xmin='0', xmax='0.01', title='Kondensatorspænding u_C(t) [V]', width=420,
        height=240, npts=200)

    S.h('6. Analoge filtre: Butterworth og Chebyshev')
    S.t('butterworth(fc, fs, Ac, As): fc = pasbåndskant [Hz] med dæmpning Ac [dB], fs = stopbåndskant [Hz] '
        'med mindst As [dB]. Resultatet er en matrix med tæller- og nævnerkoefficienter [b, a]; række k '
        'er koefficienten til s^k.')
    S.m('B := butterworth(1 kHz, 3 kHz, 1, 40)')
    S.m('B =')
    S.r('filterorder("butter", 1 kHz, 3 kHz, 1, 40) =', 'filterorder("cheby", 1 kHz, 3 kHz, 1, 40) =')
    S.m('Ch := chebyshev(1 kHz, 3 kHz, 1, 40)')
    S.m('tf(Ch, s) →')
    S.r('20*log10(|freqs(B, 1 kHz)|) =', '20*log10(|freqs(B, 3 kHz)|) =')
    S.m('Ch.sos := chebyshev(1 kHz, 3 kHz, 1, 40, "sos")')
    S.m('Ch.sos =')
    S.m('HP := butterworth(3 kHz, 1 kHz, 1, 40)')
    S.r('20*log10(|freqs(HP, 3 kHz)|) =', '20*log10(|freqs(HP, 1 kHz)|) =')
    S.pp(('bode', dict(ys=['freqs(B, f)', 'freqs(Ch, f)', 'freqs(HP, f)'], x='f', xmin='100', xmax='1e5',
                       title='Butterworth (rød), Chebyshev (blå), højpas (grøn)', width=400, height=320)),
         ('complex', dict(ys=['polyroots(submatrix(B, 0, last(B), 1, 1))', 'polyroots(submatrix(Ch, 0, last(Ch), 1, 1))'],
                          style='points', title='Poler i s-planen', width=300, height=320)))

    S.h('7. Digitalt filter via bilineær transformation')
    S.r('F.s := 48000', 'D.z := bilinear(B, F.s)')
    S.m('D.z =')
    S.r('20*log10(|freqz(D.z, 1000, F.s)|) =', '20*log10(|freqz(D.z, 3000, F.s)|) =')
    S.p('xy', ys=['20*log10(|freqz(D.z, f, F.s)|)', '20*log10(|freqs(B, f)|)'], x='f', xmin='100', xmax='20000',
        xlog=True, title='Digital (rød) og analog (blå) amplituderespons [dB]', width=480, height=240, aymin='-80',
        aymax='5')

    S.h('8. Stabilitet: Nyquist-diagram for en sløjfeforstærkning')
    S.m('L.loop(ω) := 2.5/((1i*ω + 1)*(1i*ω/2 + 1)*(1i*ω/4 + 1))')
    S.r('ω.180 := root(Im(L.loop(ω)), ω, 1, 10)', 'ω.180 =', '|L.loop(ω.180)| =')
    S.t('Kurven omkranser ikke punktet −1, så den lukkede sløjfe er stabil (forstærkningsmargin > 1).')
    S.p('nyquist', ys=['L.loop(ω)'], x='ω', xmin='0.01', xmax='100', title='Nyquist-diagram', width=380, height=300)

    S.h('9. FFT af et firkantsignal')
    S.r('N := 64', 'k := 0 .. N - 1', 'x[k] := if(k < N/2, 1, -1)')
    S.r('c := fft(x)', 'length(c) =', 'IFFT(FFT(x))[5] =', 'ifft(c)[40] =')
    S.r('C.f := cfft(x)', 'length(C.f) =', 'Re(icfft(C.f)[3]) =', 'Re(ICFFT(CFFT(x))[3]) =')
    S.r('|npfft(x)[1]| =', 'Re(npifft(npfft(x))[2]) =')
    S.r('j := 0 .. N/2', 'A[j] := |c[j]|')
    S.pp(('xy', dict(ys=['x[k]'], x='k', style='step', title='Firkantsignal x[k]', width=340, height=220)),
         ('xy', dict(ys=['A[j]'], x='j', style='stem', title='|fft(x)| – kun ulige harmoniske', width=340, height=220)))

    S.h('10. Diode i serie med modstand – arbejdspunkt med root')
    S.r('I.s := 1e-12', 'U.T := 0.02585', 'R.d := 1000', 'U.f := 5')
    S.m('u.D := root(I.s*(exp(u/U.T) - 1) - (U.f - u)/R.d, u, 0, 1)')
    S.r('u.D =', 'i.D := (U.f - u.D)/R.d', 'i.D =')

    S.h('11. FM-spektrum med Bessel-funktioner')
    S.t('Ved frekvensmodulation med modulationsindeks β er sidebåndenes amplituder Jn(n, β).')
    S.r('β := 2.4', 'n := 0 .. 8', 'J0(β) =', 'J1(β) =')
    S.p('bar', ys=['|Jn(n, β)|'], x='n', title='|Jn(n, β)|  (bærebølgen J0 er næsten nul)', width=420, height=220)
    return S


if __name__ == '__main__':
    import os
    sheet().build(os.path.dirname(os.path.abspath(__file__)), 'Elektronik')
