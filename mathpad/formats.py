"""Import/eksport af SMath Studio (.sm), Mathcad 15 (.xmcd) og Mathcad Prime (.mcdx, kun læsning)."""
from __future__ import annotations
import re
import uuid
import zipfile
import xml.etree.ElementTree as ET

from .parser import (Num, Id, Str, Bin, Neg, Fact, Call, Index, Range, Matrix, Abs, Stmt,
                     stmt_to_text, to_text, parse_statement, ParseError)
from .document import Document, Region, default_plot
from .engine import Settings
from . import units as U
from .latexfmt import plain_number


class FormatError(Exception):
    pass


def local(tag):
    return tag.rsplit('}', 1)[-1] if isinstance(tag, str) else ''


def ftext(el):
    return ''.join(t for t in el.itertext() if isinstance(t, str))


# ---- PyMathPad-grafer gemmes som JSON i en XML-kommentar i regionen, så alle graftyper
#      (polar, Smith, Bode, 3D ...) overlever en tur gennem .sm og .xmcd.
PLOT_TAG = 'pymathpad-plot:'


def _plot_comment(plot):
    import json
    js = json.dumps(plot, ensure_ascii=True).replace('--', '-\\u002d')
    return ET.Comment(PLOT_TAG + js)


def _plot_from(reg):
    import json
    for c in reg:
        if c.tag is ET.Comment and (c.text or '').startswith(PLOT_TAG):
            try:
                return json.loads(c.text[len(PLOT_TAG):])
            except ValueError:
                return None
    return None


# ---- Den originale PyMathPad-tekst gemmes også i en kommentar, så formler der ikke kan skrives
#      entydigt i SMath/Mathcad (fx imaginær enhed 'i' i et ark hvor i også er en områdevariabel)
#      kommer uændret tilbage. Et fingeraftryk af formlens XML sikrer, at kommentaren ignoreres,
#      hvis formlen er rettet i SMath eller Mathcad siden.
TEXT_TAG = 'pymathpad-text:'
_SKIP_FP = {'result', 'resultFormat'}          # resultater skifter ved genberegning – ikke en del af formlen


def _fingerprint(el):
    import hashlib
    parts = []

    def walk(e):
        if not isinstance(e.tag, str) or local(e.tag) in _SKIP_FP:
            return
        parts.append(local(e.tag))
        parts.append((e.text or '').strip())
        parts.extend(f'{local(k)}={e.attrib[k]}' for k in sorted(e.attrib))
        for c in e:
            walk(c)
    walk(el)
    return hashlib.sha1('\x1f'.join(parts).encode('utf-8')).hexdigest()[:16]


def _text_comment(text, math_el):
    import json
    js = json.dumps({'t': text, 'h': _fingerprint(math_el)}, ensure_ascii=True).replace('--', '-\\u002d')
    return ET.Comment(TEXT_TAG + js)


def _text_from(reg, math_el):
    """Den gemte PyMathPad-tekst, hvis formlen er uændret siden PyMathPad skrev den – ellers None."""
    import json
    for c in reg:
        if c.tag is ET.Comment and (c.text or '').startswith(TEXT_TAG):
            try:
                d = json.loads(c.text[len(TEXT_TAG):])
            except ValueError:
                return None
            return d.get('t') if d.get('h') == _fingerprint(math_el) else None
    return None


def _parse_xml(path):
    return ET.parse(path, parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True)))


# ======================================================================
#                                SMath
# ======================================================================
SM_NS = 'http://smath.info/schemas/worksheet/1.0'
SM_OP_IN = {'≤': '<=', '≥': '>=', '≡': '==', '≠': '!=', '·': '*', '×': '*', '÷': '/'}
SM_OP_OUT = {'<=': '≤', '>=': '≥', '==': '≡', '!=': '≠'}
SM_UNIT_IN = {'g': 'gm', 'h': 'hr', '°': 'deg', 'kg': 'kg', 'Ohm': 'Ω'}
SM_UNIT_OUT = {'gm': 'g', 'hr': 'h', 'deg': '°', 'ohm': 'Ω'}


class _Def:
    def __init__(self, lhs, rhs):
        self.lhs, self.rhs = lhs, rhs


def _num_or_id(text):
    if re.fullmatch(r'[0-9]*\.?[0-9]+([eE][+-]?[0-9]+)?', text):
        return Num(text)
    return Id(text)


