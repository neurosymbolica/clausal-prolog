"""ISO ``clause/2`` (13211-1 §8.8.1): ``clause(Head, Body)`` is true iff
``Head :- Body`` unifies with a clause of a DYNAMIC (public) procedure.

Step 2 of the ISO ``clause/2`` plan (operator ruling 2026-09-25, option B).

HEAD.  A stored clause is not the clause the program wrote: the head
normalizers (``database._normalize_dataclass_fact``,
``database._normalize_structural_head_args``,
``database_ops._normalize_fact_clause``) move constants and compound
arguments out of the head into leading ``Unify(V, Arg)`` body goals.
``Clause.hoisted`` counts them, and ``body[:hoisted]`` is put BACK -- run as
the unifications they are, which binds each fresh head variable to its
argument -- so ``fib(0, 0)`` reads back as ``fib(0, 0)`` with Body ``true``.

BODY.  A ``.pl`` / Clausal Prolog rule hands back its body AS READ
(``Clause.source_body``, kept by the native front end: ISO ``','``/2,
``;``, ``\\+``, ``M:G``, grouping and ``fail``/``false`` as written), renamed
with the head -- see :func:`clause_terms` and :func:`iso_bodies`.  Every
other clause (seam, Python-built):

``body[hoisted:]`` is handed back as a TERM, in exactly the form term
position builds from the same text -- which is the form ``call/1`` runs
(step 1, ``call_body``).  It is built by the SAME lowering: the goals go
through the query compiler as ``Out = (G1, ..., Gn)``, the construction the
clause ``g(Out) <- (Out is (G1, ..., Gn))`` makes, on a private trail, and
the result is copied (a fresh renaming) before the trail is undone.

=========================================  =================================
stored goal (a node in the clause body)    Body term
=========================================  =================================
(none) / ``[True]``                        ``True``
``G1, ..., Gn`` (n > 1)                    the plain tuple ``(G1', ..., Gn')``
``Call(LoadName('p'), [A...])``            the cell ``("p", A'...)``
``Not(G)`` / ``Or(A, B)`` / ``IfExpr``     the same node over converted goals
``Unify`` ``Gt`` ``ArithEq`` ``in_`` ...   the same comparison node
``CompareChain``                           the same node
``Add(...)`` etc. in an argument           the same node (not evaluated)
``LoadName('p')`` in an argument           what the name is bound to
``True`` in a conjunction                  ``True``
a meta-call special form (``findall/3``,   the cell ``("findall", T', G', L')``
``once/1``, ``catch/3``, ``forall/2``,     (``SPECIAL_FORMS``)
``throw/1``, ``eval_/2`` ...)
a call of a name bound to nothing (a       the cell
procedure not yet defined)
a call of a ``_get_dispatch`` object       the cell (``match(P, S)``)
(``ModulePredicate``: ``regex.match``)
a ``PyThunk`` reading no variable          its value (``5(m)``, ``++len("ab")``)
a ``PyThunk`` reading clause variables     NO TERM -- see below
(``++(X+1)``, ``f"{X}"``, regex groups)
=========================================  =================================

The special forms have no term class and no runtime builtin, so term
position cannot build them
(``todo/control-builtins-cannot-be-built-as-terms-2026-09-25.md``); they come
back as the ISO term the text denotes, the CELL -- not refused, and not
lossy: it is the term ``findall(T, G, L)``, and since main d724dd52
``call/N`` runs it (and a ModulePredicate's cell), so ``clause(H, B),
call(B)`` answers what ``H`` does (``tests/test_clause_2_iso.py``, mf/2).

A clause whose body reads its variables from Python has NO term form: the
closure is not a term, and building it evaluates it with the variables
unbound (``f"v{Y}"`` builds ``'v_0'``).  So does one whose body the
construction cannot build at all.  ``clause/2`` refuses such a clause with
``permission_error(access, private_procedure, Name/Arity)`` -- ISO's "this
clause may not be inspected" -- and only when its HEAD unifies with the
query, so a query that does not select it is unaffected.

WHICH PROCEDURES.  ISO: a procedure is readable iff it is dynamic.  Here
that is ``row.dynamic`` (declared ``-dynamic``) or an UNLOCKED row -- one
``assertz`` created, or built from Python without a load: exactly the rows a
runtime ``assertz`` may write (``database.write_refusal``, rule 2).

====================================  ======================================
Head                                  answer
====================================  ======================================
unbound                               instantiation_error
not callable (number, tuple data...)  type_error(callable, Head)
Body not var and not callable         type_error(callable, Body)
dynamic procedure                     its clauses, fresh, in order, under the
                                      logical update view (a snapshot)
static (locked) user procedure        permission_error(access,
                                      private_procedure, Name/Arity)
builtin / meta-call special form /    permission_error(access,
control construct                     private_procedure, Name/Arity)
unknown procedure                     fails
a non-empty list or string            type_error(callable, List) -- Scryer,
(as Head or Body)                     by operator ruling (ISO would fail)
[] / ""                               fails (the atom '[]')
``M:H`` / a predicate handle          resolved in that module
====================================  ======================================

Checked on the box against Scryer and Trealla (2026-09-25) -- see
``tests/test_clause_2_iso.py`` for the pinned expectations and where the two
differ from ISO.
"""

from __future__ import annotations

import weakref
from typing import Any

from clausal.logic.variables import Var, Trail, deref, is_var, unify
from clausal.logic.cells import (
    CELL_GOAL_CONTROL_FUNCTORS, QUALIFIED_GOAL_FUNCTOR, compound_cell_shape,
    is_chars, make_cell, qualify_mangled_goal, resolve_qualified_goal_cell,
)
from clausal.logic.exceptions import (
    LogicException, instantiation_error, permission_error, type_error,
)
from clausal.logic.predicate import is_term_instance, term_field_names
from clausal.pythonic_ast import nodes
from clausal.logic.atoms import NIL_SPELLING
from clausal.logic.builtins._helpers import _is_empty_list

from clausal.logic.special_forms import (
    BUILTIN_GOAL_POSITIONS, CLOSURE_CALLERS,
    GOAL_POSITIONS as _SPECIAL_FORM_GOALS, SPECIAL_FORMS as _SPECIAL_FORM_ROLES,
)
from clausal.logic.builtins._registry import (
    _BUILTINS, _DB_BUILTINS, _db_builtin, BuiltinTerm as _BuiltinTerm,
)

_CONTEXT = "clause/2"

# The compiler's meta-call special forms: goals ``terms_to_goalop`` lowers by
# NAME and ARITY to a MetaCall/ArithEval, which have no term class and no
# runtime builtin.  A name at another arity is an ordinary call (it falls
# through those arms), so the arity is part of the key.  The table is
# ``clausal/logic/special_forms.py``.
SPECIAL_FORMS = frozenset(_SPECIAL_FORM_ROLES)

