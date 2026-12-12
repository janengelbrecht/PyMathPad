# PyMathPad

Matematisk regneark i Python/PySide6 i stil med **Mathcad 15** og **SMath Studio**: frit placerede regioner, live genberegning oppefra og ned, SI-enheder, matricer, symbolsk og numerisk beregning – og læsning/skrivning af `.sm`- og `.xmcd`-filer.

- **Matematisk notation mens du skriver** – `2^x`, brøker, rodtegn, integraler og matricer vises straks korrekt.
- **Enheder overalt** – `R := 4.7 kΩ`, `f = kHz`; forkerte dimensioner giver en fejl.
- **Symbolsk og numerisk** – `→` for eksakte resultater (sympy), `=` for tal (numpy/scipy).
- **Ingeniørværktøjer** – differentialligninger (ODE/PDE, stive systemer, randværdiproblemer), Laplace/Fourier/z-transformationer, FFT, Butterworth/Chebyshev-filterdesign, komplekse kurveintegraler, statistik og 17 sandsynlighedsfordelinger, regression og splines.
- **Alle Mathcad/SMath-graftyper** – X-Y, polar, kompleks plan, Nyquist, Bode, Smith-kort, 3D-flade, kontur, 3D-kurve, vektorfelt, søjler og histogram.
- **Eksempelark og komplet hjælpefil** inden for elektronik, fysik, kemi, statik, statistik og matematik – i både SMath- og Mathcad-format.

Brugerfladen er på dansk.

## Installation

Kræver Python 3.10 eller nyere.

    git clone <repo-url> PyMathPad
    cd PyMathPad
    python -m venv .venv
    .venv\Scripts\activate              # Linux/macOS: source .venv/bin/activate
    pip install -r requirements.txt

Alternativt installeres programmet som pakke med kommandoen `pymathpad`:

    pip install .

## Start

    python main.py                      # tomt ark
    python main.py examples/Statik.sm   # åbn en SMath-, Mathcad- eller .mpad-fil
    pymathpad                           # efter pip install .

På Windows kan man også dobbeltklikke på `PyMathPad.bat`.
## Brug

Klik på arket for at sætte det røde kors, og skriv. Mens du skriver, vises udtrykket straks i matematisk notation (`2^x` som potens, `a/b` som brøk, manglende dele som □); den lineære tekst står i et lille felt under formlen. Enter afslutter, Esc fortryder, dobbeltklik redigerer. Et `"` starter et tekstområde. Paletterne til højre og menuen Indsæt indsætter skabeloner og grafer. Arket beregnes i baggrunden, så programmet svarer, også mens store ark regnes og tegnes.

