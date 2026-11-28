# Exception Handling

Clausal Prolog provides structured exception handling via `throw/1`, `catch/3`, `catch_error/2`, `catch_recover/3`, `halt/0`, and `halt/1`. Error terms are ISO's `error(Formal, Context)`, with the context filled the way [Scryer](https://github.com/mthom/scryer-prolog) fills it (ISO first; where ISO is silent, Scryer — never SWI). Exceptions are implemented via Python's native exception mechanism.

The implementation lives in `clausal/logic/exceptions.py`.

!!! note "Clausal Prolog and the seam"

    Examples on this page are [Clausal Prolog](clausal_prolog.md)
    (`.clausal`), ISO Prolog syntax, unless they say otherwise. Python
    exceptions, `++` catchers and the Python-hosting examples belong to the
    [seam](syntax.md), Clausal's Python-syntax surface: only the seam
    escapes into Python, so those examples stay in seam syntax.

---

## Syntax

### throw/1

Raises an exception with a structured error term:

```text
--8<-- "tests/fixtures/docs/exceptions_sigs.txt:throw_1"
```

Any term can be thrown — strings, atoms, or structured error terms.

### catch_error/2

Catches any exception and binds the error term to a variable or pattern:

```clausal
test("catch_error/2 binds the ball") :-
    catch_error(throw(boom(42)), ERROR),
    ERROR == boom(42).
```

- **Goal** — the goal to execute; all solutions pass through if no exception
- **ERROR** — unified against the thrown term on exception; may be a variable (catches all) or a structured pattern (selective catch with no re-raise on mismatch)

`catch_error/2` never re-raises — it is equivalent to `catch(Goal, ERROR, true)` but with unified exception representation. Python exceptions appear as `ClassName(Message)` terms, identical in shape to logic `throw/1` terms. (It was spelled `Catch/2` before TitleCase names became a load-time error.)

### catch_recover/3

Like `catch_error/2` but with an explicit recovery goal:

```text
--8<-- "tests/fixtures/docs/exceptions_sigs.txt:catch_recover_3"
```

- **Goal** — the goal to execute
- **ERROR** — unified against the thrown term on exception
- **Recovery** — goal run after ERROR is bound; has access to ERROR's bindings

`catch_recover` never re-raises on pattern mismatch. For selective catch with re-raise on mismatch, use `catch/3`.

### catch/3

The standard form with selective matching and re-raise on mismatch:

```clausal
safe_div(X, Y, R) :-
    catch(R is X / Y,
          error(evaluation_error(zero_divisor), _),
          R = undefined).

test("safe_div by zero") :-
    safe_div(1, 0, R),
    R == undefined.

test("safe_div") :-
    safe_div(7, 2, R),
    R == 3.5.
```

`safe_div(1, 0, R)` gives `R = undefined`; `safe_div(7, 2, R)` gives `R = 3.5`.
The division is evaluated with `is/2`, which raises on a zero divisor. The
same division posted as a [CLP(ℤ)](constraints.md) constraint, `R #= X / Y`, does **not** raise: a zero
divisor inside a constraint makes it **fail**, so there is nothing to catch
(see [Arithmetic](arithmetic.md) and [Operators](operators.md)).

`catch(Goal, Catcher, Recovery)`:

- **Goal** — the goal to execute
- **Catcher** — a pattern unified against the thrown term; re-raises if no match
- **Recovery** — the goal to execute if the exception matches

In the seam, `catch/3` also intercepts **plain Python exceptions** raised inside the goal
(including from [`++()` escapes](python_integration.md)). These are wrapped as `ClassName(Message)` — a
term whose functor is the exception class name — so the catcher can match
them the same way as logic throw terms:

```seam
--8<-- "tests/fixtures/docs/exceptions_sigs.txt:catch_3"
```

If the Python exception does not match the catcher it is re-raised unchanged.

This holds wherever in the goal the exception is raised — in the clause that
wrote the `catch/3`, or several predicate calls down. Whether a handler is live
never depends on how the engine chose to compile the call.

`catch/3` protects **its Goal only** (ISO 7.8.9, as in Scryer). Once Goal has
succeeded, a ball thrown by the goals after the `catch/3` is not offered to its
Catcher; it goes to an enclosing `catch/3`, or out to the caller:

```clausal
--8<-- "tests/fixtures/docs/exceptions_examples.clausal:catch_3_goal_only"
```

