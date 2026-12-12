"""RF: LC-resonans, impedanstilpasning med L- og π-netværk, luftspoler og skin-effekt."""
from sheetbuilder import Sheet


def sheet():
    S = Sheet('RF – resonans, impedanstilpasning og spoler',
              'Resonanskreds og godhed, tilpasning af en last til en kilde med et L-netværk og et π-netværk '
              '(med frekvensgang og Smith-kort), dimensionering af en enkeltlags luftspole og skin-dybde.')

    S.h('1. LC-resonanskreds')
    S.r('L := 1 uH', 'C := 100 pF', 'R.s := 0.5 Ω')
    S.r('f.0 := 1/(2*π*sqrt(L*C))', 'f.0 = MHz', 'Z.k := sqrt(L/C)', 'Z.k = Ω')
    S.r('Q.s := Z.k/R.s', 'Q.s =', 'BW := f.0/Q.s', 'BW = kHz')
    S.t('Parallelkreds: Spolens seriemodstand R.s svarer til en parallelmodstand R.p = Q²·R.s ved resonans.')
    S.r('R.par := Q.s^2*R.s', 'R.par = kΩ')
    S.r('l := L/H', 'c := C/F', 'rs := R.s/Ω')
    S.m('Z.par(f) := 1/(1/(rs + 2i*π*f*l) + 2i*π*f*c)')
    S.p('xy', ys=['|Z.par(f)|'], x='f', xmin='10e6', xmax='22e6', npts=600,
        title='|Z| [Ω] for parallelkreds omkring resonans', width=440, height=230)

    S.h('2. L-netværk – tilpasning af to reelle impedanser')
    S.t('Netværkets Q bestemmes af forholdet: Q = √(R.høj/R.lav − 1). Seriegrenen ligger på den lave side '
        '(X.s = Q·R.lav), parallelgrenen på den høje side (X.p = R.høj/Q). Her lavpasvarianten: '
        'serie-L og parallel-C.')
    S.r('R.kilde := 50 Ω', 'R.last := 300 Ω', 'f.t := 100 MHz')
    S.r('R.lav := min(R.kilde, R.last)', 'R.høj := max(R.kilde, R.last)')
    S.r('Q.L := sqrt(R.høj/R.lav - 1)', 'Q.L =', 'X.s := Q.L*R.lav', 'X.s = Ω', 'X.p := R.høj/Q.L', 'X.p = Ω')
    S.r('L.s := X.s/(2*π*f.t)', 'L.s = nH', 'C.p := 1/(2*π*f.t*X.p)', 'C.p = pF')
    S.r('BW.L := f.t/Q.L', 'BW.L = MHz')
    S.t('Kontrol: impedansen set fra kilden (serie-L mod kilden, C parallelt med lasten):')
    S.r('ls := L.s/H', 'cp := C.p/F', 'rl := R.last/Ω', 'r0 := R.kilde/Ω')
    S.m('Z.L(f) := 2i*π*f*ls + 1/(1/rl + 2i*π*f*cp)')
    S.r('Z.L(f.t/Hz) =', 'Γ.L(f) := (Z.L(f) - r0)/(Z.L(f) + r0)')
    S.t('Ved 10 % afvigelse fra designfrekvensen er tilpasningen ikke længere perfekt:')
    S.r('Z.L(0.9*f.t/Hz) =', '|Γ.L(0.9*f.t/Hz)| =', '-20*log10(|Γ.L(0.9*f.t/Hz)|) =')

    S.h('3. π-netværk – frit valgt Q (smallere båndbredde)')
    S.t('π-netværket opfattes som to L-netværk ryg mod ryg via en virtuel modstand R.v = R.høj/(Q² + 1) '
        'lavere end begge. Q vælges større end L-netværkets Q.')
    S.r('Q.π := 5', 'R.v := R.høj/(Q.π^2 + 1)', 'R.v = Ω', 'Q.2 := sqrt(R.lav/R.v - 1)', 'Q.2 =')
    S.r('X.C1 := R.høj/Q.π', 'X.C2 := R.lav/Q.2', 'X.Lπ := Q.π*R.v + Q.2*R.v')
    S.r('C.1 := 1/(2*π*f.t*X.C1)', 'C.1 = pF', 'C.2 := 1/(2*π*f.t*X.C2)', 'C.2 = pF', 'L.π := X.Lπ/(2*π*f.t)',
        'L.π = nH')
    S.t('C.1 sidder ved den høje impedans (lasten), C.2 ved kilden. Impedans set fra kilden:')
    S.r('c1 := C.1/F', 'c2 := C.2/F', 'lp := L.π/H')
    S.m('Z.π(f) := 1/(2i*π*f*c2 + 1/(2i*π*f*lp + 1/(1/rl + 2i*π*f*c1)))')
    S.r('Z.π(f.t/Hz) =', 'Γ.π(f) := (Z.π(f) - r0)/(Z.π(f) + r0)')
    S.pp(('xy', dict(ys=['-20*log10(|Γ.L(f)|)', '-20*log10(|Γ.π(f)|)'], x='f', xmin='50e6', xmax='150e6',
                     npts=500, title='Return loss [dB]: L-netværk (rød), π-netværk (blå)', width=380, height=300,
                     aymin='0', aymax='40')),
         ('smith', dict(ys=['Z.L(f)', 'Z.π(f)'], x='f', xmin='50e6', xmax='150e6', z0='50',
                        title='Z set fra kilden, 50–150 MHz', width=300, height=300)))

    S.h('4. Enkeltlags luftspole (Wheeler)')
    S.t('L [µH] = d²·N²/(18·d + 40·ℓ) med diameter d og længde ℓ i tommer – omregnet til mm: '
        'L [µH] = (d/25,4)²·N²/(18·d/25,4 + 40·ℓ/25,4). Nøjagtighed ca. 1 % for ℓ > 0,4·d.')
    S.r('d := 10', 'ℓ := 15', 'N := 12')
    S.m('L.w(N) := (d/25.4)^2*N^2/(18*d/25.4 + 40*ℓ/25.4)')
    S.r('L.w(N) =', 'L.mål := 0.5', 'N.mål := root(L.w(x) - L.mål, x, 1, 200)', 'N.mål =')
    S.t('Trådlængde og jævnstrømsmodstand for kobbertråd med diameter d.tr [mm]:')
    S.r('d.tr := 0.8', 'l.tr := π*d*N/1000', 'l.tr =', 'R.dc := 1.72e-8*l.tr/(π*(d.tr*1e-3/2)^2)', 'R.dc =')

    S.h('5. Skin-effekt')
    S.t('Strømmen løber i et lag med tykkelsen δ = √(ρ/(π·f·μ0)). Når δ er lille i forhold til '
        'tråddiameteren, er AC-modstanden ≈ R.dc·d/(4δ).')
    S.r('ρ := 1.72e-8', 'μ.0 := 4*π*1e-7')
    S.m('δ(f) := sqrt(ρ/(π*f*μ.0))')
    S.r('δ(50)*1000 =', 'δ(1e6)*1e6 =', 'δ(100e6)*1e6 =')
    S.r('R.ac := R.dc*d.tr*1e-3/(4*δ(f.t/Hz))', 'R.ac =', 'Q.spole := 2*π*f.t/Hz*L.w(N)*1e-6/R.ac', 'Q.spole =')
    S.p('xy', ys=['δ(f)*1e6'], x='f', xmin='10', xmax='1e9', xlog=True, ylog=True,
        title='Skin-dybde i kobber [µm] mod frekvens [Hz]', width=420, height=230)
    return S


if __name__ == '__main__':
    import os
    sheet().build(os.path.dirname(os.path.abspath(__file__)), 'RF_Impedanstilpasning', formats=('mpad',))
