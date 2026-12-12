"""Op-amp-forstærkere: forstærkning, båndbredde, slew rate, offset og støj."""
from sheetbuilder import Sheet


def sheet():
    S = Sheet('Op-amp-forstærkere – dimensionering',
              'Arket dimensionerer inverterende og ikke-inverterende forstærkere med en reel op-amp: '
              'forstærkning, båndbredde ud fra GBW, effektbåndbredde ud fra slew rate, udgangsoffset og '
              'udgangsstøj. Ret værdierne i afsnit 1 – resten regnes automatisk.')

    S.h('1. Op-amp-data og kredsløb')
    S.r('GBW := 10 MHz', 'A.0 := 100000', 'SR := 5 V/us', 'V.os := 1 mV')
    S.r('I.b := 50 nA', 'e.n := 10e-9', 'i.n := 1e-12', 'V.sup := 15 V')
    S.t('e.n i V/√Hz og i.n i A/√Hz. Kredsløbsværdier:')
    S.r('R.i := 10 kΩ', 'R.f := 100 kΩ', 'V.in := 0.5 V', 'f.sig := 20 kHz')

    S.h('2. Forstærkning')
    S.t('Inverterende: G = −Rf/Ri. Ikke-inverterende (Rg = Ri til stel): G = 1 + Rf/Ri. Støjforstærkningen '
        '(noise gain) NG = 1 + Rf/Ri bestemmer båndbredden i begge tilfælde.')
    S.r('G.inv := -R.f/R.i', 'G.inv =', 'G.ni := 1 + R.f/R.i', 'G.ni =', 'NG := 1 + R.f/R.i')
    S.r('20*log10(|G.inv|) =', '20*log10(G.ni) =', 'V.ud := G.ni*V.in', 'V.ud =')
    S.t('Endelig åbensløjfeforstærkning giver en lille forstærkningsfejl: G.reel = G/(1 + NG/A.0).')
    S.r('G.reel := G.ni/(1 + NG/A.0)', 'G.reel =', 'ε.G := 100*(1 - G.reel/G.ni)', 'ε.G =')

    S.h('3. Båndbredde og slew rate')
    S.r('f.3dB := GBW/NG', 'f.3dB = kHz', 'τ := 1/(2*π*f.3dB)', 't.r := 2.2*τ', 't.r = us')
    S.t('Effektbåndbredde: den højeste frekvens hvor udgangen kan svinge fuldt sinusformet med amplituden Vp '
        'uden at begrænses af slew rate: f.p = SR/(2π·Vp).')
    S.r('V.p := V.ud', 'f.p := SR/(2*π*V.p)', 'f.p = kHz', 'SR.min := 2*π*f.sig*V.p', 'SR.min = V/us')
    S.r('OK.SR := if(SR > SR.min, "SR er tilstrækkelig", "SR for lille")', 'OK.SR =')
    S.r('OK.BW := if(f.3dB > 10*f.sig, "BW OK (> 10·f.sig)", "BW for lille")', 'OK.BW =')

    S.h('4. Frekvensgang med én-polet op-amp-model')
    S.t('A(f) = A0/(1 + j·f·A0/GBW). Lukket sløjfe: inverterende H = −(Rf/Ri)/(1 + NG/A), ikke-inverterende '
        'H = G/(1 + NG/A). Graferne bruger tal uden enheder (Hz).')
    S.r('gb := GBW/Hz', 'ng := NG', 'g.i := -R.f/R.i')
    S.m('A.ol(f) := A.0/(1 + 1i*f*A.0/gb)')
    S.r('H.inv(f) := g.i/(1 + ng/A.ol(f))', 'H.ni(f) := ng/(1 + ng/A.ol(f))')
    S.r('|H.ni(gb/ng)| =', '20*log10(|H.ni(gb/ng)|/ng) =')
    S.pp(('bode', dict(ys=['A.ol(f)', 'H.ni(f)', 'H.inv(f)'], x='f', xmin='1', xmax='1e8',
                       title='Åben sløjfe (rød), ikke-inv. (blå), inv. (grøn)', width=420, height=320)),
         ('xy', dict(ys=['20*log10(|A.ol(f)|)', '20*log10(ng)'], x='f', xmin='1', xmax='1e8', xlog=True,
                     title='Sløjfeforstærkning = afstand mellem kurverne [dB]', width=320, height=320)))

    S.h('5. Udgangsoffset (DC-fejl)')
    S.t('Offsetspændingen forstærkes med NG; biasstrømmen giver Ib·Rf. En kompensationsmodstand '
        'Rc = Ri ∥ Rf i den ikke-inverterende indgang fjerner biasbidraget (tilbage er offsetstrømmen).')
    S.r('V.o.os := V.os*NG', 'V.o.os = mV', 'V.o.b := I.b*R.f', 'V.o.b = mV', 'V.o.tot := V.o.os + V.o.b',
        'V.o.tot = mV')
    S.r('R.c := R.i*R.f/(R.i + R.f)', 'R.c = kΩ')

    S.h('6. Udgangsstøj')
    S.t('Bidrag ved udgangen (spektraltæthed): e.n·NG, i.n·Rf og modstandsstøjen fra Ri og Rf. '
        'Støjbåndbredden for et 1. ordens system er π/2·f.3dB.')
    S.r('k.B := 1.380649e-23', 'T.K := 300', 'r.i := R.i/Ω', 'r.f := R.f/Ω')
    S.r('e.o.en := e.n*NG', 'e.o.in := i.n*r.f', 'e.o.R := sqrt(4*k.B*T.K*r.f + 4*k.B*T.K*r.i*(r.f/r.i)^2)')
    S.r('e.o := sqrt(e.o.en^2 + e.o.in^2 + e.o.R^2)', 'e.o =', 'B.n := π/2*f.3dB/Hz', 'B.n =')
    S.r('V.n.rms := e.o*sqrt(B.n)*V', 'V.n.rms = uV', 'SNR := 20*log10(V.ud/sqrt(2)/V.n.rms)', 'SNR =')
    S.p('xy', ys=['sqrt((e.n*(1 + x/r.i))^2 + (i.n*x)^2 + 4*k.B*T.K*x*(1 + x/r.i))'], x='x', xmin='100',
        xmax='1e7', xlog=True, ylog=True, title='Udgangsstøj [V/√Hz] som funktion af Rf (Ri fast)',
        width=440, height=240)

    S.h('7. Andre standardkoblinger')
    S.t('Differensforstærker med R1 = R3 og R2 = R4: Vout = (R2/R1)(V2 − V1). Modstandstolerance δ giver '
        'en CMRR på cirka (1 + R2/R1)/(4δ).')
    S.r('R.1 := 10 kΩ', 'R.2 := 47 kΩ', 'δ := 0.01', 'G.d := R.2/R.1', 'G.d =')
    S.r('CMRR := (1 + G.d)/(4*δ)', '20*log10(CMRR) =')
    S.t('Instrumentationsforstærker (tre op-amps): G = 1 + 2R/RG.')
    S.r('R.ia := 24.7 kΩ', 'G.ia := 100', 'R.G := 2*R.ia/(G.ia - 1)', 'R.G = Ω')
    S.t('Inverterende integrator: Vout = −1/(R·C)·∫Vin dt, enhedsforstærkningsfrekvens f.u = 1/(2πRC).')
    S.r('R.int := 10 kΩ', 'C.int := 10 nF', 'f.u := 1/(2*π*R.int*C.int)', 'f.u = kHz')
    return S


if __name__ == '__main__':
    import os
    sheet().build(os.path.dirname(os.path.abspath(__file__)), 'OpAmp_Forstaerkere', formats=('mpad',))
