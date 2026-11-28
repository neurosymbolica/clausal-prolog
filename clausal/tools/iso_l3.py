"""L3: lower ISO ReaderItems to the SAME transformed Python AST the seam produces.

Plan: ``implementation_plans/native-iso-reader-step2-2026-09-29.md`` (D1 = (c)
hybrid: clauses are lowered HERE to the transformed AST; directives go through
the seam's own handlers, ``iso_l3_directives``).  Scope today is slices 0-6:
facts, rules, every ISO term shape, the control constructs ``,``
``;`` ``\\+`` ``true`` ``fail``/``false`` and ``call/N``, module-qualified
goals ``m:G``, clpq's goal ``{C}`` (lowered to the seam's
``clpq.rational(C)``), library(reif)'s ``if_/3`` (slice 4, see ``_if``), the
data-position truth values (``true``/``false``/``undefined`` ARE
``True``/``False``/``Undefined``, D35), ``constant(Name)`` (folded at compile time), the
directives of ``iso_l3_directives`` (module/2, use_module/1,2, dynamic,
discontiguous, table, meta_predicate, set_prolog_flag, op, constructors, and
the constants/units family), the auto-declaration of every atom and data
functor a file uses (slice 3), and DCG grammar rules (translated to their
ISO 7.14 clause, then lowered as one: ``translate_dcg_rule``).  clpz's
predicates need nothing here: they are engine builtins under Scryer's names
(``clausal.logic.builtins.clpz_names``).  Whatever is outside that scope
-- an unknown directive, ``initialization/1``, a reader
``SyntaxIssue``, a grammar body Scryer refuses (``\\+``), and by design
``!``, ``->`` and ``*->`` (in a clause or a grammar body) -- is REFUSED,
never half-handled, so a gap is a loud import error and not a silently
skipped clause.

WHY THE TRANSFORMED AST IS THE JOIN (plan §2): ``compile_module``'s
``module_dict`` is the name-resolution environment for the whole compile.
Producing the same (``ast.Module``, ``module_items``) pair the seam produces
inherits module semantics by construction; from ``exec`` onward the native
``.pl`` path and the seam are the same code.

TWO REPRESENTATIONS:

    reader output   ('f', 1, 'foo', VarRef(0))    functor-first TUPLES; atoms are str
    lowered AST     $head(f, arg_0=1, ...) / $Call(func=$LoadName(name='g'), args=[...])

HOW EACH ISO SHAPE LOWERS (the ISO meaning is explicit here, in one place):

* A DATA term (a head argument, a goal argument) lowers to the Python
  expression that builds the runtime term itself: an atom is its ``str``, a
  compound is its functor-first CELL (a tuple), a proper list a ``list``, a
  partial list the seam's ``[H, *T]`` display, ``"..."`` the chars carrier.
  A compound is never routed through ``$LoadName``: name resolution there
  is how the seam's surface meanings reach a term (``max`` would be looked
  up, ``^`` would be xor).  An ISO compound is just data.
* A GOAL lowers by its ISO NAME, always: ``$Call(func=$LoadName(name=f))``.
  ``==`` never becomes ``$ArithEq`` (the seam's ``==`` evaluates), ``is``
  never becomes ``$Unify``, ``^`` is never ``$BitXor`` in a term.  The only
  structural nodes are the control constructs: ``$TupleLiteral`` (``,``),
  ``$Or`` (``;``), ``$Not`` (``\\+``), ``True``/``False`` -- and, inside the
  goal of ``bagof``/``setof``, the ``V^G`` prefix, which the engine's
  grouping reads as ``$BitXor`` (``control_constructs._compile_find_all_core``).
* A VARIABLE GOAL is ``call(G)`` (ISO 7.6.2 body conversion), including a
  variable in a meta-argument position the compiler lowers as a goal
  (``findall/3``'s second argument, and the rest of
  ``ir.META_GOAL_POSITIONS``).

``_fields`` SPELLING (P1 decision 1, 2026-09-14; unchanged): L3 emits
positional ``arg_0..arg_{n-1}``.  The seam derives field names from the
argument expression, which has no stable ISO analogue.  A mismatch between the
two front ends is unreachable within a module; across modules the predicate
travels via import, so field names never meet.  Pinned by test.
"""
from __future__ import annotations

import ast
import bisect
import re
from typing import Any

from clausal.codegen import drive, fix_missing_locations
from clausal.logic.special_forms import GOAL_CONTROLS, GOAL_POSITIONS, SPECIAL_FORMS
from clausal.tools.prolog_reader import TermTooDeep, VarRef
from clausal.tools.iso_builtins import is_iso_builtin, static_procedure_refusal

#: The front end's id: the value ``CLAUSAL_PL_FRONTEND`` selects it by, and the
#: salt that keeps its cached bytecode apart from the translator's.
FRONTEND_ID = "native"


class LoweringRefused(Exception):
    """A construct the native front end does not lower.  Raised, never skipped
    -- a silently dropped clause is the failure mode the plan's §8.4 ('print
    the denominator') exists for.  *span* is the ``(start, end)`` character
    offset of the refused item in the ``.pl`` text, when known.

    A reader syntax error carries besides them *term*, the ISO error term
    ``error(syntax_error(Kind), context(read_term/3, Details))``
    (``prolog_reader.SyntaxIssue.error_term``), and *position*, the fault's
    ``(line, column)`` -- so the loader's ``SyntaxError`` can point its
    caret at the fault and hand the term on (operator ruling 2026-10-24).
    """

    def __init__(self, message: str, span=None, *, term=None, position=None,
                 cause=None):
        super().__init__(message)
        self.span = span
        self.term = term
        self.position = position
        #: The ``SyntaxError`` of another module a directive loaded, when
        #: that load is what failed: its errors are that file's own.
        self.cause = cause

    @property
    def errors(self) -> list:
        """Every refusal this exception reports, in source order: itself."""
        return [self]


class LoweringRefusedMany(LoweringRefused):
    """Every refusal in one file, in source order (operator ruling
    2026-11-02: like a compiler, the loader does not stop at the first
    error).  Its own span, term and position are the first refusal's, so a
    consumer that reads one error reads the first; *errors* lists them all,
    each a :class:`LoweringRefused`.  The message is ``N errors`` and then
    one line per refusal."""

    def __init__(self, errors: list):
        first = errors[0]
        super().__init__("\n".join([f"{len(errors)} errors",
                                     *(str(e) for e in errors)]),
                         first.span, term=first.term, position=first.position)
        self._errors = list(errors)

    @property
    def errors(self) -> list:
        return list(self._errors)


# ── cut-free ruling ──────────────────────────────────────────────────────────

_CUT_FREE = ("Clausal is cut-free with no committed choice, by design "
             "(ruling): !, -> and *-> are refused")

#: Control constructs refused by design, and what each one is.
_REFUSED_CONTROL = {
    "!": "`!` (cut)",
    "->": "`->` (if-then)",
    "*->": "`*->` (soft-cut)",
}

#: The non-monotone control constructs, refused in `.clausal` bodies (operator
#: ruling 2026-11-28, release 2.0); run time refuses them in
#: ``call_body.non_monotone_refusal_error``.
_REFUSED_NON_MONOTONE = {
    ("\\+", 1): "`\\+` (negation as failure)",
    ("once", 1): "`once/1` (committed choice)",
    ("forall", 2): "`forall/2` (negation as failure)",
    ("call_nth", 2): "`call_nth/2` (committed choice)",
    ("setup_call_cleanup", 3): "`setup_call_cleanup/3` (committed choice)",
    ("call_cleanup", 2): "`call_cleanup/2` (committed choice)",
}

#: Goal-argument positions the compiler lowers AS GOALS (``terms_to_goalop``
#: turns these calls into a ``MetaCall``; ``ir.META_GOAL_POSITIONS``), by
#: ``(name, arity)`` -> 0-based argument indexes.  A variable there is
#: refused at compile time (``BareGoalVariableError``), so it is lowered as
#: ``call(G)`` -- the ISO body conversion of a variable goal.  The table is
#: ``clausal/logic/special_forms.py`` (it lists the engine's catch/3 variants
#: catch_error/2 and catch_recover/3 too: without them their goal arguments
#: lowered as DATA and the compiler refused the cell, 2026-10-20).
_META_GOAL_ARGS: dict[tuple[str, int], tuple[int, ...]] = GOAL_POSITIONS

#: The special forms and goal controls a Prolog text may DEFINE: those that
#: are no ISO built-in (``forall/2``, ``call_cleanup/2``, ``findall/4`` ...;
#: operator ruling 2026-10-24).  A goal of one is lowered both ways and
#: settled once the file's procedures are known (:func:`_settle_own_forms`).
DEFINABLE_SPECIAL_FORMS: frozenset = frozenset(
    k for k in (*SPECIAL_FORMS, *GOAL_CONTROLS) if not is_iso_builtin(*k))

#: clpq's ``{C}``: each comparison -> the seam's node for it (``=`` and
#: ``=:=`` are both equality in library(clpq)).
_CLPQ_COMPARISONS = {"=": "ArithEq", "=:=": "ArithEq", "=\\=": "ArithNeq",
                     "<": "Lt", ">": "Gt", "=<": "LtE", ">=": "GtE"}
_CLPQ_BINARY = {"+": "Add", "-": "Sub", "*": "Mult", "/": "Div"}
#: clpq's non-linear functions, nf.pl's nonlin_1/4 and nonlin_2/6: passed
#: through as compound cells, which the solver reads.  ``pow/2`` and
#: ``exp/2`` are spelt ``^``: nf.pl reads all three as one power, and the
#: engine's post boundary (ruling R9 A1) lets an evaluable functor
#: through, which ``^/2`` is and the other two are not.  The port delays
#: a non-linear constraint, as SICStus does; the default solver refuses it
#: when posted (docs/clpq.md).
_CLPQ_FUNCTIONS = {("abs", 1), ("sin", 1), ("cos", 1), ("tan", 1),
                   ("min", 2), ("max", 2), ("exp", 2), ("pow", 2), ("^", 2)}
_CLPQ_POWERS = {"exp", "pow"}
#: The constants ``library(clpq)`` declares (operator ruling 2026-11-04:
#: "let CLPQ declare them too"): clp(q,r) 1.3.3's named constants, nf.pl
#: ``monash_constant/2``, with the values the port's
#: ``normal_form.monash_constant`` gives (``zero`` is Q's arithmetic
#: epsilon, 0).  In scope for ``constant/1`` and ``#/1`` only, in a module
#: that loads library(clpq), and only where nothing declares or imports
#: the name ("Declared wins").  No module global is bound, so the ATOMS
#: ``pi``, ``e`` ... stay atoms.
CLPQ_LIBRARY_CONSTANTS = {"p": 3.141592653589793, "pi": 3.141592653589793,
                          "e": 2.718281828459045, "zero": 0}


def library_constant(ctx, name: str, line: "int | None" = None):
    """library(clpq)'s constant *name* (``CLPQ_LIBRARY_CONSTANTS``) when
    *ctx* loads library(clpq) and does not declare or import *name*; else
    None.  Shared by clause lowering and a declaration's value.  The first
    use of each is recorded (``ctx.library_constant_uses``, name -> line),
    so a later declaration or import of the name is refused naming it."""
    if name not in CLPQ_LIBRARY_CONSTANTS or ctx is None \
            or not getattr(ctx, "clpq", False):
        return None
    t = getattr(ctx, "_t", None)
    if t is not None and (name in t._constants or name in t._import_remap):
        return None
    uses = getattr(ctx, "library_constant_uses", None)
    if uses is not None:
        uses.setdefault(name, line)
    return CLPQ_LIBRARY_CONSTANTS[name]


def _hash_constant_name(t: Any) -> "str | None":
    """The name a ``#(Name)`` cell refers to -- ``#`` over an ATOM, which
    folds like ``constant(Name)`` (operator ruling 2026-11-04) -- or None.
    clpz's markers ``#X`` / ``#3`` (a variable or an integer) are no name."""
    if type(t) is tuple and len(t) == 2 and t[0] == "#" \
            and type(t[1]) is str:
        return t[1]
    return None


def hash_is_refused(t: Any, ctx) -> bool:
    """*t* is ``#X`` over a non-atom (a variable, a number, a compound) in
    a Clausal Prolog file that loads no clpz: no constant's name, and no
    clpz marker either, so it is refused at load in constant/1's words
    (operator ruling 2026-11-22: ``#name`` is the preferred spelling, a
    constant is folded at compile time and never taken from a variable).
    Under library(clpz)/(clpfd) ``#X`` / ``#3`` stay clpz's markers; in a
    ``.pl`` file ``#(X)`` stays the ISO term it is."""
    return (type(t) is tuple and len(t) == 2 and t[0] == "#"
            and type(t[1]) is not str and ctx is not None
            and getattr(ctx, "surface", None) == "clausal_prolog"
            and not getattr(ctx, "clpz", False))

#: Goals whose second argument is an ISO iterated goal term, ``V^G``.
_ITERATED_GOAL = {("bagof", 3), ("setof", 3)}

#: ISO-legal predicate names the engine cannot hold: ``ast.Name`` cannot carry
#: them, and the compiler's codegen raises on them (``'True'``/``'False'`` are
#: also the seam's reserved truth values).  Refused with the ``.pl`` line.
_UNREPRESENTABLE_NAMES = ("True", "False", "None")

#: The truth values' ISO spellings, folded in a DATA position (D35):
#: ``Clausal Prolog``'s ``true``/``false``/``undefined`` ARE the values.
_TRUTH_DATA = frozenset({"true", "false", "undefined"})

#: Python names a lowered program must never bind or read by accident.
_DOLLAR = "$"


# ── positions ────────────────────────────────────────────────────────────────


class _Positions:
    """``(start, end)`` character offsets in the ``.pl`` text -> the seam's
    ``(line, col, end_line, end_col)`` (1-based lines, 0-based columns)."""

    def __init__(self, source: "str | None"):
        self._starts = None
        self.source = source
        if source is not None:
            starts = [0]
            for i, ch in enumerate(source):
                if ch == "\n":
                    starts.append(i + 1)
            self._starts = starts

    def line_col(self, offset: int) -> tuple[int, int]:
        i = bisect.bisect_right(self._starts, offset) - 1
        return i + 1, offset - self._starts[i]

    def of(self, span) -> "tuple | None":
        if self._starts is None or not _is_leaf_span(span) or span[0] < 0:
            return None
        line, col = self.line_col(span[0])
        end_line, end_col = self.line_col(span[1])
        return (line, col, end_line, end_col)

    def line(self, span) -> "int | None":
        if self._starts is None or not _is_leaf_span(span) or span[0] < 0:
            return None
        return self.line_col(span[0])[0]


def _is_leaf_span(s) -> bool:
    return (type(s) is tuple and len(s) == 2
            and type(s[0]) is int and type(s[1]) is int)


def _top_span(s):
    """The ``(start, end)`` of a span-tree node (prolog_reader's contract:
    a leaf is the pair itself; a compound/list/curly node leads with it)."""
    if _is_leaf_span(s):
        return s
    if type(s) is tuple and s:
        return _top_span(s[0])
    return None


def _arg_spans(s, n: int) -> list:
    """The argument span subtrees of a compound node, padded to *n*."""
    if type(s) is tuple and len(s) == n + 1 and not _is_leaf_span(s):
        return list(s[1:])
    return [None] * n


