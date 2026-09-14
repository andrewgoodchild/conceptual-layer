# conquer-core

**Ask a database questions in its own business vocabulary, and get SQL.**

```
LIST n, t FROM Employee [has Assignment has AssignmentHours h] has EmployeeName n
    AND ALSO has Department has DepartmentName: 'Engineering'
    AND ALSO THE SUM OF h GROUPED BY n AS t
```

No table names, no join keys, no `GROUP BY`. The sentences come from a *conceptual model* — a
description of the business as facts and rules, sitting above the tables — and this repository
compiles them to SQL.

It also builds that model for you, by reading an existing database. And it contains the
experiment that asked whether any of this actually helps a language model write better
queries. **It does not**, and the measurements are in the open here alongside the code.

## Why this exists in the age of LLMs

Ask a language model for "revenue by active customer last quarter" and it will write plausible
SQL against your schema. It will also silently guess what *active* means, join a one-to-many
path twice and double the revenue, and give you a number no one can check.

None of those are model failures. They are missing-context failures: a database schema records
how data is stored, never what it means. The idea tested here is that the missing context can
be written down — as a conceptual model — and that a query language built on it can refuse the
queries that are meaningless.

What a hundred blind benchmark questions actually showed:

- **Writing the definitions down is worth +8 points** — to a conceptual query writer, *and* to
  a plain SQL writer given the same sentences in English. The gain is the definitions, not the
  layer they live in. A control arm overturned the opposite claim after it had been written up.
- **The query language is worth nothing measurable**: 71 against 70, p = 1.00. Run-to-run noise
  alone is 3 points.
- **The refusals — the whole architectural argument — never fired.** 143 real authoring
  attempts, 7 refusals, none of them about meaning. The one genuine fan trap in the run
  compiled cleanly; the author caught it by looking at the row count.

So: build the semantic layer for the definitions and the reviewability, not for the accuracy.
And measure your own claims before publishing them — [7 — What we
measured](docs/07-what-we-measured.md) is the long version, including how the benchmarks
themselves fail to reproduce their own answers.

## Try it

```sh
./run-tests.sh        # builds a fixture database, derives a model from it, runs the suite
python3 conquer/conquer.py .work/company.ccm.json --db .work/company.sqlite \
    "LIST n, s FROM Employee has EmployeeName n AND ALSO has EmployeeSalary s > 100000"
```

Point the reverse engineer at a database of your own:

```sh
python3 reverse/reverse.py yours.sqlite -o out/ -n yours
python3 conquer/conquer.py out/yours.ccm.json --schema        # what it lets you ask
```

Pure standard library on the main path; Python 3, no install step.

## Documentation

**[docs/](docs/)** — seven pages, from zero. [What a conceptual model
is](docs/01-conceptual-models.md) · [Modelling in ORM](docs/02-modelling-in-orm.md) · [Writing
ConQuer](docs/03-writing-conquer.md) · [Reverse
engineering](docs/04-reverse-engineering.md) · [The toolchain](docs/05-the-toolchain.md) ·
[Inside the compiler](docs/06-inside-the-compiler.md) · [What we
measured](docs/07-what-we-measured.md)

## What is here

```
core/          the model format: spec, JSON Schema, shared index, validator, verbalisation
reverse/       relational catalogue -> draft model, .orm export, refinement report
conquer/       the query language -> SQL, a runner, --explain and --normalise
render/        model -> an ORM diagram in the browser
examples/      Chinook and Northwind, end to end, checked against reference SQL
bench/         the measurements, and the tooling that produced them
docs/          the documentation
reference/     primary sources and transcriptions -- evidence, never instructions
```

The language is **ConQuer-92**, specified in H. A. Proper's 1994 Asymetrix report
([arXiv:2105.11926](https://arxiv.org/abs/2105.11926)) over **ORM** conceptual schemas. The
report promises an SQL mapping it never delivers, so the back end is designed here rather than
transcribed; everything added beyond the report is recorded, with its reason, in
[`core/conquer-2026.md`](core/conquer-2026.md).

## Status

The compiler is finished rather than abandoned: faithful to the report's grammar, ~1,450
assertions, property tests over generated queries, a round-trip proof that `--normalise` is a
fixed point, and 67 recorded findings with what each cost. It is **not** a production query
engine — the emitted SQL is naive, and no NORMA has ever opened a generated `.orm`.

Contributions welcome; [CONTRIBUTING.md](CONTRIBUTING.md) says what a claim has to satisfy
here, which is unusual enough to be worth reading first.

## Licence

Apache-2.0 for the code ([LICENSE](LICENSE)). The transcriptions of the 1994 report in
`reference/` are CC BY 4.0, following the report itself; the analysis notes beside them are
this repository's own. No benchmark data and no third-party schema is redistributed here — the
fetch scripts get them from their own distributions. [NOTICE](NOTICE) has the full attribution.
