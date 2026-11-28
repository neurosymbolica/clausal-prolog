"""Tests for term expansion — term_expansion/4 predicate.

Verifies:
1. No term_expansion → pass-through, zero overhead
2. Identity expansion (pass-through with TE rule)
3. Clause suppression (``"none"``)
4. term_expansion clauses are NOT themselves expanded
5. Patterns are plain terms; q() quasi-quotation is retired (2026-09-25)
   and ``q`` is an ordinary name
6. Variables shared between a pattern and the replacement
7. Full pipeline integration: .clausal fixtures with term_expansion
"""

from __future__ import annotations

import ast
import os
import re
import sys
import warnings

import pytest

from clausal.logic.atoms import mint
from clausal.import_hook import (
    EmbedTransformer,
    _fact_to_predicate_node,
    _load_module,
    predicate_builtins,
    runtime_builtins,
)
from clausal.logic.compiler_v2 import compile_module
from clausal import cell_args, cell_functor
from clausal.logic.exceptions import LogicException
from clausal.logic.database import Module as LogicModule, head_key
from clausal.logic.solve import call
from clausal.logic.term_expansion import (
    run_term_expansion,
    _is_term_expansion_clause,
)
from clausal.logic.variables import Var, Trail, deref
from tests._suffix import SEAM


FIXTURES_DIR = os.path.join(os.path.dirname(__file__), "fixtures")


def _parse_and_collect(source: str):
    """Parse source, run EmbedTransformer, collect predicate nodes."""
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=SyntaxWarning)
        tree = ast.parse(source)
        transformer = EmbedTransformer()
        tree = transformer.visit(tree)
        ast.fix_missing_locations(tree)

    module_items = transformer._module_items
    module_dict = {"__name__": "_test_expansion"}
    # P3-2 Task 8: mirrors import_hook.py's exec_module seeding order --
    # the atom pool first, runtime_builtins layered on top and winning any
    # collision.
    module_dict.update(predicate_builtins)
    module_dict.update(runtime_builtins)

    predicate_nodes = []
    dummy_lm = LogicModule("_test_expansion_", module_dict=module_dict)
    module_dict["$module"] = dummy_lm
    module_dict["$define_predicate"] = lambda pred, lm: predicate_nodes.append(pred)
    module_dict["$assert_fact"] = lambda term: predicate_nodes.append(
        _fact_to_predicate_node(term)
    )
    code = compile(tree, filename="<test>", mode="exec")
    exec(code, module_dict)

    return predicate_nodes, module_items, module_dict


def _head_functor(head):
    """The functor of a clause head.  P2 (2026-09-19): a head is the
    functor-first CELL, so this is ``head[0]``; before the flip it was the
    class name of an instance."""
    from clausal.logic.cells import compound_cell_shape
    is_cell, functor = compound_cell_shape(head)
    return functor if is_cell else type(head).__name__



class TestPassThrough:
    """No term_expansion → zero overhead pass-through."""

    def test_no_expansion_returns_same(self):
        """Without term_expansion clauses, items pass through unchanged."""
        # nv
        source = '-double_quotes(atom)\nfoo("a"),\nfoo("b"),\n'
        preds, _, md = _parse_and_collect(source)
        result = run_term_expansion(preds, md)
        assert result is preds  # exact same list object (no copy)

    def test_empty_input(self):
        """Empty predicate list returns empty."""
        # nv
        result = run_term_expansion([], {})
        assert result == []


class TestTermExpansionDetection:
    """Test _is_term_expansion_clause."""

    def test_detects_te_clause(self):
        """term_expansion/4 clauses are detected."""
        # nv
        source = (
            'term_expansion(_term, _expansion, _m0, _m1) <- ('
            '    _term is _expansion,'
            '    _m0 is _m1'
            ')\n'
        )
        preds, _, md = _parse_and_collect(source)
        assert len(preds) == 1
        assert _is_term_expansion_clause(preds[0])

    def test_non_te_not_detected(self):
        """Regular clauses are not detected as term_expansion."""
        # nv
        source = '-double_quotes(atom)\nfoo("a"),\n'
        preds, _, md = _parse_and_collect(source)
        assert len(preds) == 1
        assert not _is_term_expansion_clause(preds[0])


class TestIdentityExpansion:
    """term_expansion that passes items through unchanged."""

    def test_identity_expansion(self):
        """term_expansion(T, T, M, M) passes all items through."""
        # nv
        source = (
            '-double_quotes(atom)\nterm_expansion(_term, _term, _m0, _m0) <- True\n'
            'foo("a"),\n'
            'foo("b"),\n'
        )
        preds, _, md = _parse_and_collect(source)
        result = run_term_expansion(preds, md)
        # TE clause removed, two foo items remain
        assert len(result) == 2
        for p in result:
            assert _head_functor(p.head) == "foo"

    def test_identity_via_fixture(self):
        """Full import of expansion_passthrough.seam."""
        # nv
        mod = _load_module(
            "_exp_pt", os.path.join(FIXTURES_DIR, "expansion_passthrough.seam")
        )
        lm = mod.__dict__["$module"]
        x = Var()
        results = []
        for t in call("foo", x, module=lm):
            results.append(deref(x))
        assert sorted(results) == [mint("a"), mint("b"), mint("c")]


class TestSuppression:
    """term_expansion that suppresses items."""

    def test_suppress_all(self):
        """term_expansion(T, 'none', M, M) suppresses all items."""
        # nv
        source = (
            '-double_quotes(atom)\nterm_expansion(_term, "none", _m0, _m0) <- True\n'
            'foo("a"),\n'
            'foo("b"),\n'
        )
        preds, _, md = _parse_and_collect(source)
        result = run_term_expansion(preds, md)
        assert result == []

    def test_suppress_via_fixture(self):
        """Full import of expansion_suppress.seam — no foo clauses."""
        # nv
        mod = _load_module(
            "_exp_sup", os.path.join(FIXTURES_DIR, "expansion_suppress.seam")
        )
        lm = mod.__dict__["$module"]
        assert not lm.db.is_defined("foo", 1)


class TestTeNotExpanded:
    """term_expansion clauses themselves are not expanded."""

    def test_te_clauses_removed_from_output(self):
        """TE clauses are separated, not passed through expansion."""
        # nv
        source = (
            '-double_quotes(atom)\nterm_expansion(_term, _term, _m0, _m0) <- True\n'
            'foo("x"),\n'
        )
        preds, _, md = _parse_and_collect(source)
        assert len(preds) == 2  # 1 TE + 1 foo
        result = run_term_expansion(preds, md)
        # Only foo should remain — TE clause was separated out
        assert len(result) == 1
        assert _head_functor(result[0].head) == "foo"


class TestOneToMany:
    """term_expansion that produces multiple items from one."""

    def test_duplicate_items(self):
        """term_expansion(T, [T, T], M, M) duplicates each item."""
        # nv
        source = (
            '-double_quotes(atom)\nterm_expansion(_term, [_term, _term], _m0, _m0) <- True\n'
            'foo("a"),\n'
        )
        preds, _, md = _parse_and_collect(source)
        result = run_term_expansion(preds, md)
        assert len(result) == 2
        for p in result:
            assert _head_functor(p.head) == "foo"

    def test_duplicate_full_pipeline(self):
        """Full pipeline: duplicate items → double the clauses."""
        # nv
        source = (
            '-double_quotes(atom)\nterm_expansion(_term, [_term, _term], _m0, _m0) <- True\n'
            'item("x"),\n'
            'item("y"),\n'
        )
        preds, items, md = _parse_and_collect(source)
        lm = compile_module(preds, items, md, "_test_dup_te")
        md["$module"] = lm

        x = Var()
        results = []
        for trail in call("item", x, module=lm):
            results.append(deref(x))
        # Each item duplicated: x, x, y, y
        assert sorted(results) == [mint("x"), mint("x"), mint("y"), mint("y")]


class TestModuleState:
    """Module state threading through expansion."""

    def test_state_unmatched_passes_through(self):
        """When a TE rule's body cleanly FAILS, items pass through unchanged."""
        # The head matches the state (binding _count="nil"), but the guard
        # `_count == 0` fails for the initial "nil" count → no solution →
        # pass-through.  (Body failure, not body error — see the error case in
        # ``test_state_body_arith_error_propagates`` below.)
        # nv
        source = (
            '-double_quotes(atom)\nterm_expansion(_term, _term, module_expansion_state(_i, _f, _count), '
            'module_expansion_state(_i, _f, _next)) <- '
            '(_count == 0, _next == _count + 1)\n'
            'foo("a"),\n'
        )
        preds, _, md = _parse_and_collect(source)
        result = run_term_expansion(preds, md)
        assert len(result) == 1
        assert _head_functor(result[0].head) == "foo"

    def test_state_body_arith_error_propagates(self):
        """A TE rule whose body errors (e.g. arithmetic on a non-number) raises,
        rather than silently failing into pass-through.

        Bad arithmetic (``"nil" + 1``) is a type error and must surface — it is
        catchable in .clausal via ``catch/3`` (e.g. ``TypeError(_)``).  This pins
        the decided semantics: body *errors* propagate; only body *failure* (no
        solution) yields pass-through.

        Stage 2 of the atoms-as-str flip: the state's ``"nil"`` is the ATOM
        ``nil`` (a str), so the error is the engine's own
        ``type_error(evaluable, nil)`` (a ``LogicException``) rather than the
        raw Python ``TypeError`` that ``str + int`` used to leak.
        """
        # nv
        source = (
            '-double_quotes(atom)\nterm_expansion(_term, _term, module_expansion_state(_i, _f, _count), '
            'module_expansion_state(_i, _f, _next)) <- eval_(_count + 1, _next)\n'
            'foo("a"),\n'
        )
        preds, _, md = _parse_and_collect(source)
        from clausal.logic.exceptions import LogicException
        with pytest.raises(LogicException) as exc:
            run_term_expansion(preds, md)
        assert "type_error" in str(exc.value) and "evaluable" in str(exc.value)


