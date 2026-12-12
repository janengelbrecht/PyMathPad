"""Støjberegning: termisk støj, shot-støj, op-amp-støj, støjbåndbredde, støjtal og Friis' formel."""
from sheetbuilder import Sheet


def sheet():
    S = Sheet('Støjberegning i elektroniske kredsløb',
              'Termisk støj og shot-støj, samlet indgangsstøj for en op-amp-forstærker, ækvivalent '
              'støjbåndbredde for filtre, støjtal og støjtemperatur samt kaskadering af forstærkertrin med '
              'Friis\' formel.')

    S.h('1. Konstanter')
    S.r('k.B := 1.380649e-23', 'q.e := 1.602176634e-19', 'T.0 := 290', 'T := 300')

    S.h('2. Termisk støj (Johnson-Nyquist)')
    S.t('Spektraltæthed e.R = √(4kTR) [V/√Hz]; rms-spænding i båndbredden B: v.n = √(4kTRB). '
        'Den tilgængelige støjeffekt er kTB uafhængigt af R (−174 dBm/Hz ved 290 K).')
    S.r('R := 10000', 'B := 20000', 'e.R := sqrt(4*k.B*T*R)', 'e.R =', 'v.n := e.R*sqrt(B)', 'v.n =')
    S.r('P.n.dBm := 10*log10(k.B*T.0*1/1e-3)', 'P.n.dBm =')
    S.p('xy', ys=['sqrt(4*k.B*T*r)*1e9'], x='r', xmin='1', xmax='1e7', xlog=True, ylog=True,
        title='Termisk støj [nV/√Hz] mod modstand [Ω] ved 300 K', width=420, height=230)

    S.h('3. Shot-støj')
    S.t('Strøm over en barriere (diode, transistor, fotodiode): i.sh = √(2·q·I) [A/√Hz].')
    S.r('I.dc := 1e-3', 'i.sh := sqrt(2*q.e*I.dc)', 'i.sh =', 'i.sh*sqrt(B) =')
    S.t('Signal-støjforhold for en fotodiode, hvor signalstrømmen selv giver shot-støj:')
    S.r('I.ph := 1e-6', 'SNR.ph := 10*log10(I.ph^2/(2*q.e*I.ph*B))', 'SNR.ph =')

    S.h('4. Op-amp-forstærker – samlet indgangsrefereret støj')
    S.t('Ikke-inverterende forstærker med kildemodstand R.s, feedback R.f og R.g til stel. Bidrag ved '
        'indgangen: e.n, i.n·R.s, i.n·(R.f∥R.g), termisk støj fra R.s og R.f∥R.g.')
    S.r('e.n := 4e-9', 'i.n := 1e-12', 'R.s := 1000', 'R.f := 9000', 'R.g := 1000', 'B.a := 100000')
    S.r('R.p := R.f*R.g/(R.f + R.g)', 'G := 1 + R.f/R.g')
    S.m('e.in := sqrt(e.n^2 + (i.n*R.s)^2 + (i.n*R.p)^2 + 4*k.B*T*R.s + 4*k.B*T*R.p)')
    S.r('e.in =', 'e.ud := G*e.in', 'e.ud =', 'V.n.ud := e.ud*sqrt(B.a)', 'V.n.ud =')
    S.t('Støjtallet for forstærkeren set fra kilden: F = e.in²/(4kTR.s).')
    S.r('NF.amp := 10*log10(e.in^2/(4*k.B*T*R.s))', 'NF.amp =')
    S.t('Optimal kildemodstand (minimalt støjtal) R.opt = e.n/i.n:')
    S.r('R.opt := e.n/i.n', 'R.opt =')
    S.m('NF(r) := 10*log10((e.n^2 + (i.n*r)^2 + 4*k.B*T*r)/(4*k.B*T*r))')
    S.p('xy', ys=['NF(r)'], x='r', xmin='10', xmax='1e7', xlog=True,
        title='Støjtal [dB] mod kildemodstand [Ω] (minimum ved R.opt)', width=420, height=230)

    S.h('5. Ækvivalent støjbåndbredde')
    S.t('Støjbåndbredden B.N = ∫|H(f)|²df/|H(0)|². For et 1. ordens RC-led er B.N = π/2·fc. For '
        'Butterworth af orden n: B.N = fc·(π/(2n))/sin(π/(2n)).')
    S.r('f.c := 10000', 'B.N1 := π/2*f.c', 'B.N1 =')
    S.m('B.Nn(n) := f.c*(π/(2*n))/sin(π/(2*n))')
    S.r('B.Nn(2) =', 'B.Nn(4) =', 'B.Nn(8) =')
    S.t('Kontrol ved numerisk integration for n = 2:')
    S.r('int(1/(1 + (f/f.c)^4), f, 0, ∞) =')

    S.h('6. Støjtal, støjtemperatur og Friis\' formel')
    S.t('F = 10^(NF/10), T.e = (F − 1)·T0. For kaskaderede trin: F = F1 + (F2 − 1)/G1 + (F3 − 1)/(G1G2) + … '
        'Første trin dominerer, hvis det har stor forstærkning.')
    S.r('NF.1 := 1.2', 'G.1 := 20', 'NF.2 := 6', 'G.2 := 15', 'NF.3 := 10', 'G.3 := 30')
    S.r('F.1 := 10^(NF.1/10)', 'F.2 := 10^(NF.2/10)', 'F.3 := 10^(NF.3/10)', 'g.1 := 10^(G.1/10)',
        'g.2 := 10^(G.2/10)')
    S.r('F.tot := F.1 + (F.2 - 1)/g.1 + (F.3 - 1)/(g.1*g.2)', 'NF.tot := 10*log10(F.tot)', 'NF.tot =')
    S.r('T.e := (F.tot - 1)*T.0', 'T.e =')
    S.t('Byttes trin 1 og 2, bliver støjtallet meget større:')
    S.r('F.byt := F.2 + (F.1 - 1)/g.2 + (F.3 - 1)/(g.1*g.2)', '10*log10(F.byt) =')
    S.p('xy', ys=['10*log10(F.1 + (F.2 - 1)/10^(x/10) + (F.3 - 1)/(10^(x/10)*g.2))'], x='x', xmin='0',
        xmax='30', title='Samlet støjtal [dB] mod første trins forstærkning G.1 [dB]', width=420, height=230)

    S.h('7. Modtagerfølsomhed')
    S.t('Mindste detekterbare signal: P.min = −174 dBm/Hz + 10·log10(B) + NF + SNR.min.')
    S.r('B.rx := 200e3', 'SNR.min := 10', 'P.min := -174 + 10*log10(B.rx) + NF.tot + SNR.min', 'P.min =')
    return S


if __name__ == '__main__':
    import os
    sheet().build(os.path.dirname(os.path.abspath(__file__)), 'Stoejberegning', formats=('mpad',))