def _list_spans(s, n: int) -> list:
    if (type(s) is tuple and len(s) == 2 and type(s[1]) is list
            and len(s[1]) == n):
        return list(s[1])
    return [None] * n


# ── AST building blocks ──────────────────────────────────────────────────────


def _name(ident: str) -> ast.Name:
    return ast.Name(id=ident, ctx=ast.Load())


def _node(kind: str, *args: ast.expr, **kw: ast.expr) -> ast.Call:
    """``$<kind>(*args, **kw)``: a seam node constructor call."""
    return ast.Call(func=_name(_DOLLAR + kind), args=list(args),
                    keywords=[ast.keyword(arg=k, value=v) for k, v in kw.items()])


def _const(value) -> ast.Constant:
    return ast.Constant(value=value)


def _pos_expr(pos) -> ast.expr:
    if pos is None:
        return _const(None)
    return ast.Tuple(elts=[_const(int(x)) for x in pos], ctx=ast.Load())


def _is_callable_name(f) -> bool:
    return type(f) is str


#: The predicate name the atom ``[]`` calls.  ISO 6.3.5 makes ``[]`` an atom,
#: so it is callable (``[].``, ``call([])``); the reader gives it as the
#: Python empty list (D70: ``'[]'`` is the same term), and the predicate it
#: names is keyed by its spelling, as ``'[]'(X)``'s functor already is.
_NIL_NAME = "[]"


def _is_nil(t) -> bool:
    """*t* is the atom ``[]`` -- the empty list, in the reader's term."""
    return type(t) is list and not t


# ── one clause ───────────────────────────────────────────────────────────────


