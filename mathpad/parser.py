"""Lineær syntaks -> AST for PyMathPad.

Syntaks (Mathcad-inspireret):
    x := 5 m            definition
    f(x) := x^2 + 1     funktionsdefinition
    v[i] := i^2         indekseret tildeling
    g ≡ 9.81            global definition (også  g ~ 9.81)
    i := 0 .. 10        områdevariabel     (i := 0, 0.5 .. 10  med skridt)
    x =                 numerisk evaluering
    F = kN              evaluering vist i en bestemt enhed
    (x+1)^2 ->          symbolsk evaluering (også →)
    [1, 2; 3, 4]        matrix (rækker adskilt af ;)
    |M|                 determinant / numerisk værdi
    v[2], M[1,0]        indeks (ORIGIN = 0)
    x.max               literal subscript
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Optional

# ---------------------------------------------------------------- AST
class Node:
    pass

@dataclass
class Num(Node):
    text: str
    imag: bool = False

@dataclass
class Id(Node):
    name: str

@dataclass
class Str(Node):
    text: str

@dataclass
class Bin(Node):
    op: str
    a: Node
    b: Node

@dataclass
class Neg(Node):
    a: Node

@dataclass
class Fact(Node):
    a: Node

@dataclass
class Call(Node):
    name: str
    args: List[Node]

@dataclass
class Index(Node):
    base: Node
    idx: List[Node]

@dataclass
class Range(Node):
    start: Node
    end: Node
    second: Optional[Node] = None

@dataclass
class Matrix(Node):
    rows: List[List[Node]]

@dataclass
class Abs(Node):
    a: Node

@dataclass
class Assign(Node):
    """Lokal tildeling i et program:  x := udtryk  (Mathcad ←, SMath : inde i line/while/for)."""
    lhs: Node
    rhs: Node

# Programkonstruktioner (skrives som funktionskald i den lineære syntaks):
#   program(s1, s2, ...)        programblok (SMath: line); værdien er den sidst udførte sætning
#   if(c, a)                    Mathcad "a if c" (uden else)      if(c, a, b) med else
#   otherwise(a)                Mathcad "a otherwise"
#   while(c, krop)              for(i, område/vektor, krop)       for(init, c, skridt, krop) (SMath)
#   return(x)  break  continue  onerror(alternativ, udtryk)
PROGRAM_FUNCS = {'program', 'while', 'for', 'otherwise', 'return', 'onerror'}

# ---------------------------------------------------------- statements
@dataclass
class Stmt:
    kind: str                 # define | gdefine | eval | symeval | expr
    lhs: Optional[Node] = None
    rhs: Optional[Node] = None
    unit: Optional[Node] = None   # visningsenhed ved eval

class ParseError(Exception):
    pass

# ----------------------------------------------------------- tokenizer
OPS = [':=', '->', '..', '<=', '>=', '==', '!=', '→', '≔', '≠', '≤', '≥', '≡', '~',
       '+', '-', '−', '*', '/', '^', '(', ')', '[', ']', ',', ';', '=', '<', '>',
       '|', '!', '·', '×', '÷', '√']
NORMALIZE = {'−': '-', '·': '*', '×': '*', '÷': '/', '≔': ':=', '→': '->',
             '≠': '!=', '≤': '<=', '≥': '>=', '~': '≡'}

@dataclass
class Tok:
    kind: str   # num id str op end
    val: str
    imag: bool = False

def _is_id_start(c):
    return c.isalpha() or c == '_' or c in 'πμΩ°∞□'

def _is_id_char(c):
    return c.isalnum() or c in "_'πμΩ°"

def tokenize(s: str) -> List[Tok]:
    toks: List[Tok] = []
    i, n = 0, len(s)
    while i < n:
        c = s[i]
        if c.isspace():
            i += 1
            continue
        if c.isdigit() or (c == '.' and i + 1 < n and s[i + 1].isdigit()):
            j = i
            while j < n and s[j].isdigit():
                j += 1
            if j < n and s[j] == '.' and j + 1 < n and s[j + 1] != '.':
                j += 1
                while j < n and s[j].isdigit():
                    j += 1
            if j < n and s[j] in 'eE':
                k = j + 1
                if k < n and s[k] in '+-':
                    k += 1
                if k < n and s[k].isdigit():
                    j = k
                    while j < n and s[j].isdigit():
                        j += 1
            text = s[i:j]
            imag = False
            if j < n and s[j] in 'ij' and (j + 1 >= n or not _is_id_char(s[j + 1])):
                imag = True
                j += 1
            toks.append(Tok('num', text, imag))
            i = j
            continue
        if _is_id_start(c):
            j = i + 1
            while j < n and _is_id_char(s[j]):
                j += 1
            # literal subscript  x.max  (Mathcad tillader punktum i subscript: I.100.472)
            while j < n and s[j] == '.' and j + 1 < n and _is_id_char(s[j + 1]):
                j += 1
                while j < n and _is_id_char(s[j]):
                    j += 1
            # Mathcad-subscript, der slutter med punktum (ΔP.p.): punktum er ingen operator, så entydigt
            # ('..' er områdeoperatoren: x.min..x.max)
            if j < n and s[j] == '.' and '.' in s[i:j] and not s.startswith('..', j):
                j += 1
            toks.append(Tok('id', s[i:j]))
            i = j
            continue
        if c == '"':
            j = s.find('"', i + 1)
            if j < 0:
                j = n
            toks.append(Tok('str', s[i + 1:j]))
            i = j + 1
            continue
        for op in OPS:
            if s.startswith(op, i):
                toks.append(Tok('op', NORMALIZE.get(op, op)))
                i += len(op)
                break
        else:
            raise ParseError(f"Ukendt tegn '{c}'")
    # implicit multiplikation: 5m, 2(x+1), (a)(b), 2x
    out: List[Tok] = []
    for t in toks:
        if out:
            p = out[-1]
            if (p.kind == 'num' and (t.kind == 'id' or (t.kind == 'op' and t.val in '(√'))) or \
               (p.kind == 'op' and p.val == ')' and (t.kind in ('num', 'id') or (t.kind == 'op' and t.val == '('))):
                out.append(Tok('op', '*'))
        out.append(t)
    out.append(Tok('end', ''))
    return out

# -------------------------------------------------------------- parser
CMP = ('<', '>', '<=', '>=', '==', '!=')

class Parser:
    def __init__(self, toks: List[Tok]):
        self.t = toks
        self.p = 0

    def peek(self, k=0):
        return self.t[min(self.p + k, len(self.t) - 1)]

    def next(self):
        tok = self.t[self.p]
        self.p += 1
        return tok

    def at(self, *vals):
        tk = self.peek()
        return tk.kind == 'op' and tk.val in vals

    def expect(self, v):
        if not self.at(v):
            raise ParseError(f"Forventede '{v}'")
        return self.next()

    def expr(self):
        a = self.add()
        while self.at(*CMP):          # kædede uligheder  a <= x <= b  (Mathcad-solve-blokke)
            op = self.next().val
            b = self.add()
            a = Bin(op, a, b)
        return a

    def add(self):
        a = self.mul()
        while self.at('+', '-'):
            op = self.next().val
            a = Bin(op, a, self.mul())
        return a

    def mul(self):
        a = self.unary()
        while self.at('*', '/'):
            op = self.next().val
            a = Bin(op, a, self.unary())
        return a

    def unary(self):
        if self.at('-'):
            self.next()
            return Neg(self.unary())
        if self.at('+'):
            self.next()
            return self.unary()
        if self.at('√'):
            self.next()
            return Call('sqrt', [self.unary()])
        return self.power()

    def power(self):
        base = self.postfix()
        if self.at('^'):
            self.next()
            return Bin('^', base, self.unary())
        return base

    def postfix(self):
        a = self.primary()
        while True:
            if self.at('['):
                self.next()
                idx = [self.expr()]
                while self.at(','):
                    self.next()
                    idx.append(self.expr())
                self.expect(']')
                a = Index(a, idx)
            elif self.at('!'):
                self.next()
                a = Fact(a)
            else:
                return a

    def primary(self):
        tk = self.peek()
        if tk.kind == 'num':
            self.next()
            return Num(tk.val, tk.imag)
        if tk.kind == 'str':
            self.next()
            return Str(tk.val)
        if tk.kind == 'id':
            self.next()
            if self.at('('):
                self.next()
                args = []
                if tk.val == 'for' and not self.at(')'):
                    # for(i, a .. b, krop): løkkevariablen må ikke læses som starten på "i, a .. b"
                    args.append(self.expr())
                    if self.at(':='):
                        self.next()
                        args[0] = Assign(args[0], self.arg())
                elif not self.at(')'):
                    args.append(self.arg())
                if args:
                    while self.at(',', ';'):   # SMath/dansk: ; som separator
                        self.next()
                        args.append(self.arg())
                self.expect(')')
                return Call(tk.val, args)
            return Id(tk.val)
        if self.at('('):
            self.next()
            e = self.expr()
            self.expect(')')
            return e
        if self.at('['):
            self.next()
            rows = [[self.elem()]]
            while self.at(',', ';'):
                sep = self.next().val
                if sep == ';':
                    rows.append([])
                rows[-1].append(self.elem())
            self.expect(']')
            if len({len(r) for r in rows}) != 1:
                raise ParseError("Matrixrækker har forskellig længde")
            return Matrix(rows)
        if self.at('|'):
            self.next()
            e = self.expr()
            self.expect('|')
            return Abs(e)
        if tk.kind == 'end':
            raise ParseError("Udtrykket er ufuldstændigt")
        raise ParseError(f"Uventet '{tk.val}'")

    def elem(self):
        """Matrixelement – må være en ligning  a = b  (systemer af ligninger)."""
        a = self.expr()
        if self.at('='):
            self.next()
            a = Bin('==', a, self.expr())
        return a

    def arg(self):
        """Funktionsargument – må være et område, en ligning  a = b  eller en lokal
        tildeling  x := udtryk  (programblokke)."""
        a = self.range_or_expr()
        if self.at(':='):
            self.next()
            if isinstance(a, Call):
                if not all(isinstance(x, Id) for x in a.args):
                    raise ParseError("Funktionsparametre skal være navne")
            elif not isinstance(a, (Id, Index, Matrix)):
                raise ParseError("Kun navne og indekserede variable kan tildeles")
            return Assign(a, self.arg())
        if self.at('='):
            self.next()
            a = Bin('==', a, self.expr())
        return a

    def range_or_expr(self):
        a = self.expr()
        second = None
        if self.at(',') and self._range_ahead():
            self.next()
            second = self.expr()
        if self.at('..'):
            self.next()
            b = self.expr()
            return Range(a, b, second)
        return a

    def _range_ahead(self):
        depth = 0
        for k in range(self.p + 1, len(self.t)):
            tk = self.t[k]
            if tk.kind == 'op':
                if tk.val in '([':
                    depth += 1
                elif tk.val in ')]':
                    if depth == 0:
                        return False
                    depth -= 1
                elif tk.val == '..' and depth == 0:
                    return True
                elif tk.val == ',' and depth == 0:
                    return False
        return False

def _split_top(toks, ops):
    depth = 0
    for k, tk in enumerate(toks):
        if tk.kind == 'op':
            if tk.val in ('(', '['):
                depth += 1
            elif tk.val in (')', ']'):
                depth -= 1
            elif depth == 0 and tk.val in ops:
                return k
    return -1

def parse_expr(text: str) -> Node:
    p = Parser(tokenize(text))
    e = p.range_or_expr()
    if p.peek().kind != 'end':
        raise ParseError(f"Uventet '{p.peek().val}'")
    return e

def parse_statement(text: str) -> Stmt:
    toks = tokenize(text)
    body = toks[:-1]
    if not body:
        raise ParseError("Tomt udtryk")
    k = _split_top(body, (':=', '≡'))
    if k >= 0:
        kind = 'define' if body[k].val == ':=' else 'gdefine'
        lp = Parser(body[:k] + [Tok('end', '')])
        lhs = lp.postfix()
        if lp.peek().kind != 'end':
            raise ParseError("Ugyldig venstreside i definition")
        if isinstance(lhs, Call):
            for a in lhs.args:
                if not isinstance(a, Id):
                    raise ParseError("Funktionsparametre skal være navne")
        elif isinstance(lhs, Matrix):
            if not all(isinstance(e, Id) for r in lhs.rows for e in r):
                raise ParseError("Flervariabel-definition kræver navne, fx [a; b] := v")
        elif not isinstance(lhs, (Id, Index)):
            raise ParseError("Kun navne, funktioner og indekserede variable kan defineres")
        rp = Parser(body[k + 1:] + [Tok('end', '')])
        rhs = rp.range_or_expr()
        if rp.peek().kind != 'end':
            raise ParseError(f"Uventet '{rp.peek().val}'")
        return Stmt(kind, lhs, rhs)
    if body[-1].kind == 'op' and body[-1].val == '->':
        p = Parser(body[:-1] + [Tok('end', '')])
        e = p.expr()
        if p.peek().kind != 'end':
            raise ParseError(f"Uventet '{p.peek().val}'")
        return Stmt('symeval', rhs=e)
    k = _split_top(body, ('=',))
    if k >= 0:
        p = Parser(body[:k] + [Tok('end', '')])
        e = p.expr()
        if p.peek().kind != 'end':
            raise ParseError(f"Uventet '{p.peek().val}'")
        unit = None
        if k + 1 < len(body):
            up = Parser(body[k + 1:] + [Tok('end', '')])
            unit = up.expr()
            if up.peek().kind != 'end':
                raise ParseError("Ugyldig enhed")
        return Stmt('eval', rhs=e, unit=unit)
    return Stmt('expr', rhs=parse_expr(text))

# ------------------------------------------------------- AST -> tekst
PREC = {'cmp': 1, '+': 2, '-': 2, '*': 3, '/': 3, 'neg': 4, '^': 5, 'post': 6, 'atom': 7}

def prec(n: Node) -> int:
    if isinstance(n, Assign):
        return 0
    if isinstance(n, Bin):
        return PREC['cmp'] if n.op in CMP else PREC[n.op]
    if isinstance(n, Neg):
        return PREC['neg']
    if isinstance(n, (Fact, Index)):
        return PREC['post']
    if isinstance(n, Num) and n.text.startswith('-'):
        return PREC['neg']
    return PREC['atom']

def to_text(n: Node) -> str:
    def wrap(c, p, strict=False):
        s = to_text(c)
        cp = prec(c)
        return f"({s})" if (cp < p or (strict and cp == p)) else s
    if isinstance(n, Num):
        return n.text + ('i' if n.imag else '')
    if isinstance(n, Id):
        return n.name
    if isinstance(n, Str):
        return f'"{n.text}"'
    if isinstance(n, Bin):
        p = prec(n)
        if n.op == '^':
            return f"{wrap(n.a, p + 1)}^{wrap(n.b, p)}"
        strict = n.op in ('-', '/')
        if n.op == '*' and isinstance(n.a, Num) and not n.a.imag and isinstance(n.b, Id):
            return f"{n.a.text} {n.b.name}"
        return f"{wrap(n.a, p)} {n.op} {wrap(n.b, p, strict)}"
    if isinstance(n, Neg):
        return f"-{wrap(n.a, PREC['neg'] + 1)}"
    if isinstance(n, Fact):
        return f"{wrap(n.a, PREC['post'])}!"
    if isinstance(n, Call):
        return f"{n.name}({', '.join(to_text(a) for a in n.args)})"
    if isinstance(n, Index):
        return f"{wrap(n.base, PREC['post'])}[{', '.join(to_text(a) for a in n.idx)}]"
    if isinstance(n, Range):
        if n.second is not None:
            return f"{to_text(n.start)}, {to_text(n.second)} .. {to_text(n.end)}"
        return f"{to_text(n.start)} .. {to_text(n.end)}"
    if isinstance(n, Matrix):
        return '[' + '; '.join(', '.join(to_text(e) for e in r) for r in n.rows) + ']'
    if isinstance(n, Abs):
        return f"|{to_text(n.a)}|"
    if isinstance(n, Assign):
        return f"{to_text(n.lhs)} := {to_text(n.rhs)}"
    raise TypeError(n)

def stmt_to_text(s: Stmt) -> str:
    if s.kind == 'define':
        return f"{to_text(s.lhs)} := {to_text(s.rhs)}"
    if s.kind == 'gdefine':
        return f"{to_text(s.lhs)} ≡ {to_text(s.rhs)}"
    if s.kind == 'eval':
        return f"{to_text(s.rhs)} =" + (f" {to_text(s.unit)}" if s.unit is not None else '')
    if s.kind == 'symeval':
        return f"{to_text(s.rhs)} →"
    return to_text(s.rhs)

def walk(n: Node):
    yield n
    if isinstance(n, Bin):
        yield from walk(n.a); yield from walk(n.b)
    elif isinstance(n, (Neg, Fact, Abs)):
        yield from walk(n.a)
    elif isinstance(n, Call):
        for a in n.args:
            yield from walk(a)
    elif isinstance(n, Index):
        yield from walk(n.base)
        for a in n.idx:
            yield from walk(a)
    elif isinstance(n, Range):
        yield from walk(n.start); yield from walk(n.end)
        if n.second is not None:
            yield from walk(n.second)
    elif isinstance(n, Matrix):
        for r in n.rows:
            for e in r:
                yield from walk(e)
    elif isinstance(n, Assign):
        yield from walk(n.lhs); yield from walk(n.rhs)


def children(n: Node):
    """De direkte undernoder."""
    if isinstance(n, Bin):
        return [n.a, n.b]
    if isinstance(n, (Neg, Fact, Abs)):
        return [n.a]
    if isinstance(n, Call):
        return list(n.args)
    if isinstance(n, Index):
        return [n.base] + list(n.idx)
    if isinstance(n, Range):
        return [n.start, n.end] + ([n.second] if n.second is not None else [])
    if isinstance(n, Matrix):
        return [e for r in n.rows for e in r]
    if isinstance(n, Assign):
        return [n.lhs, n.rhs]
    return []


def is_program(n: Node) -> bool:
    """Indeholder udtrykket programkonstruktioner (lokale tildelinger, løkker ...)?"""
    return any(isinstance(x, Assign) or (isinstance(x, Call) and x.name in PROGRAM_FUNCS) or
               (isinstance(x, Id) and x.name in ('break', 'continue')) for x in walk(n))


# ------------------------------------------------- tolerant (live) parsing
PLACEHOLDER = '□'
_OPEN = {'(': ')', '[': ']'}


def complete_partial(text: str) -> str:
    """Gør et halvt indtastet udtryk parsebart til live-visning:
    manglende operander bliver □, og åbne parenteser lukkes.  '2^' -> '2^□'."""
    s = text.rstrip()
    if not s:
        return PLACEHOLDER
    if s.count('"') % 2:
        s += '"'
    try:
        toks = tokenize(s)[:-1]
    except ParseError:
        return s
    stack, bars = [], 0
    for t in toks:
        if t.kind == 'op':
            if t.val in _OPEN:
                stack.append(_OPEN[t.val])
            elif t.val in (')', ']') and stack and stack[-1] == t.val:
                stack.pop()
            elif t.val == '|':
                bars += 1
    last = toks[-1] if toks else None
    need = last is not None and last.kind == 'op' and last.val not in (')', ']', '!', '->', '=') \
        and not (last.val == '|' and bars % 2 == 0)
    if last is not None and last.kind == 'op' and last.val == '=' and len(toks) == 1:
        need = True
    if need:
        s += ' ' + PLACEHOLDER
    if bars % 2:
        s += '|'
    s += ''.join(reversed(stack))
    return s