def sm_rpn_to_ast(elems):
    st = []

    def pop(k):
        if len(st) < k:
            raise FormatError('Ugyldigt SMath-udtryk')
        vals = st[-k:] if k else []
        del st[len(st) - k:]
        return vals

    for e in elems:
        if local(e.tag) != 'e':
            continue
        t = e.get('type')
        v = (e.text or '').strip()
        k = int(e.get('args', '0') or 0)
        style = e.get('style', '')
        if t == 'operand':
            if style == 'unit' or v.startswith("'"):
                v = v.lstrip("'")
                st.append(Id(SM_UNIT_IN.get(v, v)))
            elif style == 'string':
                st.append(Str(v))
            elif v == 'π':
                st.append(Id('π'))
            elif v == 'i' and style == '':
                st.append(Id('i'))
            else:
                st.append(_num_or_id(v))
        elif t == 'bracket':
            continue
        elif t == 'operator':
            if k == 1:
                (a,) = pop(1)
                if v in ('-', '−'):
                    st.append(Neg(a) if not isinstance(a, Num) else Neg(a))
                elif v == '!':
                    st.append(Fact(a))
                elif v == '+':
                    st.append(a)
                else:
                    st.append(Call(v, [a]))
            else:
                args = pop(k)
                if v == ':':
                    st.append(_Def(args[0], args[1]))
                elif v == 'el':
                    st.append(Index(args[0], args[1:]))
                elif v in ('*', '+', '-', '/', '^', '<', '>') or v in SM_OP_IN:
                    op = SM_OP_IN.get(v, v)
                    if op == '*' and len(args) == 2 and isinstance(args[0], Num) and not args[0].imag \
                            and isinstance(args[1], Id) and args[1].name == 'i':
                        st.append(Num(args[0].text, imag=True))
                        continue
                    node = args[0]
                    for b in args[1:]:
                        node = Bin(op, node, b)
                    st.append(node)
                else:
                    st.append(Call(v, args))
        elif t == 'function':
            args = pop(k)
            if v == 'mat':
                rows, cols = int(to_text(args[-2])), int(to_text(args[-1]))
                cells = args[:-2]
                st.append(Matrix([cells[r * cols:(r + 1) * cols] for r in range(rows)]))
            elif v == 'range' and len(args) >= 2:
                st.append(Range(args[0], args[1], args[2] if len(args) > 2 else None))
            elif v == 'el':
                st.append(Index(args[0], args[1:]))
            elif v == 'sys':
                st.append(Call('sys', args))
            elif v == 'abs' and len(args) == 1:
                st.append(Abs(args[0]))
            elif v == 'transpose' and len(args) == 1:
                st.append(Bin('^', args[0], Id('T')))
            else:
                st.append(Call(v, args))
    if len(st) != 1:
        raise FormatError('Ugyldigt SMath-udtryk (stak)')
    return st[0]


def ast_to_sm(n, out, defined):
    def E(t, text, args=None, style=None):
        el = ET.Element('e', {'type': t})
        if args is not None:
            el.set('args', str(args))
        if style:
            el.set('style', style)
        el.text = text
        out.append(el)

    if isinstance(n, Num):
        E('operand', n.text)
        if n.imag:
            E('operand', 'i')
            E('operator', '*', 2)
    elif isinstance(n, Str):
        E('operand', n.text, style='string')
    elif isinstance(n, Id):
        if n.name in U.UNITS and n.name not in defined:
            if n.name == 'g':  # Mathcad-g = tyngdeacceleration -> udtryk
                ast_to_sm(Bin('*', Num('9.80665'), Bin('/', Id('m'), Bin('^', Id('s'), Num('2')))), out, defined)
                return
            nm = SM_UNIT_OUT.get(n.name, n.name)
            if nm.startswith('u') and len(nm) > 1 and nm[1:] in U.UNITS:
                nm = 'μ' + nm[1:]
            E('operand', nm, style='unit')
        elif n.name == 'pi':
            E('operand', 'π')
        else:
            E('operand', n.name)
    elif isinstance(n, Bin):
        ast_to_sm(n.a, out, defined)
        if n.op == '^' and isinstance(n.b, Id) and n.b.name == 'T':
            E('function', 'transpose', 1)
            return
        ast_to_sm(n.b, out, defined)
        E('operator', SM_OP_OUT.get(n.op, n.op), 2)
    elif isinstance(n, Neg):
        ast_to_sm(n.a, out, defined)
        E('operator', '-', 1)
    elif isinstance(n, Fact):
        ast_to_sm(n.a, out, defined)
        E('operator', '!', 1)
    elif isinstance(n, Abs):
        ast_to_sm(n.a, out, defined)
        E('function', 'abs', 1)
    elif isinstance(n, Index):
        ast_to_sm(n.base, out, defined)
        for i in n.idx:
            ast_to_sm(i, out, defined)
        E('operator', 'el', 1 + len(n.idx))
    elif isinstance(n, Range):
        ast_to_sm(n.start, out, defined)
        ast_to_sm(n.end, out, defined)
        if n.second is not None:
            ast_to_sm(n.second, out, defined)
        E('function', 'range', 3 if n.second is not None else 2)
    elif isinstance(n, Matrix):
        for r in n.rows:
            for c in r:
                ast_to_sm(c, out, defined)
        E('operand', str(len(n.rows)))
        E('operand', str(len(n.rows[0])))
        E('function', 'mat', len(n.rows) * len(n.rows[0]) + 2)
    elif isinstance(n, Call):
        for a in n.args:
            ast_to_sm(a, out, defined)
        E('function', n.name, len(n.args))
    else:
        raise FormatError(f'Kan ikke skrive {n}')


