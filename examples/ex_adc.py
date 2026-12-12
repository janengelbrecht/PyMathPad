"""ADC/DAC og sampling: opløsning, SNR, ENOB, oversampling, jitter og anti-aliasing-filter."""
from sheetbuilder import Sheet


def sheet():
    S = Sheet('ADC, DAC og sampling',
              'Grundlæggende beregninger for dataomsætning: LSB-størrelse, ideel SNR, ENOB ud fra målt SINAD, '
              'gevinst ved oversampling, jitter-begrænset SNR, krav til anti-aliasing-filteret samt en '
              'simulering af kvantiseringsstøj med FFT.')

    S.h('1. Opløsning og kvantisering')
    S.r('N := 12', 'V.ref := 3.3 V', 'f.s := 100 kHz')
    S.r('LSB := V.ref/2^N', 'LSB = uV', 'q.rms := LSB/sqrt(12)', 'q.rms = uV')
    S.t('Ideel SNR for en fuldskala sinus: SNR = 6,02·N + 1,76 dB. Dynamikområde i dB og kode for en '
        'given indgangsspænding:')
    S.r('SNR.id := 6.02*N + 1.76', 'SNR.id =', 'V.in := 1.234 V', 'kode := floor(V.in/LSB)', 'kode =')
    S.r('V.kode := kode*LSB', 'V.kode =', 'fejl := V.in - V.kode', 'fejl = uV')

    S.h('2. ENOB ud fra målt SINAD')
    S.t('Effektivt antal bit: ENOB = (SINAD − 1,76)/6,02. Ved et indgangssignal under fuldskala '
        'korrigeres med signalets niveau i dBFS.')
    S.r('SINAD := 68', 'A.in.dBFS := -1', 'ENOB := (SINAD - 1.76 - A.in.dBFS)/6.02', 'ENOB =')

    S.h('3. Oversampling og decimering')
    S.t('Kvantiseringsstøjen fordeles jævnt op til fs/2. Filtreres digitalt ned til båndbredden B, '
        'forbedres SNR med 10·log10(OSR), OSR = fs/(2B) – ca. ½ bit pr. fordobling.')
    S.r('B := 1 kHz', 'OSR := f.s/(2*B)', 'OSR =', 'SNR.os := SNR.id + 10*log10(OSR)', 'SNR.os =')
    S.r('N.eff := (SNR.os - 1.76)/6.02', 'N.eff =')
    S.p('xy', ys=['10*log10(x)/6.02'], x='x', xmin='1', xmax='1e4', xlog=True,
        title='Ekstra effektive bit mod oversamplingsforhold OSR (uden noise shaping)', width=420, height=220)

    S.h('4. Jitter i samplingsuret')
    S.t('Ur-jitter t.j giver en SNR-grænse ved indgangsfrekvensen f.in: SNR = −20·log10(2π·f.in·t.j).')
    S.r('t.j := 1e-12', 'f.in := 10e6', 'SNR.j := -20*log10(2*π*f.in*t.j)', 'SNR.j =')
    S.r('SNR.tot := -10*log10(10^(-SNR.id/10) + 10^(-SNR.j/10))', 'SNR.tot =')
    S.p('xy', ys=['-20*log10(2*π*f*1e-12)', '-20*log10(2*π*f*1e-11)', '-20*log10(2*π*f*1e-10)', 'SNR.id'],
        x='f', xmin='1e5', xmax='1e9', xlog=True,
        title='Jitter-begrænset SNR [dB]: 1 ps (rød), 10 ps (blå), 100 ps (grøn), ideel N-bit (lilla)',
        width=500, height=240)

    S.h('5. Anti-aliasing-filter')
    S.t('Signaler over fs − f.max spejles ned i nyttebåndet 0 … f.max. Filteret skal dæmpe mindst SNR.id ved '
        'fs − f.max (for at aliaser ligger under kvantiseringsstøjen). Nødvendig Butterworth-orden '
        'med A.c = 3 dB ved f.max:')
    S.r('f.max := 20 kHz', 'f.alias := f.s - f.max', 'f.alias = kHz')
    S.r('n.aa := ceil(log10(10^(SNR.id/10) - 1)/(2*log10(f.alias/f.max)))', 'n.aa =')
    S.t('Ordenen bliver ofte urealistisk høj – derfor bruges oversampling (sigma-delta) eller en højere fs. '
        'Den samplingsfrekvens, der giver en 4. ordens Butterworth:')
    S.r('n.v := 4', 'f.s.min := f.max*(1 + (10^(SNR.id/10) - 1)^(1/(2*n.v)))', 'f.s.min = kHz')
    S.r('fm := f.max/Hz')
    S.p('xy', ys=['-10*log10(1 + (f/fm)^(2*2))', '-10*log10(1 + (f/fm)^(2*4))', '-10*log10(1 + (f/fm)^(2*8))',
                  '-SNR.id'], x='f', xmin='1e3', xmax='1e6', xlog=True, aymin='-120', aymax='5',
        title='Butterworth n = 2, 4, 8 [dB] og krævet dæmpning (lilla)', width=480, height=240)

    S.h('6. Simulering: kvantisering af en sinus og spektrum')
    S.t('En sinus med amplitude lidt under fuldskala samples M gange og kvantiseres til N.b bit. '
        'Signalfrekvensen vælges som et ulige antal perioder i vinduet (koherent sampling).')
    S.r('M := 256', 'N.b := 8', 'k := 0 .. M - 1', 'c.p := 13')
    S.r('x[k] := 0.99*sin(2*π*c.p*k/M)', 'xq[k] := round(x[k]*2^(N.b - 1))/2^(N.b - 1)')
    S.t('Kvantiseringsfejlens spredning i LSB sammenlignet med teoriens 1/√12:')
    S.r('e[k] := xq[k] - x[k]', 'σ.e := sqrt(var(e))', 'σ.e*2^(N.b - 1) =', '1/sqrt(12) =')
    S.r('SNR.sim := 10*log10(var(x)/var(e))', 'SNR.sim =', '6.02*N.b + 1.76 =')
    S.r('X := fft(xq)', 'm := 0 .. M/2')
    S.r('X.a[m] := |X[m]|', 'X.dB[m] := 20*log10(X.a[m]/max(X.a) + 1e-12)')
    S.pp(('xy', dict(ys=['x[k]', 'xq[k]'], x='k', axmin='0', axmax='64', style='step',
                     title='Sinus og 8-bit kvantiseret (første 64 samples)', width=340, height=240)),
         ('xy', dict(ys=['X.dB[m]'], x='m', title='Spektrum [dBFS] – støjgulv fra kvantisering', width=360,
                     height=240, aymin='-120', aymax='5')))

    S.h('7. DAC: R-2R-stige og udgangsfilter')
    S.t('En R-2R-DAC giver V.ud = V.ref·D/2^N. Modstandsfejl i MSB-grenen giver den største DNL; '
        'kravet for monotoni er en relativ fejl under 1/2^N.')
    S.r('N.dac := 10', 'D.dac := 700', 'V.dac := V.ref*D.dac/2^N.dac', 'V.dac =',
        'tol.max := 1/2^N.dac*100', 'tol.max =')
    S.t('Udgangen fra en DAC indeholder spejlinger omkring multipla af opdateringsfrekvensen og er '
        'formet af sinc-funktionen (zero-order hold): |H| = |sin(πf/fs)/(πf/fs)|.')
    S.r('fsd := f.s/Hz')
    S.p('xy', ys=['20*log10(|sin(π*f/fsd)/(π*f/fsd)|)'], x='f', xmin='100', xmax='3*fsd', npts=600,
        aymin='-40', aymax='2', title='Zero-order-hold-respons [dB] op til 3·fs', width=440, height=230)
    S.r('20*log10(sin(π/2)/(π/2)) =')
    return S


if __name__ == '__main__':
    import os
    sheet().build(os.path.dirname(os.path.abspath(__file__)), 'ADC_DAC_Sampling', formats=('mpad',))
