"""Lineær strømforsyning: transformer, broensretter, glatning, regulator og køling."""
from sheetbuilder import Sheet


def sheet():
    S = Sheet('Lineær strømforsyning – transformer, ensretter og regulator',
              'Dimensionering af en klassisk lineær forsyning: transformer → broensretter → '
              'glattekondensator → lineær regulator (fx LM317). Arket finder kondensator, '
              'transformerspænding, regulatorens effekttab og modstandene til udgangsspændingen.')

    S.h('1. Krav')
    S.r('V.ud := 12 V', 'I.ud := 1 A', 'f.net := 50 Hz', 'V.net := 230 V')
    S.r('V.do := 2.5 V', 'V.D := 0.9 V', 'ΔV.r := 2 V', 'k.net := 0.9')
    S.t('V.do = regulatorens dropout, V.D = diodespænding pr. diode, ΔV.r = tilladt rippel (p-p) på '
        'glattekondensatoren, k.net = laveste netspænding relativt til nominel (−10 %).')

    S.h('2. Glattekondensator')
    S.t('Ved helbølgeensretning lades kondensatoren op med 2·f.net. Med konstant belastningsstrøm er '
        'ripplen ΔV ≈ I/(2·f·C). Mere præcist aflades C i tiden t.d = (1/(2f))·(1 − θ/π), hvor θ er '
        'ledevinklen – den simple formel er på den sikre side.')
    S.r('C.min := I.ud/(2*f.net*ΔV.r)', 'C.min = uF')
    S.r('E6 := [1.0; 1.5; 2.2; 3.3; 4.7; 6.8]')
    S.m('Eop(x, E) := program(d := floor(log10(x)), m := x/10^d, b := 10, for(k, rows(E) - 1 .. 0, '
        'b := if(E[k] >= m*(1 - 1e-9), E[k], b)), b*10^d)')
    S.r('C.g := Eop(C.min/F, E6)*F', 'C.g = uF', 'ΔV.akt := I.ud/(2*f.net*C.g)', 'ΔV.akt =')
    S.t('Rippelstrømmen i kondensatoren er typisk 2–3 gange belastningsstrømmen (rms) – vælg en type, der '
        'tåler det.')
    S.r('I.rip := 2.5*I.ud', 'I.rip =')

    S.h('3. Transformerspænding')
    S.t('Mindste spænding på kondensatoren (dalen) skal være V.ud + V.do ved lav netspænding. '
        'Topværdien er V.sek·√2 − 2·V.D (to dioder leder i broen).')
    S.r('V.min := V.ud + V.do', 'V.top := V.min + ΔV.akt', 'V.sek := (V.top + 2*V.D)/(sqrt(2)*k.net)',
        'V.sek =')
    S.r('V.top.nom := sqrt(2)*V.sek - 2*V.D', 'V.top.nom =', 'V.top.max := sqrt(2)*1.1*V.sek - 2*V.D',
        'V.top.max =')
    S.t('Transformerens VA-mærkning: ved kondensatorindgang er sekundærstrømmen (rms) ca. 1,8·I.ud.')
    S.r('S.tr := V.sek*1.8*I.ud', 'S.tr = W', 'n.tr := V.net/V.sek', 'n.tr =')
    S.t('Dioderne skal tåle spærrespændingen V.top.max og en middelstrøm på I.ud/2 hver (gennem to '
        'dioder ad gangen), samt indkoblingsstrømmen til C.')
    S.r('V.RRM := 1.5*V.top.max', 'V.RRM =', 'I.F.avg := I.ud/2', 'I.F.avg =')

    S.h('4. Spændingskurve på glattekondensatoren')
    S.t('Idealiseret: kondensatoren følger den ensrettede sinus op til toppen og aflades derefter lineært '
        'med I/C, indtil sinussen igen er højere.')
    S.r('V.tp := V.top.nom/V', 'dV.dt := I.ud/C.g/(V/s)', 'T.h := 1/(2*f.net/Hz)')
    S.m('v.rect(t) := V.tp*|sin(2*π*f.net/Hz*t)|')
    S.m('v.C(t) := max(v.rect(t), V.tp - dV.dt*mod(t - T.h/2, T.h))')
    S.p('xy', ys=['v.rect(t)', 'v.C(t)', 'V.min/V'], x='t', xmin='0', xmax='0.04', npts=800,
        title='Ensrettet spænding (rød), kondensatorspænding (blå), mindste tilladte (grøn) [V]',
        width=560, height=260)

    S.h('5. LM317 – modstande til udgangsspændingen')
    S.t('V.ud = V.ref·(1 + R2/R1) + I.adj·R2 med V.ref = 1,25 V og I.adj ≈ 50 µA. R1 = 240 Ω sikrer '
        'mindste belastningsstrøm. R2 vælges fra E24 og den faktiske spænding beregnes.')
    S.r('V.ref := 1.25 V', 'I.adj := 50 uA', 'R.1 := 240 Ω')
    S.r('R.2.id := (V.ud - V.ref)/(V.ref/R.1 + I.adj)', 'R.2.id = Ω')
    S.r('E24 := [1.0; 1.1; 1.2; 1.3; 1.5; 1.6; 1.8; 2.0; 2.2; 2.4; 2.7; 3.0; 3.3; 3.6; 3.9; 4.3; 4.7; 5.1; 5.6; '
        '6.2; 6.8; 7.5; 8.2; 9.1]')
    S.m('Enorm(x, E) := program(d := floor(log10(x)), m := x/10^d, b := 10, for(k, 0 .. rows(E) - 1, '
        'b := if(abs(ln(m/E[k])) < abs(ln(m/b)), E[k], b)), b*10^d)')
    S.r('R.2 := Enorm(R.2.id/Ω, E24)*Ω', 'R.2 = Ω', 'V.ud.akt := V.ref*(1 + R.2/R.1) + I.adj*R.2',
        'V.ud.akt =')
    S.p('xy', ys=['1.25*(1 + r/240) + 50e-6*r'], x='r', xmin='0', xmax='5000',
        title='LM317: udgangsspænding [V] som funktion af R2 [Ω] (R1 = 240 Ω)', width=440, height=230)

    S.h('6. Effekttab og køling af regulatoren')
    S.t('Værst tænkelige tab er ved høj netspænding: middelspændingen på kondensatoren minus udgangen '
        'gange strømmen.')
    S.r('V.in.avg := V.top.max - ΔV.akt/2', 'P.reg := (V.in.avg - V.ud)*I.ud', 'P.reg = W')
    S.r('T.j.max := 125', 'T.a := 40', 'R.th.jc := 5', 'R.th.cs := 0.5')
    S.r('R.th.tot := (T.j.max - T.a)/(P.reg/W)', 'R.th.tot =', 'R.th.sa := R.th.tot - R.th.jc - R.th.cs',
        'R.th.sa =')
    S.t('R.th i K/W. Køleprofilen skal have en termisk modstand på højst R.th.sa.')
    S.r('η := V.ud*I.ud/(V.in.avg*I.ud)', 'η =')
    return S


if __name__ == '__main__':
    import os
    sheet().build(os.path.dirname(os.path.abspath(__file__)), 'Lineaer_Stroemforsyning', formats=('mpad',))
