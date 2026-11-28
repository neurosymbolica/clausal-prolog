# Clausal Prolog — Reified If-Then-Else

Examples on this page are [Clausal Prolog](clausal_prolog.md) (`.clausal`), with
`if_/3` from `library(reif)`. Where the [seam](syntax.md) (Clausal's
Python-syntax surface) differs, the page says so.

## Overview

Clausal Prolog provides a **reified if-then-else** based on Neumerkel & Kral's `if_/3` ([arXiv:1607.01590](https://arxiv.org/abs/1607.01590)). Unlike Prolog's committed-choice `(->)/2`, reified ITE is **monotonic**: adding constraints can only restrict, never lose solutions. This is the same philosophy behind the use of [`dif/2`](constraints.md) instead of `\=`, and of [CLP(ℤ)](constraints.md#clp-integer-constraints) (`#=`) instead of ISO `is/2` arithmetic (see [Arithmetic](arithmetic.md)).

Clausal Prolog has no `!/0` (cut), no `(->)/2` (committed choice), and no `(*->)/2` (soft cut). The reified ITE is the only branching construct.

---

## Syntax

Load `library(reif)` and write `if_/3`:

```text
--8<-- "tests/fixtures/docs/misc_phase7_sigs.txt:if_signature"
```

`if_` is library(reif)'s `if_/3` (Scryer's): the condition must be
**reifiable** -- something that answers *true* or *false* (or both, each under
a constraint), never a plain goal that merely succeeds or fails.  A reifiable
condition is one of:

- a **reified equality** `X = Y` or **disequality** `dif(X, Y)` (reif's
  `=/3` and `dif/3`) -- compiled to the three-way branch below;
