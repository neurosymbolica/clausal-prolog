# Clausal 2.0: the tests that moved or were renamed when Clausal Prolog refused `\+`, `once/1`, `forall/2`, `call_nth/2` and the cleanup pair

**Status: RESOLVED 2026-11-28 (branch `refuse-naf-2.0`, 14b7e36e3..HEAD).** A
ledger, not a defect: every test id that existed at 14b7e36e3 (release 1.5.0)
and no longer exists at the head of the branch, with where its coverage went.
Pinned by the comparison itself: the full engine suite plus `tests/fixtures`
at the head, compared with the 1.5.0 run by test id, has 0 new failures, and
every missing id is a row below.

Operator rulings 2026-11-28 (D462 and its follow-ups): from release 2.0 a
`.clausal` module refuses `\+`/1, `once/1`, `forall/2`, `call_nth/2`,
`setup_call_cleanup/3` and `call_cleanup/2` at load and at run time; `.pl`
and the seam keep them; `memberchk/2`, `\=/2` and `call_with_time_limit/2`
stay. The tests were judged by subject (`CHANGELOG.md`, Unreleased): where
the construct was incidental, the `.clausal` program was rewritten without
it and the id kept; where the construct was the subject, the behaviour moved
to `.pl` or the seam and the `.clausal` case became a refusal test. The rows
below are the ids that could not keep their name.

## Ids with no twin

- `tests/iso/test_repeat_between_bounds_scryer.py::test_repeat_200000_retries_bounded[.clausal]`
  and `::test_repeat_200000_outer_solutions_bounded[.clausal]`: `repeat/0`
  cannot be stopped in Clausal Prolog without a commit (`once/1`,
  `call_nth/2`). The `[.pl]` ids run unchanged; the `.clausal` row of the
  oracle table expects the refusal (`ISO_ONLY`).

## Python tests

| Id at 14b7e36e3 | Coverage now |
|---|---|
| `tests/iso_l3/test_l3_cut_boundary.py::test_every_meta_call_of_clausal_refuses_a_runtime_cut[not]`, `[once]`, `[forall]`, `[call_nth]`, `[scc]`, `[call_cleanup]` | `::test_clausal_refuses_runtime_naf_once_and_forall[not-want0]`, `[once-want1]`, `[forall-want2]`, `[call_nth-want3]`, `[scc-want4]`, `[call_cleanup-want5]` (the control itself is the existence error, before the cut inside is converted) and `::test_clausal_refuses_written_naf_once_and_forall_at_load`; the seam rows stay in `_seam_rows` |
| `tests/iso_l3/test_l3_regex_named_groups.py::test_a_group_inside_a_meta_argument_binds_nothing_and_is_a_singleton[naf_group-…]`, `[once_group-…]`, `[once_qualified-…]`, `[forall_group-…]` | `::test_a_group_under_a_refused_meta_call_is_refused[…]`, one row each; the singleton rule itself is kept on `[call_group-…]`, `[catch_qualified-…]`, `[findall_group-…]` |
| `tests/iso_l3/test_l3_s1_refusals.py::test_the_cut_family_is_refused_with_the_ruling_and_the_line[r_notcut-…]` | `::test_the_non_monotone_controls_are_refused_on_the_clausal_surface[r_notcut-…]` (the `\+` is refused before the cut) and `::test_the_non_monotone_controls_run_in_a_pl_file[r_notcut-…]` |
| `tests/test_call_n_control_construct_closure.py::test_call_forall_1_closure[clausal]`, `::test_call_once_atom_closure[clausal]`, `::test_call_call_nth_closure[clausal]`, `::test_call_setup_call_cleanup_closures[clausal]`, `::test_call_call_cleanup_closure[clausal]` | the same tests on `[pl]` (new surface), and `::test_clausal_prolog_refuses_the_forall_and_once_closures[clausal]`, `::test_clausal_prolog_refuses_the_call_nth_closure[clausal]`, `::test_clausal_prolog_refuses_the_cleanup_pair_closures[clausal]` |
| `tests/test_clpq_tabled_answer_subsumption.py::test_a_judged_conditional_answer_keeps_its_constraints[.clausal]`, `[.pl]`; `::test_negation_over_a_complete_table_sees_the_callers_store[.clausal]`, `[.pl]` | the two tests unparametrized, on `.pl` only; `::test_negation_over_a_table_is_refused_in_clausal_prolog` and `::test_the_undefined_program_is_refused_in_clausal_prolog` |
| `tests/test_clpq_tabled_answers.py::test_negation_over_the_table_sees_the_bounds[.clausal]` | `::test_negation_over_the_table_is_refused_in_clausal_prolog`; `[.pl]` unchanged |
| `tests/test_deep_literals.py::test_a_deep_ground_call_argument_loads_and_runs[naf-.clausal]` | `::test_clausal_prolog_refuses_the_iso_only_rows[naf]`; `[naf-.pl]` unchanged |
| `tests/test_dialect_gate_routes.py::test_route2_inside_control_constructs[negation]`, `[forall]`, `[once]` | `[findall for no answer]`, `[aggregate_all]`, `[catch]`: the qualified goal nested in constructs Clausal Prolog keeps |
| `tests/test_imported_special_form_names.py::test_an_unimported_special_form_still_lowers_its_goals[.clausal]` | `::test_an_unimported_special_form_is_refused_in_clausal_prolog`; `[.pl]` unchanged |
| `tests/test_imported_special_form_names.py::test_a_dropped_import_gives_the_special_form_its_goals_back[.clausal]` | `::test_a_dropped_import_gives_clausal_prolog_the_refused_once_back`; `[.pl]` unchanged |
| `tests/test_meta_call_cut_refused.py::test_a_cut_bound_before_the_meta_call_is_refused[neg]`, `[once]`, `[forall]`, `[setup_call_cleanup]`, `[call_cleanup]` | `::test_a_bound_cut_under_a_refused_construct_is_the_construct_refused[…]`, one row each (the `.clausal` file builds the goal as a term); the `.pl` rows run the cut in `::test_a_pl_module_runs_the_bound_cut_as_scryer_does[…]` (ids unchanged) |
| `tests/test_meta_call_cut_refused.py::test_a_non_callable_bound_into_a_meta_argument_names_the_whole_goal` | parametrized: `[clausal_prolog]` (findall/3 converts the goal) and `[iso_prolog]` (once/1 does) |
| `tests/test_partial_list_improper_tail.py::test_g_partial_list_tails[… \+ length(X, _) …-yes-{clausal,native,translator}]`, `[… \+ is_list(X) …]`, `[… \+ R == T …]` | the same rows with `findall(x, G, [])` and `\==` in the goal text, on the same three surfaces (the ids carry the goal) |
| `tests/test_woken_goals_keep_every_answer.py::test_woken_goals_run_inside_a_test[not_chk-expected4]` | `::test_clausal_prolog_refuses_the_negation` and `::test_a_woken_goal_runs_inside_negation_on_the_iso_surface` |

