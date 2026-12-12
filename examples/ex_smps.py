"""Switch-mode-konvertere: buck og boost – duty cycle, spole, kondensator, tab og virkningsgrad."""
from sheetbuilder import Sheet


def sheet():
    S = Sheet('Switch-mode-konvertere – buck og boost',
              'Dimensionering af ikke-isolerede DC/DC-konvertere i kontinuert drift (CCM): duty cycle, '
              'spoleværdi ud fra ønsket strømrippel, udgangskondensator ud fra spændingsrippel, '
              'tab i MOSFET og diode samt virkningsgrad.')

    S.h('1. Buck (step-down) – krav')
    S.r('V.in := 24 V', 'V.o := 5 V', 'I.o := 3 A', 'f.sw := 500 kHz')
    S.r('r.I := 0.3', 'ΔV.o := 20 mV', 'ESR := 5 mΩ', 'V.F := 0.4 V')
    S.t('r.I = spolens strømrippel (p-p) relativt til udgangsstrømmen (typisk 0,2–0,4). V.F = '
        'friløbsdiodens spænding (ikke-synkron buck).')

    S.h('2. Buck – duty cycle, spole og kondensator')
    S.r('D.b := (V.o + V.F)/(V.in + V.F)', 'D.b =', 't.on := D.b/f.sw', 't.on = ns')
    S.r('ΔI.L := r.I*I.o', 'ΔI.L =', 'L.b := (V.in - V.o)*D.b/(f.sw*ΔI.L)', 'L.b = uH')
    S.r('I.L.pk := I.o + ΔI.L/2', 'I.L.pk =', 'I.L.rms := sqrt(I.o^2 + ΔI.L^2/12)', 'I.L.rms =')
    S.t('Udgangsrippel: kapacitiv del ΔI/(8·f·C) plus ESR-del ΔI·ESR. Kondensatoren dimensioneres, '
        'så summen holdes under ΔV.o.')
    S.r('ΔV.ESR := ΔI.L*ESR', 'ΔV.ESR = mV', 'C.o := ΔI.L/(8*f.sw*(ΔV.o - ΔV.ESR))', 'C.o = uF')
    S.r('I.C.rms := ΔI.L/sqrt(12)', 'I.C.rms =')
    S.t('Indgangskondensatoren leverer den pulserende strøm: I.Cin,rms = I.o·√(D(1−D)).')
    S.r('I.Cin.rms := I.o*sqrt(D.b*(1 - D.b))', 'I.Cin.rms =')

    S.h('3. Buck – spolestrøm og udgangsspænding over to perioder')
    S.r('T.sw := 1/(f.sw/Hz)', 'd := D.b', 'i.0 := I.o/A', 'di := ΔI.L/A')
    S.m('i.L(t) := i.0 - di/2 + if(mod(t, T.sw) < d*T.sw, di*mod(t, T.sw)/(d*T.sw), '
        'di*(1 - (mod(t, T.sw) - d*T.sw)/((1 - d)*T.sw)))')
    S.p('xy', ys=['i.L(t)', 'i.0'], x='t', xmin='0', xmax='3*T.sw', npts=600,
        title='Spolestrøm i_L(t) [A] og middelværdi', width=480, height=220)

    S.h('4. Buck – tab og virkningsgrad')
    S.r('R.ds := 20 mΩ', 't.r := 10 ns', 't.f := 10 ns', 'R.L := 15 mΩ', 'Q.g := 10e-9', 'V.g := 10')
    S.r('P.cond := I.L.rms^2*R.ds*D.b', 'P.cond = mW', 'P.sw := 1/2*V.in*I.o*(t.r + t.f)*f.sw', 'P.sw = mW')
    S.r('P.gate := Q.g*V.g*f.sw/Hz*W', 'P.gate = mW', 'P.D := V.F*I.o*(1 - D.b)', 'P.D = mW')
    S.r('P.Cu := I.L.rms^2*R.L', 'P.Cu = mW', 'P.tab := P.cond + P.sw + P.gate + P.D + P.Cu', 'P.tab = W')
    S.r('η.b := V.o*I.o/(V.o*I.o + P.tab)', 'η.b =')
    S.t('Virkningsgrad som funktion af belastningsstrøm (samme komponenter, rippel holdes konstant):')
    S.r('rd := R.ds/Ω', 'rl := R.L/Ω', 'vin := V.in/V', 'vo := V.o/V', 'vf := V.F/V', 'fs := f.sw/Hz')
    S.r('tsw := (t.r + t.f)/s', 'pg := P.gate/W', 'dI := ΔI.L/A')
    S.m('P.t(i) := (i^2 + dI^2/12)*(rd*d + rl) + 1/2*vin*i*tsw*fs + pg + vf*i*(1 - d)')
    S.m('η.i(i) := vo*i/(vo*i + P.t(i))')
    S.p('xy', ys=['100*η.i(i)'], x='i', xmin='0.05', xmax='5', title='Buck: virkningsgrad [%] mod I.o [A]',
        width=420, height=230)

    S.h('5. Boost (step-up)')
    S.r('V.in.B := 5 V', 'V.o.B := 12 V', 'I.o.B := 0.5 A', 'f.B := 400 kHz', 'r.B := 0.3', 'ΔV.B := 50 mV')
    S.r('D.B := 1 - V.in.B/(V.o.B + V.F)', 'D.B =', 'I.in.B := I.o.B/(1 - D.B)', 'I.in.B =')
    S.r('ΔI.B := r.B*I.in.B', 'L.B := V.in.B*D.B/(f.B*ΔI.B)', 'L.B = uH', 'I.pk.B := I.in.B + ΔI.B/2',
        'I.pk.B =')
    S.t('Udgangskondensatoren leverer hele udgangsstrømmen i ton: C = I.o·D/(f·ΔV).')
    S.r('C.B := I.o.B*D.B/(f.B*ΔV.B)', 'C.B = uF', 'V.sw.B := V.o.B + V.F', 'V.sw.B =')
    S.t('Ideel boost-overføring V.o/V.in = 1/(1 − D) – i praksis begrænset af spolens og kontaktens '
        'modstand R.tab: V.o/V.in = (1/(1−D))·1/(1 + R.tab/(R.load·(1−D)²)).')
    S.r('R.load := V.o.B/I.o.B', 'R.load =', 'R.tab := 0.1 Ω', 'ρ := R.tab/R.load')
    S.p('xy', ys=['1/(1 - D)', '1/(1 - D)/(1 + ρ/(1 - D)^2)'], x='D', xmin='0', xmax='0.97',
        title='Boost: V.o/V.in ideel (rød) og med tab (blå)', width=420, height=230, aymin='0', aymax='12')

    S.h('6. Grænse for kontinuert drift (CCM)')
    S.t('Konverteren går i diskontinuert drift (DCM), når belastningsstrømmen bliver mindre end halvdelen '
        'af strømripplen.')
    S.r('I.o.min.b := ΔI.L/2', 'I.o.min.b =', 'I.o.min.B := ΔI.B/2*(1 - D.B)', 'I.o.min.B =')
    return S


if __name__ == '__main__':
    import os
    sheet().build(os.path.dirname(os.path.abspath(__file__)), 'Switchmode_Buck_Boost', formats=('mpad',))