# The zero-arity control constructs (``higher_order._ZERO_ARITY_CONTROL_GOALS``).
_ZERO_ARITY_CONTROL = frozenset({"true", "fail", "false", "!"})

# Reserved for the database builtins, though no control construct: a
# ``-->`` term is a grammar rule, which only DCG translation turns into
# clauses.  The WG17 DCG draft (8.18.1.3; Neumerkel's phrase/2,3 table, rows
# 24-25) makes ``asserta((a-->b))`` permission_error(modify,
# static_procedure, (-->)/2) and ``clause((a-->b), B)``
# permission_error(access, private_procedure, (-->)/2).  CALLING it is
# untouched -- ``(X-->Y)`` is existence_error(procedure, (-->)/2), row 26 --
# so this is not in ``CELL_GOAL_CONTROL_FUNCTORS``.
_RESERVED_DB_INDICATORS = frozenset({("-->", 2)})


def _indicator(name: str, arity: int):
    from clausal.logic.builtins.call_body import _indicator as ind  # noqa: PLC0415
    return ind(name, arity)


def _private(name: str, arity: int, why: str) -> LogicException:
    return LogicException(permission_error(
        "access", "private_procedure", _indicator(name, arity),
        f"{_CONTEXT}: {name}/{arity} {why}, so its clauses cannot be "
        f"inspected (ISO 8.8.1: only a dynamic procedure's can)"))


def _is_callable(t: Any) -> bool:
    """ISO callable: an atom or a compound -- in Clausal spellings."""
    from clausal.logic.builtins.call_body import is_body_term  # noqa: PLC0415
    if type(t) is str or t is True or t is False:
        return True                      # an atom (a handle is one too)
    if is_body_term(t) or compound_cell_shape(t)[0]:
        return True
    if _is_nonempty_list(t):
        # OPERATOR RULING 2026-09-25 -- an explicit exception to "ISO first":
        # ISO makes a non-empty list the callable compound '.'/2 (so
        # clause([a], B) would name an undefined procedure and fail), but
        # clause/2 follows Scryer and Trealla here: a non-empty list or
        # string, as Head or as Body, is type_error(callable, List).  (Trealla
        # fails for a list BODY; Scryer raises, and Scryer is the reference.)
        # The empty list is the atom '[]' in both: callable, and it fails.
        return False
    if type(t) is list or is_chars(t):
        return True                      # [] / "": the atom '[]'
    if isinstance(t, _BuiltinTerm):
        # A builtin's object (``clausal.between``) is what its CLASS was
        # before W4b-3 slice 3: callable here, as the class was.
        return True
    return is_term_instance(t) and not isinstance(t, nodes.Node)


def _is_nonempty_list(t: Any) -> bool:
    """A non-empty or partial list, or a non-empty string (the list of its
    chars), in any Clausal spelling."""
    from clausal.terms import SegList, SegString  # noqa: PLC0415
    from clausal.logic.cells import chars_text  # noqa: PLC0415
    if type(t) is list:
        return bool(t)
    if is_chars(t):
        return bool(chars_text(t))
    return isinstance(t, (SegList, SegString))


def _type_check(t: Any, what: str) -> None:
    if not _is_callable(t):
        from clausal.logic.builtins.call_body import _culprit  # noqa: PLC0415
        from clausal.logic.cells import chars_text  # noqa: PLC0415
        # A string's culprit is the LIST of its chars, as Scryer reports
        # clause("ab", _): type_error(callable, [a,b]).
        culprit = list(chars_text(t)) if is_chars(t) else _culprit(t)
        raise LogicException(type_error(
            "callable", culprit,
            f"{_CONTEXT}: the {what} {culprit!r} is not a callable term"))


def _as_cell(head: Any) -> Any:
    """A stored head (a cell since P2; a class instance pre-P2) as the cell
    it spells."""
    if is_term_instance(head) and not compound_cell_shape(head)[0]:
        fields = term_field_names(head)
        name = type(head).__name__
        return make_cell(name, *(getattr(head, f) for f in fields)) if fields else name
    return head


def _pattern_as_term(t: Any) -> Any:
    """*t*, a stored head (or a part of one), with every list PATTERN that
    holds a ``StarUnpack`` built as the list term it spells: ``[H, *T]``
    (ISO ``[H|T]``) as the engine's partial list (a ``SegList``), exactly
    what the compiled head would bind an unbound argument to.  Cells and
    lists are walked (nested patterns included); everything else, and a
    part holding no pattern, is returned as it is (the same object).

    Run with the construction's bindings in place (inside
    ``_on_private_trail``): a tail a hoisted argument bound is read through
    its binding, as ``_build_star_list`` reads it.  A stored head is a tree
    the compiler built, so this walks no variable binding but the tails."""
    if type(t) is list:
        parts = [_pattern_as_term(e) for e in t]
        if any(isinstance(e, nodes.StarUnpack) for e in parts):
            from clausal.logic.compiler.terms_to_ast import (  # noqa: PLC0415
                _parse_star_segments)
            from clausal.logic.runtime.body_star_unify import (  # noqa: PLC0415
                _build_multi_star_list, _build_star_list)
            if (isinstance(parts[-1], nodes.StarUnpack) and not any(
                    isinstance(e, nodes.StarUnpack) for e in parts[:-1])):
                return _build_star_list(parts[:-1], parts[-1].value, ())
            return _build_multi_star_list(_parse_star_segments(parts))
        if any(a is not b for a, b in zip(parts, t)):
            return parts
        return t
    if type(t) is tuple and len(t) > 1 and type(t[0]) is str:
        args = [_pattern_as_term(a) for a in t[1:]]
        if any(a is not b for a, b in zip(args, t[1:])):
            return make_cell(t[0], *args)
        return t
    return t


# ── Stored goal -> term ─────────────────────────────────────────────────────


def _is_goal_object(binding: Any) -> bool:
    """A name bound to a runnable goal OBJECT that term construction cannot
    call: a ``_get_dispatch`` implementor that is not a predicate class or a
    builtin class (``ModulePredicate`` and the other out-of-tree adapters).
    Constructing ``match(P, S)`` calls ``match(...)``, and such an object
    raises ``TypeError`` -- its term is the cell."""
    return (hasattr(binding, "_get_dispatch")
            and not isinstance(binding, _BuiltinTerm))


_MISSING = object()


