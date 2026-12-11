"""Kør alle tests (hver i sin egen proces, uden vinduer) og afslut med fejlkode, hvis noget fejler.

    python tests/run_all.py            # alle hurtige tests
    python tests/run_all.py --slow     # også responstest og genopbygning af eksempler

En test fejler, hvis processen ikke afslutter normalt, hvis den skriver en Traceback,
eller hvis dens forventede slutlinje mangler.
"""
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# (script, tekst der skal stå i output, antal "FEJL"-linjer der forventes)
# Testene med forventede værdier bruger tests/_check.py og slutter med "RESULTAT: OK".
TESTS = [
    ('tests/t_engine.py', 'RESULTAT: OK', 0),     # grundlæggende: enheder, funktioner, matricer, calculus
    ('tests/t_mcfuncs.py', 'RESULTAT: OK', 0),    # FFT, transformationer, filtre, komplekse integraler
    ('tests/t_ode.py', 'RESULTAT: OK', 0),        # differentialligninger og grænseværdier
    ('tests/t_stats.py', 'RESULTAT: OK', 0),      # statistik og fordelinger
    ('tests/t_formats.py', 'RESULTAT: OK', 0),    # rundtur .sm/.xmcd/.mpad
    ('tests/t_compat.py', 'RESULTAT: OK', 0),     # kompatibilitet (enheder, j, if, frekvenssweep)
    ('tests/t_typing.py', None, 0),               # indtastning med mørkt Windows-tema
    ('tests/t_fuzz.py', 'færdig', 0),             # halvfærdige formler må ikke vælte programmet
]
SLOW = [
    ('tests/t_responsive.py', 'Hjaelp', 0),
    ('examples/build_all.py', 'Fejl i alt: 0', 0),
]


def run(script, expect, nfejl):
    env = dict(os.environ, QT_QPA_PLATFORM='offscreen', PYTHONIOENCODING='utf-8', PYTHONUNBUFFERED='1',
               PYTHONWARNINGS='ignore')
    t0 = time.time()
    p = subprocess.run([sys.executable, script], cwd=ROOT, env=env, capture_output=True,
                       text=True, encoding='utf-8', errors='replace', timeout=1800)
    out = p.stdout + p.stderr
    problems = []
    # Qt kan gå ned under nedlukning efter os._exit på Windows; det tæller ikke, hvis testen nåede til ende
    if p.returncode != 0 and not (expect and expect in out):
        problems.append(f'afsluttede med kode {p.returncode}')
    if 'Traceback' in out:
        problems.append('Traceback i output')
    if expect and expect not in out:
        problems.append(f'mangler "{expect}"')
    n = out.count('FEJL')
    if n != nfejl:
        problems.append(f'{n} FEJL-linjer (forventet {nfejl})')
    return problems, out, time.time() - t0


def main():
    tests = TESTS + (SLOW if '--slow' in sys.argv else [])
    failed = 0
    for script, expect, nfejl in tests:
        problems, out, dt = run(script, expect, nfejl)
        status = 'OK ' if not problems else 'FEJLET'
        print(f'{status:7} {script:28} {dt:6.1f} s  {"; ".join(problems)}', flush=True)
        if problems:
            failed += 1
            tail = '\n'.join(out.strip().splitlines()[-25:])
            print('        ' + tail.replace('\n', '\n        '))
    print(f'\n{len(tests) - failed} af {len(tests)} tests bestået')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
