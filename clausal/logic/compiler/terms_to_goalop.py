"""``terms_to_goalop`` — convert a clause body (term/AST-node list) into
a :class:`~clausal.logic.compiler.ir.GoalOp` tree.

Slice D2 prototype: handles the binding / constraint / membership subset
plus list-body and ``TupleLiteral`` conjunction.  Everything else raises
``NotImplementedError`` via :func:`_not_yet` so the D4 parallel-implementation
harness can fall back to the legacy path cleanly.

Subset covered:

- ``nodes.Unify`` / ``nodes.DoesNotUnify`` → :class:`Unify` / :class:`Dif`
- ``nodes.Evaluate`` (``eval_(RHS, LHS)``; formerly ``LHS := RHS``) → :class:`ArithEval`
- ``nodes.Lt`` / ``LtE`` / ``Gt`` / ``GtE`` / ``ArithEq`` / ``ArithNeq``
  → :class:`FDCompare`
- ``nodes.StructuralEq`` / ``StructuralNeq`` → :class:`StructuralEq`
- ``nodes.in_`` / ``NotIn`` → :class:`MemberIn`
- ``list`` body / ``TupleLiteral`` in goal position → flattened
  :class:`Sequence`

Coverage expands one construct at a time through Slice D5 (see
``todo/slice_d_goalop_ir.md``).
"""

from __future__ import annotations

from typing import Any, NoReturn

from clausal.pythonic_ast import nodes
from clausal.terms import DictTerm, PyThunk, Undefined
from clausal.logic.variables import is_var
from clausal.logic.compiler.terms_to_ast import (
    _is_star_list,
    _dotted_name_from_loadattr,
)
from clausal.logic.compiler.ite_reified import (
    NonReifiable, _is_reifiable, if_expansion,
)
from clausal.logic.compiler.tabled_naf import _is_tabled_naf
from clausal.logic.compiler.ir import (
    Alternate,
    ArithEval,
    Branch,
    Cut,
    Dif,
    Fail,
    FDCompare,
    FDOp,
    GoalOp,
    IfThenElse,
    ListPatternUnify,
    MemberIn,
    MetaCall,
    Negate,
    PyThunkOp,
    ReifiedKind,
    Sequence,
    StructuralEq,
    SubCall,
    Unify,
)


# Meta-predicate names that must never be converted to a plain
# :class:`SubCall` — the legacy dispatcher routes them to dedicated
# ``_compile_*`` helpers and we mirror that via explicit :class:`MetaCall`
# arms below.  Pre-D7c-β1 this list also gated a legacy-fallback deferral
# for meta-name calls with unexpected arity/kwargs (e.g. ``findall/4``);
# that deferral is gone — such calls now convert to :class:`SubCall` and
# resolve against the database like any other user predicate, which is
# what the legacy path did at those arities too.


def terms_to_goalop(body: list[Any], db: Any = None) -> GoalOp:
    """Convert a clause body (list of goals) to a :class:`Sequence`.

    Each element is converted recursively; nested list / ``TupleLiteral``
    conjunctions flatten into the outer :class:`Sequence`.

    ``db`` (when provided) is consulted for two D5e-era decisions:

    - WK-4 keyword normalisation on :class:`SubCall` — calls with
      ``kwargs`` need a predicate signature to reorder them.
    - Tabled-NAF detection — ``Not(Call(tabled_pred))`` must stay on
      the legacy path until :class:`MetaCall` support lands in D5f;
      without ``db`` we cannot tell, so such calls fall back.
    """
    ops: list[GoalOp] = []
    _extend(ops, body, db)
    return Sequence(ops=ops)


# ─────────────────────────────────────────────────────────────────────────────
# Internals
# ─────────────────────────────────────────────────────────────────────────────


_FD_OP: dict[type, FDOp] = {
    nodes.ArithEq: "eq",
    nodes.ArithNeq: "ne",
    nodes.Lt: "lt",
    nodes.LtE: "le",
    nodes.Gt: "gt",
    nodes.GtE: "ge",
}


_REIFIED_KIND: dict[type, ReifiedKind] = {
    nodes.Unify: "unify",
    nodes.DoesNotUnify: "dif",
    nodes.ArithEq: "fd_eq",
    nodes.ArithNeq: "fd_ne",
    nodes.Lt: "fd_lt",
    nodes.LtE: "fd_le",
    nodes.Gt: "fd_gt",
    nodes.GtE: "fd_ge",
}


# ─────────────────────────────────────────────────────────────────────────────
# if_/3: the condition must be REIFIABLE (operator ruling 2026-10-01)
# ─────────────────────────────────────────────────────────────────────────────

def _convert_if(goal: Any, db: Any) -> GoalOp:
    """``if_(Cond, Then, Else)`` with Scryer's library(reif) meaning:
    ``call(Cond, T)``, then ``Then`` when ``T`` is true and ``Else`` when it
    is false -- every way the condition comes out is an answer, so the
    construct is monotone.  The condition must be REIFIABLE: a reified
    comparison, a conjunction/disjunction of reifiable conditions, or a
    closure ``p(Args...)`` for which ``p/N+1`` exists (see
    :func:`.ite_reified.if_expansion` for the shapes).  Anything else -- a
    plain goal with no ``p/N+1``, a negation, a membership test, ``once/1``,
    a literal ``True`` -- is refused at load time with
    :class:`NonReifiableConditionError`.  (The seam used to run such a
    condition as a soft cut -- every solution of the condition, the else
    branch only when there were none -- which is not monotone.)"""
    exp = if_expansion(goal)
    if isinstance(exp, NonReifiable):
        raise NonReifiableConditionError(goal, exp.test, None,
                                         reason=exp.reason)
    if exp is goal:
        return Branch(
            test=_convert(goal.test, db),
            then=_convert(goal.body, db),
            else_=_convert(goal.orelse, db),
            reified_test=_REIFIED_KIND[type(nodes.literal_value(goal.test))],
        )
    if isinstance(exp, nodes.TupleLiteral):
        call = exp.elements[0]
        name = _closure_name(call.func)
        if name is None or not _closure_resolves(name, len(call.args), db):
            shown = nodes.Call(func=call.func, args=list(call.args[:-1]),
                               kwargs=[])
            raise NonReifiableConditionError(
                goal, shown, None,
                closure=None if name is None else (name, len(call.args)))
    return _convert(exp, db)


def _closure_name(func: Any) -> "str | None":
    if isinstance(func, nodes.LoadName):
        return func.name
    if isinstance(func, nodes.LoadAttr):
        return _dotted_name_from_loadattr(func)
    return None


