"""Termisk design: junction-temperatur, køleplade, MOSFET-tab med temperaturafhængig Rds(on) og transient."""
from sheetbuilder import Sheet


def sheet():
    S = Sheet('Termisk design af effekthalvledere',
              'Beregning af junction-temperatur gennem den termiske modstandskæde junction → kapsel → '
              'køleplade → omgivelser, valg af køleplade, MOSFET-tab hvor Rds(on) stiger med temperaturen '
              '(løses som en ligning) og transient opvarmning ved pulserende effekt.')

    S.h('1. Statisk termisk kæde')
    S.t('Tj = Ta + P·(Rth,jc + Rth,cs + Rth,sa). Termiske modstande i K/W, temperaturer i °C.')
    S.r('P := 15', 'T.a := 45', 'T.j.max := 150', 'k.sik := 0.8')
    S.r('R.jc := 1.2', 'R.cs := 0.3', 'R.sa := 3.0')
    S.r('T.j := T.a + P*(R.jc + R.cs + R.sa)', 'T.j =', 'T.c := T.j - P*R.jc', 'T.c =', 'T.s := T.a + P*R.sa',
        'T.s =')
    S.t('Krævet køleplade, når Tj skal holdes under k.sik·Tj,max (sikkerhedsmargin):')
    S.r('T.j.dim := k.sik*T.j.max', 'T.j.dim =', 'R.sa.max := (T.j.dim - T.a)/P - R.jc - R.cs', 'R.sa.max =')
    S.r('P.max := (T.j.dim - T.a)/(R.jc + R.cs + R.sa)', 'P.max =')
    S.p('xy', ys=['T.a + p*(R.jc + R.cs + R.sa)', 'T.a + p*(R.jc + R.cs + 1.5)', 'T.j.dim'], x='p', xmin='0',
        xmax='40', title='Tj [°C] mod effekt [W]: Rsa = 3 K/W (rød), 1,5 K/W (blå), grænse (grøn)',
        width=460, height=240)

    S.h('2. Køleplade ved naturlig konvektion (tommelfingerregel)')
    S.t('For en sortanodiseret aluminiumsplade gælder groft Rsa ≈ 50/√A [K/W] med A i cm² (begge sider). '
        'Arealet der kræves for R.sa.max:')
    S.r('A.kp := (50/R.sa.max)^2', 'A.kp =')
    S.t('Kobberareal på printplade som køleflade: Rth ≈ 1/(h·2A) med varmeovergangstal h ≈ 12 W/(m²K) '
        '(naturlig konvektion + stråling, begge sider). Gælder kun hvis kobberet er tykt nok til at '
        'sprede varmen (≥ 70 µm eller flere lag med vias).')
    S.r('h := 12', 'A.pcb := 6', 'R.pcb := 1/(h*2*A.pcb*1e-4)', 'R.pcb =',
        'A.pcb.min := 1/(h*2*R.sa.max)*1e4', 'A.pcb.min =')

    S.h('3. MOSFET – tab med temperaturafhængig Rds(on)')
    S.t('Rds(on) stiger ca. α = 0,6 %/K over 25 °C. Ledningstabet afhænger derfor af Tj, som igen afhænger af '
        'tabet. Ligevægten Tj = Ta + Rth·P(Tj) findes med root.')
    S.r('R.ds25 := 0.010', 'α := 0.006', 'I.D := 20', 'D := 0.6', 'P.sw := 1.5', 'R.th := 2.5')
    S.m('R.ds(T) := R.ds25*(1 + α*(T - 25))')
    S.m('P.mos(T) := I.D^2*R.ds(T)*D + P.sw')
    S.r('T.eq := root(T.a + R.th*P.mos(T) - T, T, 25, 400)', 'T.eq =', 'P.mos(T.eq) =')
    S.t('Termisk løbskhed: Ligevægten findes kun, hvis R.th·dP/dT < 1. Kritisk termisk modstand:')
    S.r('R.th.krit := 1/(I.D^2*R.ds25*α*D)', 'R.th.krit =')
    S.p('xy', ys=['T.a + R.th*P.mos(T)', 'T'], x='T', xmin='25', xmax='200',
        title='Ligevægt: Ta + Rth·P(Tj) (rød) skærer Tj (blå)', width=420, height=240)

    S.h('4. Transient termisk impedans')
    S.t('En simpel Foster-model med to RC-led: Zth(t) = Σ Ri·(1 − e^(−t/τi)). Ved en enkelt effektpuls '
        'af længden tp er temperaturstigningen P·Zth(tp).')
    S.r('R.1 := 0.4', 'τ.1 := 0.002', 'R.2 := 0.8', 'τ.2 := 0.05')
    S.m('Z.th(t) := R.1*(1 - exp(-t/τ.1)) + R.2*(1 - exp(-t/τ.2))')
    S.r('P.pk := 100', 't.p := 0.01', 'ΔT.puls := P.pk*Z.th(t.p)', 'ΔT.puls =')
    S.t('Gentagne pulser med duty cycle δ (tilnærmelse): Zth ≈ δ·Rth + (1 − δ)·Zth(tp).')
    S.r('δ := 0.1', 'Z.rep := δ*(R.1 + R.2) + (1 - δ)*Z.th(t.p)', 'ΔT.rep := P.pk*Z.rep', 'ΔT.rep =')
    S.p('xy', ys=['Z.th(t)'], x='t', xmin='1e-5', xmax='1', xlog=True,
        title='Zth,jc(t) [K/W] – transient termisk impedans', width=420, height=230)
    S.t('Opvarmning og afkøling ved én puls af længden t.p:')
    S.m('ΔT(t) := if(t < t.p, P.pk*Z.th(t), P.pk*(Z.th(t) - Z.th(t - t.p)))')
    S.p('xy', ys=['ΔT(t)'], x='t', xmin='0', xmax='0.2', npts=500, title='ΔTj(t) [K] ved enkelt puls',
        width=420, height=220)
    return S


if __name__ == '__main__':
    import os
    sheet().build(os.path.dirname(os.path.abspath(__file__)), 'Termisk_Design', formats=('mpad',))