When the goals after it fail back into Goal, the catch is active again while
Goal looks for its next answer: a ball Goal throws then is caught. A goal that
`freeze/2` or `when/2` wakes belongs to the goal whose binding woke it: woken
inside Goal it runs inside the catch, woken by a binding after the `catch/3` it
runs outside.

### `++` catchers: matching the Python exception object

This is a seam feature. The `ClassName(Message)` shape above matches by *spelling*. A catcher written
as a [`++()` escape](python_integration.md) instead matches the **original
Python exception object**:

```seam
risky(X) <- (X is ++int("nope"))

guarded_class(R) <- catch(risky(_A), ++ValueError, R is "caught")

guarded_msg(M) <- catch(risky(_B), ++ValueError(M), true)
```

- A catcher that evaluates to an exception **class** (`++ValueError`) matches
  by `isinstance` — Python semantics, so `++ArithmeticError` catches a
  `ZeroDivisionError` and `++Exception` catches any stray Python exception.
- A catcher that evaluates to an exception **instance** (`++ValueError(M)`)
  matches by `isinstance` on its type and unifies its `args` against the real
  exception's `args` — binding `M` to the actual message (as a string, the
  carrier `('$chars', text)`). Arity counts: a
  two-arg pattern only matches a two-arg exception.
- A `++` catcher never matches a logic `throw/1` ball, so it stays selective
  in both directions.

Prefer `++` catchers when writing for portability: the seam's ALL_CAPS
variable rule means a bare `ValueError(M)` catcher is a *functor* here but
reads as a **variable** under ISO's initial-capital rule, silently widening a
specific catcher to a catch-all if the code is ever translated outward. The
marked `++` form makes the Python-specific region visible, and a translator
must handle it deliberately.

The two things `catch/3` does **not** intercept are the signals that are
control flow rather than errors: `halt/0` and `halt/1` (`SystemExit`),
`KeyboardInterrupt`, and abandoning a solution iterator early (`GeneratorExit`).
Those are `BaseException`s and pass straight through any handler.

### halt/0, halt/1

```clausal
done :-
    halt.

done_with_code :-
    halt(1).
```

`halt` raises `SystemExit(0)`. `halt(N)` raises `SystemExit(N)`: run as a
program, `clausal -g 'halt(3).' f.clausal` exits with status 3. (The seam
writes halt/0 as `halt()`.)

---

## Unified Exception Representation

Both logic `throw/1` terms and Python exceptions are represented as plain
terms during catch. Python exceptions become the term
`ClassName(Message)` (the cell `('ClassName', message)` in Python) — the same
structural shape as any predicate term — so there is
no distinction between catching a logic throw and catching a Python exception.
This example is seam syntax, since only the seam raises Python exceptions:

```seam
-private([my_error(N)])

risky_int(X) <- (X is ++int("nope"))

test("a logic throw and a Python exception are caught alike") <- (
    catch_error(throw(my_error(42)), E1),
    E1 is my_error(42),
    catch_error(risky_int(_), E2),
    functor(E2, NAME, 1),           # E2 = 'ValueError'(Message)
    NAME is 'ValueError'
)
```

---

## Structured Error Terms

Clausal Prolog follows the [ISO Prolog](iso_prolog_compatibility_report.md) convention of wrapping errors in `error(ErrorTerm, Context)` compounds. Helper functions in `clausal.logic.exceptions` build these:

| Helper | Error term |
|---|---|
| `type_error(valid_type, culprit)` | `error(type_error(Type, Culprit), ...)` |
| `instantiation_error()` | `error(instantiation_error, ...)` |
| `existence_error(object_type, culprit)` | `error(existence_error(Type, Culprit), ...)` |
| `permission_error(op, type, culprit)` | `error(permission_error(Op, Type, Culprit), ...)` |
| `evaluation_error(kind)` | `error(evaluation_error(Kind), ...)` |
| `domain_error(domain, culprit)` | `error(domain_error(Domain, Culprit), ...)` |

The second argument of `error/2` is **what Scryer puts there**. The rule for
this engine's error terms: where Scryer and SWI-Prolog differ, follow Scryer.

- For a builtin, it is that builtin's predicate indicator:
  `error(type_error(atom,1),atom_length/2)`, `error(evaluation_error(zero_divisor),(/)/2)`.
