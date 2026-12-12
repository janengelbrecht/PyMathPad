# Ændringslog

## Ikke udgivet

### Nyt
- **Programmer:** `program(...)` med lokale tildelinger `x := …`, `if`/`otherwise`, `while`, `for` (over område, vektor eller SMath-formen med init/betingelse/skridt), `break`, `continue`, `return`, `onerror`; vises som Mathcad-programmer med lodret streg og ←. Logiske funktioner `and or xor not` og kædede uligheder `a <= x <= b`.
- **Solve-blokke:** `Given` med `Find`, `Minerr`, `Maximize`, `Minimize` og `Odesolve` (også funktioner af en blok, `F(p) := Find(x)`, og flervariabel-tildeling `[a; b] := Find(a, b)`).
- **Mathcad-import:** programmer, solve-blokke, kopierede regioner (`<provenance>`), `M⟨j⟩`, `and/or`, subscripts med punktum (`I.100.472`, `ΔP.p.`); deaktiverede formler vises som tekst; beregningsrækkefølgen følger formlernes grundlinje som i Mathcad.
- **SMath-import:** programblokke (`line`, `while`, `for`, `if`), `&`/`|`, ORIGIN = 1; variable kan bruges i en funktion, selv om de defineres efter den.
- Strenge i matricer, `col row concat strlen substr num2str str2num error eval IsString IsScalar IsArray`, enheden `dm`.
- **Mathcads automatiske vektorisering:** `v^2`, `a/v`, `v/w`, `v ± skalar` og skalarfunktioner som `sqrt(v)`, `sin(v)` regnes element for element (som i Mathcad 15).
- `int` og `diff` virker på funktioner med løkker, betingelser og numeriske funktioner fra `Odesolve` (Piecewise, implementerede funktioner eller differenskvotient/punktvis integration).
- Hjælpefilen har et nyt afsnit om programmer, solve-blokke og strenge.

### Rettet
- `root` virker nu også for funktioner med programmer, `if` eller integraler indeni (numerisk sekantmetode, når et symbolsk udtryk ikke kan dannes), og bruger en lokal variabel som gæt.
- `csort`/`rsort` respekterer ORIGIN og kan sortere rækker med tekst og enheder.
- `rkfixed`/`Rkadapt` gav NaN, når et negativt tal blev opløftet i en brøkpotens (fx `x^(16/7)` med x < 0); sådanne punkter regnes nu præcist. ODE-højresider evalueres hurtigere.
- `Odesolve`/`odesolve` går ikke længere i stå på ikke-glatte ligninger (fx `sqrt(|Δp|)`): der skiftes til en stiv løser og til sidst fast skridtlængde.
- `sum(f(n), n, a, b)` i et ark, hvor `n` også er en områdevariabel, gav en vektor i stedet for summen; summer af matricer virker.
- Store if-programmer i `root`, ODE-løsere og grafer blev meget langsomme at forberede (symbolsk forenkling af betingelserne).
- `Maximize`/`Minimize` stoppede for tidligt ved flade målfunktioner; `Minerr` minimerer nu de egentlige residualer.
- Udtryk uden `=` (fx en funktionsskabelon `f(x, a, b)`) giver ikke længere fejl for navne uden værdi – som i Mathcad.
- Områder må have op til 250.000 elementer (før 100.000).
- `otherwise(break)` i en funktion (Mathcads måde at skrive "ikke defineret her") kan nu integreres og bruges i `root`.
- `root` er op til flere gange hurtigere (sekantmetode på en oversat funktion i stedet for `nsolve`; fsolve kun som reserve), og sympy-funktioner oversættes uden docstring.
- `Maximize`/`Minimize` med meget dyre målfunktioner giver det bedste fundne punkt efter 60 s i stedet for at regne i timevis, og et enkelt prøvepunkt, hvor målfunktionen ikke kan beregnes, stopper ikke længere optimeringen. Ved uligheder efterpoleres med en gradientfri metode, så ikke-glatte målfunktioner (root, if-programmer) når helt op til maksimum.
- `root` returnerer gættet, når det allerede er en rod (også når funktionen bliver kompleks lige ved siden af).
- `tan`, `cot`, `sec`, `csc` i en eksakt pol (fx `tan(π/2)`) giver et stort endeligt tal som i Mathcad i stedet for "ikke numerisk".
- Ark fra Mathcad: `γ` er Eulers konstant, når den ikke er defineret i arket (som i Mathcad); i egne ark er `γ` et almindeligt navn.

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