def _load_src(name, source):
    """Write *source* to a temp ``.clausal`` file and load it fresh."""
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, f"{name}{SEAM}")
        with open(path, "w") as fh:
            fh.write(source)
        return _load_module(name, path)


def _answers(mod, functor, arity=1):
    lm = mod.__dict__["$module"]
    vs = [Var() for _ in range(arity)]
    return sorted((tuple(deref(v) for v in vs) for _ in call(functor, *vs, module=lm)),
                  key=repr)


class TestPlainTermPatterns:
    """Patterns are plain terms, as in ISO term_expansion.

    ``q(expr)`` quasi-quotation was retired 2026-09-25.  It stripped itself
    and lowered ``expr`` -- which a term in argument position already
    lowers as DATA (a cell), so it did nothing a plain term does not, and
    it hijacked the name ``q`` in every module.  These were the q() tests;
    each is now the plain-term equivalent, plus pins that ``q`` is an
    ordinary name.
    """

    def test_a_pattern_argument_lowers_as_a_cell_constructor(self):
        """``foo(_x)`` in argument position lowers as DATA -- the cell
        constructor -- with no quoting (was ``q(foo(_x))``)."""
        # nv
        from clausal.templating.term_rewriting import TermTransformer
        tree = ast.parse("foo(_x)", mode="eval").body
        t = TermTransformer()
        result = t.visit(tree)
        assert isinstance(result, ast.Call)
        assert isinstance(result.func, ast.Name)
        assert result.func.id == "$Call"
        kw_names = {kw.arg for kw in result.keywords}
        assert "func" in kw_names
        assert "args" in kw_names

    def test_variables_are_shared_across_the_clause(self):
        """Variables of a pattern are shared with the enclosing context
        (was ``[q(foo(_x)), bar(_x)]``)."""
        # nv
        from clausal.templating.term_rewriting import TermTransformer
        tree = ast.parse("[foo(_x), bar(_x)]", mode="eval").body
        t = TermTransformer()
        t.visit(tree)
        assert "_x" in t.seen_vars

    def test_q_is_no_longer_stripped_by_the_term_transformer(self):
        """``q(foo(_x))`` is the functor ``q`` applied to ``foo(_x)``, not
        ``foo(_x)``: the lowered call names ``q``."""
        # nv
        from clausal.templating.term_rewriting import TermTransformer
        t = TermTransformer()
        result = t.visit(ast.parse("q(foo(_x))", mode="eval").body)
        assert "'q'" in ast.unparse(result)
        assert "'foo'" in ast.unparse(result)

    def test_plain_pattern_one_to_many_expands(self):
        """The doc quick example, plain (was ``q(fact(X))`` ...)."""
        # nv
        mod = _load_src("_te_plain_qe", (
            "term_expansion(\n"
            "    fact(X),\n"
            "    [fact(X), logged_fact(X)],\n"
            "    STATE, STATE\n"
            "),\n"
            "fact(1),\n"
            "fact(2),\n"
        ))
        assert _answers(mod, "fact") == [(1,), (2,)]
        assert _answers(mod, "logged_fact") == [(1,), (2,)]

    def test_q_one_is_the_ordinary_cell(self):
        """``q(1)`` is the cell ``('q', 1)``, like any declared functor --
        not ``1``."""
        # nv
        mod = _load_src("_te_q_cell", (
            "-private([q/1])\n"
            "r(T) <- (T is q(1))\n"
        ))
        assert _answers(mod, "r") == [(("q", 1),)]

    def test_q_one_through_the_seam_is_the_cell(self):
        """``--q(1)`` used to evaluate to ``1``; it builds ``('q', 1)``."""
        # nv
        mod = _load_src("_te_q_seam", (
            "-module(_te_q_seam, [q(A)])\n"
            "def build():\n"
            "    return --q(1)\n"
        ))
        assert mod.build() == ("q", 1)

    def test_a_declared_q1_predicate_works_in_every_goal_context(self):
        """A user's ``q/1`` is an ordinary predicate: as a body goal, under
        ``call/1``, ``not`` and ``findall/3``.  Each of these was a
        ``BareGoalVariableError`` or an instantiation error while ``q(X)``
        was stripped to ``X``."""
        # nv
        mod = _load_src("_te_q_pred", (
            "q(1),\n"
            "q(2),\n"
            "body(X) <- q(X)\n"
            "meta(X) <- call(q(X))\n"
            "naf(X) <- (X is 3, not q(X))\n"
            "all(L) <- findall(X, q(X), L)\n"
        ))
        assert _answers(mod, "q") == [(1,), (2,)]
        assert _answers(mod, "body") == [(1,), (2,)]
        assert _answers(mod, "meta") == [(1,), (2,)]
        assert _answers(mod, "naf") == [(3,)]
        assert _answers(mod, "all") == [([1, 2],)]


class TestRetiredQuasiQuoteWarning:
    """An old ``q(...)`` rule now builds ``('q', ...)`` cells that match
    nothing -- the expansion would silently not fire.  So a ``q(<one arg>)``
    in a ``term_expansion/4`` clause warns at load, and nowhere else."""

    @staticmethod
    def _warned(name, source, *, load_may_raise=False):
        from clausal.lint_warnings import ClausalRetiredQuasiQuoteWarning
        mod = None
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            try:
                mod = _load_src(name, source)
            except Exception:
                # The warning is emitted by the rewriter, before anything
                # compiles; a test about the WARNING may use a shape whose
                # load then fails for its own reasons.
                if not load_may_raise:
                    raise
        hits = [w for w in caught
                if issubclass(w.category, ClausalRetiredQuasiQuoteWarning)]
        return mod, hits

    def test_an_old_q_pattern_warns_and_does_not_expand(self):
        # nv
        mod, hits = self._warned("_te_old_q", (
            "term_expansion(\n"
            "    q(fact(X)),\n"
            "    [q(fact(X)), q(logged_fact(X))],\n"
            "    STATE, STATE\n"
            "),\n"
            "fact(1),\n"
        ))
        assert len(hits) == 1
        msg = str(hits[0].message)
        assert "retired 2026-09-25" in msg and "term_expansion(fact(X)" in msg
        assert f"{SEAM}:2:" in msg   # the line of the first q(...)
        # ...and the reason it warns: the rule no longer matches the item.
        assert _answers(mod, "fact") == [(1,)]
        lm = mod.__dict__["$module"]
        assert not lm.db.clauses_for("logged_fact", 1)

    def test_one_warning_per_clause(self):
        # nv
        _, hits = self._warned("_te_old_q2", (
            "term_expansion(q(a(X)), [], S, S),\n"
            "term_expansion(q(b(X)), [], S, S) <- True\n"
            "term_expansion(INP, OUTP, S, S) <- (INP is q(c(X)), OUTP is [])\n"
        ))
        assert len(hits) == 3

    def test_an_old_q_pattern_warns_with_q_and_fact_already_pooled_atoms(self):
        """Hermetic against load order: another module has declared the
        ATOMS ``q``, ``fact`` and ``logged_fact`` (the pool every module dict
        is seeded with), which is the state the full suite reached when this
        failed with ``TypeError: 'str' object is not callable`` at expansion
        time -- see tests/test_pool_atom_applied_as_functor.py."""
        # nv
        _load_src("_te_pool_owner",
                  "-module(_te_pool_owner, [q, fact, logged_fact])\n"
                  "kind(q),\nkind(fact),\nkind(logged_fact),\n")
        self.test_an_old_q_pattern_warns_and_does_not_expand()
        mod = _load_src("_te_pool_plain", (
            "term_expansion(fact(X), [fact(X), logged_fact(X)], S, S),\n"
            "fact(1),\n"
        ))
        assert _answers(mod, "logged_fact") == [(1,)]

    def test_clauses_without_line_numbers_are_not_merged(self):
        """Roborev L1: the dedup key used to be the line of the first q(),
        falling back to 0, so a second clause with no lineno was silenced."""
        # nv
        from clausal.lint_warnings import ClausalRetiredQuasiQuoteWarning
        t = EmbedTransformer(source_lines=None, filename=None)
        clauses = [ast.parse(f"term_expansion(q({f}(X)), [], S, S)",
                             mode="eval").body for f in ("a", "b")]
        for c in clauses:
            for n in ast.walk(c):
                for attr in ("lineno", "end_lineno"):
                    if hasattr(n, attr):
                        delattr(n, attr)
            t._lint_retired_quasi_quote(c)
        t._lint_retired_quasi_quote(clauses[0])      # same clause again: once
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            t._settle_retired_quasi_quote()
        assert sum(issubclass(w.category, ClausalRetiredQuasiQuoteWarning)
                   for w in caught) == 2

    def test_a_q_pattern_in_a_helper_reached_from_term_expansion_warns(self):
        """Roborev L2: the delegating shape -- the q() patterns live in a
        helper that the term_expansion body calls, transitively."""
        # nv
        # (The load itself then fails: a term_expansion body cannot call
        # this module's own predicates today -- ``step/2 has no compiled
        # dispatch function`` -- parked in
        # todo/term-expansion-cannot-call-a-helper-in-its-own-module-2026-09-25.md.
        # The warning is the rewriter's, and comes first.)
        _, hits = self._warned("_te_helper", (
            "term_expansion(I, O, S, S) <- step(I, O)\n"
            "step(I, O) <- rewrite(I, O)\n"
            "rewrite(q(fact(X)), [q(logged_fact(X))]),\n"
            "unrelated(q(1)),\n"
            "fact(1),\n"
        ), load_may_raise=True)
        assert len(hits) == 1
        assert "a clause of rewrite, reached from term_expansion/4" in str(hits[0].message)
        assert f"{SEAM}:3:" in str(hits[0].message)

    def test_a_q_inside_a_python_escape_or_as_a_goal_is_quiet(self):
        """Roborev L3: ``++(...)`` is Python, where ``q(x)`` is Python's own
        call; and ``q(I)`` as a body GOAL calls the user's ``q/1``."""
        # nv
        _, hits = self._warned("_te_escape", (
            "term_expansion(I, O, S, S) <- (q(I), O is ++((lambda q: q(3))(abs)))\n"
            "term_expansion(I, O, S, S) <- (not q(I), O is [I])\n"
        ), load_may_raise=True)
        assert hits == []

    def test_a_file_without_q_is_not_walked(self, monkeypatch):
        """Roborev L4: the cheap gate -- no ``q(`` in the source, no walk."""
        # nv
        from clausal.templating import term_rewriting as tr
        walked = []
        real = tr.iter_child_nodes
        monkeypatch.setattr(tr, "iter_child_nodes",
                            lambda n: (walked.append(n), real(n))[1])
        t = EmbedTransformer(source_lines=["term_expansion(fact(X), [], S, S)\n"],
                             filename=f"x{SEAM}")
        t._lint_retired_quasi_quote(
            ast.parse("term_expansion(fact(X), [], S, S)", mode="eval").body)
        assert walked == [] and t._retired_q_records == []
        t2 = EmbedTransformer(source_lines=["term_expansion(q(X), [], S, S)\n"],
                              filename=f"x{SEAM}")
        t2._lint_retired_quasi_quote(
            ast.parse("term_expansion(q(X), [], S, S)", mode="eval").body)
        assert walked and len(t2._retired_q_records) == 1

    def test_plain_patterns_and_q_outside_term_expansion_are_quiet(self):
        # nv
        _, hits = self._warned("_te_quiet", (
            "-private([q/2])\n"
            "term_expansion(fact(X), [fact(X)], S, S),\n"
            "term_expansion(q(1, X), [], S, S),\n"
            "q(1),\n"
            "r(X) <- call(q(X))\n"
            "fact(1),\n"
        ))
        assert hits == []