def read_sm(path) -> Document:
    tree = _parse_xml(path)
    root = tree.getroot()
    doc = Document()
    for st in root.iter():
        if local(st.tag) == 'precision' and (st.text or '').strip().isdigit():
            doc.settings.decimals = int(st.text)
        if local(st.tag) == 'exponentialThreshold' and (st.text or '').strip().isdigit():
            doc.settings.exp_threshold = int(st.text)
    exact = set()          # regioner hvor den originale PyMathPad-tekst er genskabt
    for reg in root.iter():
        if local(reg.tag) != 'region':
            continue
        x = float(reg.get('left', 0))
        y = float(reg.get('top', 0))
        kids = {local(c.tag): c for c in reg if isinstance(c.tag, str)}
        spec = _plot_from(reg)
        if spec is not None:
            doc.regions.append(Region('plot', x, y, plot=spec))
            continue
        if 'math' in kids:
            m = kids['math']
            orig = _text_from(reg, m)
            if orig is not None:
                doc.regions.append(Region('math', x, y, orig))
                exact.add(id(doc.regions[-1]))
                continue
            inp = next((c for c in m if local(c.tag) == 'input'), None)
            if inp is None:
                continue
            try:
                node = sm_rpn_to_ast(list(inp))
                res = next((c for c in m if local(c.tag) == 'result'), None)
                contract = next((c for c in m if local(c.tag) == 'contract'), None)
                if isinstance(node, _Def):
                    lhs = node.lhs
                    if isinstance(lhs, Call):
                        lhs = Call(lhs.name, lhs.args)
                    stmt = Stmt('define', lhs, node.rhs)
                elif res is not None:
                    kind = 'symeval' if res.get('action') == 'symbolic' else 'eval'
                    unit = None
                    if contract is not None and len(list(contract)):
                        unit = sm_rpn_to_ast(list(contract))
                    stmt = Stmt(kind, rhs=node, unit=unit if kind == 'eval' else None)
                else:
                    stmt = Stmt('expr', rhs=node)
                text = stmt_to_text(stmt)
            except Exception as ex:
                text = f'"[SMath-import fejlede: {ex}]"'
                doc.regions.append(Region('text', x, y, text.strip('"')))
                continue
            doc.regions.append(Region('math', x, y, text))
        elif 'text' in kids:
            paras = [ftext(p) for p in kids['text'].iter() if local(p.tag) == 'p']
            txt = '\n'.join(paras) if paras else ftext(kids['text'])
            doc.regions.append(Region('text', x, y, txt.strip()))
        elif 'plot' in kids:
            p = default_plot()
            inp = next((c for c in kids['plot'] if local(c.tag) == 'input'), None)
            ys = []
            if inp is not None and len(list(inp)):
                try:
                    node = sm_rpn_to_ast(list(inp))
                    if isinstance(node, Call) and node.name == 'sys':
                        ys = [to_text(a) for a in node.args[:-2]]
                    else:
                        ys = [to_text(node)]
                except Exception:
                    ys = []
            p['ys'] = ys or ['0']
            p['width'] = float(reg.get('width', 360))
            p['height'] = float(reg.get('height', 240))
            doc.regions.append(Region('plot', x, y, plot=p))
        else:
            doc.regions.append(Region('text', x, y, f'[SMath-region af typen {", ".join(kids)} ikke understøttet]'))
    if 'i' in doc.defined_names():
        # 'i' er en brugervariabel (fx områdevariabel) – så er "2 i" multiplikation, ikke imaginær
        for r in doc.regions:
            if r.kind == 'math' and id(r) not in exact:
                r.text = re.sub(r'(\d)i\b', r'\1 i', r.text)
    return doc


def _indent(el, level=0):
    pad = '\n' + '  ' * level
    if len(el):
        if not (el.text or '').strip():
            el.text = pad + '  '
        for c in el:
            _indent(c, level + 1)
        if not (c.tail or '').strip():
            c.tail = pad
    if level and not (el.tail or '').strip():
        el.tail = pad