def _closure_resolves(name: str, arity: int, db: Any) -> bool:
    """True when ``name/arity`` -- a closure's call with the truth argument
    appended -- names a procedure this module can call: a builtin, one of
    its own predicates (defined or ``-dynamic``), or an imported one.  A
    dotted ``lib.p`` is taken as written (the qualified call resolves at run
    time, and reports its own existence_error), and so is any closure
    compiled with no module to ask (``db is None``).

    The module answers for every clause a file defines -- a file's
    predicates compile after all of its clauses are loaded -- so the
    refusal does not depend on clause order within a file.  A ``p/N+1``
    that only an ``assertz`` will create must be declared ``-dynamic``."""
    if name == "call" or "." in name or db is None:
        return True
    from clausal.logic.builtins._registry import get_builtin_dispatch  # noqa: PLC0415
    if get_builtin_dispatch(name, arity, db) is not None:
        return True
    if db.is_defined(name, arity) or (name, arity) in getattr(
            db, "_dynamic", ()):
        return True
    md = getattr(db, "module_dict", None)
    cand = md.get(name) if md is not None else None
    if cand is None:
        return False
    from clausal.logic.predicate import resolve_predicate_row  # noqa: PLC0415
    row = resolve_predicate_row(cand, arity=arity, db=db)
    return row is not None and row.key[1] == arity


class NonReifiableConditionError(SyntaxError):
    """``if_/3`` was given a condition that is not reifiable.

    The seam's ``if_`` is library(reif)'s (operator ruling 2026-10-01): it
    calls its condition with one more argument, the truth value, and
    branches on it.  A plain goal has no truth argument, so it is refused at
    load time rather than run as a soft cut.  ``predicate`` is filled in by
    the predicate compiler once the enclosing ``functor/arity`` is known
    (like :class:`BareGoalVariableError`)."""

    def __init__(self, goal: Any, test: Any, predicate: "str | None",
                 closure: "tuple[str, int] | None" = None,
                 reason: "str | None" = None) -> None:
        self.goal = goal
        self.test = test
        self.predicate = predicate
        self.closure = closure
        self.reason = reason
        pos = getattr(goal, "position", None) or getattr(test, "position", None)
        where = f" in predicate {predicate}" if predicate else ""
        if pos:
            where += f" (line {pos[0]})"
        if closure is not None:
            name, arity = closure
            why = (f"`{test}` is a plain goal: if_ calls its condition with "
                   f"one more argument, the truth value, and there is no "
                   f"{name}/{arity}")
            hint = (f"define the reified {name}_t/{arity} (T is True when "
                    f"the condition holds, False when it does not) and write "
                    f"if_({name}_t({', '.join(str(a) for a in test.args)}), "
                    f"...), or use a reified comparison")
        elif reason is not None:
            why = f"`{test}`: {reason}"
            hint = "see docs/reified_ite.md"
        else:
            why = f"`{test}` is not a reifiable condition"
            hint = ("write a reified comparison (X is Y, X is not Y, ==, !=, "
                    "<, <=, >, >=), a conjunction/disjunction of them, or a "
                    "reified closure p_t(X) whose p_t/2 binds T to True or "
                    "False")
        super().__init__(
            f"if_/3 requires a reifiable condition{where}: {why}. The "
            f"condition is not run as a soft cut (Scryer's library(reif) "
            f"if_/3; operator ruling 2026-10-01) -- {hint}.")


def _extend(ops: list[GoalOp], body: Any, db: Any) -> None:
    """Flatten list / ``TupleLiteral`` conjunctions; convert each goal."""
    # ``True`` is conjunction identity — emit no ops.  ``False`` lowers
    # to :class:`Fail`, whose lowering returns ``[]`` and in a
    # right-to-left :class:`Sequence` fold truncates everything to its
    # left.
    body = nodes.literal_value(body)
    if body is True:
        return
    if body is False:
        ops.append(Fail())
        return
    if isinstance(body, list):
        for goal in body:
            _extend(ops, goal, db)
        return
    if isinstance(body, nodes.TupleLiteral):
        for goal in body.elements:
            _extend(ops, goal, db)
        return
    if isinstance(body, nodes.And):
        # Flatten arbitrarily-nested ``And(And(a, b), c)`` into
        # ``[a, b, c]``; the right-to-left :class:`Sequence` fold
        # produces the same AST as the nested-dispatch form.  The
        # :class:`And`'s own ``position`` is the outermost conjunction
        # span — useful as a fallback for child ops whose own position
        # is missing, but we don't stamp it onto a wrapper here because
        # the flattened ops carry their own.
        _extend(ops, body.left, db)
        _extend(ops, body.right, db)
        return
    if isinstance(body, nodes.CompareChain):
        # A10-F009: a chained comparison ``0 < X < 10`` is emitted as
        # CompareChain([Lt(0, X), Lt(X, 10)]) but had no lowerer here. Expand
        # it into its individual comparison goals — the shared operand (X) is
        # the same Var by identity, so it is still evaluated once (the node's
        # documented single-evaluation semantics).
        for comparison in body.comparisons:
            _extend(ops, comparison, db)
        return
    ops.append(_convert(body, db))


def _refuse_unless_cut_allowed(db: Any, construct: str) -> None:
    """D59: the ONE choke point for cut and if-then-else.  A ``Cut`` or
    ``IfThenElse`` node compiles only against a db that may cut
    (``call_body.cut_allowed``: a ``.pl`` module's).  Every route that
    could carry one into a ``.clausal``, ``.seam`` or Python-made module --
    a node goal handed to ``solve``, one nested in a meta-call's argument
    (findall, catch, call_cleanup ...), a clause compiled through the
    Python API -- reaches this conversion, so the refusal holds without
    each entry point having to walk the goal.  Fails closed: no db, no cut.
    The error is the run-time one call/1 gives the same construct."""
    from clausal.logic.builtins.call_body import (  # noqa: PLC0415
        cut_allowed, cut_refusal_error, if_then_refusal_error,
    )
    if cut_allowed(db):
        return
    from clausal.logic.exceptions import LogicException  # noqa: PLC0415
    if construct == "!":
        raise LogicException(cut_refusal_error("a Cut node"))
    raise LogicException(if_then_refusal_error("->", "an IfThenElse node"))