class _ClauseLowering:
    """Lowers ONE clause: owns its variable table (first occurrence is the
    seam's walrus ``(X := $Var())``, in Python's evaluation order, which is
    the order the AST is built in) and its singleton census."""

    def __init__(self, var_names: dict, positions: _Positions, ctx=None,
                 values_global: "str | None" = None):
        self._var_names = var_names
        # A clause term BUILT at load (a ``term_expansion/4`` answer,
        # ``clausal.logic.term_expansion``) holds the run-time variables
        # themselves: VarRef ``i`` is then ``<values_global>[i]``, that very
        # Var, never a fresh one, and the clause has no names to record.
        self._values_global = values_global
        self._pos = positions
        # The file's directive state (``iso_l3_directives.DirectiveContext``):
        # the double_quotes mode in force, the import remap, module aliases.
        self._ctx = ctx
        self._bound: set[int] = set()
        self.occurrences: dict[str, int] = {}
        self._if_n = 0          # if_/3 truth-value variables minted so far
        # clause/2 metadata (``Predicate.source_rewritten``): an if_/3
        # lowering adds, duplicates or swaps goals, so the compiled body is
        # not the term the text writes
        self.reordered = False
        # The group names of the static library(re) match/2 / search/2
        # patterns in this clause: each binds the variable it names
        # (``goal_expansion``), so that variable is not a singleton.  Only a
        # goal of the clause body itself counts: goal expansion walks the
        # body's control constructs but never a meta-argument (once/1,
        # catch/3, findall/3 ...), and a binding under \+ never escapes it,
        # so a group there binds nothing.
        self.regex_group_names: set[str] = set()
        self._meta_depth = 0    # > 0 while lowering a meta-argument goal

    # ── variables ──

    @staticmethod
    def py_name(iso_name: str) -> str:
        # ``$v_`` keeps an ISO variable out of the module's own names:
        # ``__name__``, ``True`` and ``Var`` are all legal ISO variables.
        return f"{_DOLLAR}v_{iso_name}"

    def var(self, ref: VarRef) -> ast.expr:
        if self._values_global is not None:
            return ast.Subscript(value=_name(self._values_global),
                                 slice=_const(ref.i), ctx=ast.Load())
        name = self._var_names.get(ref.i, "_")
        if name == "_":
            return _node("Var")
        self.occurrences[name] = self.occurrences.get(name, 0) + 1
        ident = self.py_name(name)
        if ref.i in self._bound:
            return _name(ident)
        self._bound.add(ref.i)
        return ast.NamedExpr(target=ast.Name(id=ident, ctx=ast.Store()),
                             value=_node("Var"))

    # ── data terms ──

    def term(self, t: Any, sp=None) -> ast.expr:
        if type(t) is VarRef:
            return self.var(t)
        if isinstance(t, bool):
            raise LoweringRefused(f"unexpected bool {t!r} from the reader",
                                  _top_span(sp))
        if type(t) in (int, float):
            return _const(t)
        if type(t) is str:
            # ISO/Scryer: '[]' is the empty list, as the seam compiles it.
            if t == "[]":
                return ast.List(elts=[], ctx=ast.Load())
            if t in _TRUTH_DATA:
                return self._truth_value(t, sp)
            return _const(t)
        if type(t) is list:
            spans = _list_spans(sp, len(t))
            return ast.List(elts=[self.term(x, s) for x, s in zip(t, spans)],
                            ctx=ast.Load())
        if type(t) is tuple and t and _is_callable_name(t[0]):
            if t[0] == "$chars" and len(t) == 2 and type(t[1]) is str:
                return self._double_quoted(t[1])
            if t[0] == "constant" and len(t) == 2:
                return self._constant(t[1], sp)
            hashed = _hash_constant_name(t)
            if hashed is not None:
                return self._constant(hashed, sp, spelling="#")
            if hash_is_refused(t, self._ctx):
                return self._constant(t[1], sp, spelling="#")
            if t[0] == "." and len(t) == 3:
                return self._cons(t, sp)
            if len(t) == 3:
                chain = self._long_chain(t, sp)
                if chain is not None:
                    return chain
            spans = _arg_spans(sp, len(t) - 1)
            return ast.Tuple(
                elts=[_const(t[0])]
                + [self.term(a, s) for a, s in zip(t[1:], spans)],
                ctx=ast.Load())
        if isinstance(t, _embedded_class()):
            return t.expr               # iso_l3_directives' prepared cell
        raise LoweringRefused(f"unsupported term {t!r}", _top_span(sp))

    def _long_chain(self, t: tuple, sp) -> "ast.expr | None":
        """A data term that is a chain of at least ``_FLAT_CHAIN`` operands
        of one binary functor -- right-nested (``a-b-c`` under ``xfy``,
        ``(a, b, c)``) or left-nested (``1+2+3`` under ``yfx``) -- ->
        ``$right_nested(F, [...])`` / ``$left_nested(F, [...])`` over the
        operands lowered in reading order, so the AST stays flat however
        long the chain (``compile()`` refuses an expression nested some
        thousands deep).  None for a shorter chain, lowered as before."""
        f = t[0]

        def link(x):
            return type(x) is tuple and len(x) == 3 and x[0] == f

        items: list = []
        x, s = t, sp
        while link(x):
            s2 = _arg_spans(s, 2)
            items.append((x[1], s2[0]))
            x, s = x[2], s2[1]
        if len(items) + 1 >= _FLAT_CHAIN:
            items.append((x, s))
            helper = "right_nested"
        else:
            items = []
            x, s = t, sp
            while link(x):
                s2 = _arg_spans(s, 2)
                items.append((x[2], s2[1]))
                x, s = x[1], s2[0]
            if len(items) + 1 < _FLAT_CHAIN:
                return None
            items.append((x, s))
            items.reverse()
            helper = "left_nested"
        return ast.Call(func=_name(_DOLLAR + helper),
                        args=[_const(f), ast.List(
                            elts=[self.term(a, s) for a, s in items],
                            ctx=ast.Load())],
                        keywords=[])

    def _truth_value(self, t: str, sp) -> ast.expr:
        """D35 (operator ruling 2026-09-30): in a DATA position ``true``,
        ``false`` and ``undefined`` are the truth values themselves --
        Python ``True``/``False`` and the engine's ``Undefined`` -- exactly
        as the seam folds them (``term_rewriting._TRUTH_ALIASES``), so a
        reified ``T`` bound by ``memberd_t/3`` unifies with a written
        ``true``.  ``undefined`` is the seam's ``$LoadName('Undefined')``,
        the injected runtime binding."""
        if t == "undefined":
            return _node("LoadName", name=_const("Undefined"),
                         position=_pos_expr(self._pos.of(_top_span(sp))))
        return _const(t == "true")

    # ── constants (D8): the compile-time fold ──

    def _constant(self, name: Any, sp, spelling: str = "constant") -> ast.expr:
        """``constant(Name)`` -> the declared value, by TERM EXPANSION at
        compile time, exactly as the seam lowers it since 2026-09-11: a
        ``$PyThunk`` over the module global the declaration bound (the
        builder the seam's ``constant()`` ends in).  The name must be
        declared ABOVE, or imported; anything else is a load error naming
        the ``.pl`` line, as the seam refuses it.  ``#(Name)`` over an atom
        is the same fold (operator ruling 2026-11-04), *spelling* ``"#"``
        naming it so in the refusal."""
        pos = self._pos.of(_top_span(sp))
        if type(name) is VarRef:
            # Folded at compile time, so never a variable's value (operator
            # ruling 2026-11-22): the refusal names the variable.
            var = self._var_names.get(name.i, "_")
            written = f"#{var}" if spelling == "#" else f"constant({var})"
            raise LoweringRefused(
                f"{written}: `{var}` is a variable, and a constant is folded "
                f"at load time, never taken from a variable. Write the name "
                f"of a declared constant: "
                f"{'#max_fine' if spelling == '#' else 'constant(max_fine)'}",
                _top_span(sp))
        if type(name) is not str and spelling == "#":
            raise LoweringRefused(
                f"#({_show_cell(name)}): # takes the name of a declared "
                f"constant, not {_show_cell(name)}: the argument is a name, "
                f"never an expression. Write #max_fine", _top_span(sp))
        if type(name) is not str:
            raise LoweringRefused(
                f"constant() takes the name of a declared constant, not "
                f"{_show_cell(name)}: the argument is a name, never an "
                f"expression. Write constant(max_fine)", _top_span(sp))
        if not self._constant_in_scope(name):
            library = library_constant(self._ctx, name,
                                       self._pos.line(_top_span(sp)))
            if library is not None:
                # library(clpq)'s constant: its value, as if written (a
                # float in {}/1 then meets the solver as a literal does --
                # the port's normal_form_number, as its own #(pi) did).
                return _const(library)
            raise LoweringRefused(
                f"{spelling}({name}): nothing declares `{name}`. Declare it "
                f"with :- constant_value({name}, <value>). or "
                f":- constant_number_units({name}, <number>, <units>). above "
                f"this clause, or import it", _top_span(sp))
        return _thunk(_name(name), pos)

    def _constant_in_scope(self, name: str) -> bool:
        t = getattr(self._ctx, "_t", None)
        return t is not None and (name in t._constants
                                  or name in t._import_remap)

    def _constant_units_goal(self, args: tuple, spans: list, sp, pos):
        """``constant_number_units(Name, N, U)`` -> the seam's COMPILE-TIME
        MODULE INSERTION (``module_constant_units(Module, Name, N, U)``): the
        module is the name's owner -- this module for a declared name, the
        declaring module for an imported one."""
        name, n, u = args
        if type(name) is str:
            t = getattr(self._ctx, "_t", None)
            if t is not None and name in t._constants:
                mod_expr: ast.expr = _name(_DOLLAR + "module")
            elif t is not None and name in t._import_remap:
                owner = t._import_remap[name].rsplit(".", 1)[0]
                mod_expr = ast.Call(
                    func=_name("$__import__"), args=[_const(owner)],
                    keywords=[ast.keyword(arg="fromlist", value=ast.List(
                        elts=[_const("_")], ctx=ast.Load()))])
            else:
                raise LoweringRefused(
                    f"constant_number_units({name}, ...): `{name}` is not a "
                    f"constant in this module. Declare it with "
                    f":- constant_number_units({name}, <number>, <units>). "
                    f"or import it from the module that does",
                    _top_span(sp))
            name_term = _thunk(_const(name), pos)
        else:
            mod_expr = _name(_DOLLAR + "module")
            name_term = self.term(name, spans[0])
        lowered = [_thunk(mod_expr, pos), name_term,
                   self.term(n, spans[1]), self.term(u, spans[2])]
        head_pos = self._pos.of(_functor_span(sp, "constant_number_units",
                                              self._pos.source))
        return self._call("module_constant_units", lowered, head_pos, pos)

    def _double_quoted(self, text: str) -> ast.expr:
        """``"..."`` under the ``double_quotes`` flag in force (ISO
        7.11.2.5): ``chars`` (the default) is the chars carrier, exactly as
        the seam emits it; ``codes`` the list of character codes; ``atom``
        the atom."""
        mode = self._ctx.note_literal() if self._ctx is not None else "chars"
        if mode == "codes":
            return ast.List(elts=[_const(ord(c)) for c in text],
                            ctx=ast.Load())
        if mode == "atom":
            return self.term(text)
        return ast.Tuple(elts=[_const("$chars"), _const(text)],
                         ctx=ast.Load())

    def _cons(self, t: tuple, sp) -> ast.expr:
        """A cons chain ``'.'(H, T)`` -> the seam's ``[H, ..., *T]`` display
        (Scryer reads ``'.'(a, [])`` as ``[a]``).

        Only a tail that can BE a list is spliced: a variable, a list, a
        double-quoted literal.  Any other tail -- ``[b|foo]``, ``[b|1]``,
        ``[b|f(x)]`` -- makes an IMPROPER list, which ISO represents as the
        cons cell ``'.'(H, T)``; it is lowered as that compound, a
        ``('.', H, T)`` tuple (ruled 2026-09-30).  Spliced as ``*foo`` the
        seam would read the atom as its chars (``[b|foo]`` = ``[b,f,o,o]``),
        a silently different term."""
        heads: list[tuple] = []
        while type(t) is tuple and len(t) == 3 and t[0] == ".":
            spans = _arg_spans(sp, 2)
            heads.append((t[1], spans[0]))
            t, sp = t[2], spans[1]
        if not self._list_tail(t):
            # Lowered in READING order: a variable's first occurrence is
            # the one that binds it (``var``), and Python evaluates the
            # nested tuple left to right.
            lowered = [self.term(h, s) for h, s in heads]
            out = self.term(t, sp)
            for h in reversed(lowered):
                out = ast.Tuple(elts=[_const("."), h, out], ctx=ast.Load())
            return out
        elts = [self.term(h, s) for h, s in heads]
        if type(t) is list:
            spans = _list_spans(sp, len(t))
            elts.extend(self.term(x, s) for x, s in zip(t, spans))
        elif not (type(t) is str and t == "[]"):
            elts.append(_node("StarUnpack", value=self.term(t, sp),
                              position=_pos_expr(self._pos.of(_top_span(sp)))))
        return ast.List(elts=elts, ctx=ast.Load())

    def _list_tail(self, t: Any) -> bool:
        """Whether a cons chain's tail can be a list: a variable, a list,
        ``[]``, a double-quoted literal read as chars or codes, a
        ``constant(Name)`` (its value is only known at load), or a prepared
        directive cell.  Every other tail -- an atom, a number, a compound,
        a ``"..."`` read as an atom -- ends an improper list."""
        if type(t) is VarRef or type(t) is list:
            return True
        if type(t) is str:
            return t == "[]"
        if type(t) is tuple and len(t) == 2 and t[0] == "$chars" \
                and type(t[1]) is str:
            return getattr(self._ctx, "dq_mode", "chars") != "atom"
        if type(t) is tuple and len(t) == 2 and t[0] == "constant":
            return True
        if _hash_constant_name(t) is not None or hash_is_refused(t, self._ctx):
            return True             # ``#(Name)``, the same fold (or refusal)
        return isinstance(t, _embedded_class())

    # ── goals ──

    @property
    def _cut_allowed(self) -> bool:
        """D59 (2026-10-14): a ``.pl`` file is regular ISO Prolog and may
        cut; ``.clausal`` is the cut-free language and keeps the refusal."""
        return getattr(self._ctx, "surface", None) == "pl"

    def goal(self, g: Any, sp=None) -> ast.expr:
        """ISO 7.6.2 body conversion, to the seam's goal nodes.  The
        control constructs' goal positions are ``_BODY_GOAL_CONTROL``, which
        the clause/2 source term (:func:`_source_goal`) follows: change one,
        change both."""
        pos = self._pos.of(_top_span(sp))
        if type(g) is VarRef:
            return self._call("call", [self.var(g)], pos, pos)
        if _is_nil(g):
            g = _NIL_NAME
        if type(g) is str:
            if g == "!" and self._cut_allowed:
                return _node("Cut", position=_pos_expr(pos))
            if g in _REFUSED_CONTROL:
                raise LoweringRefused(
                    f"{_REFUSED_CONTROL[g]} is refused: {_CUT_FREE}",
                    _top_span(sp))
            if g == "true":
                return _const(True)
            if g in ("fail", "false"):
                return _const(False)
            self._check_goal_name(g, sp)
            return self._call(g, [], pos, pos)
        if type(g) is tuple and g and _is_callable_name(g[0]) and g[0] != "$chars":
            name, args = g[0], g[1:]
            spans = _arg_spans(sp, len(args))
            if name == "->" and len(args) == 2 and self._cut_allowed:
                return _node("IfThenElse", test=self.goal(args[0], spans[0]),
                             body=self.goal(args[1], spans[1]),
                             orelse=_const(None), position=_pos_expr(pos))
            if name in _REFUSED_CONTROL and len(args) == 2:
                raise LoweringRefused(
                    f"{_REFUSED_CONTROL[name]} is refused: {_CUT_FREE}",
                    _top_span(sp))
            if name == "," and len(args) == 2:
                elts: list[ast.expr] = []
                while (type(g) is tuple and len(g) == 3 and g[0] == ","):
                    s2 = _arg_spans(sp, 2)
                    elts.append(self.goal(g[1], s2[0]))
                    g, sp = g[2], s2[1]
                elts.append(self.goal(g, sp))
                return _node("TupleLiteral",
                             elements=ast.List(elts=elts, ctx=ast.Load()),
                             position=_pos_expr(pos))
            if name == ";" and len(args) == 2:
                flat = self._long_disjunction(g, sp, pos)
                if flat is not None:
                    return flat
                left = args[0]
                if (type(left) is tuple and len(left) == 3 and left[0] == "->"
                        and self._cut_allowed):
                    ls = _arg_spans(spans[0], 2)
                    return _node("IfThenElse", test=self.goal(left[1], ls[0]),
                                 body=self.goal(left[2], ls[1]),
                                 orelse=self.goal(args[1], spans[1]),
                                 position=_pos_expr(pos))
                if (type(left) is tuple and len(left) == 3
                        and left[0] in ("->", "*->")):
                    raise LoweringRefused(
                        f"{_REFUSED_CONTROL[left[0]]} is refused (as the "
                        f"condition of a `;`): {_CUT_FREE}",
                        _top_span(spans[0]) or _top_span(sp))
                return _node("Or", left=self.goal(args[0], spans[0]),
                             right=self.goal(args[1], spans[1]),
                             position=_pos_expr(pos))
            if (self._refuses_non_monotone((name, len(args)))
                    and (name, len(args)) not in DEFINABLE_SPECIAL_FORMS
                    and not self._imports(name)):
                raise self._non_monotone_refusal((name, len(args)), sp)
            if name == "\\+" and len(args) == 1:
                # ISO 8.15.1: \+ is a predicate, true iff call(Term) fails --
                # its argument is converted when it runs (``_meta_goal``).
                return _node("Not", operand=self._meta_goal(args[0], spans[0]),
                             position=_pos_expr(pos))
            if name == ":" and len(args) == 2:
                return self._qualified(args, spans, sp, pos)
            if (name == "{}" and len(args) == 1 and self._ctx is not None
                    and self._ctx.clpq):
                return self._clpq(args[0], spans[0], sp, pos)
            if (name == "if_" and len(args) == 3 and self._ctx is not None
                    and self._ctx.reif):
                return self._if(args, spans, sp, pos)
            self._check_goal_name(name, sp)
            if name == "constant_number_units" and len(args) == 3:
                return self._constant_units_goal(args, spans, sp, pos)
            remap = self._ctx.import_remap if self._ctx is not None else {}
            resolved = remap.get(name, name)
            # An IMPORTED name is the import's predicate, not the special
            # form it may share a name with: its arguments are data, as
            # call/N passes them (the seam's -import_from does the same).
            imported = resolved != name
            key = (name, len(args))
            if (not imported and key in DEFINABLE_SPECIAL_FORMS
                    and self._ctx is not None
                    and hasattr(self._ctx, "own_form_args")):
                lowered = self._own_form_args(key, args, spans)
            else:
                as_special_form = (self._special_form_args(name, args, spans)
                                   if imported else None)
                lowered = self._goal_args(name, args, spans,
                                          imported=imported)
                if as_special_form is not None:
                    # Kept for a later ``use_module(M, [])`` that drops the
                    # import: the goal is then the special form again
                    # (``_drop_removed_imports``).
                    self._ctx.special_form_args[id(lowered)] = (
                        lowered, as_special_form)
            head_pos = self._pos.of(_functor_span(sp, name, self._pos.source))
            if (len(args) == 2 and resolved in _REGEX_AUTOBIND_GOALS
                    and not self._meta_depth):
                self.regex_group_names |= _regex_group_names(args[0])
            return self._call(resolved, lowered, head_pos, pos)
        # ISO 7.6.2: a number (or anything else) is not callable.
        raise LoweringRefused(
            f"{g!r} is not callable (ISO type_error(callable, {g!r}))",
            _top_span(sp))

    def _long_disjunction(self, g: Any, sp, pos) -> "ast.expr | None":
        """A right-nested ``;`` chain of at least ``_FLAT_CHAIN`` disjuncts
        -> a BALANCED tree of ``Or`` nodes, or None for a shorter chain
        (lowered as before, one ``Or`` per ``;``).

        Disjunction is associative -- ``(A ; B) ; C`` and ``A ; (B ; C)``
        give the same answers in the same order, and a cut is transparent
        to both -- so only the depth changes: log2(N) instead of N, which
        every compiler pass that walks ``Or`` recursively can take for any
        N.  The spine stops at a ``;`` whose left operand is ``->``/``*->``
        (an if-then-else, whose else branch is the rest of the chain): that
        node is the last disjunct, lowered as it always was.  Disjuncts are
        lowered left to right, the reading order (a variable's first
        occurrence binds it).  clause/2's source term is the chain as read
        (``_source_goal``)."""
        items: list = []
        while (type(g) is tuple and len(g) == 3 and g[0] == ";"
               and not (type(g[1]) is tuple and len(g[1]) == 3
                        and g[1][0] in ("->", "*->"))):
            s2 = _arg_spans(sp, 2)
            items.append((g[1], s2[0]))
            g, sp = g[2], s2[1]
        items.append((g, sp))
        if len(items) < _FLAT_CHAIN:
            return None
        lowered = [(self.goal(d, s), _top_span(s)) for d, s in items]

        def tree(lo: int, hi: int):
            """``(expr, span)`` of disjuncts ``lo .. hi-1``."""
            if hi - lo == 1:
                return lowered[lo]
            mid = (lo + hi) // 2
            left, ls = tree(lo, mid)
            right, rs = tree(mid, hi)
            span = (ls[0], rs[1]) if ls is not None and rs is not None else None
            at = pos if (lo, hi) == (0, len(lowered)) else self._pos.of(span)
            return (_node("Or", left=left, right=right,
                          position=_pos_expr(at)), span)
        return tree(0, len(lowered))[0]

    def _goal_args(self, name: str, args: tuple, spans: list,
                   imported: bool = False) -> list:
        """A goal's arguments: a meta-argument position is a goal (ISO body
        conversion), every other one a data term.  *imported*: the goal
        calls another module's predicate (an import, or ``m:G``), so the
        meta-argument positions of a special form of the same name do not
        apply and every argument is data -- what ``call/N`` hands the same
        predicate.  Before, ``once(X)`` with once/1 imported called it with
        ``call(X)``."""
        key = (name, len(args))
        goal_args = () if imported else _META_GOAL_ARGS.get(key, ())
        if imported:
            # What is visible of a goal there is still refused at load, as
            # for call/N's goal: the cut-free rule does not depend on which
            # predicate the name reaches.
            for i in _META_GOAL_ARGS.get(key, ()):
                if i < len(args):
                    self._refuse_control_in(args[i], spans[i])
        lowered = []
        for i, (a, s) in enumerate(zip(args, spans)):
            if i in goal_args:
                if key in _ITERATED_GOAL:
                    lowered.append(self._iterated_goal(a, s))
                else:
                    lowered.append(self._meta_goal(a, s))
            else:
                if name == "call" and i == 0:
                    self._refuse_control_in(a, s)
                lowered.append(self.term(a, s))
        return lowered

    def _special_form_args(self, name: str, args: tuple, spans: list):
        """The arguments of an imported *name* lowered as the SPECIAL FORM
        of that name lowers them (goals at its goal positions, ``V^G`` for
        bagof/setof), or the ``LoweringRefused`` that lowering raises; None
        when *name* is no special form.  The clause's lowering state is
        restored afterwards, so the arguments lowered next (as the import's
        data) bind the same variables first."""
        if (self._ctx is None or not hasattr(self._ctx, "special_form_args")
                or not _META_GOAL_ARGS.get((name, len(args)))):
            return None
        return self._aside(lambda: self._goal_args(name, args, spans))

    def _refuses_non_monotone(self, key) -> bool:
        """A :data:`_REFUSED_NON_MONOTONE` construct in a Clausal Prolog file
        (operator rulings 2026-11-28; ``.pl`` keeps them)."""
        return not self._cut_allowed and key in _REFUSED_NON_MONOTONE

    def _imports(self, name) -> bool:
        """True when *name* is an imported predicate's, not the special form's."""
        remap = self._ctx.import_remap if self._ctx is not None else {}
        return remap.get(name, name) != name

    @staticmethod
    def _non_monotone_refusal(key, sp) -> "LoweringRefused":
        from clausal.logic.builtins.call_body import NON_MONOTONE_ADVICE  # noqa: PLC0415
        return LoweringRefused(
            f"{_REFUSED_NON_MONOTONE[key]} is not provided in Clausal Prolog; "
            f"{NON_MONOTONE_ADVICE}", _top_span(sp) if sp is not None else None)

    def _own_form_args(self, key, args: tuple, spans: list) -> list:
        """The arguments of a goal of a special form a file may define
        (:data:`DEFINABLE_SPECIAL_FORMS`): whether the file defines it is
        known only once the whole file is read, so they are lowered BOTH
        ways -- as the special form's goals, and as written (the data a
        definition of the name receives, as for an import) -- and the
        choice is made by :func:`_settle_own_forms`.  The list returned
        holds the goal lowering, or the data one when only that succeeds;
        a refusal of both is raised now."""
        name = key[0]
        as_data = self._aside(
            lambda: self._goal_args(name, args, spans, imported=True))
        if self._refuses_non_monotone(key):
            # forall/2 as the special form is refused in Clausal Prolog
            # (operator ruling 2026-11-28); a file that defines it calls its
            # own predicate, so the refusal waits for _settle_own_forms.
            if isinstance(as_data, LoweringRefused):
                raise as_data
            lowered = self._goal_args(name, args, spans, imported=True)
            self._ctx.own_form_args[id(lowered)] = (
                key, lowered, "data", self._non_monotone_refusal(key, spans[0] if spans else None),
                as_data)
            return lowered
        saved = self._state()
        try:
            lowered = as_goals = self._goal_args(name, args, spans)
            real = "goals"
        except LoweringRefused as e:
            if isinstance(as_data, LoweringRefused):
                raise
            self._restore(saved)
            as_goals = e
            lowered, real = (self._goal_args(name, args, spans,
                                             imported=True), "data")
        self._ctx.own_form_args[id(lowered)] = (
            key, lowered, real, as_goals, as_data)
        return lowered

    def _aside(self, lower):
        """``lower()``'s result, or the ``LoweringRefused`` it raised, with
        the clause's lowering state restored afterwards, so the arguments
        lowered next bind the same variables first."""
        saved = self._state()
        try:
            return lower()
        except LoweringRefused as e:
            return e
        finally:
            self._restore(saved)

    def _state(self):
        return (set(self._bound), dict(self.occurrences),
                set(self.regex_group_names), self.reordered)

    def _restore(self, saved) -> None:
        # (``_if_n`` is not rewound: a truth variable minted here keeps
        # its name if these arguments are used after all.)
        (self._bound, occurrences, self.regex_group_names,
         self.reordered) = saved
        self.occurrences.clear()
        self.occurrences.update(occurrences)

    def _qualified(self, args: tuple, spans: list, sp, pos) -> ast.expr:
        """``m:G`` (D10) -> the seam's qualified call ``a.b.g(...)``: a name
        clash is resolved by qualification, never by an import alias.  *m*
        is a module name this file imported (its dotted path), a dotted path
        itself, or a built-in library (``lists:append/3`` is the builtin)."""
        m, g = args
        m_sp, g_sp = spans
        if type(m) is not str:
            # A module that is a variable or not an atom (``M:foo``,
            # ``7:foo``) is no name to bind at load: the goal is the TERM
            # ``M:G``, called at run time like a variable goal, where the
            # shared resolver gives Scryer's instantiation_error /
            # type_error(atom, M) (operator ruling 2026-10-01).
            whole = (":", m, g)
            self._refuse_control_in(g, g_sp)
            return self._call("call", [self.term(whole, sp)], pos, pos)
        if _is_nil(g):
            g = _NIL_NAME
        if type(g) is str:
            gname, gargs, gspans = g, (), []
        elif (type(g) is tuple and g and type(g[0]) is str
              and g[0] != "$chars"):
            gname, gargs = g[0], g[1:]
            gspans = _arg_spans(g_sp, len(gargs))
        else:
            raise LoweringRefused(
                f"{m}:{g!r} -- the goal of a qualified call must be callable "
                f"at load (ISO type_error(callable))",
                _top_span(g_sp) or _top_span(sp))
        if gname in (",", ";", "\\+", ":", "->", "*->", "!") or (
                gname in ("true", "fail", "false") and not gargs):
            raise LoweringRefused(
                f"{m}:{gname}/{len(gargs)} -- qualify each goal, not a "
                f"control construct", _top_span(sp))
        aliases = self._ctx.module_aliases if self._ctx is not None else {}
        if m not in aliases and m in _builtin_libraries():
            return self.goal(g, g_sp)
        if self._ctx is not None:
            dotted, why = self._ctx.resolve_module(m)
            if dotted is None:
                raise LoweringRefused(f"{m}:{gname}/{len(gargs)}: {why}",
                                      _top_span(m_sp) or _top_span(sp))
            if dotted == "":            # the file's own module
                return self.goal(g, g_sp)
        else:
            dotted = m
        self._check_goal_name(gname, g_sp)
        if (len(gargs) == 2 and aliases.get(m) == dotted
                and f"{dotted}.{gname}" in _REGEX_AUTOBIND_GOALS
                and not self._meta_depth):
            # ``re:match(P, S)`` is the dotted call goal expansion binds the
            # groups of exactly as it does the unqualified one's.  Only
            # through an alias a use_module of library(re) recorded: that
            # import loads the module, so the binder resolves the callee.
            # A spelled-out ``'clausal.library.re':match`` imports nothing,
            # and binds only if something else loaded the module first.
            self.regex_group_names |= _regex_group_names(gargs[0])
        mpos = _pos_expr(self._pos.of(_top_span(m_sp)))
        parts = dotted.split(".")
        obj = _node("LoadName", name=_const(parts[0]), position=mpos)
        for p in parts[1:]:
            obj = _node("LoadAttr", object=obj, attr=_const(p), position=mpos)
        func = _node("LoadAttr", object=obj, attr=_const(gname),
                     position=_pos_expr(pos))
        return _node(
            "Call", func=func,
            args=ast.List(elts=self._goal_args(gname, gargs, gspans,
                                               imported=True),
                          ctx=ast.Load()),
            kwargs=ast.List(elts=[], ctx=ast.Load()),
            position=_pos_expr(pos))

    def _clpq(self, c: Any, c_sp, sp, pos) -> ast.expr:
        """The clpq goal ``{C}`` -> the seam's ``clpq.rational(C)``: one
        comparison node, or a ``$TupleLiteral`` of them for a conjunction,
        over the seam's arithmetic nodes -- the AST the seam's own
        ``clpq.rational((X + Y == 10, X - Y <= 4))`` lowers to."""
        parts: list = []
        while type(c) is tuple and len(c) == 3 and c[0] == ",":
            s2 = _arg_spans(c_sp, 2)
            parts.append((c[1], s2[0]))
            c, c_sp = c[2], s2[1]
        parts.append((c, c_sp))
        nodes = [self._clpq_constraint(p, s) for p, s in parts]
        arg = nodes[0] if len(nodes) == 1 else _node(
            "TupleLiteral", elements=ast.List(elts=nodes, ctx=ast.Load()),
            position=_pos_expr(self._pos.of(_top_span(c_sp))))
        mpos = _pos_expr(self._pos.of(_top_span(sp)))
        func = _node("LoadAttr",
                     object=_node("LoadName", name=_const("clpq"),
                                  position=mpos),
                     attr=_const("rational"), position=mpos)
        return _node("Call", func=func,
                     args=ast.List(elts=[arg], ctx=ast.Load()),
                     kwargs=ast.List(elts=[], ctx=ast.Load()),
                     position=_pos_expr(pos))

    def _clpq_constraint(self, c: Any, sp) -> ast.expr:
        if (type(c) is tuple and len(c) == 3 and type(c[0]) is str
                and c[0] in _CLPQ_COMPARISONS):
            s2 = _arg_spans(sp, 2)
            return _node(_CLPQ_COMPARISONS[c[0]],
                         left=self._clpq_expr(c[1], s2[0]),
                         right=self._clpq_expr(c[2], s2[1]),
                         position=_pos_expr(self._pos.of(_top_span(sp))))
        raise LoweringRefused(
            f"{{}}/1 (clpq): {c!r} is not a constraint; the braces hold "
            f"comparisons (=, =:=, =\\=, <, >, =<, >=) joined by `,`",
            _top_span(sp))

    def _clpq_expr(self, e: Any, sp) -> ast.expr:
        if type(e) is VarRef:
            return self.var(e)
        if type(e) in (int, float):
            return _const(e)
        if type(e) is tuple and len(e) == 3 and e[0] in _CLPQ_BINARY:
            s2 = _arg_spans(sp, 2)
            return _node(_CLPQ_BINARY[e[0]],
                         left=self._clpq_expr(e[1], s2[0]),
                         right=self._clpq_expr(e[2], s2[1]),
                         position=_pos_expr(self._pos.of(_top_span(sp))))
        if type(e) is tuple and len(e) == 2 and e[0] == "-":
            return _node("Negate",
                         operand=self._clpq_expr(e[1], _arg_spans(sp, 1)[0]),
                         position=_pos_expr(self._pos.of(_top_span(sp))))
        if type(e) is tuple and len(e) == 2 and e[0] == "+":
            return self._clpq_expr(e[1], _arg_spans(sp, 1)[0])
        if type(e) is tuple and len(e) == 2 and e[0] == "constant":
            # D8's compile-time fold, as in any other term position (the
            # seam's ``{Q == 100 * constant(one_euro)}`` folds it too).
            return self._constant(e[1], sp)
        hashed = _hash_constant_name(e)
        if hashed is not None:
            # ``#(Name)``: the same fold (operator ruling 2026-11-04).
            return self._constant(hashed, sp, spelling="#")
        if hash_is_refused(e, self._ctx):
            return self._constant(e[1], sp, spelling="#")
        if (type(e) is tuple and len(e) >= 2 and type(e[0]) is str
                and (e[0], len(e) - 1) in _CLPQ_FUNCTIONS):
            # ``sin(X)``, ``pow(2, X)``, ``exp(X+Y+1, 2)``: the cell as
            # written, its arguments as terms (``+`` inside is a cell too,
            # which the solver's normal form reads like the node).
            if e[0] in _CLPQ_POWERS:
                e = ("^",) + e[1:]
            return self.term(e, sp)
        raise LoweringRefused(
            f"{{}}/1 (clpq): {e!r} is not an arithmetic expression "
            f"(numbers, variables, + - * /, abs sin cos tan min max exp pow ^)",
            _top_span(sp))

    # ── library(reif)'s if_/3 ──

    def _if(self, args: tuple, spans: list, sp, pos) -> ast.expr:
        """``if_(If_1, Then_0, Else_0)`` with Scryer's library(reif) meaning:
        ``call(If_1, T)``, then Then_0 when T is true, Else_0 when false
        (instantiation_error unbound, type_error(boolean, T) otherwise).

        * ``X = Y`` -> the seam's reified branch, ``$IfExpr`` over
          ``$Unify`` (reif's (=)/3: true, X = Y first, then false,
          dif(X, Y)); ``dif(X, Y)`` -> the same with the arms swapped
          (reif's dif/3 is =/3 negated, false first).
        * ``(A, B)`` / ``(A ; B)`` -> reif's (',')/3 and (;)/3 unfolded:
          ``if_(A, if_(B, Then, Else), Else)`` and
          ``if_(A, Then, if_(B, Then, Else))``.
        * anything else (a closure, a variable) ->
          ``call(If_1, T), must_be(boolean, T), $IfExpr(T = true, ...)``.

        The arms are lowered in the order the built AST evaluates them, so a
        variable's first occurrence (the walrus) is the one evaluated
        first.  An arm holding a cut (a ``.pl`` file) is called, see
        :meth:`_if_arm`."""
        c, th, el = args
        c_sp, th_sp, el_sp = spans
        self.reordered = True
        top = _top_span(sp)
        ppos = _pos_expr(pos)
        if type(c) is tuple and len(c) == 3 and c[0] in (",", ";"):
            a_sp, b_sp = _arg_spans(c_sp, 2)
            if c[0] == ",":
                inner = ("if_", c[2], th, el), (top, b_sp, th_sp, el_sp)
                return self._if((c[1], inner[0], el),
                                [a_sp, inner[1], el_sp], sp, pos)
            inner = ("if_", c[2], th, el), (top, b_sp, th_sp, el_sp)
            return self._if((c[1], th, inner[0]),
                            [a_sp, th_sp, inner[1]], sp, pos)
        if type(c) is tuple and len(c) == 3 and c[0] in ("=", "dif"):
            l_sp, r_sp = _arg_spans(c_sp, 2)
            test = _node("Unify", left=self.term(c[1], l_sp),
                         right=self.term(c[2], r_sp),
                         position=_pos_expr(self._pos.of(_top_span(c_sp))))
            if c[0] == "=":
                body, orelse = self._if_arm(th, th_sp), self._if_arm(el, el_sp)
            else:
                body = self._if_arm(el, el_sp)
                orelse = self._if_arm(th, th_sp)
            return _node("IfExpr", test=test, body=body, orelse=orelse,
                         position=ppos)
        self._refuse_control_in(c, c_sp)
        self._if_n += 1
        t_ident = f"{_DOLLAR}if_T{self._if_n}"
        t_first = ast.NamedExpr(target=ast.Name(id=t_ident, ctx=ast.Store()),
                                value=_node("Var"))
        call_c = self._call("call", [self.term(c, c_sp), t_first], pos, pos)
        check = self._call("must_be", [_const("boolean"), _name(t_ident)],
                           pos, pos)
        branch = _node("IfExpr",
                       test=_node("Unify", left=_name(t_ident),
                                  right=_const(True), position=ppos),
                       body=self._if_arm(th, th_sp), orelse=self._if_arm(el, el_sp),
                       position=ppos)
        return _node("TupleLiteral",
                     elements=ast.List(elts=[call_c, check, branch],
                                       ctx=ast.Load()),
                     position=ppos)

    def _if_arm(self, g: Any, sp) -> ast.expr:
        """An if_/3 branch.  reif's if_ CALLS its branches, and call/1 makes
        a cut opaque (ISO 7.8.3): a ``!`` in a branch prunes the branch's
        own choice points, not the clause's (Scryer, measured: ``( if_(1 =
        1, (!, R = cut), R = no) ; R = alt )`` answers cut, then alt).
        Lowered inline, the cut would be the clause's, so a branch that
        holds one -- reached through ``,``/``;``/``->``, which are
        transparent to it -- is lowered as ``call(Branch)``, as the runtime
        if_/3 runs it.  Only a ``.pl`` file can hold one (``.clausal``
        refuses ``!``).  In a ``.clausal`` file a branch with a VARIABLE in
        such a position is checked as a meta-argument is
        (:meth:`_checked_in_place`): if_ converts the branch when it calls
        it, so a cut bound to the variable by then is refused.  (In a
        ``.pl`` file such a branch still compiles in place, so a bound cut
        runs as ``true``: todo/pl-if-branch-bound-cut-runs-as-true-2026-10-23.md.)
        Every other branch compiles in place."""
        if self._cut_allowed and _cut_inside(g):
            self._refuse_control_in(g, sp)
            pos = self._pos.of(_top_span(sp))
            return self._call("call", [self.term(g, sp)], pos, pos)
        if not self._cut_allowed and _var_inside_body(g):
            return self._checked_in_place(g, sp)
        return self.goal(g, sp)

    def _iterated_goal(self, g: Any, sp) -> ast.expr:
        """``V1^V2^G`` in bagof/setof -> ``$BitXor(left=V1, right=...)``, the
        shape the compiler strips the existential prefix from."""
        if type(g) is tuple and len(g) == 3 and g[0] == "^":
            spans = _arg_spans(sp, 2)
            return _node("BitXor", left=self.term(g[1], spans[0]),
                         right=self._iterated_goal(g[2], spans[1]),
                         position=_pos_expr(self._pos.of(_top_span(sp))))
        return self._meta_goal(g, sp)

    def _meta_goal(self, g: Any, sp) -> ast.expr:
        """A meta-argument goal (findall's, once's, catch's ...).  ISO
        converts it to a body when the meta-call CALLS it (8.10.1, 8.15.2,
        7.8.9), not at consult: a variable reached through ``,``/``;``/``->``
        inside it is bound by then, so a ``!`` or ``->`` it holds is part of
        the converted body, and a non-callable it holds is
        ``type_error(callable, Whole)``.  In a ``.pl`` file such a goal is
        lowered as ``call(Term)``, which is that conversion (call/1's
        converter), so the bound cut runs local to the meta-call.  In a
        ``.clausal`` file it compiles in place behind the check that
        conversion makes (:meth:`_checked_in_place`), so the bound cut is
        refused.  A goal with no variable there compiles as written, so
        its code is unchanged.  A bare variable is ``call(G)`` either way."""
        if _var_inside_body(g):
            if self._cut_allowed:
                self._refuse_control_in(g, sp)
                pos = self._pos.of(_top_span(sp))
                return self._call("call", [self.term(g, sp)], pos, pos)
            return self._checked_in_place(g, sp)
        self._meta_depth += 1
        try:
            return self.goal(g, sp)
        finally:
            self._meta_depth -= 1

    def _checked_in_place(self, g: Any, sp) -> ast.expr:
        """``('$meta_body_check'(Term), Goal)``: a ``.clausal`` goal with a
        variable under ``,``/``;`` that ISO converts only when it is called
        (a meta-argument, an if_/3 branch).  Compiled as written, the
        variable is ``call(G)``, so a cut bound to it by then ran as
        ``true``; the check, run first, raises what the conversion would --
        the cut refusal (a cut inside a meta-called body), or
        ``type_error(callable, Term)`` -- and otherwise the compiled goal
        runs unchanged, without converting the term at run time
        (tests/test_meta_call_cut_refused.py).  The term is lowered first,
        so it binds the clause variables it shares with the goal; its
        variable occurrences are not counted twice, so a singleton is still
        reported."""
        pos = self._pos.of(_top_span(sp))
        counted = dict(self.occurrences)
        whole = self.term(g, sp)
        self.occurrences.clear()
        self.occurrences.update(counted)
        self._meta_depth += 1
        try:
            body = self.goal(g, sp)
        finally:
            self._meta_depth -= 1
        check = self._call("$meta_body_check", [whole], pos, pos)
        return _node("TupleLiteral",
                     elements=ast.List(elts=[check, body], ctx=ast.Load()),
                     position=_pos_expr(pos))

    def _refuse_control_in(self, g: Any, sp) -> None:
        """A goal written as ``call/N``'s first argument is still a goal: the
        cut-free refusal applies to what is visible of it at load time.
        In a ``.pl`` file a cut and ``->`` there are allowed: call/1's
        converter runs them, local to the call (ISO 7.8.3); ``*->`` stays
        refused on every surface, so ``->``'s arguments are still walked."""
        # A work stack, left operand first, not recursion: a long body is
        # a ','/2 chain that deep.  The first refusal in reading order is
        # the one raised, as before.
        stack = [(g, sp)]
        while stack:
            g, sp = stack.pop()
            if g == "!" and self._cut_allowed:
                continue
            if (self._cut_allowed and type(g) is tuple and len(g) == 3
                    and g[0] == "->"):
                stack.extend(reversed(list(zip(g[1:], _arg_spans(sp, 2)))))
                continue
            if type(g) is str and g in _REFUSED_CONTROL:
                raise LoweringRefused(
                    f"{_REFUSED_CONTROL[g]} is refused: {_CUT_FREE}", _top_span(sp))
            if type(g) is tuple and g and type(g[0]) is str:
                if g[0] in _REFUSED_CONTROL and len(g) == 3:
                    raise LoweringRefused(
                        f"{_REFUSED_CONTROL[g[0]]} is refused: {_CUT_FREE}",
                        _top_span(sp))
                # \+ and once/1 visible here are refused as in a body; a
                # forall/2 a file may define is left to the run-time refusal.
                key = (g[0], len(g) - 1)
                if (self._refuses_non_monotone(key)
                        and key not in DEFINABLE_SPECIAL_FORMS
                        and not self._imports(g[0])):
                    raise self._non_monotone_refusal(key, sp)
                if g[0] in (",", ";") and len(g) == 3 or g[0] == "\\+" and len(g) == 2:
                    stack.extend(reversed(
                        list(zip(g[1:], _arg_spans(sp, len(g) - 1)))))

    def _check_goal_name(self, name: str, sp) -> None:
        if name in _UNREPRESENTABLE_NAMES:
            raise LoweringRefused(_unrepresentable(name), _top_span(sp))
        if name.startswith(_DOLLAR):
            raise LoweringRefused(
                f"`{name}` is a reserved name: a `$`-prefixed predicate is "
                f"the engine's own", _top_span(sp))

    def _call(self, name: str, args: list, name_pos, pos) -> ast.expr:
        return _node(
            "Call",
            func=_node("LoadName", name=_const(name), position=_pos_expr(name_pos)),
            args=ast.List(elts=args, ctx=ast.Load()),
            kwargs=ast.List(elts=[], ctx=ast.Load()),
            position=_pos_expr(pos))


