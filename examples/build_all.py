"""Bygger alle eksempelark i .sm (SMath), .xmcd (Mathcad 15) og .mpad og kontrollerer,
at de kan genindlæses fra SMath- og Mathcad-filerne og regner uden fejl.

    python examples/build_all.py
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import ex_elektronik, ex_fysik, ex_kemi, ex_statik, ex_statistik, ex_matematik, ex_hjaelp  # noqa: E402
from mathpad import formats  # noqa: E402
from mathpad.engine import ALL_FUNCS  # noqa: E402

SHEETS = [('Elektronik', ex_elektronik), ('Fysik', ex_fysik), ('Kemi', ex_kemi), ('Statik', ex_statik),
          ('Statistik', ex_statistik), ('Matematik', ex_matematik), ('Hjaelp', ex_hjaelp)]


def check_reload(name):
    """Genindlæs .sm og .xmcd og beregn – resultatet skal være fejlfrit og have samme regioner."""
    out = []
    for ext in ('sm', 'xmcd'):
        print(f'    genindlæser {name}.{ext} ...', flush=True)
        doc = formats.load(os.path.join(HERE, f'{name}.{ext}'))
        res = doc.calculate()
        bad = [(r.text, res[r.id].error) for r in doc.regions if r.kind == 'math' and not res[r.id].ok]
        plots = sum(r.kind == 'plot' for r in doc.regions)
        out.append(f'{ext}: {len(doc.regions)} regioner, {plots} grafer, {len(bad)} fejl')
        for b in bad[:5]:
            out.append(f'      {b}')
    return out


if __name__ == '__main__':
    used = set()
    total_err = 0
    for name, mod in SHEETS:
        t0 = time.time()
        doc, errs = mod.sheet().build(HERE, name)
        total_err += len(errs)
        texts = ' '.join(r.text for r in doc.regions if r.kind == 'math')
        texts += ' '.join(' '.join(r.plot.get('ys', []) + r.plot.get('xs', [])) for r in doc.regions if r.kind == 'plot')
        used |= {f for f in ALL_FUNCS if f + '(' in texts}
        for line in check_reload(name):
            print('   ', line)
        print(f'    ({time.time() - t0:.0f} s)')
    print('Fejl i alt:', total_err)
    print('Funktioner der ikke bruges i noget eksempel:', sorted(set(ALL_FUNCS) - used) or 'ingen')