def _refuse_non_monotone(db: Any, name: str, arity: int) -> None:
    """The one choke point for the non-monotone controls (``\\+``/1, once/1,
    forall/2, call_nth/2, setup_call_cleanup/3, call_cleanup/2) on a ``.clausal``
    db (``call_body.non_monotone_allowed``; operator ruling 2026-11-28):
    load-time bodies and run-time meta-calls alike compile through here."""
    from clausal.logic.builtins.call_body import (  # noqa: PLC0415
        non_monotone_allowed, non_monotone_refusal_error)
    if non_monotone_allowed(db):
        return
    from clausal.logic.exceptions import LogicException  # noqa: PLC0415
    raise LogicException(non_monotone_refusal_error(name, arity, f"{name}/{arity}"))


def whole_goal_cut_as_true(goal: Any, db: Any) -> "GoalOp | None":
    """ISO 7.8.3: a cut that is the WHOLE goal of a barrier (once/1,
    findall/3, ``\\+``, ... -- every construct defined on call/1) is local
    to it and cuts nothing: it is ``true``.  On a db that may not cut, a
    ``Cut`` node in that position is therefore ``true`` -- the answer the
    atom ``'!'`` and call/1 already give there -- rather than the refusal
    a cut in a conjunction gets.  None for anything else (and for a ``.pl``
    db, whose lowering already gives ``true`` there)."""
    if isinstance(goal, nodes.Cut):
        from clausal.logic.builtins.call_body import (  # noqa: PLC0415
            cut_allowed)
        if not cut_allowed(db):
            return Sequence(ops=[])
    return None


def _own_definition_shadows(db: Any, name: str, arity: int) -> bool:
    """A special form's (or goal control's) name the module itself defines
    (``call_body.own_definition_shadows``); asked only for those names."""
    from clausal.logic.special_forms import (  # noqa: PLC0415
        GOAL_CONTROLS, SPECIAL_FORMS,
    )
    key = (name, arity)
    if key not in SPECIAL_FORMS and key not in GOAL_CONTROLS:
        return False
    from clausal.logic.builtins.call_body import (  # noqa: PLC0415
        _ISO_TEXT_SURFACES, own_definition_shadows,
    )
    source = getattr(db, "source_defined", None)
    if source is not None and (key in source or db.is_dynamic(name, arity)):
        # The file's text defines it (a clause or grammar-rule head before
        # term expansion, or dynamic/1): both front ends lowered the goal's
        # arguments as data, for this definition.
        return own_definition_shadows(db, name, arity) or (
            getattr(db, "surface", None) in _ISO_TEXT_SURFACES)
    if not own_definition_shadows(db, name, arity):
        return False
    if source is not None:
        # Defined, but not by the file's text (a term_expansion rule made
        # the clause): the front ends lowered this goal's arguments as the
        # special form's goals, and the definition would receive
        # ``call(Y)`` for ``Y``.  Refused, loudly.
        raise UnseenSpecialFormDefinitionError(name, arity)
    return True


class UnseenSpecialFormDefinitionError(Exception):
    """A goal of a special form the module defines only in a way the native
    front end cannot see (a ``term_expansion`` rule's clause): its
    arguments were lowered as the special form's goals, so neither the
    special form nor the definition can run it faithfully."""

    def __init__(self, name: str, arity: int):
        super().__init__(
            f"{name}/{arity} is defined in this module only by clauses the "
            f"file's text does not show (made by term_expansion), so its "
            f"goals were lowered as the special form {name}/{arity}; "
            f"define {name}/{arity} with clauses in the file, or call it "
            f"through call/N")
        self.name, self.arity = name, arity


def _sub_call(goal, func, call_args, call_kwargs, db) -> GoalOp:
    """``Call(LoadName | LoadAttr)`` -> ``SubCall``: the call of a predicate
    by its name (see the arm in :func:`_convert`)."""
    if isinstance(func, nodes.LoadName):
        fname = func.name
    else:
        fname = _dotted_name_from_loadattr(func)
        if fname is None:
            _not_yet(goal)
    n_pos = len(call_args)
    arity = n_pos + len(call_kwargs or [])
    ordered_args: list = list(call_args)
    if call_kwargs:
        if db is None:
            _not_yet(goal)
        sig = db.signature_for(fname, arity)
        if sig is None:
            _not_yet(goal)
        kw_dict = {
            kw.name: kw.value for kw in call_kwargs
            if isinstance(kw, nodes.Keyword)
        }
        for param_name in sig[n_pos:]:
            if param_name not in kw_dict:
                _not_yet(goal)
            ordered_args.append(kw_dict[param_name])
    if db is not None:
        # -meta_predicate (operator ruling 2026-09-25, Scryer): an
        # argument in a ``:``/integer position is qualified with THIS
        # module at the call -- decided here, where the callee the
        # name means in this module is known; done at run time by
        # ``$meta_qualify`` (the value may be a variable bound to an
        # already-qualified goal, which is left alone).
        from clausal.logic.meta_predicate import (  # noqa: PLC0415
            MetaArg, builtin_goal_positions, dotted_module_prefix,
            is_qualifying_spec, meta_specs_for_call,
        )
        meta_specs = meta_specs_for_call(db, fname, arity)
        # A BUILTIN meta-caller (call/N, aggregate_all/3, maplist &
        # co.): only a dotted ``lib.p(...)`` argument is qualified
        # (with lib); anything else is left exactly as written.
        builtin_callee = False
        if not meta_specs:
            meta_specs = builtin_goal_positions(db, fname, arity)
            builtin_callee = meta_specs is not None
        if meta_specs:
            # A DOTTED ``lib.p(...)`` / ``lib.p`` written in a
            # qualifying position is the qualified goal ``lib:p(...)``
            # (operator ruling 2026-09-25), as the same dotted call in
            # goal position resolves in lib -- not a term (ruling (a)
            # makes that the plain ``p`` cell) that ``$meta_qualify``
            # would then qualify with THIS module.  Only a LoadAttr
            # the author wrote: an ``-import_from`` rewrite of a bare
            # name is a dotted LoadName and keeps caller qualification.
            _ns = getattr(db, "module_dict", None)

            def _dotted_goal_module(a):
                node = a.func if isinstance(a, nodes.Call) else a
                if not isinstance(node, nodes.LoadAttr):
                    return None
                dotted = _dotted_name_from_loadattr(node)
                return (None if dotted is None
                        else dotted_module_prefix(dotted, _ns))

            # A lambda LITERAL in a GOAL (integer) position is a
            # closure compiled in THIS module -- its body's names
            # resolve here, as Scryer qualifies a yall lambda with
            # its defining module -- so there is nothing to add.  A
            # ``:`` position is module-sensitive DATA and is always
            # qualified (the hoisting walk still compiles the lambda
            # inside the marker).
            ordered_args = [
                a if (type(spec) is int and isinstance(a, nodes.Lambda))
                else a if not is_qualifying_spec(spec)
                else MetaArg(a, spec, _mod)
                if (_mod := _dotted_goal_module(a)) is not None
                else a if builtin_callee
                else MetaArg(a, spec)
                for spec, a in zip(meta_specs, ordered_args)]
    return SubCall(fname=fname, arity=arity, args=ordered_args)