- For a missing procedure, it is the missing indicator itself, whichever
  builtin found it missing: `error(existence_error(procedure,foo/1),foo/1)`.
  A database builtin refusing a target nothing declares (`assertz(foo(a))`
  when only `foo/2` is `-dynamic`) is not a missing procedure but a write to
  a static one — ISO 7.5.2 makes a user procedure static by default — so it
  raises `error(permission_error(modify,static_procedure,foo/1),assertz/1)`,
  the same term as for a declared static predicate: declare it
  `-dynamic(foo/1)` first.
- When there is no single culprit indicator, it is an unbound variable, as
  Scryer's own library code throws `error(E, _)`.

It is not SWI-Prolog's `context(Culprit, Message)`. Explanatory text stays off
the term. The one richer context is a syntax error's: text that does not
read (a `.pl` or `.clausal` file, `read_term/2,3`'s stream,
`term_to_atom/2`'s text, `number_chars/2`'s list) raises
`error(syntax_error(Kind), context(PI, Details))`, where `Kind` is Scryer's
atom for the same input (`incomplete_reduction`, `missing_quote`,
`unexpected_char`, ...) and `Details` lists `line(L)`, `column(C)` and,
when the reader knows them, `expected(What)` and `found(Token)` (operator
ruling 2026-10-24; see the [compatibility
report](iso_prolog_compatibility_report.md#error-terms) and Q3 of the
[open questions](iso_questions_for_ulrich.md)). Every builder takes the
context as text: `"atom_length/2"` gives
`atom_length/2`, `"solve/1: the goal is unbound"` gives `solve/1` with the
prose `the goal is unbound`, and text without a leading `Name/Arity` gives an
unbound variable with the whole text as prose. The prose is the Python
exception's `.message`, and `str()` prints it after the term, separated by
`": "`:

```text
Uncaught logic exception: error(instantiation_error,solve/1): the goal is unbound
```

The prose belongs to the Python exception. A term caught with `catch/3` is
exactly the Scryer term and carries no prose of its own; when it is thrown
again the new exception recovers the prose on a best-effort basis (it is kept
for the most recent error terms only).

```clausal
test("the formal term and the culprit indicator") :-
    catch(atom_length(1, _), error(type_error(T, V), _), true),
    T == atom,
    V == 1,
    catch(atom_length(1, _), error(_, PI), true),
    PI == atom_length/2.
```

The type, domain and kind names inside an error term are **atoms**. Under the
default `double_quotes` flag, `chars`, `"atom"` is a string, so a pattern written
`error(type_error("atom", _), _)` never matches and the error propagates past
the catch. Write bare `atom` (or `'atom'`). In the seam, a load-time
`ClausalStringInCatchPatternWarning` flags a double-quoted string at those
positions in the catcher of `catch/3`, `catch_recover/3` and `catch_error/2`;
a `.clausal` file gets no such warning.
The culprit (the last argument of `type_error/2` and its kin) is not judged:
it is the offending term itself, and may be a string.

### Reading an error term from Python

An error term is a plain **cell**: a tuple whose first element is the functor.
`clausal.cell_functor` and `clausal.cell_args` read it, and `clausal.make_cell`
builds one. In a `.seam` file, a goal in goal position raises
the uncaught error straight into the Python around it:

```seam
# errs.seam
from clausal import LogicException, cell_args, cell_functor

bad(N) <- atom_length(1, N)

def main():
    try:
        for N in --bad(N):
            pass
    except LogicException as e:
        print(e)                              # Uncaught logic exception: error(type_error(atom,1),atom_length/2)
        print(cell_functor(e.term))           # error
        formal, indicator = cell_args(e.term)
        print(formal, indicator)              # ('type_error', 'atom', 1) ('/', 'atom_length', 2)
        print(e.message)                      # None -- no prose for this error
```

(`python -c "import clausal, errs; errs.main()"`.) The same exception reaches
a plain `.py` caller of [`solve()`](python_integration.md#querying-from-python).

## Modifying a static predicate

`assertz/1`, `asserta/1` and `retract/1` work only on predicates declared
dynamic (`:- dynamic(counter/1).`) — declare first, then modify. A clause for a predicate that is
defined but not dynamic raises ISO's `permission_error`; `retract` of a
name nothing declares fails (ISO 8.9.3). A procedure nothing declares or
defines is the one difference between the surfaces: in a `.clausal` module
`assertz` creates it, dynamic, as ISO's assert does; in the seam it is static
by default and `assertz` raises `permission_error` (the
[`assert_creates_dynamic`](flags.md#assert_creates_dynamic) flag). Uncaught,
the error is the same term on both surfaces. The hint at the end of its
message names the declaration in the spelling of the surface the predicate
is defined in: `:- dynamic(fixed/1).` for a `.clausal` or `.pl` file,
`-dynamic(fixed/1)` for the seam. From a `.clausal` file:

```text
Uncaught logic exception: error(permission_error(modify,static_procedure,fixed/1),assertz/1): fixed/1 is a static procedure — declare it :- dynamic(fixed/1). to modify it at runtime
```

```clausal
:- dynamic(counter/1).

counter(0).
fixed(1).

test("a dynamic predicate accepts assertz") :-
    assertz(counter(1)),
    findall(C, counter(C), [0, 1]).

test("a static one raises permission_error") :-
    catch(assertz(fixed(2)), error(permission_error(M, T, PI), _), true),
    M == modify,
    T == static_procedure,
    PI == fixed/1.
```

In the seam, a name the module neither defines nor declares is refused
before it gets that far: the goal cannot be built at all. In a `.clausal`
file, `assertz(newp(1)), newp(1)` succeeds: the assert creates `newp/1`.

---

## Raising well-formedness guards in library code

Shared library predicates (a project's `library/` modules, for example) often want to
**raise** on malformed input — a non-ground term, the wrong shape, the wrong type —
rather than *fail logically*. Logical failure inside a `findall` is indistinguishable
from a legitimate empty result: the `findall` collapses to `[]`, a downstream
aggregation (`max_list`, etc.) returns its default, and a wrong verdict propagates
silently with nothing to locate. A raised exception, by contrast, travels out of the
`findall` and lands on the loud, well-diagnosed **RAISED** channel — the same channel a
Python-side exception reaches.

No special primitive is needed: `throw/1` **already** does this, and an exception thrown
inside a `findall` body propagates out of it rather than being swallowed as a logical
failure. Write the guard as an ordinary clause that `throw`s when the input is
malformed. (In the seam, declare the error functor in `-private([...])` so it constructs a term under
the [strict-atoms default](strict-atoms-migration.md) instead of tripping the
undeclared-atom guard; a `.clausal` file needs no declaration.)

```clausal
is_ymd_triple([Y, M, D]) :-
    integer(Y),
    integer(M),
    integer(D).

window_days_used(REF_YMD, _DAYS_UNUSED) :-
    findall(t, is_ymd_triple(REF_YMD), []),     % no triple there: the guard fires
    throw(wf_bad_shape("window_days_used: REF_YMD must be [Y,M,D]", REF_YMD)).
window_days_used([_Y_UNUSED, _M_UNUSED, _D_UNUSED], 7).

test("malformed input raises, not a silent empty findall") :-
    catch(findall(D, window_days_used("2020-01-01", D), _DAYS_UNUSED),
          wf_bad_shape(_MSG_UNUSED, CULPRIT),
          CULPRIT == "2020-01-01").
```

The thrown term carries both a human-readable message and the offending term, so a test
report (or an outer `catch/3`) names the bad argument, not just the predicate. Uncaught,
it surfaces on the `raised:` line of the failure diagnostic, naming the `findall` the
throw escaped from.

To use the ISO `error(...)` taxonomy above instead of your own functor, throw
the `error(Formal, Context)` term itself:

```clausal
is_ymd_triple([Y, M, D]) :-
    integer(Y),
    integer(M),
    integer(D).

window_days_used(REF_YMD, _DAYS_UNUSED) :-
    findall(t, is_ymd_triple(REF_YMD), []),     % no triple there: the guard fires
    throw(error(type_error(ymd_triple, REF_YMD), window_days_used/2)).
window_days_used([_Y_UNUSED, _M_UNUSED, _D_UNUSED], 7).

test("iso error term raises from a guard") :-
    catch(findall(D, window_days_used("2020-01-01", D), _DAYS_UNUSED),
          error(type_error(_T_UNUSED, CULPRIT), _CTX_UNUSED),
          CULPRIT == "2020-01-01").
```

In the seam you can instead import the constructor from `clausal.logic.exceptions` — the helper builds the nested `error(...)`
term for you, so no functor declaration is needed:

```seam
from clausal.logic.exceptions import type_error

-private([is_ymd_triple(REF)])

is_ymd_triple([Y, M, D]) <- (integer(Y), integer(M), integer(D))

window_days_used(REF_YMD, _DAYS_UNUSED) <- (
    not is_ymd_triple(REF_YMD),
    throw(type_error("[Y,M,D]", REF_YMD))
)
window_days_used([_Y_UNUSED, _M_UNUSED, _D_UNUSED], 7),

test("iso type_error term raises from a guard") <- (
    catch(
        findall(D, window_days_used("2020-01-01", D), _DAYS_UNUSED),
        error(type_error(_T_UNUSED, CULPRIT), _CTX_UNUSED),
        CULPRIT == "2020-01-01"
    )
)  # nv
```

Regression coverage for the propagation-through-`findall` behaviour lives in
`tests/test_exceptions.py::TestRaisingGuardThroughFindAll` (with the fixture
`tests/fixtures/raising_guard_lib.seam`).

---

## LogicException

`LogicException` is a Python exception class that wraps a thrown logic term:

```python
from clausal import LogicException

try:
    ...  # run a query that throws
except LogicException as e:
    print(e.term)     # the thrown term, a plain cell
    print(e.message)  # the explanatory prose, or None
```

An uncaught `throw/1` surfaces as `LogicException` in Python code; `str(e)` is
`Uncaught logic exception: ` followed by the term as Scryer prints it, then
`: ` and the prose when there is any. Caught exceptions (via `catch/3`,
`catch_error/2`, `catch_recover/3`) never leave the logic layer.

---

??? example "Examples"

    **Catch a type error:**
    ```clausal
    --8<-- "tests/fixtures/docs/exceptions_examples.clausal:logicexception"
    ```

    **Catch a Python exception (no recovery needed; seam syntax):**
    ```seam
    --8<-- "tests/fixtures/docs/exceptions_sigs.txt:logicexception_ex2"
    ```

    **catch_recover with error access:**
    ```clausal
    --8<-- "tests/fixtures/docs/exceptions_examples.clausal:logicexception_ex3"
    ```

    **Re-throw after logging:**
    ```clausal
    --8<-- "tests/fixtures/docs/exceptions_examples.clausal:logicexception_ex4"
    ```

    **Catch-all:**
    ```clausal
    --8<-- "tests/fixtures/docs/exceptions_examples.clausal:logicexception_ex5"
    ```

    ---

??? example "Python API"

    ```python
    from clausal.logic.exceptions import LogicException, type_error, instantiation_error

    # Build an error term
    err = type_error("integer", "foo", "succ/2: the first argument")
    # → ('error', ('type_error', 'integer', 'foo'), ('/', 'succ', 2))

    # Raise from Python
    raise LogicException(err)
    # The message shows the term as Scryer prints an uncaught error
    # (writeq text with operators), not its Python repr, then the prose;
    # a variable that occurs once prints as `_`:
    #   Uncaught logic exception: error(type_error(integer,foo),succ/2): the first argument
    ```

    ---

## Compiler Integration

- `throw(term)` compiles to `raise LogicException(term)`
- `catch(goal, catcher, recovery)` compiles to a `try/except Exception` block;
  `LogicException` yields `.term` directly, any other Python exception is
  wrapped as `ClassName(message)` before being unified against the catcher pattern;
  re-raises if no match
- `catch_error(goal, error)` — like `catch/3` but always catches (no re-raise); recovery = `true`
- `catch_recover(goal, error, recovery)` — like `catch/3` but always catches (no re-raise)
- `halt()` / `halt(N)` compile to `raise SystemExit(0)` / `raise SystemExit(N)`

---

??? info "Test coverage"

    Tests are in `tests/test_exceptions.py` and
    `tests/test_units.py::TestPythonExceptionCatch`.

    - **Throw**: ground term, string, structured error, uncaught surfaces as LogicException
    - **Catch**: matching/non-matching catcher, nested catch, recovery goal, variable catcher (catch-all)
    - **Python exceptions**: `UnitsMismatch` caught via `catch_error/2` as `UnitsMismatch(Msg)`, message bound, transparent when no error, unmatched exception re-raised via `catch/3`
    - **Halt**: exit code 0, exit code N, raises SystemExit
    - **Structured errors**: type_error, instantiation_error, existence_error, permission_error, evaluation_error
    - **Import integration**: `.seam` file with catch/throw patterns
    - **Doc examples**: `tests/fixtures/docs/exceptions_examples.clausal`

---

*See also: [Builtins](builtins.md) — for a list of built-in predicates that can throw exceptions,
[Control](control.md) — time_goal and the other control predicates.*
