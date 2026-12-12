"""PyMathPad – matematisk regneark i stil med Mathcad 15 og SMath Studio."""
__version__ = '0.2.0'

import sympy as _sp

_orig_lambdify = _sp.lambdify


def _lambdify(*args, docstring_limit=0, **kw):
    # sympy skriver som standard hele udtrykket i den genererede funktions docstring; det koster
    # mere end selve oversættelsen, og root/integraler kalder lambdify tusindvis af gange
    return _orig_lambdify(*args, docstring_limit=docstring_limit, **kw)


_sp.lambdify = _lambdify