def write_sm(doc: Document, path, sizes=None):
    sizes = sizes or {}
    defined = doc.defined_names()
    ET.register_namespace('', SM_NS)
    q = lambda t: f'{{{SM_NS}}}{t}'
    root = ET.Element(q('worksheet'))
    st = ET.SubElement(root, q('settings'), {'ppi': '96'})
    ident = ET.SubElement(st, q('identity'))
    ET.SubElement(ident, q('id')).text = str(uuid.uuid4())
    ET.SubElement(ident, q('revision')).text = '1'
    calc = ET.SubElement(st, q('calculation'))
    ET.SubElement(calc, q('precision')).text = str(doc.settings.decimals)
    ET.SubElement(calc, q('exponentialThreshold')).text = str(doc.settings.exp_threshold)
    ET.SubElement(calc, q('trailingZeros')).text = 'false'
    ET.SubElement(calc, q('significantDigitsMode')).text = 'false'
    ET.SubElement(calc, q('roundingMode')).text = '0'
    ET.SubElement(calc, q('fractions')).text = 'decimal'
    pm = ET.SubElement(st, q('pageModel'), {'active': 'false', 'viewMode': '2', 'printGrid': 'false',
                                            'printAreas': 'true', 'simpleEqualsOnly': 'false',
                                            'printBackgroundImages': 'true'})
    ET.SubElement(pm, q('paper'), {'id': '9', 'orientation': 'Portrait', 'width': '827', 'height': '1169'})
    ET.SubElement(pm, q('margins'), {'left': '39', 'right': '39', 'top': '39', 'bottom': '39'})
    ET.SubElement(pm, q('header'), {'alignment': 'Center', 'color': '#a9a9a9'})
    ET.SubElement(pm, q('footer'), {'alignment': 'Center', 'color': '#a9a9a9'})
    ET.SubElement(pm, q('backgrounds'))
    dep = ET.SubElement(st, q('dependencies'))
    ET.SubElement(dep, q('assembly'), {'name': 'SMath Studio Desktop', 'version': '1.1.8763.0',
                                       'guid': 'a37cba83-b69c-4c71-9992-55ff666763bd'})
    regs = ET.SubElement(root, q('regions'), {'type': 'content'})
    originals = []
    for r in doc.ordered():
        w, h = sizes.get(r.id, (r.w or 100, r.h or 24))
        attrs = {'left': str(int(r.x)), 'top': str(int(r.y)), 'width': str(int(w)), 'height': str(int(h)),
                 'color': '#000000', 'bgColor': '#ffffff', 'fontSize': '10'}
        if r.kind == 'text':
            reg = ET.SubElement(regs, q('region'), attrs)
            t = ET.SubElement(reg, q('text'), {'lang': 'eng'})
            for line in (r.text or '').split('\n'):
                ET.SubElement(t, q('p')).text = line
            continue
        if r.kind == 'plot':
            p = r.plot or default_plot()
            attrs['width'], attrs['height'] = str(int(p.get('width', 360))), str(int(p.get('height', 240)))
            reg = ET.SubElement(regs, q('region'), attrs)
            reg.append(_plot_comment(p))
            three = p.get('type') in ('surface', 'curve3d', 'contour')
            pl = ET.SubElement(reg, q('plot'), {'type': '3d' if three else '2d', 'render': 'lines',
                                                'grid': 'true', 'axesStyle': 'crossed'})
            ET.SubElement(pl, q('title'))
            inp = ET.SubElement(pl, q('input'))
            from .parser import parse_expr
            out = []
            try:
                ys = [parse_expr(y) for y in p.get('ys', []) if y.strip()]
                if p.get('x', 'x') != 'x':
                    ys = [_rename(yv, p['x'], 'x') for yv in ys]
                if three and p.get('y', 'y') != 'y':
                    ys = [_rename(yv, p['y'], 'y') for yv in ys]
                node = ys[0] if len(ys) == 1 else Call('sys', ys + [Num(str(len(ys))), Num('1')])
                ast_to_sm(node, out, defined)
            except Exception:
                out = []
            for e in out:
                e.tag = q('e')
                inp.append(e)
            continue
        reg = ET.SubElement(regs, q('region'), attrs)
        m = ET.SubElement(reg, q('math'))
        inp = ET.SubElement(m, q('input'))
        try:
            s = parse_statement(r.text)
        except ParseError:
            reg.remove(m)
            t = ET.SubElement(reg, q('text'), {'lang': 'eng'})
            ET.SubElement(t, q('p')).text = r.text
            continue
        originals.append((reg, m, r.text))
        out = []
        if s.kind in ('define', 'gdefine'):
            lhs = s.lhs
            if isinstance(lhs, Call):
                for a in lhs.args:
                    ast_to_sm(a, out, defined)
                out.append(_sm_e('function', lhs.name, len(lhs.args)))
            else:
                ast_to_sm(lhs, out, defined)
            ast_to_sm(s.rhs, out, defined)
            out.append(_sm_e('operator', ':', 2))
        else:
            ast_to_sm(s.rhs, out, defined)
        for e in out:
            e.tag = q('e')
            inp.append(e)
        if s.kind == 'eval':
            if s.unit is not None:
                c = ET.SubElement(m, q('contract'))
                cout = []
                ast_to_sm(s.unit, cout, defined)
                for e in cout:
                    e.tag = q('e')
                    c.append(e)
            res = ET.SubElement(m, q('result'), {'action': 'numeric'})
            rr = doc.results.get(r.id)
            val = '0'
            if rr is not None and rr.ok and rr.scalar is not None:
                val = plain_number(rr.scalar[0]).replace('e', 'E') if rr.scalar[0].imag == 0 else '0'
                if float(val) < 0:
                    val = val.lstrip('-')
                    ET.SubElement(res, q('e'), {'type': 'operand'}).text = val
                    ET.SubElement(res, q('e'), {'type': 'operator', 'args': '1'}).text = '-'
                    continue
            ET.SubElement(res, q('e'), {'type': 'operand'}).text = val
        elif s.kind == 'symeval':
            ET.SubElement(m, q('result'), {'action': 'symbolic'})
    for reg, m, text in originals:            # fingeraftrykket tages af den færdige formel
        reg.insert(0, _text_comment(text, m))
    _indent(root)
    data = ET.tostring(root, encoding='unicode')
    with open(path, 'w', encoding='utf-8') as f:
        f.write('<?xml version="1.0" encoding="utf-8"?>\n')
        f.write('<?application progid="SMath Studio Desktop" version="1.1.8763.0"?>\n')
        f.write(data)


def _sm_e(t, text, args):
    el = ET.Element('e', {'type': t, 'args': str(args)})
    el.text = text
    return el