#: The library(re) goals whose static pattern's named groups bind the clause
#: variables they name (``clausal/logic/goal_expansion.py``), as the import
#: remap resolves them -- and as a qualified ``re:match(..)`` resolves its
#: module (``_qualified``).
_REGEX_AUTOBIND_GOALS = frozenset({"clausal.library.re.match",
                                   "clausal.library.re.search"})


def _regex_group_names(pattern: Any) -> set:
    """The named groups of a pattern literal (``"..."`` under any
    double_quotes mode but codes, or an atom); none for anything else or a
    pattern that does not compile."""
    if type(pattern) is tuple and len(pattern) == 2 and pattern[0] == "$chars":
        pattern = pattern[1]
    if type(pattern) is not str:
        return set()
    try:
        return set(re.compile(pattern).groupindex)
    except re.error:
        return set()


def _cut_inside(g: Any) -> bool:
    """True when *g* is ``!`` or holds one in a goal position reached
    through ``,``, ``;`` or ``->`` -- the constructs a cut is transparent
    to (ISO 7.8.4); a cut under any other goal (``\\+``, findall/3, a
    nested if_) is that goal's own."""
    stack = [g]                 # not recursion: a long body is that deep
    while stack:
        g = stack.pop()
        if g == "!":
            return True
        if type(g) is tuple and len(g) == 3 and g[0] in (",", ";", "->"):
            stack.append(g[2])
            stack.append(g[1])
    return False


