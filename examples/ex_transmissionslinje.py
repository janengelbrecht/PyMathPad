"""Transmissionslinjer og printbaner: microstrip/stripline-impedans, refleksion, Smith-kort og strømkapacitet."""
from sheetbuilder import Sheet


def sheet():
    S = Sheet('Transmissionslinjer og printbaner',
              'Karakteristisk impedans af microstrip og stripline (IPC-2141-tilnærmelser), udbredelseshastighed '
              'og forsinkelse, refleksion, VSWR og return loss, indgangsimpedans af en linje med vilkårlig '
              'belastning (Smith-kort) og den nødvendige banebredde for en given strøm (IPC-2221).')

    S.h('1. Microstrip (bane på yderlag over stelplan)')
    S.t('Z0 = 87/√(εr + 1,41)·ln(5,98·h/(0,8·w + t)), gyldig for 0,1 < w/h < 2,0 og 1 < εr < 15. '
        'Effektiv permittivitet εeff ≈ (εr + 1)/2 + (εr − 1)/2·(1 + 12h/w)^(−1/2).')
    S.r('ε.r := 4.3', 'h := 0.2', 'w := 0.35', 't := 0.035')
    S.t('Mål i mm. Banebredde w, dielektrikumtykkelse h og kobbertykkelse t (35 µm = 1 oz).')
    S.m('Z.ms(w) := 87/sqrt(ε.r + 1.41)*ln(5.98*h/(0.8*w + t))')
    S.r('Z.ms(w) =', 'ε.eff := (ε.r + 1)/2 + (ε.r - 1)/2/sqrt(1 + 12*h/w)', 'ε.eff =')
    S.r('c.0 := 299792458', 'v.p := c.0/sqrt(ε.eff)', 'v.p =', 't.pd := 1e12/v.p*1e-3', 't.pd =')
    S.t('t.pd i ps/mm. Banebredden der giver 50 Ω findes med root:')
    S.r('w.50 := root(Z.ms(x) - 50, x, 0.05, 2*h)', 'w.50 =')

    S.h('2. Stripline (bane mellem to stelplaner)')
    S.t('Z0 = 60/√εr·ln(4b/(0,67π(0,8w + t))), hvor b er afstanden mellem stelplanerne.')
    S.r('b := 0.5')
    S.m('Z.sl(w) := 60/sqrt(ε.r)*ln(4*b/(0.67*π*(0.8*w + t)))')
    S.r('Z.sl(w) =', 'w.50.sl := root(Z.sl(x) - 50, x, 0.02, b)', 'w.50.sl =', 't.pd.sl := 1e9*sqrt(ε.r)/c.0',
        't.pd.sl =')
    S.p('xy', ys=['Z.ms(x)', 'Z.sl(x)', '50'], x='x', xmin='0.05', xmax='1', title='Z0 [Ω] mod banebredde '
        '[mm]: microstrip (rød), stripline (blå)', width=440, height=240)

    S.h('3. Hvornår er en bane en transmissionslinje?')
    S.t('Tommelfingerregel: Banen skal behandles som transmissionslinje (og termineres), når dens '
        'forsinkelse er mere end ca. 1/6 af signalets stigetid.')
    S.r('t.r := 1', 'l.krit := t.r*1000/(6*t.pd)', 'l.krit =')
    S.t('t.r i ns, l.krit i mm. Signalets båndbredde (knæfrekvens): f.knee ≈ 0,35/t.r.')
    S.r('f.knee := 0.35/(t.r*1e-9)', 'f.knee =')

    S.h('4. Refleksion, VSWR og return loss')
    S.r('Z.0 := 50', 'Z.L := 75 + 25i')
    S.r('Γ := (Z.L - Z.0)/(Z.L + Z.0)', '|Γ| =', 'arg(Γ) = deg')
    S.r('VSWR := (1 + |Γ|)/(1 - |Γ|)', 'VSWR =', 'RL := -20*log10(|Γ|)', 'RL =', 'ML := -10*log10(1 - |Γ|^2)',
        'ML =')
    S.t('RL = return loss [dB], ML = mismatch-tab [dB] (effekt der reflekteres i stedet for at nå lasten).')

    S.h('5. Indgangsimpedans af en tabsfri linje')
    S.t('Z.in = Z0·(ZL + j·Z0·tan βl)/(Z0 + j·ZL·tan βl), β = 2πf/v. Linjelængden l i mm.')
    S.r('l := 150', 'f.0 := 500e6')
    S.m('Z.in(f) := Z.0*(Z.L + 1i*Z.0*tan(2*π*f*l*1e-3/v.p))/(Z.0 + 1i*Z.L*tan(2*π*f*l*1e-3/v.p))')
    S.r('Z.in(f.0) =', 'λ.0 := v.p/f.0*1000', 'λ.0 =', 'l/λ.0 =')
    S.t('Kvartbølgetransformator: en λ/4-linje med Z.q = √(Z0·R.L) tilpasser en reel last R.L til Z0.')
    S.r('R.L := 200', 'Z.q := sqrt(Z.0*R.L)', 'Z.q =', 'l.q := λ.0/4', 'l.q =')
    S.pp(('smith', dict(ys=['Z.in(f)'], x='f', xmin='1e6', xmax='1e9', xlog=True, z0='50',
                        title='Z.in(f), 1 MHz – 1 GHz', width=320, height=320)),
         ('xy', dict(ys=['-20*log10(|(Z.in(f) - Z.0)/(Z.in(f) + Z.0)|)'], x='f', xmin='1e6', xmax='1e9',
                     xlog=True, title='Return loss [dB] set fra kilden', width=360, height=320)))

    S.h('6. Banebredde for en given strøm (IPC-2221)')
    S.t('I = k·ΔT^0,44·A^0,725 med A i mil² (k = 0,048 for yderlag, 0,024 for inderlag). Tværsnittet '
        'omregnes til banebredde ud fra kobbertykkelsen.')
    S.r('I := 3', 'ΔT := 20', 'k.ext := 0.048', 'k.int := 0.024', 't.mil := t/0.0254')
    S.r('A.ext := (I/(k.ext*ΔT^0.44))^(1/0.725)', 'A.ext =', 'w.ext := A.ext/t.mil*0.0254', 'w.ext =')
    S.r('A.int := (I/(k.int*ΔT^0.44))^(1/0.725)', 'w.int := A.int/t.mil*0.0254', 'w.int =')
    S.t('w i mm. Banens modstand og spændingsfald (kobber ρ = 1,72·10⁻⁸ Ωm ved 20 °C):')
    S.r('L.bane := 100', 'R.bane := 1.72e-8*L.bane*1e-3/(w.ext*1e-3*t*1e-3)', 'R.bane =',
        'U.fald := I*R.bane', 'U.fald =', 'P.bane := I^2*R.bane', 'P.bane =')
    S.p('xy', ys=['(i/(k.ext*ΔT^0.44))^(1/0.725)/t.mil*0.0254', '(i/(k.int*ΔT^0.44))^(1/0.725)/t.mil*0.0254'],
        x='i', xmin='0.1', xmax='10', title='Banebredde [mm] mod strøm [A], ΔT = 20 K: yder (rød), inder (blå)',
        width=460, height=240)
    return S


if __name__ == '__main__':
    import os
    sheet().build(os.path.dirname(os.path.abspath(__file__)), 'Transmissionslinjer_PCB', formats=('mpad',))
