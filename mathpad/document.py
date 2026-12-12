"""Dokumentmodel og native filformat (.mpad, JSON)."""
from __future__ import annotations
import json
from dataclasses import dataclass, field, asdict
from typing import List, Optional

from .engine import Engine, Settings, Result
from .parser import parse_statement, ParseError

_next_id = [1]


def new_id():
    _next_id[0] += 1
    return _next_id[0]


@dataclass
class Region:
    kind: str                 # 'math' | 'text' | 'plot'
    x: float
    y: float
    text: str = ''
    plot: Optional[dict] = None   # {'ys': [...], 'x': 'x', 'xmin': '-10', 'xmax': '10', 'title': ''}
    w: float = 0
    h: float = 0
    id: int = field(default_factory=new_id)
    base: float = 0           # grundlinjens afstand fra toppen (Mathcad: align-y) – bruges til beregningsrækkefølgen

    def copy(self):
        return Region(self.kind, self.x, self.y, self.text,
                      dict(self.plot) if self.plot else None, self.w, self.h, base=self.base)


def default_plot():
    return {'ys': ['sin(x)'], 'x': 'x', 'xmin': '-10', 'xmax': '10', 'title': '',
            'width': 360, 'height': 240}


@dataclass
class Document:
    regions: List[Region] = field(default_factory=list)
    settings: Settings = field(default_factory=Settings)
    results: dict = field(default_factory=dict)
    env: dict = field(default_factory=dict)

    def ordered(self):
        # Mathcad: top->bund; regioner hvis grundlinje ligger inden for samme linje beregnes
        # venstre->højre (en høj formel med brøk til højre for en lav regnes efter den)
        return sorted(self.regions, key=lambda r: (round((r.y + r.base) / 4), r.x))

    def defined_names(self):
        names = set()
        for r in self.regions:
            if r.kind == 'math':
                try:
                    s = parse_statement(r.text)
                except ParseError:
                    continue
                if s.lhs is not None:
                    n = s.lhs
                    names.add(getattr(n, 'name', None) or getattr(getattr(n, 'base', None), 'name', None))
        names.discard(None)
        return names

    def calculate(self, engine: Engine = None):
        engine = engine or Engine(self.settings)
        engine.settings = self.settings
        items = []
        for r in self.ordered():
            if r.kind != 'math':
                continue
            try:
                items.append((r.id, parse_statement(r.text), None))
            except ParseError as ex:
                items.append((r.id, None, str(ex)))
        self.results = engine.run(items)
        self.env = engine.env
        # plots bruger miljøet som det er ved deres placering
        self._snapshots = {}
        last = {}
        for r in self.ordered():
            if r.kind == 'math' and r.id in self.results:
                last = getattr(self.results[r.id], 'env_snapshot', last)
            elif r.kind == 'plot':
                self._snapshots[r.id] = dict(last)
        return self.results

    def env_at(self, region_id):
        return getattr(self, '_snapshots', {}).get(region_id, self.env)

    # ------------------------------------------------------ native I/O
    def to_json(self):
        return json.dumps({
            'format': 'PyMathPad', 'version': 1,
            'settings': asdict(self.settings),
            'regions': [{k: v for k, v in asdict(r).items() if k != 'id'} for r in self.regions],
        }, ensure_ascii=False, indent=1)

    @classmethod
    def from_json(cls, text):
        d = json.loads(text)
        doc = cls()
        doc.settings = Settings(**d.get('settings', {}))
        for r in d['regions']:
            doc.regions.append(Region(**r))
        return doc