def _convert(goal: Any, db: Any) -> GoalOp:
    """Convert one goal term to a :class:`GoalOp`, stamping its source
    position from the originating term.

    Slice G threads :attr:`pythonic_ast.nodes.Node.position` (and the
    matching attribute carried by
    ``DictTerm`` / etc.) onto the produced op.  When the goal is a
    Python literal that carries no position (e.g. bare ``True`` /
    ``False``), the op's ``position`` stays ``None`` — call sites that
    care must scope the surrounding term's position.
    """
    op = _convert_inner(goal, db)
    # Terms (DictTerm/SetTerm/PyThunk) carry ``_position``
    # (underscore-prefixed — reserved, unreachable as a Clausal field name).
    # pythonic_ast Nodes still use ``position``; check both so this helper
    # works for either flavour of source node.
    pos = getattr(goal, "_position", None)
    if pos is None:
        pos = getattr(goal, "position", None)
    if pos is not None and op.position is None:
        op.position = pos
    return op


def _convert_inner(goal: Any, db: Any) -> GoalOp:
    # ``PyThunk`` as a body goal — wrap in :class:`PyThunkOp`; the
    # lowering reuses ``term_to_ast_expr`` to emit a single
    # ``ast.Expr(call)``.
    if isinstance(goal, PyThunk):
        return PyThunkOp(thunk=goal)
    # A bare logic variable in goal position.  All Clausal logic
    # variables are ``AttVar`` instances (``Var = AttVar``), so a clause
    # body whose goal is just a variable — typically a generated rulebase
    # ending in an output variable, e.g. ``... , RESULT`` — reaches here
    # as an ``AttVar``.  Only goals (never operands) flow through
    # ``_convert``, so any variable here is genuinely in goal position.
    # Reject it with a clear, actionable error rather than the generic
    # ``_not_yet`` internal-shape crash; ``compile_predicate_trampoline``
    # enriches it with the offending predicate's name.
    if is_var(goal):
        raise BareGoalVariableError(goal)
    goal = nodes.literal_value(goal)
    # ``False`` reaching ``_convert`` (e.g. as an :class:`Or` arm or an
    # :class:`IfExpr` branch) — same :class:`Fail` op the conjunction
    # path emits.  ``True`` in the same position becomes an empty
    # :class:`Sequence` (the unit) so the surrounding op sees an
    # always-succeed leaf.
    if goal is False:
        return Fail()
    if goal is True:
        return Sequence(ops=[])
    # ``Undefined`` (the Kleene K3 third truth value) is *data*, never a goal
    # outcome.  ``True`` compiles to the unit and ``False`` to ``Fail`` above,
    # but there is no third success/failure mode: a bare ``Undefined`` in goal
    # position is an author error (e.g. writing ``Undefined`` where a call was
    # meant).  Reject it at compile time with a clear, actionable message —
    # mirroring ``BareGoalVariableError`` — rather than silently treating it
    # as truthy/falsy or crashing in ``_not_yet``.
    if goal is Undefined:
        raise BareGoalUndefinedError()
    # ``Undefined`` in goal position also arrives here as an unresolved
    # ``LoadName`` node (it is an injected runtime binding, not a parser
    # literal like ``True``/``False`` which become ``BoolLiteral``s and
    # deref to Python bools above).  Reject that shape too, with the same
    # clear error, before it falls through to the generic ``_not_yet``.
    if isinstance(goal, nodes.LoadName) and goal.name == "Undefined":
        raise BareGoalUndefinedError()
    # ``TupleLiteral`` reaching ``_convert`` (nested inside an
    # :class:`Or` arm, :class:`Not` operand, or :class:`IfExpr` branch
    # rather than at the conjunction top where ``_extend`` flattens
    # it) — flatten its elements into an inner :class:`Sequence`.
    if isinstance(goal, nodes.TupleLiteral) and goal.elements:
        inner_ops: list[GoalOp] = []
        _extend(inner_ops, list(goal.elements), db)
        return Sequence(ops=inner_ops)
    # ``And`` reaching ``_convert`` (nested inside an :class:`Or` arm,
    # :class:`Not` operand, or :class:`IfExpr` branch — at the
    # conjunction top :func:`_extend` flattens ``And`` directly).  Wrap
    # the flattened conjunction in an inner :class:`Sequence`.
    if isinstance(goal, nodes.And):
        inner_ops: list[GoalOp] = []
        _extend(inner_ops, goal.left, db)
        _extend(inner_ops, goal.right, db)
        return Sequence(ops=inner_ops)
    if (type(goal) is str and goal == "fail") or (
            isinstance(goal, nodes.LoadName) and goal.name == "fail"):
        # ``fail`` as a GOAL is failure (ISO 7.8.2), the same as ``False``
        # and as ``call(fail)`` -- operator ruling 2026-09-25.  ``fail`` is
        # not a truth-value alias (``true``/``false`` are), so it reaches
        # here as the ATOM (declared) or an unresolved ``LoadName`` (needs
        # no declaration: ``compiler_v2.BUILTIN_GOAL_ATOMS``); it used to be
        # a call of an undefined ``fail/0``: existence_error.
        return Fail()
    if type(goal) is str:
        # STAGE 2 of the atoms-as-str flip: an atom in GOAL position is the
        # call of the 0-arity predicate of its name -- the rule solve/1 and
        # call/N already apply, here for a bare ``p`` conjunct in a body
        # (``p()`` and ``call(p)`` were the only accepted spellings before).
        goal = nodes.Call(func=nodes.LoadName(name=goal), args=[], kwargs=[])
    elif isinstance(goal, (nodes.LoadName, nodes.LoadAttr)):
        # A bare NAME in goal position that is not an atom of this module: a
        # builtin's name (``p <- nl``), an ``-import_from``'d predicate (the
        # rewriter spells it ``lib.ask``), or a dotted ``lib.ask``.  It is the
        # call of that 0-arity predicate, as the atom above is, and as in ISO
        # and Scryer.  It used to reach ``_not_yet`` below and fail the load
        # with "goal shape not yet supported (LoadName)".
        goal = nodes.Call(func=goal, args=[], kwargs=[])
    if (isinstance(goal, nodes.Call) and isinstance(goal.func, nodes.LoadName)
            and not goal.kwargs
            and _own_definition_shadows(db, goal.func.name, len(goal.args))):
        # The module DEFINES this special form's name (``forall(X, _) :-
        # ...`` in a ``.pl`` or ``.clausal`` file; no ISO built-in, so the
        # file may): the goal calls that definition, with its arguments as
        # written, as in Scryer -- not the special form below.
        return _sub_call(goal, goal.func, goal.args, goal.kwargs, db)
    match goal:
        # ``Or`` stays binary — nested ``Or(Or(a, b), c)`` must round-trip
        # to nested ``Alternate`` so the lowering emits the same nested
        # mark/undo pattern as the legacy dispatcher.  Flattening would
        # change the number of trail marks and break byte-for-byte
        # AST equivalence.
        case nodes.Or(left=l, right=r):
            return Alternate(ops=[_convert(l, db), _convert(r, db)])

        # ``Not(op)`` → ``Negate(op)``.  Tabled NAF (``Not`` of a call
        # to a tabled predicate) routes through
        # ``_compile_tabled_naf_simple`` in the legacy path rather than
        # the inline NAF that ``lower(Negate)`` emits.  Slice D5h maps
        # those to :class:`MetaCall` with ``kind="naf_tabled"`` (Option
        # A from ``todo/slice_d_goalop_ir.md``) — semantically distinct
        # from standard NAF (WFS delay semantics), so a dedicated kind
        # rather than a hint on ``Negate``.  Non-tabled ``Not(Call)``
        # is fine — ``SubCall`` lowering + ``Negate`` lowering compose
        # to the same inline-NAF AST the legacy dispatcher emits.
        case nodes.Not(operand=op):
            _refuse_non_monotone(db, "\\+", 1)
            if isinstance(op, nodes.Call) and _is_tabled_naf(op, db):
                return MetaCall(kind="naf_tabled", args={"call": op})
            whole = whole_goal_cut_as_true(op, db)
            return Negate(op=whole if whole is not None else _convert(op, db))

        # ``IfExpr(test, body, orelse)`` -- seam ``if_/3`` -- requires a
        # REIFIABLE condition (operator ruling 2026-10-01), as Scryer's
        # library(reif) does: see :func:`_convert_if`.
        case nodes.IfThenElse(test=t, body=b, orelse=e):
            _refuse_unless_cut_allowed(db, "->")
            return IfThenElse(
                test=_convert(t, db), then=_convert(b, db),
                else_=Fail() if e is None else _convert(e, db),
                position=getattr(goal, "position", None))
        case nodes.Cut():
            _refuse_unless_cut_allowed(db, "!")
            return Cut(position=getattr(goal, "position", None))

        case nodes.IfExpr():
            return _convert_if(goal, db)

        # ── Meta-predicate calls ─────────────────────────────────────
        # Inner goals are passed through as raw terms (not recursively
        # ``_convert``ed).  The ``_compile_*`` helpers in
        # :mod:`.control_constructs` consume them via the
        # ``_lower_inner`` / ``_lower_inner_trampoline`` wrappers, which
        # perform the conversion and the strategy-specific lowering in
        # one step — keeping raw terms here avoids a redundant
        # convert-at-analysis / rebuild-at-lowering round trip.  A
        # future cleanup may tighten ``MetaCall.args`` to carry
        # :class:`GoalOp` children directly (see
        # ``todo/slice_d_goalop_ir.md``).
        case nodes.Call(func=nodes.LoadName(name="throw"),
                        args=[term_arg], kwargs=[]):
            return MetaCall(kind="throw", args={"term": term_arg})
        case nodes.Call(func=nodes.LoadName(name="halt"),
                        args=[], kwargs=[]):
            return MetaCall(kind="halt", args={"code": None})
        case nodes.Call(func=nodes.LoadName(name="halt"),
                        args=[code_arg], kwargs=[]):
            return MetaCall(kind="halt", args={"code": code_arg})
        case nodes.Call(func=nodes.LoadName(name="once"),
                        args=[inner], kwargs=[]):
            _refuse_non_monotone(db, "once", 1)
            return MetaCall(kind="once", args={"inner": inner})
        case nodes.Call(func=nodes.LoadName(name="call_nth"),
                        args=[inner, n_arg], kwargs=[]):
            _refuse_non_monotone(db, "call_nth", 2)
            return MetaCall(kind="call_nth",
                            args={"inner": inner, "n": n_arg})
        case nodes.Call(func=nodes.LoadName(name="count_all"),
                        args=[inner, count_arg], kwargs=[]):
            return MetaCall(kind="count_all",
                            args={"inner": inner, "count": count_arg})
        case nodes.Call(func=nodes.LoadName(name="setup_call_cleanup"),
                        args=[setup, call_g, cleanup], kwargs=[]):
            _refuse_non_monotone(db, "setup_call_cleanup", 3)
            return MetaCall(kind="setup_call_cleanup", args={
                "setup": setup, "call": call_g, "cleanup": cleanup,
            })
        case nodes.Call(func=nodes.LoadName(name="call_cleanup"),
                        args=[call_g, cleanup], kwargs=[]):
            _refuse_non_monotone(db, "call_cleanup", 2)
            return MetaCall(kind="call_cleanup",
                            args={"call": call_g, "cleanup": cleanup})
        case nodes.Call(func=nodes.LoadName(name="freeze"),
                        args=[x_arg, inner], kwargs=[]):
            return MetaCall(kind="freeze",
                            args={"var": x_arg, "inner": inner})
        case nodes.Call(func=nodes.LoadName(name="when"),
                        args=[cond, inner], kwargs=[]):
            return MetaCall(kind="when",
                            args={"cond": cond, "inner": inner})
        case nodes.Call(func=nodes.LoadName(name="findall"),
                        args=[template, inner, bag], kwargs=[]):
            return MetaCall(kind="findall", args={
                "template": template, "inner": inner, "bag": bag,
            })
        case nodes.Call(func=nodes.LoadName(name="findall"),
                        args=[template, inner, bag, tail], kwargs=[]):
            # findall/4 (Scryer's builtins, the difference-list form):
            # findall/3 whose collected list ends in *tail*, not ``[]``.
            return MetaCall(kind="findall", args={
                "template": template, "inner": inner, "bag": bag,
                "tail": tail,
            })
        case nodes.Call(func=nodes.LoadName(name="bagof"),
                        args=[template, inner, bag], kwargs=[]):
            return MetaCall(kind="bagof", args={
                "template": template, "inner": inner, "bag": bag,
            })
        case nodes.Call(func=nodes.LoadName(name="setof"),
                        args=[template, inner, bag], kwargs=[]):
            return MetaCall(kind="setof", args={
                "template": template, "inner": inner, "bag": bag,
            })
        case nodes.Call(func=nodes.LoadName(name="catch"),
                        args=[goal_arg, catcher, recovery], kwargs=[]):
            return MetaCall(kind="catch", args={
                "inner": goal_arg, "catcher": catcher, "recovery": recovery,
            })
        case nodes.Call(func=nodes.LoadName(name="catch_error"),
                        args=[goal_arg, error_var], kwargs=[]):
            return MetaCall(kind="catch_error", args={
                "inner": goal_arg, "error": error_var,
            })
        case nodes.Call(func=nodes.LoadName(name="catch_recover"),
                        args=[goal_arg, error_var, recovery], kwargs=[]):
            return MetaCall(kind="catch_recover", args={
                "inner": goal_arg, "error": error_var, "recovery": recovery,
            })
        case nodes.Call(func=nodes.LoadName(name="forall"),
                        args=[cond, action], kwargs=[]):
            _refuse_non_monotone(db, "forall", 2)
            return MetaCall(kind="forall",
                            args={"cond": cond, "action": action})
        case nodes.Call(func=nodes.LoadName(name="eval_"),
                        args=[expr_arg, target_arg], kwargs=[]):
            # eval_(EXPR, RESULT) — eager arithmetic evaluate-and-bind
            # (Prolog is/2).  Successor of the deprecated ':=' operator;
            # same backend (ArithEval).  Evaluates like ISO is/2: a variable
            # operand at runtime, a non-evaluable term raises (ruling R9 A2).
            return ArithEval(target=target_arg, expr=expr_arg)

        # ``':'(M, G)`` as a GOAL: ISO ``M:G``, run G in module M (operator
        # ruling 2026-09-30).  It is ``call(':'(M, G))`` -- the argument
        # lowers to the qualified goal cell (``terms_to_ast.
        # _qualified_goal_term_ast``), which call/1 resolves by module, so
        # the goal, ``call(T)`` over the same term, and findall/once/not
        # over it all take one route.  No clause may define ``:/2`` itself.
        case nodes.Call(func=nodes.LoadName(name=":"),
                        args=[_m, _g], kwargs=[]):
            return SubCall(fname="call", arity=1, args=[goal])

        # ``Call(LoadName | LoadAttr)`` → ``SubCall``.  Meta-predicate
        # names not captured by the explicit arms above (wrong arity,
        # unexpected kwargs) fall through here and resolve as ordinary
        # user predicate calls — the legacy dispatcher did the same at
        # those arities.  Keyword arguments on user predicates are
        # normalised here (WK-4) using the predicate signature on
        # ``db``; when no signature is registered we defer to legacy
        # rather than guessing argument order.  Lambda hoisting stays
        # in the lowering, so :class:`SubCall.args` carries the terms
        # unchanged.
        case nodes.Call(func=func, args=call_args, kwargs=call_kwargs) \
                if isinstance(func, (nodes.LoadName, nodes.LoadAttr)):
            return _sub_call(goal, func, call_args, call_kwargs, db)

        case nodes.Unify(left=l, right=r):
            # Star-list unification (e.g. ``X is [*T, Last]``) routes
            # through ``_compile_star_is`` in the legacy path.  Mirror
            # the legacy preference for putting the star side first:
            # when both sides carry stars the left side wins (legacy
            # shallow / trampoline dispatchers both test ``l`` first).
            if _is_star_list(l):
                return ListPatternUnify(star_side=l, other_side=r)
            if _is_star_list(r):
                return ListPatternUnify(star_side=r, other_side=l)
            return Unify(l=l, r=r)
        case nodes.DoesNotUnify(left=l, right=r):
            return Dif(l=l, r=r)
        case nodes.Evaluate(left=l, right=r):
            return ArithEval(target=l, expr=r)
        case nodes.StructuralEq(left=l, right=r):
            return StructuralEq(l=l, r=r, negate=False)
        case nodes.StructuralNeq(left=l, right=r):
            return StructuralEq(l=l, r=r, negate=True)
        case nodes.in_(left=l, right=r):
            return MemberIn(elem=l, collection=r, negate=False)
        case nodes.NotIn(left=l, right=r):
            return MemberIn(elem=l, collection=r, negate=True)
        case nodes.ArithEq() | nodes.ArithNeq() | nodes.Lt() | nodes.LtE() \
                | nodes.Gt() | nodes.GtE():
            return FDCompare(op=_FD_OP[type(goal)], l=goal.left, r=goal.right)
        case nodes.SetLiteral():
            # A set literal in GOAL position is a CLP(Q) constraint set, the
            # seam twin of clpq's ``{C}`` (operator ruling 2026-09-30): it is
            # the goal ``clpq.rational((elements...))`` and converts through
            # that very arm, so the two spellings produce one GoalOp.  A set
            # in DATA position (a head, an argument) is untouched: only
            # goals reach ``_convert``.
            return _convert_inner(_set_goal_as_clpq_rational(goal), db)
    if isinstance(goal, DictTerm):
        # ``{}`` parses as the empty DICT (Python's reading), and a dict is
        # data: it reached ``_not_yet`` and surfaced the internal
        # NotImplementedError.  (A NON-empty ``{...}`` of comparisons is a
        # set literal -- the CLP(Q) constraint set above.)
        raise DictGoalError(goal)
    _not_yet(goal)