def _rename(node, old, new):
    from copy import deepcopy
    from .parser import walk
    node = deepcopy(node)
    for x in walk(node):
        if isinstance(x, Id) and x.name == old:
            x.name = new
    return node


# ======================================================================
#                        Mathcad 15 (.xmcd) / Prime
# ======================================================================
WS_NS = 'http://schemas.mathsoft.com/worksheet30'
ML_NS = 'http://schemas.mathsoft.com/math30'
U_NS = 'http://schemas.mathsoft.com/units10'
P_NS = 'http://schemas.mathsoft.com/provenance10'

ML_BIN = {'plus': '+', 'minus': '-', 'mult': '*', 'div': '/', 'pow': '^', 'lessThan': '<',
          'greaterThan': '>', 'lessOrEqual': '<=', 'greaterOrEqual': '>=', 'equal': '==',
          'notEqual': '!='}
ML_BIN_OUT = {v: k for k, v in ML_BIN.items()}
MC_UNIT_IN = {'ohm': 'Ω', 'kohm': 'kΩ', 'Mohm': 'MΩ', 'deg': 'deg', 'μF': 'uF', 'μH': 'uH',
              'μs': 'us', 'μm': 'um', 'μA': 'uA', 'μV': 'uV'}


def ml_to_ast(el):
    ln = local(el.tag)
    kids = [c for c in el if isinstance(c.tag, str)]
    if ln == 'id':
        name = (el.text or '').strip()
        sub = el.get('subscript')
        if sub:
            name = f'{name}.{sub}'
        if 'UNIT' in (el.get('labels') or ''):
            name = MC_UNIT_IN.get(name, name)
        return Id(name)
    if ln == 'real':
        t = (el.text or '').strip()
        return Neg(Num(t[1:])) if t.startswith('-') else Num(t)
    if ln == 'imag':
        t = (el.text or '1').strip()
        return Num(t or '1', imag=True)
    if ln == 'str':
        return Str(el.text or '')
    if ln == 'parens':
        return ml_to_ast(kids[0])
    if ln == 'sequence':
        return [ml_to_ast(k) for k in kids]
    if ln == 'range':
        if local(kids[0].tag) == 'sequence':
            a, second = [ml_to_ast(k) for k in kids[0]]
            return Range(a, ml_to_ast(kids[1]), second)
        return Range(ml_to_ast(kids[0]), ml_to_ast(kids[1]))
    if ln == 'matrix':
        r, c = int(el.get('rows')), int(el.get('cols'))
        cells = [ml_to_ast(k) for k in kids]
        return Matrix([[cells[j * r + i] for j in range(c)] for i in range(r)])  # kolonne-major
    if ln == 'apply':
        op = kids[0]
        opn = local(op.tag)
        rest = kids[1:]

        def args():
            out = []
            for k in rest:
                v = ml_to_ast(k)
                out.extend(v if isinstance(v, list) else [v])
            return out
        if opn in ML_BIN:
            a = args()
            if opn == 'minus' and len(a) == 1:
                return Neg(a[0])
            node = a[0]
            for b in a[1:]:
                node = Bin(ML_BIN[opn], node, b)
            return node
        if opn == 'neg':
            return Neg(args()[0])
        if opn == 'factorial':
            return Fact(args()[0])
        if opn == 'sqrt':
            return Call('sqrt', args())
        if opn == 'nthRoot':
            a = args()
            return Call('nthroot', a)
        if opn == 'absval':
            return Abs(args()[0])
        if opn == 'transpose':
            return Bin('^', args()[0], Id('T'))
        if opn == 'indexer':
            a = args()
            return Index(a[0], a[1:])
        if opn in ('summation', 'product', 'integral', 'derivative', 'nthDerivative'):
            lam = next(k for k in rest if local(k.tag) == 'lambda')
            bv = next(k for k in lam if local(k.tag) == 'boundVars')
            var = ml_to_ast(list(bv)[0])
            body = ml_to_ast([k for k in lam if local(k.tag) != 'boundVars'][0])
            bounds = next((k for k in rest if local(k.tag) == 'bounds'), None)
            b = [ml_to_ast(k) for k in bounds] if bounds is not None else []
            if opn == 'integral':
                return Call('int', [body, var] + b)
            if opn == 'derivative':
                return Call('diff', [body, var])
            if opn == 'nthDerivative':
                n = ml_to_ast([k for k in rest if local(k.tag) not in ('lambda',)][0])
                return Call('diff', [body, var, n])
            return Call('sum' if opn == 'summation' else 'product', [body, var] + b)
        if opn == 'id':
            return Call(ml_to_ast(op).name, args())
        raise FormatError(f'Ukendt Mathcad-operator <{opn}>')
    if ln == 'placeholder':
        raise FormatError('Tom pladsholder')
    raise FormatError(f'Ukendt Mathcad-element <{ln}>')