def _needs_cell(name: str, arity: int, namespace: dict, db=None) -> bool:
    """True for a call term construction cannot build:

    - a meta-call special form (``SPECIAL_FORMS``);
    - a name bound to NOTHING -- no module binding and no builtin: a
      procedure not (yet) defined, whose term is still the cell (ISO:
      ``clause/2`` hands back the body as written).  "Nothing" is a missing
      key, not a key bound to ``None``;
    - a name bound to a goal object (``_is_goal_object``);
    - a name bound to a predicate at ANOTHER arity: construction goes
      through that binding and refuses the argument count, where the call
      itself names ``name/arity`` -- a different procedure, spelled as the
      cell;
    - a name bound to a predicate at the RIGHT arity whose functor nothing
      DECLARES (found 2026-10-15, via ``clause/2``/``retract/1`` of a
      clause whose body calls one): construction through an ordinary
      ``Call`` node, when the functor has no export-list / ``-private`` /
      ``-dynamic`` declaration giving it a signature, raises
      ``existence_error(procedure, ...)`` ("nothing declares the
      functor") rather than building the cell -- the same failure a
      WRONG-arity binding gets, just from a different compiler door.
      Typically a local, unexported STATIC predicate (an exported or an
      imported static one already has a declaration elsewhere and reads
      back fine without this).  There is no cheap way to ask the compiler
      "does this functor have a signature" from here, so this checks the
      ROW instead, as a superset: not dynamic and locked.  A locked row
      with no declaration is exactly the broken case; a locked row WITH
      one (exported/imported) is rewritten too, but that is a no-op --
      the rewrite builds the identical cell construction would have built
      on its own.  A clause's own body is read back the same regardless
      of what its calls happen to resolve to today, so this is checked on
      the row, not the binding.
    """
    from clausal.logic.predicate import (  # noqa: PLC0415
        binding_grants_arity, is_declared_predicate_name,
    )
    if (name, arity) in SPECIAL_FORMS:
        return True
    binding = namespace.get(name, _MISSING)
    if binding is _MISSING:
        return (name, arity) not in _BUILTINS and (name, arity) not in _DB_BUILTINS
    if _is_goal_object(binding):
        return True
    if is_declared_predicate_name(binding, db=db):
        if not binding_grants_arity(binding, arity, db, name):
            return True
        row = db.row(name, arity) if db is not None else None
        return row is not None and not (row.dynamic or not row.locked)
    return False


def _spell_as_cells(t: Any, namespace: dict, db=None) -> Any:
    """*t* with every goal term construction cannot build rewritten to the
    node that lowers to its CELL: ``Call(LoadName('findall'), [T, G, L])``
    becomes ``TupleLiteral(['findall', T, G, L])``, which term construction
    builds as ``("findall", T', G', L')`` -- for every call ``_needs_cell``
    names.  Everything else is returned unchanged -- the same
    object when nothing below it changed."""
    import dataclasses  # noqa: PLC0415
    if type(t) is list:
        new = [_spell_as_cells(e, namespace, db) for e in t]
        return t if all(a is b for a, b in zip(new, t)) else new
    if type(t) is tuple:
        new = tuple(_spell_as_cells(e, namespace, db) for e in t)
        return t if all(a is b for a, b in zip(new, t)) else new
    if not isinstance(t, nodes.Node) or not dataclasses.is_dataclass(t):
        return t
    if type(t) is nodes.Cut:
        # D59: a ``.pl`` clause's cut is the atom ``!`` in its Body (ISO).
        return "!"
    if type(t) is nodes.IfThenElse:
        # ISO ``( C -> T )`` / ``( C -> T ; E )``: the ``->`` cell, inside a
        # ``;`` cell when there is an else.
        ite = nodes.TupleLiteral(elements=[
            "->", _spell_as_cells(t.test, namespace, db),
            _spell_as_cells(t.body, namespace, db)])
        if t.orelse is None:
            return ite
        return nodes.TupleLiteral(elements=[
            ";", ite, _spell_as_cells(t.orelse, namespace, db)])
    if (type(t) is nodes.Call and type(t.func) is nodes.LoadName
            and not t.kwargs and _needs_cell(t.func.name, len(t.args),
                                             namespace, db)):
        if not t.args:
            # A 0-arity cell IS its atom -- ``TupleLiteral(['zst'])`` would
            # build the 1-tuple ``('zst',)``, which construction refuses as
            # a reserved shape (found 2026-10-15: a local static 0-arity
            # callee, e.g. ``t(2, _) :- zst.``, crashed with a raw Python
            # TypeError instead of reading back as the atom ``zst``,
            # because this was the first path that routed an ordinary
            # 0-arity predicate call here at all).
            return t.func.name
        return nodes.TupleLiteral(
            elements=[t.func.name] + [_spell_as_cells(a, namespace, db)
                                      for a in t.args])
    changed = {}
    for f in dataclasses.fields(t):
        v = getattr(t, f.name)
        nv = _spell_as_cells(v, namespace, db)
        if nv is not v:
            changed[f.name] = nv
    return dataclasses.replace(t, **changed) if changed else t


def _capturing_thunk(t: Any) -> Any:
    """The first deferred Python expression (``++(...)``, an f-string, a
    regex group binding) in *t* that READS clause variables, or ``None``.

    Such a goal is a Python closure over the clause's variables, not a term:
    building it evaluates it, with those variables unbound -- the f-string
    ``f"v{Y}"`` builds the string ``'v_0'``.  So a clause holding one has no
    Body term (see ``_unrepresentable``).  A thunk that reads NO variable (a
    quantity literal ``5(m)``, ``++len("ab")``) is a constant and builds as
    its value, exactly as term position builds it."""
    import dataclasses  # noqa: PLC0415
    from clausal.terms import PyThunk  # noqa: PLC0415
    # A work stack, first child first, not recursion: an asserted clause
    # can hold a term thousands deep.
    stack = [t]
    while stack:
        t = stack.pop()
        if isinstance(t, PyThunk):
            if t.var_objects:
                return t
            continue
        if type(t) in (list, tuple):
            stack.extend(reversed(t))
        elif isinstance(t, nodes.Node) and dataclasses.is_dataclass(t):
            stack.extend(getattr(t, f.name)
                         for f in reversed(dataclasses.fields(t)))
    return None


# The GOAL-position arguments of each meta-call special form (the rest are
# data): a thunk there is code the goal runs, not a value.
_GOAL_ARGS = _SPECIAL_FORM_GOALS     # clausal/logic/special_forms.py


# Goal-taking BUILTINS that are not special forms: their goal argument is
# run, so a thunk there is code.  (call/N is handled by name.)  THE table:
# ``special_forms.GOAL_BUILTINS`` (aggregate_all/3, time_goal/1,2,
# phrase/2,3, maplist & co.).
_BUILTIN_GOAL_ARGS = BUILTIN_GOAL_POSITIONS