#: The node shapes a goal-position set may hold: the comparisons
#: ``clpq_constraint_block`` posts (a ``CompareChain`` is a chain of them).
_CLPQ_SET_ELEMENTS = (nodes.ArithEq, nodes.ArithNeq, nodes.Lt, nodes.LtE,
                      nodes.Gt, nodes.GtE)


def _is_clpq_constraint(element: Any) -> bool:
    if isinstance(element, _CLPQ_SET_ELEMENTS):
        return True
    return (isinstance(element, nodes.CompareChain)
            and all(isinstance(c, _CLPQ_SET_ELEMENTS)
                    for c in element.comparisons))


def _set_goal_as_clpq_rational(goal: nodes.SetLiteral) -> nodes.Call:
    """``{C1, C2, ...}`` in goal position -> the ``clpq.rational((C1, C2,
    ...))`` call node (one element: ``clpq.rational(C1)``), the exact AST the
    seam's long spelling and the ``.pl`` front end's ``{C}`` lowering
    produce.  Every element must be a constraint; anything else is a
    load-time :class:`SetGoalElementError` naming it."""
    elements = list(goal.elements)
    if not elements:
        raise SetGoalElementError(goal, None)
    for element in elements:
        if not _is_clpq_constraint(element):
            raise SetGoalElementError(goal, element)
    pos = goal.position
    arg = elements[0] if len(elements) == 1 else nodes.TupleLiteral(
        elements=elements, position=pos)
    func = nodes.LoadAttr(
        object=nodes.LoadName(name="clpq", position=pos), attr="rational",
        position=pos)
    return nodes.Call(func=func, args=[arg], kwargs=[], position=pos)