def ml_stmt(el) -> Stmt:
    ln = local(el.tag)
    kids = [c for c in el if isinstance(c.tag, str)]
    if ln in ('define', 'globalDefine'):
        lhs_el = kids[0]
        if local(lhs_el.tag) == 'function':
            fk = [c for c in lhs_el]
            name = ml_to_ast(fk[0]).name
            params = [ml_to_ast(p) for p in fk[1]] if len(fk) > 1 else []
            lhs = Call(name, params)
        else:
            lhs = ml_to_ast(lhs_el)
        return Stmt('define' if ln == 'define' else 'gdefine', lhs, ml_to_ast(kids[1]))
    if ln == 'eval':
        unit = None
        for k in kids[1:]:
            if local(k.tag) in ('unitOverride',) and len(k):
                unit = ml_to_ast(list(k)[0])
        return Stmt('eval', rhs=ml_to_ast(kids[0]), unit=unit)
    if ln == 'symEval':
        return Stmt('symeval', rhs=ml_to_ast(kids[0]))
    return Stmt('expr', rhs=ml_to_ast(el))


def _read_mathcad_root(root, doc: Document, prime=False):
    y_auto = 20
    for reg in root.iter():
        if local(reg.tag) != 'region':
            continue
        x = float(reg.get('left', 20))
        y = reg.get('top')
        y = float(y) if y is not None else y_auto
        y_auto = y + 40
        kids = {local(c.tag): c for c in reg if isinstance(c.tag, str)}
        spec = _plot_from(reg)
        if spec is not None:
            doc.regions.append(Region('plot', x, y, plot=spec))
            continue
        if 'math' in kids:
            orig = _text_from(reg, kids['math'])
            if orig is not None:
                doc.regions.append(Region('math', x, y, orig))
                continue
            mk = [c for c in kids['math'] if isinstance(c.tag, str)]
            if not mk:
                continue
            try:
                txt = stmt_to_text(ml_stmt(mk[0]))
                parse_statement(txt)
                doc.regions.append(Region('math', x, y, txt))
            except Exception as ex:
                doc.regions.append(Region('text', x, y, f'[Mathcad-import fejlede: {ex}]'))
        elif 'text' in kids:
            paras = [ftext(p) for p in kids['text'].iter() if local(p.tag) in ('p', 'Paragraph')]
            txt = '\n'.join(paras) if paras else ftext(kids['text'])
            doc.regions.append(Region('text', x, y, txt.strip()))
        elif 'plot' in kids:
            doc.regions.append(Region('text', x, y, '[Mathcad-graf – ikke importeret]'))
        else:
            doc.regions.append(Region('text', x, y, f'[Mathcad-region ({", ".join(kids)}) ikke understøttet]'))
    for el in root.iter():
        if local(el.tag) == 'builtInVariables' and el.get('array-origin'):
            doc.settings.origin = int(el.get('array-origin'))


def read_xmcd(path) -> Document:
    doc = Document()
    _read_mathcad_root(_parse_xml(path).getroot(), doc)
    return doc


def read_mcdx(path) -> Document:
    doc = Document()
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        ws = next((n for n in names if n.lower().endswith('worksheet.xml')), None)
        if ws is None:
            raise FormatError('worksheet.xml blev ikke fundet i .mcdx-pakken')
        root = ET.fromstring(z.read(ws))
    _read_mathcad_root(root, doc, prime=True)
    return doc


