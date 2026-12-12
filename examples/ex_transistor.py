"""Transistorer: LED-formodstand, BJT og MOSFET som kontakt, og en fællesemitterforstærker."""
from sheetbuilder import Sheet

E24 = ('E24 := [1.0; 1.1; 1.2; 1.3; 1.5; 1.6; 1.8; 2.0; 2.2; 2.4; 2.7; 3.0; 3.3; 3.6; 3.9; 4.3; 4.7; 5.1; '
       '5.6; 6.2; 6.8; 7.5; 8.2; 9.1]')
ENORM = ('Enorm(x, E) := program(d := floor(log10(x)), m := x/10^d, b := 10, for(k, 0 .. rows(E) - 1, '
         'b := if(abs(ln(m/E[k])) < abs(ln(m/b)), E[k], b)), b*10^d)')
EDOWN = ('Ened(x, E) := program(d := floor(log10(x)), m := x/10^d, b := E[0]/10, for(k, 0 .. rows(E) - 1, '
         'b := if(E[k] <= m*(1 + 1e-9), E[k], b)), b*10^d)')


def sheet():
    S = Sheet('Transistorer – LED, kontakter og forstærker',
              'Typiske beregninger med diskrete halvledere: formodstand til lysdioder, bipolar transistor og '
              'MOSFET som kontakt (basismodstand, gatedrev, skiftetider og tab) samt dimensionering af en '
              'fællesemitterforstærker med spændingsdeler-bias.')

    S.h('1. Lysdiode med formodstand')
    S.r('V.cc := 5 V', 'V.f := 2.0 V', 'I.led := 10 mA', 'V.ce.sat := 0.1 V')
    S.r(E24)
    S.m(ENORM)
    S.r('R.led.id := (V.cc - V.f - V.ce.sat)/I.led', 'R.led.id = Ω')
    S.r('R.led := Enorm(R.led.id/Ω, E24)*Ω', 'R.led = Ω', 'I.led.akt := (V.cc - V.f - V.ce.sat)/R.led',
        'I.led.akt = mA')
    S.r('P.R := I.led.akt^2*R.led', 'P.R = mW', 'P.led := V.f*I.led.akt', 'P.led = mW')
    S.t('Flere lysdioder i serie (n stk.) kræver V.cc > n·V.f:')
    S.r('n.max := floor((V.cc - V.ce.sat)/V.f)', 'n.max =')

    S.h('2. NPN-transistor som kontakt')
    S.t('Transistoren skal være i mætning: Ib ≥ k·Ic/β.min, hvor k = 2–5 er overstyringsfaktoren. '
        'Basismodstanden vælges fra E24 nedad, så basisstrømmen ikke bliver for lille.')
    S.r('V.drv := 3.3 V', 'V.be := 0.7 V', 'I.c := 200 mA', 'β.min := 100', 'k.ov := 3')
    S.m(EDOWN)
    S.r('I.b := k.ov*I.c/β.min', 'I.b = mA', 'R.b.id := (V.drv - V.be)/I.b', 'R.b.id = Ω')
    S.r('R.b := Ened(R.b.id/Ω, E24)*Ω', 'R.b = Ω', 'I.b.akt := (V.drv - V.be)/R.b', 'I.b.akt = mA')
    S.r('P.Q := V.ce.sat*I.c + V.be*I.b.akt', 'P.Q = mW')
    S.t('Ved induktiv belastning (relæ) skal der være en friløbsdiode; spændingen ved afbrydelse uden diode '
        'er L·di/dt:')
    S.r('L.rel := 50 mH', 't.off := 1 us', 'V.spids := L.rel*I.c/t.off', 'V.spids = kV')

    S.h('3. MOSFET som kontakt – gatedrev, skiftetid og tab')
    S.r('V.DS := 48 V', 'I.D := 10 A', 'R.ds := 15 mΩ', 'Q.g := 30 nC', 'Q.gd := 10 nC')
    S.r('V.drv.g := 10 V', 'V.pl := 4.5 V', 'R.g := 10 Ω', 'f.sw := 100 kHz')
    S.t('Gatestrømmen i Miller-plateauet bestemmer skiftetiden: Ig = (Vdrv − Vplateau)/Rg, '
        't.sw ≈ Qgd/Ig.')
    S.r('I.g := (V.drv.g - V.pl)/R.g', 'I.g =', 't.sw := Q.gd/I.g', 't.sw = ns')
    S.r('P.cond := I.D^2*R.ds*0.5', 'P.cond = W', 'P.sw := V.DS*I.D*t.sw*f.sw', 'P.sw = W')
    S.r('P.gd := Q.g*V.drv.g*f.sw', 'P.gd = mW', 'I.g.avg := Q.g*f.sw', 'I.g.avg = mA')
    S.t('Skiftetab og ledningstab som funktion af gatemodstanden (duty cycle 50 %):')
    S.r('qgd := Q.gd/C', 'dv := (V.drv.g - V.pl)/V', 'pcond := P.cond/W', 'vi := V.DS*I.D/W', 'fs := f.sw/Hz')
    S.p('xy', ys=['vi*qgd*r/dv*fs', 'pcond + vi*qgd*r/dv*fs'], x='r', xmin='1', xmax='50',
        title='MOSFET: skiftetab (rød) og samlet tab (blå) [W] mod Rg [Ω]', width=440, height=230)

    S.h('4. Fællesemitterforstærker med spændingsdeler')
    S.t('Designregler: V.E ≈ V.cc/10, V.CE ≈ V.cc/2, strøm i deleren ≈ 10·Ib. Små-signal: '
        're = V.T/Ic, Av = −Rc∥RL/(re + Re.ub), hvor Re.ub er den ikke-afkoblede del af Re.')
    S.r('V.s := 12 V', 'I.C := 1 mA', 'β := 200', 'V.T := 25.85 mV', 'R.L := 10 kΩ')
    S.r('V.E := V.s/10', 'R.E := V.E/I.C', 'R.E = Ω', 'R.C := (V.s/2 - V.E)/I.C', 'R.C = kΩ')
    S.r('V.B := V.E + V.be', 'I.div := 10*I.C/β', 'R.2 := V.B/I.div', 'R.2 = kΩ',
        'R.1 := (V.s - V.B)/(I.div + I.C/β)', 'R.1 = kΩ')
    S.t('Normalisering til E24 og efterregning af arbejdspunktet (Thevenin-ækvivalent af basisdeleren):')
    S.r('R.1n := Enorm(R.1/Ω, E24)*Ω', 'R.2n := Enorm(R.2/Ω, E24)*Ω', 'R.En := Enorm(R.E/Ω, E24)*Ω',
        'R.Cn := Enorm(R.C/Ω, E24)*Ω')
    S.r('R.1n = kΩ', 'R.2n = kΩ', 'R.En = Ω', 'R.Cn = kΩ')
    S.r('V.th := V.s*R.2n/(R.1n + R.2n)', 'R.th := R.1n*R.2n/(R.1n + R.2n)',
        'I.Cq := β*(V.th - V.be)/(R.th + (β + 1)*R.En)', 'I.Cq = mA')
    S.r('V.CEq := V.s - I.Cq*R.Cn - I.Cq*(β + 1)/β*R.En', 'V.CEq =')
    S.r('r.e := V.T/I.Cq', 'r.e = Ω', 'R.e.ub := 100 Ω', 'A.v := -(R.Cn*R.L/(R.Cn + R.L))/(r.e + R.e.ub)',
        'A.v =')
    S.r('R.in := 1/(1/R.1n + 1/R.2n + 1/((β + 1)*(r.e + R.e.ub)))', 'R.in = kΩ', 'R.ud := R.Cn', 'R.ud = kΩ')
    S.t('Nedre grænsefrekvens fra koblingskondensatoren på indgangen og emitterafkoblingen:')
    S.r('C.in := 1 uF', 'C.E := 100 uF', 'f.in := 1/(2*π*R.in*C.in)', 'f.in = Hz')
    S.r('f.E := 1/(2*π*C.E*(R.e.ub + r.e))', 'f.E = Hz')
    S.t('Eksakt: emitterimpedansen er Re.ub + Re ∥ 1/(jωCE), så forstærkningen er '
        'Av·(re + Re.ub)/(re + Re.ub + Re ∥ 1/(jωCE)).')
    S.r('av := A.v', 'fi := f.in/Hz', 'ze := (r.e + R.e.ub)/Ω', 'ren := R.En/Ω', 'ce := C.E/F')
    S.m('A.f(f) := av*(1i*f/fi)/(1 + 1i*f/fi)*ze/(ze + ren/(1 + 2i*π*f*ren*ce))')
    S.p('bode', ys=['A.f(f)'], x='f', xmin='0.1', xmax='1e5', title='Fællesemitter: frekvensgang ved lave '
        'frekvenser', width=440, height=300)
    return S


if __name__ == '__main__':
    import os
    sheet().build(os.path.dirname(os.path.abspath(__file__)), 'Transistor_LED_Switch', formats=('mpad',))