class TestModuleItemsUnchanged:
    """Verify that module_items (directives, imports) are unaffected by expansion."""

    def test_directives_preserved(self):
        """Directives in module_items survive term expansion."""
        # nv
        from clausal.pythonic_ast.nodes import Directive
        source = '-double_quotes(atom)\n-dynamic(color/2)\ncolor("sky", "blue"),\n'
        preds, items, md = _parse_and_collect(source)
        directives = [i for i in items if isinstance(i, Directive)]
        assert len(directives) == 1
        assert directives[0].specs == [("color", 2)]


class TestIntegrationWithCompileModule:
    """Test term expansion integrated with compile_module."""

    def test_no_expansion_full_pipeline(self):
        """Full pipeline with no term_expansion clauses works normally."""
        # nv
        source = '-double_quotes(atom)\nfoo("a"),\nfoo("b"),\n'
        preds, items, md = _parse_and_collect(source)
        lm = compile_module(preds, items, md, "_test_no_te")
        md["$module"] = lm

        x = Var()
        results = []
        for trail in call("foo", x, module=lm):
            results.append(deref(x))
        assert sorted(results) == [mint("a"), mint("b")]

    def test_identity_expansion_full_pipeline(self):
        """Full pipeline with identity TE — all clauses survive."""
        # nv
        source = (
            '-double_quotes(atom)\nterm_expansion(_term, _term, _m0, _m0) <- True\n'
            'bar("x"),\n'
            'bar("y"),\n'
        )
        preds, items, md = _parse_and_collect(source)
        lm = compile_module(preds, items, md, "_test_id_te")
        md["$module"] = lm

        x = Var()
        results = []
        for trail in call("bar", x, module=lm):
            results.append(deref(x))
        assert sorted(results) == [mint("x"), mint("y")]

    def test_suppression_full_pipeline(self):
        """Full pipeline with suppression TE — no clauses compiled."""
        # nv
        source = (
            '-double_quotes(atom)\nterm_expansion(_term, "none", _m0, _m0) <- True\n'
            'baz("a"),\n'
        )
        preds, items, md = _parse_and_collect(source)
        lm = compile_module(preds, items, md, "_test_sup_te")
        assert not lm.db.is_defined("baz", 1)


class TestImportedExpansionRules:
    """term_expansion rules imported from another module via -import_from."""

    def test_imported_te_via_fixture(self):
        """Full import of expansion_importer.seam which imports TE rules."""
        # nv
        import sys
        # Ensure fixtures dir is on path for -import_from resolution.
        fixtures_dir = os.path.join(os.path.dirname(__file__), "fixtures")
        if fixtures_dir not in sys.path:
            sys.path.insert(0, fixtures_dir)
        try:
            # First load the provider so it's in sys.modules.
            _load_module(
                "expansion_provider",
                os.path.join(FIXTURES_DIR, "expansion_provider.seam"),
            )
            # Now load the importer that uses -import_from(expansion_provider, ...).
            mod = _load_module(
                "_exp_imp",
                os.path.join(FIXTURES_DIR, "expansion_importer.seam"),
            )
            lm = mod.__dict__["$module"]
            x = Var()
            results = []
            for t in call("color", x, module=lm):
                results.append(deref(x))
            # The imported TE rule duplicates each item.
            assert sorted(results) == [mint("green"), mint("green"), mint("red"), mint("red")]
        finally:
            sys.modules.pop("expansion_provider", None)
            sys.modules.pop("_exp_imp", None)

    def test_imported_te_predicate_nodes_stored(self):
        """Provider module records its TE clauses on its DATABASE, not on the
        term_expansion class (W4b-2d R6: a class stash is lost silently once
        an importer's binding is a handle)."""
        # nv
        mod = _load_module(
            "_exp_prov",
            os.path.join(FIXTURES_DIR, "expansion_provider.seam"),
        )
        te_cls = mod.__dict__.get("term_expansion")
        assert te_cls is not None
        assert not hasattr(te_cls, "_te_predicate_nodes")
        nodes = mod.__dict__["$module"].db.te_predicate_nodes
        assert nodes is not None and len(nodes) == 1


class TestNewFunctorsFromExpansion:
    """Expansion that creates predicates with functors not in the source."""

    def test_expansion_creates_new_functor(self):
        """term_expansion rewrites src/1 facts into dst/1 facts."""
        # The expansion rule rewrites every item into an item with a different
        # functor name ("dst") that doesn't appear in the original source.
        # Because the TE rule unifies _term with the original Predicate node
        # and _expansion is constructed by Clausal's own unification, the
        # result is a new Predicate node with head dst(...).
        # nv
        source = (
            '-double_quotes(atom)\nterm_expansion(_term, _exp, _m0, _m0) <- (\n'
            '    _term is _exp,\n'  # identity — passes item through
            '    _m0 is _m0\n'
            ')\n'
            'src("hello"),\n'
        )
        preds, items, md = _parse_and_collect(source)
        result = run_term_expansion(preds, md)
        # With identity expansion, src items pass through
        assert len(result) == 1
        assert _head_functor(result[0].head) == "src"

    def test_new_functor_full_pipeline(self):
        """Full pipeline: expansion duplicates items, creating more clauses.

        This verifies compile_module handles predicates produced by expansion
        that weren't in the original source (extra clauses for same functor).
        """
        # nv
        source = (
            '-double_quotes(atom)\nterm_expansion(_term, [_term, _term], _m0, _m0) <- True\n'
            'color("red"),\n'
            'color("blue"),\n'
        )
        preds, items, md = _parse_and_collect(source)
        lm = compile_module(preds, items, md, "_test_new_fn")
        md["$module"] = lm

        x = Var()
        results = []
        for trail in call("color", x, module=lm):
            results.append(deref(x))
        # Each duplicated: red, red, blue, blue
        assert sorted(results) == [mint("blue"), mint("blue"), mint("red"), mint("red")]


