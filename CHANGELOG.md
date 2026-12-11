# Ændringslog

## 0.2.0 – 2026-12-11

### Nyt
- **Grafer:** X-Y (linje, punkter, trappe, stolper, søjler, flade, log-akser), polar, kompleks plan, Nyquist, Bode, Smith-kort (Z eller Γ), 3D-flade, kontur, 3D-kurve, vektorfelt, søjlediagram og histogram. Alle indstillinger gemmes i .sm og .xmcd.
- **Differentialligninger:** `odesolve` (begyndelses- og randværdiproblemer, systemer, stive metoder), `dsolve`, `pdesolve` (linjemetoden), Mathcad-løserne `rkfixed Rkadapt Bulstoer Radau Stiffb Stiffr AdamsBDF BDF`, `multigrid` og `relax`.
- **Statistik:** d/p/q/r-funktioner for 17 fordelinger, beskrivende statistik, test (`tconf ttest1 ttest2 chisqtest`), regression og kurvetilpasning, splines, udglatning og prediktion.
- **Signalbehandling:** FFT-familien med Mathcad-konventioner, `butterworth` og `chebyshev` (koefficientmatricer), `tf freqs freqz bilinear filterorder`.
- **Transformationer og komplekse integraler:** `laplace ilaplace fourier ifourier ztrans iztrans`, `cint pathint residue`, int med komplekse grænser.
- **Specialfunktioner:** erf, Γ, Beta, Bessel J/Y/I/K, Heaviside, Dirac, Kronecker.
- **Live matematisk notation:** udtrykket vises i matematisk notation mens man skriver (`2^x` som potens, brøker, rodtegn, □ for manglende dele).
- **Eksempelark** i .sm, .xmcd og .mpad: Elektronik, Fysik, Kemi, Statik, Statistik, Matematik og en komplet hjælpefil (Hjælp → Hjælpefil).
- Beregningen kører i baggrunden, og regioner tegnes i bidder, så programmet altid svarer.

### Rettet
- `|Z|` af en kompleks størrelse med enhed bevarer enheden.
- SMath-import af `range(v)` (blev forvekslet med områdeoperatoren).
- Indekseret tildeling over store områder (O(n²) → O(n)).
- Numeriske integraler med uendelige grænser (`int(exp(-x), x, 0, ∞) =`) gav NaN.
- Komplekse tal som `3 + 4i` i ark, hvor `i` også er en områdevariabel, kom forkert tilbage fra .sm. Den originale formeltekst gemmes nu sammen med et fingeraftryk i .sm/.xmcd og bruges, så længe formlen ikke er rettet i SMath/Mathcad.

### Tests
- Testene sammenligner nu hver formel med en uafhængigt beregnet forventet værdi (`tests/_check.py`); `tests/run_all.py` kører dem alle og bruges af GitHub Actions.

### Ændret
- `fft`/`ifft` følger nu Mathcads konvention (faktor 1/√n, halvt spektrum). Den tidligere numpy-adfærd hedder `npfft`/`npifft`.