def _goal_positions(name: str, n: int, db) -> tuple:
    """The argument positions of a ``name/n`` call that are GOALS: call/N
    and call_goal/N's first (``CLOSURE_CALLERS``), a special form's
    (``_GOAL_ARGS``), a goal-taking builtin's (``_BUILTIN_GOAL_ARGS``:
    aggregate_all, time_goal, phrase, maplist & co.), and a user
    predicate's ``-meta_predicate`` positions whose spec qualifies (``:`` or
    an integer, Scryer's ``qualified_spec``)."""
    if n and name in CLOSURE_CALLERS:
        return (0,)
    hit = _GOAL_ARGS.get((name, n)) or _BUILTIN_GOAL_ARGS.get((name, n))
    if hit:
        return hit
    specs = db.meta_predicate_specs(name, n) if db is not None else None
    if specs:
        from clausal.logic.meta_predicate import is_qualifying_spec  # noqa: PLC0415
        return tuple(i for i, sp in enumerate(specs) if is_qualifying_spec(sp))
    return ()


def _goal_thunk(goals: list, db=None) -> Any:
    """The first ``PyThunk`` in a GOAL position of *goals*, or ``None``.

    A thunk used as a goal (``fx(1) <- ++print("x")``) is Python code run
    for its effect, not a term -- even one that reads no variable.  Building
    the Body evaluates every thunk it reaches, so a goal thunk would run its
    side effect on every clause/2 call and leave its RETURN VALUE (``None``)
    where the goal was.  Goal positions: an element of the body, the
    operands of a conjunction / ``or`` / ``not`` / ``if_``, and the goal
    arguments of a call (``_goal_positions``)."""
    from clausal.terms import PyThunk  # noqa: PLC0415

    def walk(g):
        if isinstance(g, PyThunk):
            return g
        if type(g) is nodes.TupleLiteral:
            subs = g.elements
        elif type(g) in (nodes.And, nodes.Or):
            subs = (g.left, g.right)
        elif type(g) is nodes.Not:
            subs = (g.operand,)
        elif type(g) is nodes.IfExpr:
            subs = (g.test, g.body, g.orelse)
        elif type(g) is nodes.IfThenElse:
            subs = tuple(x for x in (g.test, g.body, g.orelse) if x is not None)
        elif type(g) is nodes.Call and type(g.func) is nodes.LoadName:
            idx = _goal_positions(g.func.name, len(g.args), db)
            subs = [g.args[i] for i in idx if i < len(g.args)]
        else:
            return None
        for sub in subs:
            hit = walk(sub)
            if hit is not None:
                return hit
        return None

    for g in goals:
        hit = walk(g)
        if hit is not None:
            return hit
    return None


def _no_term_form(goals: list, db=None) -> "str | None":
    """Why *goals* cannot be built as terms without running Python, or
    ``None``: a thunk in goal position, or one that reads clause
    variables."""
    hit = _goal_thunk(goals, db)
    if hit is not None:
        return (f"its body runs the Python expression {hit!r} as a goal, "
                f"which is code, not a term")
    hit = _capturing_thunk(goals)
    if hit is not None:
        return (f"it holds the Python expression {hit!r}, which reads the "
                f"clause's variables and so is not a term")
    return None


def _as_goal(goals: list) -> Any:
    """The goal list as ONE goal node: ``True`` for none, the goal for one,
    the conjunction ``TupleLiteral`` for more."""
    if not goals or goals == [True]:
        return True
    if len(goals) == 1:
        return goals[0]
    return nodes.TupleLiteral(elements=list(goals))


# ── ISO bodies (Prolog-surface clauses) ─────────────────────────────────────


def iso_bodies(db) -> bool:
    """True when *db*'s clauses were lowered by the native ISO front end
    (a ``.pl`` or Clausal Prolog module).  Such a clause carries its body
    AS READ (``Clause.source_body``, see :func:`clause_terms`): the ISO term
    with every ``','``/2, ``;``, ``\\+``, ``M:G``, grouping and
    ``fail``/``false`` as written, which clause/2 and retract/1 hand back
    and match.

    Rebuilding a Body from the lowered goals instead cannot be faithful:
    the engine stores a conjunction as a FLAT goal list (a tuple whose
    first element is an atom is a CELL, so ``nl, X = 1`` read back as
    ``nl(X = 1)`` and ``retract((d(_) :- (_, _)))`` removed
    ``d(X) :- X = 1``), and the lowering drops grouping, module qualifiers
    and the fail/false spelling.  Seam modules keep the term their term
    position builds from the same text (the flat tuple)."""
    module_dict = getattr(db, "module_dict", None)
    if not module_dict:
        return False
    return getattr(module_dict.get("__loader__"), "frontend", None) == "native"


class _Built:
    """A compiled construction over one clause's own variables.

    ``direct``: ``(Var, value)`` pairs bound straight onto the private trail
    -- a hoisted ``Unify`` whose argument is data (variables included)
    needs no compile.
    ``fn``/``params``: the query that runs the rest (``None`` when nothing
    is left): the non-plain hoisted goals, then ``Out = <body remainder>``.
    ``out``: the Body -- ``Out``, ``True``, or ``None`` for a HEAD-only
    construction.  ``why``: ``None``, or why the body cannot be a term.
    """

    __slots__ = ("direct", "fn", "params", "out", "why")

    def __init__(self, direct, fn, params, out, why):
        self.direct, self.fn, self.params = direct, fn, params
        self.out, self.why = out, why


def _compile(goals: list, home_db):
    from clausal.logic.solve import _compile_as_query  # noqa: PLC0415
    from clausal.logic.builtins.call_body import _module_for  # noqa: PLC0415
    if not goals:
        return None, ()
    fn, params = _compile_as_query(_as_goal(goals), _module_for(home_db))
    return fn, tuple(params)


# What building a goal the construction cannot express raises: a name with
# no term class (``NameError``), an object that cannot be called to build one
# (``TypeError``), a node term position refuses (``NotImplementedError``,
# ``SyntaxError`` -- a lambda argument, say).
_BUILD_ERRORS = (NameError, TypeError, NotImplementedError, SyntaxError)

_PLAIN = (int, float, str, bool, bytes, type(None))


def _plain(v: Any, vars_ok: bool = False) -> bool:
    """Data that is its own term: an atomic value, or a list / tuple of
    them, read through bound variables (a term a program built, ``f(R)``
    with ``R`` bound to the next cell, is as plain as the literal).
    Anything else -- a ``Call`` node, a ``PyThunk``, an unbound Var unless
    *vars_ok* -- goes through the compiled construction.  Iterative: a
    100k-nested asserted term is plain data too (2026-10-24)."""
    stack = [v]
    seen: set = set()
    while stack:
        d = deref(stack.pop())
        if type(d) in _PLAIN or (vars_ok and is_var(d)):
            continue
        if type(d) in (list, tuple):
            if id(d) not in seen:        # a shared or cyclic sub-term is read once
                seen.add(id(d))
                stack.extend(d)
            continue
        return False
    return True