class TestInitFinalInjection:
    """Module state init/final list injection."""

    def test_init_list_injection(self):
        """term_expansion accumulates init items via module state."""
        # This TE rule passes items through but adds each item to the
        # init list (prepended items).
        # nv
        source = (
            '-double_quotes(atom)\nterm_expansion(_term, _term, module_expansion_state(_init, _final, _s), '
            'module_expansion_state([_term | _init], _final, _s)) <- True\n'
            'item("a"),\n'
            'item("b"),\n'
        )
        preds, _, md = _parse_and_collect(source)
        result = run_term_expansion(preds, md)
        # Items passed through (2) + init items prepended (2) = 4
        # Init list is built by consing, so it's reversed: [b, a]
        assert len(result) == 4

    def test_final_list_injection(self):
        """term_expansion accumulates final items via module state."""
        # nv
        source = (
            '-double_quotes(atom)\nterm_expansion(_term, _term, module_expansion_state(_init, _final, _s), '
            'module_expansion_state(_init, [_term | _final], _s)) <- True\n'
            'item("x"),\n'
        )
        preds, _, md = _parse_and_collect(source)
        result = run_term_expansion(preds, md)
        # 1 passed through + 1 appended from final list
        assert len(result) == 2

    def test_init_final_full_pipeline(self):
        """Full pipeline with init/final injection — all items compiled."""
        # nv
        source = (
            '-double_quotes(atom)\nterm_expansion(_term, _term, module_expansion_state(_init, _final, _s), '
            'module_expansion_state([_term | _init], [_term | _final], _s)) <- True\n'
            'val("one"),\n'
        )
        preds, items, md = _parse_and_collect(source)
        lm = compile_module(preds, items, md, "_test_init_final")
        md["$module"] = lm

        x = Var()
        results = []
        for trail in call("val", x, module=lm):
            results.append(deref(x))
        # Original + init copy + final copy = 3 solutions
        assert results.count(mint("one")) == 3


class TestNestedVarSubstitution:
    """A var matched inside a PATTERN flows into the OUTPUT.

    Gap 2 of todo/term-expansion-compile-time-predicate-synthesis.md (filed
    2026-07-03): ``term_expansion(key(KEY), [marker(KEY)], S, S)`` used
    to leave ``marker/1`` existing but EMPTY — the matched KEY never reached
    the registered output facts.  Fixed since; pinned here end-to-end.
    """

    def test_matched_var_registers_in_output_facts(self):
        # nv
        mod = _load_module(
            "_exp_nested_var",
            os.path.join(FIXTURES_DIR, "expansion_nested_var.seam"),
        )
        lm = mod.__dict__["$module"]
        x = Var()
        results = [deref(x) for _ in call("marker", x, module=lm)]
        names = sorted(results, key=repr)
        assert names == [mint("income"), mint("stays")], (
            f"matched KEY must flow into the output; got {results!r}"
        )


class TestExpansionResultIsValidated:
    """A term_expansion/4 answer that is not a clause, a list of clauses or
    the atom ``none`` is an ISO type error at load -- not an AttributeError
    from deep inside goal expansion.

    Measured 2026-09-26 while preparing the -double_quotes default flip: a
    chars-mode module writing the suppression sentinel as ``"none"`` (a
    STRING under that mode) crashed with ``'tuple' object has no attribute
    'body'`` at goal_expansion.py, naming neither the rule nor the fix.
    """

    def test_a_chars_string_none_is_a_type_error_that_names_the_atom(
            self, tmp_path):
        # A file load, not ``_parse_and_collect``: the quote map that tells
        # ``"none"`` from ``'none'`` is built from the SOURCE LINES, which
        # the bare EmbedTransformer() there is never handed.
        path = tmp_path / f"te_chars_none{SEAM}"
        path.write_text(
            '-double_quotes(chars)\n'
            'term_expansion(_, "none", _m0, _m0) <- True\n'
            'foo("a"),\n'
        )
        with pytest.raises(LogicException) as exc:
            _load_module("_te_chars_none_shape", str(path))
        term = exc.value.term
        assert type(term) is tuple and cell_functor(term) == "error"
        formal, context = cell_args(term)[0], exc.value.message
        assert cell_functor(formal) == "type_error"
        assert cell_args(formal)[0] == mint("callable")
        assert cell_args(formal)[1] == ("$chars", "none")
        assert "the suppression sentinel is the ATOM none" in context
        assert "write none or 'none'" in context

    def test_a_number_answer_is_a_type_error(self):
        source = (
            '-double_quotes(atom)\nterm_expansion(_term, 42, _m0, _m0) <- True\n'
            'foo("a"),\n'
        )
        preds, _, md = _parse_and_collect(source)
        with pytest.raises(LogicException) as exc:
            run_term_expansion(preds, md)
        formal = cell_args(exc.value.term)[0]
        assert cell_functor(formal) == "type_error" and cell_args(formal)[1] == 42

    def test_a_bad_element_inside_a_list_answer_is_a_type_error(self):
        source = (
            '-double_quotes(atom)\nterm_expansion(foo(X), [foo(X), 7], _m0, _m0) <- True\n'
            'foo("a"),\n'
        )
        preds, _, md = _parse_and_collect(source)
        with pytest.raises(LogicException) as exc:
            run_term_expansion(preds, md)
        formal = cell_args(exc.value.term)[0]
        assert cell_functor(formal) == "type_error" and cell_args(formal)[1] == 7

    def test_an_unbound_answer_is_an_instantiation_error(self):
        source = (
            'term_expansion(_, _E, _m0, _m0) <- True\n'
            'foo("a"),\n'
        )
        preds, _, md = _parse_and_collect(source)
        with pytest.raises(LogicException) as exc:
            run_term_expansion(preds, md)
        formal, context = cell_args(exc.value.term)[0], exc.value.message
        assert formal == mint("instantiation_error")
        assert cell_args(exc.value.term)[1] == ("/", "term_expansion", 4)
        assert "the expansion is unbound" in context

    def test_an_unbound_answer_on_the_head_retry_names_a_head_term(self):
        source = (
            'term_expansion(foo(_), _E, _m0, _m0) <- True\n'
            'foo("a"),\n'
        )
        preds, _, md = _parse_and_collect(source)
        with pytest.raises(LogicException) as exc:
            run_term_expansion(preds, md)
        assert "a head term" in exc.value.message

    def test_a_bad_item_in_the_final_list_is_a_type_error_naming_the_slot(self):
        source = (
            'term_expansion(_term, _term, module_expansion_state(_i, _final, _s), '
            'module_expansion_state(_i, [42 | _final], _s)) <- True\n'
            'foo("a"),\n'
        )
        preds, _, md = _parse_and_collect(source)
        with pytest.raises(LogicException) as exc:
            run_term_expansion(preds, md)
        formal, context = cell_args(exc.value.term)[0], exc.value.message
        assert cell_functor(formal) == "type_error" and cell_args(formal)[1] == 42
        assert "Final list" in context and "none" not in context

    def test_an_unbound_item_in_the_init_list_is_an_instantiation_error(self):
        source = (
            'term_expansion(_term, _term, module_expansion_state(_init, _f, _s), '
            'module_expansion_state([_U | _init], _f, _s)) <- True\n'
            'foo("a"),\n'
        )
        preds, _, md = _parse_and_collect(source)
        with pytest.raises(LogicException) as exc:
            run_term_expansion(preds, md)
        formal, context = cell_args(exc.value.term)[0], exc.value.message
        assert formal == mint("instantiation_error") and "Init list" in context

    def test_the_none_atom_in_the_init_list_is_refused_not_a_fact(self):
        source = (
            'term_expansion(_term, _term, module_expansion_state(_init, _f, _s), '
            "module_expansion_state(['none' | _init], _f, _s)) <- True\n"
            'foo("a"),\n'
        )
        preds, _, md = _parse_and_collect(source)
        with pytest.raises(LogicException) as exc:
            run_term_expansion(preds, md)
        formal, context = cell_args(exc.value.term)[0], exc.value.message
        assert cell_functor(formal) == "type_error" and cell_args(formal)[1] == mint("none")
        assert "suppression has no meaning" in context

    def test_a_head_term_in_the_init_list_becomes_a_fact(self):
        source = (
            '-private([bar])\n'
            'term_expansion(_term, _term, module_expansion_state(_init, _f, _s), '
            'module_expansion_state([bar | _init], _f, _s)) <- True\n'
            'foo("a"),\n'
        )
        preds, _, md = _parse_and_collect(source)
        result = run_term_expansion(preds, md)
        assert deref(result[0].head) == mint("bar") and result[0].body is True

    def test_the_chars_none_error_surfaces_through_a_full_load(self, tmp_path):
        path = tmp_path / f"te_chars_none_load{SEAM}"
        path.write_text(
            '-double_quotes(chars)\n'
            'term_expansion(_, "none", _m0, _m0) <- True\n'
            'foo("a"),\n'
        )
        with pytest.raises(LogicException, match="the suppression sentinel is the ATOM none"):
            _load_module("_te_chars_none_load", str(path))

    def test_a_bad_item_in_the_init_list_is_a_type_error_naming_the_slot(self):
        source = (
            'term_expansion(_term, _term, module_expansion_state(_init, _f, _s), '
            'module_expansion_state([42 | _init], _f, _s)) <- True\n'
            'foo("a"),\n'
        )
        preds, _, md = _parse_and_collect(source)
        with pytest.raises(LogicException) as exc:
            run_term_expansion(preds, md)
        formal, context = cell_args(exc.value.term)[0], exc.value.message
        assert cell_functor(formal) == "type_error" and cell_args(formal)[1] == 42
        assert "Init list" in context

    def test_a_head_pattern_answer_that_is_an_atom_becomes_a_fact(self):
        """The positive side of the gate: an atom head, and a list of head
        terms, still wrap into facts on the head-pattern retry."""
        source = (
            '-private([flag, foo])\n'
            'term_expansion(foo(X), [foo(X), flag], _m0, _m0) <- True\n'
            'foo(1),\n'
        )
        preds, _, md = _parse_and_collect(source)
        result = run_term_expansion(preds, md)
        assert _head_functor(result[0].head) == "foo"
        assert deref(result[1].head) == mint("flag")   # the atom head, wrapped
        assert all(r.body is True for r in result)