def ast_to_ml(n, defined, parent_prec=0):
    from .parser import prec as _prec
    ml = lambda t: f'{{{ML_NS}}}{t}'

    def el(tag, text=None, **attrs):
        e = ET.Element(ml(tag), {k.replace('_', '-'): str(v) for k, v in attrs.items()})
        if text is not None:
            e.text = text
        return e

    def apply(opname, *args, op_el=None):
        a = el('apply')
        a.append(op_el if op_el is not None else el(opname))
        for x in args:
            a.append(x)
        return a

    def sub(c, p):
        e = ast_to_ml(c, defined, p)
        if _prec(c) < p:
            par = el('parens')
            par.append(e)
            return par
        return e

    def ident(name, unit=False):
        base, _, s = name.partition('.')
        e = el('id', base)
        e.set('{http://www.w3.org/XML/1998/namespace}space', 'preserve')
        if s:
            e.set('subscript', s)
        if unit:
            e.set('labels', 'UNIT')
        return e

    def lam(var, body):
        L = el('lambda')
        bv = el('boundVars')
        bv.append(ident(var.name))
        L.append(bv)
        L.append(ast_to_ml(body, defined))
        return L

    if isinstance(n, Num):
        if n.imag:
            return el('imag', n.text, symbol='i')
        return el('real', n.text)
    if isinstance(n, Str):
        return el('str', n.text)
    if isinstance(n, Id):
        if n.name == 'pi':
            return ident('π')
        return ident(n.name, n.name in U.UNITS and n.name not in defined)
    if isinstance(n, Bin):
        p = _prec(n)
        if n.op == '^' and isinstance(n.b, Id) and n.b.name == 'T':
            return apply('transpose', sub(n.a, 6))
        right_p = p + 1 if n.op in ('-', '/') else p
        if n.op == '^':
            return apply('pow', sub(n.a, p + 1), ast_to_ml(n.b, defined))
        if n.op == '/':
            return apply('div', ast_to_ml(n.a, defined), ast_to_ml(n.b, defined))
        return apply(ML_BIN_OUT[n.op], sub(n.a, p), sub(n.b, right_p))
    if isinstance(n, Neg):
        return apply('neg', sub(n.a, 5))
    if isinstance(n, Fact):
        return apply('factorial', sub(n.a, 6))
    if isinstance(n, Abs):
        return apply('absval', ast_to_ml(n.a, defined))
    if isinstance(n, Index):
        if len(n.idx) == 1:
            return apply('indexer', sub(n.base, 6), ast_to_ml(n.idx[0], defined))
        seq = el('sequence')
        for i in n.idx:
            seq.append(ast_to_ml(i, defined))
        return apply('indexer', sub(n.base, 6), seq)
    if isinstance(n, Range):
        r = el('range')
        if n.second is not None:
            s = el('sequence')
            s.append(ast_to_ml(n.start, defined))
            s.append(ast_to_ml(n.second, defined))
            r.append(s)
        else:
            r.append(ast_to_ml(n.start, defined))
        r.append(ast_to_ml(n.end, defined))
        return r
    if isinstance(n, Matrix):
        rows, cols = len(n.rows), len(n.rows[0])
        m = el('matrix', rows=rows, cols=cols)
        for j in range(cols):
            for i in range(rows):
                m.append(ast_to_ml(n.rows[i][j], defined))
        return m
    if isinstance(n, Call):
        a = n.args
        if n.name == 'sqrt' and len(a) == 1:
            return apply('sqrt', ast_to_ml(a[0], defined))
        if n.name == 'nthroot' and len(a) == 2:
            return apply('nthRoot', ast_to_ml(a[0], defined), ast_to_ml(a[1], defined))
        if n.name == 'abs' and len(a) == 1:
            return apply('absval', ast_to_ml(a[0], defined))
        if n.name in ('int', 'sum', 'product') and len(a) == 4 and isinstance(a[1], Id):
            opn = {'int': 'integral', 'sum': 'summation', 'product': 'product'}[n.name]
            op = el(opn)
            if n.name == 'int':
                op.set('auto-algorithm', 'true')
                op.set('algorithm', 'adaptive')
            b = el('bounds')
            b.append(ast_to_ml(a[2], defined))
            b.append(ast_to_ml(a[3], defined))
            return apply(None, lam(a[1], a[0]), b, op_el=op)
        if n.name == 'diff' and len(a) == 2 and isinstance(a[1], Id):
            return apply(None, lam(a[1], a[0]), op_el=el('derivative'))
        if n.name == 'diff' and len(a) == 3 and isinstance(a[1], Id):
            return apply(None, ast_to_ml(a[2], defined), lam(a[1], a[0]), op_el=el('nthDerivative'))
        fid = ident(n.name)
        if len(a) == 1:
            return apply(None, ast_to_ml(a[0], defined), op_el=fid)
        seq = el('sequence')
        for x in a:
            seq.append(ast_to_ml(x, defined))
        return apply(None, seq, op_el=fid)
    raise FormatError(f'Kan ikke skrive {n}')


