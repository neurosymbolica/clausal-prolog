# Changelog

All notable changes to Clausal are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/). From 1.0.0 onwards
the project follows [semantic versioning](https://semver.org/) over the
surface described in [docs/public-api.md](docs/public-api.md).

## 2.0.1 (2026-12-01)

A bug-fix release: loading a table of facts whose arguments share a variable is linear again.

### Fixed

- **Loading facts whose arguments share a variable is linear again**
  (found 2026-12-01). `f(t0, tmpl(t0(X)), [c(np(X))])` repeated N times
  compiled a query per fact to build its head for the clause table, and
  each compile copied the module's globals. So time and memory grew as N
  times the number of names in the file: 3000 facts took 700 MB, and 10000
  passed 6 GB. The head's arguments are now bound as data, as a ground
  fact's are, and such a table costs what its ground twin does (10000
  facts: 592 MB cold, 186 MB from `__pycache__`). The same goes for facts
  asserted at run time: 5000 `assertz/1`s and a call took 208 MB and 11 s,
  and now take 63 MB and 1.7 s. Pinned by
  `tests/test_clause_table.py`
  (`test_loading_facts_that_share_a_variable_compiles_no_query`).

## 2.0.0 (2026-11-29)

A major release: a `.clausal` file that loaded under 1.x may now be refused,
and the forms 1.x deprecated are removed. `.pl` modules, the seam and the
Python API are unchanged apart from the removals below.

### Upgrading from 1.x

- **Six controls are refused in Clausal Prolog (`.clausal`).** Replace them
  as follows:
    - `\+ G`: write `dif/2` for "not equal", `if_/3` with a reified test, or
      a predicate that states the negative case.
    - `once(G)`: write a predicate that is deterministic by construction,
      or `if_/3` when the choice depends on a test.
    - `forall(C, A)`: write `findall/3` with `maplist/2`.
    - `call_nth(G, N)`: write `findall/3` with `nth1/3`.
    - `setup_call_cleanup(S, G, C)` and `call_cleanup(G, C)`: call the
      setup, the goal and the cleanup as ordinary goals in sequence.
    - A test that a goal fails is `test(Name, fail) :- Goal.`
    - Or move the code to a `.pl` module, which keeps all six. So do the
      seam and the Python API.
    - Kept: `memberchk/2` and `\=/2` (use `memberd/2` and `dif/2` when an
      argument can be unbound), and `call_with_time_limit/2`.
- **`clausal.logic.atoms.atom` is gone.** An atom is the plain `str`: write
  `'x'`, test with `type(v) is str` or `is_atom(v)`, and read an answer with
  `clausal.to_python(v)`.
- **The old unit spellings are gone.** Write `metre`, `newton`,
  `speed_of_light`, `kilometre` and `si_force` for `Metre`, `Newton`,
  `SpeedOfLight`, `kilometer` and `SI_Force`.
- **`query(goal, variables, module)` is gone.** Iterate
  `solve(goal, module=m)` and read `Var.value` inside the loop:
  `[{"X": X.value} for _ in solve(goal, module=m)]`.

### Changed

- **Clausal Prolog refuses `\+`/1, `once/1`, `forall/2`, `call_nth/2`,
  `setup_call_cleanup/3` and `call_cleanup/2`.** `call_nth(G, 1)` is
  `once(G)`. `setup_call_cleanup/3` runs its Setup as `once/1`, and the
  Cleanup of either runs once, at a time only the execution decides.
    - Clausal Prolog was already cut-free (`!`, `->`, `*->`). Negation as
      failure and these committed-choice controls now go too.
    - Load time: a `.clausal` module that uses one of them in a clause body
      is refused, naming `file:line`, as `!` is.
    - Run time: a goal built and called from a `.clausal` module (`call/N`,
      the goal of `findall/3`, `-g`) raises
      `error(existence_error(procedure, Name/Arity), _)`, the error `->` gets.
    - Write `dif/2`, `if_/3` or a deterministic predicate instead.
    - None of `forall/2`, `call_nth/2`, `setup_call_cleanup/3` and
      `call_cleanup/2` is an ISO built-in. A file that defines its own, or
      imports one, calls that predicate.
    - Unchanged:
        - `.pl` modules (full ISO) keep all six;
        - so do the seam's `not goal`, `once()`, `call_nth()`,
          `setup_call_cleanup()` and `call_cleanup()`;
        - so does the Python API (`clausal.once`, ...).
    - Kept:
        - `memberchk/2` and `\=/2`, which are sound on ground terms and used
          everywhere (use `memberd/2` and `dif/2` when an argument can be
          unbound);
        - `call_with_time_limit/2`, a resource guard.
    - The engine's tests that used these controls in `.clausal` sources now
      run them as `.pl` or pin the refusal.

### Removed

- **The forms 1.x deprecated are gone.** They were listed in
  `docs/public-api.md` section 2 and kept working, with a warning, through
  every 1.x release.
    - **`clausal.logic.atoms.atom`, the boundary class** (deprecated
      2026-09-27).
        - An atom is the plain `str`: write `'x'`, test with
          `type(v) is str` or `is_atom(v)`, and read an answer with
          `clausal.to_python(v)`.
        - `from clausal.logic.atoms import atom` is now an `ImportError`.
          Reading `clausal.logic.atoms.atom` raises an `AttributeError` that
          names those replacements.
        - These go with the class:
            - `ClausalAtomClassDeprecationWarning`;
            - the code that normalised an instance at every Python entry
              (`to_python.strip_atom_tags`, `has_atom_tag`,
              `solve._python_entry`);
            - the census tool `tools/atom_class_census/`.
        - `wrap_text` is now the identity it already was for a `str`.
        - The builtin `atom/1` (`from clausal import atom`) is unaffected.
        - Pinned by `tests/test_removed_in_2_0.py`
          (`TestTheAtomBoundaryClassIsGone`).
        - Retired: `tests/test_atom_class_deprecation.py`,
          `tests/test_python_boundary_atom.py` and `tests/test_leak_doors.py`,
          which pinned the class and the normalising code. The seam probe's
          cycle and DAG tests moved to `tests/test_dumb_seam_raw_out.py`, and
          the container-shape test to `tests/test_to_python_deep.py`.
    - **The TitleCase unit spellings and the old physical-constant
      spellings** (deprecated 2026-09-09 and 2026-10-04).
        - These were `Metre`, `Newton` and `SpeedOfLight`, the American
          `kilometer` family and the `SI_Force` dimension vectors. They were
          aliases of `metre`, `newton`, `speed_of_light`, `kilometre` and
          `si_force` that warned with `ClausalDeprecatedSpellingWarning`.
          Nothing resolves through them now.
        - In a source file:
            - `-import_from(py.units, [Metre])` is refused when the file
              loads, under every spelling of the units module path and with
              `alias(Metre, m)` too. The error is a `SyntaxError` naming every
              rename in the list and the current spelling to import.
            - A `.pl` `use_module(library(units), ['SI_Force'])` was already
              refused, and still names `si_force`.
        - From Python:
            - `units.Metre` and the `py.units` forwarder raise
              `AttributeError` naming `metre`;
            - `from clausal.modules.py.units import Newton` is an
              `ImportError`.
        - The warning class `ClausalDeprecatedSpellingWarning` itself stays:
          `Test/1` and the other superseded spellings still use it.
        - Pinned by `tests/test_units_lowercase_names.py`
          (`TestRetiredSpellingsAreRefused`, and the refusal tests of
          `TestPhysicalConstants`, `TestSIDimensionVectors` and
          `TestBritishSpelling`). Documented in `docs/units.md`.
    - **`query(goal, variables, module)`**, which warned with
      `DeprecationWarning` through 1.x.
        - Iterate `solve(goal, module=m)` (or `call(...)`) and read
          `Var.value` inside the loop. A binding dict per answer is
          `[{"X": X.value} for _ in solve(goal, module=m)]`.
        - `from clausal import query` and
          `from clausal.logic.solve import query` are `ImportError`s.
          Reading `clausal.query` or `clausal.logic.solve.query` raises an
          `AttributeError` that spells out the replacement.
        - Pinned by `tests/test_removed_in_2_0.py` (`TestQueryIsGone`). The
          suite's own `query(...)` calls were rewritten to `solve` and
          `Var.value`.
    - **Not removed: `-double_quotes(atom)` and `-double_quotes(chars)`.**
        - The directive is still listed as deprecated in
          `docs/public-api.md` section 2.
        - It stays deprecated through 2.x and goes in a later major
          release, for three reasons:
            - the engine's own suite still declares `-double_quotes(atom)`
              in over a hundred test sources;
            - the `.pl`-to-seam translator writes the directive into its
              output;
            - a module that drops `atom` mode changes the meaning of every
              `"..."` in it.

## 1.5.0 (2026-11-25)

A minor release by operator ruling (D424, 2026-11-25): `#name` constant
retrieval in `.clausal` files, and the clp(q,r) 1.3.3 port as the only
CLP(Q) solver. Some answers change and some calls now raise; read Changed
and Removed before upgrading. Under the port, `maximize/2` and
`minimize/2` bind the variables only where the optimum is one point; a
non-linear constraint is delayed until it is linear instead of raising
`domain_error(linear_expression, E)`; `bb_inf/3` binds only the infimum
and takes a value within `Eps` of an integer as integral; a call past a
`clpq_max_*` cap raises `resource_error`; and unifying chains of
constrained variables is 2.5 to 5.6 times slower than under 1.4.0's
default solver at 50 to 400 variables. `tri_get/3` throws on a non-dict
instead of failing, and in a `.clausal` file the bare atom `#` as an
operand must be bracketed, `X = ('#')`.

### Added

- **`#name` retrieves a constant in every `.clausal` file** (operator
  ruling 2026-11-22: `#name` is the preferred spelling, `constant(name)` to
  be deprecated later). `#` is a prefix operator (`150 fx`, clpz's own
  priority) in Clausal Prolog with no library loaded, so `#max_fine` reads
  and folds exactly as `constant(max_fine)` and `#(max_fine)` do, with the
  same refusal for an undeclared name. A constant is never taken from a
  variable: `#Limit` and `constant(Limit)` are refused at load, naming the
  variable, in a clause and in a declared value; `#` over a number or a
  compound is refused in a `.clausal` file. A module that loads
  `library(clpz)`/`clpfd` keeps `#X` / `#3` as clpz's markers, and a `.pl`
  file keeps Scryer's table with no library (`#(X)` there is the term it
  is). As for any operator atom, the atom `#` as an operand of another
  operator must now be bracketed in `.clausal`, `X = ('#')`; as an argument
  or list element it needs nothing. Pinned by `tests/iso_l3/test_l3_hash_constant.py` (the
  `#name, the preferred spelling` tests) and
  `tests/iso_l3/test_l3_s6_constants_units_dicts.py`
  (`test_constant_takes_a_name_never_an_expression[Y-...]`); documented in
  `docs/directives.md` (`#name`, the preferred spelling).

- **`register` is exported from `clausal`** (operator request 2026-11-11),
  beside `to_clausal` and `to_python`: `from clausal import register`, the
  same function as `clausal.logic.python_terms.register`, which gives a class
  its term for both converters. It joins the 1.x surface
  (`docs/public-api.md`); `docs/python_integration.md` shows it. The
  `python_terms` docstrings no longer describe the generic
  `('{module}\x1f{class}', ...)` fallback and the implicit `++` conversion,
  both removed 2026-09-15: an unregistered class raises, and `++` converts
  nothing. Pinned by `tests/test_register_is_public.py`.

### Fixed

- **The sandbox loads a clause with a long body** (found 2026-11-18). The
  native front end lowers a chain of 32 or more goals (or of one binary
  functor in data, `a-b-...`) to one `$right_nested`/`$left_nested` call over
  a flat list, and the sandbox's audit did not list those two callees: a
  47-goal rule of ordinary goals was refused as a `python_call`, "it reaches
  Python". Both are now allowed helper callees (they build the nested term
  and call nothing; their arguments are audited as before). A `python_call`
  refusal also names the callee it saw ("... not on the allow-list:
  $Cut"). Pinned by `tests/test_sandbox.py`
  (`test_a_long_clause_body_loads_in_the_sandbox`,
  `test_the_audit_refuses_cut_nodes_in_a_clausal_load`).

- **`use_module` reports a parent package that fails to import as that
  failure, not as a missing module** (found 2026-11-13). Locating
  `pkg/fix` imports the package `pkg` first; when `pkg`'s `__init__` raised
  (for instance by importing a predicate a sibling module does not export),
  the error was swallowed and the directive refused with "no module
  pkg.fix on sys.path", naming a module that exists and hiding the fault.
  The parent's own error now propagates. A module that is genuinely absent
  still gets the "no module" refusal. Pinned by
  `tests/test_use_module_parent_import_error.py`.

- **An installed engine no longer refuses its own `library(...)` facades
  when a source checkout is on `sys.path`** (reported 2026-11-12). Which
  files ship with the engine was decided from the first `clausal`
  distribution on `sys.path`; a checkout added after the wheel was imported
  (its `clausal.egg-info`) answered instead, it lists no imported file, and
  the rule failed closed for the rest of the process: a `.clausal` file's
  `use_module(library(datetime), ...)` was `permission_error(import,
  python_bridge, clausal.library.datetime)`. Only the metadata beside the
  imported package counts now. Pinned by
  `tests/test_python_bridges.py::test_a_checkout_later_on_sys_path_does_not_answer_for_the_wheel`.

### Removed

- **The legacy CLP(Q) solver** (`clausal/logic/clpq/legacy.py`, the
  solver from before 2026-10-12; operator ruling 2026-11-05: "we should
  retire legacy CLPQ"). The port of clp(q,r) 1.3.3 is the only CLP(Q)
  solver. `CLAUSAL_CLPQ=legacy` raises `ValueError: CLAUSAL_CLPQ=legacy was
  removed after clausal 1.4.0 (operator ruling 2026-11-05); the port of
  clp(q,r) 1.3.3 is the only CLP(Q) solver: unset CLAUSAL_CLPQ or set it to
  holzbaur` when CLP(Q) is first used, rather than falling back to the
  port; `CLAUSAL_CLPQ=holzbaur` and an unset variable keep working, and any
  other value is refused as before (`CLAUSAL_CLPQ must be holzbaur (or
  unset), not ...`). Gone with it: legacy's names in `clausal.logic.clpq`
  (`Tableau`, `QVar`, `DQ`, the private `_tableaux`, `_linearize`, ...;
  the package exports the port's API, `HOLZBAUR_API`, and `SOLVER` is
  always `"holzbaur"`), its `"clpq"` attribute key and hook, and the
  `-g` printer's legacy numbering of `_Q` variables. The `clpq_max_*`
  flags always exist. The port's boundary helpers (the cell rewrite and
  the units side channel) moved to `clausal/logic/clpq/boundary.py`.
  `tools/division_census` records CLP(Q) divisions in the port's normal
  form (`normal_form.normal_form_divide`) instead of legacy's
  `_linearize`. `docs/clpq.md`'s "How it works" sections describe the
  port: bv.pl's bounded-variable simplex, class.pl's components,
  project.pl's projection, nf.pl's normal form
  (todo/done/retire-legacy-clpq-2026-11-05.md).

### Changed

- **`tri_get/3` throws on a non-dict instead of failing** (operator ruling
  2026-11-13). `tri_get(Dict, Key, Value)` now raises `type_error(dict,
  Dict)` when `Dict` is bound to anything but a dict (an attribute list, an
  atom, a number) and `instantiation_error` when it is unbound. Before, it
  failed softly like `get/3`: a rulebase that passed its profiles as
  attribute lists read no key at all and returned wrong verdicts without an
  error. A non-ground or non-hashable key still fails softly, and `get/3`
  and `get/4` are unchanged. A read-only scan before the change found one
  package in 239 that relied on the soft failure, and its verdicts were the
  wrong ones. Pinned by `TestTriGet` in `tests/test_unknown_builtin.py` and
  `tests/test_dict_set_builtins.py`.

- **The default CLP(Q) solver is the port of clp(q,r) 1.3.3** (operator
  ruling 2026-11-05: "we should retire legacy CLPQ"). `CLAUSAL_CLPQ` now
  defaults to `holzbaur` (`clausal/logic/clpq/holzbaur.py` and the modules
  around it; `clausal/logic/clpq/PROVENANCE.md`, `DEVIATIONS.md`).
  `CLAUSAL_CLPQ=legacy` selected the old solver until its removal (see
  Removed). What a program sees change:
  `bb_inf/3` binds only the infimum, not the variables (`bb_inf/5` gives
  the vertex), as in SICStus and Scryer; `int_minimize/3`, Clausal's own
  predicate, keeps its contract and binds the variables to that vertex
  (operator ruling 2026-11-06; where the optimum is integral only within
  Eps the binding can fail);
  `maximize`/`minimize` post `Expr = Optimum` and bind the variables only
  where the optimum is one point (on a face the answer keeps the face as
  constraints); `dump/3`, `dump_q/2` and the `-g` printer show 1.3.3's
  projection (redundant bounds dropped, `{Y = 3 - X}` for `{X + Y = 3}`,
  strictness kept through a hidden variable, a forced value bound);
  `ordering/1` takes effect; a non-linear constraint is delayed until it
  is linear instead of raising `domain_error(linear_expression, E)`; a
  float reads as its exact binary value, as Scryer reads it (operator
  ruling 2026-11-07, entry below), and `bb_inf` takes a value within `Eps`
  of an integer as integral, as 1.3.3 does (accepted, operator ruling
  2026-11-06, entry below); the `clpq_max_*` resource-cap flags exist
  (absent under `legacy`), and a call past a cap raises `resource_error`
  (past the projection cap the `-g` printer reports it and prints no
  answer: accepted, operator ruling 2026-11-06, entry below).
  Unifying two chains of constrained variables is slower than legacy (2.5
  to 5.6 times at 50 to 400 variables, down from 5.5 to 21 times by the C
  loops below, a floor the operator accepted 2026-11-06; 1.3.3's
  algorithm reads n^3/3 terms where legacy does about n^2, DEVIATIONS.md
  D24); binding them to numbers is faster. Docs (`docs/clpq.md`,
  `docs/cli.md`, `docs/flags.md`) now describe the port and say where
  `legacy` differs.

- **`int_minimize/3` binds its variables under the clp(q,r) 1.3.3 port
  too** (operator ruling 2026-11-06: it keeps its documented contract).
  It is Clausal's own predicate (1.3.3 has none), so this is no deviation
  from 1.3.3: under `CLAUSAL_CLPQ=holzbaur` it runs bb.pl's `bb_inf/3`
  search (same Eps, same errors, which name `bb_inf/3`) and then binds each
  variable to its value in the vertex `bb_inf/5` gives; it used to bind
  only `Min` there. `bb_inf/3` still binds only the infimum under the
  port, as in SICStus. The vertex holds 1.3.3's rounded values, so where
  the optimum is integral only within Eps the binding can fail. The
  legacy solver (the default) is unchanged.

- **CLP(Q) port: `bb_inf`'s integrality within Eps** (accepted, operator
  ruling 2026-11-06). The port takes a value within `Eps` of an integer as
  integral (0.001 for `bb_inf/3` and `int_minimize/3`), as 1.3.3 does,
  where the legacy solver tested integrality exactly.

- **CLP(Q) reads a float as its exact binary value, as Scryer does**
  (operator ruling 2026-11-07: "I would go with Scryer behaviour"; it
  replaces the ruling of 2026-11-06 that accepted 1.3.3's `float_rat`).
  `{X = 0.1}` gives `X = 3602879701896397/36028797018963968`, the value
  the float holds, as in Scryer's `library(clpq)` and the legacy solver;
  1.3.3's `float_rat` took the shortest continued-fraction convergent
  (`1/10`). The same holds for a float bound (`in_q(X, 0.1, 1)`), a
  folded `#(pi)` (`884279719003555/281474976710656`), `bb_inf/3`'s
  default `Eps` (the float `0.001`, read exactly, as Scryer's `nf/2`
  reads it) and the result of `sin`, `exp`, `^` with a non-integer
  exponent and the other functions evaluated through a float. Write
  `1/10` for the rational one tenth. Only the reading follows Scryer: the
  port then computes exactly with that value, where Scryer computes with
  a float coefficient in floats (`{D = 0.5*Y}, {Y = 3}` gives `D = 3/2`,
  Scryer `1.5`). The SICStus manual's examples that write floats
  (`0.01`, `0.9`) assume 1.3.3's reading, so their tests spell them
  `1/100` and `9/10`. DEVIATIONS.md D1; pinned by
  `tests/clpq_port/test_arithmetic.py::test_float_to_rational_is_the_exact_binary_value`.

- **CLP(Q) port: past the projection cap the `-g` printer reports the
  error** (accepted, operator ruling 2026-11-06). Past
  `clpq_max_projection` the printer reports
  `resource_error(clpq_projection)` and prints no answer, where the legacy
  solver printed the store unprojected over `_Q1`, `_Q2`, ...; no
  unprojected fallback is added (DEVIATIONS.md D24, Medium 3). It matters
  once the port is the default.

- **CLP(Q) port, performance: its hot loops run in C** (operator ruling
  2026-11-06: the chain-unification cost is to be fixed before the
  default flip). `clausal/logic/clpq/_linear_forms_core.c` is a C twin of
  each per-term loop of the port (the merge and coefficient scan of
  store.pl, `nf_substitute/4`, the row loops of a back substitution and of
  the binding hook's stand-in pass, rational `add`/`multiply`); each is an
  exact twin of its Python reference (the same reads, comparisons, calls
  into Python, writes and exceptions, in the same order), and the Python
  stays as the reference (`CLAUSAL_CLPQ_PYTHON_LOOPS=1` runs it). Unifying
  `X1 =< ... =< Xn` with `n` variables `Yi >= 0` takes 0.48 s at n = 200
  (1.38 s before; legacy 0.106 s) and 3.5 s at n = 400 (12.8 s; legacy
  0.62 s); the rest is 1.3.3's cubic algorithm, a floor the operator
  accepted (ruling 2026-11-06; DEVIATIONS.md D24,
  todo/clpq-row-order-key-cache-2026-11-06.md for the next step). No
  answer changes: the differential corpus's answers and algorithm traces
  are unchanged, and `tests/clpq_port/test_linear_forms_core.py` holds
  each C function to the pure-Python reference.

## 1.4.0 (2026-11-06)

### Added

- **`must_be/2` and `can_be/2` take the `chars` and `character` types**
  (operator ruling 2026-11-05: the type test for a string, a list of chars,
  is library(error)'s `must_be(chars, Cs)` / `can_be(chars, Cs)`). Both
  used to raise `type_error(type, chars)`. Every answer is Scryer's,
  measured: `character` is a one-character atom; `chars` is a list of
  them, in any spelling (`"ab"`, `[a,b]`, `[]`, a ground segment list).
  Checks run in Scryer's order: a term no binding makes a list (`ab`, `1`,
  `[a|b]`, `[_|b]`, `[a,1|b]`) is `type_error(list, Term)`; then the first
  bound element that is no character (`[1,2]`, `[ab]`, `[a,1|_]`,
  `[_,1]`) is `type_error(character, E)`; then an open list or unbound
  element (`[a|_]`, `[a,_]`, `_`) is `instantiation_error` for must_be
  and success for can_be. As in Scryer, `must_be(chars, _)`'s type errors
  carry the context `can_be/2` (it checks `can_be(chars, _)` first) and
  its instantiation error `must_be/2`. One deliberate deviation (operator
  ruling 2026-11-06): a cyclic list (`X = [a|X]`) is `type_error(list, X)`
  for both, where Scryer loops forever; no binding makes it a list. Pinned
  by `tests/test_must_be_chars_character.py`.

- **`call_with_time_limit/2`** (SWI-Prolog's library(time); operator
  ruling 2026-11-04, "1+2 option"), on every surface. Runs Goal as
  `once/1` does and throws the bare atom `time_limit_exceeded` (SWI's
  ball, the one Scryer's library(clpz) optimisation code catches) when it
  has not answered after Time seconds of wall-clock time. Time unbound:
  `instantiation_error`; not a number: `type_error(number, Time)`; not
  > 0: `domain_error(positive_number, Time)`. An inner limit never extends
  an outer one, and when the outer deadline passes inside an inner call the
  OUTER call throws: the alarm is in flight to its owner, and no `catch/3`
  on the way matches it (`catch_match`), not even a catch-all inside the
  goal -- a deliberate difference from SWI, where a catch-all there takes
  it. Once raised, the alarm is not raised again while it unwinds
  (cleanup, `finally`, a tabled close run to their end); one that Python
  code swallowed strikes again 50 ms later -- inside a Python predicate as
  a `BaseException`, routed back at the adapter boundary; in engine code as
  the routed alarm -- and one Python turned into another error is the
  timeout again where that error is converted (the adapter boundary,
  `catch_match`). Its call throws the ball whatever the goal answered. A `Time` of 10^9 s or more is capped there. An alarm Python drops as
  "unraisable" (it landed in a `__del__` or a weakref callback the garbage
  collector ran) is marked swallowed by a `sys.unraisablehook` wrapper
  while a limit is live, so it strikes again even when the hook keeps the
  exception (pytest's does: without this a limit could stop firing and the
  goal run to the OOM killer). The timer is armed only while the limit's
  own SIGALRM handler is installed; the handler, timer and unraisable hook
  found at the first limit are restored at the last, and
  `tests/conftest.py` fails any test that leaves an alarm hazard. Built on `SIGALRM`/`setitimer`
  (`clausal/logic/time_limit.py`): an alarm already armed (quad runner,
  test runner, pytest-timeout) still fires at its own time and is restored
  with its remaining time. Main thread only: elsewhere it is refused with
  `error(system_error(time_limit_not_main_thread), call_with_time_limit/2)`.
  A timeout undoes what any ball undoes; a tabled evaluation cut short is
  not left as a complete table. Pinned by `tests/test_call_with_time_limit.py`.
- **Vetted package adapters in the sandbox** (operator ruling 2026-11-04,
  "vetted package: yes"; design
  `implementation_plans/sympy-package-adapter-sandbox-2026-11-04.md`). A
  new trust kind, narrower than a bridge: `clausal.sandbox.PACKAGE_ADAPTERS`,
  in the engine only, with one row, `sympy` (clausal-sympy 0.1.0): sha256
  pins of `sympy.py` and `_sympy_units.py`, `sympy==1.14.0`,
  `mpmath==1.3.0`, and 23 listed predicates (no constructors, no raw SymPy
  objects). Opt in with `enable(allow_package_adapters=["sympy"])` or, in a
  child, `CLAUSAL_SANDBOX_PACKAGE_ADAPTERS=sympy`; an entry may name the
  only `.seam` files that may import it. `enable()` verifies every pin before
  importing anything, failing closed with `PackageAdapterError`
  (`sha256_mismatch`, `version_mismatch`, `distribution_mismatch`,
  `impostor_module`, `not_found`), refuses an adapter module anything else
  imported first (a planted `.pyc` may have run), and executes the pinned
  files from the bytes it hashed. Only a Python-free `.seam`'s `-import_from` of listed
  names is clean at load; `-import_module`, dotted `py.sympy.x` and other
  names stay refused, and it is never a bridge. Each vetted call runs under
  a per-call wall-clock budget (`package_adapter_time_limit`, default 15 s,
  `CLAUSAL_SANDBOX_ADAPTER_TIME_LIMIT`), only under the sandbox, on the
  `call_with_time_limit/2` mechanism and with its ball
  `time_limit_exceeded`; after a timeout SymPy's caches are cleared and
  mpmath's precision reset. A second `enable()` only narrows (adapters,
  importers, a shorter budget). Re-pinning needs engine review and a
  CHANGELOG entry (docs/sandbox.md). Pinned by
  `tests/test_sandbox_package_adapters.py`.
- **`copy_term/3` and `call_residue_vars/2`** (Scryer's and SWI's), on
  every surface. `copy_term(Term, Copy, Gs)`: Copy is Term with fresh
  variables that carry no attributes, and Gs the goals that put back the
  constraints Term's variables carry (`dif/2`, `freeze/2`, `when/2`,
  CLP(Z), CLP(B), CLP(R), CLP(Q)): `dif(X, a), copy_term(X, Y, Gs)` gives
  `Gs = [dif(Y,a)]`. `call_residue_vars(Goal, Vars)`: the variables that
  got an attribute during Goal and still carry one, also those no argument
  reaches. The goals are the ones the `-g` and `?-` printers show, from
  one shared function (`clausal.logic.residuals`); compared with Scryer in
  `tests/iso/test_copy_term_3_scryer.py` (plain goals, Clausal's own
  CLP(Z) and CLP(B) forms, `{}/1` around CLP(Q) relations).
- **The answer printers show CLP(B) and CLP(R) constraints** (`sat(X+Y)`,
  `in_real(X,0.0,2.0)`, `X #< Y`), which they hid behind `true` before. A
  CLP(B) network is spelled linearly in its BDD: a shared node is a helper
  variable with its own `sat(N=:=F)` goal; a variable left only Boolean is
  `sat(X=:=X)`, as Scryer prints it. Quads count these as residuals
  (`maybe`).
- **`sat/1`, `taut/2` and `sat_count/2` read library(clpb)'s connectives**
  from `.clausal` and `.pl`: `+`, `*`, `'#'/2`, `~/1`, `=:=`, `=\=`, `=<`,
  `>=`, `<`, `>` as terms. They raised `TypeError` before.

- **`#(Name)` is `constant(Name)`** (operator ruling 2026-11-04, "Declared
  wins"): in a `.clausal` file (and a `.pl` file the native front end
  reads), `#` over an atom folds at compile time to the declared or
  imported constant's value, units and all, wherever `constant(Name)` is
  folded: expressions, data terms, heads, list tails, CLP(Q) `{}/1`
  constraints and another constant's declared value (`#max_fine` too, under
  `library(clpz)`'s prefix `#`). An undeclared name is a load error in
  constant/1's words, spelled `#(foo)`. Follow-up operator ruling
  2026-11-04: "#(pi) undeclared, etc: error is ok for now. let CLPQ declare
  them too." -- a module that loads `library(clpq)` has clp(q,r) 1.3.3's
  `p`/`pi` (3.141592653589793), `e` (2.718281828459045) and `zero` (0)
  declared for `#/1` and `constant/1`, in `{}/1`, `is/2` and data; the
  module's own declaration or import of the name wins, and the ATOMS `pi`,
  `e` ... are unchanged (no module global is bound). A declaration
  (`constant_value`, `constant_number_units`, the table forms) or an import
  of one of those names AFTER a use of clpq's is a load error naming the
  use's line, so one name never means two values in one file. In `{}/1` the folded
  float is a float literal: the port reads it through 1.3.3's float_rat
  (`#(pi)` is 245850922/78256779, as its own `#(pi)` was), the default
  solver takes its exact binary value. Without library(clpq), `#(pi)` is
  undeclared. CLP(Z)'s `#X` / `#3` markers are
  untouched, and a `#(Name)` term built at run time stays a term (spliced
  verbatim into an asserted rule), as a run-time `constant(Name)` term does.
  Docs: directives.md, clpq.md. Tests: `tests/iso_l3/test_l3_hash_constant.py`.

- **clausal-sympy computes with quantities, dimensions checked by the units
  system.** A `Quantity` in a sympy predicate's input failed silently before
  (sympify refused it, the error was caught, the predicate had no answer),
  so `simplify(Flow * SpecificHeat * TemperatureDifference, Duty)` and a
  `solve/3` for the flow were "no". A quantity now goes to SymPy as its
  exact magnitude times one dimension symbol per base unit (named by the
  atoms keying `Quantity.dims`; `sympy.physics.units` is not used). Each
  sum and each function argument is checked with Clausal's own `Quantity`
  arithmetic while the term is converted, and each result again on the way
  back: a mismatch (kelvin plus pascal, `log` of a temperature, a root that
  adds a number to a length, a square root of a temperature) raises
  `error(system_error(units_mismatch), _)`. A ground result is a `Quantity`
  (exact `int`/`Fraction` magnitude); units that cancel give a plain
  number; a result with free variables stays symbolic. Roots of `solve/3`
  and `solve_all/3` carry their dimension (a flow solved from a duty is in
  kilogram/second). Plain `Decimal` and `Fraction` terms also convert to
  an exact SymPy `Rational` (a `Decimal` was a `Float`). Dimensions are
  carried on the Clausal term before SymPy can fold a zero, so `3(kelvin) + (5(pascal)
  - 5(pascal))`, `0(pascal) + 3(kelvin)` and `X * 1(kelvin) + X * 1(pascal)` are refused and `solve(X -
  0(kelvin))` answers `0(kelvin)`. The dimension symbols are constants: `diff/2`,
  `integrate/2`, `degree/2`, `free_vars/2` and `sym_equal/2` never treat
  them as variables; they print as `(kelvin)`. An irrational magnitude (`sqrt(2)`, a log mean temperature
  difference) is a float quantity (operator ruling 2026-11-04); a rational
  one stays exact (`int`/`Fraction`). The switch
  `_sympy_units.EXACT_IRRATIONAL_RESULTS` brings back the exact arithmetic
  term `Magnitude * 1 (unit)`, used only when the engine can evaluate it. An equation holding a quantity gives its real roots only, in
  increasing order, each once, each checked by substitution; a root SymPy
  cannot classify is evaluated to 50 digits and kept if its imaginary part
  is negligible; SymPy unable to solve it is
  `error(system_error(no_symbolic_solution), _)`. A complex, infinite or
  NaN value is `evaluation_error(undefined)`. Every function is classified:
  `abs`, `max`, `min` keep one dimension; `sqrt`, `cbrt` are powers; every
  other function, including one the wrapper does not know (`log10`,
  `sinh`, `f`), needs dimensionless arguments, so a quantity inside it is
  refused rather than stripped. `cbrt/1` is now SymPy's cube root, the
  PRINCIPAL one, so `cbrt(-8)` is complex (and refused for a quantity), not
  -2. `atan2/2` (one dimension in, a number out), `hypot/2` (one dimension,
  kept), `sign/1` (any dimension in, a number out) and `^/2` (a power) are
  now SymPy functions too, also without quantities (`sign(-3)` is -1,
  `hypot(3, 4)` is 5). A real root SymPy gives exactly is kept without a
  numeric check; any other is checked relative to the equation's own terms,
  to 1e-12 when the equation holds a float and 1e-25 when it is exact, so a
  float coefficient, `standard_gravity` or a float log mean temperature
  difference no longer drops the roots. When SymPy gives up on a polynomial
  its roots are found numerically. `roots/3` of a non-polynomial is
  `type_error(polynomial, _)`; a known function with the wrong arity is
  `type_error(evaluable, Name/Arity)`. SymPy has no time limit here (a
  todo; measured: the LMTD inverse 8.7 s, U * A * LMTD 19.1 s, the
  float-input LMTD inverse 94.5 s, the inverse from 12.34/18.20 kelvin and
  Colebrook over 120 s). A numeric root is polished by Newton's method at
  50 digits before its residual is tested. A polynomial with a float
  coefficient is never given to SymPy's `solve`: each float is read as the
  decimal its shortest repr shows (`Fraction(repr(f))`, 1.1 is 11/10), the
  polynomial is split exactly into square-free factors, and each factor's
  roots are found at 50 digits, so a small root beside large ones (X**2 -
  3.0 X + 1e-6, in metres) is kept, a repeated root keeps its multiplicity
  ((X - 1.1)**2 (X - 3) gives 1.1 and 3.0; (X - 1.1)**10 gives 1.1, ten
  times in `roots/3`), and degree 20 takes under a second; mpmath not
  converging is `no_symbolic_solution`. An infinite or NaN number beside
  a quantity, or a float coefficient past the double range, is
  `evaluation_error(undefined)`. A double root built from computed floats
  and written expanded can vanish (documented: write it unexpanded). `^/2` follows SymPy, not ISO:
  `2^-1` is 1/2 (ISO: a type error), and unit-free `solve_all(X^2 - 4, X,
  R)` now works (it was a raw `NotImplementedError`). Unit-free, `0^-1`
  and `atan2(0, 0)` come back as SymPy's `zoo` and `nan`.
  `gcd/3`, `lcm/3` and `sym_equal/2` refuse mixed dimensions, `subs/3` a
  quantity as its key (`type_error(variable, _)`). Tests:
  `packages/clausal-sympy/tests/fixtures/sympy_units.seam`,
  `packages/clausal-sympy/tests/test_sympy_units.py`.

- **A `.pl` module asserts rules** (ISO 13211-1 8.9, operator ruling
  2026-11-03): `assertz/1`, `asserta/1`, `retract/1` and `clause/2` take
  `(Head :- Body)` with any body, cut and if-then-else included. The rule is
  a copy of the term, lowered by the native front end as the same clause
  written in that file would be (its directives, `library(reif)`,
  `library(clpq)`), so its cut is local to the asserted clause whoever calls
  it; the predicate is recompiled lazily as for facts. The logical update
  view holds (a running call does not see clauses asserted meanwhile and
  still answers ones retracted meanwhile; Scryer agrees). A Clausal Prolog
  or seam module still refuses a rule with `permission_error(assert, rule,
  Head)`, as does a `.pl` assert into a Clausal Prolog module's procedure
  and the `?-` top level on its default surface (allowed under `--prolog` or
  with a `.pl` file loaded). A non-callable body anywhere in its
  `,`/`;`/`->`/`\+` structure is `type_error(callable, Body)`, Scryer's
  culprit. Two deliberate differences from Scryer, both following ISO and
  the same clause consulted: a variable body goal is stored as `call(G)`,
  and a cut in an if-then-else condition is local to it (Trealla agrees).
  `*->` is refused at assert time (`existence_error(procedure, '*->'/2)`),
  before anything is stored. A rule's data goes as deep as a fact's (20000
  levels tested); a body too deeply nested to compile is
  `resource_error(stack)`, refused before it is stored, never a raw
  RecursionError. In a `.pl` module an asserted FACT is a copy too (ISO
  8.9.1.1): `assertz(q(X)), X = 1` leaves `q(V)` with `V` unbound, where it
  answered 1 (Clausal Prolog and seam facts are unchanged).
  Tests: `tests/iso/test_assert_rules_iso.py` (its xfail rows now pass),
  `tests/iso/test_assert_rules_more_iso.py` (Scryer oracle),
  `tests/iso_l3/test_l3_assert_rules.py`.

### Changed

- **Evaluating a cyclic arithmetic term is a type error, as in Scryer**
  (operator ruling 2026-11-04: "type_error if Scryer gives one"). There is
  no occurs check, so `X = X+1` builds a cyclic term, and `Y is X` used to
  recurse to Python's limit and raise `error(resource_error(stack), (is)/2)`.
  It now raises `error(type_error(evaluable, (+)/2), (is)/2)`. This covers
  `is/2` and the comparisons in `.pl` and `.clausal` (their context stays
  `(is)/2`, as in Scryer) and the seam's `eval_/2`; the seam's `is`, which
  unifies, is unchanged. The culprit is the term at which the evaluation
  re-enters a term it is already inside: `X = 1+X, Y is X*2` names `(+)/2`,
  and `X = 1+f(X)` names `(+)/2`, not `f/1`. An error to the left of the
  cycle comes first, as for any term (`X = Z+X` is an
  `instantiation_error`). Scryer gives these answers in a consulted clause;
  its toplevel answers `instantiation_error` when the cycle closes below
  the root of the expression. The check is exact, a set of the bound
  variables on the current path, so a deep acyclic term still evaluates
  (or overflows with `resource_error(stack)`) as before. A list is refused
  as a list, cyclic or not (`'.'/2`); Scryer evaluates `[X]` as `X`.
  The seam's `==` and `<` are CLP(Z) posts: see the Fixed entry on
  posting a cyclic expression to CLP(Z).

- **clausal-sympy: `SymExpr` equality and hash are SymPy's structural
  ones** (code review of the sandbox admission, 2026-11-04).
  `__eq__` ran `sympy.simplify` and up to 120 variable renamings from `=`,
  `==` and `sort/2` on two SymPy results -- outside any time budget (17 s
  under a 1 s sandbox budget) and with answers that depended on the route
  (`expand((x+1)**2)` against `factor(x**2+2*x+1)` was unequal in the
  engine, equal called directly). Now two results are equal only as
  expression trees, and a Clausal term on the other side is never
  converted. Symbolic equality is `sym_equal/2`'s, which is budgeted;
  the package's own tests that compared a result with `==` against a term
  (`R == cos(X)`) now use `sym_equal/2`, as its docs already did.
  (Re-pinned in `PACKAGE_ADAPTERS`.)

- **findall/3, bagof/3 and setof/3 keep dropping attribute constraints**
  (operator ruling 2026-11-04, follow Scryer). A collected answer carries no
  `dif/2`, `freeze/2` or CLP(Z) constraint, as in Scryer and Trealla. To keep
  them, collect them as data: `findall(X-Gs, (Goal, copy_term(X, X, Gs)), L)`.

- **Fact predicates load and grow in linear time with a small constant.**
  Loading 200 facts of arity 8 took 7 s, about 5 ms per argument per fact:
  every argument position where all facts have the same constant was an
  index whose one bucket is the whole predicate, and it was compiled again,
  a copy per position. Such a position now dispatches to the predicate's
  own function. A predicate whose clauses are all facts compiles to a
  clause table from 16 clauses (`clause_table.FACT_TABLE_THRESHOLD`; other
  predicates from 256, as before), and a fact predicate recompiled twice
  after clause writes stays a table at any size. An `assertz` of a fact
  into a table adds it in place instead of invalidating the dispatch, so a
  loop that asserts and calls in turn no longer recompiles the predicate at
  every call (50 facts of arity 8: 30 s -> 0.8 s; 2,600: 1.0 s). `asserta`,
  `retract` and rules still invalidate. The logical update view holds: a
  call reads only the clauses there were when it began. Answers and their
  order are unchanged; a table's known differences (head bindings left to
  right, no tail-recursion optimisation, last answer detected per indexed
  argument) now apply to these predicates too. The whole-function
  mark/undo invariant walk runs only under
  `CLAUSAL_CHECK_COMPILED_FUNCTIONS=1` (the test suite sets it), and the
  location check that could not fail after the position pass is skipped.
  A clause a table cannot hold as data (a rule, a fact with a partial list)
  gives its answer as known to be the last when no candidate clause follows
  it, as in the one-function compile (a table marked it last only as the
  table's final clause): it is compiled a second time, with that marking,
  at the first call that needs it. Facts holding `true`
  or `false` are held as data, keyed and unified apart from 1 and 0. A table exposes
  its index buckets to call sites with a static key, as compiled indexing
  does (`index_plans`). An indexed call into a 40-fact table costs about
  10% more than into the compiled predicate (2.15 vs 1.95 us per call), a
  full scan about the same.
  Pinned in `tests/test_clause_table.py` (counts of compiled clause arms
  and recompiles, known-last answers).

- **A re-led tabled SCC member skips a re-run that could find nothing
  new** (operator ruling 2026-11-03).  When nothing its clauses can read has
  changed since a pass of theirs that found nothing (no table changed, no
  clause written, the same leader below it), the re-lead hands back its rows
  without re-running, and without re-leading the members beneath it.  Every
  table gets the same answers in the same order with the same WFS truth
  values.  Right recursion round a 400-node ring: 209 s -> 37 s; still
  cubic (todo/tabled-scc-relead-rederives-every-answer-cubic-on-a-ring-
  2026-11-03.md).  `CLAUSAL_TABLING_SEMINAIVE=0` turns it off.  Pinned in
  `tests/test_tabling_idle_relead.py`.
- **Entries pushed onto a trail while an undo runs are ruled the contract**
  (operator ruling 2026-11-03; no behaviour change). `trail.undo(mark)`
  releases only the entries present when it began; an entry an undo
  callback or finaliser pushes survives the backtrack, with what it did,
  until the next undo past it. A nested undo keeps what is pushed during it,
  and the outer undo then releases those. Documented in
  `docs/python_integration.md` ("Entries pushed while an undo runs"); pinned
  in `tests/test_trail_undo_pushed_entries.py`.

- **A digit group separator is one `_` between two digits** in an ISO
  reader number (`1_000`, `1_0.5`). `1_000_` and `1__000`, which read as
  1000, are now `syntax_error(cannot_parse_big_int)`, as in Scryer. The
  `0x`/`0o`/`0b` rules are unchanged. Pinned in
  `tests/iso/test_syntax_error_terms_scryer.py` and
  `tests/toklex/test_iso_spec.py`.
- **ISO number syntax follows Scryer on digit groups** (operator ruling
  2026-11-03). A fraction takes no `_` (`1.0_0`, read as 1.0, is
  `syntax_error(incomplete_reduction)`), nor does a `0x`/`0o`/`0b`
  integer (`0x1_2`, `0x_1`, `0x1_` read as integers and are now
  `incomplete_reduction`). Layout and comments may follow a digit group
  `_`: `1_ 000`, `1_/*c*/000` and `1_%c<newline>000` read as 1000 (they
  were `cannot_parse_big_int`), in the reader and in `number_chars/2`.
  `number_chars/2` also gives Scryer's `cannot_parse_big_int` for a `_`
  with something other than a digit after it (`1__000`, `1_ a`), and
  still refuses a `_` that ends the text (`1_000_`), which Scryer's
  number_chars takes. Pinned in `tests/iso/test_digit_groups_scryer.py`
  (every row checked against Scryer) and `tests/toklex/test_parity.py`.
- `unify_with_occurs_check/2` no longer builds a cyclic term through a
  dict, a list view, a quantity, or an operator or clause term
  (`DictTerm({k: X})` against `DictTerm({k: g(X)})` succeeded and bound
  `X = g(X)`). Every `__unify__` hook now binds its parts with the
  occurs check while the outer unification has it, as the Seg* hooks
  already did; plain `=/2` is unchanged.
- The occurs check now looks inside operator terms (`Y + 1`), clause
  terms and quantities: `unify_with_occurs_check(Y, f(Y + 1))` bound
  `Y` to a term holding it. A dict, partial list or other hooked term
  on a cycle built by `=/2` no longer sends a later occurs check into
  RecursionError, and `occurs_check/2` from Python no longer answers
  True for a very deep term that does not hold the variable.

- A list a clause head builds after its body with an unbound tail
  (`mk(N, Z, [N|T]) :- ..., mk(N1, Z, T)` with `Z` unbound) builds about
  27 times faster at 16 000 elements (54.5 s to 2.0 s): the head's output
  reads the rest of the list shallowly instead of walking every element of
  it again at every level.  Answers are unchanged; it is still quadratic in
  the copy, as the `[]`-tailed build is
  (todo/a-list-a-clause-head-builds-after-its-body-copies-the-tail-quadratic-2026-11-03.md).
- **The test runner's "no clause head unifies" is now true as stated, and
  heads keep their arguments.**  The failure descent looked at only the first
  4 clauses of a predicate, yet a nested finding said "no clause head unifies
  with these arguments" -- for a call whose matching clause was the 7th.  Head
  unification (no body) is now checked for every clause; the descent walks the
  first 4 clauses whose heads unify, and its note counts those ("descent
  walked only the first 4 of 6 clauses of engagement whose heads unify with
  these arguments (8 clauses in all)").  A head listing says "no clause head
  unifies with these arguments — the heads are:" (or, past 12 heads, "none
  of the N clause heads unifies with these arguments — the heads are:") and
  lists up to 12 heads, then "and N more heads"; the same words at the top
  level and nested.  A head of a natively loaded file prints from its source
  (`engagement(P, met(a))`, not `engagement(_, _)`), bracket depth past 4
  elided to `…` and cut at 160 characters ending in `…`.
- **A failure report prints each binding once and hides nothing.**  A
  binding repeated with the same printed text under the same name prints
  `Name = (same as above)`; identical notes print once.  Every descent
  finding is listed: the first 6 in full, the rest by their first line, with
  a note ("4 more findings, shown by their first line only").  Each finding
  names the clauses it came through, outermost first, by start line
  (`(via request_basis.clausal:463 → 190)`), so findings that read alike stay
  apart.  A leaf prints every bound variable (it printed at most 4,
  unmarked), `no bindings` when none is bound, and `bindings unavailable —
  the goal's variable names could not be read from the source` when they
  cannot be named; a bound variable whose value cannot be printed shows
  `Name = (its value could not be printed)`.  A Clausal Prolog file's clause
  is found by its start line and column, so two clauses on one line each
  print their own head and bindings, and a quoted head or goal leaves out
  the comments written inside it.  A goal with a
  partial-list argument (`[Key-Value|AccIn]`) in a Clausal Prolog file now
  shows its bindings: the pairing with its source refused the `'.'` list
  term, so the goal printed none.
- **The rest of a query's line is `user_input` while the query runs** in
  the `?-` top-level (Ulrich Neumerkel's Conformity Testing I #270 and
  #271): `get_char(C). %a` answers `C = ' '` and `get_char(C).%a`
  answers `C = '%'`; they answered `C = end_of_file`. Scryer agrees on
  these, and on `read/1` and `peek_char/1` right after the end token.
  Clausal still differs from Scryer in what happens to the rest of the
  line afterwards, kept by operator ruling 2026-11-03: Clausal reads what the query left
  unread as the next query (`X = 1. Y = 2.` answers both), where Scryer
  discards it (only `X = 1`); a goal that reads past the line reads the
  next line in both, but the leftover then runs here; and `get_char(C).`
  at the end of input with no newline answers `end_of_file` here and
  `'\n'` in Scryer.
- `length/2` of a list pattern with a hole that is not its tail
  (`P is [*A, *B], length(P, 2)`, `[*A, 1, *B]`) had no answer.  It now
  answers as ISO `length/2` on the equivalent partial list would: the
  pattern is unified with N fresh elements, giving every split in
  `append/3` order; with N unbound the lengths count up from the
  pattern's known elements (Scryer agrees on each case).
- **The tabling key and the C term walkers no longer crash on hostile or
  very deep terms.** A partial list nested as an element tens of thousands
  deep, a term-instance field getter that tables a call, or Python code
  that undoes the trail or clears a list while a walker reads it could
  segfault the process. The key and `walk`, `ground/1`, `copy_term/2`,
  `term_variables/2` and the answer snapshot now hold what they read and
  share one depth budget across every walk that Python code starts, so a
  term too deep for it is a `RecursionError` (ISO `resource_error(stack)`
  in a program). A cyclic tabled argument is still `resource_error(stack)`.
  A partial list closed by a non-empty `bytes` tail keys and walks as its
  codes, where it raised `PartialTermError`. A tabled call or answer
  holding an object that cannot be hashed or compared raises that object's
  own exception, with a note naming the tabled predicate.
  `_head_list_unify_output` called with a non-list now raises `TypeError`
  instead of segfaulting. Its C twin no longer treats a `str` subclass as a
  char, so it builds the same term as the Python twin.
- **Freeing CLP(FD) and CLP(B) objects is safe for deep structures and
  re-entrant finalizers.** The C deallocs of `FDVar` and the constraint
  types (`Constraint`, `EqConstraint`/`NeConstraint`/`LtConstraint`/
  `LeConstraint`, `AllDiffConstraint`, `SumConstraint`,
  `ScalarProductConstraint`) now untrack the object from the cycle
  collector before dropping its fields, so a `__del__` that runs meanwhile
  can no longer reach the dying object through `gc.get_objects()` or a
  collection (which crashed the interpreter), and use the trashcan, so a
  long chain of them no longer overflows the C stack. Freeing a deep BDD
  (`BDDNode`) no longer recurses once per level: past 1000 nested frees
  the remaining nodes are freed from an explicit stack; a 1M-level BDD
  used to crash at the default stack size.

- **Performance: completing a tabled call no longer walks the whole table
  store.** The search for dormant SCC members at each completion visited
  every table of the module, so a program completing n tables (tabled
  fib) took O(n^2); `bench_tabling` scales about linearly now (n=16000:
  13.4 s -> 2.1 s). Answers, their order and WFS truth values are
  unchanged. `CLAUSAL_CHECK_SCC_MEMBERS=1` checks the new registry against
  the full scan at every completion (a debugging aid).
- **A long `.pl` / `.clausal` clause body loads.** A body of ~500 goals
  failed in the native reader and ~1000 in the parser with a bare
  `RecursionError`. The parser's operator loop, the reader's term
  transform, the lowering's walks (`Uses`, `_show`, clause/2's source
  body, the DCG body translation), the compiler's `final_yields` pass and
  the translator's goal collectors no longer recurse once per goal; each
  produces what the recursive walk did. A `;` chain of 32 or more
  disjuncts compiles as a balanced `Or` tree (same answers, same order:
  disjunction is associative), and a chain of 32 or more operands of one
  binary operator in a body as read or in a data term is built by
  `$right_nested`/`$left_nested` over a flat list, so the generated
  Python stays shallow. Conjunctions of 5000 goals and disjunctions of
  100k now load (slowly: 75 s for the 5000, 170 s for 30k disjuncts, 42 min for 100k). Still limited: a conjunction of ~10k goals exceeds
  CPython's compiler in the engine's generated code (a
  `GeneratedCodeError` naming the clause; it was already), and deep
  bracketed nesting (`s(s(...))` ~250 deep), a long if-then-else chain
  (~200) or a long conjunction held as data (`assertz((H :- ...))`, ~500)
  now fails with a load error naming the line and `resource_error(stack)`,
  not a bare `RecursionError`.

- **Every float comes before every integer in the standard order of
  terms**, whatever their values, as ISO 7.2.1 says (operator ruling
  2026-11-03, "as with ISO"). `compare(O, 1, 2.0)` gives `>` and
  `msort([3, 2.5, 1, 0.5], L)` gives `L = [0.5, 2.5, 1, 3]`; numbers used
  to be ordered by value, a float only before an equal integer. This
  changes `compare/3`, `@<`/2 and the rest, `sort/2`, `msort/2`,
  `sort/4`, `keysort/2` and `setof/3` on lists that mix floats and
  integers. Integers, decimals and fractions still order among themselves
  by value. Scryer agrees.
- **Clausal's own sorting builtins use the same standard order of terms**
  (operator ruling 2026-11-03: conform with ISO Prolog). `sort_by/3`,
  `max_by/3` and `min_by/3` compared keys with Python's `<` whenever it
  worked, so `sort_by(id, [2, 1.5, 1], L)` sorted by value while the same
  numbers with an atom added sorted in the standard order, and compound
  keys went name before arity; they now order keys as `msort/2` does.
  `dict_keys/2`, `dict_values/2`, `dict_pairs/2`, `set_list/2` and
  `gen_set/2` sorted by Python's `repr` (`10` before `9`, atoms before
  numbers); they now use the standard order too. `max_list/2`,
  `min_list/2` and `aggregate_all(max(E)/min(E), ...)` stay numeric (by
  value), as their documentation now says, and every sorting builtin's
  entry names the order it uses.

- **CLP(Q) (`CLAUSAL_CLPQ=holzbaur`): a long sum no longer takes
  quadratic time to read.** `{S = X1 + ... + Xn}` took 2.2 s at
  n = 2,000 and 473 s at 32,000; now 0.07 s and 2.4 s.  The normal form
  places each new term of a sum by binary search and compares two
  variables directly; the answers, residuals and variable order are
  unchanged (the differential goldens are identical).  Posting dense
  rows is about 3 times faster at 80 rows of 80 terms.

- **CLP(Q) port (`CLAUSAL_CLPQ=holzbaur`), performance: the back
  substitution skips the rows that do not hold its variable.** Each row
  keeps an index of its variables, so `delete_factor_hom/4` no longer
  scans a row without the substituted variable: posting a chain
  `X1 =< ... =< Xn` grows as n^2, not n^3 (complexity survey R1).
  `CLAUSAL_CLPQ_CHECK_ROW_INDEX=1` checks every skip against a full scan.
  The merges `add_linear_ffh/7` and `add_linear_11h/5` look each term's
  order up once, as `add_linear_f1h/6` already did (survey R4).  The
  same rows, the same answers, the same pivots.

- **CLP(Q) port (`CLAUSAL_CLPQ=holzbaur`): the variables one unification
  binds are verified in the order of the bindings, as 1.3.3 does under
  SICStus and Scryer** (ruling 2026-11-03; DEVIATIONS.md D3).  The first
  hook did every bound variable's work in the order of the store's member
  list, newest first.  Where several constrained variables of one store
  are bound in one unification and others stay unbound, a residual can
  now come out in another (Scryer's) basis: of 414 such workloads in the
  differential corpus one answer changed, to Scryer's exact residual, and
  one of 340 generated queries now matches Scryer where it did not; no
  answer that matched Scryer changed.  Performance: binding a chain
  `X1 =< ... =< Xn` as a list now does 1.3.3's n^2/2 row rewrites instead
  of about 2n, which costs more in the port (n = 800: 2.7 s to 10 s;
  one variable at a time, 11 s, is unchanged).

- **CLP(Q) port (`CLAUSAL_CLPQ=holzbaur`), performance: a back
  substitution no longer copies each row it rewrites.** Deleting the
  first term of a row now shares the rest of the row's list, as 1.3.3's
  `delete_factor_hom/4` shares the tail `Ts` of `[T|Ts]`, instead of
  copying it.  The trail keeps every row a binding replaces, so the
  copies kept n^3 terms alive when a chain was bound to numbers, and
  every full run of Python's cyclic garbage collector walked them all
  (85.6M kept terms at n = 800; the collector did not free any of them,
  because none were garbage).  Binding a chain of 800 to numbers in one
  unification: 11.5 s to 2.8 s (1600: 95.5 s to 13.3 s); one variable at a time:
  13.5 s to 3.0 s.  The rows, answers and decisions are the same (the
  differential goldens are identical).

- **CLP(Q) port (`CLAUSAL_CLPQ=holzbaur`), performance: binding a
  dependent variable no longer reads every row of its store.** The
  unification hook's stand-in pass (DEVIATIONS.md D3) read every row of
  the component on each binding; a dependent variable is in no other row
  of a solved form, so where every bound variable is dependent only the
  member list and the basis are rewritten
  (`CLAUSAL_CLPQ_CHECK_ROW_INDEX=1` reads the skipped rows and raises if
  one holds a bound variable).  Binding a chain of 800 one variable at a
  time: 21.1 s to 11.2 s.  The same answers and decisions (the
  differential goldens are identical).

- **CLP(Q) (`CLAUSAL_CLPQ=holzbaur`): a hook body that reaches the store
  through a fresh `Trail()` is refused too.** The port's entry points
  refused inside an attribute hook only when the trail they were given had
  hooks running, so a hook could bypass the rule with a fresh trail and get
  a wrong answer.  The checks now also read `hook_dispatch_depth()`: the
  entry points raise `permission_error(call, goal, Goal)` there, and so
  do clpfd's posts into CLP(Q) made on a trail other than the one whose
  hooks are running (on the hook's own trail they are queued, as before)
  (clausal/logic/clpq/DEVIATIONS.md D26).

- **CLP(Q) posts a term nested 100,000 deep** under both solvers
  (`lsum(N, X, T) :- ..., lsum(N1, X + 1, T)`, then `{Y >= T}`): the cell
  walk shared by every CLP post, the units scan, CLP(R)'s variable walk
  (run by `inf/2`, `sup/2`) and the legacy solver's linearisation use an
  explicit stack past a shallow depth; they raised `RecursionError`.  A
  cyclic expression under `{}`, `inf/2` or `sup/2` raises
  `type_error(evaluable, (+)/2)` on both solvers (was `RecursionError`
  under legacy and through `inf/2`/`sup/2`); `abs/1`, `min/2`, `max/2` of
  a too-deep argument, and a too-deep comparison of quantities, raise
  `resource_error(stack)`.  An error whose culprit is too deep to print
  no longer raises while building its message.  Every one of these walks
  keeps its path, so a cyclic term raises instead of looping for ever:
  `type_error(evaluable, F/A)` under CLP(Q) and CLP(R), units channel on
  or off, and `resource_error(finite_memory)` under clpfd with the units
  channel on (`X > 0`, `all_different/1`, `sum/3`, `scalar_product/4`,
  `element/3`, `global_cardinality/2` hung).  clpq DEVIATIONS.md D27.

- **CLP(Q) port (`CLAUSAL_CLPQ=holzbaur`): the `-g` printer's residual is
  the toplevel projection, not dump/3** (todo of 2026-10-23, deferred by
  the operator ruling of that date). It projects through project.pl's
  `project_attributes/2` and prints with the `attribute_goal/2` hooks of
  itf3.pl and geler.pl, as SICStus's toplevel calls them, so the order
  the goal names its variables in imposes no variable ordering:
  `ordering(Y < X), {X + Y = 10}` prints `{Y = 10 - X}` instead of
  raising `system_error(unsatisfiable_ordering)`. Answers print as
  Scryer's toplevel prints them: `{X + Y = 3}` is `{Y = 3 - X}` (was
  `{X = 3 - Y}`), `{X =\= 2}` stays `{X =\= 2}` (was
  `{X = 2 + _Q1}, {_Q1 =\= 0}`). A non-linear goal on a variable no
  answer variable reaches now shows (`{X >= 10}, {sin(Z) > 3}` prints
  `{X >= 10}, {3 - sin(_B) < 0}`, as the SICStus manual's toplevel
  does), named as the `-g` printer's other residuals name that variable
  (`freeze(_B,true)`), and a variable a non-linear residual mentions
  keeps its equation. Constraints on variables that neither an answer
  variable nor such a goal reaches are not projected (they would print
  nothing but hidden disequations, and projecting a large hidden store
  could exhaust the projection cap). dump/3 itself is unchanged. The
  default solver is unaffected. DEVIATIONS.md D28.

- **A `.clausal` or `.pl` file that fails to load reports every error,
  not the first** (operator ruling 2026-11-02: like a compiler). The
  native front end lowers the whole file before it refuses, and the
  module still never loads with a clause missing. The `SyntaxError` an
  import raises points at the first error, its message is `N errors`
  followed by one `file:line:` line per error in source order, and its new
  `.errors` attribute lists one `SyntaxError` per error: a
  `PrologSyntaxError` with its caret and ISO `.term` for a syntax error.
  `.errors` is `[itself]` when there is one error. A module that a
  `use_module` directive loads while the file is read (to find a
  `module/2` list) and that fails to load contributes its own errors, at
  its own `file:line`, once however many directives load it; when it is
  the only problem, its error is raised as before. In `iso_l3`, several
  refusals raise `LoweringRefusedMany` (a `LoweringRefused`; `.errors`
  lists them). The test runner's `<load>` result names them all, without
  the `(file, line N)` suffix of `str(SyntaxError)`, which names the first
  error but reads as the last line's. A `.seam` file is unchanged: it still
  stops at its first error.

### Fixed

- **Posting a cyclic expression to CLP(Z) is clpz's domain error, as in
  Scryer** (operator ruling 2026-11-04: "type_error if Scryer gives one";
  Scryer's clpz gives a domain error here, so the engine follows it). There
  is no occurs check, so `X = X+1` (the seam's `X is X + 1`) builds a
  cyclic term. In the seam, `X is X + 1, X == 1` (and `<`, `!=`, `>=`, the
  reified comparisons in `if_/3`) never returned; in `.pl` and `.clausal`,
  `X = X+1, X #= 1` and the reified connectives raised
  `resource_error(stack)`. A cyclic side of a comparison is now
  `domain_error(clpz_expression, Side)`, the whole side as posted (`Y #= X*2`
  names `X*2`), the left side first, a cycle in either side before a bad
  leaf in either (`a #= X` names X); a cyclic operand of a reified
  connective (`#<==>`, `#==>`, `#\/`, `#\`, `#=/3`, `if_/3` over them) is
  `domain_error(clpz_reifiable_expression, Operand)`, operands left to
  right. The context is as for every other clpz expression error: the
  builtin's indicator in `.pl`/`.clausal`, unbound in the seam. `in/2`,
  `labeling/2`, `sum/3` and `zcompare/3` already answered Scryer's
  `type_error(integer, _)`. The walk that already visits every node of a
  post finds the cycle on its way, keyed on the compounds reached through a
  bound variable, so an acyclic post pays almost nothing; the reified
  connectives check each operand exactly. CLP(B) is unchanged: Scryer's
  clpb gives no answer for a cyclic expression (ruling 2026-11-04: follow
  Scryer). Tests: `tests/iso/test_clpz_cyclic_scryer.py`.

- **A `.clausal` atom spelled like a runtime name loads in the sandbox.**
  `t(simplify, 1).` was refused as `python_statement`: the native front
  end binds each atom to itself (`simplify = $mint('simplify')`), and the
  audit refused any assignment to a name the loader injects. That exact
  shape binds a `str`, which calls nothing; any other rebinding is still
  refused (`seam_audit._own_atom_binding`).
- **clausal-sympy reads ISO arithmetic cells.** A `.clausal`/`.pl` term
  `X**2 - 4` reached SymPy as functions named `-` and `**`, and `solve/3`
  raised NotImplementedError; `+ - * / ** ^ mod` and unary `-`/`+` now
  convert as the seam's operators, in the units check too. (Re-pinned in
  `PACKAGE_ADAPTERS`.)

- **A tail-recursive clause whose head has a list pattern binds an unbound
  argument before restarting.**  The head meets an unbound argument by
  binding it to its list pattern only at the answer, which the in-place
  restart skips: `pq([], N) :- N > 0, M is N - 1, pq([], M).  pq([], 0).`
  answered `pq(L, 2)` with L left unbound (ISO and Scryer: `L = []`), in
  `.pl`, `.clausal` and `.seam`, since before 1.4.0.  Such a call now makes
  the ordinary tail call; a loop over a list it is given keeps restarting.
  Tests: `tests/test_tro_deferred_list.py`.

- **A predicate dispatched on a list argument answers in clause order.**
  Where a clause's head has `[]` or `[_|_]` at an argument and others a
  variable, the compiled dispatch ran the `[]` (`[_|_]`) clauses first and
  the variable-headed ones after, and an unbound argument ran the `[]`,
  then the `[_|_]`, then the variable-headed clauses: `lo(_, any).  lo([],
  nil).` (as rules) gave `lo([], X)` as nil, any where ISO and Scryer give
  any, nil, and `numlist(0, 0, L)` in `clausal/examples/nqueens.clausal`
  gave `[0]` before `[]`.  Each branch now runs its clauses in source order.
  Tests: `tests/test_list_dispatch_clause_order.py`.

- **Last-call optimisation no longer reverses the order of answers.**  A
  tail-recursive clause restarts its predicate in place, but only after the
  clauses below it have run, so where one of those answers the same call its
  answer came first: `p(N, X) :- N > 0, M is N - 1, p(M, X).  p(N, N).` gave
  `p(3, X)` as X = 3, 2, 1, 0 (ISO and Scryer: 0, 1, 2, 3), and `once/1` the
  wrong first answer, in `.pl`, `.clausal` and `.seam`.  A clause now
  restarts in place only where no later clause can answer first: it is the
  last clause, it cuts before its tail call, every later head cannot unify
  with its head, an arithmetic comparison it made before the tail refutes the
  later clause (`down(N) :- N > 0, ..., down(M).` before `down(N) :- N =<
  0.`; `up(I, N) :- I < N, ..., up(I1, N).` before `up(N, N).`), or the
  later clauses are keyed out by the call's bound argument, a runtime test
  (`cnt(N) :- N > 0, ..., cnt(M).` before `cnt(0).`).  Elsewhere the tail is
  an ordinary call and memory grows with the depth of the recursion, as it
  must where a later clause is still to be tried (`p/2` above).  Index
  buckets follow the same rule.  A predicate none of whose clauses may
  restart is compiled as with the optimisation off.
  Once a restart is pending, the clauses below it are skipped: they used to
  run first, and a head among them binding a frozen argument woke its goal
  ahead of the tail call's answers -- `freeze(X, (X == 0 -> throw(oops) ;
  true)), w2(1, X)` threw where Scryer answers `X = done` first.  A later
  clause whose head binds something of the call before its guard fails now
  lets the restart be taken only where that binding can wake no goal:
  the restarting head's term there is ground (`[]`, `f(1)`, `s(A)` with A
  evaluated; a seam tuple head reads as the compound it builds), or the
  later pattern is one functor over fresh variables (`s(A)`, `[H|T]`, not
  `[H]` or `[H, G|T]`, which bind into a partial list), or a run-time check
  finds the argument atomic or an unbound variable without attributes.  The runtime key test
  also passes an argument of another type than the later clauses' keys
  (`a(N) :- N > 0, ..., a(M).` before `a(x).  a(y).` called with an
  integer).  A restarting index bucket's answers are marked last again
  where they are.
  Tests: `tests/test_tro_clause_order.py`.

- **A loop through an indexed predicate runs in constant space again.**
  A predicate indexed on an argument is compiled into one function per index
  bucket, and a tail-recursive clause in one restarts the predicate in place
  through the dispatch loop.  Since 2026-09-05 no bucket, default or fallback
  function did: its compile asked whether the tail call is a self call under
  the function's own name (`count__p0_b1`), so every iteration made an
  ordinary call and held its frame.  `count(go, K, A, N) :- K > 0, K1 is K -
  1, A1 is A + 1, count(go, K1, A1, N).` beside three other `count/4` clauses
  peaked at 445 MB over 100000 iterations; it is now under 1 MB and twice as
  fast, in `.pl`, `.clausal` and `.seam` alike (a seam step written
  `K1 == K - 1` is still not taken as binding `K1`; see
  `todo/tro-seam-arithmetic-equals-does-not-count-as-binding-2026-11-04.md`).  A bucket restarts only from a
  clause that has no later clause in it or cuts before its tail call, so the
  order of answers is unchanged; a dynamic predicate keeps its clause-
  generation check.  Joint and two-level index buckets restart too, where one
  of their clauses may.

- **clausal-sympy no longer evaluates strings inside terms as Python.**
  A term the converter had no case for (a list, a dict, a compound whose
  functor is not an atom) fell through to `sympy.sympify`, which parses
  the strings inside it with `eval`. So `simplify(["__import__('os')..."], R)`
  ran Python, through every predicate that converts its input. Such a
  term is now a conversion failure: `sympy_term/2` raises
  `type_error(sympy_expression, Term)`, and the other predicates fail.
  Cyclic terms are detected exactly: a plain cycle (`X = f(X)`) used to
  throw `resource_error(stack)` and now gets that same conversion-failure
  treatment. The `sympy_term/2` tag cycle is now detected at its first
  repeated variable, not by catching `RecursionError`.

- **A tail call of a dynamic predicate sees the clauses its own clause
  asserted or retracted before it (the logical update view, ISO 7.5.4).**
  Tail-recursion optimisation restarts the predicate in place over the
  clauses the running call was compiled with. A prefix that changed those
  clauses and still counted as deterministic (`\+ \+ assertz(q(N1))`,
  `once(assertz(...))`, `findall(_, assertz(...), _)`, `once(retract(...))`)
  hid the change from the tail call: `q(N) :- N > 0, N1 is N - 1,
  once(assertz(q(N1))), q(N1).` answered `findall(x, q(2), L)` with `[]`
  where ISO and Scryer give `[x, x]`. Every compile had this, and since the
  recompile fix below a recompiled predicate too. A dynamic predicate's
  restart now first checks that its clause set is unchanged since the call
  began (a per-predicate generation count bumped by every clause write) and
  otherwise makes the ordinary call. A dynamic loop that writes other
  predicates keeps its constant-space restart (a 100 000-iteration counter
  loop runs in flat memory; without the restart it grows by about 800 MB).
  Static predicates compile as before. Pinned by
  `tests/iso_l3/test_l3_tro_logical_update_view.py`.

- **Binding one end of a long chain of CLP(FD) constraints no longer
  crashes the process.** With `X1 #= X0 + 1, X2 #= X1 + 1, ...` (or the
  seam's `N1 == N - 1` on an unbound `N`, as in a counting-down predicate
  called with its counter unbound), binding `X0` fixed each link inside the
  previous one: the narrowing that made the next variable a singleton bound
  it, the binding ran the FD attribute hook, and the hook propagated the
  next link. Every link took another level of C stack, and a chain of about
  4,500 links overflowed it (SIGSEGV), on every surface. A binding made
  while CLP(FD) is draining its propagation queue now puts the variable's
  constraints on that queue instead of propagating them in place, so a
  cascade of any length runs in constant C stack and reaches the same
  fixpoint. As a backstop for other hooks, nested attribute-hook dispatches
  raise `RecursionError` (`resource_error(stack)` to a program) when they
  have used 4 MB of C stack (768 KB on Windows) instead of overflowing it.
  Pinned by `tests/test_clpfd_deep_binding_cascade.py`.

- **A predicate recompiled after `assertz`/`retract` compiles as a fresh
  compile does; it no longer lowers its clause bodies against the first
  compile's context.** The lazy recompile handed the next compile the
  previous compile's body compiler, bound to that compile's context, so
  every recompile used the first compile's per-predicate settings and its
  body-IR cache, keyed by `id(clause)` of clauses long since freed. A
  tail-recursive dynamic predicate recompiled to different code from a
  fresh compile of the same clauses (an ordinary recursive call where the
  fresh compile restarts in place behind the `trail.commit_fresh` check;
  for a dynamic predicate that restart broke the logical update view, see
  "A tail call of a dynamic predicate sees the clauses..." above). When
  CPython reused a freed clause's address for a new clause, the recompile compiled the dead clause's body in its
  place: with a deep ground term in it, a `NameError` on a
  `$headlit_<id>` global
  (`test_deep_data_in_a_rule_goes_as_deep_as_in_a_fact`, depending on the
  hash seed and on what ran earlier in the process); with plain constants,
  the dead clause's answers. The recompile now takes the caller's own body
  compiler and optimisation set, and each body-IR cache entry holds its
  clause and is used only for that clause. Pinned by
  `tests/test_recompile_context.py`.

- **A deep seam clause body loads, or is refused by name and line; the seam
  compiler no longer leaks a raw `RecursionError`.** A `.seam` body nested
  170 deep (`X is ('f', ('f', ...))`) raised `RecursionError` with no
  position from `copy.deepcopy` in the dict-read lowering. That copy (and the
  `fix_missing_locations` pass over the generated module, the arithmetic
  `pi`/`e` marking prepass and the dotted-path reader) now run on an
  explicit stack and give byte-identical output, so a bracketed term loads
  up to CPython's own parser limit (197 levels of `('f', ...)`, 199 of
  `[...]`; past that CPython refuses it itself). What still recurses (the
  term rewriter, goal expansion, CPython's `compile()` of the generated
  module) refuses an item it cannot finish as a `SyntaxError` naming
  `resource_error(stack)` and the item's line, as the `.clausal` front end
  does: an operator chain `1 + 1 + ...` a few hundred long, an `and`/`or`
  chain about 1000 long. A chain long enough that `ast.parse` itself runs
  out (about 10,000) is refused naming the file.

- **The REPL star query, `clausal.reflection` and the transformed-code
  dumper refuse a deep input by name too.** They rewrite seam syntax outside
  module loading and still leaked a raw `RecursionError`: `*(X == 1 + ... + 1)`
  a few hundred long, `reify_ast` of such an expression or of an `and` chain,
  `reify_source` of a clause whose reified body nests that deep, and
  `dump_transformed` of a 180-deep term. Each is now refused as module loading
  refuses it, naming `resource_error(stack)` and the line (`ReifyError` from
  reflection; under IPython the cell is rejected and does not run, where it
  used to run untransformed). A star query conjunction or `and` chain about
  2000 long is now transformed (the location pass runs on an explicit stack
  and once per query, not once per conjunct); IPython's own walk of the cell
  overflows near 1000 levels, so there it is refused by name instead.

- **A call whose arguments are all ground and nested past the deep-literal
  bound loads.** `call((g1, ..., g20, call((...))))` nested 12 deep, a fact
  `h(T)` with `T` a 300-term `a+a+...+a`, or `X is 1+1+...+1` failed to load
  with `TypeError: object of type 'DeepLiteral' has no len()`. The rewrite
  that compiles deep ground data as one constant treated a call's argument
  list (`Call.args`) as a list term, so when every argument was ground and
  deep it replaced the whole list with one constant. It now rewrites each
  argument of a syntax node's child list on its own. A deep literal goal
  given to `call/N` is unknowable to the compile-time cut-over-table rule,
  like a goal built at run time; the run-time check covers it. The
  generated code of every program that loaded before is unchanged (checked
  on every `.pl`, `.clausal` and `.seam` file in the repository outside
  `packages/`). Pinned in `tests/test_deep_literals.py`.

- **Deeply nested `\+`, `findall/3` and long conjunctions load in linear
  time.** Load time doubled with each nested `\+` (or other construct
  compiled to a nested function): `\+` nested 16 deep took 5 s and 24 deep
  did not load in 100 s. The mark/undo invariant check walked every nested
  function again from each enclosing one; it now visits each node once and
  checks each function's marks against its own undos only (an undo in an
  enclosing function no longer counts). A long conjunction inside another
  long conjunction was lowered twice per level when the outer one was cut
  into segments, 2^depth times in all; the refold now calls the segments
  the nested conjunction's own fold made instead of lowering it again, so
  each conjunction is folded at most twice, also when its cut reaches a
  `\+` lowered again each time or a bagof/setof over a variable goal
  precedes it (such a body used to be refused
  segments and built by the outliner; it is now cut into segments too). The outliner for deep blocks no
  longer re-walks nested function bodies for each enclosing function, or
  looks for owners of names that no outlined scope binds. The generated
  code of every other body is unchanged (checked on every `.pl`, `.clausal`
  and `.seam` file in the repository). Now `\+` nested 64 deep loads in 0.05 s and `findall/3`
  in 0.1 s. Tests: `tests/test_invariant_errors.py`,
  `tests/test_body_segments.py`
  (todo/done/load-time-doubles-per-nested-negation-mark-undo-invariant-2026-10-16.md;
  the costs that remain are in
  todo/deep-nesting-load-costs-left-after-the-nested-negation-fix-2026-11-04.md).

- **A tail-recursive loop in ISO text runs in constant memory.** The `.pl`
  and `.clausal` front ends call `is/2`, `=/2`, `\=/2` and the arithmetic
  and standard-order comparisons as built-in predicates, and the
  tail-recursion rewrite did not count them as deterministic, so
  `spin(N) :- N1 is N + 1, spin(N1).` kept one generator frame per step
  (over 100 MB a second). They now count as deterministic, and `is/2` and
  `=/2` bind as the seam's inline forms do. None of them may be redefined
  (ISO `permission_error`). Answers are unchanged. A TRO predicate now
  also cuts its long non-TRO clauses into segment functions (it kept them
  inline before, under the old outliner); a TRO clause's own body is never
  cut. Tests: `tests/test_iso_tail_recursion.py`,
  `tests/test_body_segments.py::test_segments_in_a_tail_recursive_predicate`.
- **A quad's timeout always ends the query.** `--quads` bounded a query
  with ONE SIGALRM. When the alarm arrived during a garbage collection, its
  handler ran in the first Python code after it, a weakref callback, where
  CPython drops the exception as unraisable, and the query ran on with no
  limit (in a long pytest session `tests/test_quads.py` then grew until the
  process was killed). The alarm now repeats every 0.1 s after the limit
  until the quad's code has seen it, and the handler and timer are always
  restored. Tests: `tests/test_quads.py` (`test_a_lost_alarm_*`,
  `test_a_timed_out_quad_leaves_no_alarm_behind`).
- **A predicate with thousands of clauses compiles in linear time and
  memory.** The first call of a dynamic predicate after many asserts (and
  the load of a file with a large fact table) compiled one Python function
  per index bucket, each holding a copy of the compile's globals, and the
  FINAL pass built a set of every later clause's key for every clause:
  4.5 s at 2,000 asserted facts, 14 GB (killed) at 10,000. From 256 clauses
  a predicate now compiles to a clause table: plain-data facts stay terms,
  unified left to right with the call's arguments; other clauses are
  compiled one by one; dict indexes on each argument choose the candidates
  (`clausal/logic/compiler/clause_table.py`). 20,000 asserted facts: first
  call 0.3 s; 3,000 rules 4 s (each compiled once); a 10,000-fact `.pl`
  file loads in 3.4 s. Answers, their order, the logical update view,
  retract/clause/2 and errors are unchanged. Below 256 clauses the code is
  as before, except that the one-function compile's functions share their
  globals and the FINAL "no later clause can match" test covers only the
  last 64 clauses. Not observable in answers: a table fact binds the call's
  variables left to right (woken goals run in that order), a table
  predicate's rules get no tail-recursion optimisation, and "last answer"
  is detected per indexed argument. Tests: `tests/test_clause_table.py`.
- **A `#` comparison on a variable that has both CLP(FD) and CLP(Q) state
  posts to both stores**, both solvers. It went to CLP(Q) alone, so clpfd
  never narrowed or bound the variable: `X #>= 0, X #=< 5, {X + Y = 7},
  X #> 4` left X unbound, where Scryer (clpz and clpq together) gives
  `X = 5, Y = 2`, as Clausal now does. Applies to a comparison that is
  linear with integer coefficients over variables that all have FD state;
  one with a rational or fresh variable stays CLP(Q)'s alone, and `{}/1`
  still does not narrow an FD domain (as in Scryer) (DEVIATIONS.md D20,
  docs/clpq.md).

- **CLP(Q) optima refuse what clpfd's own constraints rule out**
  (operator ruling 2026-11-03), both solvers. An FD constraint posted
  before its variables had CLP(Q) state, a non-linear or global one, or a
  domain narrowed after promotion is not in the relaxation:
  `X in 1..5, Y in 1..5, X #= Y + 3, {D = X - Y}, maximize(D)` failed
  (the relaxation's `D = 4` binds `X = 5, Y = 1`), and `bb_inf([X, Y], -D,
  I)` answered `I = -4` under `holzbaur`. When clpfd refuses the
  relaxation's optimum that way, `maximize`, `minimize` and `bb_inf` raise
  `representation_error(fd_constraint_not_in_relaxation)`. Optima the FD
  constraints allow keep their answers (DEVIATIONS.md D29, docs/clpq.md;
  replaying such constraints into CLP(Q) is open in
  `todo/clpq-fd-constraints-posted-before-promotion-are-not-in-the-relaxation-2026-11-04.md`).

- **CLP(Q) optima over CLP(FD) variables never answer from the
  relaxation** (operator ruling 2026-11-03), both solvers. `maximize`,
  `minimize` and `bb_inf` raise `representation_error(fd_domain_with_holes)`
  when an FD variable with a hole is anywhere in the objective's component
  of the store, not only in the objective: `X in 0..2 \/ 8..10,
  {Y = X, Y =< 7}, maximize(Y)` failed, and with `{Y = 2*X + Z, ...}` the
  `holzbaur` solver answered `Y = 7`, a value only the hole allows.
  `maximize` and `minimize` whose relaxed optimum gives an FD variable a
  value that is not an integer raise
  `representation_error(fd_relaxation_not_integral)`: `X in 1..5,
  {2*X >= 3}, minimize(X)` failed though `X = 2` exists. So does the
  default solver's `bb_inf`, which binds the store, for an FD variable not
  in its integer list. Optima that answered keep their answers
  (DEVIATIONS.md D29, docs/clpq.md).
- **A clause body of 10 000 goals or more loads, and long bodies load in
  near-linear time** (operator ruling 2026-11-03), also when the body holds
  long goals of its own (a long conjunction in a catch/3 goal, an
  if-then-else branch, a `\+`, a disjunction branch). A trampoline clause body
  nests one block per goal, and the old fix outlined the deep tail into
  helpers nested inside each other: quadratic, and past ~10 000 goals
  CPython's compiler refused it (`GeneratedCodeError`). A conjunction that
  nests past CPython's limit is now cut into segments of bounded nesting,
  each a module-level generator run as a trampoline frame, with the
  conjunction's own continuation kept in the frame that runs it
  (`clausal/logic/compiler/body_segments.py`). Answers, their order, the
  last-answer report, exceptions, and cut, if-then-else, catch/3, `\+` and
  findall/3 across segment boundaries are unchanged; a body under the limit
  compiles exactly as before. A segment that could not be hoisted without
  changing what the code does is refused and the body built as before, by
  the outliner, which still fails past about 10 000 goals. Two shapes were
  refused that way and no longer are: a long conjunction nested in a long
  one cut while folding it plain (a 12 000-goal body with a 30-goal
  catch/3 died with `GeneratedCodeError`), and a cut in an if-then-else
  condition, whose mark the condition's function reads before it is set.
  `CLAUSAL_BODY_SEGMENT_HEIGHT=<n>` cuts every conjunction (for differential
  testing). Measured (`q(X,V1), ..., q(Vn-1,Vn)` in a `.pl` file, load):
  1 000 goals 2.7 s -> 1.5 s, 5 000 74 s -> 6.3 s, 10 000 refused -> 12.6 s, 50 000 78 s, 100 000 157 s (about 33 s of that is the front end). The FINAL pass over a long block (a long disjunction's
  branches, many clause arms) no longer rescans the rest of the block per
  statement: `p(X, Y) :- (X = 1 ; ... ; X = n), Y = X.` loads 10 000 disjuncts in 22 s (was 34 s), 50 000 in 111 s (was 584 s), 100 000 in 225 s (was ~2 500 s). Pinned by `tests/test_body_segments.py`.
- **listing/1 prints what Scryer prints for a `.pl` or Clausal Prolog
  predicate** (operator ruling 2026-09-25, "do what Scryer does"): each
  clause through Scryer's `portray_clause/1` layout -- variables `A`, `B`,
  ... with their sharing, operator syntax, `writeq` quoting, `"..."`
  strings, a rule's goals one per line at three spaces, if-then-else and
  disjunction laid out as Scryer lays them out -- and no header line. It
  printed the seam's `head <- (body).` after a `% p/2 — N clause(s)`
  header, a partial list as the compiler's `StarUnpack(...)` head pattern,
  and every variable inside a compound as `_`, so `p([H|T], H-T)` listed as
  `p([_0, StarUnpack((2, 5, 2, 6), _1)], -(_, _))`; it now lists as
  `p([A|B],A-B).`. A seam predicate keeps its header and seam spelling but
  no longer leaks head-pattern nodes (`[H, *T]`, `f(X)` rather than
  `StarUnpack(...)` / `Call(LoadName(...))`) and names its variables `_0`,
  `_1`, ... by first occurrence, so sharing shows. Both read the clause
  through `clause_ops.clause_terms`, the conversion clause/2 uses.
  Byte-compared against Scryer in
  `tests/iso/test_listing_portray_clause_scryer.py`; seam in
  `tests/test_listing_seam_clause_terms.py`.

- **clause/2 and retract/1 read a clause whose head holds a partial list**
  (`.pl`, `.clausal` and seam): on a dynamic `p([H|T], H-T)`,
  `clause(p([a,b], X), B)` found no clause, `clause(p(L, X), true)` bound
  `L` to `[_, StarUnpack(_)]`, and `retract(p([a,b], _))` removed nothing.
  `clause_ops.clause_terms` handed back the compiler's head pattern
  `[H, StarUnpack(T)]`, which unifies with no term; the Head is now the
  engine's partial list, its tail shared with the body, at any depth (nested
  lists, compound arguments). As in Scryer. Its output contract (terms in
  the runtime representation, no head pattern node, one fresh renaming
  shared by Head and Body) is documented on the function and pinned in
  `tests/test_clause_terms_shape.py`.
- **A long list a clause head builds after its body is built in linear
  time** (operator ruling 2026-11-03, R10). `mk(N, L, [N|T]) :- ...,
  mk(N1, L, T).` with a `[]` tail copied the rest at every level: N^2/2
  element copies, and every copy stayed alive (3.4 GB at 16 000 elements,
  over 8 GB at 64 000). When the star is a list of 64 or more elements, a
  list view or such a link, the head now builds a link
  (`clausal.terms.HeadLink`), flattened into one list on its first read;
  `deref` then rebinds the variable to that plain list, so every later
  read costs what it did. 16 000 elements: 1.9 s to 0.22 s, 3.4 GB to
  350 MB. Answers, element identity and promotion to text are unchanged
  (a copy that would be text is still built as text). An open-tailed list
  is still copied (a link there slowed `==` and `compare/3`). New:
  `clausal.logic.variables.deref_raw`, `deref` without the rebind. Pinned in
  `tests/test_head_link_build.py`; numbers in
  `todo/a-list-a-clause-head-builds-after-its-body-copies-the-tail-quadratic-2026-11-03.md`.

- **A clause head qualified with the file's own module defines the
  predicate** (`.pl` and `.clausal`): in a file whose `module/2` names `m`,
  `m:foo(1).` and `m:bar(X) :- ...` are clauses of `foo/1` and `bar/1`, as
  in Scryer; they loaded as clauses of `(:)/2`. A grammar rule
  `m:g --> ...` there defines `g//0`; it was refused.

- **A clause head qualified with another module is refused; `user:` in a
  file without `module/2` is the file** (`.pl` on both front ends, and
  `.clausal`; operator ruling 2026-11-03). Such heads used to load as
  clauses of `(:)/2`, and the translator refused every qualified head.
  `M:foo(1).` or `7:foo(1).` (a variable or non-atom module) refuses the
  file with Scryer's `permission_error(modify, static_procedure, (:)/2)`.
  `user:foo(1).` in a file with no `module/2` defines `foo/1` there, and
  `user:p(X)` reaches the file's `p/1`, written in a body or run by
  `call/N` or `-g`. Scryer treats such a file as module `user`. Any other
  module (`m:foo(1).`, or `user:` in a module file) is refused with "a
  clause for another module is not supported"; Scryer adds the clause to
  that module. `clausal_constants_trealla.pl` (`user:` heads) now loads on
  both front ends.

- **`:- .` defines `(:-)/0`, and a `(:-)/1` or `(:-)/2` head is refused at
  run time too** (operator ruling 2026-11-03, following Scryer). The loader
  refused every `:-` head as a "control construct". It now refuses only
  arities 1 and 2, with `permission_error(modify, static_procedure,
  (:-)/N)`, so `:- .` loads and `call((:-))` succeeds, as `assertz((:-))`
  already allowed. `assertz/1` and `asserta/1` accepted
  `((a:-b):-true)` and `((:-a):-true)`, and `retract/1` and `retractall/1`
  failed or succeeded on them. All four now raise Scryer's
  `permission_error(modify, static_procedure, (:-)/N)`.

- **A set prints its elements in the standard order of terms** (operator
  ruling 2026-11-03): `writeq/1`, `print/1`, `write/1`, the toplevel
  answer, `term_str`, `term_pformat` and `term_html` all print
  `{2.0,1,10,'B c',a,f(x)}`. They used to print in Python `repr` order.

- **A file's own definition of a special form's name runs in its own
  bodies** (2026-11-03; follows operator ruling 2026-10-24). A `.pl` or
  `.clausal` file may define a special form that is no ISO built-in
  (`forall/2`, `call_cleanup/2`, `setup_call_cleanup/3`, `call_nth/2`,
  `count_all/2`, `freeze/2`, `when/2`, `findall/4`, `catch_error/2`,
  `catch_recover/3`, `eval_/2`), by clauses or `dynamic/1`. Its own body
  goals of that name, and `call/N` from it, ran the special form and
  ignored the definition: `forall(X, _) :- X = mine.` then
  `findall(X, forall(X, true), L)` raised `instantiation_error`; it now
  gives `L = [mine]`, as Scryer does. The arguments are passed as written
  (data, not goals). Other modules keep the special form, and so does a
  seam module that defines the name. Whether the file defines the name is
  decided from its whole text however it is laid out (indented heads,
  operators, `own:` qualified heads, dynamic/1). A definition that only a
  `term_expansion` rule makes is refused when a body calls the name
  (`UnseenSpecialFormDefinitionError`), where Scryer runs it. Scryer
  refuses a file that defines `findall/4` (its own builtin); the engine's
  refusal stays ISO's set. Pinned by
  `tests/iso/test_own_special_form_names_scryer.py`.

  `m:g --> ...` there defines `g//0`, and `dynamic/1`, `discontiguous/1`,
  `table/1` and the `constants_number_*` tables take `m:p/N` (or
  `m:(p/N)`) as `p/N`; both were refused. A head qualified with any
  other module: see the entry "A clause head qualified with another
  module is refused" above.
- **library(clpq)'s `{}/1` is callable** on the native front end (`.pl` and
  Clausal Prolog): `call({X > 1})`, `G = {C}, call(G)`, a variable goal,
  `findall/3` over a brace goal held in a variable, `call({}, C)` and a
  toplevel `-g "{X > 1}"` post the block as a written `{C}` does, under
  both CLP(Q) solvers, where each raised `existence_error(procedure, {}/1)`.
  An import of library(clpq) (with or without an import list) brings in
  `{}/1` from `clausal/stdlib/clpq_braces.clausal`, which posts through
  `clpq.rational/1`; a file's own `{}/1` still wins, and without the import
  `{}/1` stays undefined, as in Scryer.

- **The CLP(Q) port unifies constrained variables with each other about
  1.8 times faster** (`CLAUSAL_CLPQ=holzbaur`). Unifying a chain
  `X1 =< ... =< Xn` with n variables `Yi >= 0` took 2.92 s at n = 200 and
  25.1 s at n = 400; it takes 1.73 s and 13.8 s. Implementation only: the
  merge of two rows looks each variable's order up once instead of at
  every comparison. The remaining cubic growth is 1.3.3's own (n^2 rows
  rewritten, each n/3 terms long), so legacy (0.11 s at n = 200) stays
  faster on this shape (DEVIATIONS.md D24).

- **A tabled answer keeps its CLP(Q) constraints.** With `p(X) :- {X >= 1,
  X =< 5}` tabled, an answer handed out from the table (a second call, or a
  call in the first one's continuation) was an unconstrained variable:
  `(p(X), sup(X, S))` failed and `(p(X), X = 6)` succeeded. The table now
  stores each such answer with the constraints projected onto its
  variables (the selected solver's `dump/3`) and posts them again on every
  replay, under either solver, including a negation's scan of a complete
  table (on the caller's trail, so `{X >= 10}, \+ p(X)` holds under the
  default solver too) and a conditional answer of `query_wfs`. CLP(Q)
  answers are kept **modulo entailment**: a new answer whose constraints
  entail those of a stored answer of the same shape is not new. So
  `p(X) :- {X >= 0}. p(X) :- p(Y), {X >= Y + 1}.` completes (it did not
  while answers were compared by their text), and the same constraints
  written two ways are one answer. Termination is not guaranteed in
  general: a recursion whose answers keep getting more general does not
  complete (docs/tabling.md). An answer whose constraints are all CLP(Q)
  waits for its table to complete, so `findall(X-Y, (c(X), c(Y)), L)` with
  `c(X) :- {X >= 1}. c(1). c(2).` gives all 9 pairs. `dif/2`, `freeze/2`
  and CLP(FD) constraints on a tabled answer are still lost on replay
  (todo/tabled-answers-drop-their-constraints-on-replay-2026-07-05.md).

- **A CLP(FD) variable brings its bounds to `in_q/1,3` and to the
  objective of `sup/2`, `inf/2`, `maximize`, `minimize` and `bb_inf`.**
  With `X in 1..5` and no CLP(Q) state, `sup(X, S)` failed (unbounded) and
  `in_q(X, 0, 20), sup(X, S)` gave 20; both give 5 now, on both solvers
  (DEVIATIONS.md D29). The default solver's promotion of an FD variable
  whose domain has an infinite end (`X #\= 3, {X =< 7}`) raised
  `OverflowError`; that end is left open now.
  `maximize`, `minimize` and `bb_inf` raise
  `representation_error(fd_domain_with_holes)` when a variable of the
  objective (or of `bb_inf`'s integers) is an FD variable whose domain has
  a hole (`X in 1..3 \/ 7..9`): the store holds only the domain's hull,
  so `bb_inf` gave 5, a value in the hole, and `maximize`/`minimize` failed
  where a value exists. `sup/2` and `inf/2` answer on the hull (a
  relaxation: `inf(X, I)` gives 4 there with `{X >= 4}`).

- **CLP(Q)'s default solver refuses a non-linear constraint with an ISO
  error, not a Python `TypeError`.** `{X * Y = 10}`, and `inf/2`, `sup/2`,
  `minimize/1`, `maximize/1` and `bb_inf` on a non-linear objective, raise
  `domain_error(linear_expression, Operand)`; an operand that is no
  arithmetic expression raises `type_error(expression, Culprit)`, as
  `entailed/1` and the `CLAUSAL_CLPQ=holzbaur` port do. The port still
  delays a non-linear constraint. A program that caught `TypeError` here
  catches the error term now.

- **The CLP(Q) port's errors name a non-linear base by its expression.**
  `bb_inf([sin(X)], X, I)` under `CLAUSAL_CLPQ=holzbaur` raised
  `type_error(expression, NonlinearBase('sin', ...))`, a Python object in
  the error term; it raises `type_error(expression, sin(_))`. Error
  reporting only, the algorithm is 1.3.3's (DEVIATIONS.md D25).

- **The installed package ships Clausal Prolog examples, and its maps link
  to the online docs.** `clausal/examples/` now holds a `.clausal` version of
  every example next to the `.seam` one. Before, the wheel shipped no
  `.clausal` file at all, so a reader saw only the seam. The `AGENTS.md`
  maps in the package linked docs pages by relative path (`../docs/...`),
  which don't exist in an installed tree; they now link
  `https://clausal.pl/<page>/`, and repository files link GitHub.
  `tools/wheel_smoke.py` now runs every shipped example's tests and fails
  on a relative link that leaves the package. It runs every check and names
  each failure, instead of stopping at the first.
- **The tooling's operator tables match Scryer's** (2026-10-28). The ISO
  table lacked `div` (400 yfx, ISO Cor.2). The `scryer` dialect (Scryer
  with library(clpz) loaded) lacked Scryer's built-in `+` (fy 200), `div`
  and `rdiv`, and of clpz's operators it had only the six `#` comparisons,
  without `in`, `ins`, `..`, `#` and the reified connectives (`#\`,
  `#/\`, `#\/`, `#==>`, `#<==`, `#<==>`). A `.pl` file read in that dialect
  now parses them. Writing is separate (`Dialect.write_operator_table`,
  `Dialect.writer_table()`): the `.seam`-to-Prolog exporter writes only
  operators built into Scryer and Trealla, so `div` is now an operator
  (`Q is 17 div 5`, was `div(17, 5)`) while a library's stay canonical
  (`in(mother, p)`), because a file that holds one as data and does not
  load the library must read back. Scryer's internal
  `non_counted_backtracking` (700 fx) is left out. Pinned against Scryer's
  `current_op/3` in `tests/test_operator_tables_vs_scryer.py`.

## 1.3.0 (2026-10-29)

A minor release. The engine reports when an answer is the last
(`solve_with_last`, `call_with_last`), and the `?-` top-level ends such an
answer with its full stop, as Scryer's does. Pending `freeze/2` and
`when/2` goals print as goals, and `frozen/2` is new. `clausal --quads`
runs the quads in a file. The top-level gains colour schemes, interrupt
by key press, Tab completion and `[user].`. CLP(Z) propagation was checked
against Scryer's for every operator in every direction, and 89 cases where
it was weaker are fixed. The default (legacy) CLP(Q) solver decides
strict inequalities on every post, which fixes stores it wrongly accepted.
Partial lists, cycles, `dif/2` and the standard order were fixed against
a differential fuzzer run against Scryer.
Answers that print residual constraints may read differently; see Changed.

### Added

- **`solve_with_last` / `call_with_last`: knowing an answer is the last**
  (2026-10-24), an addition to the 1.x API surface
  (`docs/public-api.md` 1.3). Each yields `(trail, last)`: `last` is True
  only when the engine knows no other answer can follow, so a caller -- an
  interactive top-level -- can print `X = c.` for `member(X, [a,b,c])` and
  `X = 1.` for `X = 1` without asking for, or computing, another answer;
  False means it does not know (never a false True). Known last: the
  builtins with one answer (`=/2`, `is/2`, comparisons, type checks,
  `dif/2`, ...); `member/2`, `between/3`, `select/3`, `nth0/3`, `nth1/3`,
  `append/3`, `length/2` at their last answer; `once/1`, `\+`,
  `findall/3`, `forall/2`, `call/N`; a conjunction whose earlier goals had
  given their last answer; the last arm of a disjunction; and a user
  predicate's answer from a clause with no choice left in its body when no
  later clause can match (the last clause, first-argument indexing, or a
  small table whose later first arguments cannot match the call's:
  `q(1). q(2).` called as `q(1)`). Not yet known (answers False):
  `catch/3`, `setup_call_cleanup/3`, tabled predicates. Not always known:
  an if-then-else with an else branch, and an answer at which a constraint
  woke a goal (which may answer False).
  `CLAUSAL_DISABLE_OPT=final_yield` (or
  `clausal.logic.trampoline.set_final_enabled(False)`) turns it all off.
  Pinned by `tests/test_solve_with_last.py`,
  `tests/iso/test_last_answer_scryer.py` (each query against Scryer's
  top-level, which prints the full stop only after an answer it knows is
  the last), `tests/test_solve_with_last_property.py` (over the test
  programs: an answer reported last is the last one, compared with a run
  with it off) and `tests/test_final_leaves_no_bindings.py`.

- **Colour schemes for the `?-` top-level's answers** (2026-10-25): `c` at the
  answer prompt, or F2 / Ctrl-X c at `?-`, cycles `off` and `variables` (each
  variable name in a colour from a stable hash of the name, from a palette of
  24 ANSI-256 colours); `CLAUSAL_COLOUR` names the starting scheme
  (`clausal/toplevel_colour.py`, `tests/test_toplevel_colour.py`, pty tests in
  `tests/test_toplevel.py`).

- **Top-level: Esc interrupts a search, Tab completes, `[user].`,
  `CLAUSAL_PAGE`, readable names** (2026-10-28): a lone Esc interrupts a
  running query and other keys typed meanwhile are kept as typeahead; Tab
  completes predicate and library names; `[user].` enters clauses; with
  `CLAUSAL_PAGE=N` the top-level shows N answers before asking; unbound
  variables print as `_A`, `_B`, ... instead of `_123`; and the answer
  shows `dif/2`, CLP(FD) and `freeze/2` constraints on variables no answer
  variable reaches, as `call_residue_vars/2` finds them (a new
  `Trail.attvars_since(mark)`), so an unsatisfiable `X #> Y, X #< Y` no
  longer answers `true.` (`clausal/toplevel_input.py`,
  `clausal/toplevel_complete.py`).

- **`frozen/2`** (2026-10-26, operator ruling 2026-10-26): `frozen(Term,
  Goal)` unifies `Goal` with the `freeze/2` and `when/2` goals pending on the
  variables of `Term`, as one conjunction (`freeze(X,g)`,
  `(freeze(X,g),when(nonvar(Y),h))`), or `true` when there are none -- SWI's
  `frozen/2` (Scryer has none), in plain form, and limited to `freeze/2` and
  `when/2` (SWI also lists `dif/2` and other attribute goals). From Python,
  `clausal.logic.coroutining.pending_goals(variables)` gives the same goals
  as a list. Pinned in `tests/iso/test_freeze_when_residuals_scryer.py` and
  `tests/test_freeze_when_residual_goals.py`.

- **Quads** (2026-10-24): on the native front end, a `?- Query.` in a `.pl`
  or `.clausal` file and the answer descriptions after it (`X = 1 ; X = 2.`,
  `type_error(atom, 1).`, `..., ad_infinitum.`, pending `dif(X, a)`) no longer
  refuse the load: the loader skips them (Neumerkel; Trealla #1063). The
  skip is exactly: the query, then each following clause-shaped item that is
  an answer description, up to the first that is not (a fact of that shape
  written right after a query is dropped); a query that is a directive's goal
  (`?- dynamic(f/1).`) is skipped with a warning. `label ?- Query.` and
  `X ~~ '14.2000'` are read only in that context; the program's operator
  table is unchanged. `clausal --quads FILE` runs each quad as a test
  (`clausal/quad_runner.py`, `tests/test_quads.py`), modelled on Trealla's
  `library/quads.pl` (not equal to it: `sto` is not checked, cyclic answers
  are not matched, a label is an atom). A pending `freeze/2` or `when/2` now
  counts as pending (`maybe`) in a quad. The translator front end still refuses a query.

### Changed

- **The `?-` top-level ends an answer it knows is the last with `.`**
  (2026-10-25), as Scryer's does: `member(X, [a,b,c])` ends `X = c.`,
  `between(1, 3, X)` ends `X = 3.`, `q(1)` against `q(1). q(2).` is
  `true.`, with no key asked for and nothing computed ahead. It reads
  `solve_with_last` (above); the table of goals that cannot leave a choice
  stays as a fallback (the goals after a top-level `!`). An answer the
  engine does not prove last is asked about as before, and a next request
  that finds none prints `false.`. Pinned in `tests/test_toplevel.py`.

- **Compiled predicates mark the answers they know are their last**
  (2026-10-24). This is what `solve_with_last` reports; no answer, order,
  side effect or binding left after a search changes (the search is still
  pulled to its end after a last answer). The generated code differs
  (`tests/golden/*.codegen.txt` regenerated).

- **`-g` and `?-` print a pending `freeze/2` or `when/2` as its goal**
  (2026-10-26, operator ruling 2026-10-26), where they printed `true.`:
  `freeze(X,write(hi))`, `when((nonvar(X);ground(Y)),g)`, as Scryer prints
  them, in plain form like `dif(X,a)` (no `freeze:` or `user:` qualifier).
  Several freezes on one variable print as one `freeze/2` of their
  conjunction (`freeze(X,((g,h),i))`); a `when/2` keeps its whole condition,
  with what was bound since (`X = 1, when(ground(f(1,Y)),g)`); `when/2` goals
  on one variable come newest first; a goal whose variable is bound since,
  or a disjunction whose goal ran, is gone. The goal is not stored: the
  delayed goal's thunk builds it from its own variables when asked, so
  installing and waking a delay cost what they did (a freeze/when
  microbenchmark within 5% of 1.2.0). A compiled
  `when((C1, C2), G)` is now installed by the run-time `when/2` (as a cell
  condition already was), so its residual keeps the whole condition.
  Every row is checked against Scryer's toplevel in
  `tests/iso/test_freeze_when_residuals_scryer.py` (`.pl` and `.clausal`, C
  and Python trampolines); `tests/test_toplevel.py::test_residual_freeze_and_when`.

### Fixed

- **Unifying two frozen variables merges their delays** (2026-10-27,
  operator ruling 2026-10-24: a non-conformity is a bug). `X = Y` with both
  unbound and both carrying `freeze/2` or `when/2` goals ran the bound
  side's goals at once, with the variable still unbound (`woke2(_37)`), so a
  goal that binds its own variable produced answers that do not exist. Now
  nothing runs: the goals move onto the surviving variable after its own
  (trailed, undone on backtracking), print as one residual
  (`X = Y, freeze(X,(g,h))`), and all run when it gets a value, as in
  Scryer. A `when(ground(T), G)` re-check no longer re-installs itself on a
  variable it already waits on, which ran `G` twice. Woken goals now run
  in Scryer's order (operator ruling 2026-10-27: Scryer is the reference):
  a variable's `freeze/2` goals, in posting order, before its `when/2`
  goals, newest first, whatever order they were posted in (they ran in
  posting order, mixed); of two aliased variables, the one that got its
  first attribute first has its goals first, whichever way the alias is
  written; and a variable aliased to one bound later in the same
  unification wakes with it, after its goals (`f(X,Y) = f(Y,1)`, both
  frozen, ran Y's goals first). `register_attr_hook(key, fn, merge=True)`
  marks a key whose attribute is a list of delayed goals the engine merges
  on an alias. Which variable counts as attributed first is trailed: an
  attribute (or an alias) undone by backtracking does not make a variable
  older (`(dif(X,1), fail ; true), freeze(Y,g), freeze(X,h), X = Y, X = 1`
  runs g first, as Scryer). Pinned in
  `tests/iso/test_freeze_alias_merge_scryer.py` (Scryer oracle rows; `.pl`
  and `.clausal`, C and Python trampolines) and
  `tests/test_coroutining.py::TestFreeze::test_bare_unify_of_two_frozen_vars_merges`.

- `dif/2` on a cyclic or very deep term answers as Scryer does instead of
  raising `error(resource_error(stack), _)` ("_collect_free_vars: term
  nesting too deep"): `X = f(X), dif(Y, X)` suspends on `Y` (the answer
  shows `dif(Y,f(...))`), `X = f(X, V), Y = f(Y, a), dif(X, Y)` suspends
  on `V`, two 100k-deep terms suspend, and a goal woken by `freeze/2` that
  posts such a `dif` no longer raises.  The walk that collects the
  variables to suspend on (C and Python) is iterative past a depth
  threshold, with a visited set, as `term_variables/2`'s is.  And the
  trial unify of `dif/2`, its wake-up hook and the reified `=/3` /
  `dif/3` no longer runs the occurs check, which answered for finite
  trees: `dif(X, f(X))` succeeded with nothing to wait on, so a later
  `X = f(X)` made both sides one rational tree.  It now suspends, as in
  Scryer and SICStus, and `=(X, f(X), T)` gives `T = true` then
  `T = false` (operator ruling 2026-10-24: a non-conformity is a bug).
  Rows against Scryer in `tests/iso/test_dif_cyclic_scryer.py`.

- **A partial list is the compound `'.'/2`** (2026-10-28, operator ruling
  2026-10-24: a non-conformity is a bug; found by the differential fuzzer,
  `tests/fuzz/scryer_diff.py`). `functor/3`, `arg/3` and `=..` failed on
  `[B|A]`; they now answer `'.'/2`, `B`, `A` and `['.',B,A]`. The standard
  order keyed a partial list in the opaque band, after every term, so
  `compare(R, [B|A], [1|A])` gave `>` and `compare(R, [a|A], f(a,b))` gave
  `>`; both are `<`. A proper list against an improper one compared an
  element with the other's tail: `compare(R, [a,b], [a|c])` gave `<`
  (ISO 7.2.1, `'.'(b,[])` against `c`: `>`) and `[a|T]` sorted after
  `[a]`. Lists now key as their spine, cell by cell, with what the spine
  ends in (`[]` or the tail) as its last slot. Scryer orders some of these
  pairs otherwise (`[a|T]` against `[a]`: `>`); Trealla agrees with ISO
  and with Clausal. Rows in `tests/iso/test_fuzz_findings_scryer.py`
  (Scryer oracle rows, and Trealla for the list-order rows).

- **A cycle through a partial list no longer overflows the stack**
  (2026-10-28, operator ruling 2026-10-24). `B = g([B|A]), writeq(B)`,
  `X = [a|T], T = [X|T], X =.. L` (also `functor/3`, `arg/3`),
  `B = [B|E], dif(1, B)` and `dif(A, g(B)), A = B, B = [A|B]` raised
  `error(resource_error(stack), _)`: walking the list walked every
  element, and the element led back to the list. The writer, the
  decomposition builtins, the unifier's partial-list pairing and a
  partial list compared with a number or an atom now read the elements
  as they are. They answer as Scryer does (`g([...|_A])`, `'.'`, `true`).

- **A `dif/2` on two variables no longer vanishes when one is bound to a
  plain variable** (2026-10-28, operator ruling 2026-10-24). The wake-up
  hook tries a pair's unification to see whether it is still possible; the
  try binds the pair's own variables, so their `dif/2` hooks ran inside it,
  met the same pair with its two sides made one, and called it violated.
  The try failed and the hook dropped the pair as if it could never be
  violated: `dif(A, E1), copy_term(E1, E2)` left no `dif` on `E2`. A hook
  now skips a pair whose own try is running further out (C and Python
  twins, per thread). Answers show `dif(A,E1), dif(_A,E2)`, as Scryer.

- **The `dif/2` goals an answer shows are Scryer's** (2026-10-28, operator
  ruling 2026-10-24). A pair that a binding made true for good is no
  longer shown (`dif(C, [a|B]), C = 1` printed `C = 1, dif(1,[a|B])`;
  now `C = 1`); the variables of a partial list in the answer are seen
  (`dif(A, b), copy_term([A|B], E)` showed no `dif` on `E`'s first
  element); constraints on variables reached only through another
  constraint are shown (`dif(_B,_A)`, as Scryer projects them); and an
  operator atom argument is written as an argument, `dif(A,=)` (it was
  `dif(A,(=))`). The rows are in `tests/iso/test_fuzz_findings_scryer.py`.

- **`[X|C] = [A,B|C]` succeeds, with `C = [B|C]`** (2026-10-28, operator
  ruling 2026-10-24). A partial list against a longer one that ends in the
  same tail was refused as cyclic, a rule from before the engine had
  rational trees; `=/2` has no occurs check (ISO 7.3.2), and Scryer
  answers `C = [B|C]`. The tail is now bound to the cyclic list, as
  `C = [B|C]` binds it. (A hole that the other list holds before its end,
  `[1, *A, 2]` in the seam, still fails: no term has it.)

- **`==/2` and `\==/2` no longer run a delayed goal** (2026-10-28,
  operator ruling 2026-10-24). They try a unification on a scratch trail to
  see whether it binds anything, and a binding woke the `freeze/2` or
  `when/2` goal on the variable and ran it there:
  `freeze(D, write(t1)), f(A,D) \== f(A,g(B))` printed `t1`. The scratch
  trail now defers what it wakes, and drops it.

- **CLP(Z) propagates through the non-linear operators in every
  direction** (2026-10-28, operator ruling 2026-10-24: a non-conformity is
  a bug; Scryer's clpz is the reference).  A comparison over `*` of two
  unknowns, `//`, `div`, `mod`, `rem`, `^`, `min` or `max` was checked over
  the expression tree and narrowed only a bare-variable side: `R*T #= 14,
  T = 7` left R unbound (Scryer: `R = 2`), `X #= Y mod 3` left X in
  `inf..sup` (`0..2`), `5 #= 13 // Y` never touched Y, and `X #= Y // 3,
  X = 2` left Y unconstrained (`6..8`).  Each such sub-expression is now a
  fresh variable with its own propagator (`clausal/logic/clpfd_nonlinear.py`),
  bounds in every direction, a divisor's 0 removed, domain consistent on
  small operands; inside a reified comparison the total ones (a product, a
  division by a non-zero constant) are lifted too.  A generated matrix of
  2036 rows (every operator under every relation, early and late binding in
  every order, nesting, reification, bignums, division by zero) agrees with
  Scryer or is narrower and sound on every row
  (`tests/iso/test_clpz_propagation_matrix_scryer.py`); on 285bdb8e 89 rows
  were weaker than Scryer and 34 wrote `fd_dom/2` differently.  Pinned without the oracle in
  `tests/test_clpz_nonlinear_propagation.py`.

- **A linear CLP(Z) disequality prunes once all but one variable are
  known** (2026-10-28).  `X #\= Y + 1, Y = 2` kept 3 in X's domain and `3
  #\= Y + 1` never touched Y: the disequality over a tree pruned only when
  the whole tree was ground.  8-queens with `Q #\= Q1 + D` posts finds all
  92 solutions about 3x faster for the earlier pruning.

- **A two-variable CLP(Z) sum keeps domain holes** (2026-10-28): `X - Y #=
  0` with `Y in 1\/3\/5` gives `X in 1\/3\/5` (it was `1..5`), as clpz's
  `pplus` does, in the C propagator and its Python twin alike; and a linear
  equation with a coefficient beyond int64 (`Z #= X * Y, Y = -2^70`) posts
  a scalar product rather than a check over the tree.

- **`fd_dom/2` writes a one-value piece of a union as the integer**
  (2026-10-28): `X in 1\/3, fd_dom(X, D)` gives `D = 1\/3`, as Scryer
  does (it was `1..1\/3..3`).  A single interval stays `3..3`.

- **CLP(Z) `min`/`max` no longer lose solutions' pruning** (2026-10-28):
  their propagator narrowed an operand to a domain computed before it
  narrowed the result, and narrowing the result runs the other
  propagators at once, so a domain they had just narrowed was widened back.
  A reported search with a reified implication found 228 solutions, among
  them `[1,5,0]`, which violates it; Scryer finds 214.  The new
  propagators intersect with the current domain before every narrowing
  (as does clpz's exact division `/`).  Pinned in
  `tests/iso/test_clpz_reported_rows_scryer.py`, with the `//` backward
  propagation reported with it (`X in 0..20, Q #= X//4, Q #>= 3` gives
  `X in 12..20`); the matrix has solution-count rows for the class.

- **The default CLP(Q) solver decides strict inequalities on every post**
  (2026-10-28, soundness).  Legacy kept `l < r` as `l =< r` plus a passive
  `l =\= r`, checked only once its variables were fixed or after a binding
  or an equality, so a strict bound closed by inequalities alone was
  accepted: `{X >= 0}, {Y >= 0}, {S = X + Y}, {S < 0}` succeeded in 18 of
  its 24 posting orders, and `{X < Y}, {Y < X}`, `{X < Y, X >= 3, Y =< 3}`
  and `{X < Y}, in_q(X, 3, 10), in_q(Y, 0, 3)` all succeeded.  The simplex
  now keeps each bound's strictness and reads a strict bound as a
  delta-rational (`X < 3` is `3 - d` for an infinitesimal `d`; Dutertre
  and de Moura), so feasibility decides strictness with no extra LP; only
  `=\=` stays a passive disequality.  Answers as the port
  (`CLAUSAL_CLPQ=holzbaur`) gives them: `sup/2` and `inf/2` give the bound
  whether attained or not; `maximize/2` and `minimize/2` fail on an
  optimum that is not attained, and no longer bind another variable onto
  its strict bound (`{X =< 3, 0 < Y, Y < 1}, maximize(X)` failed);
  `bb_inf/3` respects strict bounds (`{X > 0, X =< 2}, bb_inf([X], X, I)`
  failed, now `I = 1`).  A residual keeps a strictness that a projected-away
  variable carried: `{X < Y, Y < 3}` onto `X` printed `{X =< 3}`, now
  `{X < 3}`; other residual text is unchanged.  Also fixed, found by the
  differential below: a `=\=` posted after an equality that already decides
  it (`{X + Y = 1}, {X + Y =\= 1}`) was accepted.  Cost: a chain of 200
  `<` posts still takes about 0.05 s, and labeling it about 6 s instead of
  21 s.
  Pinned in `tests/test_clpq_legacy_strict_bounds.py` (both solvers, plus a
  seeded differential of legacy against the port over 400 random stores;
  a sweep of 13,400 found no other difference) and
  `tests/audit_2026_07_05/test_08_clpqr_z3.py::TestClpqSoundness::test_strict_cycle_fails`
  (its xfail is gone).

## 1.2.0 (2026-10-25)

A minor release (operator ruling 2026-10-25): the interactive ISO `?-`
top-level, and ISO conformity fixes, among them cyclic terms as rational
trees, Scryer's syntax-error terms, the stream and `read_term` builtins and
`repeat/0`. Bare `clausal` now opens `?-`, not the Python REPL (`clausal
--python` does); read Breaking before upgrading.

### Breaking

- **Bare `clausal` opens the `?-` top-level, not the Python REPL**
  (2026-10-24, operator ruling), and **`clausal FILE` with no `main/0`, run
  from a terminal, opens `?-`** instead of loading and exiting (piped stdin
  still gives the load check). Migration: the Python/seam REPL is `clausal
  --python` (or `clausal-repl`); a load check from a script is `clausal FILE
  < /dev/null`.

### Added

- **An interactive ISO `?-` top-level** (2026-10-24, operator ruling): bare
  `clausal` and `clausal --toplevel FILE` read queries up to `.`, print
  answers as `-g` does (sharing, cycles, strings, operators, `dif/2` and
  CLP(FD) residuals in plain form, long lists elided), compute the next
  solution only on `;` (also `f`, `#N`, `a`, `w`, `p`, `h`, Enter), print
  errors as one line, return to `?-` on Ctrl-C, keep history in
  `~/.clausal_history`, and run `consult/1`, `[File]` and `halt/0,1`. Bare
  `clausal` used to open the Python/seam REPL, which is now `clausal
  --python`. A query may use `!`, `->` and `*->` against a `.pl` file or with
  `--prolog`; against a `.clausal` file or no file they are refused.
  `-g` answers now print `dif/2` and CLP(FD) constraints (domains and
  relations between variables) instead of `true.`. Pinned in `tests/test_toplevel.py` (a pseudo-terminal).

- **`sort/4`, `predsort/3`, `print/1`, `atom_string/2`, `term_to_atom/2`
  and `atom_to_term/3`** (2026-10-24), on `.pl` and `.clausal`; each
  raised `existence_error(procedure, PI)`. Scryer has none of them, so
  they are SWI-Prolog's, errors included (its manual, and its source where
  the manual is silent). `sort(Key, Order, List, Sorted)`: Key `0`, `N`, a
  dict key or a key path, Order `@<`, `@=<`, `@>`, `@>=` (or `<` ...),
  stable, the first of equal keys kept. `predsort/3` sorts as SWI's merge
  sort does, `=` dropping the right element; it tries every answer of the
  comparator instead of committing to the first (SWI commits in its merge
  step), so it stays cut-free; for a comparator with one answer per pair
  the two agree. `print/1` is `write_term(T, [portray(true),
  numbervars(true), quoted(true)])`, which with no portray hook is
  `writeq/1`. `atom_string/2` gives a string as the chars carrier, and
  with both arguments bound compares their texts. `term_to_atom/2` writes
  with `quoted(true)` or reads the text as one term (the native reader,
  the operators in force, the module's `double_quotes`, the end `.`
  optional); `atom_to_term/3` also gives the `Name = Var` bindings.
  `ignore/1` stays out: it is committed choice (ruling D13). Pinned by
  `tests/iso/test_common_extras_scryer.py`, whose rows that Scryer can
  compute through ISO builtins are checked against it.

- **clp(Q,R)'s `maximize/1`, `minimize/1`, `bb_inf/5`, `ordering/1` and
  `dump/3` are builtins** (2026-10-22), on both CLP(Q) solvers and every
  surface, so a program written for the SICStus 3.7.1 clp(Q,R) manual runs
  as written (todo/done/clpq-port-vs-sicstus-manual-23-gaps-2026-10-16.md items
  2, 3, 5, 6). `maximize(Z)` is `maximize(Z, _)`; `bb_inf(Is, Obj, Inf,
  Vertex, Eps)` unifies `Vertex` with the integral values of `Is` at the
  infimum (the default solver reads `Eps` and keeps its exact integrality
  test); `dump(Vars, NewVars, Cs)` gives the projection as terms over
  `NewVars`, fresh variables or the atoms given (`{A + B =< 10, A >= 4},
  dump([A, B], [a, b], Cs)` binds `Cs = [a>=4, a+b=<10]` on the port and
  `Cs = [a+b=<10, a>=4]` on the default solver, each in its projection's
  order and a bound the readable way round), and raised `type_error(callable,
  <function dump ...>)` before, the name resolving to a Python function;
  `ordering(Spec)` is honoured by the port's projection and accepted
  without effect by the default solver, which has no variable ordering.
  Pinned by `tests/test_clpq_prolog_surface_builtins.py` (both solvers)
  and the manual's own queries in
  `tests/clpq_port/test_manual_examples.py` (`test_maximize_1_as_documented`,
  `test_dump_3*`, `test_ordering`, `test_flugpl_bb_inf_5`, no longer
  xfail). See docs/clpq.md. Left out by operator ruling 2026-10-23: the
  manual's `call_residue/2` (SICStus 3's; `call_residue_vars/2` only if a
  residue collector is ever wanted), and keeping attributed-variable
  constraints through `assertz` (an asserted clause drops them, as in
  Scryer, for every solver); the `-g` residual printer keeps reading the
  goal's variable order as an `ordering/1` chain until itf3.pl's toplevel
  hook is ported
  (`todo/clpq-g-printer-should-project-through-itf3-project-attributes-2026-10-23.md`).

### Changed

- **Syntax errors: Scryer's formal term, a located context** (2026-10-24,
  operator ruling 2026-10-24: "follow Scryer, and be more useful than
  Scryer, with each in a different slot"). ISO 7.12.2 h leaves the
  argument of `syntax_error/1` implementation dependent, so for
  portability Clausal now gives Scryer's atom for the same input, on every
  surface the native ISO reader serves (loading a `.pl` or `.clausal`
  file, `term_to_atom/2`, `atom_to_term/3`, and `read_term/2,3` when it
  lands): `incomplete_reduction` for a grammar fault (a missing end token,
  unbalanced brackets, an operator priority clash, `f()`, `1e+9`, `0x`, a
  quote still open at the end of the text), `invalid_single_quoted_character`
  (a raw newline, control character or bad escape in a quoted atom),
  `missing_quote` (the same in a string), `unexpected_char` (a character
  that starts no token; a bad `0'` character), `back_quoted_string`,
  `infinite_float` (`1.0e400`, which used to read as `inf`; its
  `found/1` names the literal as written, and `atom_number('1.0e400', N)`
  now fails as it does on any non-number instead of giving `inf`),
  `cannot_parse_big_int` and `utf8_conversion_error` (an escape no
  character has). The context, which ISO leaves implementation defined,
  is `context(PI, Details)` with `Details` a list of `line(L)`,
  `column(C)` and, where the parser knows them, `expected(What)` and
  `found(Token)` -- richer than Scryer's `read_term/3:Line`; portable
  code matching `error(syntax_error(_), _)` is unaffected.
  `number_chars/2` and `number_codes/2` keep their Scryer atoms and get
  the same context (it was Scryer's own `number_chars/2` or
  `number_chars/2:0`); `term_to_atom/2`'s `end_of_string` and
  `end_of_clause_expected` are located the same way. A file that fails to
  load raises `clausal.import_hook.PrologSyntaxError`, a `SyntaxError`
  whose caret is on the fault (which may be lines below the item's first
  line) and whose `.term` is the ISO term; its message keeps the expected
  token and adds a hint where one is certain (`a float needs a fraction:
  write 1.0e+9`; `'G' is not a hexadecimal digit`; the quote's code is
  written with three quotes), and the `clausal` command prints the source
  line with a caret under the fault. Pinned row by row against Scryer in
  `tests/iso/test_syntax_error_terms_scryer.py` (96 malformed texts) and
  `tests/iso_l3/test_l3_syntax_error_messages.py`; the two digit-group
  rows Scryer refuses and the lexer accepts are recorded in
  `todo/done/reader-digit-group-trailing-underscore-2026-10-24.md`. Q3 of
  `docs/iso_questions_for_ulrich.md` asks whether a common vocabulary
  exists beyond Scryer's.

- **`X in Dom` with an unbound part anywhere in `Dom` raises
  `instantiation_error`** (2026-10-22). clpz's `in/2` and `ins/2` (the
  native front end's) raised, for `X in 1..(_-1)` and `X in foo\/_`,
  `domain_error(clpz_domain, ...)`, because the domain was walked before
  its groundness was checked. Scryer's `drep_to_domain/2` begins with
  `must_be(ground, Drep)`, so the error a program catches is now Scryer's.
  A ground non-domain (`1..foo`, `1..(3-1)`) is still
  `domain_error(clpz_domain, Dom)`. Pinned by the `in_unbound_bound` row of
  `tests/test_pl_translator_data_terms_followups.py`, run on both front
  ends.

### Fixed

- **findall/3, bagof/3, setof/3 and aggregate_all/3 copy a list built
  through its open tail with its elements' bindings** (2026-10-25; a
  regression after 1.1.0, never released).  `findall(L, (L = [a|T],
  kk(3, X), T = [c(X), d]), Ls)` answered `Ls = [[a,c(_),d]]` where 1.0.0,
  1.1.0 and Scryer answer `[[a,c(yes),d]]`, and a `setof/3` over two such
  answers collapsed them into one.  Closing a partial list
  (`SegList._walk_raw`, which the answer copy reaches through `__walk__`)
  took the list its hole was bound to without walking that list's
  elements, so the copy kept the live variable `X`, unbound again once
  findall backtracked.  Every element is walked again, whichever way it
  reached the list.  The iterative, cycle-aware `_deref_walk`
  (`clausal/logic/rational_walk.py`) now walks the elements of a partial
  list, and of the window a long list's rest is (a `SegListView`, the rest
  of 64 or more elements that `append/3` or a `[_|R]` head hands out),
  itself instead of through the recursive `__walk__`; and unification and
  `==/2` read a partial list's elements without walking them first.  So a
  cyclic or 100,000-deep element in a partial list or a long rest
  (`L = [Y|T], Y = f(Y), T = []`) is copied by findall/3 and copy_term/2,
  unifies and compares, instead of raising `resource_error(stack)`.
  Pinned by
  `tests/iso/test_findall_partial_list_scryer.py` (each row against Scryer)
  and `tests/test_findall_partial_list_snapshot.py` (`.pl` and `.clausal`,
  the C and the Python trampoline, the Python `solve` entry).

- **The C extensions build with MSVC again, so there is a Windows wheel**
  (2026-10-25).  Four per-thread counters (the attribute-hook dispatch
  depth, the garbage-collector flag, and two in the tabling key walker)
  were declared with C11's `_Thread_local`, which MSVC's C compiler rejects
  without `/std:c11` (error C2054), so `pip install` had no Windows wheel
  to fall back on and the release build failed.  They now use
  `CLAUSAL_THREAD_LOCAL` (`__declspec(thread)` under MSVC,
  `clausal/logic/variables/_ft_compat.h`); `tests/test_c_portability.py`
  refuses a bare `_Thread_local` in any C source.

- **A Ctrl-C or a signal handler's exception during a search reaches the
  caller; it is no longer lost, nor turned into a type error**
  (2026-10-25).  Once `clausal.aio` was imported (the library facades
  import it), a single SIGINT or SIGALRM was often dropped and the search
  ran on until memory ran out: `clausal.aio` kept a Python function in
  `gc.callbacks`, called at every collection, and a signal handler that ran
  inside it had its exception reported as "unraisable" and discarded
  (measured: 11 of 30 alarms lost under the C trampoline; the pure-Python
  one too).  The callback is now a C function (`gc_phase_note` in
  `clausal.logic.variables`), which runs no bytecode, so the handler runs
  in the search and its exception propagates.  Separately, `is/2` and the
  arithmetic comparisons turned ANY Python exception out of evaluation
  into `type_error(evaluable, F/N)`, so an alarm landing in the evaluator
  came back as `error(type_error(evaluable,(+)/2),(is)/2)` (5 of 30), and
  running out of memory did too; they now convert only evaluation's own
  failures (`TypeError`, `ValueError`, `AttributeError`,
  `ArithmeticError`), give `resource_error(memory)` for a `MemoryError`
  and `resource_error(stack)` for a `RecursionError` (ISO 7.12.2 h), and
  let anything else through unchanged.  CLP(Z)'s fold of a ground
  expression node had the same catch-all.  `catch/3` sees a `MemoryError`
  as `error(resource_error(memory), _)`, as a `RecursionError` is
  `resource_error(stack)`.  Pinned by
  `tests/test_async_exception_propagation.py` (Exception, BaseException and
  KeyboardInterrupt alarms under both trampolines, and after the facades
  test file).

- **A cyclic or deep term handed in from Python works, or raises the
  engine's ISO error; never a raw `RecursionError`** (2026-10-24, operator
  ruling 2026-10-24: a non-conformity is a bug).  With `X` bound by
  `cyc(X) :- X = f(X)`, `solve(("acyclic_term", X), m)` and `solve(("=", X,
  X), m)` raised `RecursionError` from the query compiler's variable
  collector, and `solve(("=", T, V), m)` with a 100k-nested ground `T` from
  its opaque-value walk, where the same goals inside a program answer.
  `_compile_as_query` now catches the walks' overflow and compiles the goal
  again with each compound argument lifted to a parameter bound before the
  search -- how a program's `call/1` passes it -- so they fail, succeed and
  succeed as in a program (the `try` costs the ordinary path nothing).  A
  goal that is itself cyclic (`G = (G, true)`) or too deep to compile raises
  `error(resource_error(stack), _)`, as `call(G)` does in a program.
  `to_python` and `term_key` raise `error(resource_error(finite_memory), _)`
  on a cycle (operator ruling 2026-10-24: the converters raise on a cycle,
  since a Python value and a sort key are finite; the error term is the one
  the engine raises where it knows it saw a cycle, ruling 2026-10-24,
  provisional) and
  `error(resource_error(stack), _)` on a term too deep to convert, as a
  `LogicException`; so does every `py.*` wrapper that converts its
  argument with `to_python` (`py.json`'s generator has its own converter and
  answers `type_error(json_term, ...)`).  The fallback lifts a cell, list,
  dict or set argument, but never one holding a `++` escape or an f-string,
  which the compiler must evaluate.  `acyclic_term/1` (and the cycle test
  behind the two errors) now follows a `DictTerm`'s values and a set's
  elements, so a cycle through one is a cycle.  The
  in-tree sort key (`_standard_order_key`) still raises `RecursionError`,
  which `compare/3` and `msort/2` catch to order cyclic terms pairwise.
  Pinned by `tests/test_python_entry_cyclic_deep.py`.
- **`repeat/0` exists** (2026-10-24, operator ruling 2026-10-24: an ISO
  non-conformity is a bug). ISO 8.15.3 lists it, and so did
  `clausal/tools/iso_builtins.py`, but calling it raised
  `existence_error(procedure, repeat/0)` on every surface. It now succeeds,
  and succeeds again on every backtrack, on `.pl`, `.clausal` and the seam.
  It is monotone (an endless disjunction of `true`), not committed choice.
  A retry resumes the same generator and binds nothing, so 200000 retries
  use no trail and no Python stack. `between(1, inf, X)` still raises
  `type_error(integer, inf)`: Scryer and Trealla take no `inf` bound
  (SWI-Prolog does), and the operator ruled to follow them. Rows checked
  against both in `tests/iso/test_repeat_between_bounds_scryer.py`.

- **`print/1` is refused under the sandbox, as every other writer is; `print/2`
  writes to a stream** (2026-10-24). `print/1` arrived without an entry in
  the sandbox's denied builtins, so a sandboxed program could write to
  stdout through it; it is now `permission_error(access, private_procedure,
  print/1)`. `print/1` writes to the current output (it wrote to Python's
  stdout directly, past `set_output/1`), and `print(Stream, Term)` is
  `writeq/2`'s twin. `read_term/2,3` raises the shared syntax-error term
  (Scryer's formal atom and the located context).

- **A `.pl` or `.clausal` file may not define an ISO built-in**
  (2026-10-24, operator ruling 2026-10-24; ISO 7.5.1). A clause for an ISO
  built-in predicate, such as `atom_length(_, 5).` or `once(G) :- call(G).`,
  loaded and replaced the builtin inside its module; only the control
  constructs were refused. The loader now refuses the whole file with
  `permission_error(modify, static_procedure, PI)` for a clause or
  grammar-rule head that names an ISO 13211-1 built-in (the control
  constructs and clause 8, with Cor.1-3: `clausal/tools/iso_builtins.py`),
  as Scryer's `load/1` does, on both `.pl` front ends and `.clausal`; also
  for a module-qualified head (`user:atom_length(_, 5).`) and for a fact a
  `term_expansion/4` rule hands back, which was installed.
  `:- dynamic(atom_length/2).` is refused the same way, on both front ends
  (under the translator it replaced the builtin). Scryer ignores that
  directive; SICStus and GNU Prolog document this permission error, and
  Trealla stops loading the file at it without a message. Library predicates (`append/3`,
  `length/2`, `between/3`, `forall/2`, `msort/2`, `numbervars/3` ...) are no
  ISO built-ins and stay definable, as in Scryer; the seam is unchanged.
  `assertz`/`retract` of a builtin already raised the error. Pinned by
  `tests/iso/test_builtin_redefinition_scryer.py`, each row under Clausal
  and Scryer.
- **`char_conversion/2` and `current_char_conversion/2` exist** (2026-10-24,
  operator ruling 2026-10-24; ISO 8.14.5–8.14.6). Calling either raised
  `existence_error(procedure, ...)`, and `:- char_conversion(a, b).` was an
  unknown directive. They now keep ISO's character conversion table,
  process-wide: `char_conversion(In, Out)` adds `In -> Out`, or removes
  `In` when the two are the same; `current_char_conversion/2` enumerates the
  pairs. Errors are ISO's: `instantiation_error`, and
  `representation_error(character)` for an argument that is not a one-char
  atom. No reader applies the table (there is no `read_term/2`, and a file is
  read before its directives run), so the `char_conversion` flag stays `off`
  and `on` is still `permission_error(modify, flag, char_conversion)`; with
  the flag off ISO reads text unconverted too. The sandbox refuses both the
  goal and the directive. Scryer has none of them. Pinned by
  `tests/iso/test_char_conversion_scryer.py`.

- **The `unknown` flag takes `fail` and `warning`** (2026-10-24, operator
  ruling 2026-10-24; ISO 7.11.2.4). It was always `error`, and setting
  another value raised `permission_error(modify, flag, unknown)`. Now
  `set_prolog_flag(unknown, fail)` makes a call to a procedure that does
  not exist fail, and `warning` writes
  `% Warning: predicate PI is undefined` to standard error (Scryer's line;
  Scryer writes it to standard output) and fails. `error` stays the
  default. The flag is process-wide, as ISO makes every flag global, and
  the sandbox refuses setting it. Every site that raised
  `existence_error(procedure, PI)` for a missing procedure asks the flag on
  its miss path only (a body call, `call/N` and the meta-calls, `phrase/2,3`,
  a call at another arity, `M:G` into a module that does not exist, a list
  or string called as a goal, which names `'.'/N`, and the Python
  `clausal.call(Name, ...)` API at an unknown name or arity), so a call that
  finds its procedure does not read it. The refusals of committed choice
  that report the same term (`*->`; in Clausal Prolog a cut in a
  meta-called goal) stay errors. Pinned by
  `tests/iso/test_unknown_flag_scryer.py` (24 rows under each value,
  Clausal and Scryer).
- **The `-g` answer printer brackets an operator value, as Scryer does**
  (2026-10-24, operator ruling 2026-10-24). `clausal FILE -g GOAL` wrote
  each binding at priority 1200, so `T = (a,b)` answered `T = a,b` (which
  reads back as `(T = a), b`) and `X = (:-)` answered `X = :-`. A binding
  is now written as writeq/1 writes the right operand of `=` (priority
  699): `T = (a,b)`, `X = (a:-b)`, `X = (a=b)`, `X = (\+a)`, and a bare
  operator atom bracketed, `X = (-)`, with the operators in force (a
  program's or the goal's `op/3`: `op(100,xfx,.), functor(3 .2,F,A)`
  answers `F = ('.'), A = 2`, Ulrich's #45). An answer that ends in a graphic
  character gets its full stop after a space (`X = $ .`), and a `-g` goal
  that ends in one (`-g 'X = $'`) is no longer glued to the end token it
  is read with. Pinned row by row against Scryer's toplevel in
  `tests/iso/test_answer_printer_brackets_scryer.py`.

- **ISO stream I/O and term reading (ISO 13211-1 §8.11–8.14.1) are
  builtins** (2026-10-24; operator ruling 2026-10-24: an ISO non-conformity
  is a bug). Every one of these raised `existence_error(procedure, PI)`
  before. Streams: `open/3,4` (modes `read`/`write`/`append`; options
  `type(text|binary)`, `alias(A)`, `eof_action(error|eof_code|reset)`,
  `reposition(Bool)`), `close/1,2` (`force(Bool)`), `current_input/1`,
  `current_output/1`, `set_input/1`, `set_output/1`, `flush_output/0,1`,
  `at_end_of_stream/0,1`, `set_stream_position/2`, `stream_property/2`
  (`file_name`, `mode`, `input`, `output`, `alias`, `position`,
  `end_of_stream(at|past|not)`, `eof_action`, `reposition`, `type`),
  `get_char/1,2`, `get_code/1,2`, `peek_char/1,2`, `peek_code/1,2`,
  `put_char/1,2`, `put_code/1,2`, `get_byte/1,2`, `peek_byte/1,2`,
  `put_byte/1,2`, `nl/1`, and the writers' stream forms `write/2`,
  `writeq/2`, `write_canonical/2`, `write_term/3` (plus the extras `tab/2`
  and `format/3`). Reading: `read/1,2` and `read_term/2,3` with
  `variables/1`, `variable_names/1` and `singletons/1`, through the native
  ISO reader, honouring the run-time operator table and the reading
  module's `double_quotes` flag; `end_of_file` at the end of the stream,
  `error(syntax_error(_), _)` for a term that does not read, resyncing on
  the end token. A stream term is the opaque `'$stream'(N)`; `user_input`,
  `user_output` and `user_error` are predefined and stand for the
  process's `sys.stdin`/`sys.stdout`/`sys.stderr` *at each use*, so the
  one-argument writers write to the current output, by default the
  process's stdout, exactly as before (`write/1` on a large term measured
  within noise of its old time). Error terms are ISO's, checked row by
  row against Scryer (`tests/iso/test_streams_scryer.py`,
  `tests/iso/test_read_term_scryer.py`); where the Scryer build departs
  from the standard's text the ISO answer is kept and pinned
  (`ISO_ROWS` there: `domain_error(stream_or_alias, f(x))` for a compound,
  `permission_error(input, stream, S)` naming the stream given,
  `user_output` has `mode(append)`, `set_output(user_output)` switches
  back, closing the current stream restores the standard one, and layout
  or comments before the end of the stream read as `end_of_file`). Unit
  tests: `tests/test_streams.py`, `tests/test_read_term.py`. A source/sink
  may also be a string or a char/code list (as Scryer); an OS failure after
  the open (a full disk on `flush_output`, a file closed underneath) is
  `error(system_error(io), PI)`; a standard stream is flushed after each
  write only on a terminal. In the
  sandbox every stream builtin is refused like the writers
  (`permission_error(access, private_procedure, PI)`). Not provided:
  `read_term`'s non-ISO `syntax_errors/1` option, `char_conversion/2`,
  `print/1,2`. See docs/builtins.md "I/O".
- **Negative zero is `0.0`, as Scryer has it** (2026-10-24, operator ruling
  2026-10-24 that negative zero normalises to `0.0` at read time and in every
  float result; Ulrich's syntax table #364). The engine kept IEEE 754's `-0.0`:
  `-0.0`, `- 0.0` and `'-' 0.0` read as `-0.0`, `X is 0.0 * -1`,
  `X is -(0.0)`, `X is -1.0e-300 * 1.0e-300` and `X is sin(-(0.0))` gave
  `-0.0`, `number_chars(X, ['-','0','.','0'])` and `atom_number('-0.0', X)`
  gave `-0.0`, a CLP(R) variable bound to a point (`X #= 0.0 * -1.0`) was
  `-0.0`, and `writeq/1` printed every one of them as `-0.0` -- so
  `Z is 0.0 * -1, X is atan2(Z, -1)` answered `-pi` where Scryer answers
  `pi`, though `-0.0 == 0.0` already held. Now the reader's negative numeric
  literal (`prolog_parser`), the seam's folded `-0.0` literal, the number
  parsers of `number_chars/2`, `number_codes/2` and `atom_number/2`, the value
  every evaluation hands to unify (`present_number`, which `is/2`, the seam's
  `==` and the CLP binders already share) and CLP(R)'s point bindings and
  `inf/2`/`sup/2` give `0.0`, on every surface. As in Scryer it is the RESULT
  that is normalised, not each step: `X is atan2(-(0.0), -1)` is still `-pi`
  in both, and `float_integer_part(-0.5)` keeps IEEE's `-0.0` inside an
  expression as Scryer's does. A `-0.0` made in Python and never evaluated
  is written as it is. Pinned by `tests/iso/test_negative_zero_scryer.py`
  (each row under Clausal and Scryer, on `.pl` and `.clausal`, and the
  seam).
- **Cyclic terms are rational trees: `=`/2, `==`/2, `compare/3`,
  `copy_term/2`, `ground/1`, `term_variables/2`, `findall/3` and the
  writers answer as Scryer does, and no raw Python `RecursionError` reaches
  a program** (2026-10-24, operator ruling 2026-10-24: a non-conformity is
  a bug, so this is a fix).  ISO 7.3.2 lets `=/2` build a cyclic term
  (`X = f(X)`: no occurs check).  Every walker in this engine was a
  recursive descent with a depth cap, so `X = f(X), Y = f(Y)` followed by
  `X = Y`, `same(X, Y)` (a clause head), `member(X, [Y])`, `X == Y`,
  `compare(O, X, Y)`, `copy_term(X, C)`, `ground(X)`, `term_variables(X,
  Vs)`, `findall(X, true, L)` or `writeq(X)` raised `RecursionError`, which
  `catch/3` saw as the Python term `'RecursionError'(Message)`, and so did
  an acyclic term nested past the cap (a 100k-nested `f(f(...))`, a
  5000-cell improper list).  Now:
    - The engine's C `unify` switches past a depth of 1000 to a walk that
      remembers the compound pairs it has started (`unify_rational` in
      `variables/_variables.c`): a pair met again is unified, the
      coinductive reading under which two rational trees unify when a
      bisimulation relates them, so `X = f(X), X = f(f(X))` and `X = f(X),
      Y = f(Y), X = Y` succeed and `X = f(X, a), Y = f(Y, b), X = Y` fails
      on the second argument.  Past the threshold the recursion unwinds to
      its root and the walk runs on the whole pair (deciding in place
      explored 2^1000 paths on a branching cycle such as `X = f(X, Y),
      Y = f(Y, X)`; a shared sub-term is met once).  Every unification site
      is covered -- clause heads, `member/2`, `==/2`'s trial unify (the dif
      extension's walk unwinds the same way), `unify_with_occurs_check/2`
      against an already-cyclic term -- and the Python `_cycle_unify`
      fallback that only `'='/2`, `'\='/2` and `is/2` had since 2026-10-15
      is retired (todo/done/l3-cyclic-unify-fix-covers-only-eq-neq-is-2026-10-15.md).
      Two partial lists built through their tails are rational trees too:
      `X = [1|X], Y = [1,1|Y], X = Y` succeeds (`SegList.__unify__` keeps
      the pair in progress).  A term of ordinary depth never pays: the fast
      path only changed its depth-check constant (A/B on the engine
      benchmarks, 5 interleaved rounds: nrev 1.004, unif 1.012, dcg 1.023,
      q 0.984, look 1.008, tak 0.979).
    - `compare/3`, the `@<` family, `sort/2` and `msort/2` decide a pair
      whose key cannot be built (cyclic, or too deep to key) by a pairwise,
      memoised walk of the same order (`_helpers.term_compare`):
      `compare(=, X, Y)` for `X = f(X), Y = f(f(Y))`, `<` for `X = f(X, a),
      Y = f(Y, b)`, `>` for `X = f(a, X), Y = f(a, b)`, as Scryer orders
      them.
    - `copy_term/2`, `ground/1`, `term_variables/2` and the walk behind an
      answer and a `findall/3` row fall back, from their C wrappers and
      their pure-Python twins alike, to iterative cycle-aware walkers
      (`clausal/logic/rational_walk.py`); a cycle is copied as a cycle,
      tied with a knot variable bound through a trail nobody keeps, so the
      copy outlives the goal that built the original.
    - `write/1`, `writeq/1`, `print/1`, `write_canonical/1` and the answer
      printer write a compound already being written as `...`, Scryer's
      form: `f(...)`, `[a|...]`, `f(...,_)`, `g(f(...),f(f(...)))`; a
      cyclic ball renders the same way when uncaught.
    - `call/1` lifts a cyclic data argument as a run-time parameter instead
      of recursing into it.
    - A deep ground argument of an asserted clause compiles as a constant
      (`compiler/deep_literals.py`: a ground sub-term nested past 200 levels
      becomes a leaf of the compile-time twin of the clause, referenced by
      name; the stored clause is as written, so `clause/2` reads it back),
      so `assertz(big(T))` with a 100k-nested `T` or a 5000-cell improper
      list, and the call that reads it back, work.
    - Whatever still overflows by DEPTH -- a 100k-nested asserted term that
      holds a variable (only a ground deep argument compiles as a constant),
      `write/1` of a 100k-nested term -- raises the ISO
      `error(resource_error(stack), _)` (7.12.2 h),
      the term the `.pl` if-then-else lowering already raised for a
      condition's overflow: `python_error_term` maps every `RecursionError`
      to it, with the walker's message as the prose.  Where the engine KNOWS
      it saw a cycle and the operation is undefined -- `assertz` of a cyclic
      term, where Scryer panics -- it raises `resource_error(finite_memory)`,
      Scryer's idiom (ruling 2026-10-24, provisional, by the follow-Scryer
      principle).  A `catch(G, error(E, _), R)` sees either; the
      transliterated `'RecursionError'(Message)` is gone
      (`tests/iso_l3/test_l3_ite.py` pins the new term for once/1 and a
      cutting recovery too).
  Pinned, each row under Clausal and Scryer, in
  `tests/iso/test_cyclic_terms_scryer.py`; the engine's unify in
  `tests/iso/test_rational_tree_unify.py` (replacing the fallback's own test
  file), the compile-time twin in `tests/test_deep_literals.py`, the one
  order of the two compare paths in `tests/test_term_compare_order.py`.
  Closes todo/done/deep-and-cyclic-terms-overflow-the-recursive-walkers-2026-10-22.md.

- **`1 = 1.0` fails: a number unifies only with a number of its own kind**
  (2026-10-23, operator ruling 2026-10-23; ISO 7.3). Unification of two
  ground non-container terms fell back to Python `==`, so an integer and a
  float of equal value were one term to `=`/2 and to every site that
  unifies: `1 = 1.0`, `f(1) = f(1.0)`, `X = 1, X = 1.0` and `[1] = [1.0]`
  succeeded, a fact `p(1)` answered `p(1.0)`, `retract(q(1.0))` removed
  `q(1)`, `X #= 1, X = 1.0` succeeded, `dif(X, 1.0), X = 1` failed, the
  seam's `1 in [1.0]` succeeded (and `1 in [1.0, 1]` twice), and setof/3
  merged `1` with `1.0` — where `1 == 1.0` already failed and Scryer
  answers `no` to each. The unifier (`variables/_variables.c`) now refuses a
  number against a number of another kind, on every surface and for every
  caller; the kinds are the ones `'=='`/2 and `compare/3` already kept
  apart — `int`, `float`, `complex`, `Decimal`, `Fraction` — spelled once in
  `clausal/logic/number_kinds.py`, with two Decimals one term only at one
  scale (`Decimal('1.0') = Decimal('1.00')` fails, as `==` already had it;
  ruling 2026-09-17 Q2). The same rule now reaches `structural_eq`'s atomic
  fast path, the constant-list membership set (`X in [1.0, 2.0]` keys by
  kind), setof/3's dedup (`setof(X, member(X, [1, 1.0, 2]), L)` gives
  `[1.0, 1, 2]`), a Decimal head literal (no scale-blind `==` short-circuit),
  and the tabling variant keys, where `Decimal` and `Fraction` were still
  raw (`todo/done/a01-d001-tabling-half-2026-09-09.md`): a tabled predicate
  answering `1` and `Decimal('1')` keeps both. `is`/2 was already
  type-sensitive (2026-10-15); its guard stays as an early answer. A truth
  value is unchanged: an atom, never a number (D35/D47). The `unify_census`
  helpers keep counting the population this changed — cross-kind pairs of
  equal value, now refusals — so a program can measure how often it leaned
  on the old conflation (`unify_census_start()`, run, `unify_census()`).
  This supersedes the A01-D001 (c) split of 2026-07-07 ("keep `1 == 1.0`").
  Idioms this changes, each as Scryer answers: `X is 2 ** 2, X = 4` and
  `X is 2 / 2, X = 1` fail (`**` and `/` evaluate to the floats `4.0` and
  `1.0`, which are not the integers; `X =:= 4` still holds);
  `in_real(X), X #= 1, X = 1` fails (a real variable's value is the float
  `1.0`); `{X = 1/2}, X = 0.5` fails (a rational is not a float; `{X = 1},
  X = 1` holds, the solution being the integer); and a currency division's
  result no longer unifies with a
  declared scaled literal (`constant(ten) / 2 * 2` is `Decimal('10')`,
  which is not the two-place `10.00`: compare it with `=:=`, or read it
  with `quantity_number/2`, below). An int SUBCLASS (`IntEnum`,
  `np.int64`) is untagged on both sides and still unifies with an equal
  float or Decimal by `==`, in either order; a float/Decimal/Fraction
  subclass (`np.float64`) has its base's kind. The standard order keys a
  `Quantity` by its magnitude's kind and Decimal scale too, so `100 m` and
  `100.0 m` (and `10.00` and `10.0` euro) are two terms to `compare/3`,
  `sort/2` and `setof/3` as they are to `=` and `==`. `quantity_number/2`
  with both arguments bound compares BY VALUE (same dimensions, numerically
  equal magnitudes; ruling 2026-10-23): `eval_(300(basis_point), Q),
  quantity_number(quantity(3, unit(decimal(1, 2), dimensionless)), Q)`
  holds although `Q` carries `Decimal('0.0300')` and the term reads as
  `Decimal('0.03')` -- it is a units-arithmetic builtin, not term identity.
  Pinned on all three surfaces by `tests/test_iso_int_float_unify.py`, and
  against the Scryer oracle by `tests/iso/test_int_float_unify_scryer.py`
  (`tests/iso/test_iso_compare_scryer.py::test_iso_unify_int_float_distinct_CLOSED_2026_10_23`
  is the former OPEN pin).

- **A cut bound to a variable before a meta-call converts its goal is
  refused in a `.clausal` file** (2026-10-23). A meta-argument goal is
  converted to a body when the meta-call calls it (ISO 8.10.1, 8.15.2,
  7.8.9), so in `G = !, findall(X, (p(X), G), L)` the body is `(p(X), !)`,
  a cut inside a meta-called body, which Clausal refuses with
  `existence_error(procedure, !/0)`. The Clausal Prolog front end compiled
  the goal as written, with `G` as `call(G)`, so the cut ran as `true` and
  `L = [1, 2]` (Scryer: `[1]`). The same held for `findall/4`, `bagof/3`,
  `setof/3`, `once/1`, `forall/2`, `\+`, `catch/3`, `setup_call_cleanup/3`,
  `call_cleanup/2` and an `if_/3` branch, with the variable under `,` or
  `;`. Such a goal still compiles in place, behind a check run when the
  meta-call starts that raises what ISO's conversion would, so the bound
  cut is refused (a `.pl` file lowers it as `call(Term)`, and there the
  cut still runs, local to the meta-call; a cut bound into a `.pl`
  `if_/3` branch still runs as `true`, a known gap:
  todo/pl-if-branch-bound-cut-runs-as-true-2026-10-23.md). The check
  costs about 3-4 us per meta-call of that shape; other goals are
  unchanged. For the same reason a non-callable bound there is
  `type_error(callable, Whole)` in a `.clausal` file, naming the whole
  goal as ISO does (`G = 1, once((X = 8 ; G))` named `1`). Unchanged: a
  cut that is the whole goal of a call succeeds (`call(!)`,
  `G = !, call(G)`, a clause-body variable goal bound to `!`, ISO 7.8.3),
  and a goal with no variable in those positions compiles as before.
  Pinned in `tests/test_meta_call_cut_refused.py`
  (`test_a_cut_bound_before_the_meta_call_is_refused`, with `.pl` controls
  holding Scryer's answers).
- **An exported constant declaration carries the pair as written**
  (2026-10-23, operator ruling 2026-10-23). The `.pl` exporter scaled a
  declared constant's number to the base unit but kept the declared unit,
  so `-constant_number_currency(cap, 155000, usd_cent)` exported as
  `constant_number_currency(cap, 1550.00, usd_cent)` and the exported
  program's `constant_number_units(cap, N, U)` answered `1550.0, usd_cent`,
  100x too small. The declaration now crosses as `155000, usd_cent`, the
  pair the engine's `constant_number_units/3` reports (the 2026-09-11
  ruling), in every dialect (iso, swi, scryer, trealla) and for
  `-constant_number_units` and `-constant_number_currency` alike; use
  sites still fold to the base value themselves (`constant(cap)` is
  `1550`, `constant(cap) / usd_cent` is `155000`). The ISO dialect, which
  writes the declaration as facts, wrote one 4-ary fact
  (`constant_number_units(m, cap, N, U)`, or `constant_number_currency/4`
  for currency) that no accessor read, so a call to
  `constant_number_units/3` raised `existence_error`; it now writes the
  two facts the Scryer/Trealla preludes expand the directive into,
  `constant_number_units(cap, N, U)` and `module_constant_units(m, cap,
  N, U)`, so `constant_number_units/3` answers there too, and a currency
  declaration is recorded under `constant_number_units` as the engine
  records it. The table forms (`-constants_number_*`) are unchanged: they
  expand to ordinary facts and declare no constant. Pinned by
  `tests/test_prolog_constants_prelude.py::test_the_exported_program_answers_what_the_engine_answers`
  (engine vs the exported program under Scryer and Trealla, for the ISO
  and expansion forms: `constant_number_units/3` answers and arithmetic
  over a `usd_cent`, a `kilometre` and a `metre` constant),
  `::test_every_dialect_declares_the_pair_as_written` and
  `::test_the_exporters_own_output_runs_unmodified`.
- **The `.pl` exporter resolves a unit imported under an alias**
  (2026-10-22). `-import_from(united_states, [alias(usd, us_dollar)])`
  binds `us_dollar` to the currency `usd`, but the exporter resolves
  units by name and `us_dollar` named nothing it knew: a module importing
  a currency unit under an alias was refused at its first
  `-constant_number_currency(..., us_dollar)` (or table form) with "a
  unit the exporter cannot resolve", and an inline `5(us_dollar_cent)`
  slipped past the scaled-unit refusal and exported as `5`. The alias now
  resolves to its source unit in UNIT positions only -- a declaration's
  unit, a quantity literal, a unit divisor -- and only for an import from
  a unit vocabulary module (`units`, `py.units`, a jurisdiction module):
  the exported unit positions are the plain twin's (`[usd]`, bare `usd`),
  every other occurrence of the local name is emitted as written (so a
  module's own `usd` atom stays distinct from the aliased unit, as in the
  engine), and a predicate alias -- even one whose name is a unit word
  such as `day` -- is still refused (no import renaming, ruling
  2026-09-29). One local name bound to two units (or a unit and another
  import) is refused: the engine refuses it within one directive and
  keeps the later binding across two. A qualified unit in a constant
  declaration (`united_states.usd`) now exports as `usd`, where it was
  the quoted atom `'united_states:usd'`, as every other unit position
  already read it. One difference remains, by design of the export: for a
  constant declared in an aliased unit, the engine's
  `constant_number_units/3` reports the unit as written (`us_dollar`),
  the export's reports the source unit (`usd`).
  `tests/test_exporter_unit_import_alias.py`.
- **An exported currency constant loads in Scryer and Trealla, and the
  constants accessors answer from inside the declaring module**
  (2026-10-22). The `expansion` dialects' constants preludes expanded
  `constant_number_units/3` and `constant_value/2` but not
  `constant_number_currency/3`, so Scryer refused the exported directive
  (`domain_error(directive, constant_number_currency/3)`) and the rest of
  the module did not load; Trealla ran it as an unknown directive. The
  engine records a `-constant_number_currency` declaration for
  `constant_number_units/3` (it has no currency accessor), so both
  preludes now expand it exactly as a units declaration, and
  `constant_number_units/3` answers it as the engine does. Separately,
  Scryer's prelude defined `constant_number_units/3` and
  `constant_value/2` as rules in its own module, reading its own empty
  tables, so from inside a named module -- the normal use -- every
  accessor answered false; the expansion now writes the accessor fact in
  the declaring module, as the Trealla prelude already did.
  `tests/test_prolog_constants_prelude.py`. The exported declaration's
  pairing of the base magnitude with the declared unit is fixed (see
  "An exported constant declaration carries the pair as written")
  (`todo/done/exported-constant-declaration-carries-the-base-magnitude-with-the-declared-unit-2026-10-22.md`).

- **The `.pl` translator runs `member/2` in a meta-call and as data,
  phrase/2,3 of a control construct, and variable goals** (2026-10-22;
  `CLAUSAL_PL_FRONTEND=translator`). `member/2` was renamed to the seam's
  `in_`, also the class of its `in` operator node, so a `member(X, L)`
  built as a term (data, as in `t(l13, X, member(X, L))`, or
  aggregate_all/3's goal) did not load ("functor in_/3 was constructed
  with 2 positional argument(s)"); it keeps its ISO name now (`lists:member`
  is `lists.member`). As DATA no term takes a builtin rename any more:
  `memberchk(a, L)` printed `in_check(a, L)`, `time(foo)` `time_goal(foo)`,
  and `zip(a, b)` raised existence_error(procedure, zip_/2). phrase/2,3's
  grammar body is the ISO body term the runtime phrase translates, as on
  the native front end: `phrase((g, [c]), L)` raised
  existence_error(procedure, g/3), `phrase(([x] ; [y], []), L)`
  type_error(callable, ...), and `|` did not translate. A variable called
  as a goal (`G = p(X), findall(X, G, L)`, `\+ G`, a body goal `G`) is
  `call(G)`; bare, the seam refused it at load (keyed on the program's own
  signatures: its `forall/1` leaves `forall/2` a meta-call). An atom
  written as the module of an `M:G` anywhere in the file is no `-private`
  data atom: it shadowed the module, so `X = lists` beside
  `lists:member(...)`, or `phrase(m:g, L)` beside `r --> m:g`, did not
  load. In a grammar rule an atom
  nonterminal (`r --> g`) read as the terminals of its characters
  (`phrase(r, L)` gave `L = [g]`), a `;` branch's `[]` was the goal `[]/2`,
  and a pushback rule with an atom head (`pb, [p] --> [q]`) did not load.
  library(clpz)'s `in/2` with a domain that does not fold to in_domain/3
  (`X in 1..2 \/ 5`) went through the keyword rename to `in_` as well: as
  a goal it was LIST membership (`findall(X, (X in 1..2 \/ 5, label([X])),
  L)` gave `[]`), and as a term it did not load; it is the builtin
  `'in'/2` now, and `G = (X in 1..2)` stays that term. A qualified `m:g`
  as DATA is the cell `m:g` (it was the call `m.g()`, which did not load
  inside a fact). With these, `tests/iso_diff/{allsol,except,lists}.pl`,
  `tests/iso_l3/rulebase_s1.pl` and `tests/iso_l3/s5/s5_clpz_exit.pl` load
  on the translator (pl_parity re-pinned: 5 load rows gone, 5 answer rows
  classed). In the seam, a quoted `'{}'(T)` in term position builds the ISO curly
  cell `{T}` (it was existence_error(procedure, {}/1)). Pinned against
  Scryer on both front ends by
  `tests/test_pl_translator_data_terms_followups.py::test_member_and_phrase_bodies_in_meta_and_data_positions`
  and `::test_module_qualifiers_and_own_meta_signatures`.

- **`catch(fail, C, R)` loads** (2026-10-22, both `.pl` front ends and the
  seam). The goal `fail` lowers to no statements and the inline catch put
  that empty list into a Python `try` body: "ValueError: empty body on
  Try" at load. The try body is `pass` now; the catch fails, as in Scryer.
  Pinned by the same test's `c01`-`c03` rows.

- **The Python-bridge audit of a module importing through listless
  packages finishes** (2026-10-22). A listless package `__init__.seam`
  exports what it re-imports (rulings E1/M3), read from its sources;
  the compiler record names a source once per NAME taken from it, and
  each such reference read the source again -- for a listless source a
  seam compile of it and, in turn, a read of each of ITS sources per
  name -- a product over a chain of listless packages. A test module
  over two such packages (136 names re-exported through 136) did not
  finish in 600 s under `CLAUSAL_SANDBOX=1` (the bridge gate walks
  dependencies there) and `python_bridges.file_python_routes` alone did
  not finish in 240 s; the same on the pre-memo engine, so round 5's
  memo was not the cause. One answer now reads each file once
  (`python_bridges.listless_exports`: the sources of one package are
  read once per answer, and a package already answered in this walk is
  not computed again -- a thread-local memo that lives only while the
  outermost call runs, so no answer outlives the files it was read
  from, and a package a re-import cycle came back through, whose answer
  depends on the path it was reached by, is never memoised: the cycle's
  names stay no export). For the same reason the process-wide export
  cache (`python_bridges._EXPORTS`) no longer keeps an answer taken
  inside a re-import cycle: asking package `a` computed its partner `b`
  with `a` in progress and cached that path's answer, so `b` kept
  answering without the names it re-imports from `a` until the cache was
  cleared -- a false refusal of every importer of those names; such an
  answer is used by the ask that needed it and never stored. The test
  module audits in under 3 s; no verdict of a module without a listless
  re-import cycle changes. Pinned by
  `tests/test_python_bridges.py::test_a_listless_package_chain_is_read_once_per_file_not_once_per_name`,
  `::test_a_diamond_of_listless_packages_is_read_once_per_answer`,
  `::test_a_listless_answer_outlives_no_call` and
  `::test_a_listless_re_import_cycle_still_answers_the_cycles_names_as_none`.
- **A `-constants_number_currency(...)` table no longer makes its module a
  Python bridge** (2026-10-22). The table expansion places ONE unit gate,
  `$check_currency_unit('p/N', unit, '-constants_number_currency')`, at
  module level before the ordinary visit, and that visit read the
  engine's own statement as an undeclared bare call of the author's: it
  wrapped it in the missing-comma guard (`try: $check_currency_unit
  except $NameError: ... else: <the gate>`) and recorded the line as
  hosted Python, so the audit refused every such module as a
  `python_statement` at the directive's line, in and out of the sandbox.
  A `$` name cannot be written in source, so a `$`-spelled statement is
  never an undeclared functor: it is now emitted plain, unrecorded, its
  arguments visited as any call's, and the audit reads it as the helper
  call it is -- the unit must be a name the module binds, as before.
  Single-value `-constant_number_currency` was never affected (its gate
  is an expression, not a statement). Record parity holds: the plain
  gate's arguments are visited as any call's, so the table form leaves
  its unit's qualified chain in the compiler record (`united_states.usd`
  -> an `attr` reference) as the single-value form does, and the two
  forms of one unit answer alike to the bridge gate; a `module.export`
  unit is a `non_export` route in either form, and stays one: operator
  ruling 2026-10-23 keeps a raw `module.export` currency unit under
  `-import_module` (`united_states.usd`) refused, `-import_from` with a
  bare or aliased name being the supported spelling
  (`::test_a_module_qualified_currency_unit_stays_a_route`). Pinned by
  `tests/test_python_bridges.py::test_a_currency_table_directive_is_the_engines_own_statement`,
  `::test_a_currency_table_unit_is_audited_like_any_helper_argument` and
  `::test_a_currency_table_records_its_unit_as_the_single_value_form_does`.
- **A seam variable named `REMOVED` no longer makes its module a Python
  bridge** (2026-10-22). The node transform's sentinel
  `pythonic_ast.nodes.REMOVED` was injected into every module namespace
  with the node classes (`nodes.__all__` lists it), so it was a loader
  "runtime name" -- the one spelled ALL_CAPS -- and the Python-bridge
  audit, which refuses a walrus that rebinds a runtime name, refused the
  lowering `REMOVED := $Var()` of a program's variable `REMOVED` as a
  `python_statement`. The sentinel is read by the transform from its own
  module, never from a module namespace, so it is no runtime name: the
  injected node names are now `generated_names.NODE_RUNTIME_NAMES` (every
  callable `nodes.__all__` names -- the classes and helpers -- and no
  sentinel), used by the loader's `runtime_builtins` and the `$`-twin
  tables alike; `$REMOVED` is gone with it. No bare runtime name is an
  ALL_CAPS or `_x` spelling now (a seam variable can never clash with
  one), and rebinding a TitleCase runtime class (`Var := $Var()`, bound
  beside its twin for the deprecation window) stays a route. Pinned by
  `tests/test_python_bridges.py::test_a_logic_variable_spelled_like_the_transform_sentinel_is_no_route`,
  `::test_no_injected_runtime_name_is_a_seam_variable_spelling`,
  `::test_a_walrus_that_rebinds_a_runtime_name_stays_refused` and
  `tests/test_dollar_runtime_names.py::TestDollarTwinsAreBound::test_node_class_twins_are_the_simple_ast_classes`.

- **An FD bound shared with a CLP(R) interval is rounded outward, and a
  real bound past int64 narrows the FD domain exactly** (2026-10-22).
  Two gaps at the CLP(Z)<->CLP(R) seam. An integer a double cannot hold
  (`X in 0..2^60+1` on a variable with a real interval; also when CLP(R)
  reads an FD domain for its own interval, which besides raised
  `OverflowError` on a bound past the float range) was converted with
  `float()`, which rounds to nearest -- for an upper bound that is
  inward, so the interval excluded the bound itself by one ULP. The
  conversion now rounds outward with clpr's `_dn`/`_up` (only when
  inexact; an exact bound is unchanged) and saturates past the float
  range. In the other direction the C `fd_hook` cast a real bound with
  `(int64_t)ceil(x)` guarding only +/-inf, so a FINITE bound beyond int64
  (`[1e300, inf]`, `sys.float_info.max`) was undefined behaviour -- on
  x86-64 it read as "unbounded" (an admitted 5 where only values at or
  above 1e300 are) or as an empty domain; a bignum FD bound in the same
  hook raised `OverflowError`. The C hook now casts only a bound strictly
  inside (-2^63, 2^63) and otherwise takes the Python twin's exact
  `math.ceil`/`math.floor` path (`clpfd._narrow_by_real`), which both
  Python sites share, so the twins agree and no feasible integer is cut.
  An interval that admits nothing (a lower bound of `+inf`, an upper
  bound of `-inf`, a NaN bound) is the empty FD domain in both twins, so
  the hook fails where the C hook used to cast `ceil(+inf)` (undefined
  behaviour; it answered `[1, 5]` for `[inf, 5.0]`) and the Python hook
  raised `OverflowError`/`ValueError`. `in_real(X, Lo, Hi)` on a fresh
  variable now fails for `Lo > Hi` or a NaN bound, as narrowing an
  existing interval to one already did, instead of storing the empty
  interval. Pinned by `tests/test_clpfd_clpr_float_boundary.py` (closes
  `todo/done/clpfd-clpr-float-boundary-soundness-2026-09-03.md`).

- **Legacy CLP(Q): `entailed/1` reads strict relations and
  disequalities** (2026-10-22). The default solver keeps `X < c` as
  `X =< c` plus a disequality and its `entailed/1` read only the closed
  bounds, so `{X < 5}, entailed(X < 5)`, `{X > 2}, entailed(X > 2)`,
  `{X =\= 5}, entailed(X =\= 5)`, `{X < Y, Y =< Z}, entailed(X < Z)` and
  `{X < 5, Y = X + 1}, entailed(Y < 6)` answered `false`. SICStus, clp(q,r)
  1.3.3 (`CLAUSAL_CLPQ=holzbaur`) and Scryer's clpq answer `true`, and now
  so does legacy: a strict relation or `=\=` whose bound the store reaches
  only where a disequality excludes it is entailed. That case costs up to
  two more LPs per stored disequality not screened out by a sample point:
  on a store with many rows and disequalities such an `entailed/1` call
  takes two to three and a half times as long (a 100-variable chain with
  100 disequalities: 532 ms against 265 ms); a store of bounds alone stays
  cheap. A fuzz of legacy against
  the port over random small systems found no other `entailed/1`
  disagreement. Pinned in `tests/test_clpq_entailed_strict.py` on both
  solvers; the strict xfail in `tests/test_clpq_entailed_relation_cells.py`
  and two audit xfails now pass.
- **Legacy CLP(Q): `in_q/3` on a variable an equality eliminated**
  (2026-10-22). The bound was stored but the simplex never read it:
  `{X + Y/2 = -4}, in_q(Y, 1, 2)` left `sup(X, S)` failing as unbounded and
  `entailed(X =\= 0)` false, and `in_q/3` could not fail on such a
  variable. The bound is now posted on the expression that replaced the
  variable, as an equality already does for a bound it eliminates.
- **Legacy CLP(Q): `in_q/3` closing a strict bound** (2026-10-22).
  `{X > 0}, in_q(X, -1, 0)` succeeded; `in_q/3` now binds a variable its
  bounds close to a point, as `{X =< 0}` does, so the strict bound fails it.
- **Legacy CLP(Q): a NaN or infinite float or decimal raises an ISO error**
  (2026-10-22). `entailed/1`, the constraint posts, `in_q/3` (bound or
  target), binding a constrained variable to a decimal, `sup/2`, `inf/2`,
  `maximize/2`, `minimize/2` and `bb_inf/3` (objective or integer list)
  raised a bare Python `ValueError` (NaN) or `OverflowError` (an
  infinity), or for some a `TypeError`, or succeeded (`bb_inf([nan], X,
  I)`) or failed (`in_q(nan, 0, 1)`); they now raise
  `evaluation_error(undefined)` and `evaluation_error(float_overflow)`, as
  the port does (ruling R19 for a decimal, whose exponent past 100,000 is
  now also `representation_error(max_integer)` as in the port). A finite
  float is still read exactly.
- **Legacy CLP(Q): a number where `in_q/3` or `bb_inf/3` takes a variable
  is checked** (2026-10-22). `in_q(0.5, 0, 1)` failed (a float target was
  never compared; the port succeeds), and `bb_inf([0.5], X, I)` ignored
  the number and succeeded (the port fails: it is no integer).

- **A non-linear function inside `{}` in a `.pl` file loads** (2026-10-22).
  The native front end lowered only `+ - * /` inside clpq's braces and
  refused `{sin(X) = cos(X)}` or `{12 = pow(2, X)}` at load, though the
  port delays non-linear constraints as SICStus does (item 4 of the todo
  above). nf.pl's functions `abs/1`, `sin/1`, `cos/1`, `tan/1`, `min/2`,
  `max/2`, `exp/2`, `pow/2` and `^/2` now pass through as the cells they
  are, `pow/2` and `exp/2` spelt `^` (one power to nf.pl; the evaluable
  the post boundary of ruling R9 A1 admits). The default solver still
  refuses the post with its `TypeError`, at run time now. Pinned by
  `tests/clpq_port/test_manual_examples.py::test_nonlinear` (the chapter's
  ten queries, no longer xfail) and
  `tests/iso_l3/test_l3_s5_clp.py::test_a_nonlinear_function_in_braces_lowers_to_its_cell`.
- **A non-ground evaluable with no operator node nested in another
  (`sin(cos(X))`) reaches the CLP(Q) post** (2026-10-22). The strict
  post-boundary rewrite (ruling R9 A1) kept such a cell at the top level
  but refused it one level down as `type_error(evaluable, cos/1)`; it now
  stays the cell for the solver to read, so `{sin(cos(X)) = 1/2}` answers
  under the port. Pinned by
  `tests/test_clpq_prolog_surface_builtins.py::test_a_nested_nonlinear_function_reaches_the_port`.

- **A seam star bound to a non-list reads one way, whenever it was bound**
  (2026-10-22). Ruling 2026-10-14: a hole bound to a non-list is the
  IMPROPER TAIL, never spliced as characters, and a star element must be a
  list. `[*A, x]` with `A = foo` used to read three ways -- `[foo, x]`
  when `A` was bound before the list was built, the chars `"foox"` when
  bound after it, `type_error(list, foo)` from a SegList -- and `[*A, *B]`
  with `A = [b|foo]` spliced `foo`'s characters even when `B = []`
  (`"bfoo"`), while a number or cons tail there raised a raw
  PartialTermError. Now, in the walk and in every builder (Python and C
  twins alike): a non-list star is the tail when only emptiness follows it
  (`[*A, *B]` with `B = []` is `[b|foo]`, `[*A]` is `foo`, `[x, *A]` is
  `[x|foo]`), and `type_error(list, S)` when anything follows it -- an
  element, a non-empty or unbound star, a second non-list -- the culprit
  being the star's value (`foo`, `[b|foo]`). A star bound to nil in any
  spelling (`()`, the atom `'[]'`) is nothing, where `()` used to leave a
  hole bound to it and `'[]'` spliced as two characters. An unbound star
  before the tail (`[*A, x|foo]`, `Q = [*A, x, *T], T = foo`) has no
  spelling yet and raises `instantiation_error` (operator ruling
  2026-10-23, final; provisional since 2026-10-22): the term exists once
  the hole is bound, so this is instantiation rather than type semantics;
  it used to raise a raw
  PartialTermError that `catch/3` saw as a Python object. A cyclic star
  before an element (`[*X, x]`, `X = [a|X]`) raises the same catchable type
  error instead of RecursionError while formatting its message (a cyclic
  SegList's `repr` now terminates). Pinned in
  `tests/test_star_splice_readings.py`.

- **The seam `==` answers for two identical cyclic lists** (2026-10-22).
  `X = [a|X], Y = [a|Y], X == Y` answered FALSE (a regression of 018c18c8:
  `SegList.__eq__` compared the walked cons cells by Python equality, whose
  cyclic tails are two distinct variables); Scryer says yes, and
  `X = [a|X], Y = [a,a|Y]` are one rational tree too. `SegList.__eq__` on
  an improper or cyclic walk now decides a bisimulation
  (`terms._rational_eq`), with the Python leaf equality the seam `==`
  always had (`[1] == [1.0]` stays true, unlike ISO `==/2`): pairs keyed
  by the dereferenced objects of the terms themselves and kept alive
  while keyed, each SegList walked once per comparison so cycles reached
  out of phase (`T = [a,b|T], X = [b|T]` against `Y = [b,a|Y]`) meet the
  same cells again -- the requirements the 2026-10-13 ruling set when it
  removed an earlier, unsound coinductive fallback -- so `X = [a|X],
  Y = [b|Y]` and `f(X, [1,2,3])` against `f(Y, [1,2,4])` stay unequal.
  Checked against Scryer's `==/2` on random prefixed cycles
  (`test_rational_eq_agrees_with_scryer_on_random_cycles`). The ISO `==/2`
  path is untouched and still
  raises on two distinct cyclic terms (see
  `todo/done/deep-and-cyclic-terms-overflow-the-recursive-walkers-2026-10-22.md`).
  Pinned in `tests/test_star_splice_readings.py::test_seam_eq_on_cyclic_lists`
  and the `_rational_eq` fuzz there.

- **`compare/3`, `sort/2`, `msort/2` and `@</2` on an improper list of
  500 cells or more** (2026-10-22). The standard-order key recursed once per
  cons cell and raised RecursionError at about 500 cells of a hole-built
  `[1, 2, ...|foo]`; it now builds the same key along the tail spine by a
  loop. On a cyclic list -- through a hole or through a cell bound to
  itself -- it raises a clean RecursionError, as before, rather than
  looping. Pinned in
  `tests/test_star_splice_readings.py::test_compare_and_sort_on_a_500_cell_improper_list`.

- **The `.pl` translator builds a comparison, a clpz relation, a clause and
  a control construct in data position as the ISO cell** (2026-10-22).
  Under `CLAUSAL_PL_FRONTEND=translator`, `G = (1+1 < 3), call(G)` became
  the seam's chained comparison `G is 1 + 1 < 3` and raised
  `type_error(callable, 1+1)`; `G = (X #= 1+1)` raised
  `type_error(callable, 2)`; `X = (a :- b, c)` raised
  `domain_error(clpz_expression, b(c))`; `X = (a ; b)` read as
  `(X is a) or b` and `X = (\+ a)` as `X is not a`; a parenthesised
  conjunction argument `f((b, c))` was `f(b(c))`; `X = (A = b)` read as
  the chained comparison `X is A is b`; a stored univ `A =.. L` was the
  term `unpack(A, L)`; and `assertz((H :- Y = X+1))` did not load ("clause
  body must be parenthesized"). In data position (not a goal, not a
  meta-call's goal argument) these are now the cells `'<'('+'(1, 1), 3)`, `'#='(X, '+'(1, 1))`, `':-'(a, ','(b, c))`,
  `';'(a, b)`, `'\\+'(a)`, `'='(A, b)`, `'=..'(A, L)`, `'-->'(a, b)`, as
  on the native front end and in Scryer. `assertz((H :- B))` now raises
  the runtime rule refusal `permission_error(assert, rule, H)` that the native front end raises
  (`H :- true` asserts the fact). clpz's `#\=`, `#<`, `#>`, `#=<`, `#>=`,
  the reification connectives and `..`, which the translator refused as
  "not a valid Python identifier", are the cells in every position (as a
  goal, the call of the quoted builtin `'#<'/2`). Goals and meta-call goal
  arguments keep the seam's spelling (`X == 1 + 1`, `X > 1 + 1`,
  `a or b`), as do `{...}` constraint sets. Pinned by
  `tests/test_pl_translator_data_terms_followups.py`, on both front ends
  against Scryer's output. With the clpz operators below, the translator
  now loads nine more of the repository's `.pl` sources and doc examples
  the native front end loads, and agrees with it on every answer of
  `tests/iso_diff/terms.pl` and `tests/iso_diff/between.pl`; the `.pl`
  parity fixture drops those eleven rows (37 differences to 26). `emit_clausal_term` renders a term, so it now
  gives these cells (`'\\+'(foo)`, `'='(X, 1)`).
- **The `.pl` translator runs a comparison, unification or clpz relation
  closure under call/N** (2026-10-22). `maplist(=(1), L)`,
  `maplist(<(0), L)`, `include(>(2), [1,2,3], L)`, `call(>(2), 1)` and
  `maplist(#=(X), [2])` were refused at load ("Prolog functor '>' cannot
  be translated"), where the native front end and Scryer run them: the
  translator handled these functors only at arity 2. An arity-1 closure is
  now the quoted cell `'>'(2)`, which call/N completes; the seam builds
  that cell at any arity for the comparison, unification and clpz relation
  builtins (it raised `existence_error(procedure, (>)/1)`). Pinned by
  `test_pl_translator_data_terms_followups.py::test_relation_closures_run_under_call_n`,
  on both front ends against Scryer's output.
- **A quoted `':-'(H, B)`, `';'(A, B)`, `'\\+'(G)`, `','(A, B)`,
  `'-->'(A, B)`, `'|'(A, B)`, `'->'(A, B)`, `'*->'(A, B)`, `'?-'(G)` or
  `'..'(L, H)` in seam term position builds the ISO cell.** No name can
  bind these functors and none can be declared, so they raised
  `existence_error(procedure, (:-)/2)` (a `NameError` for `..`) at run
  time. Pinned by
  `test_pl_translator_data_terms_followups.py::test_quoted_iso_punctuation_builds_cells_in_the_seam`.
- **`use_module(library(clpz))` brings clpz's operators to the `.pl`
  translator's reader.** `#=`, `in`, `..` and the rest were syntax errors
  after it under `CLAUSAL_PL_FRONTEND=translator`. The reader now applies
  the native front end's rule (`iso_l3_directives.library_reader_ops`):
  `use_module/1` brings the library's operators, `use_module/2` those its
  import list names plus clpz's, which Scryer installs whatever the list
  says. As before for the translator's `op/3`, they reach only the reader,
  not the run-time operator table, so `writeq/1` still prints
  `#=(X,1)` there. Pinned by
  `test_use_module_clpz_brings_its_operators_to_the_reader`.
- **A clpz domain bound that is not an integer, `inf` or `sup` raises
  clpz's error instead of a Python `TypeError`.** `in_domain/3` (the
  translator's `X in 1..(N-1)` and `Xs ins 0..(1+1)`) raised
  `TypeError: in_domain bounds must be integers`; it now reads the bounds
  as clpz reads `Lo..Hi`, which does not evaluate a bound:
  `domain_error(clpz_domain, 1..(3-1))`, and `instantiation_error` when any
  part is unbound. `in_domain(X, inf, sup)` is accepted. Pinned by
  `test_pl_translator_data_terms_followups.py::TestInDomainBounds` and the
  `in_*_bound` rows of its program.

- **`clausal-rewrite` keeps the spelling of a dict literal's keys**
  (2026-10-22). A dict whose keys are all constants reifies as a raw dict
  keyed by the atom's `str` or the string's chars carrier, with no `Atom`
  cell to record a quote on, so when a rule re-rendered the goal around it
  `{'a': 1}` and `{'a': R}` came out as `{"a": 1}` (a string key), a string
  key `{"a": 1}` could not be rendered at all, a bare key `{a: 1}` came out
  quoted, an atom-mode `{"a": 1}` could come out `{'a': 1}`, and a dict a
  rule's template built (a runtime `DictTerm`) could not be rendered. The
  read-back check refused the file each time, so nothing was written wrong,
  but the rewrite was lost. `AtomSpellings` now records a raw dict's key
  quotes against the dict (`record_key`/`key_quote`) and a bare
  `DictLiteral` key as bare; the renderer writes a raw dict's atom key as
  it was read and single-quoted otherwise (never bare, which would read back
  as a `DictLiteral`), its string key as a string, and a `DictTerm` as its
  dict; the driver keeps a dict the rule passed through unchanged and checks
  its keys' quotes on read-back. A dict literal whose source writes a key
  twice (`{'a': 1, 'a': 2}`, or atom-mode `{'a': 1, "a": 2}`) reifies to one
  entry, so re-rendering it is refused rather than written collapsed.
  Pinned by `tests/rewrite/test_driver.py`
  (`test_a_passed_through_dict_keeps_its_key_spellings`,
  `test_a_dict_literal_with_a_duplicate_key_is_refused`,
  `test_an_atom_mode_dict_keeps_its_key_spellings`,
  `test_an_atom_mode_item_spelling_one_key_two_ways_keeps_each`,
  `test_a_rule_built_dict_keeps_its_key_kinds`) and
  `tests/test_reflection_render.py::TestAtomSpellings`
  (`test_a_dict_key_renders_with_the_quote_it_was_read_with`,
  `test_a_raw_dict_atom_key_is_quoted_and_a_string_key_double_quoted`).

## 1.1.0 (2026-10-21)

A minor release by operator ruling (D83, 2026-10-21): the entries under
Breaking correct 1.0.0 behaviour that was wrong or unintended rather than
change a designed surface, and nothing outside this repository depends on
the old behaviour. Read them before upgrading.

### Breaking

- **`entailed/1` with an argument that is no relation raises, instead of
  failing** (2026-10-20). Behaviour change, on both CLP(Q) solvers and in
  every surface (also `clpq.entailed/1`): `entailed(X)` with `X` unbound
  raises `instantiation_error`, and `entailed(foo)`, `entailed(f(a, b))`
  or `{X =< 1}, entailed(X \= 2)` raise `type_error(constraint, T)`, as
  SICStus and clp(q,r) 1.3.3's `entailed/1` do, except that the culprit
  is the bare term (DEVIATIONS.md D20, ruling R19) where SICStus wraps it
  as `entailed(T)`. They used to fail
  silently, so a misspelt relation read as "not entailed". A conjunction
  or disjunction of relations, which SICStus reads, still fails. Pinned
  by `tests/test_clpq_error_terms.py` (`test_clausal_case[entailed_*]`,
  `test_seam_entailed_of_*`).

- **A `term_expansion/4` head pattern matches facts only** (2026-10-20).
  A bare head pattern such as `p(X)` was also tried on a RULE's head, and
  its answer wrapped into facts: `term_expansion(p(X), [p(X)], S, S)`
  silently replaced every `p/1` rule by a bodiless fact. As in ISO, where
  a rule reads as `(p(X) :- B)` and does not unify with `p(X)`, it now
  matches facts only and leaves rules as written. So suppression changes
  too: `term_expansion(debug(_), [], S, S)` used to drop `debug(X) :- ...`
  rules along with the facts, and now lets the rules through; add
  `term_expansion((debug(_) :- _), [], S, S)` to drop them (seam:
  `(debug(_) <- _)`). Pinned by
  `tests/test_term_expansion.py::TestRuleClausesHandedBack::test_clausal_a_head_pattern_does_not_drop_a_rule_body`.

- **In `.clausal`, `"..."` is always chars** (Mike, 2026-10-18).
  `:- set_prolog_flag(double_quotes, atom)` or `codes` in a `.clausal` file
  is now refused at load with `permission_error(modify,flag,double_quotes)`,
  naming the line; naming `chars` is accepted (redundant). An ISO Prolog
  (`.pl`) file keeps ISO's three modes by directive.
  `set_prolog_flag(double_quotes, _)` as a goal stays refused in every
  surface (Ulrich's row #170; the question is Q2 in
  docs/iso_questions_for_ulrich.md).

- **A `-g` goal is read as a whole term** (Ulrich's rows #186, #187, #224;
  Mike 2026-10-18). Block comments in it no longer nest, as in a file; a
  lone operator atom is a goal (`clausal -g '\ .'` raises
  `existence_error(procedure,(\)/0)`); `H :- B`, `:- G`, `?- G` and
  `H --> B` given as goals are calls to `(:-)/2` and so on, as in Scryer,
  where they were syntax errors. Syntax-error columns no longer carry the
  old `?- ` prefix's offset of 3.

- **`'[]'` and `[]` are the same atom everywhere** (operator ruling D70,
  2026-10-16, after Markus Triska confirmed ISO's reading). The reader now
  reads the quoted atom `'[]'` as the empty list in every path. Before,
  a loaded clause body already compared them equal, but a goal read on
  its own (`clausal -g "[] = '[]'"`, a query string) read `'[]'` as a
  different atom, so `[] = '[]'` failed there.

  Newly refused: a fact or clause head spelled `'[]'` (`'[]'.`). It
  loaded before and now gives "a clause head is not callable: [] (ISO
  type_error(callable))", the same refusal unquoted `[].` already had. In
  ISO `[]` is an atom and so callable (Scryer loads both), so both
  refusals were a gap, since fixed (see Fixed below;
  todo/done/iso-empty-list-is-not-callable-2026-10-17.md).

- **The reader follows ISO 6.4's escape, quoted-character and number
  rules exactly** (operator ruling D60, 2026-10-16). These used to read
  and are now syntax errors, in `.pl` and `.clausal` files alike (both use
  the ISO lexer):
  - floats without a fraction: `1e9`, `1E9` (`1.0e9` and `1.0E9` still read);
  - uppercase radix prefixes: `0X1F`, `0O17`, `0B101`;
  - escapes outside ISO's closed set: `'\e'`, `'\s'`, `'\d'`, `'\z'`,
    `'\ca'`, `'\N'`, `'\u1'`, a backslash before a space or tab, in quoted
    atoms, strings and `0'` codes (`0'\e`, `0'\s`);
  - octal and hex escapes without their closing backslash: `'\141'`,
    `0'\141`, `0'\x41` (write `'\141\'`, `0'\141\`);
  - raw control characters (Unicode Cc: C0, DEL, C1, including a literal
    tab or newline) inside quotes or after `0'`; write them as escapes;
  - `0''`: it now reads as `0` followed by `''` (write `0'''` or `0'\'`
    for 39).

  Why: ISO conformance, measured against Ulrich Neumerkel's syntax
  conformity rows (27 more of them pass). A refused quoted token's error
  now names the bad escape or character at its own position, instead of
  pointing at the opening quote. See docs/iso_lexer_edge_cases.md.

- **`.pl` files load through the native ISO front end by default.** An
  import of a `.pl` module, `python -m clausal.testing`, the pytest plugin
  and the `clausal` CLI now read `.pl` source with the ISO reader and the
  `iso_l3` lowering that `.clausal` files already use, instead of the legacy
  `prolog_to_clausal` translator into seam text. `CLAUSAL_PL_FRONTEND`
  unset or empty now means `native`; set `CLAUSAL_PL_FRONTEND=translator`
  to get the old behaviour back. An unknown value is still an
  `ImportError`, and the sandbox still always uses the native front end.
  Why: ISO conformance (Ulrich Neumerkel's conformity cases among them).
  `clausal.tools.pl_parity` loaded all 101 `.pl` sources in the repository
  under both front ends: 40 differ, 33 of them translator bugs where native
  agrees with the Scryer oracle, and none of the 101 is a native gap (the
  rest are intentional by a ruling, or wrong on both sides); that count
  covers those in-repo sources only. Two kinds of file that loaded before now
  fail to load: (1) a `use_module` with a relative or absolute file path
  (`'../lib'`, `./lib`, `/abs/lib`) is refused (ruling D10; name the module
  by its package path `a/b`, or a library name), where the translator and
  Scryer load a relative path that names an existing file; (2) native refuses the whole file when any one rule is
  refused, where the translator loaded the rest (in the repository,
  `tests/fixtures/prolog_golden/dcg_grammar.pl`, refused at its one
  grammar rule with `\+` in the body, as Scryer refuses that rule). No in-repo `.pl` uses a
  relative path, so the parity count cannot show (1). Visible differences:
  a failing `.pl` test names its source line and its goals are shown as
  written, not in a seam translation; `use_module(M, [])` is accepted and
  imports nothing (M is not loaded), so a call to an M predicate raises
  `existence_error(procedure, p/1)`, as in Scryer, instead of the directive
  being refused; data-position `true`/`false`/
  `undefined` are the truth values, as in Clausal Prolog; and refusal
  messages are the native front end's (for example "`->` (if-then) is
  refused" rather than "If-then-else"). Bytecode cached by the translator
  is not served to the native loader: the cache key is per front end.

### Added

- **`is_dict_t/2`, the reified `is_dict/1`.** `is_dict_t(Term, T)` binds `T`
  to `true` when `Term` is a dict (a `DictTerm` or a plain `dict`, as
  `is_dict/1` accepts) and to `false` for any other nonvar term, with one
  answer and no choice point; an unbound `Term` is an `instantiation_error`.
  A bound `T` is a test, and a `T` that is neither boolean fails, as it does
  for `dif_t/3`. A builtin, so it is reached by name from `.clausal`, `.pl`
  and the seam, and library(reif)'s `if_(is_dict_t(P), Then, Else)` calls it
  with `T` appended. See docs/dicts_sets.md.
- **The in-process `.pl` loader runs `!`, `->` and if-then-else** with ISO
  7.8 semantics, on the native front end (the default; the legacy
  translator, `CLAUSAL_PL_FRONTEND=translator`, still refuses them);
  `.clausal` stays cut-free. A cut
  whose scope holds a tabled call is refused (XSB's rule), including
  `once/1` and `setup_call_cleanup/3`'s Setup (in `.pl` modules; since
  2026-10-20 also `call_nth/2` and a Cleanup, see Changed): at load
  where the compiler can see the call, otherwise at run time when the cut
  would prune an incomplete table (`permission_error(cut, incomplete_table,
  F/N)`). A commit on the first answer of a fresh table runs: the table
  completes first (D68, below).
  `*->` stays refused. Recursion through an if-then-else condition, through
  `once/1`, or through a `catch/3` Recovery that cuts is limited by the
  Python stack: about 330-400 deep at Python's default recursion limit
  (recursion through an if-then-else condition then raises
  `resource_error(stack)`).
  Cut-free `catch/3`, and a `catch/3` whose Goal cuts, are not limited.
  See docs/importing_prolog.md.
- **`clausal.logic.variables.hook_dispatch_depth()`: attribute-hook dispatch
  in progress on any trail.** `trail.hooks_running` counts one trail's
  dispatches, so a hook that built a fresh `Trail()` and called a library on
  it looked to that library like a goal. The new count is per thread and
  covers every trail: 0 at a goal, one more per dispatch nested in a hook.
  A library that must not run inside a hook checks it as well as
  `trail.hooks_running`. `solve()`/`call()` still refuse only on the trail
  whose hooks are running. C extensions read it through the `_C_API`
  capsule's new `hook_dispatch_depth` entry. See docs/coroutining.md.

- **Optional packages on PyPI.** Ten library wrappers are published:
  `clausal-acl2`, `clausal-decide`, `clausal-jax`, `clausal-opencv`,
  `clausal-scipy`, `clausal-sklearn`, `clausal-spacy`, `clausal-sympy`,
  `clausal-torch` and `clausal-yaml` (0.1.0 each). Each is also an extra of `clausal`, e.g.
  `pip install "clausal[scipy]"`.
- **`library(pure_random)`: pure, state-threaded random numbers** (operator
  ruling 2026-10-07). The generator state is the term `rng(Seed, N)` (the
  seed and a draw counter); every predicate is a relation `S0 -> S`:
  `rng_seed/2`, `random/3` (float in `[0, 1)`), `random_between/5`
  (inclusive), `random_member/4`, `random_permutation/4`, `random_sample/5`.
  No global generator: the same seed gives the same answers in every
  process, backtracking restores the state, and the last two arguments are
  the DCG pair, so `phrase(G, S0, S)` threads it. The N-th draw is
  `random.Random(<SHA-256 of the seed's text and N>).random()`, which Python
  keeps stable across versions; the engine's own mappings (rejection
  sampling over 53-bit draws, Fisher-Yates) give integers, members,
  permutations and samples. Golden-value tests pin fixed seeds to fixed
  outputs. Every bad call raises an ISO error, never a failure: an unbound
  state is `instantiation_error`, a malformed one `type_error(rng_state,
  S)`, `random_between(L, H, ...)` with `L > H` is
  `domain_error(not_less_than(L), H)`, `random_member/4` on `[]` is
  `domain_error(non_empty_list, [])`. Seam: `-import_from(pure_random,
  [...])`. Named `pure_random` because a facade never takes a Scryer
  library name (`library(random)`). See [docs/pure_random.md](docs/pure_random.md).

- **`Trail.hooks_running`: tell an attribute hook from a goal.** A
  read-only int on every `Trail`: the number of attribute-hook dispatches
  in progress on it. It is 0 at a goal (a body goal, or a woken goal under a
  driver or run by a bare `unify`), 1 inside a hook, and one more for each
  unification nested in a hook that fires hooks of its own. It is restored
  on every exit, including a hook that fails or raises. `trail.defer` is
  true in both places, so a constraint library needs this counter to know
  when it must queue its posts (`trail.push_pending`) and when it may post
  in place. C extensions read the `hooks_running` field of `TrailObject` in
  `_variables_capi.h`. See [docs/coroutining.md](docs/coroutining.md),
  "Inside a hook or at a goal".

### Changed (docs)

- **`once/1`, `\+` and `forall/2` are documented as supported but
  discouraged** (ruling 2026-10-07): they are transition constructs being
  phased out, like a ratchet. The docs no longer recommend them as the pure
  alternative to cut; they show `if_/3` with a reifiable condition
  (`memberd_t`, `X = Y`) and predicates written to be deterministic instead.
  The README, `docs/clausal_prolog.md`, `docs/for_prolog_programmers.md`,
  `docs/control.md`, `docs/reified_ite.md`, `docs/builtins.md` and others
  changed; the examples were run on the engine.
- **`"..."` in Clausal Prolog** is documented consistently: a string that is
  also a list of characters (`double_quotes` is `chars`), so `"abc" = [a,b,c]`
  and `string("abc")` both hold.
- **Test names** in Clausal Prolog examples are lowercase atoms,
  `test(name)`; the string form still loads.
- **`require_end_module`** is documented as the opt-out of a default that
  refuses a `.clausal` file without `end_module/1`.
- **`use_module(m, [])`** is documented as it behaves: it loads in a
  `.clausal` file and on the native `.pl` front end (importing nothing,
  leaving `m` unloaded), and is still a translation error on the default
  `.pl` importer.

### Changed

- **`call_nth/2` and a Cleanup commit like `once/1` over a tabled call**
  (2026-10-20). `call_nth(G, N)` stops at G's Nth answer (`call_nth(G, 1)`
  is `once(G)`), and the Cleanup of `setup_call_cleanup/3` and
  `call_cleanup/2` runs for its first solution only, so in a `.pl` file
  each is now refused at load over a tabled call it holds, and checked at
  run time, as `once/1` and the Setup already were. Before, a tabled call
  in call_nth's goal counted only if a later `!` followed, a Cleanup's
  were not looked at, and `p(X) :- call_nth(qq(X), 1).` over a mutually
  recursive table answered `[0, 5]` silently from the incomplete table,
  where `once(qq(X))` raises `permission_error(cut, incomplete_table,
  q/1)`. Every goal position of every special form now has one explicit
  cut-scope rule (`compiler/cut_scope.py`; transparent, commits or opaque),
  held by `tests/test_meta_goal_tables_agree.py::test_every_goal_position_has_one_cut_scope`;
  the refusals are pinned by
  `tests/iso_l3/test_l3_cut_tabling.py::test_call_nth_and_a_cleanup_commit_like_once`
  and `::test_every_commit_over_an_scc_members_incomplete_table_raises`.

- **A tabled call completes its table before its first answer** (operator
  ruling 2026-10-16 (D68), option B; XSB's local scheduling), unless it
  depends on a table that is still being computed (a recursive or mutually
  recursive call inside an SCC, which SLG still answers from the
  incomplete table, or an answer carrying a constraint, which a table
  cannot store and is still handed over as it is derived: a recorded
  limitation, below). Answers then come back in table order.
  Why: a table used to hand back answers while it was still being filled,
  so a second call of the same table in the caller's continuation joined
  against a partial table -- a silent wrong answer:
  `findall(X-Y, (t(X), t(Y)), L)` over `t(1). t(2). t(3).` gave 6 pairs,
  not 9, and inside another tabled predicate both the 6-pair and the
  9-pair list were tabled. And a cut, `->`, `once/1` or
  `setup_call_cleanup/3`'s Setup over the first answer of a fresh table
  raised `permission_error(cut, incomplete_table, F/N)` even when the table
  was not recursive; it now prunes a complete table and runs. The error
  remains for a cut over a call whose table really is incomplete, and its
  message now says which tabled predicate, which evaluation it is inside,
  what the cut would lose, and what to do instead (`findall/3` first, or
  move the commit out of the recursion). The load-time refusal of a cut
  whose scope holds a tabled call (D61 Q1) is unchanged. Visible effects:
  - **Answer order changes: a tabled call answers in table order**, the
    order its answers were first derived in. With `move(a,b). move(b,a).
    move(b,c). move(c,d).` and the tabled `win(X) :- move(X, Y), \+ win(Y).`,
    `win(X)` answered `c, a, b` (the definite answer streamed, the undefined
    ones after resolution) and now answers `a, b, c`. Tabled Scryer answers
    in the standard order of terms (its table is a trie on
    `library(assoc)`), so a commit over `path(a, Y)` with `e(a, b).
    e(b, a).` takes `a` there and `b` here.
  - A caller abandoning a tabled call after its first answer leaves the
    table complete (it used to be dropped), and an exception in the
    caller's continuation no longer truncates it.
  - A leader whose pass read only complete tables, and no conditional
    answer, runs no confirming second pass; a body that reads its own
    `assertz` from the same pass therefore gives the untabled program's
    answers, with the side effect run once (Q4). Provisional under
    operator ruling D74, 2026-10-19 (Mike: "all as recommended"): accepted
    and documented, not yet final.
  - **Ruled: operator ruling D74, 2026-10-19 (Mike: "all as
    recommended")** (docs/tabling.md):
    (Q1) an answer carrying a constraint is still handed over as it is
    derived, before its table completes -- a recorded limitation: with
    `c(X) :- dif(X, a). c(1). c(2).` tabled, `findall(X-Y, (c(X), c(Y)),
    L)` gives 7 pairs, not 9 (todo/tabled-answers-drop-their-
    constraints-on-replay-2026-07-05.md); (Q2) an error raised during a table's
    evaluation reaches the caller with no answers before it (XSB and SWI do
    the same; tabled Scryer swallows it); (Q3) a table that never completes
    never answers -- `once/1` over an unbounded tabled generator hangs, its
    table growing; an opt-in streaming mode stays a todo
    (todo/tabled-streaming-mode-per-predicate-2026-10-16.md).  Q1 ships as
    a recorded limitation (xfail-pinned); Q2 and Q3 are accepted as
    documented.
  - A first answer costs the whole table.

- **`clausal.logic.variables.pending_or_once` yields `range(1)` when nothing
  is queued.** It was the shared tuple `(None,)`. Its one item is now `0`,
  not `None`; `unify_iter` hands back the same value on success. Only iterate
  it: a range iterator is not GC-tracked, so a deep recursion through goal
  boundaries no longer fills the collector.
- **`clausal.deref` hands a view out as plain data, at whatever depth it
  is called** (operator ruling D38, 2026-10-12). Inside a parse, the rest of a long text or list is a
  view of the original rather than a copy. `Var.value` already handed a
  view out as its text, or as a plain list, but `clausal.deref` called on
  a nested subterm of an answer returned the view itself: a `SegListView`,
  which `json.dumps` refuses, or a text carrier holding a non-`str`. The
  public `deref` now applies the `Var.value` rule, one step at a time: a
  list view is copied into a fresh `list` on every call. The engine's own
  `clausal.logic.variables.deref` is unchanged, so parsing keeps its views.

### Deprecated

- **`py.random` (`library(py_random)`)** (operator ruling 2026-10-07). It
  draws from a process-global, OS-seeded generator, so its answers are not
  reproducible and do not follow backtracking. The first call of any of its
  predicates warns once per process with
  `clausal.lint_warnings.ClausalPyRandomDeprecationWarning` (a
  `ClausalLintWarning`, visible by default). It keeps working; use
  `library(pure_random)`.

### Experimental

- **Resource caps in the clp(q,r) 1.3.3 port (`CLAUSAL_CLPQ=holzbaur`).**
  Work that 1.3.3 does without limit now stops at a cap and raises
  `error(resource_error(R), _)`; nothing fails silently or answers in
  part. `clpq_nodes`: the nodes of one `bb_inf/3` search (a store with no
  integer point used to branch for ever), default 20,000. `clpq_work`: the
  rows one search's pivots read and write (a node's work grows with the
  store), default 4,000,000. `clpq_projection`: the same work for one
  projection in `dump/3`, `dump_q/2` and the `-g` answer printer, plus the
  rows Fourier-Motzkin derives, default 4,000,000 (the D24 probe's
  15-constraint store still answers). `clpq_expansion`: the terms (default
  40,000) and coefficient bits (default 200,000,000) of the powers and
  products of sums one constraint expands, and the bits of the largest
  single coefficient one power or product builds (default 20,000,000:
  building one integer costs more than its size, and `(3*Y)^(10^8)` took
  two minutes under the total; a coefficient past 2,500,000 bits counts
  its bits squared over 2,500,000 toward the total, so sixteen near the
  coefficient cap no longer pass), each counted before it is built,
  and carried across a delayed constraint's wake-ups (`{X = (Y + 1)^(10^7)}`
  and a product of 18 sums never finished). Adding two big rationals is not charged: a sum such as `{X = (1/3)^4000000 + (1/5)^2730000}` can run for minutes and can build a coefficient past `clpq_max_coefficient_bits`. Coefficients past 64 bits in a linear constraint count their bits, so about ten 19,000,000-bit coefficients in one constraint answer and an eleventh raises. Each count is per call and per
  thread. In the sandbox a load-time `set_prolog_flag` of a process-wide
  flag is refused with `SandboxLoadError`. The Prolog flags `clpq_max_nodes`,
  `clpq_max_work`, `clpq_max_projection`, `clpq_max_expansion`,
  `clpq_max_expansion_bits` and `clpq_max_coefficient_bits` read and set
  them (`set_prolog_flag/2`, a positive integer); they exist only under the port, and the legacy
  solver is unchanged. In the sandbox the caps are the host's
  (`clausal.logic.clpq.limits.set_limit`). See
  `clausal/logic/clpq/DEVIATIONS.md` D24.
- **Asyncio.** `clausal.aio.asolve` / `aonce` run a query on an asyncio
  event loop: a predicate that waits (`clausal.aio.await_only`) suspends the
  query and frees the loop for other tasks, so concurrent queries overlap
  their I/O. The same predicate blocks under plain `solve`, so programs need
  no async syntax. New `library(asyncio)` (`py.asyncio`): `await_value/2`,
  `await_each/2` (one solution per item of an async iterator), `sleep/1`.
  `clausal.aio.async_predicate` builds an adapter from an `async def`.
  `asolve` runs the query in a greenlet, so `greenlet` becomes Clausal's one
  runtime dependency (operator ruling 2026-10-06: async should be built in,
  not an extra). Also `acall`, `adrive`, and `Solutions` supporting `await`
  (the Jupyter form) and `async for`. Tables: a query may wait anywhere,
  inside tabled evaluation included; another query that reaches a table a
  suspended query has not finished raises `permission_error(access,
  tabled_evaluation, P/N)` instead of seeing a partial answer set. Calling
  plain `solve` on a waiting predicate from inside a running loop raises
  `permission_error(await, synchronous_query, _)`. A table a synchronous
  query is still building while an async query runs inside its consumer
  is refused to that async query too. A wait made by code the garbage
  collector runs inside a query (an abandoned query's cleanup) raises
  `permission_error(await, finalisation, _)` rather than suspending that
  query.
- **Seam goal positions in `async def`.** In a `.seam` file, `if`/`elif`/
  `while --g`, `not --g`, `for`/`async for X in --g` and comprehensions over
  `--g` inside an `async def` run on the event loop (`await`ed / async
  iteration); a plain `def` is unchanged. A plain generator expression over
  `--g` in an `async def` is refused (it would silently become an async
  generator). In clause bodies, `++await f()` and `await` in an f-string slot
  wait on the awaitable from within the query. See
  [docs/asyncio.md](docs/asyncio.md).

### Fixed

- **A module retried after a failed import no longer recompiles its
  `.seam` dependencies for the Python-bridge audit** (2026-10-21,
  performance). A failed import is not cached, so every retry of a
  `.clausal` module re-lowers its `use_module` directives, and each one
  re-ran the bridge audit of its `.seam` dependency from scratch: a seam
  compile plus a deep copy of every top-level statement (the plumbing
  shape test), 0.3 s per retry at 400 clauses and 2.5 s at 3000. The
  audit's verdict is now memoised per file content
  (`python_bridges.audit_routes`: sha256 of the text, so an edit with the
  same size and timestamps is still seen; the process state the audit
  reads is in the key -- the loader's name tables, the sandbox switch,
  which the seam compile consults, and the names Python's builtins bind,
  which `-implicit_functors` consults -- taken once and read by that same
  audit, so a verdict is stored under the state it was computed under
  whatever another thread does meanwhile; `sandbox.enable()` empties the
  memo besides; bounded, process-local) and *replayed*, never trusted: the
  module questions the audit asked (is `m` a module, is `p` its export,
  answered by other files) are asked again of a fresh checker, and a
  different answer audits afresh, so a hit returns exactly what a fresh
  audit would. The plumbing shape test also settles a clause statement by
  its callee alone before deep-copying it. Measured on a module that
  imports a 3000-clause `.seam` library and fails after the import: of
  500 retries, 23 completed in 60 s before; all 500 take 19 s after. The
  valid module (one compile, then cache hits) and a single cold import are
  unchanged (median 11.7 s → 10.6 s, the callee test's saving). Pinned by
  `tests/test_python_bridges.py::test_an_edited_seam_is_re_audited_whatever_its_timestamps`,
  `::test_a_memoised_verdict_follows_the_modules_it_asked_about`,
  `::test_a_module_retried_after_a_failed_import_does_not_recompile_its_dependency`,
  `::test_the_memo_follows_the_sandbox_switch`,
  `::test_the_memo_follows_the_python_builtins_under_implicit_functors`,
  `::test_a_verdict_is_stored_under_the_snapshot_it_was_computed_under`
  and `::test_plumbing_is_recognised_by_its_head_before_its_shape`.

- **`clausal-rewrite` keeps every atom's spelling** (2026-10-21). When a
  rule fired, the modified goal (or folded head) was re-rendered with any
  identifier-shaped atom written bare, so a literal the rule never touched
  changed meaning: `fold(((X, V) <- score(X, V)), 'a', "a", R)` became
  `fold(score, a, "a", R)`, where `'Foo'`/`'_x'` became variables,
  `'None'`/`'True'` Python constants, `'a.b'` a qualified reference and an
  undeclared `'a'` a load error. Reification now records each atom's quote
  character beside the terms (`clausal.reflection.AtomSpellings`, via
  `reify_source(..., spellings=)`) and the renderer writes it back
  (`render_source(term, spellings)`), the driver keeping each passed-through
  cell so an item that writes both `'a'` and `a` gets each back as written;
  an atom a rule built is bare only where the item itself spells that name
  bare (the callee of an eta-reduced lambda) or it is a dotted name that
  reads back bare, quoted otherwise (`'Foo'`, `'None'`, `'if'`, and an
  unseen `'score'`: whether bare `score` is a predicate, a declared atom, an
  imported module or a load error is the file's decision), and refused
  inside a lambda with a parameter of that name. The driver also proves the
  result: every rewritten statement is read back out of the formatted output
  and compared with the term the rule produced, each passed-through atom's
  quote by cell, and a difference refuses the file (`RewriteError: ... does
  not read back as the term the rule produced`). Bare is the reference the
  item uses, which for an imported or dotted name is not the plain atom.
  Also: `clause_source/2`, and `render_source` with no spelling table, now
  quote `Atom('Foo')`, `'None'`, `'if'`, `'_'`, `'X'` and an NFKC-sensitive
  name such as `'ǅx'`, where they used to write them bare and the text
  re-read as a variable or a Python constant. Over the repository's 662 `.seam` files the shipped rules
  fire in 36; before the fix 24 of those came back with 141 quoted atoms
  written bare, now none. Pinned by `tests/rewrite/test_driver.py`
  (`test_a_passed_through_literal_keeps_its_spelling`,
  `test_a_folded_literal_keeps_its_spelling`,
  `test_a_rule_built_atom_is_spelled_to_read_back_as_itself`,
  `test_the_output_must_read_back_as_the_rule_meant`, `TestReadsBackAs`),
  `tests/test_reflection_render.py::TestAtomSpellings` and the literal
  census in `tests/rewrite/test_corpus.py`.

- **The goal-taking builtins are one table** (2026-10-20):
  `clausal/logic/special_forms.py`'s `GOAL_BUILTINS` (aggregate_all/3,
  time_goal/1,2, phrase/2,3, maplist & co.), held to its readers by
  `tests/test_meta_goal_tables_agree.py`. Three readers had drifted:
  a `term_expansion/4` helper reached only as maplist's closure or
  through `phrase/3` was not compiled into the expansion module, so the
  load failed; `clause/2` ran a goal-position `++` thunk inside
  `aggregate_all/3`'s goal (and handed back `None` for it) instead of
  refusing the clause; and `once(maplist(G, [Y]))` in a `.pl` library
  that tables nothing committed unchecked over a caller's incomplete
  table, where `once(G)` is checked. Pinned by
  `::test_a_term_expansion_helper_reached_through_a_goal_builtin_is_compiled`,
  `tests/test_clause_2_iso.py::test_a_goal_position_thunk_is_refused_without_running`
  (fx(8)) and
  `tests/iso_l3/test_l3_cut_tabling.py::test_once_over_a_goal_builtins_closure_argument_is_checked`.

- **`clausal-fmt` keeps every string literal's quote character**
  (2026-10-20). In the seam `'f'` is an atom and `"f"` a string (and never a
  functor, ISO 6.3.3), but the formatter rendered terms through
  `ast.unparse` and then preferred double quotes, so a quoted functor in a
  head or a body goal (`'if_'(...)`, `'=='(X, a)`, `'=..'(L, ...)`), a
  quoted atom argument (`'?'` in `-meta_predicate`), and every other
  single-quoted literal came out as a string: formatting
  `clausal/stdlib/reif.seam` broke `library(reif)`, and a sweep of the
  repository's 660 compilable `.seam` files found 270 whose formatted
  output compiled to a different program or did not compile at all. The
  emitter now writes every string literal back exactly as the source
  spelled it (quote character, prefix, triple quotes, escapes, f-strings,
  implicit concatenation); only a literal a transform built with no source
  spelling is still rendered by `ast.unparse`, double-quoted. A goal the
  rewriter re-renders registers its spellings the same way. And
  `clausal.fmt.verify.ast_equivalent`, which answered True for the pair
  because both spellings are the same Python `Constant`, now compares the
  quote character of every string literal from the source, start and end
  token both, so a formatter that requotes is refused rather than written.
  The sweep is a test: every `.seam` in the repository compiles to the
  same module before and after formatting
  (`tests/fmt/test_corpus.py::test_fmt_keeps_the_compiled_module`); pinned
  in `tests/fmt/test_emit.py::test_a_quoted_atom_head_functor_stays_an_atom`,
  `test_a_quoted_atom_body_goal_stays_an_atom`,
  `test_every_string_literal_is_written_exactly_as_the_source_spelled_it`
  and `tests/fmt/test_verify.py::test_a_requoting_formatter_is_refused`.
  Closes `todo/done/fmt-requotes-a-quoted-atom-head-as-a-string-2026-10-20.md`.

- **The `.pl` translator builds `foo/0`, `a-b`, `a+b`, `a*b` and `-a` in
  data position as the ISO cell** (2026-10-20). Under
  `CLAUSAL_PL_FRONTEND=translator`, an arithmetic operator term written as a
  term argument was emitted as the seam's `foo / 0`, the seam's arithmetic
  node, not the cell `'/'(foo, 0)` that the engine's error terms and the
  native front end build. So
  `catch(call(foo), error(existence_error(procedure, foo/0), _), true)`
  raised instead of catching, `E == existence_error(procedure, []/0)` failed
  for an `E` with exactly that value, `functor(foo/0, N, A)` answered
  `'Div'/3`, and a `K-V` pattern did not match the pairs library(pairs)
  builds. These terms are now emitted as `'/'(foo, 0)`, `'-'(a, b)`, ...;
  in arithmetic position (`is`, `=:=`, `<`, `#=`, `{...}`, also inside a
  meta-call's goal argument) they are still expressions. A qualified
  indicator `m:foo/1` as data, which the translator refused as a predicate
  name, is now the cell `':'(m, '/'(foo, 1))`. A generic directive's
  arguments keep the seam spelling, which its handler reads as source
  (`-dynamic(foo/1)`). The two ISO error-term tests in
  `docs/for_prolog_programmers.md` now pass on the translator too, so the
  `.pl` parity fixture drops their rows. Pinned by
  `tests/test_pl_translator_operator_terms_as_data.py`, on both front ends.

- **The remedy for a write to another module's predicate names that
  module** (2026-10-20). `assertz/1` of a clause for a static predicate
  that this module reaches through an import said "it belongs to
  /path/to/owner.seam, so the -dynamic(f/N) declaration ... belongs there":
  it read the source path where it meant the module name. It now says
  "it belongs to module owner (/path/to/owner.seam)". Pinned by
  `tests/test_mutation_gate.py`.

- **The default CLP(Q) solver raises ISO errors, not Python exceptions,
  and answers as the port does** (2026-10-20). Under the legacy (default)
  solver, `{A =< 4}, entailed(A*A =\= 5)` raised a bare Python
  `TypeError("entailed requires linear constraints")` that `catch/3` saw
  as `'TypeError'(...)`; `CLAUSAL_CLPQ=holzbaur` (the clp(q,r) 1.3.3 port)
  answers `false`, as SICStus does, and now so does legacy. Surveying the
  solver's other Python exceptions, each now matches the port: a zero
  divisor inside a constraint (`Z = 0, {X =< 1/Z}`, `sup(X + 1/Z, S)`,
  `maximize/2`, `minimize/2`, `bb_inf/3`) fails, and `entailed` of a
  relation with one holds (its negation cannot be posted); in_q/3 with an
  unbound bound raises `instantiation_error`, with a bound that is no
  number `type_error(rational, B)` (so the atom `'1/3'`, which legacy read
  through `Fraction`, is refused as the port refuses it); binding a
  constrained variable to a float raises `type_error(rational, F)`; a
  block node that is no constraint raises `type_error(constraint, N)` from
  `{}/1`, an unbound one `instantiation_error`; and the API's
  `entailed/4` with an unknown relation raises `type_error(constraint,
  Rel)`; `entailed` with an operand that is no expression (`{A =< 4},
  entailed(A =< [1])`, which legacy answered `false`) raises the port's
  `type_error(expression, [1])`. A block posts a relation cell built at
  run time (`C = (X =< 5), clpq:rational(C)`, or `,` cells of them), on
  both solvers, as nf.pl's `{}/1` and Scryer do; both raised
  `type_error(constraint, _ =< 5)`. Still a
  Python `TypeError` under legacy only: posting or optimising a non-linear
  expression, which the port delays and legacy cannot. Pinned by
  `tests/test_clpq_error_terms.py`, run under both solvers.

- **`dict_pairs/2`, `dict_put_pairs/3` and `set_list/2` read a list built
  by recursion** (2026-10-20). A list that a recursive predicate builds in
  its clause heads (`filter([K-V|T], D, [K-V|R]) :- ..., filter(T, D, R)`)
  is held as a partial list whose holes are all filled, not as a plain
  list, and a list of chars built that way becomes text. These three
  builtins accepted only a plain list, so `dict_pairs(D, Filtered)`
  failed while `findall(P, member(P, Filtered), C), dict_pairs(D, C)`
  succeeded. dif/2 had nothing to do with it: the same failure happens
  with no constraint at all, e.g. `L = [a-1|T], T = [c-3], dict_pairs(D, L)`.
  They now read their list argument as the list builtins do, so
  `set_list(S, "ab")` also builds `{a, b}` now (a string is a list of
  chars, as `length/2` and `msort/2` already read it). An unbound key still
  fails, unbound values are stored as they are, and an open list still
  fails.

- **library(reif)'s `if_/3` is a predicate, and clpz's `#=/3` and `#</3`
  are reified conditions** (2026-10-20). `if_/3` worked only as a goal
  written in a clause body, which the native front end compiles in place;
  every goal the compiler never sees raised
  `existence_error(procedure, if_/3)`: `call(if_(...))`,
  `G = if_(...), G`, `call(if_, C, T, E)` and a lambda calling it.
  `use_module(library(reif))` (or an import list naming `if_/3`) now also
  imports a runtime `if_/3` with Scryer's meaning: the condition is called
  for its truth value, `(A, B)` and `(A ; B)` are reif's `(',')/3` and
  `(;)/3`, an unbound truth value is `instantiation_error` and a
  non-boolean one `type_error(boolean, T)`. A written `if_` still compiles
  as before, and without the import `if_/3` is still undefined.
  `if_(X #= 3, ...)` raised `existence_error(procedure, (#=)/3)`; `#=/3`
  and `#</3`, the reified comparisons Scryer's clpz exports, are now
  builtins (`T = false` before `T = true`, as Scryer orders them).
  Unchanged, as in Scryer: `X >= 3` or `X #> 3` as a condition raises
  `existence_error(procedure, (>=)/3)` (`(#>)/3`), and `if_` as a grammar
  body calls the undefined `if_/5`. On `.clausal` and `.pl` (native front
  end); pinned in `tests/iso_l3/test_l3_if_runtime_reif.py`.

  Newly refused: a `.pl` or `.clausal` file that does
  `use_module(library(reif))` and also defines its own `if_/3` (the rule
  that a predicate has one defining module; Clausal has no multifile). It
  used to load, and was inconsistent: a written `if_` reached reif's, and
  `call(if_(...))` the local one. Scryer warns and lets the local
  definition win. An import list that leaves `if_/3` out still allows a
  local one.

- **A cut in a branch of a written `if_/3` is local to the branch**
  (`.pl`, 2026-10-20). The native front end compiled the branches in
  place, so a `!` there cut the clause:
  `w(X, R) :- if_(X = a, (member(R, [1, 2, 3]), !), R = no).` gave only
  `X = a, R = 1`, and `( if_(1 = 1, (!, R = cut), R = no) ; R = alt )`
  lost `alt`. reif's `if_/3` calls its branches, and `call/1` makes a cut
  opaque, so Scryer gives both answers in each case, as `call(if_(...))`
  already did. A branch holding a cut (through `,`, `;` or `->`) is now
  lowered as `call(Branch)`; a branch without one compiles in place as
  before. A cut as the condition stays `existence_error(procedure, !/1)`,
  as in Scryer. Pinned in `tests/iso_l3/test_l3_if_runtime_reif.py`.

- **The tabling variant key tells `f(X, X)` from `f(_, _)`** (2026-10-20).
  The key under which a tabled call finds its table, and under which an
  answer is checked for a duplicate, mapped every unbound variable to one
  placeholder, so two terms that differ only in which variables are the
  same were one key. With `:- table(w/1). w(f(_, _)). w(f(X, X)).`,
  `findall(T, w(T), L)` gave `[f(_A, _B)]`; and the calls `w(f(A, B))`
  and `w(f(A, A))` were one subgoal, so after `first(X) :- w(f(X, X))`
  had run, `first(_), \+ (w(f(A, B)), A = a, B = b)` succeeded although
  `w(f(a, b))` is provable. The key now numbers the variables by first
  occurrence across the whole call or answer (ISO/XSB variant checking:
  two terms key alike iff they are equal up to a consistent renaming), in
  both the Python and the C twin and in the seam's structural answer key:
  `w(T)` has the two answers, `w(f(A, B))` and `w(f(A, A))` are two
  tables, and `w(f(X, Y))`, `w(f(Y, X))` stay one answer. The open tail of
  a partial list is numbered with the other variables (`[T|T]` is not
  `[X|T]`). Which complete table decides a negated call (A04-F002) is
  now a one-way match of the table's key against the call's, into the
  arguments: a complete `p(X, X)` table no longer decides `\+ p(1, 2)`
  (it covers `p(1, 1)`), and a complete `p(X, f(Y))` table decides
  `\+ p(1, f(Z))`, as `p(X, Y)` decides `\+ p(f(A), g(A))`. An
  attributed variable is a variable to the key, as before. A ground key
  is unchanged. A key walk started by Python code a walk runs (a term
  instance's field property) is numbered on its own. The internal `_VAR`
  sentinel is now the tag of a variable's key `(_VAR, n)`.

- **A `term_expansion/4` rule can hand back a rule clause** (2026-10-20).
  An expansion `(H :- B)` in `.clausal`, or `(H <- B)` in the seam, alone
  or in a list with facts, is now compiled as that rule. A `.clausal` or
  `.pl` one goes through the front end's own clause lowering, under the
  file's directives, so it compiles exactly as the same clause written at
  the end of the file: imports, `library(reif)`'s `if_/3`,
  `library(clpq)`'s `{}/1`, `.pl` cuts, and call-time conversion of a
  variable goal inside a meta-call all behave as written, and what a
  written clause is refused for (`!`, `->` or `*->` in `.clausal`, a
  number, string or list as a goal, a `$`-prefixed or unrepresentable
  name) is refused at load with the same message. A seam one follows the
  seam's body rules the same way (a bare variable goal is refused, as
  written). Before, `.clausal` stored it silently as a fact of `(:-)/2`,
  and the seam failed the load with `NotImplementedError` (or `TypeError:
  'ModulePredicate' object is not callable` when the body called an
  imported predicate). A grammar rule `(H --> B)` handed back is refused
  (expansion runs after DCG translation) rather than stored as a `(-->)/2`
  fact, and a head term is a fact on every path, as in ISO. A whole-clause
  pattern `(p(X) :- B)` (seam: `(p(X) <- B)`, which also matches a seam
  fact with `B = True`) now matches a rule; it matched nothing. For that,
  a seam `(H <- B)` data term now unifies structurally with another
  (`Predicate.__unify__`: heads, then bodies) where it used to compare
  with `==`. A clause handed back unchanged is the clause as written and
  keeps its variable names; a clause a rule builds still has none, so its
  regex named groups bind nothing (documented). Also fixed on the way,
  outside term expansion: in the seam, a term `match(P, S)` built in data
  position with `match` imported from a module found by its bare name
  (`-import_from(regex, [match])`) raised the same `TypeError`; it builds
  the cell `match(P, S)`, as with `py.re`. Pinned by
  `tests/test_term_expansion.py::TestRuleClausesHandedBack` and
  `TestWrittenAndBuiltClausesAgree` (the same body shapes written and
  built, compared answer by answer); docs in docs/term_expansion.md
  (Handing Back Rules, Matching Rules).

- **`name()` is a syntax error, as in ISO** (2026-10-20). The ISO reader
  read `f()` as a compound with no arguments. In a `.clausal` or `.pl`
  clause body `nl()` then ran as `nl`, and a `-g` goal such as `nl()`
  crashed with an internal `TypeError` ("the 1-tuple ('nl',) is
  reserved"). A compound term has at least one argument (ISO 6.3.3;
  Scryer reports `syntax_error(incomplete_reduction)`), so the reader now
  reports "empty argument list in nl()" with the position of the `)`, on
  every path: `.clausal`, `.pl` under both front ends, and `-g`.

- **Writing a static predicate: the hint is spelled for its surface**
  (2026-10-20). The `permission_error` message for `assertz`/`asserta` on
  a static predicate said "declare it -dynamic(fixed/1)", the seam's
  spelling, even for a predicate a `.clausal` or `.pl` file defines. It
  now names `:- dynamic(fixed/1).` for those and keeps `-dynamic(fixed/1)`
  for the seam; for a name nothing declares, it uses the calling module's
  surface. The error term is unchanged
  (`error(permission_error(modify, static_procedure, fixed/1), assertz/1)`).

- **A tabled answer that leaves a variable unbound is replayed with fresh
  variables** (2026-10-20). With `:- table(v/1). v(_). v(1).`,
  `findall(X-Y, (v(X), v(Y)), L)` now gives `[_A-_B, _C-1, 1-_D, 1-1]`
  (ISO/XSB variant tabling) where it gave `[_A-_A, _B-1, 1-1, 1-1]`, and
  `v(X), X = b, findall(Y, v(Y), L)` gives `L = [_, 1]`, not `[b, 1]`.
  The table stored the frozen answer itself, which held the derivation's
  own variables, and every replay unified the caller's arguments with
  those same objects: a binding made through one replay was seen by the
  next until backtracking undid it, and a binding in the caller's
  continuation reached the table. Now a non-ground row is stored renamed
  apart and each replay gets its own attribute-free copy; the sharing
  within a row (`v(f(X, X))`) is kept. Ground rows, the common case, are
  stored and replayed as before (an interned cell keeps its identity),
  and the tabled fib/path workloads are unchanged within noise. An answer
  carrying a constraint is still handed over live on its first delivery,
  and a replay from the completed table still drops the constraint
  (the recorded A12 limitation; the fix was its plan's prerequisite:
  rows are now copies).
  (todo/done/tabled-answer-rows-share-their-unbound-variables-2026-10-16.md;
  tests/iso_l3/test_l3_tabled_rows_fresh_variables.py)

- **A predicate imported under a special form's name gets its arguments
  as written** (2026-10-20). In a `.pl` or `.clausal` file, with
  `:- use_module(m, [once/1]).` in force at the clause (an import placed
  after the clause does not apply to it, and the special form stays), the
  body `once(X)` called `m`'s `once/1`
  with `call(X)`, while `call(once, X)` and `G = once(X), call(G)` passed
  `X`; `once(foo(1))` raised `existence_error(procedure, foo/1)` instead of
  calling the import. The same held for `findall/3`, `forall/2`,
  `catch/3` and the other goals whose arguments the compiler takes as
  goals, and for the qualified `m:once(X)`. The native front end lowered
  those arguments as goals by the name alone; for an imported or
  qualified name it now lowers them as data, as `call/N` and the seam's
  `-import_from` already did. Scryer agrees for `forall/2`. For `once/1`,
  `findall/3` and `catch/3` it refuses the defining module instead
  (`permission_error(modify, static_procedure, PI)`), which Clausal does
  not do yet (`todo/done/iso-a-file-can-redefine-a-builtin-2026-10-16.md`).
  One result: `:- use_module(library(re), [findall/3]).`, the usage line
  of library(re)'s facade, followed by `findall("\\d", "a1b2", L)`, now
  loads and runs the regex predicate. Before, the file was refused
  (`"a1b2"` is not callable). A sandboxed module that imports a special
  form's name runs the import too. A `->` or `!` visible in such an
  argument is still refused at load in `.clausal`, as before. A later
  `use_module(m, [])` that drops the import gives the special form its goal
  arguments back, lowered as the special form lowers them (`Y^G` in
  `bagof/3` and `setof/3` included). Pinned in
  `tests/test_imported_special_form_names.py`.

- **Every meta-call goal argument is treated as a goal by every pass**
  (2026-10-20). Which arguments of `catch_error/2`, `catch_recover/3`,
  `call_nth/2`, `count_all/2`, `call_cleanup/2`, `freeze/2`, `when/2` and
  the rest are goals was written in several hand-kept tables that had
  drifted; they now come from one, `clausal/logic/special_forms.py`, or are
  tested against it by name, arity and position. What changes: a
  `term_expansion/4` body that calls its
  own file's helper only inside `catch_error/2` (or `catch_recover/3`,
  `call_cleanup/2`, ...) now compiles the helper instead of failing with
  an unbound expansion; in a `.pl` file, a cut after `call(catch_error(T,
  _))` (or the same with `catch_recover/3`, `call_cleanup/2`, `call_nth/2`,
  or a cut inside `count_all/2`) over a tabled `T` is now refused at load
  like the same goal written in the body; the `.pl` exporter infers
  `:- meta_predicate` through `catch/2` (the export of `catch_error/2`),
  `catch_recover/3`, `call_cleanup/2`, `setup_call_cleanup/3`, `freeze/2`,
  `when/2`, `call_nth/2` and `count_all/2`; and its plain-layout dict
  literal in a `once/1` or `catch/2` goal is built inside that goal.
  Unchanged, by decision: goal expansion (regex auto-binding) still stops
  at every meta-call, `catch_error/2` included.

- **`catch_error/2` and `catch_recover/3` load in a `.clausal` clause
  body** (2026-10-20). `t(R) :- catch_error(throw(boom(42)), R).` failed
  to load with `NotImplementedError: terms_to_goalop: goal shape not yet
  supported`, though the same goal worked as a top-level query. The
  native front end (also used for `.pl` by default) lowered their goal
  arguments as data, not goals: unlike `catch/3`, they were missing from
  its table of meta-predicate goal positions. That table is now checked
  against the compiler's for every meta kind. docs/exceptions.md's
  `catch_error`/`catch_recover` examples are now Clausal Prolog.

- **`[]` is callable, as ISO's atom `[]` is** (2026-10-20; follows D70).
  A `.pl` or `.clausal` text may now define `[]/0` and `[]/N`: the facts
  `[].` and `'[]'.`, a rule `[] :- G.`, `'[]'(X) :- ...`, and
  `:- dynamic([]/0)`. Before, every head and body goal `[]` was refused at
  load ("a clause head is not callable: []", "[] is not callable"), and
  `call([])` raised `existence_error(procedure, []/0)` even when `[]/0`
  had clauses. The empty list is still the Python empty list; the
  predicate it names is keyed by the spelling `"[]"`, as `'[]'(X)`'s
  functor already was, so `[]` and `'[]'` call one procedure. A body goal
  `[]`, `call([])`, `call([], X)`, Python `solve([], m)` and a goal `[]`
  bound at run time all run it, and with no clauses raise
  `existence_error(procedure, []/N)` naming the atom `[]`. `clause/2`,
  `assertz/1`, `asserta/1`, `retract/1`, `retractall/1`, `abolish/1`,
  `listing/1` and `current_predicate/1` accept `[]` as a head or
  predicate-indicator name. Checked against Scryer row by row. (A DCG
  head `[] --> ...` and the `CLAUSAL_PL_FRONTEND=translator` path: see
  the next entry.)

- **A grammar rule may be headed `[]`; the translator calls a goal `[]`**
  (2026-10-20; follows the entry above). On the native front end (`.pl`
  and `.clausal`), `[] --> [a].`, `'[]' --> ...`, `[](X) --> ...` and the
  pushback `[], [p] --> ...` define the nonterminal `[]`, the procedure
  `[]/N+2`, as Scryer does; before, they were refused ("the head [] is
  not a nonterminal"). Only the head changes: in a grammar body and as
  `phrase/2,3`'s first argument `[]` is still the empty terminal list, so
  with `[] --> [a].` loaded `phrase([], [a])` fails, `phrase([], [])`
  succeeds and `phrase([], [a], R)` gives `R = [a]`, while `'[]'([a], S)`
  and `call([], [a], S)` run the rule (`S = []`) -- Scryer's answers, row
  by row. On the legacy translator (`CLAUSAL_PL_FRONTEND=translator`) a
  goal `[]` -- a body goal, or a meta-call's goal argument (`catch([],
  ...)`, `findall(_, [], _)`, and under `,`/`;`/`\+` there) -- now calls
  `[]/0`, as on the native front end: `t :- [].` was `true` with no
  `[]/0`, and `catch([], E, true)` and `findall(x, [], L)` succeeded,
  where ISO, Scryer and the native front end raise
  `existence_error(procedure, []/0)`; a nested `(A, [])` failed to load.
  `phrase/2,3`'s `[]` stays the terminal list there too, and only a
  CALLED `[]` changes: a meta-call written as data (`X = catch([], _,
  true)`, a head `f(call([]))`, a term stored by `assertz/1`) keeps its
  `[]`. So on the translator `once([])` and `catch([], C, R)` now raise
  `existence_error(procedure, []/0)` where they used to succeed. A catcher
  naming the predicate indicator (`catch([], error(existence_error(_,
  []/0), _), true)`) does not match on the translator (a separate,
  earlier gap), so such a program sees an uncaught error there. The translator
  still cannot DEFINE `[]` (its seam predicate names are Python
  identifiers), and now refuses every head `[]` with that reason, as it
  already refused `'[]'(a).`: newly refused are the fact `[].` and a rule
  `[] :- G.`, which loaded and defined nothing, and `[] --> ...`, which
  failed with a Python `TypeError`. docs/importing_prolog.md says both.

- **`entailed/1` answers in Clausal Prolog and ISO Prolog** (2026-10-20).
  `:- use_module(library(clpq)). t :- in_q(X, 0, 100), {X =< 4},
  entailed(X =< 5).` answered `false`, on both CLP(Q) solvers: the builtin
  (and `clpq.entailed/1`) matched only the seam's comparison nodes, and a
  `.clausal` or `.pl` program passes the relation as a compound cell
  (`('=<', X, 5)`), so every call failed silently. Both now read a cell
  whose functor is `=<`, `<`, `>=`, `>`, `=:=`, `=` or `=\=`, including
  one built at run time (`C = (X =< 5), entailed(C)`); anything else still
  failed (it now raises: see Breaking). The legacy solver also answered
  `false` for a disequality when one side of the store was unbounded:
  `{A =< 4}, entailed(A =\= 5)` (the SICStus manual's example) now holds.
  Still open on the legacy solver only: a strict relation implied by a
  strict bound (`{X > 2}, entailed(X > 2)`), see
  todo/clpq-strict-bounds-closed-by-inequalities-2026-10-11.md.

- **A regex named group binds the clause variable it names, in Clausal
  Prolog too** (2026-10-20). With `:- use_module(library(re), [match/2])`,
  `parse_date(D, YEAR, MONTH) :- match("(?P<YEAR>\\d{4})-(?P<MONTH>\\d{2})", D).`
  made `parse_date("2024-03", Y, M)` succeed with `Y` and `M` unbound: goal
  expansion looked a group's variable up by the head's field names, and a
  `.clausal` head's fields are positional (`arg_0`, ...). Both front ends
  now record each rule's variables by source name (`Predicate.var_names`),
  and a group of a `match/2` or `search/2` pattern, literal or dynamic,
  binds the variable spelled exactly like it. In both surfaces this also
  binds a variable that occurs only in the body (audit A10-F005), where the
  binding was lost before. One seam change: the name must match exactly, so
  a group `YEAR` no longer binds a head variable `Year` or `_year`, which the
  old lowercased field-name lookup treated as the same. The `.clausal`
  singleton lint no longer reports a variable that a literal pattern's group
  names, when the regex goal is a goal of the clause body; inside a
  meta-argument (`once/1`, `catch/3`, `forall/2`, `\+`, ...) the group binds
  nothing and the variable is still reported. Pinned by `tests/fixtures/regex_named_groups.clausal` and
  `tests/iso_l3/test_l3_regex_named_groups.py`.

- **A module-qualified regex call binds its named groups too** (2026-10-20).
  `re:match(P, S)` and `re:search(P, S)` in `.clausal`, and the seam's
  `regex.match(P, S)` / `py.re.search(P, S)`, bound no group: goal expansion
  recognised only a plain or import-remapped call name, and a qualified call
  arrives as a dotted callee. It now resolves that callee the way the
  compiler does and expands it when it is the regex predicate itself, so a
  qualified call binds exactly like the unqualified one, for literal and
  dynamic patterns; another module's `match/2` is still that module's
  predicate, whatever the module is called. The `.clausal` singleton lint
  counts a qualified call's groups as it does an unqualified one's, when the
  qualifier is a module name a `use_module` of `library(re)` recorded (a
  spelled-out `'clausal.library.re':match` imports nothing and is not
  counted). A clause
  term expansion hands back unchanged keeps its variable names, so its
  groups bind; a clause a `term_expansion/4` rule builds has none to carry
  (its variables are the rule's, renamed for each expansion), now documented
  in docs/regex.md and docs/term_expansion.md. Pinned by
  `tests/fixtures/regex_named_groups.clausal`,
  `tests/iso_l3/test_l3_regex_named_groups.py` and
  `tests/test_regex.py::TestQualifiedAutoBinding`.

- **Importing `p/1` from one module and `p/2` from another keeps both**
  (2026-10-20). `:- use_module(m1, [p/1]). :- use_module(m2, [p/2]).` (or
  two whole-module `use_module`s, or the seam's two `-import_from`s) kept
  only the later import: a call `p(X)` raised "p takes 2 arguments, but
  this call passes 1". A predicate is named by name and arity, and ISO,
  Scryer and SWI keep both. The importing database had recorded both
  imports (its adopted rows), but a module namespace holds one binding per
  name and the later handle replaced the earlier one, so the call took the
  "other arity" path, which asked only the module's own rows and the
  builtins. `Database.get_dispatch` now also answers from a row the module
  adopted at import, asked of its owner, after its own rows and before the
  builtins. Direct calls and meta-calls (`call/N`, `maplist`) both resolve.
  The same holds when one of the two is a re-export, at any depth of the
  chain: the importer now records a re-exported predicate too, under the
  row of the module that defines it, so an `assertz` there into a dynamic
  predicate is seen through the chain (before, a re-export left no record
  in the importer). A call at an arity neither module exported is still
  refused. Pinned in
  `tests/test_import_same_name_different_arity.py`.

  The same lookup closes a recorded divergence: a META-called imported
  predicate that shares a builtin's name now reaches the import, as a
  compiled call does. After `use_module(library(clpz))`,
  `G = label([X,Y]), call(G)` uses Scryer's `label/1` (leftmost), where it
  reached the engine's first-fail `label/1` because call/N asked the
  builtins before the module's imports
  (`tests/iso_l3/test_l3_s5_clp.py::test_call_label_resolves_to_the_imported_label_as_in_scryer`).

- **A sandboxed module may import the datetime adapter's `date`
  constructor** (2026-10-17). `-import_from(date_time, [date])` was refused
  at load under `CLAUSAL_SANDBOX=1` with `non_export`, at the import and at
  every `date(Y, M, D)` it built, because the sandbox counted only an
  adapter's registered predicates as its exports and `date` is a plain
  term constructor. Domain modules that build dates (MiFID planning,
  Schengen max-stay, GDPR Arts 33-34) could not load. Each adapter row in
  `clausal.sandbox.ADAPTERS` now names its reviewed pure constructors
  (`constructors`; datetime's is `date`, which validates and returns the
  cell `date(Y, M, D)` of its own arguments). They import by name or
  alias, or through `-import_module`, only while the adapter is allowed.
  Narrowing `allow_adapters` after a load revokes them: the bridge check's
  cached verdicts are keyed by the allowed adapters, and `date` refuses to
  run once its adapter is gone. `date` now raises an ISO error for every
  bad call: `domain_error(date, T)` for a non-date, including a year too
  big for a C int (a bare `OverflowError` before), and `type_error(date,
  T)` for the wrong number of components (a bare `TypeError` before). A
  failed `enable()` no longer leaves the adapter set changed. Everything
  else the adapter module binds stays refused, and so
  do the clock readers. A `library(datetime)` facade still exports no
  `date`. The Python-bridge gate applies the same rule in the sandbox, so
  a query's `M:G` or `call/N` into a module that uses `date` is no longer
  refused as `permission_error(import, python_bridge, M)`. Outside the
  sandbox nothing changes.

- **In the sandbox, `op/3` and op directives cannot change the
  process-wide operator table.** `op(700, xfx, zz)` as a goal succeeded
  in a sandboxed query and changed the run-time table that every
  module's `current_op/3` reads and every term writer prints with, for
  every later query in the process; a sandboxed `.pl` or `.clausal` file's
  non-module `:- op`, a module's exported `op(...)`, and a `use_module`
  that installs ops (`library(clpz)` included) changed it too. `op/3` is
  now a refused builtin (`permission_error(access, private_procedure,
  op/3)`, in `clausal.sandbox.DENIED_BUILTINS`, with a backstop in the
  builtin itself). The directives keep their local effect: the op applies
  to the table the file is read with, so the file and a `library(clpz)`
  importer still read as before, but nothing reaches the run-time table.
  The check sits at the one write
  (`iso_l3_directives.DirectiveContext.apply_op`), whatever its caller
  asks, so it fails closed. Provisional ruling 2026-10-16, after the
  `set_prolog_flag` split (local effect kept, process-wide write
  refused). Outside the sandbox nothing changes. `current_op/3` stays
  allowed. Pinned by the four `op` tests in `tests/test_sandbox.py`.

- **A `-shallow` predicate none of whose clauses yields fails instead of
  raising `TypeError`.** With every clause throwing or failing
  (`c3(2) <- throw(z)`, `c4(2) <- False`), the shallow compile emitted a
  plain function, not a generator, and every call -- a head matching no
  clause included -- raised `TypeError: 'NoneType' object is not iterable`.
  It now fails where no clause matches or the matching clause fails, and
  raises the ball where it throws, as Scryer and Trealla do.
- **`call/N` runs a control-construct closure written in the seam.**
  `call(catch(G), C, R)` is catch/3 (ISO 8.15.4), and likewise
  `call(catch(G, C), R)`, `call(findall(X), G, L)` and
  `call(forall(G), A)`. In a seam clause, building the closure `catch(G)`
  raised `existence_error(procedure, catch/1)` before call/N ran, under
  both compile strategies: a special form's name built its cell only at
  one of its own arities. Written with fewer arguments it is now a closure
  cell, and call/N extends it. The full set of names this covers, each
  below its widest arity: catch/1-2, findall/1-3, bagof/1-2, setof/1-2,
  forall/1, catch_error/1, catch_recover/1-2, call_nth/1, count_all/1,
  setup_call_cleanup/1-2, call_cleanup/1, freeze/1, when/1 and eval_/1.
  An extension that is no control construct (`call(catch(G), C)`) is
  still `existence_error(procedure, catch/2)`, as in Scryer and Trealla.
  Clausal Prolog (`.clausal`) files already ran these. **Visible in term
  position:** such a name with fewer arguments now builds its cell instead
  of raising, so `X is eval_(1 + 2)` binds X to the term `eval_(1 + 2)`
  (it raised `existence_error(procedure, eval_/1)`; evaluation needs the
  full `eval_(1 + 2, X)`), and `G is freeze(1)` or `G is when(C)` likewise
  bind the term.
- **`catch/3` protects its Goal only.** A ball thrown by the goals AFTER a
  `catch/3` was caught by it, in both compile strategies: in
  `catch(true, E, Y is E), chk(Y)` the catcher took a ball `chk(Y)` threw
  after `catch/3` had succeeded. ISO 7.8.9 and Scryer let it escape, and now
  it does. The same holds for a goal woken by a binding after the `catch/3`
  (`catch(freeze(X, throw(oops)), _, true), X == 3` raises `oops`); a goal
  woken inside Goal still runs inside the catch. When the continuation fails
  back into Goal, the catch is active again while Goal runs.
- **A goal woken by an inline comparison runs before the next goal, as in
  Scryer.** A CLP(FD) comparison is compiled inline, and it can bind:
  `X == 3` directly, and `X <= 3` once `X >= 3` has narrowed X's domain to
  one value. The goals that binding woke stayed queued past the goals that
  followed. So `freeze(X, Y is 1), X == 3, var(Y)` succeeded, where Scryer
  fails. Inside `count_all/2`, `findall/3` or `\+` the woken goals never ran
  at all. They now run right after the comparison, and after each branch a
  reified `if_/3` test posts, with every answer. **Answer order changes:**
  in `X == 3, member(Z, Zs)` the woken goal's answers now vary slowest,
  where they used to interleave after `member/2`'s. `catch/3` now catches a
  ball thrown by such a woken goal; under the default (trampoline) strategy
  it escaped.
- **`solve/2` and `call/N` refuse to drive a goal on a trail whose attribute
  hooks are running.** A hook that drove a goal on its own trail ran the
  goals the outer unification had queued, and those goals then ran again
  at the outer boundary. Such a call now raises
  `error(permission_error(call, goal, Goal), solve/2)` from `solve`, and
  `error(permission_error(call, goal, F(A1, ..., Ak)), call/N)` with
  N = k + 1 from `call(F, A1, ..., Ak)` (the goal is the atom `F` when
  k = 0). A hook queues what it would run
  (`trail.push_pending`). A driver on a fresh trail is still allowed, but
  its bindings are on its own trail: one it makes to an outer variable and
  keeps survives an undo of the outer trail (see docs/coroutining.md).
- **`replace_subterm/4` rewrites inside a partial list whose holes are
  filled** (`[a, *T]` with `T` bound), as `reified_subterm/2` already
  walked it.
- **A terminal in a `phrase/2,3` body reads one element, not the whole
  rest.** The run-time translation of a terminal list, as in
  `phrase((anything, [X]), S)`, was `append(T, S, S0)`. append/3 turned all
  of S0 into a list at every call, so walking n chars this way copied about
  n²/2 of them, and a text kept each copy alive as long as its choice point
  did. The terminal is now ISO's `S0 = [T|S]` (7.14.2), as in a compiled
  grammar rule, and the rest of a long text or list is a view of it. For
  `phrase((anything, [X]), S)` over 10,000 chars, peak memory went from
  81 MB to 31 MB, the same as for a list. Its time grows with the square of
  the length either way, because backtracking into a deep recursion does.
  The rest such a body leaves of a text is now text, as a compiled
  nonterminal leaves it: `phrase([_, b], "abc", R)` gives `R = "c"`, not the
  Python list `['c']` (the same term: `R == [c]` holds either way).
  append(L1, L2, L3) with L1 and L3 known also reads only L3's first len(L1)
  elements. A long list rest is a view, and a text rest is text when L1 is
  text, else the list of its chars built from a slice.
- **Building text one char at a time takes linear time and memory.** A
  Python `str` cannot grow, so `[a|T]` with `T` a long text, or
  `append("a", T, L)` / `append(T, "a", L)`, copied all of `T` at every step:
  building n chars copied about n²/2. A non-tail-recursive builder also kept
  every copy alive, so at 256,000 chars it ran out of memory. A long text
  built by concatenation is now a rope: an immutable tree of short leaves
  that shares the rest of the text (operator ruling 2026-10-12). Nothing is
  mutated, so backtracking and other branches keep their own text. Reading
  the front of a rope (`[C|Rest]`) does not flatten it. The first reader that
  needs the whole text builds the str once. Python never sees a rope:
  `Var.value`, `clausal.deref`, `to_python` and the library adapters hand out
  a `str`. A text built at both ends in turn fills its leaves the same way,
  and a rope pickles or deep-copies as its `str`, not as its tree. Times are
  unchanged for text under 64 chars; just above 64, `[a|T]` is about 3-5%
  slower, because that is where the rope starts. Building 100,000 chars with
  `rec(N, [a|T])` went from 3.4 s and 5.05 GB peak memory to 1.2 s and
  299 MB. At 256,000 chars the copying engine ran out of memory; it now takes
  10.6 s and 698 MB. Stripping a prefix with
  `append(Prefix, Rest, Text)` now leaves `Rest` as a view rather than a copy.

- **Python-backed library predicates accept the rest of a long list.**
  Matching `[_|Rest]` against a list of 64 or more elements makes `Rest` a
  list view rather than a copy. A view is not a Python `list`, so
  `choice/2`, `json` `generate/2`, `py_csv` `generate/2`, the graphs
  predicates, `sqlite` parameters and the other adapters that test for a
  list raised `type_error(list, ...)` or skipped the argument, but only once
  the list was long enough. The modules under `clausal/modules/` now read
  their arguments through `terms.plain_deref`, which hands a view out as a
  list, or as a str for text (operator ruling 2026-10-12, extending D38).
  The optional `clausal-*` packages under `packages/` do the same
  (operator ruling 2026-10-13): yaml `get/3` with a path of 64 or more
  keys failed, along with the other package adapters that test for a list.

- **`reified_subterm/2` and `replace_subterm/4` see past the 64th element of
  a list.** The rest of a list of 64 or more elements is a list view
  (`SegListView`), and both walks treated it as a leaf. So
  `not reified_subterm(Rest, X)` succeeded when `X` occurred late in a long
  goal list, and the head-fold rewrite rule folded a variable that a later
  goal still read. Both walks now descend a view as a list, and
  `reified_subterm/2` also descends a partial list's known elements.

- **`clausal-acl2`: `thm/1,2` and `event/1,2` no longer succeed on every
  input.** ACL2 8.7's `ld` (with `:ld-error-action :return!`) answers
  `(NIL :EOF state)` when the event is accepted and `(NIL (:STOP-LD n)
  state)` when it is rejected -- the error flag is NIL both ways -- so the
  old test of the flag alone accepted a false `thm`, a non-terminating
  `defun`, a malformed `(defun bad)` and an unprovable `defthm`. They now
  fail, as the docs say. The other `clausal-acl2` fixes:
  `acl2_text/2` raises `syntax_error(acl2_text)` with a message for any text
  that is not exactly one ACL2 object (`")"`, `"(a) (b)"`, `"(a . )"`, an
  unclosed string or `|name|`, an unknown `#` syntax), where it used to
  answer a wrong term or leak a Python index error; a bridge that dies
  mid-session raises `existence_error(acl2_bridge, Where)`, and the next
  call connects again (starting a new ACL2 if the package had started the
  one that died) instead of failing forever; `timeout` bounds connecting
  only, as documented, instead of every read (a slow form used to raise a
  raw `TimeoutError` and leave the connection unusable); an ACL2 the
  package started is stopped with its whole process group, and its socket
  folder removed, when the interpreter exits; `use_acl2/1` refuses an
  unknown option (`domain_error(acl2_option, Name)`) and a value of the
  wrong kind.

## 1.0.0 (2026-10-06)

This is the first release with a public-API promise. Most of the changes
since 0.4.0 finish three moves:

- Terms are plain Python values: an atom is a `str`, a compound is a tuple
  `(functor, *args)` (a "cell"), and a string is the carrier
  `('$chars', text)`. There is no compound class any more.
- A predicate is a row in its module's database, named by a handle. It is
  no longer a Python class.
- The language moves towards ISO Prolog: the ISO builtin names, ISO error
  terms, and `"…"` as a string by default.

### Breaking

- **Clausal Prolog may import a `.seam` module that runs Python only when
  its project allowlists it** (operator ruling 2026-10-04). A `.seam` module
  with `++`, `--`, hosted Python statements, imports, `def`/`class`, Python
  in f-string slots, or an import of a Python module or adapter the engine
  does not ship is a Python bridge (the engine's own py adapters, e.g.
  `date_time`, are trusted in this default mode); a
  `.clausal` file's `use_module` of one is refused at load with
  `permission_error(import, python_bridge, M)` unless the nearest
  `pyproject.toml` above the IMPORTING file lists it in `[tool.clausal]
  python_bridges` (a dotted name or a path, optionally
  `{ module = ..., sha256 = ... }`). A Python-free `.seam` module is still
  importable, and is checked transitively; engine-shipped modules
  (`library(...)` facades, the stdlib) are unaffected, as are `.seam` and
  `.pl` importers. A qualified call `M:G` from Clausal Prolog into a bridge
  loaded elsewhere raises the same error at run time. Migration: add each
  of your own Python-hosting `.seam` modules that `.clausal` files import to
  `python_bridges`, or move its Python out. The detector is public:
  `clausal.python_bridges.python_routes`; the gate decides from the
  compiler's own record of the module (`compiler_record`). Also: an
  underscore-led part of a qualified name in Clausal code
  (`si_area.__class__`) is now a load error in every seam module -- reach
  Python attributes with `++`. See docs/importing_prolog.md, "Python
  bridges".

- **clausal-sklearn: the term constructors are `est`, `dataset`, `fitted`,
  `split`** (no aliases). `Est`, `Dataset`, `Fitted`, `Split` were
  TitleCase, which has no role in Clausal positions. The tags of the terms
  change with them: `('Est', Algo, Params)` is now `('est', Algo, Params)`
  -- the term `est(Algo, Params)` -- and likewise `dataset/2`, `fitted/2`,
  `split/2`; every predicate that builds or reads one (`load_dataset/2`,
  `make_dataset/3`, `load_csv/3`, `split_data/3,4`, `k_fold_split/3`,
  `stratified_split/3`, `fit/3,4`, `fit_transform/4`, `pipeline/2`,
  `pipeline_step/3`, `grid_search/5,6`, `random_search/6`, `make_est/3`,
  `param/3`, `load_fitted/2`, and the rest) uses the new tags. Migration:
  import and write the lowercase names; match `('dataset', X, Y)` (or
  `dataset(X, Y)`) instead of `('Dataset', X, Y)`. See
  `packages/clausal-sklearn/docs/RENAMES.md`.

- **clausal-spacy: document text is a STRING; labels stay atoms** (ruled
  2026-10-04: free-form adapter text is a string `('$chars', s)`; `lemma`
  is ruled an atom). Changed: the `text` and `head_text` of a token dict
  (`token/2,3`, `token_list/2`), `token_text/2`, `head/2`, the `text` of an
  entity dict (`entity/2,3`, `entity_list/2`), the `text`, `root_text` and
  `root_head_text` of a noun-chunk dict (`noun_chunk/2`), `sentence/2` and
  `sentence_list/2`. Unchanged: `lemma/2`, `pos/2`, `tag/2`, `dep/2`,
  `shape/2` (`'Xxxxx'`, `'X.X.'`; ruled an atom the same day), an entity
  `label`, a chunk `root_dep` and model aliases are atoms; dict keys are
  atoms. Migration: compare text with a string
  (`token_text(TOK, "Apple")`) and labels with atoms (`pos(TOK, 'PROPN')`).

- **clausal-opencv: `haar_cascade_path/2` answers the PATH as a STRING**
  (ruled 2026-10-04: a path is free-form adapter text, a string
  `('$chars', p)`). Changed: `haar_cascade_path/2`'s PATH. Unchanged: the
  NAME is a key -- given, an atom or a string; enumerated, an atom; and
  `make_cascade_classifier/2` takes the string path as it took the atom.
  A bound PATH (check mode, or looking the name up by path) now matches
  by its text, an atom or a string; it matched only the very object the
  registry had handed out. The shared fact table (`_helpers._fact_table_2`)
  matches every TEXT fact value this way; class and function values are
  still matched by identity.
  Migration: compare a path with a string, or pass it straight on.

- **clausal-scipy: the `scipy_constants` CONSTANTS are lower_snake_case,
  prefixed `scipy_`** (no aliases). `SpeedOfLight`, `PlanckConstant`,
  `ReducedPlanckConstant`, `GravitationalConstant`, `AvogadroConstant`,
  `BoltzmannConstant`, `ElementaryCharge`, `ElectronMass`, `ProtonMass`,
  `ElectronVolt`, `StandardAtmosphere`, `Pi`, `Kilo`, `Mega` and `Giga`
  were TitleCase, which reads as a logic variable; `-import_from` exempts a
  TitleCase name from its variable check, so nothing caught them. They are
  now `scipy_speed_of_light`, ..., `scipy_pi`, `scipy_kilo`, `scipy_mega`,
  `scipy_giga`. The prefix keeps them apart from the engine's exact
  `py.units` constants (`speed_of_light`, `kilo`, ...) and the arithmetic
  `pi`. Values are unchanged. Migration: import and write the new names
  (`packages/clausal-scipy/docs/RENAMES.md` has the table).

- **clausal-scipy: `root_scalar`'s `flag` is a STRING** (ruled
  2026-10-04: SciPy's status message is free-form text, like an
  optimizer's `message`). The result dict of `root_scalar/2,3,4,5` holds
  `flag` as `('$chars', s)` (`"converged"`), so `result_get(R, 'flag', F)`
  and `++R["flag"]` both answer the string. Unchanged: `root`,
  `iterations`, `function_calls` and the boolean `converged`. Migration:
  compare the flag with a string (`F == "converged"`), or test
  `converged`.

- **clausal-scipy: units and messages are STRINGS; constant names stay
  atoms** (ruled 2026-10-04: free-form adapter text is a string
  `('$chars', s)`; a CODATA name is the key `lookup/4` takes). Changed:
  `scipy_constants` `unit/2` and the UNIT of `lookup/4` (`"m s^-1"`;
  `""` for a dimensionless constant); `scipy_integrate` `quad_vec/4` and
  `solve_initial_value_problem/4,5,6`, whose result dict's `message` is a
  string (so is `result_get(R, 'message', M)`); `scipy_optimize`
  `result_get/3` on the `message` field (a string, a list of strings for
  `basin_hopping`; the `OptimizeResult` itself is SciPy's, so
  `++R["message"]` still answers an atom). Unchanged: `find/2` and `all_names/1` answer the names
  as atoms; `value/2`, `precision/2` and every numeric field; the
  `infodict` of `quad/4` and `ode_integrate` (SciPy's own dict, passed
  through as it comes). Migration: compare a unit or message with a string.

- **clausal-yaml: string VALUES and written documents are STRINGS; keys
  stay atoms** (ruled 2026-10-04: free-form adapter text is a string
  `('$chars', s)`, strings spec 9.4; a mapping key is a name). Changed:
  `read/2`, `read_all/2`, `read_file/2` (every string scalar VALUE, at any
  depth: `name: alice` reads as a dict with the atom key `name` and the
  string value `"alice"`), `write/2` and `write_all/2` (the YAML document).
  A bound result is compared as a term: `read("hello", hello)` now fails,
  `read("hello", "hello")` holds. Unchanged: mapping keys are atoms;
  `get/3` hands back what the data holds (so a value of data read by
  `read/2` is a string, and a dict built with `++` keeps its atoms); the
  `++` escape. Migration: compare values with strings
  (`get(D, "name", "alice")`).

- **clausal-sympy: printed forms are STRINGS, not atoms** (ruled
  2026-10-04: an adapter is its own entry point, and free-form text it hands
  back is a string `('$chars', s)`, strings spec 9.4). Changed:
  `sym_str/2`, `latex/2`, `pretty/2`, `math_ml/2`, and `sympy_term/2`'s
  answer for a SymPy object with no term form (its printed form, e.g.
  `"Eq(a, 1)"`). `sym_str(42, S)` binds `S = "42"`; a bound result is
  compared as a term, so `sym_str(42, '42')` now fails. Unchanged: the
  names `free_vars/2` lists and the constants `pi`/`e`/`inf` are atoms; the
  `++` escape (`S is ++str(E)`) still answers an atom; `sym/2` and the
  expression converter read a string as the Symbol an atom names, so a
  printed fallback round-trips as before. Also fixed: `math_ml/2` raised
  `AttributeError` (it reached the printer function, not its module).
  Migration: compare with a string (`S == "42"`).

- **Symbolic names an adapter hands back are ATOMS, not text** ("atom
  out, text in": the Python-boundary spec of 2026-09-21, ruled for adapter
  results 2026-10-04). Changed: `py.os` `platform/1` (`linux`),
  `py.logging` `get_level/2` (`warning`: LOWERCASE, the spelling
  `set_level/2` takes, custom level names too -- `trace` for Python's
  `TRACE`; a bound level is read in either case; an unnamed `"Level 15"`
  stays text), `py.sqlite` `current_connection/1` aliases;
  clausal-jax `device_platform/2` (`cpu`), `device/2`, `mesh_axis_names/2`
  (now a LIST of atoms -- it was JAX's tuple, i.e. the cell `x(y)` or the
  reserved `('x',)`), `partition_spec/2` backward (axis names as atoms, a
  multi-axis entry as a list); clausal-torch `device/2`; clausal-opencv
  `fourcc/2` backward. A bound argument in check mode still accepts the
  text spelling, and inputs accept text and atoms as before. Free-form
  strings (paths, contents, printed representations such as `keystr/2`)
  stay text. Adapters tag such a result with `clausal.modules.py.symbol`;
  `text_result` turns the tag into the plain interned `str` and
  `unify_result` accepts the text spelling too. Migration: compare with
  the atom (`P == cpu`, `LEVEL == debug`) instead of a string or an
  `atom_chars/2` workaround.

- **`X is mod.pred(Args)` with `mod.pred` a predicate adapter raises
  `type_error(evaluable, Name/N)`** (ruled 2026-10-04). A qualified name in
  `X is T` that names a `ModulePredicate` (or another non-callable
  `_get_dispatch` adapter) used to bind the compound `('mod.pred', Args)`
  silently, so `T is torch.tensor([1, 2])` bound a term, not a tensor. It
  now raises `error(type_error(evaluable, Name/N), (is)/2)` when the call
  IS one side of `is` (either side; also when the `is` goal is built as a
  term and run by `call/1`), or stands in an ARITHMETIC position of a side
  -- an operand of `+ - * / // % **` or unary `-`, an argument of an
  evaluable function such as `abs/1`, at any depth (`X is 1 +
  torch.tensor_sum(L)`); the comparisons `== != < <= > >=` and the test of
  `if_/3` check their sides the same way, with their own indicator as the
  context (`(<)/2`). A call in a list, tuple or data/goal term (`X is
  [torch.tensor(L)]`, `G is f(m.p(A))`) still builds its term;
  Name is the functor the cell would have carried, as `eval_` and `'is'`
  (which already raised) name it. Unchanged: a qualified Python callable
  (`X is math.sqrt(16)`, a class), a qualified program predicate or data
  functor, and the bare imported spelling that builds a goal cell (`G is
  match(P, S)`). Migration: call the predicate as a goal (`tensor([1, 2],
  T)`).

- **Clausal Prolog may not reach a `.pl` module at run time either**
  (the dialect gate, routes 2-7 of the 2026-10-01 one-way ruling; route 1,
  the import, landed earlier). From a `.clausal` clause, a qualified goal
  `M:G` -- written in the clause, or built at run time and run by
  `call/N`, `maplist/N`, `findall/3`, a body term -- `assertz/asserta/
  retract/retractall(M:C)`, `clause(M:H, B)` and `phrase(M:NT, L)` whose
  module `M` (the innermost) is a `.pl` module raise
  `error(permission_error(access, prolog_module, M), Context)`, the term
  route 1 raises; a Python module `M` raises `permission_error(access,
  python_module, M)`. **Strict for closures too:** a `.pl` caller's
  closure handed to a Clausal Prolog `-meta_predicate` arrives as
  `pl_module:G` and is refused when the Clausal Prolog code runs it -- the
  one place the rule bites the allowed direction. `.pl` and `.seam`
  callers are unaffected (`.seam` is the Python boundary), and so is
  Python-side `solve()`. A run-time `M:G` from Clausal Prolog into a `.pl`
  module some other code loaded used to run.
- **Input text an adapter cannot read raises `syntax_error(Kind)`**
  (ruled 2026-10-02) instead of failing the goal or raising a
  `domain_error`. Text that does not PARSE -- `py.json` `parse/2,3` and
  `read_file/2` (`syntax_error(invalid_json)`; a file that is not UTF-8
  `syntax_error(invalid_data)`; both were `domain_error(json_text, S)` /
  `domain_error(json_file, P)`), `py.datetime` `datetime_string/3`,
  `datetime_string_iso/2` (`invalid_datetime`) and `date_string_iso/2`
  (`invalid_date`; were `domain_error(datetime_text | iso_datetime |
  iso_date, S)`), `py.url` `parse/2` and the `py.http` predicates on a URL
  that does not parse (an unclosed IPv6 bracket, a port that is not a
  number: `invalid_url`; was `domain_error(url, U)`), `py.uuid`
  `uuid_str/2`, `uuid_hex/2`, `uuid_urn/2` (`invalid_uuid`; was
  `domain_error(uuid_text | uuid_hex | uuid_urn, S)`). Text that parses but
  names no value -- a 30th of February, a month 13, a port of 99999 --
  keeps its `domain_error`. `py.http`: a response
  body that is not UTF-8 is `error(syntax_error(invalid_data), Name/Arity)`
  -- Scryer's term for bytes that are not UTF-8 on a text stream -- in
  `get/2,3`, `post/3,4`, `json_get/2`, `json_post/3` and `request/3`
  (whatever the status: `request/3` used to read an undecodable error body
  as `""`); a body `json_get/2` or `json_post/3` cannot parse is
  `syntax_error(invalid_json)`. An error status still comes first in the
  body-only predicates. A failed read of an error body now raises the
  network error in `request/3` (it read as `""`). The `clausal-yaml`
  package: text that is not YAML (`Read/2`, `ReadAll/2`, `ReadFile/2`) is
  `syntax_error(invalid_yaml)`; a file-system failure in `ReadFile/2` and
  `WriteFile/2` goes through the shared ISO mapping, as in `py.files`
  (`existence_error(source_sink, Path)`, `permission_error(open,
  source_sink, Path)`, ...); an object YAML cannot represent (`write/2`,
  `WriteAll/2`, `WriteFile/2`) is `type_error(yaml_term, Culprit)`, as in
  `py.json`. A YAML file that is not UTF-8 is
  `syntax_error(invalid_data)`. `WriteFile/2` serialises before it opens
  the file, so a bad term leaves no file. A path must be text, as in
  `py.json` (`instantiation_error` / `type_error(text, P)`; it was `str()`
  of the term), and files are read and written as UTF-8. The package's
  predicates are renamed to lower_snake_case, with no aliases (a TitleCase
  name no longer loads): `Read/2` -> `read/2`, `ReadAll/2` -> `read_all/2`,
  `ReadFile/2` -> `read_file/2`, `WriteAll/2` -> `write_all/2`,
  `WriteFile/2` -> `write_file/2`, `Get/3` -> `get/3`. `read/2` and
  `read_all/2` take text (`instantiation_error` / `type_error(text, X)`
  otherwise; a string was parsed as its Python repr), and `get/3` matches a
  string key written in source.
- **The `clausal-scipy`, `clausal-sklearn`, `clausal-sympy` and `clausal-spacy`
  optional packages rename their TitleCase predicates to lower_snake_case**
  (e.g. `Simplify` -> `simplify`, `KMeans` -> `k_means`, `Erf` -> `erf`).
  These names were registered from Python (`ModulePredicate("Name")` /
  `_pred("Name", ...)` / `_pred_bidir("Name", ...)` / `X._register(...)`),
  so the engine's TitleCase lint never saw them at load time, and Clausal
  code could not call them by name -- a TitleCase name in functor position
  is a load-time error. Acronyms collapse to one lowercase word (`FFT` ->
  `fft`, `SVD` -> `svd`). `sympy.Inf` (arity 1) is removed outright (ruled
  2026-10-02): the module's existing `inf` value (`= sympy.oo`) already
  covers it, and the predicate just unified a result with the same value.
  `sympy.ToSympy` / `sympy.FromSympy` are MERGED into one relation,
  **`sympy_term(Sympy, Term)`** (ruled 2026-10-02; neither old name
  survives and there is no alias): an ISO-`atom_codes/2`-style mode
  switch on which argument is bound, with `instantiation_error` /
  `type_error(sympy_expression, _)` / `type_error(clausal_term, _)` for
  the ill-moded and conversion-failure cases (replacing what used to be
  a silent failure). It is not a true bijection -- SymPy canonicalises on
  construction (`X+X` -> `2*X`), so `Term -> Sympy -> Term` returns an
  equivalent term, not necessarily the same one -- but a Clausal variable
  DOES round-trip exactly across two separate calls, and two distinct
  variables never collapse onto one SymPy symbol; see `docs/sympy.md`.
  Full per-package rename tables are in each package's `docs/RENAMES.md`.

- **A file-system or network failure in a library adapter raises an ISO
  error** (ruled 2026-10-02) instead of failing the goal. The model is ISO
  `open/4` (8.11.5.3 j, k): a path that does not exist (or goes through a
  file) is `error(existence_error(source_sink, Path), Name/Arity)`; a path
  that exists but may not be used -- no permission, a read-only file
  system, a directory where a file is needed (EISDIR) or an existing file
  where a directory is needed (ENOTDIR), a name already taken (EEXIST), a
  directory not empty -- is `permission_error(Action, source_sink, Path)`,
  `Action` being `open` to read, write or list, `modify` to delete or
  rename, `create` to make a directory or temporary file. Too many open
  files is `resource_error(file_descriptors)` (Scryer's term), a full disk
  `resource_error(disk_space)`; any other errno `system_error(E)`, E its
  lower-case symbolic name (`exdev`). Covered: `py.files` `directory_files/2`,
  `directory_entries/2`, `file_size/2`, `file_modification_time/2`,
  `delete_file/1`, `delete_directory/1`, `rename_file/2`, `copy_file/2`,
  `make_directory/1` (an existing path: `permission_error(create, ...)`),
  `make_directory_path/1`, `read_file_to_string/2`, `write_string_to_file/2`,
  `append_string_to_file/2`, `temp_file/1`, `temp_directory/1`; `py.os`
  `change_directory/1`; `py.csv` and `py.json` `read_file/2`,
  `read_records/2`, `write_file/2`; `py.logging` `file_handler/2` and
  `py.sqlite` `connect/2` (both escaped as a raw Python error);
  `reified_file_item/2` on a directory or an unreadable file (a raw Python
  error; a missing file was already `existence_error`). ISO has no network
  error, and Scryer's `socket_client_open/3` and `http_open/3` fail on
  everything but NotFound (`existence_error(source_sink, Host)`) and
  PermissionDenied (`permission_error(open, source_sink, Host)`), so those
  two terms are Scryer's and the rest the engine's own: in `py.tcp`
  (`connect/3`, `listen/3`, `accept/2`, `send/2`, `receive/2,3`) and
  `py.http` (`get/2,3`, `post/3,4`, `request/3`, `json_get/2`,
  `json_post/3`) a host that does not resolve is
  `existence_error(source_sink, Host)` (the URL in `py.http`), another DNS
  failure `system_error(host_lookup_failed)`, a refused, reset or aborted
  connection `system_error(connection_refused | connection_reset |
  connection_aborted)`, `system_error(broken_pipe)`,
  `system_error(host_unreachable | network_unreachable)`, a port in use
  `system_error(address_in_use)`, a timeout `resource_error(timeout)`, a
  TLS failure `system_error(tls_failure)`, a malformed HTTP response
  `system_error(http_protocol_error)`. An HTTP error status raises in the
  predicates that answer a body alone (`get`, `post`, `json_get`,
  `json_post`): 404 and 410 are `existence_error(source_sink, Url)`, 401,
  403 and 407 `permission_error(open, source_sink, Url)`, any other status
  `system_error(http_status(S))`; `request/3` still answers the status as a
  value, as Scryer's `http_open/3` does. In `py.process` a program that does
  not exist is `existence_error(source_sink, Program)`, one that may not be
  executed `permission_error(create, process, Program)` (Scryer's
  `process_create/3` term), a missing `cwd` `existence_error(source_sink,
  Cwd)`; an exit status stays a value (`shell/2`, `process_create/3,4`), and
  `shell/1`, `shell_output/2,3` still fail on a nonzero one. A
  `process_create/4` timeout now SUCCEEDS with `exit_code` the atom
  `timeout` (Scryer's `process_wait/3` status) where it failed. Unchanged,
  because their failure is the answer: `file_exists/1`,
  `directory_exists/1`, `path_exists/1` (now `false` too for a path the
  process may not look at, where an EACCES escaped as a raw Python error),
  `environment_variable/2` for an unset name, `receive/2,3` at end of
  stream, `close/1`. The shared mapping is `raise_os_error` /
  `os_error_term` in `clausal.modules.py`. Wrap a call in `catch/3` where a
  caller wants the old failure.
- **A library adapter given a right-typed value it rejects raises
  `domain_error`** (ruled 2026-10-02) instead of failing the goal with a
  diagnostic note: `error(domain_error(Domain, Culprit), Name/Arity)`, the
  culprit being the term as written, the domain ISO's name where ISO has one
  (`not_less_than_zero`) and the adapter's own otherwise. In `py.*`:
  `hash/3`, `hash_bytes/3`, `sign/4`, `verify/4` with an unknown algorithm
  or `shake_*` → `domain_error(hash_algorithm, A)`; `derive/4,5` with
  iterations or key length <= 0 → `domain_error(positive_integer, N)`;
  (`py.json` malformed text: see the `syntax_error` entry above);
  `time/4` hour 25 → `domain_error(time, time(25, 0, 0))`, `datetime/7`
  month 13 or day 32 → `domain_error(datetime, datetime(...))`,
  `timedelta/3` past ±999999999 days → `domain_error(timedelta, ...)`;
  `ordinal/2` outside 1..3652059 → `domain_error(ordinal, N)`;
  `datetime_string/3` on text that parses but names no datetime →
  `domain_error(datetime_text, S)`, a bad format →
  `domain_error(datetime_format, F)`; `datetime_string_iso/2`,
  `date_string_iso/2` on such text → `domain_error(iso_datetime, S)`,
  `domain_error(iso_date, S)` (text that does not parse:
  `syntax_error`, above); `timestamp/2` out of range or NaN →
  `domain_error(timestamp, X)`; `py.http` `get`, `post`, `request`,
  `json_get`, `json_post` with a URL urllib cannot use (no or unknown
  scheme, no host) → `domain_error(url, U)`, and
  `request/3` with no `url` key → `domain_error(http_request_options,
  Opts)`, a negative timeout → `domain_error(not_less_than_zero, T)`, a
  non-number timeout or non-dict headers → `type_error` (both were ignored);
  `py.url` `parse/2` with a port out of range → `domain_error(url, U)`;
  `uuid_bytes/2`, `uuid_int/2` → `domain_error(uuid_bytes | uuid_int, X)`
  (`uuid_str/2`, `uuid_hex/2`, `uuid_urn/2` on text that is not a UUID:
  `syntax_error`, above); `generate_records/3`
  with a record key the headers lack → `domain_error(csv_record, R)`;
  `sample/3` with a negative size → `domain_error(not_less_than_zero, N)`;
  `maybe/1` outside 0..1 → `domain_error(probability, P)`.
  A plain date mixed with a datetime in `date_max/3`, `date_min/3`,
  `date_diff/3`, `days_between/3`, `date_between/3` is
  `type_error(date, DT)` / `type_error(datetime, D)` on the second argument
  (the first fixes the type; no value of the other type answers); a naive
  mixed with an aware datetime is `domain_error(naive_datetime, DT)` /
  `domain_error(aware_datetime, DT)`. `date_add/3`, `date_sub/3` past years
  1..9999 raise `representation_error(date)`. JSON generation
  (`generate/2`, `pretty_generate/2`, `write_file/2`, `json_post/3`) writes
  a decimal as its exact digits (`0.10` stays `0.10`) and an integral
  rational as its integer -- both used to fail; bytes, a non-integral
  rational or a NaN/infinite decimal is `type_error(json_term, X)` (as a
  compound already was) and a nested unbound variable is
  `instantiation_error`; `write_file/2` (JSON and CSV) checks before it opens
  the file, so a bad term leaves no truncated file. CSV `generate/2`,
  `write_file/2` with an unbound cell and `set_seed/1` with an unbound seed
  are `instantiation_error`, as is `generate_records/3` with an unbound
  record value (it wrote the variable's name); `set_seed/1` with a seed
  that is not a number, text or bytes is `type_error(number, S)`.
  The non-`py` adapters follow the same rules: `graphs` (every predicate
  taking an edge list: an unbound or non-list Edges, an unbound node, start
  or end, and `path_cost/3`'s path; `shortest_path/4` with a negative weight
  is `domain_error(not_less_than_zero, W)`), `currency` (`money/3`,
  `money_precise/3`, `currency_scale/2`, `currency_symbol/2`,
  `currency_start/2`, `currency_end/2`, `currency_code/2` forward,
  `money_round/3`, `money_str/3`, `money_format/4`: `type_error(currency |
  quantity | text, X)`, `domain_error(money | rounding_mode | money_style,
  X)`), `units` (`strip_units/2`, `dimension_of/2`: a bare number is a
  dimensionless quantity -- `dimension_of(42, D)` gives `D = {}` and
  `strip_units(42, V)` gives `V = 42`, where both used to fail -- and
  anything else that is not a quantity is `type_error(quantity, X)`;
  `make_quantity/3`) and
  `reflection` (`reified_item/2`, `reified_clause/2`,
  `reified_file_item/2`: `type_error(text, S)`; a missing file is
  `existence_error(source_sink, Path)`).
  Still a plain failure, because it is a legitimate "no": an empty range,
  a sample larger than its list, no path in a graph, an unknown currency code in
  `currency_code(-C, +Code)`. The diagnostic-note machinery
  (`note_mismatch`, `note_rejected_call`, `collect_type_mismatch_notes`,
  `value_is_ground` in `clausal.modules.py`) is removed: nothing fails
  silently for it to explain. Wrap a call in `catch/3` where a caller wants
  the old failure.
- **A `py.*` wrapper given an argument of the wrong type raises** (ruled
  2026-10-02) instead of failing the goal. `date_add(90, TD, R)` is
  `error(type_error(date, 90), date_add/3)`, `sleep(abc)` is
  `type_error(number, abc)`, a non-text path, URL or command is
  `type_error(text, Culprit)`, and an unbound input the call needs (both
  arguments of a bidirectional conversion, `date_add(D, TD, R)` with `TD`
  unbound, `read_file(P, T)` with `P` unbound) is `instantiation_error`.
  Type names are ISO's where ISO has one (`integer`, `number`, `list`) and
  the wrapper's own otherwise (`text`, `date`, `datetime`, `time`,
  `timedelta`, `uuid`, `dict`, `socket`). This covers every wrapper in
  `clausal.modules.py` (`csv`, `datetime`, `files`, `hash`, `hmac`, `http`,
  `json`, `os`, `pbkdf2`, `process`, `random`, `re`, `tcp`, `url`, `uuid`):
  the shared `expect_type`/`require_text` checks raise, and the wrappers'
  own `is_var -> fail` and `int()`/`float()`-coercion paths go through
  them. Also: a bool is no longer accepted as an integer or a number
  (`true` is an atom); `integer_between/3` no longer truncates a float or
  parses an atom spelled as a digit; `time/4` and `datetime/7` with a float
  component raise `type_error(integer, F)` as `date/3` already did;
  `http:post/3,4` with non-text data raises instead of sending a body-less
  POST; `uuid_v3/3`, `uuid_v5/3` with an unknown namespace alias raise
  `domain_error(uuid_namespace, Ns)`; `timedelta/3` accepts a rational or
  decimal day count (as its float) instead of refusing it. A right-typed
  value the library rejects raises too: see the next entry. Wrap the call
  in `catch/3` where a caller wants the old failure.
- **`.clausal` is now Clausal Prolog; seam source is `.seam`** (the
  extension flip). A `.clausal` file is read as cut-free, ISO-like Prolog
  by the native front end, whatever `CLAUSAL_PL_FRONTEND` says: `!`,
  `->` and `*->` are refused, a module file must end with
  `:- end_module(Name).`, and it may not import a `.pl` module. Seam
  (Python-syntax) source must be named `.seam`; a seam file left as
  `.clausal` now fails to load with a Prolog syntax error. Every seam file
  in this repository (stdlib, examples, rewrite rules, tests, packages) is
  renamed. In one directory `name.seam` beats `name.clausal`, which beats
  `name.pl`, for any importer. `clausal-fmt` and `clausal-rewrite` take
  `.seam` and refuse `.clausal`. The test runner, the doc checks and the
  diagnostics follow; its messages read ".seam, .clausal or .pl".
  **Migrate:** `git mv name.clausal name.seam` for each seam file (MOVE,
  never copy: a stale `name.clausal` beside `name.seam` is now a different,
  Prolog, module), and update any glob or path that names `*.clausal`.
  Bytecode caches need no action (a `.clausal` file has its own cache key).

- **The seam's `if_/3` requires a reifiable condition** (ruled
  2026-10-01), as Scryer's library(reif) does and as the native `.pl` front
  end already did. The condition is a reified comparison (`X is Y`,
  `X is not Y`, `==`, `!=`, `<`, `<=`, `>`, `>=`), a conjunction or
  disjunction of them, or a closure called with the truth value appended:
  `if_(memberd_t(X, Es), ...)` runs `memberd_t(X, Es, T)`,
  `must_be(boolean, T)` and branches on `T`. Every way the closure answers
  is a solution, so `if_(memberd_t(X, [a, b]), R is yes, R is no)` gives
  `a-yes`, `b-yes` and `dif`-constrained `X` with `no`, as Scryer does. A
  plain goal as the condition (`if_(atom(X), ...)`, `if_(p(X), ...)` with no
  `p/2`, `not G`, `X in L`, `once(G)`, `True`) is now a load-time
  `SyntaxError` (`NonReifiableConditionError`) naming the predicate and line
  and the reified form to write. It used to run as a soft cut (every
  solution of the condition, the else branch only when there were none),
  which is not monotone; that lowering, and its tabled-NAF variant, are
  removed. In a DCG or EDCG body the condition must be a `{Goal}` block (a
  terminal, non-terminal or accumulator push as the condition is refused).
  A unification with a partial list (`if_(X is [a, *T], ...)`, and a `.pl`
  `if_(X = [a|T], ...)`) is reif's `=/3` and answers as Scryer does (`y`
  and `n` for an unbound or `[a, b]` `X`).
  To migrate a semidet plain goal G, write
  `(G, Then) or (not G, Else)`, or define the reified `p_t/2`. call/1 of an
  `if_` term follows the same rule.
- **An unknown `library(X)` is refused by the translator `.pl` front end
  too** (ruled 2026-10-01), with the native front end's error:
  `library(X) is not a library the native front end knows (built in: ...;
  mapped: ...; facades: ...)`, a load-time `SyntaxError` naming the line.
  The translator used to read an unknown library name as a module of that
  name, so `library(os)`, `library(math)`, `library(random)` or
  `library(time)` silently imported Python's standard-library module, and
  a list naming only engine builtins (`library(charsio), [atom_chars/2]`)
  was dropped as a no-op. Known libraries -- built in, mapped
  (`clpz`, `clpb`, ...), the `library(...)` facades and `py_*` -- are
  unchanged.

- **A cut inside a meta-called body is refused, never run as `true`.**
  Clausal has no cut. A clause body cannot spell `!`, but a goal built at
  run time could carry one into `call/N`, and `call/1` ran it as `true`:
  `call((p(X), !))` gave every `p` answer where ISO and Scryer give the
  first. The same happened in `findall`, `forall`, `\+`, `once`, `catch`
  and `aggregate_all` bodies, which all reach their goals through `call/1`.
  A `!` that is a leaf inside a body term now raises
  `error(existence_error(procedure, !/0), !/0)`. This is the error `->` and
  `*->` already raise at run time, and the one an ISO system gives for a
  construct it does not provide. The refused placements include `(G, !)`,
  `(!, G)`, `(G ; !)`, `\+ (G, !)` and `findall(X, (p(X), !), L)`. The
  whole body is refused before it runs. Inside a `phrase/2,3` body, `!` is
  now read as ISO's `!, S0 = S` and gets the same refusal. It used to be
  called as the nonterminal `!/2`.

  A cut that is the WHOLE goal of a call is unchanged: `call(!)`, `\+ !`,
  `findall(X, !, L)`, and `call(V)` with `V` bound to `!` all still run it
  as `true`. ISO 7.8.3 makes such a cut local to the call, so it has
  nothing to cut and `true` is the ISO answer.
- **`assertz/1` and `asserta/1` refuse a control construct as a clause
  head**, as ISO 8.9.1.3 and Scryer do. The error is
  `permission_error(modify, static_procedure, PI)`: `assertz(!)` is `!/0`
  and `assertz((a, b))` is `','/2`. `assertz(!)` used to store a fact `!/0`,
  and a later `solve("!")` then succeeded through that fact. `retract/1`
  already refused these heads.

- **Calling a qualified goal whose module argument is unbound or not an
  atom raises Scryer's error** (ruled 2026-10-01). `call(7:foo)` is
  `error(type_error(atom, 7), call/0)` and `call(_:foo)` is
  `error(instantiation_error, call/0)`; both raised
  `existence_error(module, …)`. The context is `call/N` with N = the goal's
  arity plus call/N's extras, as Scryer reports it (`call(7:foo, x)` is
  `call/1`). With an unbound or non-callable goal the whole term is refused:
  `call(7:_)` is `type_error(callable, 7:_)` at `call/1`, and
  `phrase(7:g, L)` is `type_error(callable, 7:g(L, []))` at `call/1`. This
  holds for call/N, findall/3, `\+`, phrase/2,3, `solve`, seam `':'`, and a
  body goal: the native `.pl` front end no longer refuses `M:foo` /
  `7:foo` in a body at load, it calls the term at run time. Asserting into,
  or looking up clauses in, `M:`, a missing OUTER atom module
  (`nosuchmod:m2:G`) and `module=` arguments keep `existence_error(module,
  …)`.
- **Importing an unexported `.pl` predicate in Clausal code is an error**
  (ruled 2026-10-01). A seam `-import_from(m, [p])` (also `[p/N]` and
  `[alias(p, q)]`) or a `.pl` `:- use_module(m, [p/N])` naming a predicate
  that the `.pl` module `m` defines but does not export raises
  `ImportError` with `permission_error(access, private_procedure, p/N)` at
  load time, under both front ends; it silently imported the predicate.
  A `.pl` file with no `module/2` directive exports everything. Scryer
  accepts such a `use_module` silently and imports nothing (the call then
  raises `existence_error(procedure, p/N)`); the error term is provisional.
- **In Python code, `from plmod import name` is `getattr`** (ruled
  2026-10-01: in Python code, Python semantics apply). For an unbound
  atom-shaped name of a module loaded from `.pl` it now gives the atom,
  like `plmod.name`; it raised `ImportError`. A real submodule still
  imports (`from pkg import sub`); an atom-shaped name that is no
  submodule gives the atom (`from pkg import nosuchsub` is `'nosuchsub'`).
  In Clausal code the statement keeps the seam `-import_from` rules.

- **Attribute access on a `.pl` module answers an unbound data name with
  its atom** (ruled 2026-10-01, extending the `.pl` data-import ruling).
  `getattr(mod, 'employment')` / `mod.employment` on a module loaded from
  `.pl` (either front end, a package's `__init__.pl` included), for a name
  the module neither defines as a predicate (any arity) nor binds, is the
  atom `'employment'`; it raised `AttributeError`. Only an atom-shaped name
  is answered (`iso_l3_directives._is_declarable`: a lowercase identifier,
  no keyword, no reserved name), so dunder, private, TitleCase and
  non-identifier names still raise, and an unimported submodule of a `.pl`
  package is not data. `from mod import name`, the engine's own probes and
  `.clausal`/`.seam`/Python modules are unchanged. A near miss of a
  predicate warns once per module and name
  (`ClausalImportedDataNameWarning`). **`getattr`/`hasattr` on a `.pl`
  module no longer signals absence; use `clausal.has_predicate` /
  `clausal.defines_predicate` / `clausal.module_binds`.** A PEP 562 `__getattr__`
  (`pl_data_imports.install_attribute_fallback`) installed when the module
  has loaded.
- **Calling into a module that does not exist is
  `existence_error(procedure, Name/Arity)`** (ruled 2026-09-30; Scryer's
  form). `call(nosuchmod:mp(_))` in `.pl`, `call(':'(nosuchmod, mp(X)))`
  and `':'('nosuchmod', mp(X))` in seam, `solve((":", "nosuchmod", G), m)`
  and `findall`/`call/N`/`phrase` over them raise
  `error(existence_error(procedure, mp/1), mp/1)`; call/N counts its extra
  arguments (`call(nosuchmod:mp, X)` is `mp/1`; `phrase(nosuchmod:g, L)`
  is `g/2`). They raised
  `error(existence_error(module, 'nosuchmod'), call/1)`. The change is in
  the one resolver of qualified goals (`cells.resolve_qualified_goal_cell`),
  for its calling callers only; a non-atom designator (`7:G`), an unbound
  or non-callable goal, a control construct, a missing OUTER module of
  `m1:m2:G`, and `assertz`/`retract`/`clause` into `nosuchmod:` keep
  `existence_error(module, ...)`, as does `end_module/1`'s mismatch error.

- **An unterminated `/*` block comment is a syntax error** (ruled
  2026-09-30; ISO, as Scryer's `syntax_error(incomplete_reduction)`). Both
  toklex lexers used to end an unclosed comment silently at end of input,
  so everything after the `/*` vanished without a trace. Now the lexer
  emits an `unterminated` error token from the outermost opener: the
  reader returns a `resumable=False` `SyntaxIssue` after the items before
  it, `tokenize()` raises `TokenizeError` at the opener, and a `.pl` file
  ending in one fails to load under either front end (the native loader
  names the opener's line).
- **Block comments in `.pl` source do not nest** (ISO, as Scryer). Both
  `.pl` front ends read with `nested_comments=False`
  (`prolog_tokenizer.PL_SOURCE_NESTED_COMMENTS`): `/*` closes at the first
  `*/`, and only end of input before any `*/` is the unterminated error.
  `/* outer /* inner */` followed by clauses now loads, and
  `/* outer /* inner */ still */` is a syntax error (` still */` is code).
  Both used to go the other way. `PrologReader`, `read_module()`,
  `tokenize()` and `parse()` keep a `nested_comments` parameter; their
  default (nesting on) is unchanged.

- **`arg/3` with an unbound `N` raises `instantiation_error`** (ISO 8.5.2.3,
  as Scryer). It used to enumerate the `(N, Arg)` pairs, SWI's extension.
- **The clpz `#` family refuses a non-arithmetic operand.** `'#='`, `'#\='`,
  `'#<'`, `'#>'`, `'#=<'` and `'#>='` raise clpz's
  `domain_error(clpz_expression, Culprit)` for an atom, a string, a list, a
  compound that is not evaluable, or a Python `bool` anywhere in an operand
  (Scryer's clpz treats the atom `true` the same). A ground one used to fail
  (`'#='(1, foo)`), succeed (`'#\='(1, foo)`), raise
  `type_error(orderable, foo)` (`'#<'`), or count a bool as 0/1. Floats are
  unchanged. Infix `==` is unchanged.
- **`number_chars/2` and `number_codes/2` read their text as Scryer does**
  (ISO 8.16.7) and raise `syntax_error(unexpected_end_of_file)` or
  `syntax_error(unexpected_char)` for text that is not a number. They used to
  parse it with Python's `int()`/`float()` and fail, accepting `"1 "`,
  `"+1"`, `"1e5"` and `"inf"` besides; `"0x1A"` and `"0'a"` now read. With
  both arguments bound the text is read (`number_chars(1, ['0', '1'])`
  holds), and a float's text always carries its fraction (`1.0e+22`), so it
  reads back. `atom_number/2` still fails on a non-number, as Scryer's
  library does.
- **A bare `/` in evaluation is Python's true division.** In `eval_/2`,
  `'is'/2` and the ISO comparisons, `7 / 2` is 3.5 and `6 / 2` is 3.0 (a
  float for two integers); a `Fraction` or `Decimal` operand stays exact, as
  in Python. Write `rdiv(7, 2)` for the exact rational 7/2. Inside a
  constraint (`==`, `!=`, `<`, ...) `/` stays rational. See
  [docs/operators.md](docs/operators.md).
- **Bare operators keep Python's meaning; quoted ones follow Scryer.** In
  `.clausal`/`.seam` source, clause bodies and `--` expressions alike,
  `-7 // 2` is -4 and `2 ** 3` is the integer 8. A quoted or runtime-built
  cell follows Scryer and ISO: `'//'(-7, 2)` truncates to -3, `'**'(2, 3)`
  is the float 8.0, `'/'(7, 2)` is 3.5.
- **A zero divisor is ISO's `evaluation_error(zero_divisor)`** in plain
  arithmetic on every spelling (`eval_(1 // 0, X)` raises
  `error(evaluation_error(zero_divisor), (//)/2)`), never a raw Python
  `ZeroDivisionError`. Inside a constraint it **fails** instead, in every
  goal order: `X == 1 // 0` has no solutions, as in Scryer.
- **A non-arithmetic term in an arithmetic constraint** raises Scryer's
  clpz error: `X == foo(1)` raises
  `error(domain_error(clpz_expression, foo(1)), (==)/2)`.
- **Error terms are Scryer's, and are plain cells.** An error is
  `error(Formal, Culprit)`, where `Culprit` is the culprit's predicate
  indicator (`atom_length/2`) or an unbound variable. The explanatory prose
  that used to sit in the second argument is now `LogicException.message`,
  printed after the term. A catcher that matched on the old context text
  must match on the indicator, or on `_`. Read an error term from Python
  with `cell_functor` / `cell_args`.
- **`Compound` and `KWTerm` are gone.** A compound term is always the plain
  cell `(functor, *args)`; see Removed.
- **The dynamic database is declare-first.** `assertz/1` and its kin add
  clauses only to a predicate declared `-dynamic`; asserting into any other
  predicate raises `permission_error(modify, static_procedure, Name/Arity)`.
- **`eval_/2` is stricter.** It now evaluates an operand bound in a
  variable, raises `type_error(evaluable, Name/Arity)` for a compound that
  is not arithmetic, and raises `instantiation_error` for an unbound
  operand. A Python `str` reached through a variable is an atom there and
  raises; write `X is ++(expr)` to evaluate Python.
- **A pair is `Key-Value`, as in Scryer's `library(pairs)`.**
  `pairs_keys_values/3`, `pairs_keys/2`, `pairs_values/2` and
  `group_pairs_by_key/2` take and build `'-'(K, V)` pairs instead of
  `[K, V]` lists (a `[K, V]` element now fails), and follow Scryer's
  definitions in every mode. `group_pairs_by_key/2` groups only ADJACENT
  pairs with identical keys and returns `K-Values` groups: sort first to
  collect every occurrence of a key. See [docs/pairs.md](docs/pairs.md).
  `dict_pairs/2`, `dict_put_pairs/3` and `zip_/3` use the same `'-'(K, V)`
  pairs (a `[K, V]` element now fails).
- **foldl/4 backtracks into every call**, as maplist does (it committed to
  each call's first solution), and maplist, foldl and the `X in L` goal
  enumerate an OPEN list as the ISO prologue's definitions do.
- **`call(Y^G)` is `existence_error(procedure, (^)/2)`**, as in ISO and
  Scryer (it was `type_error(callable, ...)`); bagof/setof still read `^`.
- **`clausal.__all__` is smaller.** `make_predicate` and
  `MakePredicateRetiredError` are gone. `Database`, `Clause`,
  `structural_unify` and `get_builtin_class` are internal and no longer
  listed (they stay attributes of `clausal`). The builtin objects whose names
  are not Python identifiers (`'#='`, `'=..'`, `'@<'`, `is`, …) and the
  dotted solver predicates (`z3.*`, `clpq.*`, `ortools.*`, …) are no longer
  listed either. They stay attributes of `clausal` and callable from
  `.clausal` source; only `from clausal import *` stops binding them.
- **At the 1.0 release, the packages under `packages/` pin an exact Clausal
  minor** (`clausal>=1.0,<1.1`), because some of them use internal helpers.
- **An atom is a Python `str`, and a string is the carrier
  `('$chars', text)`.** Answers, `++` arguments and the converters all follow
  this. The 1-tuple `('x',)` is reserved.
- **`"…"` is a string (a char list) by default**, as in Scryer and Trealla.
  A module that relied on the old atom reading needs `'…'` for its symbols,
  or `-double_quotes(atom)` as a stop-gap.
- **A module attribute for a predicate is the predicate's handle** (a `str`),
  not a callable class. `m.pred(X)` no longer runs anything. Write
  `solve(("pred", X), module=m)`.
- **Predicates defined as Python classes are gone.** `PredicateMeta` and
  `make_predicate` have been deleted, and a Python-made predicate class is
  refused at load. Implement `_get_dispatch()` instead (see the public API).
- **Goal-position `--` seams hand back raw terms** (the "dumb seam"). An
  atom comes back as its `str`, a string as its carrier, a compound as its
  cell. `++` passes values in unconverted. Convert with `to_python` /
  `to_clausal` where you need a Python value.
- **Name classes:** a name with a capital initial is a logic variable, and a
  TitleCase name used as a functor is a load-time error. The SI unit names
  are now lowercase, and the old spellings are warned aliases.
- **Keyword-argument terms** (`point(x=1, y=2)`) are refused at load. Build
  terms positionally.
- **No implicit arity padding:** a term is built at the arity it is written
  with, and a partial keyword-only construction is refused.
- **Constants were respelled** as the `-constant_value(name, value)` family.
  A bare name is the atom, and `constant(name)` retrieves the value.
- **`q(...)` quasi-quotation is retired.** `q` is an ordinary name.
  `ClausalRetiredQuasiQuoteWarning` flags old `term_expansion/4` rules that
  still use it.
- **ISO behaviour at the call boundary:**
    - A direct call to an unknown procedure raises
      `existence_error(procedure, Name/Arity)`.
    - `call/N` runs `findall`, `once`, `catch` and module-qualified cells.
    - A call at a different arity resolves under the name it used.
- **Module rules:**
    - A load may not add clauses to another module's predicate.
    - An imported name that clashes with a local definition is refused.
    - `-import_from` binds the names it lists, not the module.
- **Arithmetic is exact where it can be:** `Decimal` is a number, `+ - *`
  stay exact, `rdiv` and `/` inside a constraint are rational, an integral
  rational is presented as an `int`, and a float mixed with a `Decimal`
  raises.
- **Standard order:** `Quantity` sorts in the number band. `sort/2` no longer
  treats `1`, `1.0` and an equal `Decimal` as duplicates, and it no longer
  crashes on mixed units.
- **`sort/2`, `msort/2` and `compare/3` agree with `term_key`.**
- **The bytecode cache is keyed by an engine fingerprint.** Caches from
  earlier versions are ignored and rebuilt.
- **An empty test run fails.** `python -m clausal.testing` exits 5 ("no
  tests collected", pytest's number) when it collects no `test/1` clause; it
  exited 0. Pass `--allow-empty` when an empty run is expected. `--strict`
  is now the default and changes nothing. See [docs/testing.md](docs/testing.md).

### Added

- **`clausal-acl2`**, a new optional package: the ACL2 theorem prover from
  Clausal through its ACL2 Bridge (`books/centaur/bridge`), as another
  process. `acl2/2,3` and `acl2_mv/2` evaluate forms, `event/1,2` submits
  events, `thm/1,2` proves terms, `acl2_text/2` parses and prints ACL2 text,
  `use_acl2/1` names a running bridge or the ACL2 to start (`acl2` on PATH by
  default). ACL2 objects cross as canonical Clausal terms -- `(f a b)` is the
  compound `f(a, b)`, other lists `'()'(...)`, dotted pairs `'$cons'(A, B)` --
  so an ACL2 term is a Prolog compound. The bare name `acl2` maps to
  `py.acl2` in both import-alias tables. Docs:
  `packages/clausal-acl2/docs/acl2.md`; design notes:
  `implementation_plans/acl2/overview.md`.
- **`clausal-decide`**, a new optional package for calibrated "System 1"
  decision models, such as [laya](https://pypi.org/project/laya/) or
  TypeSafe's Jev: `choice/4,5`, `noul/3`, `score/4,5` and `predict/3,4` make its
  answers about a text relations whose solutions carry probabilities
  (`choice/5` and `score/5` enumerate the options, most probable first);
  `predict_batch/3,4` shares forward passes over many texts. The predicates
  run on a swappable backend (`use_backend/1,2`): laya in-process through
  `Router.predict_batch` (the default), a `laya-serve` server, or TypeSafe's
  hosted Jev model (`typesafe-sdk`, extra `typesafe`), which answers the same
  typed questions. `finetune/5` runs laya's fine-tuning on rows a program can
  build from its own facts, and `register_model/2` serves the result.
  Imported as `-import_from(py.decide, [...])`, which works with clausal
  1.0.0; the bare name `decide` now maps to `py.decide` too (both
  import-alias tables), as `yaml` or `torch` do. Named for what it does
  rather than for one backend (operator ruling 2026-10-07; it was merged as
  `clausal-laya` and renamed before its first release). Docs:
  `packages/clausal-decide/docs/decide.md`.

- **Packaging for PyPI.** The wheel now carries the data files the engine
  reads at run time (the `.seam` library and stdlib modules, the toklex
  specs and Prolog preludes) and the sdist the C headers; neither did
  before, so an installed copy could not read Prolog. A release workflow
  builds CPython 3.13/3.14 wheels for Linux, macOS and Windows, tests each
  with `tools/wheel_smoke.py`, and publishes to PyPI on a GitHub release.

- **The `clausal` command** runs a Clausal Prolog (`.clausal`) or ISO
  Prolog (`.pl`) program: `clausal FILE` runs its `main/0` (or, with none,
  only loads it); `-g GOAL` (repeatable) runs goals and prints their answers
  toplevel-style (`F = 55.`, `true.`, `false.`), `--once` only the first;
  `--test` runs its test clauses; arguments after `--` are the new
  read-only `argv` flag (`current_prolog_flag(argv, Args)`, a list of
  atoms). Exit status 0 / 1 (failed, raised or did not load) / 2 (usage).
  Without FILE it starts the REPL, as `python -m clausal` did, which is now
  the same command. See docs/cli.md.

- **Sandbox mode** (`clausal.sandbox`, operator ruling D14): a process-wide,
  irreversible mode for a worker that solves goals built from untrusted
  data. `clausal.sandbox.enable(allow_adapters=None, allow_bridges=())`, or
  `CLAUSAL_SANDBOX=1` at engine import, turns it on; nothing turns it off,
  and `enable()` fails closed when a Clausal module of yours is already
  loaded. Every module loaded afterwards (`.seam`, `.clausal`, `.pl`) is
  compiled from its source and its final generated Python audited first: a
  Python route is `error(permission_error(load, python_escape, File),
  load/1)`, unless the module is a bridge both named in `allow_bridges` and
  allowlisted by its `.clausal` importer's project `python_bridges`
  (nothing is read from the working directory). At run time every Python entry
  point (`solve`, `call`, `once`, `query`, `query_wfs`, `Solutions`)
  refuses a goal holding anything but data (`permission_error(access,
  python_object, Type)`), a query is a Clausal Prolog frame (`M:G`,
  `call/N`, `assert`, `clause` into a `.pl` or Python module are refused),
  a Python adapter outside the allowlist is refused where it is resolved
  and again when it runs (`permission_error(access, python_module, M)`),
  and builtins with I/O or process-wide effects (`halt`,
  `set_prolog_flag`, the stdout writers, the clock) are
  `permission_error(access, private_procedure, Name/Arity)`. The default
  adapter allowlist is a fixed classification of every engine adapter by
  its side effects (datetime without its clock readers, json and csv
  without their file predicates, re, hash, hmac, pbkdf2, url, uuid without
  v1/v4, units, imperial, currency, countries, graphs);
  `allow_adapters` can only narrow it. See [docs/sandbox.md](docs/sandbox.md).

- **DCG grammar rules in the native `.pl` front end** (and so in Clausal
  Prolog). A `-->` rule used to be refused at load ("DCG is out of
  scope"). It is now translated to the clause ISO 7.14 / Scryer's
  `library(dcgs)` give it -- terminal lists and `"..."` per the
  `double_quotes` flag, nonterminals, `,`, `;`, `|`, `{G}`, `call//N`, a
  variable body, `M:NT` and pushback (`H, PB --> B`) -- and loaded as that
  clause, so `phrase/2,3` (with the rest) answer as Scryer's, and
  nonterminals export and import as `name//N`. `!`, `->` and `{!}` in a
  grammar body are refused with the clause-body refusal (cut-free), and
  `\+` with Scryer's `representation_error(dcg_body)`. `library(dcgs)` is
  a built-in library for both front ends; in the native one it installs
  `op(1105, xfy, '|')`. The transition-construct census counts a grammar
  rule as its translated clause.

- **The seam counts its transition constructs, and a census keeps the count
  from growing** (ruling D13: allowed where they are, no new ones). A seam
  module's loader now has `l3_stats["transition_constructs"]`, the key and
  shape the native `.pl` front end already fills: the goal-position sites
  of `not` (as `\+/1`), `once/1`, `forall/2`, `memberchk/2`,
  `findall(_, G, [])` and `make_quantity/3`. A load with any of them logs
  one INFO line on `clausal.seam_frontend`. `if_/3` is not counted; it is
  library(reif)'s pure conditional and the thing to rewrite to. Each source
  site counts once: the `not` pair that `forall/2` lowers to, a `not` in a
  data position and a construct passed as a `call/N` closure do not count.
  `python -m clausal.tools.transition_census` counts every seam and `.pl`
  file under `clausal/`, `tests/` and `docs/`, prints per-file counts,
  totals and the census size (an empty census is an error, exit 2), and
  exits 1 when a file cannot be read at all, or when any (file, construct)
  count, or a file's count of goals it cannot convert, goes above the committed
  baseline (`clausal/tools/transition_census_baseline.json`; `--update`
  rewrites it). One test runs it against the baseline. Nothing is refused
  at load time.
- **Clausal Prolog may not import ISO Prolog** (ruled 2026-10-01: the
  dependency is one-way; a `.pl` module may import a Clausal Prolog or
  `.seam` module, never the reverse, and there is no opt-in). Under the
  Clausal Prolog surface, a `use_module/1,2` whose target resolves to a
  `.pl` file is refused at load with `permission_error(access,
  prolog_module, M)`: "Clausal Prolog may not import ISO Prolog (.pl),
  which may use cut; convert it to .clausal". The check reads the file the
  finders picked, so a name with a `.seam` or Clausal Prolog twin beside
  its `.pl` is imported as before. Both `.pl` front ends refuse it the same
  way. That surface has no extension until the extension flip, so the
  refusal is inactive today; `.pl` and seam importers are never affected.
  The run-time routes are refused too since the dialect gate (see
  Breaking).
- **`library(...)` facades: Clausal Prolog reaches Python only through
  `.seam` modules** (ruled 2026-10-01). Every engine Python module has a
  generated `.seam` facade under `clausal/library/`, a pure re-export of
  its predicates (same names and arities) and values (units, currencies,
  numbers): `py/<lib>` is `library(<lib>)` (`library(datetime)`,
  `library(json)`, ...) -- or `library(py_<lib>)` where Scryer has a
  library of that name (`py_os`, `py_files`, `py_random`, `py_uuid`,
  `py_csv`, `py_process`; `library(os)` stays an unknown library) --
  `units`/`imperial`/`currency`/`graphs`/`reflection`
  are `library(<m>)`, and each currency jurisdiction is
  `library(countries/<j>)` -- 203 facades, 204 predicate indicators.
  `:- use_module(library(datetime), [date_add/3]).` works from a `.pl`
  under both front ends. A library the front end already knows is never
  shadowed. `python -m clausal.tools.gen_library_facades` regenerates them
  (`--check`, `--census`); `clausal._py_facades.PY_FACADE_LIBS` lists them
  without importing the engine. Under the Clausal Prolog surface, an import
  whose target is a Python module by path (`py/datetime`,
  `clausal/modules/units`, a user `.py`) is refused at load with
  `permission_error(access, python_module, M)` naming the facade, and a
  module name a seam alias resolves (`european_union`, `units`) imports its
  facade. That surface has no extension until the extension flip, so the
  refusal is inactive today; `.pl` and seam files are unchanged. A
  `.clausal`/`.seam`/`.pl` file inside a package may now be named after a
  standard-library module (`clausal/library/datetime.seam`): only a
  top-level name is deferred to the stdlib.

- **`clausal.has_predicate(mod, name, arity=None)`,
  `clausal.defines_predicate(mod, name, arity=None)` and
  `clausal.module_binds(mod, name)`** ask a module about a name without
  going through `getattr`. `has_predicate` answers "is it a predicate I can
  call through the module": True whether the module defines the predicate
  or imports it (a thin facade), False for a data atom; it replaces
  `getattr(mod, name, None) is not None` as a predicate probe.
  `defines_predicate` is True iff the module
  defines, or imports and exports, the predicate `name/arity` (any arity
  when `arity` is `None`; the population of `module_signatures`).
  `module_binds` is True iff `name` is a real attribute of the module (in
  its `__dict__`: defined, imported, declared or auto-declared). Both work
  for `.clausal`/`.seam`, `.pl` under either front end, and package roots.
- **`':'(M, G)` builds a qualified goal term in seam** (ruled 2026-09-30).
  ISO's `:`/2 is now a known functor in `.clausal`/`.seam` source with no
  declaration: `T is ':'(lib, p(X)), call(T)`, `call(':'(lib, p(X)))`,
  `findall(X, ':'(lib, p(X)), L)`, `aggregate_all(count, ':'(lib, p(_)), N)`
  and `':'(lib, p(X))` as a body goal all run `p` in `lib`. The term is the
  one the `.pl` front end reads for `lib:p(X)` (`==` across the two) and
  prints as `lib:p(X)`. The second argument is resolved in `lib`, so the
  caller need not declare `p`: a written `p(...)`, `p()` or bare `p` there
  is the plain term of that name. A predicate `lib` does not define, or a
  module that does not exist, is `existence_error(procedure, p/N)` (see
  below). These used to raise
  `existence_error(procedure, (:)/2)`. A dotted call in data position is
  unchanged (`T is lib.p(1)` is still the plain `p(1)`).
- **`name()` is the atom `name`** (ruled 2026-09-30). A zero-argument call
  written with parentheses is the same goal as the bare name wherever a
  goal is expected: `call(zz())`, `aggregate_all(count, zz(), N)`,
  `maplist`'s closure, and `call(lib.z())` (which runs `z/0` in `lib`).
  These raised a Python `TypeError` about the reserved 1-tuple `('zz',)`.
  In data position `T is zz()` (for a predicate `zz`) and `T is lib.z()`
  bound `T` to that reserved 1-tuple; they now bind the atom. A name bound
  to a Python callable is unchanged: `T is f()`, `T is time.time()` and
  `T is ++f()` still call Python.
- **`--':'(M, G)` builds the qualified goal term from Python** (ruled
  2026-09-30). The `--` term builder gives the same term as seam
  `':'(lib, p(1))` and the `.pl` front end's `lib:p(1)` (`==`), with `p`
  resolved in `lib` (the calling module need not declare it). It raised
  `NameError: 'p' is not a declared or imported functor`. `--foo()` is
  still refused, inside `':'` too ("`foo()` is not a term form").
- **A seam `-import_from` of a data name from a `.pl` module binds the
  atom** (ruled 2026-09-30). `-import_from(M, [cite])` (or
  `alias(cite, c)`) against a `.pl` module that neither defines `cite` as a
  predicate at any arity nor binds it now resolves `cite` to the ATOM
  `cite`: data needs no declaration, and a `.pl` export list holds only
  `name/arity` predicates. It used to raise `ImportError: cannot import
  name 'cite' ... exports: citation/2` unless the `.pl` file happened to
  use `cite(...)` as data itself. Both `.pl` front ends. A name the module
  binds (an exported or defined predicate, a data atom it uses) imports
  as before; a `name/N` entry names a predicate and still fails when there
  is none; `.clausal`/`.seam` and Python targets are unchanged. A name
  within a small edit distance of one of the module's predicates
  (`citaton` for `citation`) still imports as the atom, and warns once
  with `ClausalImportedDataNameWarning` naming the predicate. Such a name
  also builds `cite(...)` at ANY arity in the importer, positionally:
  `--cite(++k)` and a clause's `cite(K)` are `('cite', K)`, `==` the
  rulebase's `cite(k)`. The same holds for a data functor the `.pl` module
  itself uses and the importer imports (`v` of `v(ok, [...])`) when the
  module declares no signature for it, which is the native front end's
  case: it used to build under the translator only.

- **ISO 13211-2 `:- end_module(Name).`, and a "require end_module"
  setting.** A `.pl` module file may end with `end_module/1`; both `.pl`
  front ends check that it names the file's `module/2` module and is the
  last item (only comments after it). A mismatched name, no `module/2`, or
  a duplicate is `error(existence_error(module, Name), end_module/1)`; an
  item after it is `error(permission_error(modify, module, M),
  end_module/1)`. When end_module is REQUIRED, a module file without it
  fails to load (`error(existence_error(directive, end_module(M)),
  load/1)`, naming the file and the module). Required is decided by the
  file's own `:- set_prolog_flag(require_end_module, true|false).`, else
  the process-wide setting (`CLAUSAL_REQUIRE_END_MODULE=1|0`,
  `clausal.end_module.set_require_end_module`, or
  `set_prolog_flag(require_end_module, V)` as a goal; read with
  `current_prolog_flag/2`), else a per-SURFACE default
  (`clausal.end_module.REQUIRE_END_MODULE_DEFAULTS`): `.pl` no, Clausal
  Prolog yes. Seam files are never affected. Scryer refuses the
  directive, so the test oracles drop it before handing a file to Scryer
  (`clausal.end_module.strip_end_module`), and the exporter refuses to
  emit it.

- **`clausal.tools.iso_l3_directives.is_auto_declarable_atom(name)`.**
  The name-level half of the native `.pl` front end's auto-declaration
  rule: True when a declaration can bind the spelling and the engine gives
  it no builtin or evaluable meaning at any arity (arity-blind). The
  per-file half (names the file itself takes: heads, goals, constructors,
  constants, imports, directive specs) is applied at load; a file's result
  is `lower_source(...).context.auto_atoms`. Native front end only.
  `DirectiveContext.auto_declare` now calls it, so there is one rule.

- **`abolish/1` (ISO 8.9.4).** `abolish(Name/Arity)` removes a dynamic
  procedure: its clauses and the procedure itself, so a later call is
  `existence_error(procedure, Name/Arity)` (a procedure emptied by
  `retract/1` fails instead). A static procedure, user-defined or builtin,
  is `permission_error(modify, static_procedure, Name/Arity)`; a procedure
  that does not exist is no error; the indicator's errors are ISO's
  (instantiation, `type_error(predicate_indicator, PI)`, `type_error(atom,
  Name)`, `type_error(integer, Arity)`, `domain_error(not_less_than_zero,
  Arity)`). It was an existence error. The database has a matching
  `Database.abolish(functor, arity)`.

- **clpz's `sum/3` and `global_cardinality/3` on the native `.pl` front
  end.** `sum(Vs, Op, Value)` (Op one of `#=`, `#\=`, `#<`, `#>`, `#=<`,
  `#>=`; Value a clpz expression) and `global_cardinality(Vs, Pairs,
  Options)` with Scryer's options `consistency(value)` and `cost(Cost,
  Matrix)`, answering and raising as Scryer's clpz does. `sum/3` is not a
  global builtin (a global `sum` would shadow Python's `sum` inside a seam
  `++` escape): it resolves only in a `.pl` file that imports
  library(clpz), from `clausal.stdlib.clpz_sum`; a file that defines its
  own `sum/2` still loads.

- **automaton/8** (clpz, Scryer's signature): automaton/3 with counters.
  An arc `arc(From, Label, To, Exprs)` sets each counter to its
  expression, where a variable of `Counters` is that counter's previous
  value and a variable of `Template` the matching part of the current
  element; an arc without `Exprs` leaves the counters. Scryer's own
  library raises `instantiation_error` for every counter expression with a
  variable (its `template_var_path/3` calls `arg/3` with an unbound
  index); Clausal gives the documented relation (the documentation's
  `sequence_inflexions` example answers `N = 3`).
- **append/2, list_max/2 and list_min/2** (Scryer's library(lists)).
  `append(ListOfLists, List)` answers as its two-clause definition does,
  in the same order and with the same non-termination (`append([A,B],
  [1,2])` enumerates the three splits; `append(foo, L)` fails).
  `list_max/2` and `list_min/2` fold with `max/2` / `min/2` through `is/2`
  (`list_max([2, 2.0], M)` is `M = 2.0`; the first element is taken
  unevaluated, so `list_max([1+1], M)` is `M = 1+1`).

- **Native `.pl` front end: meta-predicates, library(reif) and the
  transition constructs.** `findall/4` (the list ends in a given tail, as in
  Scryer), `maplist/4..9` (every answer, like `maplist/2,3`) and `call/9`
  are new builtins, for `.seam` as well. After `:- use_module(library(reif))`
  a `.pl` goal `if_(If_1, Then, Else)` has Scryer's meaning: `If_1` is
  called with one more argument, the truth value (`X = Y` and `dif(X, Y)`
  are reified in place, `(A, B)` and `(A ; B)` unfolded), and an unbound or
  non-boolean truth value raises `instantiation_error` /
  `type_error(boolean, T)`. The rest of Scryer's reif export list is there:
  `(=)/3` and `dif/3` are engine builtins (Scryer's answer orders),
  `tmember/2`, `tmember_t/3` and `cond_t/3` are in `clausal.stdlib.reif`,
  and so are `tfilter/3` and `tpartition/4` with EVERY answer, which a
  `.pl` file importing library(reif) takes instead of the engine's
  committed-choice builtins of the same name. `\+`, `once/1`, `forall/2`,
  `memberchk/2`, the `findall(_, G, [])` backdoor and `make_quantity/3` are
  accepted and counted: `l3_stats["transition_constructs"]` holds the goal
  sites per construct, and a load with any logs one INFO line on the
  `clausal.pl_frontend` logger.

- **Constants, units and dicts on the native `.pl` front end.** A `.pl`
  file declares constants with the seam's directive family in ISO syntax
  (`:- constant_value(max_retries, 3).`, `:- constant_number_units(max_fine,
  5000, euro).`, `constant_number_currency/3` and the `constants_number_*`
  tables), runs through the seam's own handlers, and reads a value with
  `constant(Name)`, folded at compile time as in the seam; an undeclared
  name is a load error naming the `.pl` line. `constant_number_units/3` is
  module-scoped as in the seam. `use_module(european_union, [euro])` imports
  a unit (a bare name on a Python module imports its value). `5*euro` stays
  an ordinary ISO term. `is/2` and the ISO comparisons now accept a quantity
  (`Q is 100 * constant(one_euro)` answers 100 euro) instead of raising
  `type_error(evaluable, ...)`; comparing across units (or with a plain
  number) raises `system_error(units_mismatch)`, as the seam does.
- **`get_strict/3`: the strict dict read as a predicate.**
  `get_strict(Dict, Key, Value)` (get/3's argument order) raises
  `existence_error(dict_key, Key)` on a missing key, with the subscript
  `V is D[K]`'s other errors, where `get/3` fails. It is the strict read ISO
  syntax can spell; from `.seam` it is an ordinary call.
- **Native `.pl` front end: declarations (`CLAUSAL_PL_FRONTEND=native`).**
  A `.pl` file is not strict: every atom and data functor it uses is
  declared for it, so a `.seam` file can `-import_from` those names, and
  each load logs the count as one INFO line on the `clausal.pl_frontend`
  logger (the names at DEBUG). A data functor declared this way has no field
  names, and `assertz` of its term still creates a dynamic procedure. The
  optional `:- constructors([pt(x, y)]).` gives a data functor field names
  (`signature/3`, `unbound_keys/2`). Listed as `pt/2` in `module/2`, it is
  exported as data with those fields. There is no `atoms/1` directive.
  Not declared: a constant's name (`constant(Name)` is a fold, not data), a
  constants table's predicate, an imported name (a Python module's value
  such as `euro` included) and the engine's own names (clpz, clpq). A bare
  entry of a `use_module/2` list imports nothing and is a use of its atom,
  unless the module offers that name as `name/N` (a module/2 export, a
  Python module's predicate): then it is not declared either.
- **A set literal in goal position is a CLP(Q) constraint set.** In
  `.clausal`/`.seam` source, `two(N, Q) <- {Q == N * 2}` and
  `within(X) <- {0 <= X <= 10}` post exact rational constraints: the twin
  of clpq's `{C}` and the short spelling of `clpq.rational((...))`, which
  it lowers to (one goal, identical answers). Elements are comparisons
  (`==`, `!=`, `<`, `<=`, `>`, `>=` or a chain); any other element is a
  load-time error naming it. A set in data position is still a set and
  `{}` is still a dict. The constraint block now runs the units side
  channel, so a `-constant_number_units` constant folded in through
  `constant(Name)` keeps its unit: `{Q == 100 * constant(one_euro)}` gives
  `100 euro` (before, `clpq.rational` refused a Quantity as non-linear).
  See [docs/clpq.md](docs/clpq.md).
- **library(lambda) as builtins: `(\)/1..8`, `(^)/3..10`, `(+\)/2..9`.**
  Ulrich Neumerkel's lambdas (`maplist(\X^Y^(Y is 2*X), Xs, Ys)`,
  `Free+\X^Goal`) run through call/N with Scryer's answers: `\` copies the
  lambda before each call so no binding leaks between calls, `+\` shares the
  variables of its left side, and a parameter no argument reaches raises
  `existence_error(lambda_parameter, _)`. The native `.pl` front end accepts
  `use_module(library(lambda)[, List])` and adds its `op(201, xfx, +\)`.
  The procedures are global, as the list builtins are: unlike Scryer, a
  module that does not import the library can still call them, and
  `call(Y^G, A)` is library(lambda)'s `(^)/3` rather than an
  existence_error.
- **clpz's predicates under Scryer's names: `in/2`, `ins/2`, `labeling/2`,
  and the reified connectives `#<==>`, `#==>`, `#<==`, `#\/`, `#/\`, `#\`.**
  Domains are written `1..3`, `inf..sup`, `1..3 \/ 5..7` or an integer;
  `labeling/2` takes Scryer's options (`leftmost`/`ff`/`ffc`/`min`/`max`,
  `up`/`down`, `step`/`enum`/`bisect`) and answers in Scryer's order; a
  reified comparison or `in/2` keeps its 0/1 variable linked. Errors carry
  Scryer's formal terms (`domain_error(clpz_domain, D)`, ...). They are
  builtins, so they work from `solve()` and, quoted, from the seam; a
  module's own definition of the name answers first. The engine's
  `label/1` is unchanged (first-fail); a native `.pl` file that imports
  library(clpz) gets Scryer's `label/1` (`labeling([], Vs)`).
- **The native `.pl` front end: clpq's `{C}` and ops by import.** After
  `use_module(library(clpq))`, `{C}` is lowered to `clpq.rational(C)`. An import installs the operators Scryer
  installs: `use_module/1` every op the module exports; an import list the
  exported ops it names, plus the exported ops the module also declares
  with a top-level `op/3` (so `use_module(library(clpz), [label/1])` still
  makes `#=` an operator, while `use_module(library(lambda), [(\)/2])` no
  longer makes `+\` one).
- **`member/2` and `memberchk/2` are builtins under their ISO names.** They
  were registered only as `in_/2` and `in_check/2`, so a `.pl` file read by
  the native front end, or a goal handed to `solve()`, found no procedure.
  The same builtins answer both spellings; a module's own or imported
  `member/2` still answers first.
- **Negative tests: `test(Name, fail)`.** plunit's `test/2` with the option
  `fail` passes iff its goal has no solution; a solution fails it and an
  exception is an error, as for `test/1`. The seam spelling is the same term,
  `test("name", fail) <- Goal`, and `.pl` files write it as plunit does. Any
  other option (`throws(E)`, `nondet`, `true(C)`, ...) is a collection error
  naming it (`clausal.testing.TestCollectionError`; one failing `<collect>`
  item for the file), never ignored. As in plunit, `test/2` is reserved: a
  file defining its own `test/2` predicate with other second arguments now
  fails collection (no file in this repository defines one). In a `.pl` file an atom second argument of
  `test/2` stays that atom (`fail`/`false` no longer fold to `False` there),
  in heads, calls and data alike. See [docs/testing.md](docs/testing.md).
- **One name at several arities in one file**, as in ISO: `p(1),` and
  `p(1, 2),` define `p/1` and `p/2`, two unrelated procedures (a DCG
  `s//1` is `s/3`); neither is padded into the other. A bare `p` in a data
  position is still the atom, `p(1, 2)` is the compound at the arity
  written, and a call at an arity that has no clauses is still an
  arity-mismatch error. See [docs/predicates.md](docs/predicates.md).
- **Declared fields per arity.** A name may carry declared fields at
  several arities, each with its own field names, in `-module` and
  `-private` lists and across directives: `-module(lib, [q(X), q(X, Y)])`
  loads. A clause head of a declared name must be at a declared arity
  (write `f/2`, an indicator, to add an arity without fields). A term built
  from Python by field name uses the written arity, else the one declared
  arity its keywords fit, else raises `AmbiguousArityConstructionError`.
  An `-edcg_pred` name keeps one arity.
- **`.pl` files are test files.** `python -m clausal.testing` and the
  pytest plugin load a `.pl` file through the `.pl` importer and run its
  `test/1` clauses; a `.pl` file that fails to translate is a failing
  `<load>` item. A file opts out with a `% clausal: no-collect` comment. A
  directory scan lists the files it skipped, with the reason. See
  [docs/testing.md](docs/testing.md).
- **`-import_from(m, [p/1])` imports one arity of `p`**, as Scryer's
  `use_module(m, [p/1])` does (`s//1` is `s/3`). A bare `p` still imports
  every arity; the forms mix in one list, and `alias(p/1, q)` renames one
  arity. An indicator the exporter lacks is a load-time `ImportError`
  (`existence_error(procedure, p/N)`, with the file, line and the arities
  the module has). A call at an arity that was not imported is refused like
  any missing arity, and the message names the entry to add. A `p/N` entry
  names a predicate, so `clausal.imported_atoms` does not count it. See
  [docs/import.md](docs/import.md#importing-one-arity-namen).
- **A repeated `-import_from` entry is one import.** `[baz, baz]`,
  `[baz/1, baz/1]` and `[baz, baz/1]` load as one entry (the `.pl`
  translator no longer emits `[baz, baz]` for `[baz/1, baz/2]`). Binding ONE
  local name to two different predicates (`[alias(f, x), alias(g, x)]`) is
  now a `SyntaxError`; Python kept the last one silently before.
- **A `.pl` file's `use_module(file, [p/1])` imports `p/1` only**, as in
  Scryer; it imported every arity of `p` before. A `library(...)` list is
  still imported by bare name.
- **`clausal.declared_atoms(module_or_package)`.** The `frozenset` of atom
  names declared in the `-module`/`-private` lists of a module's own files,
  or, for a package, of its `__init__` and its loaded submodules. An
  `-import_from`ed atom is not included, and the answer does not depend on
  import order. See
  [docs/python_integration.md](docs/python_integration.md#listing-the-atoms-a-module-declares-declared_atoms).
- **`clausal.imported_atoms(module_or_package)`.** A `dict` from atom name to
  exporter module name for the atoms a module's own files (or a package's
  `__init__` and loaded submodules) bring in via `-import_from` without
  re-declaring them. It counts only atoms the exporter declares, so imported
  predicates are left out, and it never overlaps `declared_atoms`. A package
  `__init__` with no `-module` list can now list its imported atoms without
  reading internal namespace keys. See
  [docs/python_integration.md](docs/python_integration.md#listing-the-atoms-a-module-imports-imported_atoms).
- **`clausal.module_signatures(module)`.** A `dict` from predicate name to
  the `frozenset` of its arities, for the predicates a module offers to
  `-import_from`. It answers for a Python-backed engine module (`py.datetime`,
  `currency`, `units`, ...), which has no Clausal source to read a signature
  from, as well as for a Clausal module. A module name is spelled and
  resolved as `-import_from` resolves it, and is imported if needed. See
  [docs/public-api.md](docs/public-api.md#13-python-entry-points).
- **A native `.pl` file can import a Python-backed module.**
  `:- use_module(py/datetime, [date_add/3, timedelta/3]).` works under
  `CLAUSAL_PL_FRONTEND=native`: `py/X` is redirected to the engine's
  `py.X` module as `-import_from(py.X, ...)` is, and each `name/N` entry is
  checked against `clausal.module_signatures`. A name the module lacks, or
  an arity it does not register, is a load error that names the `.pl` line
  and lists the predicates the module offers. `use_module(py/datetime)`
  imports every predicate the module has. See
  [docs/importing_prolog.md](docs/importing_prolog.md#importing-a-python-backed-module).
- **CLP(ℝ) `inf/2` and `sup/2`**: the bounds of an expression over real
  variables, read from the store without changing it; they fail when
  unbounded. (They used to reach the CLP(ℚ) solver, which knew nothing of
  a real variable: `in_real(X, 0.0, 10.0), X >= 2.5, inf(X, I)` gave
  `I = 0`.) See [docs/clpr.md](docs/clpr.md).
- **`Module.declare_dynamic(name, arity)`**, the Python spelling of
  `-dynamic(name/arity)`, so a `Module` built from Python can take an
  `assertz`. Idempotent; its errors are ISO `dynamic/1`'s. See
  [docs/database_ops.md](docs/database_ops.md).
- **Prolog flags.** `set_prolog_flag/2` and `current_prolog_flag/2` with the
  ISO flags (`bounded`, `max_integer`, `min_integer`,
  `integer_rounding_function`, `char_conversion`, `debug`, `max_arity`,
  `unknown`, `double_quotes`) and ISO's error terms, and the directive
  `-set_prolog_flag(Flag, Value)`. `double_quotes` is the module's
  `-double_quotes` mode. `unknown` can only be `error`. See
  [docs/flags.md](docs/flags.md).
- **The `assert_creates_dynamic` flag** (module-scoped, default `false`).
  With it `true`, `assertz`/`asserta` of a procedure that does not exist
  creates it as dynamic (ISO 7.5.2(2)), instead of raising
  `permission_error(modify, static_procedure, PI)`. A static predicate, a
  builtin and a declared data functor are still refused. An imported `.pl`
  module starts with it `true`, and `:- set_prolog_flag(F, V).` in a `.pl`
  file now carries across for any flag.

- **`.seam`** as an alias extension for `.clausal` files.
- **Goal-position seams in hosted Python:** `if --g(X):`, `for X in --g(X):`,
  `while --g(X):` and `not --g(...)`, plus comprehensions whose first `for`
  is a seam, and the dotted form `--m.pred(X)`. Conditional (WFS-undefined)
  answers raise `UndefinedAnswer`, and unbound constrained exports raise
  `ResidualConstraints`.
- **Converters exported from `clausal`:** `to_python` (deep, out),
  `to_clausal` (deep, in) and `term_key` (the standard order as a sort key).
- **Cell helpers exported from `clausal`:** `cell_functor`, `cell_args` and
  `make_cell`, to read and build a compound term. `query_wfs` is exported
  from `clausal` too.
- **The rest of ISO's evaluables:** `sign/1`, `+/1`, `rem/2`, `gcd/2`,
  `truncate/1`, `round/1`, `ceiling/1`, `floor/1`, `float/1`,
  `float_integer_part/1`, `float_fractional_part/1`, `sqrt/1`, `sin/1`,
  `cos/1`, `tan/1`, `asin/1`, `acos/1`, `atan/1`, `atan2/2`, `atan/2`,
  `exp/1`, `log/1`, `pi`, `e` and the bitwise `'>>'`, `'<<'`, `'/\\'`,
  `'\\/'`, `'\\'`, `xor`, with Scryer's kinds and errors. See
  [docs/arithmetic.md](docs/arithmetic.md).
- **`foldl/5`, `foldl/6` and `map_list_to_pairs/3`**, as Scryer's
  `library(lists)` and `library(pairs)`.
- **`'^'/2`**, ISO integer power: `'^'(2, 3)` is 8, and a negative
  exponent on an integer base other than 1 is `type_error(float, B)`.
- **`rdiv/2` as an evaluable functor**, the exact rational division:
  `rdiv(7, 2)` is 7/2 and `rdiv(6, 2)` is 3, in every arithmetic context.
- **The evaluable functors are builtins in scope in every module**
  (`+ - * / // div mod ** ^ rdiv` and unary `-`), strict or not, with no
  declaration: `'is'(X, rdiv(7, 2))` and `'//'(A, B)` are written as in
  Prolog. As data they stay ordinary terms.
- **[docs/operators.md](docs/operators.md)**: what each operator spelling
  means bare, quoted, and in the planned Prolog syntax.
- **Arithmetic written as a plain cell evaluates.** `('+', 1, 2)` evaluates
  in `eval_/2`, the arithmetic comparisons, `between/3`, `#=`, `==`/`!=`
  constraints and CLP(Q)/CLP(R), through one closed table of evaluable
  functors.
- **A public API promise:** `docs/public-api.md` lists what semantic
  versioning covers from 1.0.0. A new lint in a minor release may only warn.
- **Error messages print the term the way Scryer does**
  (`error(type_error(atom,1),atom_length/2)`), then the prose.
- **ISO builtins under their ISO names:** `'is'`, `'='`, `'\='`, `'=='`,
  `'\=='`, `'=:='` and the arithmetic comparisons, `'@<'` and its family,
  `compare/3`, `'=..'`, `'#='`, `clause/2`, and `writeq/1` and
  `write_canonical/1`.
- **ISO error terms**, pinned against Scryer, and a `system_error/2` helper.
- **`test/1`** is the test-clause predicate.
- **Units and CLP:** quantities and united variables take part in CLP
  comparisons, `in_domain/3`, and `label/1`. Added the `percent` and
  `basis_point` ratio units. `str(Quantity)` now round-trips.
- **Currency:** the full ISO 4217 vocabulary, including historical
  currencies; minor units such as `cent`; `money/3` and `money_round/3` with
  the other money builtins; and a construction-time precision check.
- **Constants:** lexical scope, `constant_number_units/3`,
  `module_constant_units/4`, and exact decimal strings.
- **Types:** `quantity/1`. `number/1` accepts a quantity, and `sum_list/2`
  sums every numeric kind.
- **Well-founded semantics:** `query_wfs` reports truth values and delays
  for every goal shape. Answers use the strong-Kleene `Undefined` value.
- **Dict dot access** (`P.key`), and `is`-chains (`A is B is C`) for naming
  a term inline.
- **New load-time lints:**
    - `ClausalStringInCatchPatternWarning`: a double-quoted string naming
      the type, domain or kind of an error in a catch pattern
      (`catch(G, error(domain_error("date", _), _), R)`), which never
      matches because the engine's error terms carry atoms. Write `'date'`.
    - `ClausalBooleanSeamWarning`: a seam read as a boolean.
    - `ClausalSeamTextCompareWarning`: a seam answer compared with a
      Python `str` literal.
    - `ClausalAtomExportDefinedAsPredicateWarning`: an exported atom that
      is also a predicate.
    - `ClausalExportArityMismatchWarning`: a `name/N` export entry for an
      arity the module neither defines nor declares, while it has clauses
      for `name` at another arity (`-module(m, [base/9])` over `base/2`
      clauses). The export stays legal; the warning names both arities.
    - `ClausalScaleInNameWarning`, `ClausalCurrencyLiteralWarning`,
      `ClausalTitleCaseIdentifierWarning`, `ClausalKeywordArgumentWarning`.
- **Diagnostics:**
    - Syntax errors show the source line and a caret.
    - Arity mismatches name the arity.
    - Undefined predicates list their candidates.
    - The test runner descends into a failing goal's clauses.

### Changed

- **A listless package `__init__.seam` exports what it re-imports**
  (operator rulings E1/M3). A package `__init__.seam` with no `-module`
  export list -- one that only re-imports from its submodules -- now exports
  the names it `-import_from`s (predicates at the arities imported, atoms,
  constructors and units by name) when each is an export of its source, plus
  its own predicates. One rule (`clausal.python_bridges.listless_exports`)
  serves `use_module/1,2` (`use_module(nsb/x)` no longer refuses "declares
  no module/2 export list"), `clausal.module_signatures`, the Python-bridge
  gate and the sandbox. Never an underscore-led name, a module an
  `-import_module` binds, a Python object, or a name that is also a
  submodule -- that one is refused with "<name> is also the submodule
  <pkg>.<name>; import it from the submodule". The exception, for any
  package `__init__` (`.seam`, `.clausal`, `.pl`, with or without an export
  list): a name the `__init__` itself imports from exactly its submodule
  `<pkg>.<name>` (`:- use_module(ns/pkg/pkg, [pkg/2])` in
  `ns/pkg/__init__.clausal`) is an export -- the submodule's one write of
  the package attribute comes before that binding -- except while the
  package is still initialising.

- **`clausal.modules.prolog`'s ISO arithmetic helpers are private**
  (ruled 2026-10-04): `TruncDiv`, `TruncMod`, `Rem` are now `_trunc_div`,
  `_trunc_mod`, `_rem`, with no aliases. Nothing emits them any more: both
  `.pl` front ends write the quoted ISO evaluables `'//'`, `'mod'`, `'rem'`.
  The exporter's mapping of `prolog.TruncDiv`/`TruncMod`/`Rem` calls back
  to `//`/`mod`/`rem`, and the `.pl` translator's `-import_module(prolog)`
  preamble, are removed with them.

- **The registry name gate reads exported DATA names too.**
  `tests/test_python_predicate_name_gate.py` checked the predicates every
  engine and package module registers; `-import_from` also offers every
  public data attribute (a `Quantity` constant, a number, a term
  constructor), and lets a TitleCase one through silently -- which is how
  `scipy_constants` exported `SpeedOfLight` & co. unseen. The census
  (`tests/_predicate_name_census.py`) now reads those names on the loaded
  module and statically (assignments, and writes onto
  `sys.modules[__name__]`, `setattr`, `globals()`), with a recall check,
  floors and positive controls; none may be TitleCase, engine names
  included (the 22 engine names first held for a ruling --
  `prolog.TruncDiv/TruncMod/Rem`, `units.SI_*` -- were ruled on 2026-10-04,
  and the list that held them is gone).

- **Adapter check mode stays STRICT** (ruled 2026-10-04). A bound result
  of a free-form text output is compared as a term, so the atom of the
  same spelling fails: `sym_str(42, '42')`, `write({"k": "v"}, 'k: v')`
  and `token_text(TOK, 'looking')` fail, their string forms hold (ISO: a
  string is no atom). No behaviour change; the sympy, yaml and spacy
  suites now pin it.

- **Package suites green again (`python -m pytest packages`).** The 201
  failures were triaged per package (`todo/package-suite-triage-*-2026-10-04.md`)
  and fixed against current engine semantics:
  `py.jax` / `py.torch` fall back to a JAX / PyTorch submodule or class
  they do not define (not a function), so `-import_module(jax)` + `++(jax.numpy.sum(X))` and
  `torch.nn.Linear(10, 5)` work under the bare-name alias; a `_property_2`
  adapter's check mode accepts the TEXT its query mode binds (`device(A, D),
  device(A, D)` holds); clausal-scipy's `derivative/jacobian/hessian` hand
  back a plain dict of Python scalars instead of scipy's raw result object;
  clausal-sympy compares symbolic results with `sym_equal/2` (`==` is
  arithmetic and raises on a SymPy expression); tests updated for unit-atom
  dims keys, the F005 wrong-arity error and the cut refusal.

- **clausal-sympy: `==` on a SymPy result is arithmetic, pinned by a
  test.** Ruled 2026-10-04: no engine change. `R == <expr>` with `R` a
  SymPy result raises `error(domain_error(clpz_expression, _), _)`;
  `sym_equal/2` is the symbolic comparison; a numeric result still
  compares with `==`. `test_sympy_equality_is_arithmetic.py` pins all
  three, and the module docstrings that still promised `SymExpr.__eq__`
  behind a goal's `==` now say this.

- **clausal-jax: `py.jax_flax` and `py.jax_equinox` raise when their
  library is not installed** (`error(existence_error(module, flax), Name/Arity)`,
  likewise `equinox`), checked outside the `_pure` wrapper as for optax;
  they used to fail, so a query answered "no solutions".
- **Reaching a Python library itself from a seam file: a hosted `import`.**
  Ruled 2026-10-04 instead of widening the `py.jax`/`py.torch` forwarding:
  `import jax as pyjax` at module level binds the real module, which `++`
  escapes and qualified calls see (`++pyjax.vmap(F)`). Documented in
  docs/python_integration.md; the clausal-jax flax/equinox fixtures and
  docs use it.

- **clausal-jax: `py.jax_optax` raises when optax is not installed.**
  Every predicate of the module checks that optax imports before it runs
  and raises `error(existence_error(module, optax), Name/Arity)`; it used
  to fail, so a query answered "no solutions". An optax that is installed
  but cannot import one of its own dependencies is not reported as absent.

- **`module_signatures` lists a `ModulePredicate` subclass that overrides
  `_get_dispatch`.** Such an adapter dispatches without its `_dispatch_fns`
  table, so an empty table no longer hides it: it is listed with the arity
  its dispatch function's parameters give, or an EMPTY set ("a predicate,
  arities unknown") when that takes `*args`. Only an adapter keeping the
  base `_get_dispatch` with nothing registered (a unit or currency
  constant) is still left out. `has_predicate` / `defines_predicate` now
  answer True for these adapters, a native `use_module(py/M, [name/N])`
  accepts them at any arity, and a BARE `name` entry for one is a bare
  predicate atom that imports nothing (it was imported as a value). The
  `_get_dispatch` protocol is unchanged.

- **A gate reads the names Python modules REGISTER as predicates.**
  `tests/test_python_predicate_name_gate.py` imports every module under
  `clausal/modules/` and `packages/*/clausal/modules/` from source (in a
  child process) and checks each name `module_signatures` offers, and
  each predicate adapter's own `_name`, against the engine's
  logic-variable rule: a TitleCase, ALL-CAPS or underscore-led name fails.
  The source lint never saw these (`ModulePredicate("Name")`, `_pred`,
  hand-rolled adapters). A package module whose declared third-party
  dependency is absent is read statically instead; any other import
  failure fails the gate. Run against the tree before the package renames,
  it reports 334 such names.
- **The optional packages' suites run against the checkout, uninstalled.**
  `packages/conftest.py` splices each package's source directories onto
  the engine's namespaces, so `python -m pytest packages` from the
  repository root tests this tree's package code. A package whose required
  dependency is not importable is skipped, naming it; so is a test that
  fails because a declared dependency is absent. The package tests now load
  their seam fixtures under `.seam` (they still named `.clausal`).

- **The `.pl` translator reads which twins hide a `.pl` from the finder
  order.** When a `use_module` names a `.pl` file, its `module/2` export
  list is read only if no twin the import hook loads first sits beside it.
  That set was the literal `(".clausal", ".seam")`; it is now every
  extension `clausal._suffixes.SOURCE_SUFFIXES` lists before `.pl`, read at
  each call. Same answer today; it cannot drift from the hook.

- **The test suite writes seam source under the seam suffix.** A test that
  writes seam (Python-syntax) source to a temporary file, or globs for seam
  files, names the suffix through `tests/_suffix.py` (`SEAM`, which reads
  `clausal._suffixes`: `.seam` before and after the extension flip;
  `seam_glob` and `seam_path` find in-repo seam fixtures under either
  spelling) rather than spelling `.clausal`. Tests that pin today's
  `.clausal` seam alias, the `.clausal`/`.seam` finder priority, or the
  simulated flip to Clausal Prolog keep `.clausal`.

- **Preparation for the extension flip** (`.seam` becomes the only seam
  suffix and `.clausal` the Clausal Prolog surface). Nothing changes for a
  `.clausal` or `.seam` file today; the flip itself is now the edit of the
  two tuples in `clausal/_suffixes.py` plus the rename of seam files.
  - The bytecode cache key is keyed on the file's surface: a Clausal Prolog
    file gets its own key, so a seam `.pyc` is never served for it. Existing
    `.clausal`, `.seam` and `.pl` caches keep their keys.
  - A Clausal Prolog file always loads through the native front end,
    whatever `CLAUSAL_PL_FRONTEND` says. `PrologFinder` and the import
    finder take the Prolog suffixes from the Clausal Prolog tuple then
    `.pl`; the seam group is still asked first. So in one directory
    `name.seam` beats `name.pl`, and after the flip `name.clausal` beats
    `name.pl`, for every importer.
  - `clausal-fmt` and `clausal-rewrite` refuse a file whose extension says
    it is Prolog (`.pl`, or Clausal Prolog), naming the surface, instead of
    feeding it to the seam parser.
  - Diagnostics and CLI help derive their suffix lists from the tuples; a
    message telling you where to put seam code names `.seam` (for example
    the goal-seam `NameError`: "move the code into a .seam file").
  - Seam code blocks in `docs/` are fenced ```` ```seam ````. The doc-snippet
    checks and the docs collector accept ```` ```clausal ```` as an alias
    for now.

- **No export privacy from Python.** Python code reaches a `.pl` module's
  unexported predicates through `getattr`, `mod.name` and
  `from mod import name`, as with any module attribute (this already worked
  under both front ends; now pinned by tests). It is documented as possible
  but **not supported long-term and not advisable**: use exported
  predicates, since unexported access may stop working in a future release.
  No runtime warning.

Where there is a choice, ISO 13211-1 is the reference, and Scryer Prolog
where ISO is silent; SWI-Prolog is not a reference.

- **The Prolog exporter prefers ISO/Scryer spellings.** The default (`iso`)
  dialect writes `all_different` as `all_distinct/1` and `time_goal` as
  `time/1`, Scryer's names; `in_domain` and `divmod_` are unchanged. The
  default CLP(ℤ) library is `clpz` (`Dialect.swi()` keeps `clpfd`). Every
  dialect writes a prefix-operator directive in functional notation
  (`:- discontiguous(p/1).`), which both Scryer and SWI read. See
  [docs/prolog_translation.md](docs/prolog_translation.md).
- **Tests never drive Scryer's toplevel from stdin.** The oracle build hangs
  when its interactive toplevel reads a pipe or `/dev/null`, and when a `-g`
  goal raises with no separate `-g halt` after it. `tests/_oracles.py`
  `run_scryer(program, goals)` now asks each query with `-g` (stdin
  `/dev/null`, a trailing `-g halt`) and prints the answer with the
  toplevel's own printers (`tests/_scryer_toplevel.pl`), so `   X = 1.`,
  `   false.` and `   error(...).` read exactly as before. Every test that
  fed Scryer queries uses it; `tests/test_oracle_paths.py` guards that no
  direct Scryer call reads stdin.
- **`.pl` import renames nothing silently.** The ISO evaluables keep their
  names and ISO meaning (`max`, `min`, `abs`, `sqrt`, ...; `max` used to
  become `max_`, which is not evaluable); `//`, `mod`, `rem`, `div`, `^`,
  `**` and the bit operators cross as the quoted ISO evaluables
  (`'^'(2, -1)` is `type_error(float, 2)`, not `0.5`); `profile_get/3`,
  `atomic/1` and a program's own or imported names cross unchanged.
- **`.pl` import: `use_module` resolves paths as Scryer does.** A quoted or
  unquoted slash path (`sub/helpers`, `'../shared/helpers'`, with or without
  `.pl`) is resolved against the importing file's directory; an unquoted
  one used to become a comment and the import vanished. A spec that names
  no module is a `SyntaxError` naming the directive and its line. The
  built-in libraries (`dif`, `between`, `error`, ...) are explicit no-op
  imports. Every translation error names the `.pl` line.
- **`.pl` import: `set_prolog_flag(double_quotes, Mode)`** governs every
  `"…"` below it: `chars`, `codes` (`[97, 98]`) or `atom`. `codes` used to
  be ignored.
- **`.pl` import: the standard-order comparisons** `@<`, `@>`, `@=<`,
  `@>=` cross as the quoted ISO builtins (they were refused).
- **`.pl` import refuses what it cannot keep.** A query in program text
  (`?- G.`) is refused (it used to become a comment); the atom `undefined`
  is written quoted.
- **`.pl` import: a name clash between modules** is resolved with a
  module-qualified call, `m:p(X)` (which becomes `m.p(X)`). Renaming an
  import with `as` is not accepted, as neither ISO nor Scryer has it. See
  [docs/importing_prolog.md](docs/importing_prolog.md#name-clashes-qualified-calls).

### Deprecated

These keep working, with a warning, through 1.x. They are removed in 2.0.

- **The `clausal.logic.atoms.atom` boundary class.** Constructing one emits
  `ClausalAtomClassDeprecationWarning`. It is a `UserWarning`, so it is shown
  by default, once per call site. Write `'x'`, and test with
  `type(v) is str` or `is_atom(v)`. Known gaps:
    - `isinstance(v, atom)` does **not** warn. It is now `False` for every
      engine value, so filters built on it go silently empty.
    - Unpickling an old instance warns once, at the `pickle.loads` call
      site.
- **`-double_quotes/1`.** It is a temporary per-module ratchet, and it will
  be deleted once no module needs it.
- **TitleCase unit names** (`Metre` for `metre`) **and the old
  physical-constant spellings.** They are warned aliases
  (`ClausalDeprecatedSpellingWarning`).
- **The `SI_*` dimension vectors of `clausal.modules.units`** (ruled
  2026-10-04): `SI_Force` is now `si_force`, `SI_Velocity` `si_velocity`,
  `SI_MagneticFluxDensity` `si_magnetic_flux_density`, and so on for all
  19. The old names are warned aliases through the same table as the unit
  names: once per process per name from Python, once per file from an
  `-import_from` list -- which now includes one from `clausal.library.units`,
  the `library(units)` facade that re-exports the new names. The aliases
  are a seam-surface and Python path only: a `.pl` file's
  `use_module(library(units), ['SI_Force'])` (the quoted form, the only
  one Prolog can write) is refused, since the facade offers `si_force`.
- **`query()`.** Iterate `solve(...)` and read `Var.value`.

### Experimental

- **Importing `.pl` files** is experimental in 1.0: it goes through a
  translator that is being replaced, and it is outside the semantic
  versioning promise.

### Removed

- **The `greenlet` dependency**, with `clausal.logic.continuation_search`
  (a greenlet-based `Search` iterator, never wired into the engine; the
  trampoline replaced its design) and `clausal.pythonic_terms` (a
  re-export of `clausal.pythonic_ast.nodes` that nothing imported).
  `clausal` now has no runtime dependencies.
- `PredicateMeta`, `make_predicate` and `MakePredicateRetiredError`.
- `clausal.terms.Compound` and `clausal.terms.KWTerm`, with
  `compound_as_cell`, `list_to_cons`, `cons_to_list` and the builtin
  `extend/3` (only a keyword term could satisfy it). Keyword-argument terms
  stay a load-time `SyntaxError`.
- The `CLAUSAL_NO_FLIP` environment switch.
- The `:=` walrus form in clause bodies (`X := Expr`), which is now a
  `SyntaxError`. It was never deprecated. Use `eval_(Expr, X)` for eager arithmetic, `==` for arithmetic
  constraints, and `is` for unification.
- `q(...)` quasi-quotation.
- **`Test/1`** test clauses: a TitleCase name is a logic variable, so
  `Test("…") <- …` is a load-time error. Use `test/1`.
- **The `-implicit_atoms` directive**, with its deprecation warning
  (`ClausalImplicitAtomsDeprecationWarning`) and the
  `tools/codemods/add_implicit_atoms.py` codemod. A file that carries it
  does not load: `SyntaxError: -implicit_atoms was removed; declare atoms
  with -private([...]) or quote them`.

### Fixed

- **A dataclass with its own `__init__` crosses into Python.** `to_python`
  rebuilt every dataclass term as `type(**fields)`, which only the
  generated `__init__` accepts, so an Equinox module (`eqx.nn.Linear`
  stores `weight`/`bias` but is built from `in_features`/`out_features`)
  raised `TypeError` in every `clausal-jax` equinox predicate. A dataclass
  whose fields all convert to themselves now crosses as itself; one whose
  constructor refuses its fields is copied and the converted fields set on
  the copy. Pinned by `tests/test_to_python_custom_init_dataclass.py`.

- **clausal-opencv requires OpenCV 4** (`opencv-python<5`): OpenCV 5 moved
  KAZE, AKAZE, BRISK, `HOGDescriptor` and `CascadeClassifier` to
  opencv-contrib, failing 26 of the package's tests. numpy is now imported
  lazily, so the `*_stubbed.py` tests run without it, as they are meant to.

- **clausal-spacy: `test_head`** expected `head/2` to answer a Python
  `str`; it answers a string (the chars carrier), as documented.

- **`clausal.logic.clportools` imports without OR-Tools.** A module-level
  class subclassed `CpSolverSolutionCallback`, a name bound only when
  `ortools` imported, so the import raised `NameError` instead of leaving
  the backend's own "requires the ortools package" error for first use.
  The OR-Tools and pysat test modules now skip without their package, as
  the z3 ones do, rather than failing test by test.

- **clausal-torch docs: `named_module/3`'s root is named `''`**, the
  empty atom, not `""` (a string): module names come out as atoms.

- **clausal-torch: `named_parameter/3`, `named_module/3` and
  `named_child/3` with the VALUE bound.** The value was compared with
  `unify`, i.e. a tensor `==`, whose elementwise answer raised
  `RuntimeError: Boolean value of Tensor with more than one value is
  ambiguous` on the first parameter that was not the bound one. A bound
  value is now matched by identity: `named_parameter(M, N, P)` with `P`
  bound answers the name of that parameter, and a name paired with
  another parameter fails. A number given as the NAME (`0`) is no name and
  fails, as before (it is not the atom `'0'`).

- **clausal-torch: `named_parameter/3`, `named_module/3` and
  `named_child/3` accept a string name.** A bound name was compared with
  `unify`, so `named_parameter(M, "0.weight", P)` (a string, the default
  reading of `"…"`) never matched the parameter path `'0.weight'` and
  failed silently. A bound name is now compared by the text an atom or a
  string denotes. Names that come out are still atoms.
- **clausal-sklearn docs: the quick-start matches the dataset tag.** It
  wrote `D is ("dataset", X, Y)`, which is a string tag unless the module
  declares `-double_quotes(atom)`, so the `is` failed and the example
  answered nothing. The docs and the migration note now write the quoted
  atom, `('dataset', X, Y)`, which is the term `dataset(X, Y)` builds.

- **clausal-sklearn: names, paths, parameters and data accept a string.**
  Algorithm, metric, dataset, dataset-kind, step, attribute, norm and
  parameter-key arguments and the `save_fitted/2` / `load_fitted/2` /
  `load_csv/3` paths were written through `str()`, so a string reached
  scikit-learn, joblib or a registry lookup as the repr
  `('$chars', 'svc')`; a string strategy name in a CV argument
  (`"loo"`) was not recognised; `algorithm("svc", R)` answered nothing.
  Parameter values, options and data (`X`, `Y`, labels, `y_true`/`y_pred`)
  were passed dereferenced one level, so a string inside them was a
  Python tuple (string class labels became two-element rows). All of
  these now take the text an atom or a string denotes, and values and
  data go through the shared term-to-Python conversion. A params dict
  written in source (a dict term) was silently ignored -- every estimator
  got its defaults -- and is now read. A name or path that is not text
  raises `type_error(text, Culprit)` (`instantiation_error` when
  unbound). The `Est` term `make_est/3` hands back keeps the values as
  given.
- **clausal-opencv: `imwrite/2,3` take a string path.** The path was
  written through `str()`, so `imwrite("/tmp/out.png", Img)` under
  `-double_quotes(chars)` asked OpenCV for a file named
  `('$chars', '/tmp/out.png')` (which it refuses: the goal failed). The
  path is now the text an atom or a string denotes; a path that is not
  text raises `type_error(text, Culprit)` (`instantiation_error` when
  unbound).
- **clausal-spacy: text arguments accept a string.** `process/3`,
  `similarity/4`, the `entity/3` label and the model name and alias of
  `load_model/1,2`, `unload_model/1`, `current_model/1` and every
  `Alias` argument were written through `str()`, so a string handed spaCy
  the repr `('$chars', 'Ada Lovelace')` (or looked up no model). They now
  take the text an atom or a string denotes. A text, label or model name
  that is not text raises `type_error(text, Culprit)`
  (`instantiation_error` when unbound) instead of being `str()`-ed.
- **clausal-yaml: `write/2`, `write_all/2` and `write_file/2` serialise a
  string, and a dict written in source.** The data reached PyYAML
  dereferenced one level only: a string -- the chars carrier -- nested in
  the data was a Python tuple, which the safe dumper rejects
  (`type_error(yaml_term, _)`), and a top-level `write("plain", S)` wrote
  the list `- $chars` / `- plain`. A dict term written in source
  (`{name: bob}`) was rejected the same way, whatever its keys. The data
  now goes through the shared term-to-Python conversion, so strings are
  their text and dict terms are mappings at every depth. What these
  predicates hand back is unchanged.
- **clausal-sympy: a string names a symbol.** `sym("x", X)` failed (the
  name had to be an atom), and a string inside an expression --
  `expand(("y" + 1) * 2, E)` under `-double_quotes(chars)` -- became the
  unknown function `'$chars'(y)`. Both now read the string as the symbol
  name, as the atom spelling always did.
- **clausal-scipy: a name argument may be a string.** The scipy adapters
  dereferenced their arguments one level and passed them on, so a string
  -- the chars carrier `('$chars', s)` -- reached scipy as a tuple or as
  its repr: `make_rotation("euler", ["z", A], R)`, `rotation_as(R,
  "quat", Q)`, `from_dense(D, "csc", H)`, `to_dense(H, "C", A)`,
  `lookup("speed of light in vacuum", V, U, E)`, `find("Planck", Ns)`,
  `result_get(R, "statistic", S)` (and the other modules' `*_get`
  accessors), `stats_freeze_dist("norm", P, H)`, `make_linear1d/4` kind,
  and every other scipy argument that takes a name or method. Each failed
  or answered nothing; the atom spelling worked. A string ARGUMENT a
  scipy dispatcher reads now passes on as its `str` (the euler sequence
  inside `make_rotation/3`'s data too); atoms and non-text values are
  unchanged. A string nested inside a list or dict argument is not
  converted.
- **clausal-torch: `save/2`, `load/2`, `dtype_info/3` and the `torch_nn`
  name tables accept a string.** `save(T, "/tmp/t.pt")` under
  `-double_quotes(chars)` wrote a file literally named
  `('$chars', '/tmp/t.pt')`, and `load/2` read that name; both now take
  the path an atom or a string denotes, and a path that is not text raises
  `type_error(text, Culprit)` (`instantiation_error` when unbound) instead
  of being written through `str()`. `dtype_info(float32, "bits", B)`
  answered nothing (only the atom key matched); it now answers. The
  `torch_nn` tables (`layer/2`, `activation/2`, `loss_fn/2`,
  `optimizer_type/2`, `scheduler_type/2`) used a private copy of the
  shared name table that read a string name as the tuple; they now use the
  shared table, which accepts both.
- **An adapter fact table accepts a string name.** The shared
  name/value table behind the adapters' name predicates (activation,
  initializer, optimizer, sampler, distribution and layer names in
  clausal-jax and clausal-torch; colour-code, threshold, interpolation,
  border, morphology, cascade and video-property names in clausal-opencv)
  looked a bound name up as the term itself, so `"relu"` -- the chars
  carrier `('$chars', 'relu')` -- matched nothing while `relu` answered.
  A string name now matches the fact of its spelling, in lookup and in
  check mode; an unbound name still enumerates the atoms, and a reverse
  lookup still answers the atom.

- **`-import_module(a.b)` binds `a` to the top-level package**, as Python's
  `import a.b` does. It bound `a` to the leaf module `a.b`, so a dotted
  term walked from the wrong object: after `-import_module(py.re)`, the
  closure `py.re.match` handed to `call/N` or `maplist/N` raised
  `AttributeError: module 'clausal.modules.py.re' has no attribute 're'`.
  Body calls were unaffected.

- **A qualified predicate-adapter goal built as a term runs under a
  meta-call.** `call(torch.tensor([1], X))` raised
  `existence_error(procedure, 'torch.tensor'/2)` although the clause body
  `torch.tensor([1], X)` runs; so did `call(m.p(A), B)`, `maplist(m.p(A),
  L)`, `findall(X, G, L)` and any `call(G)` whose `G` holds such a term.
  The goal cell is named after the source spelling (`'torch.tensor'`) and
  the meta-call looked a functor up only as a plain name. It now walks a
  dotted functor the way the compiled call does (the module's binding of the
  first segment, else the loaded module) and runs the adapter it names;
  Python's `solve.call("py.re.match", ...)` does too. A qualified program
  predicate was unaffected (its cell carries the predicate's handle). In a
  Clausal Prolog (`.clausal`) frame the dialect gate applies: such a goal
  raises `permission_error(access, python_module, M)`, whichever module
  built the term.

- **The date predicates see a date term whose component was bound in the
  body.** `Y = 2025, ordinal(date(Y, 3, 1), N)` answered nothing, with no
  error, in `.pl` (both front ends) and in the seam when the term was built
  before `Y` was bound; a literal date or a head-bound `Y` worked. The
  module's input conversion dereferenced only the outer term, so a
  component that was a bound variable made the term look like a non-date.
  It now walks the term. Every predicate of `py.datetime` /
  `library(datetime)` is affected (`ordinal/2`, `date_add/3`,
  `days_between/3`, `weekday/2`, ...). A date-family term that is still not
  a date where one is required now RAISES instead of failing:
  `instantiation_error` for an unbound component (`ordinal(date(_, 3, 1),
  N)`), `type_error(integer, date(foo, 3, 1))` for an ill-typed one and
  `domain_error(date, date(2025, 2, 30))` for an impossible one, as
  `date/3` already did, and `type_error(date, date(2025, 3))` for the wrong
  number of components. A partial term is an output target where the
  predicate can compute the value: `ordinal(date(Y, M, D), 739311)` binds
  `Y = 2025, M = 3, D = 1`, and a short-form target such as
  `timedelta(3, 0, timedelta(D, S))` or `time(10, 30, 0, time(H, 30, 0))`
  meets the value when its microseconds are zero. A value of another type (`date_add(90, TD,
  R)`) still fails with a diagnostic note, as before.
- **A clause body of any length loads**, on every front end (native `.pl`,
  the translator, seam). Each backtracking goal compiles to a loop around
  the rest of the body, so about 19 such goals (user calls, builtin calls,
  DCG nonterminals, the goals inside a `findall/3` body) went past CPython's
  limit of 20 nested blocks, and the module failed to load with
  `SyntaxError: too many statically nested blocks`. The code generator now
  moves the deep tail of such a body into nested helper generators, which
  share the clause's variables. Shorter bodies compile exactly as before.
  If the generated code still cannot be compiled, the error is a
  `GeneratedCodeError` (a `SyntaxError`) that names the predicate and the
  clause's file and line.

- **`phrase/2,3` with an unbound grammar body raise
  `instantiation_error`**, as ISO and Scryer do: `phrase(_, L)`,
  `phrase(_, L, [])`, and so a variable grammar body (`v(B) --> B.`)
  called with `B` unbound. They used to fail silently.

- **A bare-name import of a `.pl` predicate brings only its exported
  arities** (ruled 2026-10-01). With `:- module(m, [p/1])` and an
  unexported `p/2` also defined, `-import_from(m, [p])` (or
  `alias(p, q)`, or a translator `.pl` `use_module(m, [p])`) imports
  `p/1` alone, as `[p/1]` does: a clause calling `p(X, Y)` through it
  raises `existence_error(procedure, p/2)`, and the importer may define
  its own `p/2`. It used to reach the private `p/2`. Python access is
  unchanged. The native `.pl` front end now does the same for
  `use_module(m, [p])`: it imported nothing for a bare name (D11), so
  `p(X)` through it raised `existence_error(procedure, p/1)`. A name `m`
  does not export still imports nothing and warns as a bare atom.
- **DCG braces `{G}` follow ISO and Scryer.** `phrase({G}, L)`,
  `phrase({G}, L, R)` and a `{G}` inside a phrase body run `G, S0 = S`
  (every answer of G kept, nothing consumed); they raised
  `existence_error(procedure, {}/3)`. A rule whose whole body, or a whole
  disjunct or if-then-else branch, is `{G}` (or `\+ G`) now ties its two
  states together: `e(X) --> {X = 5}.` (and the seam's
  `e(_x) >> ({_x is 5})`) accepted `[a]` and left phrase/3's rest
  unbound. A whole body `{!}` is a local cut, like
  `phrase(!, L)`; a braced cut inside a larger body is refused, as any cut
  inside a meta-called body is.
- **`solve("!")` succeeds once, as `call(!)` does.** A cut that is the
  whole query is local to it and cuts nothing (ISO 7.8.3). `solve` already
  answered `true`, `fail` and `false` by name; `!` (and `M:!`) was looked
  up as a procedure `!/0` and raised `PredicateNotFoundError`.
- **`phrase(!, L)` and `phrase(!, L, R)` answer as ISO and Scryer do.** A
  cut that is the whole grammar body is local to phrase and cuts nothing,
  as in `call(!)`: `phrase(!, [])` succeeds, `phrase(!, [a])` fails, and
  `phrase(!, [a], R)` gives `R = [a]`. It used to be looked up as the
  nonterminal `!//0` and raised `existence_error(procedure, !/2)`. A cut
  inside a larger body (`phrase((a, !), L)`) is still refused.
- **library(reif)'s `=/3` (and `dif/2`) read a partial list.**
  `'='([a, b], [a|L], T)` (the seam's `[a, *L]`) answered only `T = false`;
  it now answers `T = true, L = [b]` and then `T = false` with
  `dif(L, [b])`, as Scryer does, for a partial list against a proper list,
  another partial list, a nested one or a string, and decides `false`
  against a list it cannot match or a non-list. The occurs-checked
  unifier behind `reify_eq` and `dif` (C, with its Python twin) probed a
  partial list through its split-enumerating unify hook, which advanced a
  cached generator: the probe used up the one split and the real
  unification that followed failed. It now pairs a partial list's
  elements itself. A list with a hole that is not its tail (`[*A, x]`)
  still goes through the hook.
- **A clpz inequality with an arithmetic side narrows its variables and
  binds a singleton.** `7*R #=< 1000000` left R in `inf..sup`: the posted
  constraint narrowed only a side that was a bare variable, so an expression
  side was merely checked. The floor-division idiom
  `T #> 0, R*T #=< C*10000, C*10000 - R*T #< T` left R unbound where Scryer
  binds `R = 142857`, and `R - R #< 0` succeeded. A `#=<`, `#<`, `#>=` or
  `#>` with an `+ - *` / negation side (and the seam's bare `<=`, `<`, `>=`,
  `>`) is now linearised: one variable left is narrowed by ceil/floor
  division by its coefficient, several are posted as a bounds-consistent
  scalar product, and a product of two unknowns (`R*T`) gets a times
  propagator, so `R*T #=< 1000000, T = 7` narrows R once T is known.
  `7*R #>= 1000000` gives `142858..sup`, one tighter than Scryer's
  `142857..sup` (7*142857 is 999999). A chain of such posts now propagates
  bounds both ways, as clpz does, and costs more to post.

- **A dotted `lib.p(...)` passed to a builtin meta-caller runs `p` in `lib`.**
  `call(lib.p(X))`, `call(lib.p(1), Y)`, `aggregate_all(count, lib.p(_), N)`,
  `call_goal(lib.p(X))`, `time_goal(lib.p(X))`, `phrase(lib.nt(A), L)` and
  `maplist(lib.p(1), L)` (and `include/3`, `foldl/4` & co.)
  built the plain `p(...)` term and ran it in the CALLING module:
  `existence_error(procedure, p/1)`, a Python `NameError` when `lib` defines
  no `p` at all, or, silently, the caller's own `p`. The argument is now
  the qualified goal `lib:p(...)`, as the same dotted call in goal position,
  inside `findall/3`/`once/1`/`not`/`forall/2`, or in a user
  `-meta_predicate` position already was (Scryer: `call(lib:p(X))`). A dotted
  call used as data (`T is lib.p(1)`) is still the plain `p(1)` cell, so
  `T is lib.p(X), call(T)` still runs `p` in the calling module.

- **A `use_module` sibling of a `.pl` file loaded BY PATH gets its full
  dotted name.** Both `.pl` front ends named a file found beside the
  importer relative to a root climbed one directory per dot of the
  importer's module name, which is wrong when that name is not the file's
  dotted one: `clausal.testing.load_clausal_module('pkg/dom/__init__.pl')`
  (loaded as `_clausal_test___init__`) named its sibling `dom.schema` and
  failed ("no module dom.schema on sys.path" / "No module named 'dom'").
  The climbed root is now used only when it round-trips to the importer's
  own name; otherwise the most specific `sys.path` entry names the
  sibling (`pkg.dom.schema`). The same applies to the undefined-name hint
  that names an exporting sibling, which also named a package
  `__init__`'s sibling one level too high.

- **A test clause whose body is exactly `true`, or a test fact, keeps its
  name and option.** Such a clause is stored like a fact, with its head
  arguments moved into leading unifications, and the test runner read the
  bare head: `test(name) :- true.` was reported as `_0` and run as
  `test(_)`, and `test(name, fail) :- true.` failed collection with
  "unknown test option `'fail'`". The runner now reads the moved arguments
  back. This affected both `.pl` front ends and `.clausal`/`.seam`
  (`test("name") <- True`), and a compound description on any seam test
  clause (`test(case(2)) <- ...`), which was run as `test(_)` and so could
  pass on the strength of another test's clause. A compound description is
  named by its term text, as `writeq/1` writes it (`case(2)`), not the
  Python tuple `('case', 2)`.
- **`findall/4` inside a `findall/3` goal no longer raises "findall/3 not
  found".** When a clause set called both `findall/3` (the compiler special
  form) and `findall/4`, the compiled clause could bind the name to a
  dispatch stand-in fixed at arity 3 and route the `findall/4` goal through
  it. Whether this happened depended on hash order, so it failed only on some
  runs. It affected `.pl` and `.seam` source alike.
- **`{}` in goal position is now a clear load-time error.** In `.seam`
  source `{}` is the empty dict, not an empty constraint set. As a goal it
  used to surface an internal `NotImplementedError` ("goal shape not yet
  supported (DictTerm)"). It now raises `DictGoalError`: "`{}` is an empty
  dict, not a goal in predicate p/1 (line N)". A non-empty set of
  comparisons in goal position is still the CLP(Q) constraint set.
- **`assertz((foo :- X))` with `X` unbound raises the runtime rule refusal.**
  An unbound body is a rule body (ISO converts it to `call(X)`), so it now
  gets `permission_error(assert, rule, foo)` like every other rule assert
  instead of `instantiation_error`. With `X` bound to `true` it still asserts
  the fact `foo`. The same applies to `asserta/1`.

- **An improper list read from a `.pl` file is the ISO cons cell, not a
  list of characters.** The native `.pl` front end read `[b|foo]` as
  `[b,f,o,o]` (the atom's characters spliced in), so `msort([b|foo], L)`
  answered `L = [b,f,o,o]`. A tail that is neither a list nor a variable
  now makes the compound `'.'(H, T)`: `sort/2`, `msort/2`, `keysort/2` and
  `atom_chars/2` raise `type_error(list, [b|foo])`, `is_list/1`, `length/2`
  and `append/3` fail, `member/2` finds the heads, `X = [b|foo], X = [H|T]`
  binds `H = b, T = foo`, and `writeq/1` prints `[b|foo]`, as Scryer does.
  A clause HEAD `[H|T]` does not yet match an improper list.
- **The native `.pl` front end resolves a `use_module` path beside the
  importing file first.** Inside a `.pl` package `pk`, `use_module(sib, ...)`
  now imports `pk.sib` when `pk/sib.pl` (or `.clausal`, `.seam`, `.py`, a
  package) exists, and a slash path `a/b` names `a/b` beside the importer;
  only a path with nothing beside the importer is read as a dotted module on
  `sys.path`. This is Scryer's rule and the translator's. Before, the native
  front end read the path as a top-level module only: a same-named module
  later on `sys.path` answered silently, and without one the import was
  refused.
  In both front ends a plain directory beside the importer (one with no
  `__init__` file) is no module: Scryer opens only the file, and the
  translator used to take such a directory and never fall back to
  `sys.path`.
- **The bytecode cache key includes the source suffix.** A same-directory
  `twin.pl` and `twin.clausal` share one `__pycache__` file; with equal size
  and modification time each was served the other's bytecode. `.pl` and
  `.seam` caches are rebuilt once; `.clausal` caches are unaffected.
- `_load_module` and `_load_prolog_module` accept a `pathlib.Path` on a warm
  bytecode cache too (it raised `TypeError`).
- A non-`str` `sys.path` entry (`None`, `bytes`, an `int`, a `Path`) is
  skipped by the source finder, as CPython's `PathFinder` skips it, instead
  of raising `TypeError` out of every import.
- **clpz global constraints follow Scryer's clpz contract.**
  `global_cardinality(Vs, Pairs)` now requires every element of `Vs` to be
  one of the keys: it counted per key only, so an element free to take an
  off-key value satisfied every count (`X in 0..2,
  global_cardinality([X], [1-0])` labelled X = 0 and 2; clpz has no
  answer). Its counts and elements must be integers or variables (`[1-a]`
  succeeded; now `type_error(integer, a)`), and a repeated key is
  `domain_error(gcc_unique_key_pairs, Pairs)`. `zcompare/3` raises
  `domain_error(order, O)` for a bound Order other than `<`, `=`, `>` (it
  failed) and `type_error(integer, X)` for a non-arithmetic operand.
  `element/3` raises `type_error(integer, I)` for a non-integer index (it
  failed). `scalar_product/4` takes any clpz expression as its fourth
  argument (`Y*Y`, `4/2`), as `#=` does; every compound was refused.
- **`compare/3` checks its Order argument (ISO 8.4.2.3).** An Order that is
  neither a variable nor an atom is `type_error(atom, Order)`; an atom other
  than `<`, `=` and `>` is `domain_error(order, Order)`.  `compare(foo, a, b)`
  used to fail silently.

- **`succ/2` and `numlist/3` raise Scryer's errors instead of failing.**
  `succ(X, Y)` with both unbound is an instantiation error, a non-integer
  argument `type_error(integer, A)` and a negative one
  `domain_error(not_less_than_zero, A)`; `numlist(a, 3, L)` is
  `type_error(integer, a)`.  All of these used to fail silently.
  (`numlist/3` with an unbound bound still fails; Scryer enumerates.)
- **CLP(R) reads a united variable's interval.** The units side channel
  posts a physical quantity's constraint on a shadow variable; `inf/2`,
  `sup/2` and `label_real/1,2` read the user's variable instead, so after
  `clpr.real((X >= constant(one_metre), X <= 2 * constant(one_metre)))`,
  `inf(X, L)` answered `0 metre` (from CLP(Q)) and `sup(X, H)` failed. They
  now read the shadow and answer with the expression's dimension (`1.0
  metre`, `2.0... metre`), the same numbers as the unit-free twin. Money is
  still refused by CLP(R) (`units_unsupported`).

  A clause head list pattern takes the cell apart too: `p([H|T], H, T)`
  called with `[b|foo]` answers `H = b, T = foo`, `[a, b|T]` walks nested
  cells, and a proper pattern such as `[a, b]` matches only a chain that
  ends in `[]` (the head matcher, C and Python, shares the body's code).
- **assertz/1 and asserta/1 no longer recompile the predicate on every
  call.** Each assert recompiled the whole clause list, so filling a
  predicate was quadratic (about 90 s for 250 clauses). An assert now only
  invalidates the compiled code and the next call recompiles it once, as
  retract/1 already does: 250 clauses fill in 0.02 s, 10,000 in 0.5 s (plus
  one compile at the first call). A call between asserts still sees every
  clause asserted before it, and a running call still iterates its snapshot.
- **A module-qualified call to a builtin runs the builtin.** In a `.pl`
  file that also wrote a module name as data (`call(m:G)`,
  `findall(X, m:p(X), L)`), every compiled `m:atom_length(...)`,
  `m:assertz(...)`, `m:retract(...)` in the file raised
  `existence_error(procedure, _)`: the module name was bound as an atom,
  and the compiler walked the atom instead of the module.  In a `.seam`
  module, `m.assertz(...)` reached an internal AST class and raised
  `type_error(callable, _)`.  Both now run the builtin in module m.  As in
  Scryer, `zz:atom_length(abc, R)` answers `R = 3` when no module `zz` is
  loaded (for a builtin that does not touch the database).
- **`clause/2`, `retract/1` and `retractall/1` answer every clause when the
  pattern holds a frozen variable.** A `freeze/2` goal woken while a clause
  head was tested left its bindings behind, so
  `freeze(Y, Y = X), clause(p(Y), true)` found only the first clause, with no
  error.
- **`assertz(M:C)`, `asserta(M:C)`, `retract(M:C)` and `retractall(M:H)` act
  on module M.** Before, the assert stored a clause for `(:)/2` in the
  calling module, where nothing could reach it, and the retracts removed
  nothing and gave no error. An unbound `M` is an `instantiation_error`.
- **`retract/1` raises ISO's errors.** `retract(1)`, `retract("ab")` and
  `retract([a])` raise `type_error(callable, _)`, and a control construct
  (`retract((a, b))`, `retractall(true)`) raises
  `permission_error(modify, static_procedure, _)`, as in Scryer. Before,
  `retract/1` failed and `retractall/1` succeeded. `retract((p(_) :- 1))`
  now fails, as in ISO 8.9.3 and Scryer, instead of raising.
- **`retract/1` no longer recompiles the predicate for each clause it
  removes.** The next call recompiles it, once. A drain of 1,000 clauses
  took over a minute and now takes a few hundredths of a second.
- **`copy_term/2`, `term_variables/2`, `ground/1`, `numbervars/3`,
  `bagof/3`, `setof/3` and `findall/3` see the variables of a partial list
  nested in a term.** The C term walkers treated a partial list (`[A|T]`), a
  partial string or byte string, and a dict term as a leaf below the top
  level: `term_variables(f([A|T]), Vs)` gave `[]`, `copy_term(f([A|T]),
  f([B|U]))` left `A == B`, `ground(f([a|T]))` succeeded, and the free
  variables of a bagof/setof goal and the per-solution copy of findall/3
  missed them too. The walkers now read through these shapes at any depth,
  in C (no slowdown for proper terms), with the Python twins in step. A dict
  term's values are walked the same way (its keys are ground).
  `numbervars/3` numbers every variable except one in the hole of a partial
  list or string (the `T` of `[A|T]`), which it leaves unbound at any depth:
  `[A|'$VAR'(1)]` has no representation and could not be printed (ISO
  numbers it too; this follows the `[a|b]` gap).
- **`copy_term/2` copies `dif/2` constraints.** `dif(A, a), copy_term(A, B),
  B = a` now fails, as in Scryer: the copy carries the constraint, over
  copies of the constraint's other variables. `freeze/2` goals and CLP
  constraints are still not copied (their attribute is a compiled goal or a
  propagator network, not a term); findall/3 and bagof/3 copy no
  attributes, as in Scryer.

- **A `.pl` module in an earlier `sys.path` entry is no longer shadowed by a
  `.clausal` or `.seam` module of the same name in a later one.** The import
  hook now resolves source modules per `sys.path` entry, in path order: the
  first entry that holds the module wins, and the extension priority
  (`.clausal`, `.seam`, then `.pl`) decides only within one entry. Before,
  `.clausal`/`.seam` and `.pl` were found by two finders that each scanned
  the whole path, so a `.pl` package could load a same-named `.clausal`
  sibling from another tree and answer from it without any error.
  `PrologFinder` is no longer installed on `sys.meta_path`; `PredicateFinder`
  finds `.pl` too. The other side of the same rule: a stray `foo.pl` in an
  earlier entry (such as the script directory, `sys.path[0]`) now shadows a
  `foo.clausal` or `foo.seam` in a later one. See
  [docs/importing_prolog.md](docs/importing_prolog.md).

- **A partial list is `instantiation_error` in the clpz globals.**
  `tuples_in/2`, `global_cardinality/2`, `lex_chain/1`, `automaton/3` and
  the other clpz predicates that read a list raised
  `type_error(list, [1|_])` for a partial list; Scryer's `must_be/2` gives
  `instantiation_error`.
- **subtract/3, intersection/3 and union/3 compare elements by `==/2`.**
  Python's `==` made `1` and `1.0` (and `f(1)` and `f(1.0)`) one element:
  `subtract([1, 2, 1.0], [1.0], D)` gave `[2]`, now `[1, 2]`.
- **CLP(Q) accepts quantities.** `{Q = 100 * constant(one_euro)}` in a
  `.pl` file, `clpq.rational(Q == 100 * constant(one_euro))`, `in_q/3` with
  quantity bounds, `entailed/1` and the objectives of `maximize/2`,
  `minimize/2`, `sup/2`, `inf/2` and `bb_inf/3` go through the units side
  channel the CLP(FD) comparators already use: dimensions are inferred and
  checked first (a disagreement is `system_error(units_mismatch)`), the
  tableau solves on exact magnitudes in the base unit, and the answer is a
  quantity — `100 euro`, `3/2 euro`, and `N = 300` for
  `{Q = N * constant(one_euro)}, Q = 300 euro`. Every such post used to
  raise a raw `TypeError: CLP(Q) requires linear constraints`. A quantity
  leaf inside an arithmetic cell built at run time (`Q = 6000 * constant(c)`
  in ISO syntax) is evaluable in a post too, instead of
  `type_error(evaluable, ...)`. See [docs/clpq.md](docs/clpq.md#units).
- **`true` in a `.pl` data position is the truth value.** The native front
  end left `true`/`false`/`undefined` as atoms where the seam folds them to
  `True`/`False`/`Undefined`, so `memberd_t(b, [a, b], true)` FAILED (the
  reified `T` is `True`). They fold now, as in the seam; `True`/`False`
  written in a `.pl` file stay ordinary variables. Known divergence (as in
  the seam): the engine treats the folded values as bools, not atoms, so
  `atom(true)` fails, `atom_length(false, N)` and `functor(F, true, 1)`
  raise `type_error(atom, _)`, `true = 1` succeeds and `compare(O, true, a)`
  gives `<` (Scryer: yes, 5, `true(_)`, no, `>`).
- **A user-defined `true/N` or `false/N` (N >= 1) loads,** in `.seam` and
  `.pl` alike (ISO and Scryer allow it): the seam refused it as a "reserved
  truth value name", and `call(true, X)` now reaches it. `true/0` and
  `false/0` stay the truth values; `undefined/N` stays reserved.
- **A listless `use_module/1` of a `.seam` module imports its export list**
  on the native front end: the bare names of its `-module` list were
  skipped, so the module's predicates were not in scope; a module exporting
  nothing is still loaded, so `m:G` reaches it.

- **A procedure `assertz` creates is no longer shadowed by an atom of the
  same name some other module declared.** Module dicts are seeded from the
  process-wide atom pool, so the body goal `note(X)` of a later,
  assert-created `note/1` bound to the atom `note` and raised
  `existence_error(procedure, note/1)`, depending on what the process had
  loaded first. The call now re-resolves in the calling module (its own
  row, then a builtin) and raises the same error only when nothing answers.
- **`:- use_module(m, []).` in a `.pl` file is a located translation
  error**, not a loader crash (`ValueError: empty names on ImportFrom`).
  Scryer reads it as `remove_module/2` (drops the imports, never loads
  `m`), Trealla and SWI as "load `m`, import nothing", so the error names
  both and points at `use_module(m)` / `use_module(m, [p/1])`. See
  [docs/importing_prolog.md](docs/importing_prolog.md).
- **A tail-recursive clause keeps its effects on caller variables.**
  Tail-recursion optimisation restarted the clause after undoing its whole
  trail segment, so a `dif` or CLP constraint on a caller variable
  (`K is not H`, `K != 3`), a binding of one (`K is foo`) and a binding
  nested in a tail argument were silently lost:
  `findall(1, (ka(K, [a, b]), K is a), R)` gave `R = [1]` for
  `ka(K, [H, *T]) <- (K is not H, ka(K, T))`. The restart is now taken only
  when the clause touched nothing but variables it created; otherwise it
  makes the ordinary recursive call. See
  [docs/compiler.md](docs/compiler.md#tail-recursion-optimization-tro).
- **`==` and `!=` see through bound variables.** A variable bound inside a
  list, cell or dict reads as its value, as ISO `==/2` dereferences every
  subterm: `X is [Y], Y is 1, X == [1]` failed silently.
- **`.pl` import: `bagof/3` and `setof/3` keep `Y^Goal`.** The quantifier
  was stripped, so `setof(X, Y^p(X, Y), L)` answered once per `Y`.
- **`.pl` import declares a program's data functors.** `p(f(1)).` in an
  imported `.pl` file answers `p(f(1))` instead of raising
  `existence_error(procedure, f/1)`; a name used as data at two arities is
  declared at both.
- **The native ISO reader keeps the last clause** of a text with no
  trailing newline (`clausal.tools.iso_l3.read_iso`, internal; not yet the
  `.pl` import path), and its `lower_items` raises on a refusal by default.
- **The bytecode cache key covers everything that decides the emitted
  code**: the evaluable table, the units and countries tables, the term
  helpers and the `.pl` translator with its tokenizer, as well as the
  compiler. Editing any of them used to leave stale cached bytecode.
- **The Prolog exporter names each import and export once.** A `-module`
  export list is deduplicated by `Name/Arity`, and so is an import list
  whose arities are known (`[helper/1, helper/1]`, `helper(X)` beside
  `helper/1`, `sent//1` beside `sent/3`). An import list holding a bare
  name, with no module signatures to give its arity, is written as a
  listless `use_module(lib)`: Scryer refuses a bare atom in an import list
  and Trealla imports nothing.
- **An imported `.pl` file's `_Name` variable is no singleton.** By the
  Prolog convention (ISO, Scryer) `_Y` in `setof(X, p(X, _Y), L)` is used
  once on purpose; the `.pl` load warned "rename to `_Y_UNUSED`". The
  `.clausal`/`.seam` rule is unchanged: every named variable used once
  warns.
- **`python -m clausal.testing` skips what the pytest plugin skips.** A
  directory scan honours `collect_ignore`/`collect_ignore_glob` from the
  `conftest.py` files under it, so `tests/` no longer reports the golden
  translator inputs as failing loads, and the Prolog files shipped as
  package data (the toklex specs and the constants preludes) carry the
  `% clausal: no-collect` marker.
- **A lambda called with the wrong number of arguments** raises an ISO
  error term instead of a Python `TypeError`: too many arguments extend the
  body goal (`maplist((S) <- (S > 0), [1, 2], R)` is
  `existence_error(procedure, (>)/3)`, as Scryer's library(lambda)), too
  few are `existence_error(lambda_parameter, Lambda)`.
- **Indexing:** clause selection no longer drops answers when:
    - an argument slot holds a variable bound to a structure,
    - a structured head was asserted at runtime,
    - a keyword data head is called positionally.
- **WFS:**
    - A clause-prefix delay covers every answer.
    - A detached judging leader no longer loses the outer loop's answers.
- **Exceptions:** `catch/3` works around a trampolined subgoal, and
  `throw/1` raises a copy of the ball (ISO 7.8.10).
- **Crashes:**
    - A crash on garbage collection of a `Trail` (weakref ordering).
    - A reference-counting bug in CLP(B) node construction.
- **CLP(FD):** crashes and unsound saturation on bignum bounds past float
  range.
- **Arithmetic:** `5 + money` raises what `money + 5` raises.
- **ISO equality:** `'=='` is an equivalence relation, and it distinguishes
  `1` from `1.0`.
- **Validation:** `global_atom/2` raises `type_error(atom, Name)` instead of
  failing silently.
- **A bare builtin name in a data position is the atom** (`integer`,
  `assertz`, `in_`), as in every Prolog: `must_be(integer, 3)` succeeds
  (it raised `type_error(atom, <builtin integer/1>)`), `X is assertz` binds
  the atom `assertz`, and `call(in_, X, [1])` answers `X = 1` instead of
  leaking a Python `TypeError`. A meta-argument (`call/N`, `maplist`'s
  closure) receives the atom and resolves it when called.
- **A package whose `__init__` is a `.clausal` file** loads as a Clausal
  package even when it is imported before `clausal.import_hook`; it used to
  become an empty namespace package, and its `-import_from` of sibling
  files never ran.
- **A top-level `--goal` over a predicate of the same file** (which runs
  before the file's clauses are compiled) raises
  `existence_error(procedure, p/1)` with a message giving the file and
  line and the fix, instead of a bare "not defined".
- **sqlite: TEXT columns are strings in every row shape.** A multi-column
  row from `query/3,4` used to carry its TEXT columns as atoms (so
  `SELECT name, age` gave `('alice', 30)`, which is also the compound
  `alice(30)`); it is now `("alice", 30)`, as a single-column row already
  was.
- **`.clausal` bytecode is written atomically.** The loader wrote a cached
  `.pyc` in place, so a process sharing the `__pycache__` could read a torn
  file; it now writes a temp file beside it and `os.replace`s it in, as
  CPython does, and removes the temp file if the write fails.
- **The Prolog exporter keeps `!=` a constraint.** It wrote `X != Y` as the
  plain test `\==` (or `=\=` beside arithmetic), which differs whenever an
  argument is unbound. A numeric `!=` (a side that exports as an integer --
  including `-3`, a quantity literal such as `5000(euro)` and a constant
  folded to an integer -- or as arithmetic, including a clpz evaluable
  such as `abs(X)`) is now clpz's `#\=`, imported beside `#=`; any other,
  including a float, is `dif/2`. `is not` stays `dif/2`. See
  [docs/prolog_translation.md](docs/prolog_translation.md).

### Migration guide: 0.x to 1.0

| 0.x | 1.0 |
|---|---|
| `m.pred(X)` | `solve(("pred", X), module=m)` |
| `make_predicate(...)` / a Python predicate class | a `.clausal` module, or an object with `_get_dispatch()` |
| `atom("x")` | `"x"` |
| `isinstance(v, atom)` | `type(v) is str` |
| comparing a seam answer with `"text"` | `v == --"text"` or `to_python(v) == "text"` |
| `"sym"` used as a symbol in a `.clausal` file | `'sym'` or bare `sym` |
| `Test("…") <- …` | `test("…") <- …` |
| `[K, V]` pairs for `pairs_*` / `group_pairs_by_key` | `'-'(K, V)` |
| `-implicit_atoms` | list the atoms in `-private([...])` / `-module(name, [...])`, or quote them |
| `X := Expr` in a body | `eval_(Expr, X)` |
| `Compound(f, args)` / `KWTerm(...)` | the cell `(f, *args)` |
| `exc.term` read as an object (`.args`, `.functor`) | `cell_functor(exc.term)`, `cell_args(exc.term)` |
| matching the context text in `error(_, Context)` | match the culprit indicator, or `_`; the prose is `exc.message` |
| `assertz` into an undeclared predicate | declare it `-dynamic` first |

## 0.4.0

See the `v0.4.0` tag.