def _split_lead(lead: list) -> tuple:
    """``(direct, rest)``: the leading hoisted ``Unify(V, data)`` goals as
    pairs, and the goals from the first one that is not.

    *data* may hold the clause's own unbound variables (``f(t, g(X), [X])``
    hoists ``g(X)`` and ``[X]``): unifying the pair binds ``V`` to the
    stored term, exactly what the compiled ``Unify`` would, since that query
    is handed the same clause variables as its params.  Compiling such a
    fact's head instead cost a query compile per fact, each copying the
    module's globals -- O(facts x globals) to load a table of facts that
    share a variable between arguments (todo/done/
    fact-table-with-shared-variables-loads-quadratically-2026-12-01.md)."""
    from clausal.terms import Unify  # noqa: PLC0415
    direct = []
    for i, g in enumerate(lead):
        if type(g) is Unify and is_var(g.left) and _plain(g.right, vars_ok=True):
            direct.append((g.left, g.right))
        else:
            return tuple(direct), list(lead[i:])
    return tuple(direct), []


# id(clause) -> (weakref to it, {"head": _Built, "full": _Built}).  Kept OFF
# the Clause, so a stored clause never carries a compiled function (nothing
# that copies or pickles one has to know about it); the weakref drops the
# entry with the clause.
_BUILT_CACHE: dict = {}


def _cache_for(clause) -> dict:
    key = id(clause)
    entry = _BUILT_CACHE.get(key)
    if entry is not None and entry[0]() is clause:
        return entry[1]
    slot: dict = {}
    _BUILT_CACHE[key] = (
        weakref.ref(clause, lambda _r, k=key: _BUILT_CACHE.pop(k, None)), slot)
    return slot


def _head_built(clause, home_db) -> _Built:
    """The HEAD-only construction: ``body[:hoisted]`` alone -- for a fact
    table, just the direct pairs, no compile at all.  When the hoisted
    arguments cannot be built (a thunk reading clause variables, a build
    error) it builds NOTHING and carries *why*: ``head_matches`` then
    matches the stored head as it is, hoisted positions still fresh
    variables, and the caller refuses the clause if that matches."""
    slot = _cache_for(clause)
    built = slot.get("head")
    if built is None:
        lead = list(clause.body[:clause.hoisted])
        why = _no_term_form(lead, home_db)
        if why is None:
            direct, rest = _split_lead(lead)
            try:
                fn, params = _compile(rest, home_db)
            except _BUILD_ERRORS as exc:
                why = f"its head cannot be built as a term ({exc})"
            else:
                built = _Built(direct, fn, params, None, None)
        if built is None:
            built = _Built((), None, (), None, why)
        slot["head"] = built
    return built


def _head_failed(clause, home_db, exc) -> _Built:
    """Record that the head-only construction raised at RUN time."""
    built = _Built((), None, (), None,
                   f"its head cannot be built as a term ({exc})")
    _cache_for(clause)["head"] = built
    return built


def _full_built(clause, home_db, why: "str | None" = None) -> _Built:
    """The construction of ``(Head, Body)``, compiled once and cached: it
    mentions only the clause's OWN variables, which never change, so one
    compile serves every later ``clause/2`` call.  When the body has no term
    form this is the head-only construction with *why* set; *why* forces
    that (after the full one failed at run time)."""
    slot = _cache_for(clause)
    cached = slot.get("full")
    if cached is not None and (why is None or cached.why is not None):
        return cached
    from clausal.terms import Unify  # noqa: PLC0415
    rest = list(clause.body[clause.hoisted:])
    head = _head_built(clause, home_db)
    if why is None:
        why = head.why or _no_term_form(rest, home_db)
    built = None
    if why is None:
        namespace = getattr(home_db, "module_dict", None) or {}
        body = _spell_as_cells(_as_goal(rest), namespace, home_db)
        if body is True:
            built = _Built(head.direct, head.fn, head.params, True, None)
        else:
            _, lead = _split_lead(list(clause.body[:clause.hoisted]))
            out = Var()
            try:
                fn, params = _compile(
                    lead + [Unify(left=out, right=body)], home_db)
            except _BUILD_ERRORS as exc:
                why = f"its body cannot be built as a term ({exc})"
            else:
                built = _Built(head.direct, fn, params, out, None)
    if built is None:
        built = _Built(head.direct, head.fn, head.params, None, why)
    slot["full"] = built
    return built


def _is_term_data(t) -> bool:
    """True when the body as read (``Clause.source_body``) is already the
    term: variables, atomic values and cells/lists of them.  Anything else
    -- a node, a ``PyThunk``, any other engine object -- is a compile-time
    expansion the lowering left for the compiled body to evaluate, and goes
    through :func:`_source_built`."""
    stack = [t]
    while stack:
        t = stack.pop()
        if type(t) in _PLAIN or is_var(t):
            continue
        if type(t) in (list, tuple):
            stack.extend(t)
            continue
        return False
    return True


def _engine_object_in(t):
    """The first node or ``PyThunk`` in the built Body *t* (lists and cells
    walked), or ``None``.  Either is engine internals, never a term."""
    from clausal.terms import PyThunk  # noqa: PLC0415
    stack = [t]
    while stack:
        t = deref(stack.pop())
        if isinstance(t, (nodes.Node, PyThunk)):
            return t
        if type(t) in (list, tuple):
            stack.extend(t)
    return None


def _source_built(clause, home_db) -> _Built:
    """The construction of ``(Head, Body)`` from the body AS READ, for an
    ISO rule whose source term holds a compile-time expansion
    (:func:`_is_term_data` is False): ``Out = <source term>`` through the
    query compiler, the lowering the clause's own goals had -- so
    ``constant(three)`` is ``3``, ``[1|T]`` the partial list.  Compiled
    once and cached, like :func:`_full_built`."""
    slot = _cache_for(clause)
    built = slot.get("source")
    if built is not None:
        return built
    from clausal.terms import Unify  # noqa: PLC0415
    head = _head_built(clause, home_db)
    why = head.why
    if why is None:
        _, lead = _split_lead(list(clause.body[:clause.hoisted]))
        out = Var()
        try:
            fn, params = _compile(
                lead + [Unify(left=out, right=clause.source_body)], home_db)
        except _BUILD_ERRORS as exc:
            why = f"its body cannot be built as a term ({exc})"
        else:
            built = _Built(head.direct, fn, params, out, None)
    if built is None:
        built = _Built(head.direct, head.fn, head.params, None, why)
    slot["source"] = built
    return built


def _source_failed(clause, exc) -> _Built:
    """Record that the source construction raised at RUN time."""
    built = _Built((), None, (), None,
                   f"its body cannot be built as a term ({exc})")
    _cache_for(clause)["source"] = built
    return built


class _ConstructionFailed(Exception):
    """The construction query had no solution -- it only binds fresh
    variables, so this is an engine defect, reported like a build error."""