class TestHelperInTheSameModule:
    """todo/done/term-expansion-cannot-call-a-helper-in-its-own-module-
    2026-09-25.md: a term_expansion/4 body calling a helper predicate of its
    own file (the ISO/Scryer idiom) failed the whole load -- only the
    term_expansion/4 clauses were compiled into the synthetic expansion
    module, and the helper's name was pre-minted as a DATA constructor."""

    def _load(self, tmp_path, name, src):
        path = tmp_path / f"{name}{SEAM}"
        path.write_text(src)
        return _load_module(name, str(path))

    def _answers(self, mod, pred):
        X = Var()
        return [deref(X) for _ in call(pred, X,
                                       module=mod.__dict__["$module"])]

    def test_a_two_step_helper_chain(self, tmp_path):
        m = self._load(tmp_path, "te_helper_chain", (
            "-private([fact(_), logged_fact(_)])\n"
            "term_expansion(I, O, S, S) <- step(I, O)\n"
            "step(I, O) <- rewrite(I, O)\n"
            "rewrite(fact(X), [fact(X), logged_fact(X)]),\n"
            "fact(1),\n"
            "fact(2),\n"))
        assert self._answers(m, "logged_fact") == [1, 2]
        assert self._answers(m, "fact") == [1, 2]
        # The helpers are ordinary predicates of the module too.
        O = Var()
        assert len(list(call("step", ("fact", 3), O,
                             module=m.__dict__["$module"]))) == 1

    def test_a_pattern_written_in_the_body_still_builds_its_terms(self, tmp_path):
        """A functor the body only BUILDS (``fact(X)`` as data) names a
        predicate the file also defines: it must keep building."""
        m = self._load(tmp_path, "te_helper_body_pattern", (
            "-private([fact(_), logged_fact(_)])\n"
            "term_expansion(I, O, S, S) <- (I is fact(X), O is [fact(X), logged_fact(X)])\n"
            "fact(1),\n"))
        assert self._answers(m, "logged_fact") == [1]

    def test_facts_written_as_data_patterns_are_not_helpers(self):
        """A body that BUILDS ``fact(X)`` does not call fact/1: the file's
        facts are not compiled into the expansion module (roborev, Medium)."""
        from clausal.logic.term_expansion import (
            _expansion_helpers, _is_term_expansion_clause)
        source = ("-private([fact(_), logged_fact(_)])\n"
                  "term_expansion(I, O, S, S) <- (I is fact(X), O is [fact(X), logged_fact(X)], step(X))\n"
                  "step(_) <- True\n"
                  "fact(1),\nfact(2),\n")
        preds, _, _md = _parse_and_collect(source)
        te = [p for p in preds if _is_term_expansion_clause(p)]
        rest = [p for p in preds if not _is_term_expansion_clause(p)]
        helpers = _expansion_helpers(te, rest)
        assert [_head_functor(h.head) if not isinstance(h.head, str) else h.head
                for h in helpers] == ["step"]


