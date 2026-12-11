"""Rundtur gennem .sm (SMath), .xmcd (Mathcad 15) og .mpad: formler, resultater, tekst, grafer,
globale definitioner, områder og indeks skal komme uændret tilbage.

    python tests/t_formats.py
"""
import os
import sys
import tempfile
import warnings

warnings.simplefilter('ignore')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mathpad.document import Document, Region  # noqa: E402
from mathpad import formats  # noqa: E402

SRC = ['a := 5 m', 'b := 2 s', 'v := a/b', 'v = km/hr', 'f(x) := x^2 + 1', 'f(3) =', 'i := 0 .. 4',
       'w[i] := 2*i', 'w =', 'w[2] =', 'M := [1, 2; 3, 4]', 'M^-1 =', '|M| =', 'M^T =', 'int(x^2, x, 0, 1) =',
       'diff(sin(x), x) →', 'sum(k, k, 1, 100) =', 'x.max := -3.5', 'x.max^2 =', 'F := 10 kg*g', 'F = kN',
       'g1 ≡ 2', 'c := (a + b)/(2 - 1)', 'h := g1*3', 'h =', 'z := 3 + 4i', '|z| =', 'arg(z) = deg',
       's.t := "tekst"', 'k := 0, 2 .. 10', 'k =', 'R := 4.7 kΩ', 'C := 100 nF', '1/(2*π*R*C) = kHz',
       'if(3 > 2, 1, 0) =', 'sqrt(2)/2 =', 'Ω.x := 1']
TEXT = 'Hej verden\nLinje 2 med æøå'
PLOT = {'type': 'bode', 'ys': ['1/(1 + 1i*f/1000)'], 'x': 'f', 'xmin': '10', 'xmax': '1e5', 'title': 'Test'}


def results(doc):
    res = doc.calculate()
    maths = sorted((r for r in doc.regions if r.kind == 'math'), key=lambda r: (r.y, r.x))
    return [(r.text, res[r.id].ok, res[r.id].error, repr(res[r.id].blocks)) for r in maths]


def main():
    doc = Document()
    for k, s in enumerate(SRC):
        doc.regions.append(Region('math', 20, 20 + 30 * k, s))
    doc.regions.append(Region('text', 400, 20, TEXT))
    doc.regions.append(Region('plot', 400, 100, plot=dict(PLOT)))
    ref = results(doc)
    fails = [f'original: {t!r} fejler: {e}' for t, ok, e, _ in ref if not ok]
    tmp = tempfile.mkdtemp()
    for ext in ('sm', 'xmcd', 'mpad'):
        path = os.path.join(tmp, 'rundtur.' + ext)
        formats.save(doc, path)
        d2 = formats.load(path)
        got = results(d2)
        if len(got) != len(ref):
            fails.append(f'{ext}: {len(got)} formler, forventede {len(ref)}')
        for (t0, _, _, b0), (t1, ok1, e1, b1) in zip(ref, got):
            if not ok1:
                fails.append(f'{ext}: {t0!r} -> {t1!r} fejler: {e1}')
            elif b0 != b1:
                fails.append(f'{ext}: {t0!r} -> {t1!r} giver {b1}, forventede {b0}')
        texts = [r.text for r in d2.regions if r.kind == 'text']
        if texts != [TEXT]:
            fails.append(f'{ext}: tekstregioner {texts!r}')
        plots = [r.plot for r in d2.regions if r.kind == 'plot']
        if len(plots) != 1 or any(plots[0].get(k) != v for k, v in PLOT.items()):
            fails.append(f'{ext}: graf {plots}')
    # en formel rettet i SMath/Mathcad (her: 5 m -> 7 m) skal vinde over den gemte PyMathPad-tekst
    for ext, old, new in (('sm', '>5<', '>7<'), ('xmcd', '>5<', '>7<')):
        path = os.path.join(tmp, 'rundtur.' + ext)
        with open(path, encoding='utf-8') as f:
            xml = f.read()
        if old not in xml:
            fails.append(f'{ext}: fandt ikke tallet 5 i filen')
            continue
        with open(path, 'w', encoding='utf-8') as f:
            f.write(xml.replace(old, new, 1))
        first = next(r.text for r in sorted(formats.load(path).regions, key=lambda r: (r.y, r.x))
                     if r.kind == 'math')
        if first.replace(' ', '') != 'a:=7m':
            fails.append(f'{ext}: rettet formel læst som {first!r}, forventede "a := 7 m"')
    for f in fails:
        print('  FEJL ', f)
    print(f't_formats: {len(SRC)} formler, tekst og graf gennem .sm, .xmcd og .mpad')
    print('RESULTAT: OK' if not fails else f'RESULTAT: {len(fails)} fejl')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