class _BuildFailed(Exception):
    """The CONSTRUCTION itself raised one of ``_BUILD_ERRORS`` (or had no
    solution): a fact about the clause, which the caller may cache.  Nothing
    else is wrapped -- an exception from the ``then`` callback (which unifies
    with the CALLER's term) or any other error propagates as it is, uncached,
    so a transient failure does not make a clause uninspectable for good."""

    def __init__(self, exc):
        super().__init__(str(exc))
        self.exc = exc


_NO_SOLUTION = object()


def _on_private_trail(built: _Built, then, trail=None):
    """Run *built* on a private trail, call ``then(tmp)`` with its bindings
    in place, undo, and return what *then* returned.

    The construction binds the STORED clause's variables, so nothing else
    may see them bound -- a meta-interpreter calls clause/2 again, on the
    same clause, while an answer is live.  The drive is CLOSED before the
    trail is undone, so no suspended frame outlives the bindings it ran on.
    A build error from the construction comes out as ``_BuildFailed``.

    *trail*, when given, is used instead of a fresh one, between a mark and
    an undo -- the bindings are just as temporary.  A probe that unifies
    with the CALLER's term must pass the caller's trail: a ``freeze/2`` goal
    that the probe wakes is a closure over the ENGINE trail, so whatever it
    binds lands there; on a private trail those bindings sat below the
    caller's mark and outlived the probe (``freeze(Y, Y = X), clause(p(Y),
    true)`` answered only its first clause)."""
    from clausal.logic.solve import _drive_trampoline  # noqa: PLC0415
    tmp = Trail() if trail is None else trail
    mark = tmp.mark()
    gen = None
    try:
        try:
            for v, value in built.direct:
                unify(v, value, tmp)          # a fresh head Var: binds
            if built.fn is not None:
                for pv, value in built.params:
                    unify(pv, value, tmp)
                gen = _drive_trampoline(built.fn, tmp)
                if next(gen, _NO_SOLUTION) is _NO_SOLUTION:
                    raise _ConstructionFailed(
                        "the construction query has no solution")
        except (*_BUILD_ERRORS, _ConstructionFailed) as exc:
            raise _BuildFailed(exc) from exc
        return then(tmp)
    finally:
        if gen is not None:
            gen.close()
        tmp.undo(mark)


class OpenConjunction:
    """A body pattern ``(G1, ..., Gk, Rest)`` whose tail Rest is unbound:
    it matches a stored flat body of MORE than k goals, Rest taking the
    remaining goals (one goal as itself, several as the flat tuple).
    *top* is False for one nested inside a construct (see
    :func:`unify_body`)."""
    __slots__ = ("prefix", "tail", "top")

    def __init__(self, prefix, tail, top=True):
        self.prefix = prefix
        self.tail = tail
        self.top = top


class ClosedConjunction:
    """A body pattern ``(G1, ..., Gk)`` (k >= 2, no open tail).  Kept apart
    from a plain tuple so it never matches an if-then-else body:
    ``_spell_as_cells`` spells that as the 3-tuple ``(";", ("->", C, T), E)``
    / ``("->", C, T)``, which a bare tuple pattern of three goals unified
    with (D59 review).  *top* as for :class:`OpenConjunction`."""
    __slots__ = ("goals", "top")

    def __init__(self, goals, top=True):
        self.goals = goals
        self.top = top


def _is_ite_cell(b) -> bool:
    """A stored body that is ONE if-then(-else) goal -- the ISO cell
    ``_spell_as_cells`` builds -- not a flat conjunction tuple."""
    return type(b) is tuple and len(b) == 3 and b[0] in (";", "->")


def engine_body_pattern(t, _top=True, *, iso: bool = False):
    """A body PATTERN in the shape :func:`clause_terms` hands a Body back.

    It depends on *iso* (keyword-only) -- :func:`iso_bodies` of the
    clauses' home database, so the caller resolves the procedure first:

    - *iso* (a ``.pl`` / Clausal Prolog procedure, whose Body is the term
      as read): the pattern itself, with a seam caller's spellings made
      ISO (:func:`_iso_pattern`).  An if-then-else body is then its own
      ISO cell and a conjunction pattern its ``','`` cells, so the two
      never meet.
    - otherwise (a seam procedure, whose Body is the term the seam builds:
      the atom ``true`` is True, ``\\+ G`` the Not node, a ``';'``/2 cell
      the Or node, and a conjunction the flat tuple): a
      right-nested ``','``/2 cell chain is the flat tuple of its goals --
      an :class:`OpenConjunction` when its tail is unbound, else a
      :class:`ClosedConjunction`.  An if-then-else spelled by
      ``_spell_as_cells`` keeps its ``->`` cell (D59).  *_top* is False
      below the top level (see :func:`_conjunction_body`).  Known residue:
      a body written ``(A, B), C`` matches nothing.

    Match with :func:`unify_body`."""
    if iso:
        return _iso_pattern(t)
    t = deref(t)
    if type(t) is str and t == "true":
        return True
    if type(t) is tuple and len(t) == 2 and t[0] == "\\+":
        return nodes.Not(operand=engine_body_pattern(t[1], False))
    if type(t) is not tuple or len(t) != 3 or type(t[0]) is not str:
        return t
    if t[0] == "->":
        # D59: a .pl clause's if-then is spelled as its ISO cell (and its
        # cut as the atom ``!``) by ``_spell_as_cells``, so the pattern
        # keeps the cell; only the goals inside it are rebuilt.
        return ("->", engine_body_pattern(t[1], False),
                engine_body_pattern(t[2], False))
    if t[0] == ";":
        left = deref(t[1])
        if type(left) is tuple and len(left) == 3 and left[0] == "->":
            return (";", engine_body_pattern(left, False),
                    engine_body_pattern(t[2], False))
        return nodes.Or(left=engine_body_pattern(t[1], False),
                        right=engine_body_pattern(t[2], False))
    if t[0] != ",":
        return t
    goals = []
    x = t
    while type(x) is tuple and len(x) == 3 and x[0] == ",":
        left = deref(x[1])
        if type(left) is tuple and len(left) == 3 and left[0] == ",":
            # ((A, B), C): the clause as written had that grouping, which
            # the compiler's flat body no longer shows -- no match
            return t
        goals.append(engine_body_pattern(left, False))
        x = deref(x[2])
    if is_var(x):
        return OpenConjunction(tuple(goals), x, _top)
    goals.append(engine_body_pattern(x, False))
    return ClosedConjunction(tuple(goals), _top)