def _var_inside_body(g: Any) -> bool:
    """True when a variable sits in a goal position of *g* reached through
    ISO body conversion's constructs (``,``, ``;``, ``->``: 7.6.2) -- not
    when *g* is itself the variable, and not under ``\\+`` or any other
    predicate: each converts its own argument when it runs (``\\+``'s
    through ``_meta_goal`` too, ISO 8.15.1)."""
    if not (type(g) is tuple and len(g) == 3 and g[0] in (",", ";", "->")):
        return False
    stack = [g[2], g[1]]        # not recursion: a long body is that deep
    while stack:
        t = stack.pop()
        if type(t) is VarRef:
            return True
        if type(t) is tuple and len(t) == 3 and t[0] in (",", ";", "->"):
            stack.append(t[2])
            stack.append(t[1])
    return False


def _thunk(expr: ast.expr, pos) -> ast.expr:
    """``$PyThunk(lambda: expr, [], _position=pos)``: the seam's
    ``_build_py_thunk_ast`` with no captured logic variables."""
    lam = ast.Lambda(args=ast.arguments(posonlyargs=[], args=[], vararg=None,
                                        kwonlyargs=[], kw_defaults=[],
                                        kwarg=None, defaults=[]),
                     body=expr)
    return ast.Call(func=_name(_DOLLAR + "PyThunk"),
                    args=[lam, ast.List(elts=[], ctx=ast.Load())],
                    keywords=[ast.keyword(arg="_position",
                                          value=_pos_expr(pos))])


def _show_cell(t) -> str:
    from clausal.tools.iso_l3_directives import _show  # noqa: PLC0415
    return _show(t)


def _embedded_class():
    from clausal.tools.iso_l3_directives import Embedded  # noqa: PLC0415
    return Embedded


def _builtin_libraries() -> frozenset:
    from clausal.tools.iso_l3_directives import _BUILTIN_LIBRARIES  # noqa: PLC0415
    return _BUILTIN_LIBRARIES


def _unrepresentable(name: str) -> str:
    return (f"`{name}` cannot name a predicate in Clausal (ISO allows it; the "
            f"engine reserves True/False/None): rename the predicate")


def _functor_span(sp, name: str, source: "str | None" = None):
    """The span of a goal's functor name when the goal is written in prefix
    form ``f(...)`` -- the source there starts with the name and a ``(`` --
    else the whole goal (an operator goal ``A == B`` starts with its left
    operand, which is not the name)."""
    top = _top_span(sp)
    if top is None:
        return None
    end = top[0] + len(name)
    if source is not None and source[top[0]:end + 1] == name + "(":
        return (top[0], end)
    return top


# ── clauses ──────────────────────────────────────────────────────────────────


#: The GOAL positions of the body's control constructs, by ``(name,
#: arity)``: the operands :meth:`_ClauseLowering.goal` lowers as goals (so a
#: variable there runs as ``call(X)``).  ``->`` and ``*->`` are refused by
#: the cut-free surface; they are listed so the source term could never
#: disagree with a lowering that admits them.  A meta-argument
#: (``findall(_, X, _)``, ``call(X)``) is NOT a body position: ISO 7.6.2
#: and Scryer keep the variable there as it is.
_BODY_GOAL_CONTROL: dict[tuple[str, int], tuple[int, ...]] = {
    (",", 2): (0, 1),
    (";", 2): (0, 1),
    ("->", 2): (0, 1),
    ("*->", 2): (0, 1),
    ("\\+", 1): (0,),
}


#: A right-nested run of one binary control construct at least this long is
#: built by ``$right_nested(F, [...])`` (``clausal.logic.cells.
#: right_nested``) over a flat list, not as nested tuple displays: the
#: generated AST stays shallow however long the body (``compile()`` refuses
#: an expression nested some thousands deep).  Shorter runs keep the nested
#: displays they always had.
_FLAT_CHAIN = 32


def _source_goal(lw: "_ClauseLowering", g: Any, sp) -> ast.expr:
    """A body goal lowered as DATA under ISO 7.6.2's body conversion: a
    variable at a goal position is ``call(X)`` -- the goal
    :meth:`_ClauseLowering.goal` compiles for it, and the term ISO and
    Scryer store (``p(X) :- X`` reads back as ``p(X) :- call(X)``).  Kept
    bare, ``X`` unified with ANY retract pattern, so ``retract((p(_) :-
    foo))`` deleted ``p(X) :- X``.  Every other subterm is :meth:`term`.

    The right operands of ``,``/``;``/``->``/``*->`` are walked in a loop
    (a body of 100k goals is a right-nested chain that deep); only a left
    operand, which the text must bracket, recurses."""
    # The right spine: (functor, lowered left operand), outermost first.
    # Operands are lowered in reading order, left before right, as the
    # nested displays evaluate them.
    spine: list = []
    while True:
        if type(g) is VarRef:
            last = ast.Tuple(elts=[_const("call"), lw.var(g)], ctx=ast.Load())
            break
        goal_args = (_BODY_GOAL_CONTROL.get((g[0], len(g) - 1))
                     if type(g) is tuple and g and type(g[0]) is str
                     else None)
        if goal_args is None:
            last = lw.term(g, sp)
            break
        spans = _arg_spans(sp, len(g) - 1)
        if goal_args == (0, 1):
            spine.append((g[0], _source_goal(lw, g[1], spans[0])))
            g, sp = g[2], spans[1]
            continue
        last = ast.Tuple(
            elts=[_const(g[0])]
            + [_source_goal(lw, a, s) if i in goal_args else lw.term(a, s)
               for i, (a, s) in enumerate(zip(g[1:], spans))],
            ctx=ast.Load())
        break
    out = last
    k = len(spine)
    while k:
        functor = spine[k - 1][0]
        j = k - 1
        while j and spine[j - 1][0] == functor:
            j -= 1
        run = [left for _, left in spine[j:k]]
        if len(run) + 1 >= _FLAT_CHAIN:
            out = ast.Call(func=_name(_DOLLAR + "right_nested"),
                           args=[_const(functor),
                                 ast.List(elts=run + [out], ctx=ast.Load())],
                           keywords=[])
        else:
            for left in reversed(run):
                out = ast.Tuple(elts=[_const(functor), left, out],
                                ctx=ast.Load())
        k = j
    return out


def _source_body_kw(lw: "_ClauseLowering", body: Any, body_sp) -> dict:
    """``Predicate`` keywords carrying the clause body AS READ, for
    ``clause/2`` / ``retract/1`` (ISO 8.8.1, 8.9.3): the body term lowered
    as DATA -- ``','``/2, ``;``, ``\\+``, ``M:G``, ``fail`` vs ``false``,
    grouping, all as written, a variable goal as ``call(X)``
    (:func:`_source_goal`) -- over the clause's own variables (every one
    is bound by the time this argument is evaluated: it comes after the
    head and the goal body).  The compiled clause never reads it.  A body
    that cannot be lowered as data has no source term (``source_rewritten``,
    so the clause fails closed); the singleton census is not touched."""
    saved = dict(lw.occurrences)
    try:
        src = _source_goal(lw, body, body_sp)
    except LoweringRefused:
        src = None
    finally:
        lw.occurrences.clear()
        lw.occurrences.update(saved)
    kw = {}
    if src is not None:
        kw["source_body"] = src
    if src is None or lw.reordered:
        kw["source_rewritten"] = _const(True)
    return kw


def _var_names_kw(lw: "_ClauseLowering") -> "ast.expr | None":
    """The ``Predicate.var_names`` keyword: ``{"YEAR": $v_YEAR, ...}``, each
    variable of the clause by its SOURCE name, for goal expansion (a regex
    named group binds the variable it names, and a ``Var`` has no name).
    Only variables this clause has already bound (walrus) are listed, so
    the dict, evaluated after the head and body, never reads a name left
    over from another clause.  Engine-made variables (a DCG state, ``$``
    in the name) are left out.  ``None`` when the clause has none."""
    names = sorted({lw._var_names[i] for i in lw._bound
                    if "$" not in lw._var_names.get(i, "$")})
    if not names:
        return None
    return ast.Dict(keys=[_const(n) for n in names],
                    values=[_name(lw.py_name(n)) for n in names])


def _strip_own_qualifier(head, head_sp, own: "str | None"):
    """``own:H`` (and ``own:own:H``) -> ``H`` with its span subtree, when
    *own* is the file's module/2 name: Scryer adds such a clause to the
    module named, which here is this one.  Any other head comes back as it
    is."""
    while (own is not None and type(head) is tuple and len(head) == 3
           and head[0] == ":" and type(head[1]) is str and head[1] == own):
        head = head[2]
        head_sp = _arg_spans(head_sp, 2)[1]
    return head, head_sp


def _refuse_qualified_head(head, whole_span):
    """Refuse the clause head ``M:H`` left once the file's own qualifier is
    stripped (operator ruling 2026-11-03).  In Scryer's order:

    - ``M`` a variable or not an atom (``M:foo(1).``, ``7:foo(1).``):
      Scryer's ``permission_error(modify, static_procedure, (:)/2)``;
    - ``H`` an ISO built-in (``b:atom(1).``): refused as ``H`` itself is
      (7.5.1);
    - any other module: Scryer adds the clause to that module; here one
      file is one module, and nothing adds clauses to another at load.
    """
    inner, m = head, head[1]
    while type(inner) is tuple and len(inner) == 3 and inner[0] == ":":
        if type(inner[1]) is not str:
            raise LoweringRefused(
                "a clause head is module-qualified with a variable or a "
                "non-atom (ISO permission_error(modify, static_procedure, "
                "(:)/2))", whole_span)
        inner = inner[2]
    q_name = inner if type(inner) is str else (
        inner[0] if type(inner) is tuple and inner
        and type(inner[0]) is str else None)
    q_arity = len(inner) - 1 if type(inner) is tuple else 0
    if q_name is not None and is_iso_builtin(q_name, q_arity):
        raise LoweringRefused(
            static_procedure_refusal(q_name, q_arity), whole_span)
    shown = f"{q_name}/{q_arity}" if q_name is not None else _show_cell(inner)
    raise LoweringRefused(
        f"{m}:{shown} -- a clause for another module is not supported: a "
        f"file defines the predicates of its own module only (qualify a "
        f"head with the module/2 name, or with user in a file without "
        f"module/2, or leave it unqualified)", whole_span)


def _own_head_item(it, own: "str | None"):
    """A reader ``Clause`` item with an ``own:`` qualifier stripped from its
    head (:func:`_strip_own_qualifier`), so the procedure bookkeeping keys
    it by H; the item itself when there is none to strip."""
    term = it.term
    rule = type(term) is tuple and len(term) == 3 and term[0] == ":-"
    head, head_sp = (term[1], _arg_spans(it.spans, 2)[0]) if rule \
        else (term, it.spans)
    new_head, new_sp = _strip_own_qualifier(head, head_sp, own)
    if new_head is head:
        return it
    if not rule:
        return _Item(new_head, new_sp, it.var_names)
    spans = it.spans
    if type(spans) is tuple and len(spans) == 3 and not _is_leaf_span(spans):
        spans = (spans[0], new_sp, spans[2])
    return _Item((":-", new_head, term[2]), spans, it.var_names)