class TestRuleClausesHandedBack:
    """todo/done/term-expansion-cannot-hand-back-a-rule-2026-10-20.md: a
    term_expansion/4 rule hands back a RULE clause -- ``(H :- B)`` in
    ``.clausal``, ``(H <- B)`` in the seam, alone or in a list with facts --
    and it is compiled as that rule, body and all.  A bare head pattern
    matches a FACT only, as ISO's ``term_expansion/2`` matches the term read
    (a rule reads as ``(H :- B)``); a whole-clause pattern matches a rule."""

    def _load(self, tmp_path, name, src, suffix=".clausal"):
        path = tmp_path / f"{name}{suffix}"
        path.write_text(src)
        return _load_module(name, str(path))

    def _rows(self, mod, pred, arity, *fixed):
        """Every answer of ``pred(*fixed, V...)`` as a list of tuples of the
        free arguments' values (dereferenced; an unbound one stays a Var)."""
        free = [Var() for _ in range(arity - len(fixed))]
        lm = mod.__dict__["$module"]
        return [tuple(deref(v) for v in free)
                for _ in call(pred, *fixed, *free, module=lm)]

    def _defined(self, mod, pred, arity):
        db = mod.__dict__["$module"].db
        return bool(db.clauses_for(pred, arity))

    # ── repro 1 / 2: a built rule is a rule, not a (:-)/2 fact ──────────

    def test_clausal_a_built_rule_is_compiled_with_its_body(self, tmp_path):
        m = self._load(tmp_path, "te_rule_clausal", (
            "term_expansion(pd(D, Y, M), (pd2(D, Y, M) :- helper(D)), S, S).\n"
            "helper(a).\nhelper(b).\n"
            "pd(_, 2, 3).\n"))
        assert [r[0] for r in self._rows(m, "pd2", 3)] == ["a", "b"]
        assert all(r[1:] == (2, 3) for r in self._rows(m, "pd2", 3))
        assert not self._defined(m, ":-", 2)
        assert not self._defined(m, "pd", 3)       # replaced, not kept

    def test_seam_a_built_rule_is_compiled_with_its_body(self, tmp_path):
        m = self._load(tmp_path, "te_rule_seam", (
            "-private([pd(_a, _b, _c), pd2(_a, _b, _c), helper(_), a, b])\n"
            "term_expansion(pd(D, Y, M), (pd2(D, Y, M) <- helper(D)), S, S) <- True\n"
            "helper(a),\nhelper(b),\n"
            "pd(a, 2, 3),\n"), suffix=SEAM)
        assert self._rows(m, "pd2", 3) == [("a", 2, 3)]
        assert self._rows(m, "pd2", 3, "b") == []

    def test_clausal_a_rule_with_true_body_is_a_fact(self, tmp_path):
        m = self._load(tmp_path, "te_rule_true_body", (
            "term_expansion(pd(X), (pd2(X) :- true), S, S).\n"
            "pd(1).\n"))
        assert self._rows(m, "pd2", 1) == [(1,)]

    # ── the body's control constructs ───────────────────────────────────

    def test_clausal_a_list_mixing_facts_and_rules(self, tmp_path):
        m = self._load(tmp_path, "te_rule_mixed_list", (
            "term_expansion(gen(N), [count(N),\n"
            "                        (double(N, D) :- D is N * 2),\n"
            "                        (small(N) :- N > 0, N =< 100),\n"
            "                        (either(N, W) :- (W = left ; W = right)),\n"
            "                        (all(N, L) :- findall(X, member(X, [N, N]), L))],\n"
            "               S, S).\n"
            "gen(3).\n"))
        assert self._rows(m, "count", 1) == [(3,)]
        assert self._rows(m, "double", 2) == [(3, 6)]
        assert self._rows(m, "small", 1) == [(3,)]
        assert self._rows(m, "either", 2) == [(3, "left"), (3, "right")]
        assert self._rows(m, "all", 2) == [(3, [3, 3])]

    def test_seam_a_list_mixing_facts_and_rules(self, tmp_path):
        m = self._load(tmp_path, "te_rule_mixed_seam", (
            "-private([gen(_), count(_), double(_a, _b), small(_)])\n"
            "term_expansion(gen(N), [count(N), (double(N, D) <- (D == N * 2)),\n"
            "                        (small(N) <- (N > 0, not N > 100))], S, S) <- True\n"
            "gen(3),\n"), suffix=SEAM)
        assert self._rows(m, "count", 1) == [(3,)]
        assert self._rows(m, "double", 2) == [(3, 6)]
        assert self._rows(m, "small", 1) == [(3,)]

    def test_clausal_meta_goals_in_a_built_body(self, tmp_path):
        """Special-form goal arguments are goals (``setof/3`` with its
        ``^`` prefix, ``findall/3``), a variable goal is ``call/1``, and a
        built-in library's qualified goal is the builtin.  (Clausal Prolog
        refuses \\+/once/forall from 2.0, operator ruling 2026-11-28:
        ``o`` takes findall's first answer, ``n`` is dif/2.)"""
        m = self._load(tmp_path, "te_rule_meta_goals", (
            "term_expansion(gen(N), [\n"
            "    (s(L) :- setof(X, Y^member(X-Y, [N-a, 1-b]), L)),\n"
            "    (o(X) :- findall(Y, member(Y, [N, 9]), [X|_])),\n"
            "    (a(L) :- lists:append([N], [N], L)),\n"
            "    (v(G) :- G),\n"
            "    (n(X) :- dif(X, N))], S, S).\n"
            "gen(3).\n"))
        assert self._rows(m, "s", 1) == [([1, 3],)]
        assert self._rows(m, "o", 1) == [(3,)]
        assert self._rows(m, "a", 1) == [([3, 3],)]
        assert len(self._rows(m, "v", 1, True)) == 1
        assert len(self._rows(m, "n", 1, 4)) == 1
        assert self._rows(m, "n", 1, 3) == []

    def test_clausal_variables_shared_between_head_and_body(self, tmp_path):
        m = self._load(tmp_path, "te_rule_shared_vars", (
            "term_expansion(wrap(F), (wrapped(X, Y) :- Y = F-X), S, S).\n"
            "wrap(f).\n"))
        assert self._rows(m, "wrapped", 2, 1) == [(("-", "f", 1),)]

    def test_clausal_a_rule_built_with_univ(self, tmp_path):
        """The ISO idiom: an alias predicate made from data."""
        m = self._load(tmp_path, "te_rule_univ", (
            "term_expansion(alias_of(New, Old), (H :- B), S, S) :-\n"
            "    H =.. [New, X], B =.. [Old, X].\n"
            "p(1).\np(2).\n"
            "alias_of(q, p).\n"))
        assert self._rows(m, "q", 1) == [(1,), (2,)]

    # A built clause is lowered by the front end's own clause lowering, so
    # what it refuses in a written clause it refuses here, at load, with the
    # same words.

    def test_clausal_an_if_then_in_a_built_rule_is_refused(self, tmp_path):
        with pytest.raises(SyntaxError, match="cut-free"):
            self._load(tmp_path, "te_rule_if_then", (
                "term_expansion(pd(X), (pd2(X) :- (X > 0 -> true ; fail)), S, S).\n"
                "pd(1).\n"))

    @pytest.mark.parametrize("goal, exc", [
        pytest.param(g, e, id=g) for g, e in [
            ("\\+ X > 1", SyntaxError), ("once(X > 0)", SyntaxError),
            ("forall(X > 0, true)", LogicException),
            ("call_nth(X > 0, 1)", LogicException),
            ("setup_call_cleanup(true, X > 0, true)", LogicException),
            ("call_cleanup(X > 0, true)", LogicException)]])
    def test_clausal_a_non_monotone_goal_in_a_built_rule_is_refused(
            self, tmp_path, goal, exc):
        """Clausal Prolog refuses \\+/1, once/1, forall/2, call_nth/2,
        setup_call_cleanup/3 and call_cleanup/2 from 2.0 (operator rulings
        2026-11-28), built as written, at load: \\+ and once/1 by the front
        end (SyntaxError); the four names a file may define by the goal
        compiler, once the file is known not to define them
        (existence_error(procedure, Name/Arity))."""
        with pytest.raises(exc, match="is not provided in Clausal Prolog"):
            self._load(tmp_path, "te_rule_non_monotone", (
                f"term_expansion(pd(X), (pd2(X) :- {goal}), S, S).\n"
                "pd(1).\n"))

    def test_clausal_a_number_in_a_built_body_is_refused(self, tmp_path):
        with pytest.raises(SyntaxError,
                           match=r"7 is not callable \(ISO type_error\(callable, 7\)\)"):
            self._load(tmp_path, "te_rule_number_goal", (
                "term_expansion(pd(X), (pd2(X) :- true, 7), S, S).\n"
                "pd(1).\n"))

    def test_clausal_an_unbound_built_head_is_refused(self, tmp_path):
        with pytest.raises(SyntaxError, match="instantiation_error"):
            self._load(tmp_path, "te_rule_unbound_head", (
                "term_expansion(pd(_), (_ :- true, true), S, S).\n"
                "pd(1).\n"))

    def test_clausal_a_returned_grammar_rule_is_refused(self, tmp_path):
        """Expansion runs after DCG translation, so a grammar rule handed
        back is not translated; it is refused, never stored as a (-->)/2
        fact."""
        with pytest.raises(LogicException, match="grammar rule"):
            self._load(tmp_path, "te_rule_dcg", (
                "term_expansion(word(W), (greeting --> [W]), S, S).\n"
                "word(hello).\n"))

    # ── imported predicates in the body ─────────────────────────────────

    def test_clausal_a_built_body_calls_an_imported_predicate(self, tmp_path):
        m = self._load(tmp_path, "te_rule_import_clausal", (
            ":- use_module(library(re), [match/2]).\n"
            "term_expansion(pattern(P), (ok(S) :- match(P, S)), St, St).\n"
            'pattern("a+").\n'))
        assert len(self._rows(m, "ok", 1, ("$chars", "aaa"))) == 1
        assert self._rows(m, "ok", 1, ("$chars", "b")) == []

    def test_seam_a_built_body_calls_an_imported_predicate(self, tmp_path):
        m = self._load(tmp_path, "te_rule_import_seam", (
            "-private([pattern(_), ok(_)])\n"
            "-import_from(regex, [match])\n"
            "term_expansion(pattern(P), (ok(S) <- match(P, S)), St, St) <- True\n"
            'pattern("a+"),\n'), suffix=SEAM)
        assert len(self._rows(m, "ok", 1, ("$chars", "aaa"))) == 1
        assert self._rows(m, "ok", 1, ("$chars", "b")) == []

    def test_seam_an_imported_name_builds_its_cell_in_data_position(self, tmp_path):
        """Not term-expansion only: ``X is match(..)`` with ``match``
        imported from a bare-named module (``regex``, not ``py.re``) built
        nothing -- TypeError: 'ModulePredicate' object is not callable."""
        m = self._load(tmp_path, "te_imported_name_data", (
            "-private([p(_)])\n"
            "-import_from(regex, [match])\n"
            'p(X) <- (X is match("a", "b"))\n'), suffix=SEAM)
        assert self._rows(m, "p", 1) == [
            (("match", ("$chars", "a"), ("$chars", "b")),)]

    # ── repro 3: a head pattern matches a fact, not a rule's head ────────

    def test_clausal_a_head_pattern_does_not_drop_a_rule_body(self, tmp_path):
        m = self._load(tmp_path, "te_head_pattern_rule", (
            "term_expansion(pd(D, Y, M), [pd(D, Y, M), seen(D)], S, S).\n"
            "pd(D, Y, M) :- D = x, Y = 1, M = 2.\n"
            "pd(q, 3, 4).\n"))
        assert self._rows(m, "pd", 3) == [("x", 1, 2), ("q", 3, 4)]
        assert self._rows(m, "seen", 1) == [("q",)]     # the fact only

    def test_seam_a_head_pattern_does_not_drop_a_rule_body(self, tmp_path):
        m = self._load(tmp_path, "te_head_pattern_rule_seam", (
            "-private([pd(_a, _b), seen(_), x, q])\n"
            "term_expansion(pd(D, Y), [pd(D, Y), seen(D)], S, S) <- True\n"
            "pd(D, Y) <- (D is x, Y is 1)\n"
            "pd(q, 3),\n"), suffix=SEAM)
        assert self._rows(m, "pd", 2) == [("x", 1), ("q", 3)]
        assert self._rows(m, "seen", 1) == [("q",)]

    def test_clausal_suppressing_by_head_pattern_keeps_rules(self, tmp_path):
        m = self._load(tmp_path, "te_suppress_head_only", (
            "term_expansion(debug(_), [], S, S).\n"
            "debug(trace_on).\n"
            "debug(X) :- X = verbose.\n"))
        assert self._rows(m, "debug", 1) == [("verbose",)]

    def test_clausal_suppressing_rules_takes_the_clause_pattern(self, tmp_path):
        m = self._load(tmp_path, "te_suppress_rules", (
            "term_expansion(debug(_), [], S, S).\n"
            "term_expansion((debug(_) :- _), [], S, S).\n"
            "debug(trace_on).\n"
            "debug(X) :- X = verbose.\n"
            "keep(a).\n"))
        assert not self._defined(m, "debug", 1)
        assert self._rows(m, "keep", 1) == [("a",)]

    def test_seam_suppressing_with_the_clause_pattern(self, tmp_path):
        m = self._load(tmp_path, "te_suppress_seam", (
            "-private([debug(_), keep(_), trace_on, verbose, a])\n"
            "term_expansion((debug(_) <- _), [], S, S) <- True\n"
            "debug(trace_on),\n"
            "debug(X) <- (X is verbose)\n"
            "keep(a),\n"), suffix=SEAM)
        assert not self._defined(m, "debug", 1)
        assert self._rows(m, "keep", 1) == [("a",)]

    # ── repro 4: a whole-clause pattern matches a rule ──────────────────

    def test_clausal_a_whole_clause_pattern_matches_a_rule(self, tmp_path):
        m = self._load(tmp_path, "te_whole_clause", (
            "term_expansion((p(X) :- B), [(p(X) :- B), (q(X) :- B)], S, S).\n"
            "p(X) :- X = 1.\n"
            "p(2).\n"))
        assert self._rows(m, "p", 1) == [(1,), (2,)]
        assert self._rows(m, "q", 1) == [(1,)]           # the rule only

    def test_clausal_a_whole_clause_pattern_with_any_head(self, tmp_path):
        m = self._load(tmp_path, "te_whole_clause_any", (
            "term_expansion((H :- B), [(H :- B), traced(H)], S, S).\n"
            "p(X) :- X = 1.\n"
            "r(_) :- fail.\n"))
        assert self._rows(m, "p", 1) == [(1,)]
        assert sorted(cell_functor(r[0]) for r in self._rows(m, "traced", 1)) \
            == ["p", "r"]

    def test_seam_a_whole_clause_pattern_matches_a_rule(self, tmp_path):
        """In the seam a fact is the clause ``H <- True``, so the pattern
        matches the fact too, with ``B = True``."""
        m = self._load(tmp_path, "te_whole_clause_seam", (
            "-private([p(_), twin(_), r(_)])\n"
            "term_expansion((p(X) <- B), [(p(X) <- B), (twin(X) <- B)], S, S) <- True\n"
            "p(X) <- (X is 1)\n"
            "p(2),\n"
            "r(X) <- (X is 3, p(X))\n"), suffix=SEAM)
        assert self._rows(m, "p", 1) == [(1,), (2,)]
        assert self._rows(m, "twin", 1) == [(1,), (2,)]
        assert self._rows(m, "r", 1) == []

    def test_seam_a_whole_clause_pattern_on_a_conjunction_body(self, tmp_path):
        m = self._load(tmp_path, "te_whole_clause_seam_conj", (
            "-private([p(_), twin(_), r(_)])\n"
            "term_expansion((p(X) <- (A, B)), [(p(X) <- (A, B)), (twin(X) <- (B, A))],\n"
            "               S, S) <- True\n"
            "r(1),\nr(2),\n"
            "p(X) <- (r(X), X > 1)\n"), suffix=SEAM)
        assert self._rows(m, "p", 1) == [(2,)]
        assert self._rows(m, "twin", 1) == [(2,)]

    def test_clausal_a_rule_in_the_final_list_is_a_rule(self, tmp_path):
        m = self._load(tmp_path, "te_rule_in_final", (
            "term_expansion(color(C), color(C),\n"
            "               module_expansion_state(I, F, S),\n"
            "               module_expansion_state(I, [(named(C, N) :- N = C) | F], S)).\n"
            "color(red).\n"))
        assert self._rows(m, "named", 2, "red") == [("red",)]

    # ── regex named groups: a built rule's groups do not bind ───────────

    def test_regex_groups_bind_in_the_clause_handed_back_not_in_the_copy(
            self, tmp_path):
        """docs/term_expansion.md (Gotchas): a clause handed back unchanged
        keeps its variable names, so its named groups bind; a clause the rule
        builds has none -- documented limitation, kept."""
        m = self._load(tmp_path, "te_rule_regex_groups", (
            ":- use_module(library(re), [match/2]).\n"
            "term_expansion((year(Y) :- B), [(year(Y) :- B), (copy(Y) :- B)], S, S).\n"
            'year(YEAR) :- match("(?P<YEAR>\\\\d{4})", "2026").\n'))
        assert self._rows(m, "year", 1) == [(("$chars", "2026"),)]
        [(copied,)] = self._rows(m, "copy", 1)
        assert isinstance(copied, Var)                  # not bound


