# conquer-core

A compiler from **ConQuer-92** — the conceptual query language of H. A. Proper's 1994
Asymetrix report — to SQL, over an ORM conceptual schema; a reverse engineer that derives
that schema from a relational database; and the apparatus used to find out whether any of it
helps.

The report specifies the language and promises an SQL-92 mapping it never delivers, so the
back end is designed here rather than transcribed.

**The short version of what was learned:** routing a question through a conceptual model and
a conceptual query language scores the same as writing SQL from the DDL — 71 against 70 on
BIRD, and only 11 of 100 questions discriminate the two at all. The gain that *is* real
belongs to the conceptual model, not to the language, and a control arm proved it. The
refusals that were supposed to be the language's advantage never fire. All of that is
measured, reproducible from this repository, and written up below.

## What is here

```
core/          the Common Core Model: the spec, its JSON Schema, a shared index, a validator
reverse/       relational catalogue -> draft ORM model, .orm export, refinement report
conquer/       ConQuer-92 -> SQL, a runner, --explain and --normalise
render/        CCM -> an ORM 2 diagram in the browser
examples/      Chinook and Northwind, end to end, checked against reference SQL
bench/         the measurements: BIRD head-to-head, Spider 2.0 trial, and the tooling
reference/     primary sources and transcriptions -- evidence, never instructions
```

Pure standard library for everything on the main path. `jsonschema` is needed only by the
CCM schema test, `pandas` only by the Spider 2.0 comparator, `sqlalchemy` only to read a
catalogue from a live server rather than a SQLite file.

## Running it

```sh
./run-tests.sh          # the whole suite: 1386 assertions, no network, about a minute
./examples/run.sh       # Chinook + Northwind: derive, validate, render, query
./reference/fetch.sh    # the report PDF and the ORM 2 schema (not redistributed here)
./bench/fetch.sh        # BIRD mini-dev: 500 questions, 11 databases, 800 MB
./bench/run.sh          # derive the benchmark models and score the two arms
```

Try it against the fixture the test suite builds:

```sh
python3 conquer/conquer.py .work/company.ccm.json --db .work/company.sqlite \
    "LIST n, s FROM Employee has EmployeeName n AND ALSO has EmployeeSalary s > 100000"

python3 conquer/conquer.py .work/company.ccm.json --explain \
    "THE AVERAGE Employee has EmployeeSalary"      # the query read back in English
```

## The pipeline

```
SQL catalogue ─► draft .orm ─► refine in NORMA ─► refined model
                                                       │
ConQuer-92 text ─► AST ─► Common Core Model block ─► SQL ─► rows
                    │
                    ├─► --explain    the query in English, with its risks
                    └─► --normalise  the query in the report's §8 normal form
```

## What was measured

Every number below is reproducible from this repository. `bench/README.md` has the detail and
`bench/pilot/findings.md` records all 58 defects the work exposed, with what each cost.

**The head-to-head is a tie.** A hundred BIRD questions, fresh writers, gold withheld, same
attempt budget: ConQuer from the model **71**, SQL from the DDL **70**. The arms are paired,
so the statistic is McNemar's on the discordant pairs — 5 against 6, **p = 1.00**. At that
discordance rate a one-point true difference needs of the order of 1,500 questions.

**The semantic-layer gain is not the language's.** Withholding BIRD's evidence hint costs 14
points. Putting the same definitions in the conceptual model recovers 8 — and handing them to
a *SQL* writer as English recovers 8 too. The control was run after the claim was written and
overturned it (finding 43).

**The refusals never fire.** The compiler refuses queries that are well formed and meaningless
— the fan trap, a value equated with an instance, a node joined to nothing — and that was the
architectural argument for the whole exercise. Logging every query a writer tried, across a
hundred questions: **143 attempts, 7 refused, 0 of them a judgement about meaning.** The one
real fan trap in the run compiled cleanly, because the check guards aggregates and that one
multiplied a projection (finding 58).

**The reverse engineering does work, and is measured like the literature measures it.** Strip
the declared keys out of a schema that has them and ask again: **91% of primary keys at 100%
precision, 75% of foreign keys at 97%.** Jiang & Naumann's HoPF reports 88% and 91%.
`reverse/tests/test_inference.py` runs it.

**The benchmarks are shakier than the systems.** Running Spider 2.0's own gold SQL against
its own databases and grading it with its own evaluator: it reproduces its own recorded
answer for **14 of 23** gradable local tasks. `bench/spider2-trial/calibrate.py` asks that
question of any benchmark, and it is worth asking before believing a score.

## The tools, which outlast the thesis

Formalism-independent, and the part most likely to be useful elsewhere:

| | |
|---|---|
| `conquer/tests/test_metamorphic.py` | property tests over generated queries: laws like *a filter cannot return more rows than no filter*. Found a bug — `[A OR OTHERWISE B]` meaning `A AND B` — that no hand-written case would have |
| `bench/pilot/corpus.py` | recompiles 1,186 real queries after any compiler change and diffs the SQL character for character; `--rows` says whether an answer actually moved |
| `reverse/tests/test_inference.py` | strips a schema of its declared keys and scores what the inference proposes, precision and recall |
| `bench/spider2-trial/calibrate.py` | asks a benchmark whether its own gold query reproduces its own recorded answer |
| `bench/pilot/refusals.py` | replays every refused query under `--permissive` and runs the SQL it would have produced |

## Status, honestly

The compiler is finished rather than abandoned: faithful to the report's grammar, 1,386
assertions, a round-trip proof that `--normalise` is a fixed point, and 58 recorded findings.
It is **not** a production query engine — the emitted SQL is naive, a bracketed filter always
becomes an `EXISTS`, and no NORMA has ever opened a generated `.orm`.

What ConQuer-92 does not have, and this does not invent: an update sublanguage, a median or
any ordered aggregate, `LAG`/`NTILE`, and — until `DEFINE` (`core/conquer-2026.md` §11) — any
way to name an intermediate result inside a query.

## Licence

Apache-2.0 for the code (`LICENSE`). The transcriptions in `reference/` are CC BY 4.0,
following the report itself. No benchmark data and no third-party schema is redistributed
here; the fetch scripts get them from their own distributions. See `NOTICE` for the full
attribution.