class SetGoalElementError(Exception):
    """A set literal in goal position held something that is not a
    constraint.

    In goal position ``{...}`` is a CLP(Q) constraint set (the seam's twin
    of clpq's ``{C}``), so each element must be a comparison ``==``, ``!=``,
    ``<``, ``<=``, ``>``, ``>=`` or a chain of them.  ``predicate`` is
    filled in by the predicate compiler once the enclosing ``functor/arity``
    is known (like :class:`BareGoalVariableError`).
    """

    def __init__(self, goal: Any, element: Any,
                 predicate: str | None = None) -> None:
        self.goal = goal
        self.element = element
        self.predicate = predicate
        location = f" in predicate {predicate}" if predicate else ""
        culprit = (f"`{element}` in `{goal}`{location} is not one"
                   if element is not None
                   else f"`{goal}`{location} holds no constraint")
        super().__init__(
            f"a set literal in goal position is a CLP(Q) constraint set "
            f"(the twin of clpq's {{C}}): each element must be a comparison "
            f"(==, !=, <, <=, >, >= or a chain of them), but {culprit}. "
            f"A set of VALUES belongs in an argument, not in goal position."
        )


class DictGoalError(Exception):
    """A dict term was used in goal position -- most often ``{}``, which
    Python (and so the seam) reads as the empty DICT, not an empty
    constraint set.  ``predicate`` is filled in by the predicate compiler
    once the enclosing ``functor/arity`` is known (like
    :class:`BareGoalVariableError`)."""

    def __init__(self, goal: Any, predicate: str | None = None) -> None:
        self.goal = goal
        self.predicate = predicate
        location = f" in predicate {predicate}" if predicate else ""
        pos = getattr(goal, "_position", None)
        line = pos[0] if isinstance(pos, tuple) and pos else None
        where = f" (line {line})" if line is not None else ""
        if len(goal) == 0:
            what = "`{}` is an empty dict, not a goal"
        else:
            what = "`{...}` (a dict with keys) is a dict, not a goal"
        super().__init__(
            f"{what}{location}{where}: a dict is data. It belongs in an "
            f"argument; `true` is the goal that always succeeds, and a "
            f"CLP(Q) constraint set needs at least one comparison "
            f"(e.g. {{X >= 0}})."
        )


