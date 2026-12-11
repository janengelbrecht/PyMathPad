"""Kompatibilitetstest: enheder på resultat, komplekse tal med j, frekvenssweep, if og
brugerfunktioner med flere parametre, samt grafer – rundtur gennem .sm og .xmcd.

    python tests/t_compat.py
"""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mathpad import formats
from mathpad.document import Document, Region

LINES = [
    'R := 4.7 kΩ', 'C := 10 nF', 'f.c := 1/(2*π*R*C)', 'f.c = kHz',
    'L := 33 uH', 'ω := 2*π*100 kHz', 'Z := R + 1j*ω*L', 'Z =', '|Z| = Ω', 'arg(Z) = deg',
    'Z.par(Z1, Z2) := (Z1*Z2)/(Z1 + Z2)', 'Z.par(R, 1/(1j*ω*C)) =',
    'H(f) := 1/(1 + 1j*2*π*f*R*C)', 'k := 0 .. 4', 'F[k] := 10^(k + 1) Hz', 'H(F[k]) =',
    'G(x) := if(x > 0, x^2, -x)', 'G(-3) =', 'G(2) =',
    'X.c := [1 + 2j, 3; -1j, 4]', 'X.c^-1 =', 'Q := 2.2 pF*1 nH', 'Q =',
]


def values(doc):
    res = doc.calculate()
    out = {}
    maths = sorted((r for r in doc.regions if r.kind == 'math'), key=lambda r: (r.y, r.x))
    for k, r in enumerate(maths):
        rr = res[r.id]
        out[k] = (rr.ok, rr.error, str(rr.blocks), r.text)
    return out


def main():
    doc = Document()
    for k, t in enumerate(LINES):
        doc.regions.append(Region('math', 30, 30 + 30 * k, t))
    doc.regions.append(Region('plot', 400, 30, '', plot={'type': 'bode', 'ys': ['H(f)'], 'x': 'f',
                                                          'xmin': '10', 'xmax': '1e6'}))
    ref = values(doc)
    bad = [(v[3], v[1]) for v in ref.values() if not v[0]]
    print('Original: fejl i', bad or 'ingen')
    tmp = tempfile.mkdtemp()
    fails = 0
    for ext in ('sm', 'xmcd'):
        p = os.path.join(tmp, 'compat.' + ext)
        formats.save(doc, p)
        d2 = formats.load(p)
        got = values(d2)
        plots = [r.plot.get('type') for r in d2.regions if r.kind == 'plot']
        diff = [(ref[k][3], got[k][3], ref[k][2], got[k][2]) for k in ref if k in got and got[k][2] != ref[k][2]]
        missing = [k for k in ref if k not in got]
        print(f'{ext}: {len(got)} formler, grafer {plots}, afvigelser {len(diff)}, mangler {missing}')
        for d in diff[:8]:
            print('    ', d)
        fails += len(diff) + len(missing) + (plots != ['bode'])
    print('RESULTAT:', 'OK' if fails == 0 and not bad else f'{fails} problemer')


if __name__ == '__main__':
    main()