def lower_clause(term: Any, spans=None, var_names=None,
                 positions: "_Positions | None" = None,
                 singletons: "list | None" = None, ctx=None,
                 values_global: "str | None" = None) -> list[ast.stmt]:
    """A clause term (a fact, or ``(H :- B)``) -> ``[$declare_head(...),
    $define_predicate(...)]``.

    *values_global*: the clause was built at load, not read (a
    ``term_expansion/4`` answer): its VarRefs index the run-time variables
    held in that global list (:class:`_ClauseLowering`).

    The declaration is the ``$declare_head`` statement the seam rewriter
    emits for a predicate name (``term_rewriting._make_predicate_decl_ast``),
    and the head is built through ``$head`` exactly as the rewriter builds it.
    *singletons*, when given, receives ``(name, span)`` for each named
    variable that occurs once (a ``_``-prefixed name is exempt: D19)."""
    positions = positions or _Positions(None)
    var_names = var_names or {}
    whole_span = _top_span(spans)
    if type(term) is tuple and len(term) == 3 and term[0] == ":-":
        head, body = term[1], term[2]
        head_sp, body_sp = _arg_spans(spans, 2)
    else:
        head, body = term, None
        head_sp, body_sp = spans, None

    if type(head) is VarRef:
        raise LoweringRefused(
            "a clause head is a variable (ISO instantiation_error)", whole_span)
    # ``own:H`` (the file's own module/2 name, or ``user`` in a file with
    # no module/2): a clause of H here, as in Scryer (operator ruling
    # 2026-11-03).
    head, head_sp = _strip_own_qualifier(
        head, head_sp, ctx.local_module if ctx is not None else None)
    if type(head) is tuple and len(head) == 3 and head[0] == ":":
        _refuse_qualified_head(head, whole_span)
    if _is_nil(head):
        name, args = _NIL_NAME, ()
    elif type(head) is str:
        name, args = head, ()
    elif type(head) is tuple and head and type(head[0]) is str \
            and head[0] != "$chars":
        name, args = head[0], head[1:]
    else:
        raise LoweringRefused(
            f"a clause head is not callable: {head!r} (ISO type_error(callable))",
            whole_span)
    if name in _UNREPRESENTABLE_NAMES:
        raise LoweringRefused(_unrepresentable(name), whole_span)
    if name.startswith(_DOLLAR):
        raise LoweringRefused(
            f"`{name}` is a reserved name: a `$`-prefixed predicate is the "
            f"engine's own", whole_span)
    if name == ":-" and len(args) in (1, 2):
        # A clause or a directive as a head: Scryer's permission error.
        # ``(:-)/0`` (``:- .``) is an ordinary atom head, as in Scryer and
        # as ``assertz((:-))`` (operator ruling 2026-11-03).
        raise LoweringRefused(
            f"cannot define (:-)/{len(args)} (ISO permission_error(modify, "
            f"static_procedure, (:-)/{len(args)}))", whole_span)
    if name in (",", ";", "->", "*->", "!", "\\+", "call") \
            or (name in ("true", "fail", "false") and not args):
        raise LoweringRefused(
            f"cannot define the control construct {name}/{len(args)} (ISO "
            f"permission_error(modify, static_procedure, {name}/{len(args)}))",
            whole_span)
    if is_iso_builtin(name, len(args)):
        # ISO 7.5.1: a built-in predicate is static, and a Prolog text that
        # defines one is refused (Scryer: from load/1, the whole file).  A
        # library predicate (append/3, length/2 ...) is no ISO built-in and
        # stays the file's to define (clausal/tools/iso_builtins.py).
        raise LoweringRefused(
            static_procedure_refusal(name, len(args)), whole_span)

    lw = _ClauseLowering(var_names, positions, ctx, values_global=values_global)
    fields = tuple(f"arg_{i}" for i in range(len(args)))
    decl = ast.Expr(value=ast.Call(
        func=_name(_DOLLAR + "declare_head"),
        args=[_const(name), ast.Tuple(elts=[_const(f) for f in fields],
                                      ctx=ast.Load())],
        keywords=[]))
    head_ast = ast.Call(
        func=_name(_DOLLAR + "head"),
        args=[_name(name)],
        keywords=[ast.keyword(arg=f, value=lw.term(a, s))
                  for f, a, s in zip(fields, args, _arg_spans(head_sp, len(args)))])
    body_ast = _const(True) if body is None else lw.goal(body, body_sp)
    pred_kw = {}
    if body is not None:
        pred_kw = _source_body_kw(lw, body, body_sp)
        names = _var_names_kw(lw)
        if names is not None:
            pred_kw["var_names"] = names
    define = ast.Expr(value=ast.Call(
        func=_name(_DOLLAR + "define_predicate"),
        args=[_node("Predicate", head=head_ast, body=body_ast,
                    position=_pos_expr(positions.of(whole_span)),
                    **pred_kw),
              _name(_DOLLAR + "module")],
        keywords=[]))
    if singletons is not None:
        for vname, count in lw.occurrences.items():
            if (count == 1 and not vname.startswith("_")
                    and vname not in lw.regex_group_names):
                singletons.append((vname, whole_span))
    return [decl, define]


# ── DCG rules (ISO 7.14; Scryer's library(dcgs)) ────────────────────────────
#
# A grammar rule is TRANSLATED to the clause ISO 7.14 / Scryer's
# ``dcg_rule/2`` gives, as a reader term (functor-first tuples, VarRefs),
# and that clause is lowered by ``lower_clause`` like any written clause --
# so a DCG rule reaches the engine through the same clause lowering, and
# ``phrase/2,3`` call it as they call a seam ``>>`` rule: a nonterminal
# ``name//N`` is the procedure ``name/(N+2)``, the two states last
# (``dcg._DCG_ARITY_NOTE``).
#
# The translation is Scryer's ``dcg_body/4``, clause for clause:
#
#   Var              phrase(Var, S0, S)
#   [] / ""          S0 = S
#   [T1, ..., Tn]    S0 = [T1, ..., Tn | S]
#   "..."            a terminal list under double_quotes chars/codes; the
#                    nonterminal of that name under double_quotes atom
#   (A, B)           A(S0, S1), B(S1, S)
#   (A ; B), (A|B)   A(S0, S) ; B(S0, S)
#   {G}              G, S0 = S
#   call(G, A...)    call(G, A..., S0, S)          (call//N)
#   M:NT             M:NT(..., S0, S)
#   NT(A...)         NT(A..., S0, S)
#   H, PB --> B      H(S0, S) :- B(S0, S1), S = PB ++ S1    (pushback)
#
# Clausal is cut-free: ``!`` and ``->``/``*->`` are translated as Scryer
# translates them (``!, S0 = S``; ``If -> Then``), and the clause lowering
# refuses them with its clause-body refusal, word for word.  ``{!}`` is the
# cut ``!, S0 = S`` in
# the rule's own clause -- not the call-local cut a WHOLE phrase body
# ``{!}`` is (``dcg._is_whole_body_cut``) -- so it is refused too: its G is
# lowered as any clause goal.  ``\+`` follows Scryer: ISO leaves it
# implementation defined and Scryer refuses it,
# representation_error(dcg_body).

#: The name the translation gives its state variables: a ``$`` keeps them
#: apart from every ISO variable name; the ``_`` lead exempts them from the
#: singleton lint.
_DCG_STATE = "_S$"


def _max_var_id(t: Any) -> int:
    top = -1
    stack = [t]
    while stack:
        t = stack.pop()
        if type(t) is VarRef:
            top = max(top, t.i)
        elif type(t) in (tuple, list):
            stack.extend(t)
    return top


def _dcg_refused(msg: str, sp) -> LoweringRefused:
    return LoweringRefused(f"grammar rule: {msg}", _top_span(sp))


class _DcgTranslation:
    """One grammar rule -> its clause term, span tree and variable names."""

    def __init__(self, term: Any, var_names: dict, ctx):
        self._ctx = ctx
        self._next = _max_var_id(term) + 1
        self.var_names = dict(var_names)

    def fresh(self) -> VarRef:
        ref = VarRef(self._next)
        self.var_names[ref.i] = f"{_DCG_STATE}{ref.i}"
        self._next += 1
        return ref

    # ── the rule ──

    def rule(self, term: Any, spans) -> tuple:
        lhs, rhs = term[1], term[2]
        l_sp, r_sp = _arg_spans(spans, 2)
        pushback = pb_sp = None
        if type(lhs) is tuple and len(lhs) == 3 and lhs[0] == ",":
            (lhs, pushback), (l_sp, pb_sp) = lhs[1:], _arg_spans(l_sp, 2)
        if type(lhs) is VarRef:
            raise _dcg_refused("the head is a variable (ISO "
                               "instantiation_error)", l_sp or spans)
        if type(lhs) is list and not lhs:
            # ``[] --> ...``: ``[]`` is an atom (ISO 6.3.5, D70), so the head
            # is the nonterminal ``[]//0``, the procedure ``[]/2`` -- keyed
            # by the spelling "[]", as a clause head ``[]`` is.  Only the
            # HEAD: as a body or phrase/2's first argument ``[]`` is still
            # the empty terminal list (Scryer agrees).
            lhs = "[]"
        # ``own:g --> ...``: a rule of g//N here, as a clause's ``own:H``.
        lhs, l_sp = _strip_own_qualifier(
            lhs, l_sp, getattr(self._ctx, "local_module", None))
        if (type(lhs) is tuple and len(lhs) == 3 and lhs[0] == ":") or not (
                type(lhs) is str or (type(lhs) is tuple and lhs
                                     and type(lhs[0]) is str
                                     and lhs[0] != "$chars")):
            raise _dcg_refused(
                f"the head {_show_cell(lhs)} is not a nonterminal (ISO "
                f"type_error(callable)); a module-qualified head is not "
                f"supported", l_sp or spans)
        s0, s = self.fresh(), self.fresh()
        head, head_sp = self._nonterminal(lhs, l_sp, s0, s)
        if pushback is None:
            body, body_sp = self.body(rhs, r_sp, s0, s)
        else:
            s1 = self.fresh()
            b1, b1_sp = self.body(rhs, r_sp, s0, s1)
            items = self._terminals(pushback, pb_sp, "the pushback list")
            if items is None:
                raise _dcg_refused(
                    f"the pushback {_show_cell(pushback)} is not a list of "
                    f"terminals", pb_sp or spans)
            top = _top_span(pb_sp)
            body = (",", b1, ("=", s, _cons_onto(items, s1)))
            body_sp = (_top_span(spans), b1_sp, (top, None, None))
        return (":-", head, body), (_top_span(spans), head_sp, body_sp)

    # ── the body (Scryer's dcg_body/4) ──

    def body(self, b: Any, sp, s0: VarRef, s: VarRef) -> tuple:
        """The translated body and its span tree.  The translation is
        recursive in form (:meth:`_body`) and run by ``drive``, so a
        grammar body of 100k nonterminals -- a ','/2 chain that deep --
        does not hit Python's recursion limit; the state variables are
        numbered in the same order."""
        return drive(self._body(b, sp, s0, s))

    def _body(self, b: Any, sp, s0: VarRef, s: VarRef):
        """A generator (see :meth:`body`): ``yield self._body(...)`` is the
        recursive call."""
        top = _top_span(sp)
        if type(b) is VarRef:
            return ("phrase", b, s0, s), (top, sp, None, None)
        items = self._terminals(b, sp, "a terminal list")
        if items is not None:
            if not items:
                return ("=", s0, s), (top, None, None)
            return ("=", s0, _cons_onto(items, s)), (top, None, None)
        if type(b) is str and b == "!":
            # ``!, S0 = S``: the clause lowering lowers the cut on the
            # ``.pl`` surface and refuses it on every other one.
            return (",", b, ("=", s0, s)), (top, sp, (top, None, None))
        if type(b) is tuple and b and type(b[0]) is str:
            name, n = b[0], len(b) - 1
            if name in ("->", "*->") and n == 2:
                # ``(If -> Then)`` translated as Scryer does; the clause
                # lowering lowers ``->`` on the ``.pl`` surface and refuses
                # it (and ``*->`` everywhere), alone or as a `;` condition.
                a_sp, b_sp = _arg_spans(sp, 2)
                mid = self.fresh()
                g1, g1_sp = yield self._body(b[1], a_sp, s0, mid)
                g2, g2_sp = yield self._body(b[2], b_sp, mid, s)
                return (name, g1, g2), (top, g1_sp, g2_sp)
            if name == "," and n == 2:
                a_sp, b_sp = _arg_spans(sp, 2)
                mid = self.fresh()
                g1, g1_sp = yield self._body(b[1], a_sp, s0, mid)
                g2, g2_sp = yield self._body(b[2], b_sp, mid, s)
                return (",", g1, g2), (top, g1_sp, g2_sp)
            if name in (";", "|") and n == 2:
                a_sp, b_sp = _arg_spans(sp, 2)
                g1, g1_sp = yield self._body(b[1], a_sp, s0, s)
                g2, g2_sp = yield self._body(b[2], b_sp, s0, s)
                return (";", g1, g2), (top, g1_sp, g2_sp)
            if name == "\\+" and n == 1:
                raise _dcg_refused(
                    f"`\\+` in a grammar body is refused, as Scryer refuses "
                    f"it (ISO 7.14 leaves it implementation defined; "
                    f"representation_error(dcg_body)): culprit "
                    f"{_show_cell(b)}. Negate a goal inside {{...}}, or "
                    f"name the lookahead as a nonterminal of its own", sp)
            if name == "{}" and n == 1:
                g_sp = _arg_spans(sp, 1)[0]
                return ((",", b[1], ("=", s0, s)),
                        (top, g_sp, (top, None, None)))
            if name == ":" and n == 2:
                m_sp, nt_sp = _arg_spans(sp, 2)
                nt = b[2]
                if not (type(nt) is str or (type(nt) is tuple and nt
                                            and type(nt[0]) is str)) \
                        or _is_dcg_construct(nt):
                    raise _dcg_refused(
                        f"{_show_cell(b)}: a module-qualified grammar body "
                        f"must be a nonterminal", sp)
                g, g_sp = self._nonterminal(nt, nt_sp, s0, s)
                return (":", b[1], g), (top, m_sp, g_sp)
        if type(b) is tuple and len(b) == 2 and b[0] == "$chars":
            # ``"abc"`` under double_quotes atom: the atom names the
            # nonterminal abc//0 (``_terminals`` answered None).
            return (b[1], s0, s), (top, None, None)
        if type(b) is str or (type(b) is tuple and b and type(b[0]) is str):
            return self._nonterminal(b, sp, s0, s)
        # A number (or other non-callable): the clause body holds it as
        # written, and the clause lowering refuses it -- ISO
        # type_error(callable), as Scryer's dcg_non_terminal leaves it.
        return b, sp

    def _nonterminal(self, nt: Any, sp, s0: VarRef, s: VarRef) -> tuple:
        top = _top_span(sp)
        if type(nt) is str:
            return (nt, s0, s), (top, None, None)
        n = len(nt) - 1
        return ((*nt, s0, s), (top, *_arg_spans(sp, n), None, None))

    def _terminals(self, t: Any, sp, what: str) -> "list | None":
        """The terminals a list (or ``"..."``) body denotes; None for any
        other body.  A partial or improper list is refused (Scryer:
        must_be(list, ...) at expansion)."""
        if type(t) is str:
            return [] if t == "[]" else None
        if type(t) is list:
            return list(t)
        if type(t) is tuple and len(t) == 2 and t[0] == "$chars" \
                and type(t[1]) is str:
            mode = self._ctx.note_literal() if self._ctx is not None \
                else "chars"
            if mode == "atom":
                return None             # the nonterminal of that name
            if mode == "codes":
                return [ord(c) for c in t[1]]
            return list(t[1])
        if type(t) is tuple and len(t) == 3 and t[0] == ".":
            items = []
            while type(t) is tuple and len(t) == 3 and t[0] == ".":
                items.append(t[1])
                t = t[2]
            if type(t) is list:
                return items + t
            if type(t) is str and t == "[]":
                return items
            if type(t) is VarRef:
                raise _dcg_refused(
                    f"{what} ends in a variable: a partial list is no "
                    f"terminal list (ISO instantiation_error, as Scryer's "
                    f"must_be(list, ...))", sp)
            raise _dcg_refused(
                f"{what} ends in {_show_cell(t)}: an improper list is no "
                f"terminal list (ISO type_error(list, ...))", sp)
        return None


def _is_dcg_construct(t: Any) -> bool:
    """A grammar-body control construct (Scryer's ``dcg_constr/1``)."""
    if type(t) is str:
        return t in ("[]", "!")
    if type(t) is list:
        return True
    if type(t) is tuple and t and type(t[0]) is str:
        n = len(t) - 1
        return ((t[0] in (",", ";", "|", "->", "*->") and n == 2)
                or (t[0] in ("{}", "\\+") and n == 1)
                or t[0] in (".", "$chars"))
    return False


def _cons_onto(items: list, tail: Any) -> Any:
    out = tail
    for x in reversed(items):
        out = (".", x, out)
    return out