def _conjunction_body(pattern, body) -> bool:
    """Whether the stored *body* can be the conjunction a conjunction
    *pattern* asks for.  Never an if-then-else cell.  Below the top level,
    never a tuple whose slot 0 is a str either: there it is ONE compound
    goal (``("=", X, 2)``), and the flat-tuple conjunction cannot be told
    apart from it -- reading it as a conjunction deleted clauses Scryer
    keeps (a nested ``(_, _)`` matched ``X = 2``).  The cost is a miss on a
    nested conjunction whose first goal is an atom."""
    return (type(body) is tuple and not _is_ite_cell(body)
            and (pattern.top or not (body and type(body[0]) is str)))


def _iso_pattern(t):
    """A body pattern against an ISO-surface procedure, whose Body is the
    ISO term as read: the pattern unifies with it as it is.  Only a SEAM
    caller's spellings change, at any depth: a tuple whose first element
    is not a name is the seam's conjunction (a Prolog compound always has
    a name) -- the right-nested ``','(A, ','(B, C))`` -- and the seam's
    Not / Or nodes are the ``\\+`` / ``;`` cells.  Any other seam node
    (``X is 1``, ``X > 0``) stays a node and matches nothing: a miss."""
    t = deref(t)
    if type(t) is nodes.Not:
        return ("\\+", _iso_pattern(t.operand))
    if type(t) is nodes.Or:
        return (";", _iso_pattern(t.left), _iso_pattern(t.right))
    if type(t) is list:
        new = [_iso_pattern(e) for e in t]
        return t if all(a is b for a, b in zip(new, t)) else new
    if type(t) is not tuple or not t:
        return t
    if type(t[0]) is not str:
        if len(t) == 1:
            return _iso_pattern(t[0])
        parts = [_iso_pattern(e) for e in t]
        out = parts[-1]
        for p in reversed(parts[:-1]):
            out = (",", p, out)
        return out
    args = [_iso_pattern(a) for a in t[1:]]
    if all(a is b for a, b in zip(args, t[1:])):
        return t
    return (t[0], *args)


class FailClosedBody:
    """A Body that is not faithfully the clause as written: an ISO-surface
    rule whose lowering rewrote it (reif's if_/3) or that carries no body
    as read (:func:`clause_terms`).  :func:`unify_body` lets only an
    UNBOUND pattern take it: a bound pattern never matches, so retract
    misses the clause rather than delete one ISO would keep."""
    __slots__ = ("term",)

    def __init__(self, term):
        self.term = term


def unify_body(pattern, body, trail) -> bool:
    """Unify an :func:`engine_body_pattern` result with a stored body.

    A stored if-then-else body is ONE goal (the ISO cell), never a
    conjunction; an ``Or`` pattern ``(A ; B)`` matches its ``;`` cell
    (Scryer: ``clause(d(_), (A ; B))`` gives ``A = (C -> T)``); and every
    construct pattern is matched part by part, so a conjunction nested in
    it keeps its own rule (:func:`_conjunction_body`)."""
    if type(body) is FailClosedBody:
        if type(pattern) is OpenConjunction or not is_var(deref(pattern)):
            return False
        return unify(pattern, body.term, trail)
    tp = type(pattern)
    if tp is ClosedConjunction:
        body = deref(body)
        if (not _conjunction_body(pattern, body)
                or len(body) != len(pattern.goals)):
            return False
        return all(unify_body(p, g, trail)
                   for p, g in zip(pattern.goals, body))
    if tp is OpenConjunction:
        body = deref(body)
        k = len(pattern.prefix)
        if not _conjunction_body(pattern, body) or len(body) <= k:
            return False
        for p, g in zip(pattern.prefix, body):
            if not unify_body(p, g, trail):
                return False
        rest = body[k:]
        return unify(pattern.tail, rest[0] if len(rest) == 1 else rest, trail)
    if tp is nodes.Or:
        body = deref(body)
        if type(body) is nodes.Or:
            return (unify_body(pattern.left, body.left, trail)
                    and unify_body(pattern.right, body.right, trail))
        if _is_ite_cell(body) and body[0] == ";":
            return (unify_body(pattern.left, body[1], trail)
                    and unify_body(pattern.right, body[2], trail))
        return False
    if tp is nodes.Not:
        body = deref(body)
        return (type(body) is nodes.Not
                and unify_body(pattern.operand, body.operand, trail))
    if _is_ite_cell(pattern):
        # an if-then(-else) pattern cell: part by part
        body = deref(body)
        return (_is_ite_cell(body) and body[0] == pattern[0]
                and unify_body(pattern[1], body[1], trail)
                and unify_body(pattern[2], body[2], trail))
    return unify(pattern, body, trail)


def head_matches(clause, home_db, cell, trail=None) -> "tuple[bool, str | None]":
    """``(matched, why)``: whether *clause*'s head, hoisted arguments put
    back, unifies with the query head *cell* -- decided on the private
    trail, with nothing copied and the body not built.  The filter that
    keeps ``clause(p(1), B)`` on a large table from building every clause.

    *why* is set when the hoisted arguments cannot be built: *matched* then
    says whether the stored head with those positions left as fresh
    variables unifies -- the clause MAY be the one asked about, and the
    caller refuses it rather than answer with a wrong head.

    *trail* is the CALLER's trail (see ``_on_private_trail``): the probe
    unifies with the caller's *cell*, which may wake a coroutine."""
    head = _as_cell(clause.head)
    built = _head_built(clause, home_db)

    def probe(tmp):
        return bool(unify(cell, _pattern_as_term(head), tmp))
    try:
        matched = _on_private_trail(built, probe, trail)
    except _BuildFailed as failed:
        built = _head_failed(clause, home_db, failed.exc)
        matched = _on_private_trail(built, probe, trail)
    return matched, built.why