- a **conjunction** `(A, B)` or **disjunction** `(A ; B)` of reifiable
  conditions (reif's `','/3` and `;/3`):
  `if_(A, if_(B, Then, Else), Else)` and `if_(A, Then, if_(B, Then, Else))`;
- a **closure** called with one more argument, the truth value: `p_t(X)`
  when `p_t/2` exists (it binds its last argument to `true` or `false`),
  `memberd_t(E, Es)`, `call(C, X)`, or a variable bound to a closure at run
  time.  It runs as reif's own body, `p_t(X, T), if_(T = true, Then, Else)`
  (checking that `T` is a boolean), so every way the closure answers is a
  solution. clpz's reified comparisons are such closures: with
  `library(clpz)` loaded, `if_(X #= 3, ...)` and `if_(X #< 3, ...)` run
  `#=/3` and `#</3` (Scryer's clpz exports these two; `X #> 3`, like
  `X >= 3`, names no procedure and raises `existence_error`):

```clausal
:- use_module(library(reif)).

q(X, R) :-
    if_(memberd_t(X, [a, b]), R = yes, R = no).

% X = a, R = yes ; X = b, R = yes ; dif(X, a), dif(X, b), R = no
test("three answers") :-
    findall(X-R, q(X, R), [a-yes, b-yes, _-no]).

% The no answer carries dif(X, a) and dif(X, b), so binding X to a or b fails.
test("the third answer refuses a", fail) :-
    q(X, no),
    X = a.

test("the third answer refuses b", fail) :-
    q(X, no),
    X = b.
```

A plain goal is not a condition: like Scryer, Clausal Prolog calls it with
one more argument, the truth value, so `if_(atom(X), R = yes, R = no)` raises
`existence_error(procedure, atom/2)`. When the plain goal is semidet, define
the reified `p_t/2`: one clause per truth value, as `ge_t/3` below. (Clausal
Prolog refuses `\+` from 2.0, so `( atom(X), R = yes ; \+ atom(X), R = no )`
is ISO only, for a `.pl` module.)

The seam's `if_` takes the same conditions, spelled `X is Y`, `X is not Y`,
`A and B` and `A or B`, and also reifies the [CLP(ℤ)](constraints.md)
comparisons `==`, `!=`, `<`, `<=`, `>`, `>=` directly. A seam condition that
is not reifiable -- a plain goal `p(X)` with no `p/2`, `not G`, `X in L`,
`once(G)`, a type test such as `atom(X)`, a literal `True` -- is refused when
the file loads, with a `SyntaxError` naming the predicate and line and the
reified form to write instead.  (Until 2026-10-01 the seam ran such a
condition as a soft cut: every solution of the condition, the else branch
only when there were none.  That is not monotone, and it is gone.)

A unification with a partial list, `if_(X = [a|T], ...)`, is reif's `=/3`:
with `X = [a, b]` it answers the then branch (`T = [b]`) and the else branch
(`dif(T, [b])`), as Scryer does.

In a seam DCG or EDCG body, `if_` also works as a grammar body; its condition
must be a `{Goal}` block (it consumes no input), with `Goal` reifiable:
`if_({V == 1}, [y], [z])`.  A grammar body as the condition (`if_([x], ...)`)
is refused for the same reason. Clausal Prolog's `library(reif)` has no
grammar-body `if_//3`: `g(V) --> if_({V = 1}, [y], [z]).` calls an undefined
`if_/5`; put the `if_/3` inside `{...}` instead.

All three arguments are required.

`if_/3` is also a predicate. A written `if_` goal is compiled in place, and
the import defines `if_/3` with the same meaning for the goals the compiler
never sees: `call(if_(C, T, E))`, `G = if_(C, T, E), G`,
`call(if_, C, T, E)`, or a lambda whose body is an `if_`. Its arms run in
the caller's module, like the compiled form's.

```clausal
:- use_module(library(reif)).
:- use_module(library(lambda)).

flags(Xs, Ks) :-
    maplist(\X^K^if_(X = a, K = yes, K = no), Xs, Ks).

test("if_ in a lambda") :-
    flags([a, b], [yes, no]).

test("a called if_") :-
    G = if_(b = a, R = yes, R = no),
    call(G),
    R == no.
```

### In a `.pl` file: library(reif)'s `if_/3`

A `.pl` file on the native front end (`CLAUSAL_PL_FRONTEND=native`) that
imports `library(reif)` gets Scryer's `if_(If_1, Then_0, Else_0)`: `If_1` is
a CLOSURE called with one more argument, the truth value, and the branch
follows it (`instantiation_error` when it is unbound,
`type_error(boolean, T)` when it is neither `true` nor `false`).
`if_(X = Y, ...)` and `if_(dif(X, Y), ...)` compile to the reified branch
above, and `if_((A, B), ...)`/`if_((A ; B), ...)` are unfolded as reif's
`','/3` and `;/3`. A cut in a branch is local to that branch, as in
Scryer: reif's `if_/3` calls its branches, so
`( if_(1 = 1, (!, R = cut), R = no) ; R = alt )` answers `cut`, then `alt`.
Without the import `if_` is an ordinary (undefined) call,
as in Scryer. A `.clausal` file behaves the same way, and the seam's `if_` has
the same meaning (see above): a .pl or .clausal
`if_(memberd_t(X, [a, b]), R = yes, R = no)` and the seam
`if_(memberd_t(X, [a, b]), R is yes, R is no)` give the same three answers.

### The old spelling, `If/3`

In the seam, `if_` was once spelled `If`.  That spelling is TitleCase, which has no role in
seam code, so a seam file carrying it no longer loads: the TitleCase lint raises
a located `SyntaxError` at the first `If(...)` naming the rewrite
(`If` -> `if_`).  Nothing in the library emits it: the
[reifier](reflection.md)'s renderer writes `if_`, so a round-trip through
`reify_source`/`render_source` migrates a clause for you.

### Examples

**Ground branching — one answer.** A comparison is not itself a
condition here, so give it a reified closure, `ge_t/3`, whose last argument
is the truth value. (The seam writes the condition directly, `X >= 0`.)

```clausal
:- use_module(library(reif)).
:- use_module(library(clpz)).

ge_t(X, Y, true) :- X #>= Y.
ge_t(X, Y, false) :- X #< Y.

classify(X, L) :-
    if_(ge_t(X, 0), L = positive, L = negative).

test("ground") :-
    classify(5, P), P == positive,
    classify(-2, N), N == negative.

test("open: both branches, each under a constraint") :-
    findall(L, classify(_, L), [positive, negative]).
```

**Undetermined branching — explores both paths:**
```clausal
:- use_module(library(reif)).

check(X, R) :-
    if_(X = 1, R = equal, R = different).

test("two answers") :-
    findall(R, check(_, R), [equal, different]).

test("the else answer carries dif(X, 1)", fail) :-
    check(X, different),
    X = 1.
```

when `X` is unbound, this produces two solutions: `X = 1, R = equal` and `dif(X, 1), R = different`.
From Python, in a `.seam` file:

```python
# in a .seam file
[R for R in --check(_, R)]      # ['equal', 'different']
```

(Exporting `X` too would raise `ResidualConstraints` on the second answer: a
seam export must be a value, and there `X` is unbound under `dif`.)

**Nested ITE:**
```clausal
:- use_module(library(reif)).
:- use_module(library(clpz)).

ge_t(X, Y, true) :- X #>= Y.
ge_t(X, Y, false) :- X #< Y.

grade(S, G) :-
    if_(ge_t(S, 90), G = 'A', if_(ge_t(S, 80), G = 'B', G = 'C')).

test("grades") :-
    grade(95, A), A == 'A',
    grade(85, B), B == 'B',
    grade(10, C), C == 'C'.
```

---

## How It Works

### The three-valued decision

The core insight is **reification**: instead of a goal simply succeeding or failing, the compiler first asks "is the outcome already determined?" This produces three possible answers:

| Result | Meaning | Action |
|---|---|---|
| `True` | Condition is ground-satisfied | Run then branch (deterministic) |
| `False` | Condition is ground-violated | Run else branch (deterministic) |
| `None` | Undetermined (has unbound variables) | Explore both branches with constraints |

For ground cases, this is as efficient as a simple `if`. For undetermined cases, both paths are explored via backtracking with the appropriate constraints attached:

- **Then path**: unify/constrain the condition to hold, then run the then branch
- **Else path**: constrain the condition to *not* hold (via `dif/2` or negated FD constraint), then run the else branch

This is a direct translation of Neumerkel's `(=)/3` and `if_/3`.

### Reified comparisons

A reified comparison gets the three-way check. The first two rows are the
Clausal Prolog conditions; the column shows the seam's spelling, and the
CLP(ℤ) rows are seam-only conditions (Clausal Prolog writes those as a
closure, like `ge_t/3` above):

| Condition (seam spelling) | Reified via | Undetermined: then path | Undetermined: else path |
|---|---|---|---|
| `X = Y` (`X is Y`) | `reify_eq` | `unify(X, Y)` | `dif(X, Y)` |
| `dif(X, Y)` (`X is not Y`) | `reify_eq` (inverted) | `dif(X, Y)` | `unify(X, Y)` |
| `X == Y` | `reify_fd("eq")` | `fd_eq(X, Y)` | `fd_ne(X, Y)` |
| `X != Y` | `reify_fd("ne")` | `fd_ne(X, Y)` | `fd_eq(X, Y)` |
| `X < Y` | `reify_fd("lt")` | `fd_lt(X, Y)` | `fd_ge(X, Y)` |
| `X <= Y` | `reify_fd("le")` | `fd_le(X, Y)` | `fd_gt(X, Y)` |
| `X > Y` | `reify_fd("gt")` | `fd_gt(X, Y)` | `fd_le(X, Y)` |
| `X >= Y` | `reify_fd("ge")` | `fd_ge(X, Y)` | `fd_lt(X, Y)` |

A closure condition compiles to the closure call with the truth value
appended, `must_be(boolean, T)`, and this three-way check on `T = true`.
There is no other kind: a non-reifiable condition does not load.

---

## Reification Primitives

### `reify_eq(x, y, trail) -> bool | None`

Three-valued equality decision procedure in `clausal.logic.constraints`:

1. Deref both sides.
2. If `x is y` (identical objects) → `True`.
3. Sandbox-unify with occurs check (`_structural_unify_oc`).
4. If unification fails → `False` (structurally incompatible).
5. If unification succeeds with no trail growth → `True` (ground-equal).
6. If unification succeeds with trail growth → `None` (undetermined). Undo and return.

No side effects — the trail is always restored to its original state.

Handles `Var`, scalars (an atom is a `str`), cells (compound terms are plain tuples), and lists.

### `reify_fd(op, x, y, trail) -> bool | None`

Three-valued CLP(ℤ) comparison in `clausal.logic.clpfd`:

- `op` is one of `"eq"`, `"ne"`, `"lt"`, `"le"`, `"gt"`, `"ge"`.
- If both sides are ground (no unbound Vars after resolving arithmetic): evaluate and return `True`/`False`.
- Otherwise: return `None` (undetermined — needs FD constraints).

---

## Compiler Integration

The `if_(condition, then, else)` call syntax is parsed into an `IfExpr` AST node, which is handled in both `compile_goal` and `compile_goal_trampoline` in the [compiler](compiler.md).

### Generated code (reifiable equality condition)

For `if_(X = 1, R = yes, R = no)` (the seam's `if_(X is 1, R is 'yes', R is 'no')`):

```python
_reif_0 = _reify_eq(X_, 1, trail)
if _reif_0 is True:
    # then branch: R_ is 'yes'
    _m_0 = trail.mark()
    if unify(R_, "yes", trail):
        yield None  # solution
    trail.undo(_m_0)
elif _reif_0 is False:
    # else branch: R_ is 'no'
    _m_1 = trail.mark()
    if unify(R_, "no", trail):
        yield None
    trail.undo(_m_1)
else:
    # undetermined: explore both with constraints
    _m_2 = trail.mark()
    if unify(X_, 1, trail):        # then path: X = 1
        _m_3 = trail.mark()
        if unify(R_, "yes", trail):
            yield None
        trail.undo(_m_3)
    trail.undo(_m_2)
    if _dif(X_, 1, trail):         # else path: dif(X, 1)
        _m_4 = trail.mark()
        if unify(R_, "no", trail):
            yield None
        trail.undo(_m_4)
```

### Generated code (closure condition)

For `if_(memberd_t(X, Es), then_goal, else_goal)` the compiler emits the code
for `memberd_t(X, Es, T), must_be(boolean, T), if_(T = true, then_goal,
else_goal)`: the reified equality branch above, once per answer of the
closure.

### Trampoline mode

Both strategies compile the same reified branch; the then/else branches
compile in the enclosing strategy.

---

??? example "Python API"

    ```python
    from clausal.logic.variables import Var, Trail, deref, unify
    from clausal.logic.constraints import reify_eq
    from clausal.logic.clpfd import reify_fd
    
    trail = Trail()
    
    # Ground cases — deterministic
    assert reify_eq(1, 1, trail) is True
    assert reify_eq(1, 2, trail) is False
    
    # Undetermined — no bindings left behind
    x = Var()
    assert reify_eq(x, 42, trail) is None
    assert deref(x) is x  # x still unbound
    
    # CLP(ℤ) reification
    assert reify_fd("lt", 3, 5, trail) is True
    assert reify_fd("lt", 5, 3, trail) is False
    
    y = Var()
    assert reify_fd("eq", y, 3, trail) is None
    ```

    ---

## Why Not Committed Choice

Prolog's `( Cond -> Then ; Else )` is `once(Cond) -> Then ; Else` — it commits to the first solution of `Cond` and discards all alternatives. This is non-monotonic: adding constraints can lose solutions.

Classic example from the paper:

```prolog
memberchk(X, [1,2]), X = 2.   % fails! memberchk commits to X=1 (Prolog)
```

Goal reordering changes answers — a fundamental soundness problem. Even "soft cut" `(*->)/2` has the same issues.

Clausal Prolog avoids this entirely:

- **`if_` requires a reifiable condition**: ground cases are deterministic (no choicepoints), undetermined cases explore both branches with proper constraints, and a closure's every answer is explored.
- **A plain goal is not a condition**: the seam refuses it at load time rather than run it as a soft cut; Clausal Prolog's `if_/3` calls it with one more argument (the truth value), as library(reif) does.
- **No first-solution commitment**: from 2.0, Clausal Prolog refuses `once/1` (with `\+`/1, `forall/2`, `call_nth/2`, `setup_call_cleanup/3` and `call_cleanup/2`); write `if_/3` with a reifiable condition, or a predicate written to be deterministic. The seam's `once()` (below) and a `.pl` module's `once/1` remain.

The result is a system where goal reordering is always safe and adding constraints never loses solutions.

---

## `once()` — First-Solution Commitment

`once(goal)` is a builtin meta-predicate that commits to the first solution of `goal`. It compiles to a sub-generator with a `break` after the first yield:

```python
def _once_gen_0():
    <compiled goal with yield None as k_stmts>
    return; yield

_m_0 = trail.mark()
for _ in _once_gen_0():
    <k_stmts>        # bindings from goal are visible here
    break             # stop after first solution
trail.undo(_m_0)
```

Key properties:
- **Bindings escape**: unlike `\+`, bindings from the once'd goal are visible to the continuation.
- **Continuation backtracks normally**: `once(in_(X, [1, 2])), in_(Y, [a, b])` answers `X = 1, Y = a` and `X = 1, Y = b` — only `X` is committed, `Y` still backtracks.
- **Failing goal = no solutions**: if the inner goal has no solutions, the continuation is never reached.
- **Works in both simple and trampoline modes**: inner goal always compiles in simple mode (sub-generator pattern).

`once()` is the seam's spelling of ISO's `once/1`. It gives up monotonicity, so new code should prefer `if_/3` with a reifiable condition or a deterministic predicate. From release 2.0, Clausal Prolog (`.clausal`) refuses `once/1`, with `\+`/1, `forall/2`, `call_nth/2`, `setup_call_cleanup/3` and `call_cleanup/2` (operator rulings 2026-11-28): at load time, and at run time with `error(existence_error(procedure, once/1), _)`. The seam and `.pl` (full ISO) modules keep it. It is not an `if_` condition (it is a plain goal); commit inside a reified closure instead. See also [Control](control.md) for other control-flow predicates.

---

??? info "Test coverage"

    Tests are in `tests/test_reified_ite.py`.

    - **`reify_eq` unit tests** (20): identical var, ground equal/incompatible (int, str, type mismatch), undetermined (var-int, int-var, two vars), bound var equal/inequal, cells (same/different/different functor/with var), lists (same/different/with var), no side effects
    - **`reify_fd` unit tests** (10): ground eq/ne/lt/ge true/false, undetermined with vars
    - **Reified ITE equality** (6): ground true/false, undetermined explores both — simple + trampoline modes
    - **Reified ITE dif** (3): ground dif true/false, undetermined with swapped branches
    - **Reified ITE FD** (4): ground lt/eq true/false
    - **Non-reifiable conditions** : refused at load time (`tests/iso_l3/test_seam_if_requires_reifiable.py`)
    - **Control flow** (6): no-else (conjunction), nested ITE, binding preservation, conjunction body
    - **dif interaction** (2): pre-existing dif constraint, undetermined with compatible dif
    - **Import integration** (5): `.seam` file with ITE, memberd ground/absent/unbound/no-duplicates
    - **`once()` tests** (12): first solution only, failing goal, continuation backtracking, binding preservation, once-inside-if_, `.seam` file integration — simple + trampoline modes
    - **`once()` `.seam` integration** (1): `once_member.seam` fixture

---

*See also: [Constraints](constraints.md) — `dif/2` and CLP(ℤ) constraints used by reified ITE · [Tabling](tabling.md) — WFS negation for tabled predicates · [Lambdas](lambdas.md) — closures that can appear as ITE conditions.*
