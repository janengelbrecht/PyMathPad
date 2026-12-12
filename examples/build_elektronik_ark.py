"""Bygger elektronik-beregningsarkene (Sallen-Key-filter + 10 ingeniørark) som .mpad og kontrollerer,
at de kan genindlæses og regner uden fejl.

    python examples/build_elektronik_ark.py              # alle ark
    python examples/build_elektronik_ark.py sallenkey    # kun ark hvis modulnavn indeholder teksten
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import ex_sallenkey, ex_opamp, ex_stroemforsyning, ex_smps, ex_termisk, ex_transistor  # noqa: E402
import ex_timer555, ex_transmissionslinje, ex_adc, ex_stoej, ex_rf_tilpasning  # noqa: E402
from mathpad import formats  # noqa: E402

SHEETS = [
    ('SallenKey_Filter', ex_sallenkey),
    ('OpAmp_Forstaerkere', ex_opamp),
    ('Lineaer_Stroemforsyning', ex_stroemforsyning),
    ('Switchmode_Buck_Boost', ex_smps),
    ('Termisk_Design', ex_termisk),
    ('Transistor_LED_Switch', ex_transistor),
    ('RC_og_555_Timer', ex_timer555),
    ('Transmissionslinjer_PCB', ex_transmissionslinje),
    ('ADC_DAC_Sampling', ex_adc),
    ('Stoejberegning', ex_stoej),
    ('RF_Impedanstilpasning', ex_rf_tilpasning),
]


def check_reload(name):
    doc = formats.load(os.path.join(HERE, f'{name}.mpad'))
    res = doc.calculate()
    bad = [(r.text, res[r.id].error) for r in doc.regions if r.kind == 'math' and not res[r.id].ok]
    plots = sum(r.kind == 'plot' for r in doc.regions)
    return len(doc.regions), plots, bad


if __name__ == '__main__':
    pick = sys.argv[1] if len(sys.argv) > 1 else ''
    total = 0
    for name, mod in SHEETS:
        if pick and pick.lower() not in mod.__name__.lower():
            continue
        t0 = time.time()
        doc, errs = mod.sheet().build(HERE, name, formats=('mpad',))
        n, p, bad = check_reload(name)
        total += len(errs) + len(bad)
        print(f'    genindlæst: {n} regioner, {p} grafer, {len(bad)} fejl ({time.time() - t0:.0f} s)')
        for b in bad[:5]:
            print('      ', b)
    print('Fejl i alt:', total)