class BareGoalVariableError(Exception):
    """A bare logic variable was used in goal position.

    A variable on its own is not a callable goal.  This usually means a
    clause accidentally ended with an output variable (common in
    machine-generated rulebases, e.g. ``decide(...) <- (..., RESULT)``);
    an intended meta-call must be written explicitly as ``call/1``
    (``call(RESULT)``).

    ``var`` carries the offending variable.  ``predicate`` is filled in
    by :func:`compile_predicate_trampoline` once the enclosing
    predicate's ``functor/arity`` is known, so the surfaced message can
    locate the clause; it is ``None`` when raised in isolation (e.g.
    a direct :func:`terms_to_goalop` unit call).
    """

    def __init__(self, var: Any, predicate: str | None = None) -> None:
        self.var = var
        self.predicate = predicate
        location = f" in predicate {predicate}" if predicate else ""
        super().__init__(
            f"{var!r} is not a callable goal: a bare variable appears in "
            f"goal position{location}. If a meta-call was intended, wrap "
            f"it as call/1 (e.g. call(R))."
        )


class BareGoalUndefinedError(Exception):
    """The Kleene ``Undefined`` truth value was used in goal position.

    ``Undefined`` is *data* (the third strong-Kleene truth value), not a goal:
    ``True`` compiles to the unit and ``False`` to ``Fail``, but there is no
    third goal outcome.  A bare ``Undefined`` in a clause body is therefore an
    author error — typically ``Undefined`` written where a call/relation was
    intended.

    Note the deliberate divergence from XSB/SWI, whose ``undefined/0`` *is* a
    callable goal denoting a third outcome.  Clausal shares the spelling (the
    lowercase ``undefined`` alias resolves to this very singleton) but not the
    goal semantics: the engine has two goal outcomes, and an unfounded answer is
    reported through :meth:`TableEntry.truth_value` rather than by a goal that
    neither succeeds nor fails.  The message says so, because an author arriving
    from XSB will have written the goal on purpose.

    ``predicate`` is filled in by :func:`compile_predicate_trampoline` once the
    enclosing ``functor/arity`` is known (like :class:`BareGoalVariableError`),
    so the surfaced message can locate the clause; it is ``None`` when raised in
    isolation (e.g. a direct :func:`terms_to_goalop` unit call).
    """

    def __init__(self, predicate: str | None = None) -> None:
        self.predicate = predicate
        location = f" in predicate {predicate}" if predicate else ""
        super().__init__(
            f"Undefined is not a callable goal: the Kleene truth value Undefined "
            f"appears in goal position{location}. Undefined is data (a truth "
            f"value), not a goal — it has no success/failure outcome. If a "
            f"comparison was intended, write it explicitly (e.g. `T is Undefined`). "
            f"(Unlike XSB/SWI, Clausal has no `undefined/0` goal: a goal either "
            f"succeeds or fails, and an unfounded tabled answer carries its "
            f"Undefined truth value on the answer, not on the call.)"
        )


# ─────────────────────────────────────────────────────────────────────────────
# D13 twin: the seam's transition-construct counter
# ─────────────────────────────────────────────────────────────────────────────

#: D13's keys, shared with the native ``.pl`` front end (the seam's ``not``
#: is ``\+/1``; ``if_/3`` is not one).
from clausal._transition_constructs import TRANSITION_KEYS  # noqa: E402