# ── Written vs built: the same body, as text and as a term_expansion/4 answer ─
#
# A clause a rule builds is lowered by the very lowering a written clause
# gets (the native front end's for .clausal/.pl, the seam's body shapes for
# the seam), so each shape below must answer the same both ways.  A new
# body construct that one route lowers and the other does not fails here.

#: (id, body text over X and R, inputs for X).  ``.clausal``.
_EQUIVALENT_BODIES_CLAUSAL = [
    ("unify", "R = X", [1, "a"]),
    ("disjunction", "(R = a ; R = b)", [1]),
    ("comparison", "X > 0, R = pos", [1, -1]),
    ("dif", "dif(X, 1), R = not_one", [1, 2]),
    ("findall", "findall(Y, member(Y, [X, X]), R)", [1]),
    ("setof", "setof(Y-Z, member(Y-Z, [2-b, 1-a]), R)", [1]),
    ("bagof_caret", "bagof(Y, Z^member(Y-Z, [1-a, 2-b]), R)", [1]),
    ("call_var", "G = (R = X), call(G)", [1]),
    ("var_goal", "G = (R = X), G", [1]),
    ("catch", "catch(throw(oops), E, R = caught(E))", [1]),
    ("if_reif", "if_(X = 1, R = one, R = other)", [1, 2]),
    ("if_reif_or", "if_((X = 1 ; X = 2), R = small, R = big)", [1, 3]),
    ("clpq", "{R = X + 1}", [1]),
    ("string", 'R = "abc"', [1]),
    ("partial_list", "R = [X | T], T = [y]", [1]),
    ("builtin", "atom_length(abc, N), R = N", [1]),
    ("library_qualified", "lists:append([X], [z], R)", [1]),
    ("arith", "R is X * 2 + 1", [3]),
    ("nil_goal", "catch([], error(F, _), R = F)", [1]),
    ("call_n", "call(member(R), [X, q])", [1]),
    ("true_fail", "(fail ; true), R = t", [1]),
    ("nested_meta", "findall(Y, (member(Y, [1, 2, 3]), dif(Y, X)), R)", [2]),
]

#: ``.pl``: what may cut, and a special-form goal holding a variable
#: (converted when it is CALLED, ISO 7.6.2).  Clausal Prolog refuses
#: \\+/once/forall from 2.0 (operator ruling 2026-11-28), so their rows
#: are here.
_EQUIVALENT_BODIES_PL = [
    ("negation", "\\+ X = 1, R = not_one", [1, 2]),
    ("once", "once(member(R, [X, z]))", [1]),
    ("forall", "forall(member(Y, [1, 2]), Y > X), R = all", [0, 1]),
    ("nested_meta", "findall(Y, (member(Y, [1, 2, 3]), \\+ Y = X), R)", [2]),
    ("cut", "member(R, [X, b]), !", [1]),
    ("if_then_else", "( X > 0 -> R = pos ; R = neg )", [1, -1]),
    ("cut_in_var_goal", "G = !, findall(Y, (member(Y, [1, 2]), G), R)", [1]),
    ("unify", "R = X", [1]),
]

#: The seam: (id, body text over X and R, inputs).
_EQUIVALENT_BODIES_SEAM = [
    ("s_unify", "(R is X)", [1]),
    ("s_conjunction", "(X > 0, R is pos)", [1, -1]),
    ("s_disjunction", "(R is a or R is b)", [1]),
    ("s_negation", "(not X == 1, R is not_one)", [1, 2]),
    ("s_findall", "findall(Y, member(Y, [X, X]), R)", [1]),
    ("s_once", "once(member(R, [X, z]))", [1]),
    ("s_arith", "(R == X * 2 + 1)", [3]),
    ("s_call", "(G is (R is X), call(G))", [1]),
]


def _normal(term, names=None):
    """*term* with each unbound variable numbered by first occurrence, and
    an error term reduced to its formal (the context names the predicate)."""
    from clausal.logic.variables import is_var
    names = {} if names is None else names
    t = deref(term)
    if is_var(t):
        return ("$VAR", names.setdefault(id(t), len(names)))
    if type(t).__name__ == "SegList":         # a list built with an open tail
        t = list(t)
    if isinstance(t, list):
        out = []
        for e in t:
            if type(e).__name__ == "StarUnpack":     # an open tail [... | T]
                tail = _normal(e.value, names)
                if isinstance(tail, list):
                    out.extend(tail)
                else:
                    out.append(("$TAIL", tail))
            else:
                out.append(_normal(e, names))
        return out
    if isinstance(t, tuple):
        if len(t) == 3 and t[0] == "error":
            return ("error", _normal(t[1], names))
        return tuple(_normal(e, names) for e in t)
    return t


def _equivalence_rows(mod, shapes):
    lm = mod.__dict__["$module"]
    rows = {}
    for sid, _body, inputs in shapes:
        for x in inputs:
            for which in ("w", "b"):
                R = Var()
                try:
                    out = [_normal(R) for _ in call(which, sid, x, R, module=lm)]
                except LogicException as e:
                    out = ("raised", _normal(e.term))
                rows.setdefault((sid, x), {})[which] = out
    return rows


def _equivalence_source(shapes, written, built, prelude=""):
    lines = [prelude]
    for sid, body, _inputs in shapes:
        lines.append(written.format(sid=sid, body=body))
    for sid, body, _inputs in shapes:
        lines.append(built.format(sid=sid, body=body))
    return "\n".join(lines) + "\n"