def translate_dcg_rule(term: Any, spans=None, var_names=None,
                       ctx=None) -> tuple:
    """A grammar rule ``('-->', H, B)`` -> ``(clause, spans, var_names)``:
    the clause ISO 7.14 / Scryer's library(dcgs) translates it to (see the
    table above), ready for :func:`lower_clause`.  Raises
    :class:`LoweringRefused` for what the translation refuses."""
    tr = _DcgTranslation(term, var_names or {}, ctx)
    clause, clause_spans = tr.rule(term, spans)
    return clause, clause_spans, tr.var_names


def lower_fact(term: Any, span=None) -> list[ast.stmt]:
    """P1's entry point, kept: a fact (or clause) term with no source map."""
    return lower_clause(term, span)


def lower_arg(t: Any, span=None) -> ast.expr:
    """One ISO data term -> the AST that builds it (variables fresh per call)."""
    return _ClauseLowering({}, _Positions(None)).term(t, span)


# ── modules ──────────────────────────────────────────────────────────────────


from clausal.tools.quads import is_answer_description, is_labelled_query  # noqa: E402


def _warn_if_directive(item, filename: str, line: "int | None") -> None:
    """A skipped query that is a directive's goal (``?- dynamic(f/1).``):
    DEC-10 Prolog ran those, this loader does not."""
    from clausal.tools.quads import directive_lookalike  # noqa: PLC0415
    term = item.term
    if is_labelled_query(item):
        term = term[2]
    name = directive_lookalike(term)
    if name:
        import warnings  # noqa: PLC0415
        from clausal.lint_warnings import ClausalLintWarning  # noqa: PLC0415
        advice = ("initialization/1 is refused in this loader"
                  if name == "initialization" else
                  f"write `:- {name}(...)` for a directive")
        warnings.warn_explicit(
            f"?- {name}(...) is a query, skipped (a quad), not run as a "
            f"directive; {advice}",
            ClausalLintWarning, filename, line or 1)


def _item_span(it):
    span = getattr(it, "span", None)
    if span is not None:
        return span
    return _top_span(getattr(it, "spans", None))


class Lowered:
    """One ``.pl`` file lowered: the transformed ``tree``, its ``stats``
    (read/lowered/refused plus ``directives``), the ``singletons`` census,
    the ``module_items`` the seam's directive handlers produced, and the
    directive ``context`` (for its D11 warning)."""

    __slots__ = ("tree", "stats", "singletons", "module_items", "context")

    def __init__(self, tree, stats, singletons, module_items, context):
        self.tree = tree
        self.stats = stats
        self.singletons = singletons
        self.module_items = module_items
        self.context = context


def lower_items(items, *, strict: bool = True, source: "str | None" = None,
                filename: "str | None" = None,
                singletons: "list | None" = None,
                op_table=None, directives_only: bool = False,
                source_path: "str | None" = None,
                module_name: "str | None" = None,
                surface: "str | None" = None,
                _lowered: "list | None" = None) -> tuple[ast.Module, dict]:
    """ReaderItems -> (ast.Module, stats).  Stats carry the DENOMINATOR (plan
    §8.4): a shrinking population must be visible, not silent.

    *items* may be a lazy iterable: a directive is lowered BEFORE the next
    item is read, so an ``op/3`` it applies to *op_table* (the reader's own
    table) governs the items after it, as in Scryer.

    *strict* (the default) raises when any item cannot be lowered -- an
    unknown or refused directive, a refused control construct or grammar
    body, or a reader ``SyntaxIssue`` -- so a module never imports with a
    clause missing.  It lowers the whole file first and raises them all,
    in source order (operator ruling 2026-11-02): one refusal is a
    :class:`LoweringRefused`, several a :class:`LoweringRefusedMany`.
    ``strict=False`` is the explicit counting mode for tooling that surveys
    many files: it skips and counts every refusal in ``stats``.

    *directives_only* (the loader's cache-hit path) lowers the directives
    alone -- their module items are what that path needs -- and counts each
    clause as ``skipped``.

    *source* (the ``.pl`` text the items were read from) turns spans into
    seam positions and every refusal message into a ``file:line`` one.

    *source_path* and *module_name* (the file's full path and the dotted
    name it is imported as; the loader passes both) let a ``use_module``
    path resolve against the importing file's own directory first, as
    Scryer does; without them only the dotted reading on ``sys.path``
    is available.

    *surface* (``clausal.end_module.surface_of``'s name for the file's
    surface; default: from *source_path* or *filename*, else ``pl``)
    decides whether a module file must end with ``end_module/1`` when no
    setting says otherwise.  end_module itself is checked whatever the
    surface: the last item, naming the open module."""
    from clausal.end_module import EndModuleError, surface_of  # noqa: PLC0415
    from clausal.tools.iso_l3_directives import (  # noqa: PLC0415
        DirectiveContext, DirectiveRefused, Uses, prescan_constructors)
    if surface is None:
        surface = surface_of(source_path or filename or "") or "pl"
    positions = _Positions(source)
    where_file = filename or "<.pl>"
    ctx = DirectiveContext(source=source, filename=where_file,
                           positions=positions, op_table=op_table,
                           source_path=source_path, module_name=module_name,
                           surface=surface)
    if source is not None:
        ctx.prescanned = prescan_constructors(source)
    uses = Uses()
    body: list[ast.stmt] = []
    stats = {"read": 0, "lowered": 0, "refused": 0, "skipped": 0,
             "directives": 0, "refusals": []}

    def where(span) -> str:
        line = positions.line(span) if span is not None else None
        if line is not None:
            return f"{where_file}:{line}: "
        return f"at {span}: " if span else ""

    errors: list = []   # strict: every refusal, raised after the last item

    def refuse(msg: str, span, *, term=None, position=None,
               cause=None) -> None:
        if strict:
            errors.append(LoweringRefused(where(span) + msg, span, term=term,
                                          position=position, cause=cause))
        stats["refused"] += 1
        stats["refusals"].append(where(span) + msg)

    try:
        mod = _lower_all(items, refuse, ctx, uses, body, stats, source,
                         positions, singletons, surface, where_file,
                         directives_only)
    except TermTooDeep as e:
        # The reader gave up on an item (bracketed nesting too deep): the
        # items stop there; reported with the refusals before it.
        if not strict:
            raise
        errors.append(LoweringRefused(where(e.span) + str(e), e.span))
    except Exception as e:
        # A crash after a refusal is most likely its consequence (a
        # compiler's cascade): report what was found, the crash last.
        if not errors:
            raise
        errors.append(e if isinstance(e, LoweringRefused) else LoweringRefused(
            f"{where_file}: lowering stopped after the errors above: "
            f"{type(e).__name__}: {e}"))
    if errors:
        if len(errors) == 1:
            raise errors[0]
        # Source order: an end-of-file check (no line) after the items.
        inf = float("inf")
        errors.sort(key=lambda e: (positions.line(e.span)
                                   if e.span is not None else None) or inf)
        raise LoweringRefusedMany(errors)
    if _lowered is not None:
        _lowered.append(ctx)
    return mod, stats


def _lower_all(items, refuse, ctx, uses, body, stats, source, positions,
               singletons, surface, where_file, directives_only):
    """:func:`lower_items`' loop and end-of-file checks; -> the module."""
    from clausal.end_module import EndModuleError  # noqa: PLC0415
    from clausal.tools.iso_l3_directives import DirectiveRefused  # noqa: PLC0415

    defined: set = set()    # (name, arity) of each procedure defined here
    heads: dict = {}        # predicate name -> its first clause's span
    after_query = False     # a quad's query was the last item (tools/quads.py)
    for it in items:
        stats["read"] += 1
        kind = type(it).__name__
        span = _item_span(it)
        # A quad: ``?- Query.`` and the answer descriptions that follow it
        # are documentation (Neumerkel; Trealla #1063), not clauses.
        # (Not counted in ``read``, which is the denominator of program items.)
        if kind == "Query" or is_labelled_query(it):
            try:                # still an item: nothing may follow end_module/1
                ctx.end_module.item(_item_shown(kind, it.term))
            except EndModuleError as e:
                refuse(str(e), span)
                continue
            after_query = True
            stats["read"] -= 1
            stats["quads"] = stats.get("quads", 0) + 1
            _warn_if_directive(it, where_file, positions.line(span))
            continue
        if (after_query and kind == "Clause"
                and is_answer_description(it.term)):
            try:
                # Rendered only when it is refused: showing a clause of
                # 100k goals for every item is wasted work.
                if ctx.end_module.ended is not None:
                    ctx.end_module.item(_item_shown(kind, it.term))
            except EndModuleError as e:
                refuse(str(e), span)
                continue
            stats["read"] -= 1
            continue
        after_query = False
        if kind == "SyntaxIssue":
            position = (it.line, it.column) if it.line else None
            refuse(_syntax_issue_message(it, source), span,
                   term=it.error_term(), position=position)
            continue
        if not (kind == "Directive" and _is_end_module(it.term)):
            # end_module/1 is the file's last item (ISO 13211-2): nothing
            # but comments may follow it.
            try:
                # Rendered only when it is refused: showing a clause of
                # 100k goals for every item is wasted work.
                if ctx.end_module.ended is not None:
                    ctx.end_module.item(_item_shown(kind, it.term))
            except EndModuleError as e:
                refuse(str(e), span)
                continue
        if kind == "Directive":
            ctx.item_var_names = it.var_names or {}
            try:
                lowered = ctx.lower(it.term, it.spans, span)
            except DirectiveRefused as e:
                refuse(f"directive: {e}", e.span or span)
                continue
            except SyntaxError as e:
                # A module the directive loads (a use_module target's
                # package, to read its module/2 list) failed to load: its
                # errors, collected like this file's own.
                refuse(f"directive: a module it loads failed: "
                       f"{e.msg.splitlines()[0]}", span, cause=e)
                continue
            body.extend(lowered)
            stats["lowered"] += 1
            stats["directives"] += 1
            continue
        if kind == "DCGRule":
            # A grammar rule is the clause it translates to (ISO 7.14):
            # from here on it is lowered, counted and censused as one.
            try:
                it = _Item(*translate_dcg_rule(it.term, it.spans,
                                               it.var_names, ctx))
            except LoweringRefused as e:
                refuse(str(e), e.span or span)
                continue
            except RecursionError:
                refuse(_TOO_DEEP.format(what="grammar rule"), span)
                continue
            kind = "Clause"
        if kind != "Clause":
            # Every kind the reader gives is handled above; a new one is
            # refused, not half-handled (assert would vanish under -O).
            refuse(f"{kind} is not lowered", span)
            continue
        it = _own_head_item(it, ctx.local_module)
        defined.add(_head_indicator(it.term))
        uses.reif = ctx.reif
        try:
            uses.clause(it.term)
        except RecursionError:
            refuse(_TOO_DEEP.format(what="clause"), span)
            continue
        if directives_only:
            # The clause is not lowered, but the double_quotes modes its
            # literals were read under are module-item facts (the cross-mode
            # lint): note them as the full lowering would.
            if _has_chars(it.term):
                ctx.note_literal()
            stats["skipped"] += 1
            continue
        try:
            lowered = lower_clause(it.term, it.spans, it.var_names, positions,
                                   singletons, ctx)
        except LoweringRefused as e:
            refuse(str(e), e.span or span)
            continue
        except RecursionError:
            refuse(_TOO_DEEP.format(what="clause"), span)
            continue
        body.extend(lowered)
        stats["lowered"] += 1
        heads.setdefault(_head_name(it.term), span)
    try:
        ctx.end_module.finish(ctx.own_module, surface, where_file)
    except EndModuleError as e:
        refuse(str(e), None)
    try:
        ctx.drop_shadowed_overrides(defined)
    except DirectiveRefused as e:
        refuse(str(e), None)
    clash = _constant_clash(ctx, heads)
    if clash is not None:
        refuse(*clash)
    if ctx.dead_stmts or ctx.dropped_keys:
        body = _drop_removed_imports(body, ctx, refuse)
    if ctx.own_form_args:
        _settle_own_forms(body, ctx, defined, refuse)
    try:
        body.extend(ctx.auto_declare(uses))
    except DirectiveRefused as e:
        refuse(str(e), e.span)
    stats["transition_constructs"] = dict(uses.transition)
    stats["auto_declared"] = {
        "atoms": len(ctx.auto_atoms),
        "functors": len({n for n, _a in ctx.auto_functors}),
        "functor_arities": len(ctx.auto_functors)}
    mod = ast.Module(body=body, type_ignores=[])
    fix_missing_locations(mod)      # not recursive: an AST can be deep
    return mod


class _Item:
    """A translated grammar rule, shaped as the reader's ``Clause``."""

    __slots__ = ("term", "spans", "var_names")

    def __init__(self, term, spans, var_names):
        self.term = term
        self.spans = spans
        self.var_names = var_names


#: The refusal of an item whose lowering ran out of Python's recursion
#: limit.  Conjunctions, disjunctions, lists and operator chains of any
#: length lower without recursion; what still recurses is nesting the text
#: brackets (``f(f(...))``, ``((...))``) and an if-then-else chain
#: (``C1 -> T1 ; C2 -> T2 ; ...``), whose else branch nests the next one.
#: ISO's term for it is ``resource_error(stack)`` (7.12.2 h), as for every
#: RecursionError (``clausal.logic.exceptions``).
_TOO_DEEP = ("the {what} nests too deep to compile: Python's recursion "
             "limit was reached lowering it -- resource_error(stack). A "
             "conjunction or disjunction of any length is fine; deep "
             "bracketed nesting and long if-then-else chains are not")


def _is_end_module(term) -> bool:
    return type(term) is tuple and len(term) == 2 and term[0] == "end_module"


def _item_shown(kind: str, term) -> str:
    if kind == "Directive":
        return f"the directive :- {_show_cell(term)}"
    if kind == "Clause":
        return f"the clause {_show_cell(term)}"
    return f"a {kind}"


def _head_indicator(term) -> "tuple | None":
    """``(name, arity)`` of the procedure a clause term defines (None when
    it has none)."""
    if type(term) is tuple and len(term) == 3 and term[0] == ":-":
        term = term[1]
    if type(term) is str:
        return term, 0
    if type(term) is tuple and term and type(term[0]) is str:
        return term[0], len(term) - 1
    return None


def _head_name(term) -> "str | None":
    if type(term) is tuple and len(term) == 3 and term[0] in (":-", "-->"):
        term = term[1]
    if type(term) is str:
        return term
    if type(term) is tuple and term and type(term[0]) is str:
        return term[0]
    return None


def _constant_clash(ctx, heads: dict):
    """The seam's ``_check_constant_name_is_free``, for ``.pl``: a constant
    declaration writes a module global, so a predicate (or an imported
    name) of the same spelling would be overwritten by the value.  Checked
    once the whole file is lowered, as the seam checks it.  -> (message,
    span) or None."""
    t = getattr(ctx, "_t", None)
    if t is None or not t._constants:
        return None
    taken = {n: ("a predicate defined in this file", s)
             for n, s in heads.items() if n is not None}
    for n, s in ctx.table_heads.items():
        taken.setdefault(n, ("a predicate a constants table defines", s))
    for n in t._imported_functors:
        # No clause to point at: name the constant's own declaration.
        taken.setdefault(n, ("an imported name", ctx.constant_spans.get(n)))
    clashes = sorted(n for n in t._constants if n in taken)
    if not clashes:
        return None
    first = clashes[0]
    what, span = taken[first]
    return (f"constant `{first}` is already bound by {what}: a constant "
            f"declaration writes a module global, so the predicate would be "
            f"overwritten by the value. Rename the constant (an ATOM of the "
            f"same spelling is fine)", span)


