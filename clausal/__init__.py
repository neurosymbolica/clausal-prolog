"""clausal — logic programming for Python.

Top-level public API (Step 7 and later).
"""

# Extend __path__ so that separately-installed backend distributions
# (e.g. clausal-trealla, clausal-gprolog, clausal-scryer) that place
# subpackages under clausal/ in site-packages are discoverable.
import keyword as _keyword, os as _os, site as _site
for _sp in _site.getsitepackages():
    _candidate = _os.path.join(_sp, "clausal")
    if _os.path.isdir(_candidate) and _candidate not in __path__:
        __path__.append(_candidate)

from clausal.logic.solve import (
    call, solve, solve_with_last, call_with_last, once, query_wfs, _deref_walk, declared_atoms,
    answer_deref as deref,
    imported_atoms, module_signatures, has_predicate, defines_predicate, module_binds,
)
from clausal.logic.database import Module, Database, Clause
from clausal.logic.variables import Var, Trail, unify, UnboundVarCoercionError
from clausal.terms import Quantity, UnitsMismatch
from clausal.logic.builtins import (
    structural_unify,
    get_builtin_class,
    _BUILTIN_CLASSES,
)
from clausal.logic.exceptions import LogicException
from clausal.logic.cells import cell_args, cell_functor, make_cell
from clausal.logic.to_python import to_python
from clausal.logic.python_terms import to_clausal, register
from clausal.logic.builtins._helpers import term_key
from clausal.repl import Solutions
import clausal._lazy_hook as _lazy_hook  # registers lightweight stub finder

# CLAUSAL_IPYTHON=1 — opt-in eager load so the IPython AST transformer
# wires up before the user's first cell runs.  Without this, the lazy
# stub above only loads `clausal.import_hook` on first .clausal file
# import, which is too late for `-import_from(...)` directives typed at
# the prompt.
if _os.environ.get('CLAUSAL_IPYTHON', '').lower() in ('1', 'true', 'yes', 'y'):
    import clausal.import_hook  # noqa: F401 — triggers _try_auto_enable_ipython


# ── Export all builtin predicate classes as top-level names ────────────────────
# This lets users write: from clausal import append, between, in_, length, ...

def _export_builtin_classes():
    """Inject every builtin's object (a ``BuiltinTerm``) into this module's
    namespace (they were PredicateMeta classes until W4b-3 slice 3)."""
    import sys
    mod = sys.modules[__name__]
    # A10-F013: never overwrite the documented query API — the builtin call/N
    # PredicateMeta class would otherwise shadow clausal.call (the query
    # function), so `call(..., module=…)` raised a TypeError. The builtin
    # classes remain registered for dispatch; only the module attribute is
    # protected. (solve/once do not collide today, but are guarded too.)
    _RESERVED = {"call", "solve", "once"}
    names = []
    for name, cls in _BUILTIN_CLASSES.items():
        if name in _RESERVED:
            continue
        setattr(mod, name, cls)
        names.append(name)
    return names

_builtin_names = _export_builtin_classes()


__all__ = [
    # Query API
    "call",
    "solve",
    "solve_with_last",
    "call_with_last",
    "once",
    # Module introspection
    "declared_atoms",
    "imported_atoms",
    "module_signatures",
    "has_predicate",
    "defines_predicate",
    "module_binds",
    # Runtime objects
    "Module",
    "Var",
    "Trail",
    "Quantity",
    "UnitsMismatch",
    "deref",
    "unify",
    "UnboundVarCoercionError",
    "LogicException",
    # Reading and building a term from Python (a compound term is the cell
    # ``(functor, *args)``, 2026-09-27): an error term is the cell
    # ``('error', Formal, Context)``, read with these.
    "cell_functor",
    "cell_args",
    "make_cell",
    # The Python boundary converters (dumb-seam step (b), 2026-09-26):
    # deep OUT, deep IN, and the standard-order sort key.
    "to_python",
    "to_clausal",
    "register",
    "term_key",
    "Solutions",
    "query_wfs",
    # ``Database``, ``Clause``, ``structural_unify`` and ``get_builtin_class``
    # stay module attributes but are internal, so they are not listed here.
    # The builtin predicate objects whose names are Python identifiers.  An
    # operator spelling ('#=', '=..') or a dotted solver name ('z3.sat',
    # 'clpq.minimize') is still a module attribute (getattr works) and still
    # callable from .clausal source; it is left out of ``__all__`` because
    # ``from clausal import *`` cannot bind such a name anyway.
    *(_n for _n in _builtin_names
      if _n.isidentifier() and not _keyword.iskeyword(_n)),
]


# CLAUSAL_SANDBOX=1 -- the process-wide sandbox (clausal.sandbox), read once
# here, at engine import, before any module of the user's can load.
if (_os.environ.get("CLAUSAL_SANDBOX", "").strip()
        or _os.environ.get("CLAUSAL_SANDBOX_PACKAGE_ADAPTERS", "").strip()
        or _os.environ.get("CLAUSAL_SANDBOX_ADAPTER_TIME_LIMIT", "").strip()):
    from clausal import sandbox as _sandbox
    _sandbox._enable_from_env()
    del _sandbox


def __getattr__(name: str):
    """``clausal.query`` was removed in 2.0 (operator ruling 2026-11-28): the
    read names the replacement, as ``clausal.logic.solve`` does."""
    if name == "query":
        from clausal.logic import solve as _solve_module  # noqa: PLC0415
        return _solve_module.query          # raises, with the message
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