class TestWrittenAndBuiltClausesAgree:
    """Each body shape, written as text and built by a rule, answers the
    same.  The table is the gate against drift between the two routes."""

    def _check(self, tmp_path, name, suffix, shapes, source):
        path = tmp_path / f"{name}{suffix}"
        path.write_text(source)
        mod = _load_module(name, str(path))
        rows = _equivalence_rows(mod, shapes)
        differ = {k: v for k, v in rows.items() if v["w"] != v["b"]}
        assert not differ, differ
        return rows

    def test_clausal(self, tmp_path):
        source = _equivalence_source(
            _EQUIVALENT_BODIES_CLAUSAL,
            "w({sid}, X, R) :- {body}.",
            "shape({sid}, X, R, ({body})).",
            prelude=(":- use_module(library(reif)).\n"
                     ":- use_module(library(clpq)).\n"
                     "term_expansion(shape(K, X, R, B), (b(K, X, R) :- B), S, S).\n"))
        rows = self._check(tmp_path, "te_agree_clausal", ".clausal",
                           _EQUIVALENT_BODIES_CLAUSAL, source)
        # A few rows read in full, so the table cannot pass by both routes
        # failing alike.
        assert rows[("if_reif", 1)]["b"] == ["one"]
        assert rows[("clpq", 1)]["b"] != []
        assert rows[("var_goal", 1)]["b"] == [1]
        assert rows[("library_qualified", 1)]["b"] == [[1, "z"]]

    def test_pl(self, tmp_path):
        source = _equivalence_source(
            _EQUIVALENT_BODIES_PL,
            "w({sid}, X, R) :- {body}.",
            "shape({sid}, X, R, ({body})).",
            prelude="term_expansion(shape(K, X, R, B), (b(K, X, R) :- B), S, S).\n")
        rows = self._check(tmp_path, "te_agree_pl", ".pl",
                           _EQUIVALENT_BODIES_PL, source)
        assert rows[("cut", 1)]["b"] == [1]
        assert rows[("cut_in_var_goal", 1)]["b"] == [[1]]

    def test_seam(self, tmp_path):
        source = _equivalence_source(
            _EQUIVALENT_BODIES_SEAM,
            "w({sid}, X, R) <- {body}",
            "shape({sid}, X, R, ({body})),",
            prelude=("-private([w(_k, _x, _r), b(_k, _x, _r), shape(_k, _x, _r, _b),\n"
                     "          {ids}, pos, a, b, z, not_one])\n"
                     "term_expansion(shape(K, X, R, B), (b(K, X, R) <- B), S, S) <- True\n"
                     ).format(ids=", ".join(s for s, _b, _i in _EQUIVALENT_BODIES_SEAM)))
        rows = self._check(tmp_path, "te_agree_seam", SEAM,
                           _EQUIVALENT_BODIES_SEAM, source)
        assert rows[("s_disjunction", 1)]["b"] == ["a", "b"]

    def test_seam_a_bare_variable_goal_is_refused_both_ways(self, tmp_path):
        from clausal.logic.compiler.terms_to_goalop import BareGoalVariableError
        for name, src in (
                ("te_bare_var_written", "-private([w(_)])\nw(G) <- G\n"),
                ("te_bare_var_built",
                 "-private([mk, b(_)])\n"
                 "term_expansion(mk, (b(G) <- G), S, S) <- True\nmk,\n")):
            path = tmp_path / f"{name}{SEAM}"
            path.write_text(src)
            with pytest.raises(BareGoalVariableError):
                _load_module(name, str(path))

    def test_clausal_refusals_agree(self, tmp_path):
        """What the front end refuses written, it refuses built, at load:
        a string or list goal, a cut in a call/1 argument, a ``$`` name,
        an unrepresentable name, and (from 2.0) \\+ and once/1.  (A built
        forall/2, a name a file may define, is refused at load by the goal
        compiler instead: test_clausal_a_non_monotone_goal_in_a_built_rule_is_refused.)"""
        for i, body in enumerate(['"ab"', "[a]", "call((true, !))",
                                  "'$foo'(1)", "'True'", "\\+ true",
                                  "once(true)"]):
            written = tmp_path / f"te_refuse_w{i}.clausal"
            written.write_text(f"w :- {body}.\n")
            with pytest.raises(SyntaxError) as w_exc:
                _load_module(f"te_refuse_w{i}", str(written))
            built = tmp_path / f"te_refuse_b{i}.clausal"
            built.write_text(
                f"term_expansion(mk, (b :- {body}), S, S).\nmk.\n")
            with pytest.raises(SyntaxError) as b_exc:
                _load_module(f"te_refuse_b{i}", str(built))
            # The written refusal, without its ``(file, line N)`` suffix.
            written_reason = re.sub(r" \([^()]*, line \d+\)$", "",
                                    str(w_exc.value))
            written_reason = re.split(r"\.clausal:\d+: ", written_reason)[-1]
            assert written_reason in str(b_exc.value), (body, w_exc.value, b_exc.value)

    def test_clausal_the_directives_reach_a_bytecode_cache_hit(self, tmp_path):
        """The second load reads the cached bytecode and re-lowers only the
        directives; a built ``if_/3`` still needs library(reif)'s."""
        path = tmp_path / "te_agree_cached.clausal"
        path.write_text(
            ":- use_module(library(reif)).\n"
            "term_expansion(gen(N), (r(X, R) :- if_(X = N, R = y, R = n)), S, S).\n"
            "gen(1).\n")
        for _ in range(2):
            mod = _load_module("te_agree_cached", str(path))
            lm = mod.__dict__["$module"]
            R = Var()
            assert [deref(R) for _ in call("r", 2, R, module=lm)] == ["n"]
        assert list((tmp_path / "__pycache__").iterdir())


class _Deadline:
    """Fail, rather than hang, when the block runs past *seconds*: a
    partial-list head whose tail is not a clause variable loops forever."""

    def __init__(self, seconds):
        self.seconds = seconds

    def _expired(self, signum, frame):
        raise TimeoutError(f"no answer within {self.seconds}s (a loop)")

    def __enter__(self):
        import signal
        if not hasattr(signal, "SIGALRM"):
            pytest.skip("needs SIGALRM")
        self._old = signal.signal(signal.SIGALRM, self._expired)
        signal.setitimer(signal.ITIMER_REAL, self.seconds)
        return self

    def __exit__(self, *exc):
        import signal
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, self._old)
        return False


class TestBuiltPartialListHeads:
    """A built rule's ``[H|T]`` (a SegList at run time) is a list pattern
    whose tail is a clause variable, fresh at every call -- as written.
    Spliced in as the run-time SegList, the rule's own ``T`` was shared by
    every call and ``len([a, b, c], N)`` never answered."""

    def _answers(self, mod, pred, *args):
        lm = mod.__dict__["$module"]
        free = [a for a in args if isinstance(a, Var)]
        with _Deadline(10):
            return [tuple(_normal(v) for v in free)
                    for _ in call(pred, *args, module=lm)]

    def _both(self, tmp_path, name, suffix, written, built, *queries):
        path = tmp_path / f"{name}{suffix}"
        path.write_text(written + built)
        mod = _load_module(name, str(path))
        for pred, args in queries:
            w = self._answers(mod, "w_" + pred, *args())
            b = self._answers(mod, "b_" + pred, *args())
            assert w == b and w, (pred, w, b)

    _QUERIES = (("len", lambda: (["a", "b", "c"], Var())),
                ("app", lambda: ([1, 2], [3], Var())),
                ("app", lambda: (Var(), Var(), [1, 2])))

    def test_clausal(self, tmp_path):
        self._both(tmp_path, "te_partial_heads", ".clausal", (
            "w_len([], 0).\n"
            "w_len([_|T], N) :- w_len(T, M), N is M + 1.\n"
            "w_app([], L, L).\n"
            "w_app([H|T], L, [H|R]) :- w_app(T, L, R).\n"), (
            "term_expansion(gen, [b_len([], 0),\n"
            "                     (b_len([_|T], N) :- b_len(T, M), N is M + 1),\n"
            "                     b_app([], L, L),\n"
            "                     (b_app([H|T2], L2, [H|R]) :- b_app(T2, L2, R))],\n"
            "               S, S).\n"
            "gen.\n"), *self._QUERIES)

    def test_seam(self, tmp_path):
        self._both(tmp_path, "te_partial_heads_seam", SEAM, (
            "-private([gen, w_len(_a, _b), b_len(_a, _b),\n"
            "          w_app(_a, _b, _c), b_app(_a, _b, _c)])\n"
            "w_len([], 0),\n"
            "w_len([_, *T], N) <- (w_len(T, M), N == M + 1)\n"
            "w_app([], L, L),\n"
            "w_app([H, *T], L, [H, *R]) <- w_app(T, L, R)\n"), (
            "term_expansion(gen, [b_len([], 0),\n"
            "                     (b_len([_, *T], N) <- (b_len(T, M), N == M + 1)),\n"
            "                     b_app([], L, L),\n"
            "                     (b_app([H, *T2], L2, [H, *R]) <- b_app(T2, L2, R))],\n"
            "               S, S) <- True\n"
            "gen,\n"), *self._QUERIES)

    def test_clausal_a_list_goal_loads_as_written(self, tmp_path):
        """``[a|T]`` as a GOAL: written, the call of '.'/2; built, the same
        -- not a refusal naming an internal object."""
        path = tmp_path / "te_list_goal.clausal"
        path.write_text("w(T) :- [a|T].\n"
                        "term_expansion(mk, (b(T) :- [a|T]), S, S).\nmk.\n")
        mod = _load_module("te_list_goal", str(path))
        rows = {}
        for which in ("w", "b"):
            try:
                rows[which] = self._answers(mod, which, Var())
            except LogicException as e:
                rows[which] = _normal(e.term)
        assert rows["w"] == rows["b"], rows

    def test_a_refused_spliced_value_is_named_by_its_term(self):
        """A run-time value the reader has no spelling for, in a goal
        position, is refused by its term -- never ``<... Embedded object at
        0x...>``."""
        from fractions import Fraction
        from clausal.logic.term_expansion import _AnswerLowering
        lowering = _AnswerLowering(None, {"__file__": "x.clausal"})
        with pytest.raises(SyntaxError) as exc:
            lowering.clause("b", Fraction(1, 2), "term_expansion/4")
        assert "Fraction(1, 2) is not callable" in str(exc.value)
        assert "Embedded" not in str(exc.value)