def _drop_removed_imports(body: list, ctx, refuse=None) -> list:
    """``use_module(M, [])`` (D27): drop M's import statements, and re-spell
    every goal lowered through a dropped import (``$LoadName('m.p')``) as
    the plain local name, which no longer resolves -- Scryer's
    existence_error when it is called.  A goal whose plain name is a special
    form gets the arguments that special form lowers (*refuse* reports one
    that could not be lowered so)."""
    body = [ctx.load_only.get(id(s), s) for s in body
            if id(s) not in ctx.dead_stmts or id(s) in ctx.load_only]
    # The goals first, while their names are still the dotted keys.
    for node in list(ast.walk(ast.Module(body=body, type_ignores=[]))):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id == _DOLLAR + "Call"):
            _restore_special_form_args(node, ctx, refuse)
    for node in ast.walk(ast.Module(body=body, type_ignores=[])):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id == _DOLLAR + "LoadName"):
            for kw in node.keywords:
                if (kw.arg == "name" and isinstance(kw.value, ast.Constant)
                        and kw.value.value in ctx.dropped_keys):
                    kw.value = _const(kw.value.value.rsplit(".", 1)[1])
    return body


def _settle_own_forms(body: list, ctx, defined: set, refuse) -> None:
    """Choose, for each goal of a special form a file may define
    (``_ClauseLowering._own_form_args``), between its two lowerings, now
    that the file's procedures are known: *defined* (every clause and
    grammar-rule head, ``own:`` qualifier stripped) and its ``dynamic/1``
    names.  A name the file defines is that definition, as in Scryer: its
    arguments as written.  Otherwise it is the special form: its goals.  A
    chosen lowering that was refused is reported through *refuse*.

    Only the goals the final tree holds are settled (a goal inside an
    argument lowering that was not chosen is not), and a settled
    argument list is walked into, so nested goals settle too.  The
    compiler (``terms_to_goalop``) makes the same choice from the same
    facts (the clause heads before term expansion, and dynamic/1), and
    refuses a definition only a ``term_expansion`` rule makes, whose goals
    were lowered here as the special form's."""
    own = {k for k in (*defined, *ctx.dynamic_pis)
           if k in DEFINABLE_SPECIAL_FORMS}
    for node in ast.walk(ast.Module(body=body, type_ignores=[])):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id == _DOLLAR + "Call"):
            continue
        args = next((kw for kw in node.keywords if kw.arg == "args"), None)
        if args is None or not isinstance(args.value, ast.List):
            continue
        elts = args.value.elts
        entry = ctx.own_form_args.get(id(elts))
        if entry is None or entry[1] is not elts:
            continue
        key, _lowered, real, as_goals, as_data = entry
        want = "data" if key in own else "goals"
        if want == real:
            continue
        alt = as_data if want == "data" else as_goals
        if isinstance(alt, LoweringRefused):
            refuse(str(alt), getattr(alt, "span", None))
            continue
        elts[:] = alt


def _restore_special_form_args(call: ast.Call, ctx, refuse) -> None:
    """A goal lowered through a dropped import whose plain name is a special
    form (``once(X)`` with once/1 imported, then ``use_module(m, [])``): its
    arguments were lowered as DATA, the import's.  The goal is the special
    form now, so they are replaced by the lowering the special form gives
    them, made when the clause was lowered
    (``_ClauseLowering._special_form_args``): a goal at each goal position,
    ``V^G`` for bagof/setof."""
    kws = {kw.arg: kw for kw in call.keywords}
    func, args = kws.get("func"), kws.get("args")
    if func is None or args is None or not isinstance(args.value, ast.List):
        return
    f = func.value
    if not (isinstance(f, ast.Call) and isinstance(f.func, ast.Name)
            and f.func.id == _DOLLAR + "LoadName"):
        return
    name_kw = next((kw for kw in f.keywords if kw.arg == "name"), None)
    if (name_kw is None or not isinstance(name_kw.value, ast.Constant)
            or name_kw.value.value not in ctx.dropped_keys):
        return
    elts = args.value.elts
    entry = getattr(ctx, "special_form_args", {}).get(id(elts))
    if entry is None or entry[0] is not elts:
        return
    alt = entry[1]
    if isinstance(alt, LoweringRefused):
        if refuse is None:
            raise alt
        refuse(str(alt), getattr(alt, "span", None))
        return
    elts[:] = alt


def _has_chars(t) -> bool:
    stack = [t]                 # not recursion: a term can be 100k deep
    while stack:
        t = stack.pop()
        if type(t) is tuple:
            if len(t) == 2 and t[0] == "$chars":
                return True
            stack.extend(t[1:])
        elif type(t) is list:
            stack.extend(t)
    return False


def _syntax_issue_message(it, source) -> str:
    msg = f"syntax error (SyntaxIssue): {it.message}"
    if source is not None and _is_leaf_span(it.span):
        import re  # noqa: PLC0415
        text = source[it.span[0]:it.span[1] + 1]
        if re.search(r"\buse_module\b", text) and re.search(r"\bas\b", text):
            from clausal.tools.iso_l3_directives import _AS_REFUSED  # noqa: PLC0415
            msg = f"{_AS_REFUSED} ({msg})"
    return msg


def reader_op_table():
    """The operator table the native front end reads with (D2(b)): Scryer's
    table with no library loaded, ``Dialect.scryer_reader()``'s -- a FRESH
    one per call, since ``op/3`` directives mutate the reader's table."""
    from clausal.tools.prolog_dialect import Dialect
    return Dialect.scryer_reader().operator_table


def read_iso(source: str, op_table=None) -> list:
    """ISO source text -> ReaderItems (L0+L1+L2, unchanged -- plan §2), read
    with :func:`reader_op_table` unless *op_table* is given.

    The reader is CLOSED after the source is fed, as ``read_module`` does:
    an end ``.`` is one only when layout or EOF follows it, so without the
    close a last clause with no trailing newline stayed pending and was lost
    (2026-09-29).  ``SyntaxIssue`` items are returned like any other."""
    from clausal.tools.prolog_reader import read_module
    from clausal.tools.prolog_tokenizer import PL_SOURCE_NESTED_COMMENTS
    return read_module(source, op_table=op_table or reader_op_table(),
                       nested_comments=PL_SOURCE_NESTED_COMMENTS)


def iter_iso(source: str, op_table=None):
    """-> (items, table): ReaderItems read LAZILY, one per ``next``, from a
    reader over *op_table* (a fresh :func:`reader_op_table` by default) --
    so a directive lowered between two reads can change the table the
    next item is parsed with (``use_module(library(clpz))``'s ops)."""
    from clausal.tools.prolog_reader import EOF, NEED_MORE, PrologReader  # noqa: PLC0415
    from clausal.tools.prolog_tokenizer import PL_SOURCE_NESTED_COMMENTS  # noqa: PLC0415
    table = op_table if op_table is not None else reader_op_table()
    reader = PrologReader(op_table=table,
                          nested_comments=PL_SOURCE_NESTED_COMMENTS)
    reader.feed(source)
    reader.close()

    import collections  # noqa: PLC0415
    buf: collections.deque = collections.deque()    # read ahead, not yielded

    def pull():
        return buf.popleft() if buf else reader.read_term()

    def description_follows() -> bool:
        """The next item is an answer description (read ahead, and put back
        re-read as one if it needed the quad operators)."""
        if not buf:
            buf.append(reader.read_term())
        nxt = buf[0]
        if type(nxt).__name__ == "SyntaxIssue":
            alt = _read_as_quad_text(source, nxt, table, True)
            # Only a description is put back re-read.  A labelled query stays
            # the SyntaxIssue it is until its own turn, where it has to show
            # a description after it too.
            if alt is None or is_labelled_query(alt):
                return False
            buf[0] = nxt = alt
        return (type(nxt).__name__ == "Clause"
                and is_answer_description(nxt.term))

    def items():
        in_quad = False         # the last item was a quad's query or description
        while True:
            it = pull()
            if it is EOF:
                return
            if it is NEED_MORE:
                raise RuntimeError("lexer returned NEED_MORE after close()")
            if type(it).__name__ == "SyntaxIssue":
                alt = _read_as_quad_text(source, it, table, in_quad)
                # ``label ?- Query.`` counts only with a description after
                # it: a mistyped ``main ?- p.`` (for ``main :- p.``) stays
                # the syntax error it is.
                if alt is not None and is_labelled_query(alt) \
                        and not description_follows():
                    alt = None
                if alt is not None:
                    it = alt
            kind = type(it).__name__
            in_quad = (kind == "Query" or is_labelled_query(it)
                       or (in_quad and kind == "Clause"
                           and is_answer_description(it.term)))
            yield it
    return items(), table


def _read_as_quad_text(source, issue, table, in_quad):
    """A ``SyntaxIssue`` item re-read with the operators of a quad
    (infix ``?-`` for ``label ?- Query``, ``~~`` for ``X ~~ '14.2000'``, and
    ``|`` between alternative descriptions),
    which stay out of the program's own table: the item it gives if it is a
    labelled query, or an answer description right after a quad's query;
    else None (the issue stands)."""
    if not issue.resumable or not issue.span or "?-" not in source and not in_quad:
        return None
    item = _reread(source, issue.span, table, bar=False)
    if item is not None and (is_labelled_query(item) or (
            in_quad and is_answer_description(item.term))):
        return item
    if in_quad:
        # ``D1 | D2``: the bar between alternative descriptions is an
        # operator here only, as in Neumerkel's quad files; the program's
        # table keeps it out unless library(dcgs) brings it, as in Scryer.
        item = _reread(source, issue.span, table, bar=True)
        if item is not None and is_answer_description(item.term):
            return item
    return None


def _reread(source, span, table, *, bar):
    """The item of the text *span* of *source*, read with the quad operators
    (and ``|`` when *bar*), or None when it is no clause."""
    import copy  # noqa: PLC0415
    from clausal.tools.prolog_reader import PrologReader  # noqa: PLC0415
    from clausal.tools.prolog_tokenizer import PL_SOURCE_NESTED_COMMENTS  # noqa: PLC0415
    start, end = span
    extra = copy.deepcopy(table)
    extra.define(1200, "xfx", "?-")
    extra.define(700, "xfx", "~~")
    if bar:
        extra.define(1100, "xfy", "|")
    reader = PrologReader(op_table=extra,
                          nested_comments=PL_SOURCE_NESTED_COMMENTS)
    reader.feed(" " * start + source[start:end] + "\n")   # offsets stay aligned
    reader.close()
    item = reader.read_term()
    return item if type(item).__name__ == "Clause" else None


def lower_source(source: str, filename: "str | None" = None, *,
                 op_table=None, directives_only: bool = False,
                 source_path: "str | None" = None,
                 module_name: "str | None" = None,
                 surface: "str | None" = None) -> Lowered:
    """``.pl`` text -> :class:`Lowered`, strict: the native loader's one
    call.  Raises :class:`LoweringRefused` with a ``file:line`` message on
    the first item it cannot lower."""
    from clausal.end_module import SURFACE_CLAUSAL_PROLOG, surface_of  # noqa: PLC0415
    singletons: list = []
    if surface is None:
        surface = surface_of(source_path or filename or "") or "pl"
    if surface == SURFACE_CLAUSAL_PROLOG:
        # ``#name`` is constant retrieval's preferred spelling (operator
        # ruling 2026-11-22), so ``#`` is a prefix operator in every Clausal
        # Prolog file, at clpz's own priority (150 fx, Scryer's clpz.pl); a
        # ``.pl`` file keeps Scryer's table with no library loaded.
        op_table = op_table if op_table is not None else reader_op_table()
        if op_table.lookup_prefix("#") is None:
            # On a copy: a caller's own table is never changed by this.
            op_table = op_table.copy()
            op_table.define(150, "fx", "#")
    items, table = iter_iso(source, op_table)
    ctxs: list = []
    mod, stats = lower_items(items, source=source, filename=filename,
                             singletons=singletons, op_table=table,
                             directives_only=directives_only,
                             source_path=source_path, module_name=module_name,
                             surface=surface, _lowered=ctxs)
    ctx = ctxs[0]
    return Lowered(mod, stats, singletons, ctx.module_items(), ctx)


def lower_module(source: str, filename: "str | None" = None, *,
                 op_table=None) -> tuple[ast.Module, dict, list]:
    """``.pl`` text -> (ast.Module, stats, singletons): :func:`lower_source`
    without the module items."""
    low = lower_source(source, filename, op_table=op_table)
    return low.tree, low.stats, low.singletons


def line_of(source: str, span) -> "int | None":
    """The 1-based ``.pl`` line of a span's start (None when unknown)."""
    return _Positions(source).line(span) if span is not None else None


#: The logger the native front end reports load-time facts on (INFO): not a
#: warning -- nothing is wrong -- but a denominator a reader can ask for.
LOGGER_NAME = "clausal.pl_frontend"


def log_auto_declared(ctx, filename: str) -> None:
    """ONE info line per load: how many atoms and data functors the file's
    use declared (the ruling of 2026-09-30: Clausal Prolog is not strict),
    then, at DEBUG, the names."""
    import logging  # noqa: PLC0415
    log = logging.getLogger(LOGGER_NAME)
    atoms, functors = ctx.auto_atoms, ctx.auto_functors
    names = len({n for n, _a in functors})
    log.info("%s: auto-declared %d names (%d atoms, %d data functors at "
             "%d name/arity)", filename, len(atoms) + names, len(atoms),
             names, len(functors))
    if log.isEnabledFor(logging.DEBUG) and (atoms or functors):
        log.debug("%s: auto-declared atoms: %s; data functors: %s", filename,
                  ", ".join(atoms) or "-",
                  ", ".join(f"{n}/{a}" for n, a in functors) or "-")


def log_transition_constructs(stats: dict, filename: str) -> None:
    """D13: ONE info line per load that has any transition construct -- the
    goal-position sites of each (``l3_stats["transition_constructs"]``
    holds the same counts, every key present, for a gate to read)."""
    counts = stats.get("transition_constructs") or {}
    total = sum(counts.values())
    if not total:
        return
    import logging  # noqa: PLC0415
    logging.getLogger(LOGGER_NAME).info(
        "%s: transition constructs: %d sites (%s)", filename, total,
        ", ".join(f"{k}: {n}" for k, n in counts.items() if n))


def warn_singletons(singletons, source: str, filename: str) -> None:
    """The ``.pl`` singleton lint: one ``ClausalSingletonWarning`` per named
    variable occurring once in its clause (a ``_``-prefixed name is exempt,
    the Prolog convention -- D19)."""
    if not singletons:
        return
    import warnings  # noqa: PLC0415
    from clausal.lint_warnings import ClausalSingletonWarning  # noqa: PLC0415
    # One line table for the file, not one per warning: a long clause can
    # hold thousands of singletons.
    positions = _Positions(source)
    for name, span in singletons:
        line = positions.line(span) if span is not None else None
        warnings.warn(
            f"{filename}:{line}: singleton variable `{name}` "
            f"-- a variable occurring once binds nothing. Misspelling? Rename "
            f"to `_{name}` (or `_`) if deliberate",
            ClausalSingletonWarning, stacklevel=3)