def clause_terms(clause, home_db) -> tuple:
    """``(Head, Body, why)`` for *clause*: the head with its hoisted
    arguments put back and the body remainder as a term, both a FRESH
    renaming.  When the body cannot be a term, Body is ``None`` and *why*
    says so.

    The contract (clause/2, retract/1 and outside callers such as
    explanation/provenance tools rely on it; pinned in
    ``tests/test_clause_terms_shape.py``):

    - ``(Head, Body, None)``, or ``(None, None, why)`` with *why* a str.
    - Head and Body are TERMS, in the engine's runtime representation --
      what the compiled clause would bind its arguments to: an atom is a
      ``str``, a compound a cell ``(functor, *args)``, a proper list a
      ``list``, a string the chars carrier, and a partial list ``[H|T]``
      the engine's partial list (a ``SegList`` whose tail is an unbound
      variable), never the compiler's head pattern ``[H, StarUnpack(T)]``:
      no head PATTERN node survives.  (A seam term may still hold the
      seam's operator nodes -- ``H - T`` is ``Sub`` -- as term position
      builds them; those are terms there.)
    - Head and Body share their variables (one renaming of the clause),
      and none is shared with the stored clause or a previous call.
    - Body is ``True`` for a fact; else the term (seam: the plain tuple for
      a conjunction; ISO surface: the body as read, ``','``/2 cells), or a
      :class:`FailClosedBody` wrapping it (see below).

    An ISO-surface rule (:func:`iso_bodies`) hands back its body AS READ
    (``Clause.source_body``), renamed together with the head.  It is a
    :class:`FailClosedBody` -- only an unbound pattern takes it -- when
    the lowering rewrote the body (``source_rewritten``: reif's if_/3) or
    when the clause carries no source term at all (then the Body is the
    term rebuilt from the lowered goals, which is only approximate)."""
    from clausal.logic.builtins.inspection import _copy_term  # noqa: PLC0415
    head = _as_cell(clause.head)
    iso_rule = (iso_bodies(home_db)
                and clause.body[clause.hoisted:] not in ([], [True]))
    src = getattr(clause, "source_body", None) if iso_rule else None
    if src is not None:
        if _is_term_data(src):
            built = _head_built(clause, home_db)
            out = src
        else:
            # a compile-time expansion the lowering left for the compiled
            # body to evaluate (constant/1's thunk, a partial list's
            # StarUnpack, ``undefined``'s LoadName): built by the SAME
            # construction, so Body is the term the compiled body sees
            built = _source_built(clause, home_db)
            out = built.out
        if built.why is None:
            try:
                h, b = _on_private_trail(
                    built, lambda tmp: _copy_term(
                        (_pattern_as_term(head), out), {}))
            except _BuildFailed as failed:
                if out is src:
                    built = _head_failed(clause, home_db, failed.exc)
                else:
                    built = _source_failed(clause, failed.exc)
            else:
                # (a plain source term holds none: _is_term_data walked it)
                leak = None if out is src else _engine_object_in(b)
                if leak is not None:
                    # fail closed: never hand an engine object out as a term
                    return None, None, (
                        f"its body holds {type(leak).__name__} {leak!r}, "
                        f"an engine object, not a term")
                if getattr(clause, "source_rewritten", False):
                    b = FailClosedBody(b)
                return h, b, None
        return None, None, built.why
    built = _full_built(clause, home_db)
    if built.why is None:
        try:
            h, b = _on_private_trail(
                built, lambda tmp: _copy_term(
                    (_pattern_as_term(head), built.out), {}))
            # an ISO rule with no source term: approximate, fail closed
            return h, (FailClosedBody(b) if iso_rule else b), None
        except _BuildFailed as failed:
            built = _full_built(
                clause, home_db,
                why=f"its body cannot be built as a term ({failed.exc})")
    return None, None, built.why


# ── Head resolution ─────────────────────────────────────────────────────────


def _resolve(db, head):
    """The row whose clauses *head* reads, as ``(row, cell_head)``; ``None``
    for an unknown procedure (fails).  Raises for everything ISO refuses."""
    from clausal.logic.builtins.call_body import _construct, is_body_term  # noqa: PLC0415
    from clausal.logic.builtins.higher_order import _calling_module  # noqa: PLC0415
    from clausal.logic.builtins.io import _indicator_row  # noqa: PLC0415

    head = qualify_mangled_goal(head, db)
    ok, functor = compound_cell_shape(head)
    if ok and functor == QUALIFIED_GOAL_FUNCTOR and len(head) == 3:
        module, inner = resolve_qualified_goal_cell(
            head, _CONTEXT, _calling_module(db))
        inner = deref(inner)
        if is_var(inner):
            raise LogicException(instantiation_error(
                f"{_CONTEXT}: the head of M:Head is unbound"))
        _type_check(inner, "head")
        return _resolve(module.db, inner)
    if is_body_term(head):
        name, arity = _construct(head)
        raise _private(name, arity, "is a control construct")
    if isinstance(head, _BuiltinTerm):
        head = head._functor           # its class's __name__ before slice 3
    if type(head) is str:
        name, arity, cell = head, 0, head
    elif compound_cell_shape(head)[0]:
        name, arity, cell = head[0], len(head) - 1, head
    elif is_term_instance(head):
        cell = _as_cell(head)
        name, arity = (cell, 0) if type(cell) is str else (cell[0], len(cell) - 1)
    elif _is_empty_list(head):
        # [] or "": the atom '[]' (ISO 6.3.5, D70), whose procedure is keyed
        # by its spelling -- the head a ``[].`` clause stores.
        name, arity, cell = NIL_SPELLING, 0, NIL_SPELLING
    else:
        return None
    if name in CELL_GOAL_CONTROL_FUNCTORS or (
            arity == 0 and name in _ZERO_ARITY_CONTROL):
        raise _private(name, arity, "is a control construct")
    if (name, arity) in _RESERVED_DB_INDICATORS:
        raise _private(name, arity, "is a grammar rule, not a clause")
    row = _indicator_row(db, name, arity, None) if db is not None else None
    if row is not None:
        if row.dynamic or not row.locked:
            return row, cell
        raise _private(name, arity, "is a static procedure")
    if (name, arity) in SPECIAL_FORMS:
        raise _private(name, arity, "is a control construct")
    if (name, arity) in _BUILTINS or (name, arity) in _DB_BUILTINS:
        raise _private(name, arity, "is a builtin predicate")
    return None


@_db_builtin("clause", 2, fields=("head", "body"))
def _clause_factory(db):
    """clause(Head, Body) — ISO 8.8.1; see the module docstring."""

    def clause__2(head, body, trail, k):
        h = deref(head)
        if is_var(h):
            raise LogicException(instantiation_error(
                f"{_CONTEXT}: the head is unbound"))
        _type_check(h, "head")
        b = deref(body)
        if not is_var(b):
            _type_check(b, "body")
        resolved = _resolve(db, h)
        if resolved is None:
            return
        row, cell = resolved
        home = row.db
        if not is_var(b):
            # the Prolog spelling of a body (the atom ``true``, ``','``/2
            # and ``';'``/2 cells) as the engine's body term -- which, for
            # a conjunction, depends on the procedure's surface
            body = engine_body_pattern(b, iso=iso_bodies(home))
        # The logical update view (ISO 7.5.4): the clauses as they are NOW;
        # an assertz/retract made while this iterates changes nothing here.
        for clause in list(row.clauses):
            # Head first, cheaply: the body is built only for a clause the
            # query selects.
            matched, why = head_matches(clause, home, cell, trail)
            if not matched:
                continue
            if why is not None:
                name, arity = row.key
                raise _private(name, arity, (
                    f"has a clause with no term form -- {why}"))
            c_head, c_body, why = clause_terms(clause, home)
            if why is not None:
                name, arity = row.key
                raise _private(name, arity, (
                    f"has a clause whose body has no term form -- {why}"))
            mark = trail.mark()
            if unify(cell, c_head, trail) and unify_body(body, c_body, trail):
                yield None
            trail.undo(mark)

    return clause__2
