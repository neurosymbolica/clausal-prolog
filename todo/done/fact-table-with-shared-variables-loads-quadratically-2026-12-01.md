# Loading facts whose arguments share a variable is quadratic in time and memory

**Status: FIXED 2026-12-01.** A fact's hoisted head arguments are bound as data when they hold variables too, so building the clause table compiles no query per fact. Pinned in tests/test_clause_table.py::test_loading_facts_that_share_a_variable_compiles_no_query.

Filed 2026-12-01 from a user report on a grammar-induction workload: induced grammar rules stored as facts, read by a small interpreter, with a target of 1e5 to 1e6 rules. Severity: high for any such table. 3000 facts took 700 MB, and 10000 passed 6 GB and were killed. The ground twin of the same facts took 202 MB and 590 MB.

## What / Repro

```
f(t0, tmpl(t0(X)), [t(a0), c(np(X)), t(b0)]).
...                                  % N facts, X shared by arguments 2 and 3
main :- f(t7, S, _), write(S), nl.
```

`clausal -g main F.pl`, peak RSS, cold (no `__pycache__`) / warm:

| N | before | after | ground twin |
|---|---|---|---|
| 1000 | 168 MB / 154 MB | 100 MB / 57 MB | 98 MB / 57 MB |
| 3000 | 704 MB / 674 MB | 220 MB / 85 MB | 202 MB / 85 MB |
| 10000 | killed at 6 GB (64 s) | 592 MB / 186 MB (13.5 s) | 590 MB / 188 MB |

The same holds at run time: `:- dynamic(f/3)`, then `assertz(f(I, tmpl(I, X), [c(np(X))]))` for I in 1..5000, then one call. That took 208 MB / 11.2 s before and takes 63 MB / 1.7 s after.

## Cause

`clause_table.build_table_dispatch` reads each clause back as a term (`fact_arguments` -> `clause_ops.clause_terms`). For a fact, the head-only construction (`_head_built`) binds the hoisted arguments directly when they are plain data. But `_plain` refused an unbound variable, so a hoisted `tmpl(t0(X))` went to `_compile`: one `solve._compile_as_query` per fact. That query compile copies the module's globals dict (`codegen.functiondef_to_function`, no `share_globals`), and the dict holds thousands of entries that grow with the file's atoms. Cost: facts x globals. tracemalloc put 608 of 636 MB at that copy for 3000 facts.

Same class as [dynamic-predicate-first-call-after-many-asserts-is-super-linear-2026-11-04](dynamic-predicate-first-call-after-many-asserts-is-super-linear-2026-11-04.md), whose fix shared the globals of an indexed compile's functions. This query path was not covered.

## Fix

`_split_lead` takes a hoisted `Unify(V, data)` as a direct pair when the data holds variables as well (`_plain(..., vars_ok=True)`). Unifying the pair binds `V` to the stored term: exactly what the compiled `Unify` did, since that query was handed the same clause variables as its params. The built head is copied (`_copy_term`) before it leaves `clause_terms`, as before.

## Still linear, not fixed here

A cold load holds the generated module's AST (about 29 KB per fact here) while CPython compiles it (another 22 KB per fact at the peak). A warm load from `__pycache__` peaks at about 13 KB per fact. A compact store for body-less facts is a separate design item.