| Tast | Handling |
|---|---|
| `:` | `:=` (definition) |
| `\` | √ |
| Ctrl+. | → (symbolsk evaluering) |
| Ctrl+M / Ctrl+T | ny matematik- / tekstregion |
| Ctrl+2 | X-Y-graf |
| Ctrl+E / Ctrl+U | indsæt funktion / enhed |
| F9 | genberegn |
| Ctrl+hjul | zoom |
| F1 / Shift+F1 | kort oversigt / komplet hjælpefil |

| Funktion | Syntaks |
|---|---|
| Definition / global | `x := 5 m`, `g1 ≡ 9.82` (`:` giver `:=`) |
| Funktion | `f(x) := x^2 + 1` |
| Numerisk / i enhed | `x =`, `F = kN` |
| Symbolsk | `(x+1)^2 →` (eller `->`, Ctrl+.) |
| Område / indeks | `i := 0 .. 10`, `t := 0, 0.1 .. 1`, `v[i] := i^2` |
| Matrix | `M := [1, 2; 3, 4]`, `M^T`, `M^-1`, `|M|`, `col(M, j)` (Mathcad M⟨j⟩), `row(M, i)`, `[a; b] := v` |
| Programmer | `f(n) := program(s := 0, for(k, 1 .. n, s := s + k), s)` – `x := …` er lokal tildeling (Mathcad ←). `if(c, a)` / `otherwise(b)` (Mathcad "a if c", "b otherwise"), `if(c, a, b)`, `while(c, krop)`, `for(i, område eller vektor, krop)`, `break`, `continue`, `return(x)`, `onerror(alternativ, udtryk)`, `and or xor not`. Et program direkte i arket (SMath `line`) definerer sine variable i arket |
| Solve-blokke | `Given`, derefter betingelser som `x^2 + y^2 == 4`, `0 <= x <= 3`, og `Find(x, y)`, `Minerr(x, y)`, `Maximize(f, x)`, `Minimize(f, x)` (gæt defineres før `Given`); `F(p) := Find(x)` giver en funktion af blokken. Differentialligninger: `Given`, `y'(t) == -y(t)`, `y(0) == 1`, `y := Odesolve(t, 10)` |
| Strenge | `concat strlen substr num2str str2num error`; strenge kan stå i matricer, og `csort`/`rsort` sorterer rækker med tekst og enheder |
| Alle rødder (også komplekse) | `solve(x^4 + 1, x) =`, `solve(a == b, x)`, `polyroots(v)`, `root(f, x, a, b)` |
| Transformationer | `laplace(f, t, s) →`, `ilaplace(F, s, t) →` (også `invlaplace`), `fourier(f, t, ω) →`, `ifourier(F, ω, t) →`, `ztrans(f, n, z) →`, `iztrans(F, z, n) →`. Variablene kan udelades (standard t/s, t/ω, n/z) |
| FFT (Mathcad-konvention) | `fft(v)`/`ifft(c)`: reelle data, faktor 1/√n, +i, halvt spektrum (n/2+1). `FFT`/`IFFT`: faktor 1/n, −i. `cfft`/`icfft`, `CFFT`/`ICFFT`: komplekse vektorer og matricer, fuldt spektrum. `npfft`/`npifft`: numpy-konvention |
| Analoge filtre | `butterworth(fc, fs, Ac, As)`, `chebyshev(fc, fs, Ac, As)` (Chebyshev type I). fc = pasbåndskant i Hz med dæmpning Ac dB, fs = stopbåndskant i Hz med mindst As dB. fs > fc giver lavpas, fs < fc højpas. Resultat: matrix med kolonnerne [b, a], hvor række k er koefficienten til sᵏ (s i rad/s). Med `"sos"` som 5. argument: én række `[b0 b1 b2 a0 a1 a2]` pr. 2. ordens sektion |
| Filterhjælpere | `tf(M, s) →` giver H(s), `freqs(M, f)` giver H(j2πf), `bilinear(M, Fs)` giver digitale koefficienter (række k = z⁻ᵏ), `freqz(D, f, Fs)`, `filterorder("butter"/"cheby", fc, fs, Ac, As)` |
| Komplekse integraler | `int(f, z, a, b)` med komplekse grænser (ret linje), `cint(f, z, z0, r)` ∮ mod uret langs \|z−z0\| = r (symbolsk via residuer), `pathint(f, z, v)` langs polygon gennem punkterne i v, `residue(f, z, z0)` |
| Differentialligninger | `odesolve(y''(t) + y(t) = 0, y, t, 0, 10, y(0) = 1, y'(0) = 0)` giver en funktion y(t). Begyndelses- og randværdiproblemer (betingelser i begge ender), systemer (`[x'(t) = ...; y'(t) = ...]`, `[x; y]`) og metoder `"rk45" "rk23" "dop853" "radau" "bdf" "lsoda"`. `dsolve(...) →` symbolsk |
| Mathcad-ODE-løsere | `rkfixed Rkadapt Bulstoer Radau Stiffb Stiffr AdamsBDF BDF` med signaturen `(y0, x1, x2, n, D)` og `D(x, Y) := [Y[1]; -Y[0]]`. Resultat: [x, y0, y1, ...] |
| Partielle differentialligninger | `pdesolve(diff(u(x,t),t) = diff(u(x,t),x,2), u, x, t, 0, 1, 0, 0.1, u(x,0) = sin(π*x), u(0,t) = 0, u(1,t) = 0)` (1. og 2. orden i tid), `multigrid(M, n)`, `relax(a, b, c, d, e, f, u, rjac)` |
| Grænseværdier | `limit(f, x, a)`, `limit(f, x, a, "right")`, `pdiff(f, x)` |
| Beskrivende statistik | `mean median mode gmean hmean var Var stdev Stdev skew kurt percentile quantile range cumsum corr cvar hist histogram` |
| Fordelinger | `d… p… q… r…` for `norm lnorm unif exp t chisq F gamma beta weibull logis cauchy binom pois geom nbinom hypergeom`, fx `pnorm(x, μ, σ)`, `qt(0.975, 10)`, `rbinom(100, 10, 0.3)`; `seed rnd rand` |
| Test og kombinatorik | `tconf ttest1 ttest2 chisqtest combin permut` |
| Regression og tilpasning | `slope intercept line stderr rsquared regress polyfit polyval linfit genfit expfit lnfit logfit pwrfit sinfit lgsfit` |
| Interpolation og udglatning | `linterp lspline pspline cspline interp ksmooth medsmooth predict csort rsort` |
| Specialfunktioner | `erf erfc Gamma Φ J0 J1 Jn(m,x) Y0 Y1 Yn I0 I1 In K0 K1 Kn csgn` |
| Polynomiedivision | `polydiv(p, q, x) →` giver [kvotient; rest]; `polydiv(vp, vq) =` med koefficientvektorer (laveste grad først) |
| Calculus | `int(f, x, a, b)`, `diff(f, x)`, `diff(f, x, n)`, `sum(f, i, a, b)`, `product(...)` |
| Funktioner | `ln log10 log(x,b) sqrt cbrt nthroot recip abs sin cos tan cot asin acos atan acot sinh cosh tanh atan2 if ...` |
| Lineær algebra | `lsolve eigenvals eigenvecs det inverse identity rand augment stack submatrix tr rank cross dot norme` |
| Grafer | Indsæt → Graf: X-Y (linje, punkter, trappe, stolper, søjler, flade; log-akser), polar, kompleks plan, Nyquist, Bode, Smith-kort (Z eller Γ), 3D-flade, kontur, 3D-kurve, vektorfelt, søjlediagram, histogram. Dobbeltklik for indstillinger |