_TRANSITION_SUBCALLS = {("memberchk", 2): "memberchk/2",
                        ("make_quantity", 3): "make_quantity/3"}


def _each_conjunct(body: Any):
    """The top-level conjuncts of a clause body (``_extend``'s flattening,
    without converting), so one goal the converter cannot take costs that
    goal's count, not the clause's."""
    body = nodes.literal_value(body)
    if isinstance(body, list):
        for g in body:
            yield from _each_conjunct(g)
    elif isinstance(body, nodes.TupleLiteral):
        for g in body.elements:
            yield from _each_conjunct(g)
    elif isinstance(body, nodes.And):
        yield from _each_conjunct(body.left)
        yield from _each_conjunct(body.right)
    elif body is not True and body is not None:
        yield body


def _is_empty_list(t: Any) -> bool:
    if isinstance(t, nodes.ListLiteral):
        return not t.elements
    t = nodes.literal_value(t)
    return (type(t) is list and not t) or (type(t) is str and t == "[]")


def count_transition_constructs(bodies, db: Any = None,
                                counts: "dict | None" = None,
                                skipped: "list | None" = None) -> dict:
    """D13 on the seam: the goal-position sites of each transition
    construct in *bodies* (clause bodies, as the compiler gets them), read
    off the GoalOps :func:`terms_to_goalop` makes of them -- ``Negate`` (and
    tabled NAF) is ``\\+/1``, ``MetaCall`` once / forall / findall-into-
    ``[]``, a ``SubCall`` of memberchk/2 or make_quantity/3 (a dotted
    ``lists.memberchk`` too), descending into every meta-call goal argument
    (:data:`~clausal.logic.compiler.ir.META_GOAL_POSITIONS`) and into a
    qualified ``m:G``.  A closure passed as DATA (``maplist(memberchk(X),
    Ls)``) is not counted -- the ``.pl`` counter's rule.

    Pure: it converts, it does not compile, so it counts each SOURCE site
    once however often the strategies re-convert a body, and never sees the
    ``not`` that forall/2's lowering synthesises.  A goal the converter
    refuses is skipped (appended to *skipped* when given).  -> *counts*,
    every key present."""
    from clausal.logic.compiler.ir import META_GOAL_POSITIONS  # noqa: PLC0415
    if counts is None:
        counts = dict.fromkeys(TRANSITION_KEYS, 0)

    def walk(goal: Any) -> None:
        # The control constructs are walked STRUCTURALLY, each child on its
        # own: a goal the converter refuses (a keyword call with no *db*)
        # costs that goal's count, not its enclosing ``not``/``or``/if's.
        goal = nodes.literal_value(goal)
        if isinstance(goal, nodes.Not):
            counts["\\+/1"] += 1      # Negate, or tabled NAF
            op = goal.operand
            if not (isinstance(op, nodes.Call) and _is_tabled_naf(op, db)):
                walk(op)
            return
        if isinstance(goal, (list, nodes.TupleLiteral, nodes.And)):
            for g in _each_conjunct(goal):
                walk(g)
            return
        if isinstance(goal, nodes.Or):
            walk(goal.left)
            walk(goal.right)
            return
        if isinstance(goal, nodes.IfExpr):
            walk(goal.test)
            walk(goal.body)
            walk(goal.orelse)
            return
        if isinstance(goal, nodes.BitXor):
            # ISO ``V^G`` (bagof/setof's iterated goal): G is the goal.
            walk(goal.right)
            return
        if isinstance(goal, nodes.CompareChain):
            return      # comparisons only
        if (isinstance(goal, nodes.Call)
                and isinstance(goal.func, nodes.StringLiteral)):
            # The SOURCE spelling of a quoted name, ``'once'(G)`` (the census
            # reads unexecuted source; a loaded body has the name).
            goal = nodes.Call(func=nodes.LoadName(name=goal.func.value),
                              args=goal.args, kwargs=goal.kwargs)
        try:
            op = _convert(goal, db)
        except Exception as e:  # noqa: BLE001 -- a count never fails a load
            if skipped is not None:
                skipped.append((goal, e))
            return
        if isinstance(op, MetaCall):
            if op.kind == "once":
                counts["once/1"] += 1
            elif op.kind == "forall":
                counts["forall/2"] += 1
            elif (op.kind == "findall" and "tail" not in op.args
                  and _is_empty_list(op.args.get("bag"))):
                counts["findall/3_empty"] += 1
            for key in META_GOAL_POSITIONS.get(op.kind, ()):
                if key in op.args:
                    walk(op.args[key])
        elif isinstance(op, SubCall):
            key = _TRANSITION_SUBCALLS.get(
                (op.fname.rsplit(".", 1)[-1], op.arity))
            if key is not None:
                counts[key] += 1
            elif op.fname == "call" and op.arity == 1 and op.args:
                # ``M:G`` as a goal converts to call(':'(M, G)).
                q = op.args[0]
                if (isinstance(q, nodes.Call)
                        and isinstance(q.func, nodes.LoadName)
                        and q.func.name == ":" and len(q.args) == 2):
                    walk(q.args[1])

    for body in bodies:
        for goal in _each_conjunct(body):
            walk(goal)
    return counts


def log_transition_constructs(counts: dict, filename: str) -> None:
    """ONE info line per seam load that has any transition construct, the
    ``.pl`` front end's line (``iso_l3.log_transition_constructs``) on the
    seam's logger."""
    total = sum(counts.values())
    if not total:
        return
    import logging  # noqa: PLC0415
    logging.getLogger(SEAM_LOGGER_NAME).info(
        "%s: transition constructs: %d sites (%s)", filename, total,
        ", ".join(f"{k}: {n}" for k, n in counts.items() if n))


#: The logger the seam loader reports load-time facts on (INFO).
SEAM_LOGGER_NAME = "clausal.seam_frontend"


def _not_yet(goal: Any) -> NoReturn:
    """Signal that the D2 subset does not yet cover this goal shape.

    The D4 parallel-implementation harness catches this and falls back
    to the legacy compilation path; Slice D5 flips each of these to a
    real conversion.
    """
    raise NotImplementedError(
        f"terms_to_goalop: goal shape not yet supported "
        f"({type(goal).__name__}): {goal!r}"
    )


__all__ = ["terms_to_goalop", "count_transition_constructs", "TRANSITION_KEYS",
           "BareGoalVariableError", "BareGoalUndefinedError",
           "NonReifiableConditionError",
           "SetGoalElementError", "DictGoalError"]
