# Bidrag til PyMathPad

Tak fordi du vil hjælpe! Fejlrapporter, forslag og pull requests er velkomne.

## Kom i gang

    git clone <repo-url>
    cd PyMathPad
    python -m venv .venv
    .venv\Scripts\activate          # Windows  (Linux/macOS: source .venv/bin/activate)
    pip install -r requirements.txt
    python main.py

## Tests

Alle tests køres med

    python tests/run_all.py

De bruger Qt's `offscreen`-platform, så der åbnes ingen vinduer. Enkelte tests kan køres direkte, fx `python tests/t_stats.py`.

Tilføjer du en funktion, så

1. læg den i den rette modul (`mcfuncs.py` signal/special, `stats.py` statistik, `ode.py` differentialligninger, ellers `engine.py`),
2. tilføj den til den relevante test under `tests/` med en forventet værdi, fx
   `('dnorm(0, 0, 1) =', '0.3989422804014327')`. Den forventede værdi skrives som et PyMathPad-udtryk
   (gerne med enhed, fx `'98.0665 N'`), som `Sym('2*x + 1')` for symbolske resultater eller som
   `Err('tekst')` når formlen skal give en fejl. Beregn referencen uafhængigt (scipy, lommeregner,
   lærebog) – kopiér den ikke fra programmets eget output,
3. vis den i hjælpefilen `examples/ex_hjaelp.py` – `python examples/ex_hjaelp.py` melder, hvis en funktion mangler et eksempel,
4. byg eksemplerne igen: `python examples/build_all.py` (skal ende med `Fejl i alt: 0`).

## Kodestil

- Brugerfladen, fejlmeddelelser og kommentarer er på dansk.
- Funktioner med Mathcad-navne skal følge Mathcads konventioner (argumentrækkefølge, ORIGIN, skalering).
- Store numeriske beregninger laves med numpy/scipy; sympy bruges til det symbolske.

## Fejlrapporter

Vedhæft gerne den .mpad-, .sm- eller .xmcd-fil, der giver fejlen, og skriv hvilken version af Python og PySide6 du bruger.