def write_xmcd(doc: Document, path, sizes=None):
    sizes = sizes or {}
    defined = doc.defined_names()
    ET.register_namespace('', WS_NS)
    ET.register_namespace('ml', ML_NS)
    ET.register_namespace('u', U_NS)
    ET.register_namespace('p', P_NS)
    w = lambda t: f'{{{WS_NS}}}{t}'
    ml = lambda t: f'{{{ML_NS}}}{t}'
    root = ET.Element(w('worksheet'), {'version': '3.0.3'})
    ET.SubElement(root, w('pointReleaseData'))
    md = ET.SubElement(root, w('metadata'))
    ET.SubElement(md, w('generator')).text = 'Mathcad Professional 15.0'
    ET.SubElement(md, w('userData'))
    ET.SubElement(md, w('identityInfo'))
    st = ET.SubElement(root, w('settings'))
    pres = ET.SubElement(st, w('presentation'))
    ET.SubElement(pres, w('textRendering'), {'default-font-style': 'Normal', 'text-equation-mode': 'false'})
    ET.SubElement(pres, w('mathRendering'), {'equation-style': 'Variables', 'equation-color': '#000',
                                              'background-color': 'inherit'})
    ET.SubElement(pres, w('operators'), {'multiplication': 'narrow-dot', 'derivative': 'derivative',
                                          'literal-subscript': 'large', 'definition': 'colon-equal',
                                          'global-definition': 'triple-equal', 'local-definition': 'left-arrow',
                                          'equality': 'bold-equal', 'symbolic-evaluation': 'right-arrow'})
    ET.SubElement(pres, w('mathFormat'), {'instance': 'general'})
    calc = ET.SubElement(st, w('calculation'))
    ET.SubElement(calc, w('builtInVariables'), {'array-origin': str(doc.settings.origin),
                                                'convergence-tolerance': '0.001',
                                                'constraint-tolerance': '0.001', 'random-seed': '1',
                                                'prn-precision': '4', 'prn-colwidth': '8'})
    ET.SubElement(calc, w('calculationBehavior'), {'automatic-recalculation': 'true',
                                                   'matrix-strict-singularity-check': 'false',
                                                   'optimize-expressions': 'false',
                                                   'exact-boolean': 'true', 'strings-use-origin': 'false',
                                                   'zero-over-zero': '0'})
    units = ET.SubElement(calc, w('units'))
    ET.SubElement(units, w('currentUnitSystem'), {'name': 'si', 'customized': 'false'})
    rf = ET.SubElement(st, w('resultFormat'))
    ET.SubElement(rf, w('real'), {'display-style': 'auto-select', 'decimal-places': str(doc.settings.decimals),
                                  'show-trailing-zeros': 'false', 'exponential-threshold': str(doc.settings.exp_threshold),
                                  'imaginary-value': 'i', 'fractions': 'decimal', 'group-digits': 'false',
                                  'digit-grouping-symbol': ',', 'decimal-point-symbol': '.'})
    pm = ET.SubElement(root, w('pageModel'))
    ET.SubElement(pm, w('page'), {'width': '612', 'height': '792'})
    ET.SubElement(pm, w('margins'), {'left': '86.4', 'right': '86.4', 'top': '86.4', 'bottom': '86.4'})
    ET.SubElement(pm, w('header'), {'use-full-page-width': 'false'})
    ET.SubElement(pm, w('footer'), {'use-full-page-width': 'false'})
    regs = ET.SubElement(root, w('regions'))
    originals = []
    rid = 0
    for r in doc.ordered():
        ww, hh = sizes.get(r.id, (r.w or 100, r.h or 24))
        attrs = {'region-id': str(rid), 'left': str(round(r.x, 1)), 'top': str(round(r.y, 1)),
                 'width': str(round(ww, 1)), 'height': str(round(hh, 1)), 'align-x': '0', 'align-y': '0',
                 'show-border': 'false', 'show-highlight': 'false', 'is-protected': 'true',
                 'z-order': '0', 'background-color': 'inherit', 'tag': ''}
        rid += 1
        reg = ET.SubElement(regs, w('region'), attrs)
        txt = None
        if r.kind == 'text':
            txt = r.text
        elif r.kind == 'plot':
            from .plots import TYPE_NAMES
            pp = r.plot or {}
            reg.append(_plot_comment(pp))
            txt = (f"[PyMathPad-graf ({TYPE_NAMES.get(pp.get('type', 'xy'), 'X-Y-graf')}): "
                   + '; '.join(pp.get('ys', [])) + ']')
        else:
            try:
                s = parse_statement(r.text)
            except ParseError:
                txt = r.text
        if txt is not None:
            t = ET.SubElement(reg, w('text'), {'use-page-width': 'false', 'push-down': 'false',
                                               'lock-width': 'false'})
            for line in txt.split('\n'):
                p = ET.SubElement(t, w('p'), {'style': 'Normal', 'margin-left': 'inherit',
                                              'margin-right': 'inherit', 'text-indent': 'inherit',
                                              'text-align': 'inherit', 'list-style-type': 'inherit',
                                              'tabs': 'inherit'})
                p.text = line
            continue
        m = ET.SubElement(reg, w('math'), {'optimize': 'false', 'disable-calc': 'false'})
        originals.append((reg, m, r.text))
        if s.kind in ('define', 'gdefine'):
            d = ET.SubElement(m, ml('define' if s.kind == 'define' else 'globalDefine'))
            if isinstance(s.lhs, Call):
                f = ET.SubElement(d, ml('function'))
                f.append(ast_to_ml(Id(s.lhs.name), set()))
                bv = ET.SubElement(f, ml('boundVars'))
                for a in s.lhs.args:
                    bv.append(ast_to_ml(Id(a.name), set()))
            else:
                d.append(ast_to_ml(s.lhs, defined))
            d.append(ast_to_ml(s.rhs, defined))
        elif s.kind == 'eval':
            ev = ET.SubElement(m, ml('eval'))
            ev.append(ast_to_ml(s.rhs, defined))
            if s.unit is not None:
                uo = ET.SubElement(ev, ml('unitOverride'))
                uo.append(ast_to_ml(s.unit, defined))
        elif s.kind == 'symeval':
            se = ET.SubElement(m, ml('symEval'))
            se.append(ast_to_ml(s.rhs, defined))
        else:
            m.append(ast_to_ml(s.rhs, defined))
    for reg, m, text in originals:
        reg.insert(0, _text_comment(text, m))
    ET.SubElement(root, w('binaryContent'))
    _indent(root)
    data = ET.tostring(root, encoding='unicode')
    with open(path, 'w', encoding='utf-8') as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n')
        f.write('<?application progid="MathcadDocument"?>\n')
        f.write(data)


# ======================================================================
def load(path) -> Document:
    p = path.lower()
    if p.endswith('.sm'):
        return read_sm(path)
    if p.endswith('.xmcd'):
        return read_xmcd(path)
    if p.endswith('.mcdx'):
        return read_mcdx(path)
    with open(path, encoding='utf-8') as f:
        return Document.from_json(f.read())


def save(doc: Document, path, sizes=None):
    p = path.lower()
    if p.endswith('.sm'):
        return write_sm(doc, path, sizes)
    if p.endswith('.xmcd'):
        return write_xmcd(doc, path, sizes)
    if p.endswith('.mcdx'):
        raise FormatError('Skrivning af Mathcad Prime (.mcdx) understøttes ikke – gem som .xmcd; '
                          'Mathcad Prime konverterer .xmcd-filer ved åbning.')
    with open(path, 'w', encoding='utf-8') as f:
        f.write(doc.to_json())