## `test/1` clauses in fixtures (`tests/fixtures`)

| Id at 14b7e36e3 | Coverage now |
|---|---|
| `tests/fixtures/catch_error_clausal_body.clausal::catch_error/2: a negation inside the goal` | `::catch_error/2: a no-solution test inside the goal` (`findall(x, two(3), [])` for `\+ two(3)`) |
| `tests/fixtures/docs/builtins_sig_tests.clausal::once exists`, `::\+ exists`, `::forall exists` | `::once/1 is refused`, `::\+ is refused`, `::forall/2 is refused` |
| `tests/fixtures/docs/builtins_sig_tests.clausal::atom exists`, `::compound exists` | `::atom/1 refuses a number`, `::compound/1 refuses a number` (and the new `::string/1 refuses a number`, `::atomic/1 refuses a string`, `::atomic/1 refuses a compound`), each a `test(Name, fail)` |
| `tests/fixtures/docs/clpq_sig_tests.clausal::entailed: X =< 4 implies X =< 5, not X =< 3` | `::entailed: X =< 4 implies X =< 5` and `::entailed: X =< 4 does not imply X =< 3` (a `test(Name, fail)`) |
| `tests/fixtures/docs/clpr_examples.clausal::pythagorean_real: the first point`, `::unit circle: the first point`, `::task: the first schedule` | `::pythagorean_real: X = 3.0 gives Y = 4.0`, `::pythagorean_real: Y = 0.0 gives X = 5.0`, `::unit circle: X = 0.0 gives Y = 1.0`, `::unit circle: Y = 0.6 gives X = 0.8`, `::task: every schedule` (every answer of a bounded case, instead of a catch/throw commit to the first) |
| `tests/fixtures/docs/coroutining_examples.clausal::third`, `::too few`, `::findall+callnth`, `::catch+callnth` | `tests/fixtures/docs/coroutining_example_call_nth.seam`, the same four names |
| `tests/fixtures/docs/coroutining_examples.clausal::cleanup releases the lock`, `::scc call fails`, `::the lock is released after a failure`, `::safe query` | `tests/fixtures/docs/coroutining_example_cleanup.seam`, the same four names (plus `::findall+call_cleanup` and `::catch+scc` for the nesting section); the `.clausal` fixture's nesting section gained `::findall+when` |

## Re-baselined for moves only

- `clausal/tools/transition_census_baseline.json`: the three
  `findall(_, G, [])` sites of the cleanup-pair doc examples moved from a
  `.clausal` fixture (not scanned by the census) to
  `tests/fixtures/docs/coroutining_example_cleanup.seam`.
- `tests/fixtures/pl_parity_known.json`, `tests/fixtures/pl_parity_native.json`:
  the doc blocks whose line numbers moved under the rewritten prose.
