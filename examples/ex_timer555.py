"""RC-kredsløb og 555-timer: opladning, astabil og monostabil drift, Schmitt-trigger og debounce."""
from sheetbuilder import Sheet


def sheet():
    S = Sheet('RC-tidskonstanter og 555-timer',
              'Opladning og afladning af RC-led, 555-timeren som astabil oscillator og monostabil '
              '(one-shot), Schmitt-trigger med hysterese og RC-debounce af en kontakt.')

    S.h('1. RC-opladning og -afladning')
    S.t('u.C(t) = V·(1 − e^(−t/τ)) ved opladning og V·e^(−t/τ) ved afladning, τ = R·C. Tiden til at nå '
        'spændingen V1 fra 0: t = τ·ln(V/(V − V1)).')
    S.r('R := 10 kΩ', 'C := 100 nF', 'V.0 := 5 V', 'τ := R*C', 'τ = ms')
    S.r('t.63 := τ', 't.90 := τ*ln(10)', 't.90 = ms', 't.99 := τ*ln(100)', 't.99 = ms')
    S.r('V.1 := 3.3 V', 't.1 := τ*ln(V.0/(V.0 - V.1))', 't.1 = ms')
    S.r('ta := τ/s')
    S.p('xy', ys=['1 - exp(-t/ta)', 'exp(-t/ta)'], x='t', xmin='0', xmax='5*ta',
        title='Opladning (rød) og afladning (blå) relativt til V – tidsakse i s', width=440, height=220)

    S.h('2. 555 astabil (fri oscillator)')
    S.t('C lades gennem R1 + R2 og aflades gennem R2 mellem Vcc/3 og 2Vcc/3. '
        't.H = ln2·(R1 + R2)·C, t.L = ln2·R2·C, f = 1/(t.H + t.L), duty = t.H/T.')
    S.r('R.1 := 1 kΩ', 'R.2 := 6.8 kΩ', 'C.t := 100 nF', 'V.cc := 9 V')
    S.r('t.H := ln(2)*(R.1 + R.2)*C.t', 't.H = ms', 't.L := ln(2)*R.2*C.t', 't.L = ms')
    S.r('f.osc := 1/(t.H + t.L)', 'f.osc = Hz', 'D := t.H/(t.H + t.L)', 'D =')
    S.t('Omvendt: givet frekvens og duty cycle (> 50 %) findes R1 og R2 for valgt C:')
    S.r('f.ønsk := 1 kHz', 'D.ønsk := 0.6', 'C.v := 10 nF')
    S.r('R.2.b := (1 - D.ønsk)/(ln(2)*f.ønsk*C.v)', 'R.2.b = kΩ', 'R.1.b := (2*D.ønsk - 1)/(ln(2)*f.ønsk*C.v)',
        'R.1.b = kΩ')
    S.t('Kondensatorspænding og udgang (CMOS-555, udgang 0/Vcc):')
    S.r('tH := t.H/s', 'tL := t.L/s', 'T := tH + tL', 'vc := V.cc/V')
    S.m('u.c(t) := if(mod(t, T) < tH, vc*(1 - 2/3*exp(-mod(t, T)/(tH/ln(2)))), '
        '2/3*vc*exp(-(mod(t, T) - tH)/(tL/ln(2))))')
    S.m('u.o(t) := if(mod(t, T) < tH, vc, 0)')
    S.p('xy', ys=['u.c(t)', 'u.o(t)', 'vc/3', '2*vc/3'], x='t', xmin='0', xmax='3*T', npts=900,
        title='555 astabil: u_C (rød), udgang (blå), tærskler [V]', width=520, height=240)
    S.t('Bemærk: første periode efter tænding er længere, fordi C starter fra 0 V (her vist i stabil drift).')

    S.h('3. 555 monostabil (one-shot)')
    S.t('Udgangen går høj i t = ln3·R·C ≈ 1,1·R·C efter en negativ triggerpuls.')
    S.r('R.m := 100 kΩ', 'C.m := 10 uF', 't.m := ln(3)*R.m*C.m', 't.m = s')
    S.t('Krævet R for en ønsket pulslængde:')
    S.r('t.ønsk := 250 ms', 'R.m.b := t.ønsk/(ln(3)*C.m)', 'R.m.b = kΩ')

    S.h('4. Schmitt-trigger med op-amp/komparator (ikke-inverterende)')
    S.t('Tærsklerne med reference V.ref, feedback R.f og indgangsmodstand R.in ved rail-to-rail-udgang '
        '0 … V.dd: V.TH = V.ref·(1 + R.in/R.f), V.TL = V.ref·(1 + R.in/R.f) − V.dd·R.in/R.f.')
    S.r('V.dd := 5 V', 'V.ref := 2.5 V', 'R.in := 10 kΩ', 'R.f := 100 kΩ')
    S.r('V.TH := V.ref*(1 + R.in/R.f)', 'V.TH =', 'V.TL := V.TH - V.dd*R.in/R.f', 'V.TL =',
        'V.hyst := V.TH - V.TL', 'V.hyst =')

    S.h('5. RC-debounce af en kontakt')
    S.t('Kontakt til stel med pull-up R.pu og kondensator C.db. Når kontakten slippes, skal spændingen '
        'først nå indgangens høje tærskel V.IH efter prelletiden t.prel.')
    S.r('t.prel := 10 ms', 'V.IH := 0.7*V.dd', 'R.pu := 47 kΩ')
    S.r('C.db := t.prel/(R.pu*ln(V.dd/(V.dd - V.IH)))', 'C.db = nF')
    S.t('Afladningsstrømmen gennem kontakten begrænses med en lille seriemodstand R.s (fx 100 Ω):')
    S.r('R.s := 100 Ω', 'I.pk := V.dd/R.s', 'I.pk = mA')
    return S


if __name__ == '__main__':
    import os
    sheet().build(os.path.dirname(os.path.abspath(__file__)), 'RC_og_555_Timer', formats=('mpad',))