Store numeriske matricer regnes med numpy (500×500: invers, lsolve og produkt på få sekunder).

## Eksempler og hjælpefil

`examples/` indeholder ark i `.sm` (SMath), `.xmcd` (Mathcad 15) og `.mpad`: **Elektronik**, **Fysik**, **Kemi**, **Statik**, **Statistik**, **Matematik** og **Hjaelp** – den komplette hjælpefil med et levende eksempel på hver funktion (Hjælp → Hjælpefil, Shift+F1). Arkene genereres af `ex_*.py` og bygges alle med

    python examples/build_all.py

## Filformater

| Format | Læs | Skriv |
|---|---|---|
| `.mpad` (eget, JSON) | ja | ja |
| SMath Studio `.sm` | ja | ja |
| Mathcad 15 `.xmcd` | ja | ja |
| Mathcad Prime `.mcdx` | ja (matematik og tekst) | nej – gem som `.xmcd`, som Prime kan konvertere |

Begrænsninger: Alle grafindstillinger gemmes i .sm- og .xmcd-filerne og genindlæses fuldt ud af PyMathPad. SMath viser X-Y- og 3D-grafer; Mathcad viser en tekstnote. Funktioner, der kun findes i PyMathPad (fx odesolve med betingelser som argumenter, pdesolve, filterdesign og flere statistikfunktioner), beregnes ikke af SMath/Mathcad selv. Mathcad-programmer og SMath-programblokke (`line`, `while`, `for`, `if`) samt solve-blokke (Given/Find/Minerr/Maximize/Minimize/Odesolve) importeres og beregnes. Mathcad-grafer og billeder importeres ikke, og deaktiverede Mathcad-formler vises som tekst. SMath-ark får ORIGIN = 1 (SMath tæller fra 1). SMaths symbolske regning med udefinerede variable (fx `x[1]` uden at x er defineret, eller vektorer af polynomier i en udefineret variabel) og matricer, hvis elementer er matricer, understøttes ikke. I ark importeret fra Mathcad er γ Eulers konstant, når arket ikke selv definerer γ (som i Mathcad).

## Tests

    python tests/run_all.py            # alle tests (uden vinduer, Qt offscreen)
    python tests/run_all.py --slow     # også responstest og genopbygning af alle eksempelark

De fleste tests sammenligner hver formel med en forventet værdi (beregnet uafhængigt med numpy/scipy eller eksakte løsninger) – se `tests/_check.py`. Testene køres automatisk på GitHub (Linux og Windows) ved hvert push – se `.github/workflows/tests.yml`.

## Struktur

    mathpad/parser.py    lineær syntaks -> AST
    mathpad/engine.py    beregningsmotor (sympy/numpy/scipy)
    mathpad/mcfuncs.py   FFT, filterdesign, specialfunktioner
    mathpad/ode.py       differentialligninger (odesolve, pdesolve, Mathcad-løsere)
    mathpad/stats.py     statistik, fordelinger, regression, splines
    mathpad/plots.py     alle graftyper
    mathpad/units.py     SI-enhedssystem
    mathpad/formats.py   .sm / .xmcd / .mcdx
    mathpad/render.py    matematikgengivelse (matplotlib mathtext)
    mathpad/gui.py       PySide6-brugerflade
    main.py              startscript
    examples/            eksempelark (.sm/.xmcd/.mpad) og scripts, der genererer dem
    tests/               tests; run_all.py kører dem alle

## Bidrag

Fejlrapporter og forslag modtages gerne som issues. Se [CONTRIBUTING.md](CONTRIBUTING.md) for hvordan man kører tests og tilføjer funktioner, og [CHANGELOG.md](CHANGELOG.md) for ændringer.

## Licens

[MIT](LICENSE). Mathcad er et varemærke tilhørende PTC, og SMath Studio tilhører SMath LLC; PyMathPad er et uafhængigt projekt, der kan læse og skrive deres filformater.
