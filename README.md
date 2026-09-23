# conceptual-layer

**Describe a database as sentences about the business. Ask questions in those sentences. Get
SQL you can check.**

```
LIST n, t FROM Employee [has Assignment has AssignmentHours h] has EmployeeName n
    AND ALSO has Department has DepartmentName: 'Engineering'
    AND ALSO THE SUM OF h GROUPED BY n AS t
```

No table names, no join keys, no `ON` clauses — and the grouping names a value, not the
columns that identify it. That question is written in the vocabulary of a *conceptual model*
of the business, and this repository compiles it to SQL. It also builds
the model for you by reading an existing database, and it contains the experiments that
measured whether any of this helps a language model write better queries — including the
results that say it does not.

## The problem this is aimed at

Ask a language model for "revenue by active customer last quarter" and it will write
plausible SQL against your schema. It will also silently decide what *active* means, join a
one-to-many path twice and double the revenue, pick the wrong one of three columns that look
like a customer id, and hand back a number nobody can check.

None of those are model failures. A database schema records how data is *stored*; it says
nothing about what the data *means*, which rows are one thing and which are many, or which
column is the one a person means by "the customer". Text-to-SQL systems paper over that gap
with prompts. This project writes the missing knowledge down instead.

## Two ideas, one page each

**A conceptual model** (here, [Object-Role Modeling](docs/01-conceptual-models.md)) describes a
domain as *facts* rather than tables: `Employee has EmployeeSalary`, `Employee works on
Project`, `each Employee has at most one Department`. It carries what a schema cannot — what
each thing is called, what identifies it, which relationships are one-to-many, what a derived
term like *net worth* means — in sentences a domain expert can read and reject.

**ConQuer** is a query language over such a model: you write a *path* through its sentences,
and the compiler produces the SQL. Because the model knows the cardinalities, the compiler can
also refuse a query that is well-formed and wrong — the classic fan trap that double-counts —
and read any query back to you in English before you run it.

Both ideas are from the 1990s (H. A. Proper's 1994 ConQuer-92 report, on Halpin's ORM). The
report promised an SQL back end and never delivered one; this is it, plus a reverse engineer
that recovers a draft model from any SQLite or PostgreSQL database.

## What it buys you, measured

Every claim below was tested with blind writers on public text-to-SQL benchmarks, with the
control arms run; the numbers are in [7 — What we measured](docs/07-what-we-measured.md).

- **Written-down definitions are worth about +8 points** to a query writer — to one writing
  ConQuer *and* to one writing plain SQL given the same sentences. The model is a good place
  to keep them: checkable, versioned, verbalised into English.
- **On messy schemas the description is worth more.** Telling the writer which of three
  id-shaped columns names a customer, and what is inside an undocumented JSON column, was
  worth **+11 of 180** on LiveSQLBench — every one of those questions had the right figures
  already, in the wrong column.
- **You get the model from the database, not the other way round.** The reverse engineer
  recovers keys, references, value domains, identifiers and the schema inside JSON columns
  from the catalogue and the data, scored against the literature's benchmarks
  ([4](docs/04-reverse-engineering.md)).
- **One query, three engines — and this one was tested the hard way.** The dialect lives in
  the model's function table, so the same ConQuer compiles for SQLite, DuckDB and PostgreSQL.
  Forty-eight answers written against SQLite copies, re-run on the PostgreSQL server the
  benchmark grades on, scored within one of answers written fresh for it (19 to 20 of 48).
  The first time they ran there they also exposed eleven dialect defects, since fixed; the
  claim is only as good as the last engine it was run on.
- **Every query can be read back and refused.** `--explain` says what a query assumes;
  a fan trap, a window over collapsed rows, an aggregate over multiplied values are refused
  with the reason and the fix.

## Where it does not help

- **On tidy schemas the language itself is worth nothing measurable.** BIRD: 71 against 70
  for plain SQL, p = 1.00, with run-to-run noise of three points.
- **A strong SQL writer with the same knowledge base still leads, narrowly**: 85 to 82 on
  LiveSQLBench's SQLite tier, 21 to 20 of 48 on its PostgreSQL tier. The layer closed most of
  a 14-point gap by improving what it *shows* the writer; the query language did not close
  the rest.
- **It costs tokens rather than saving them.** A page of primer the SQL writer never needs and
  a listing richer than the DDL: roughly 60% more prompt per question, and half again the
  tokens over a whole writing session.
- **The refusals rarely fire on real writing.** Writers seldom produce the shapes they guard;
  what caught their mistakes was running the query and reading the rows.
- **About a third of the benchmark gold is wrong**, in ways both languages hit identically —
  the ceiling is the benchmark's, not the compiler's.

## Try it

```sh
./run-tests.sh        # builds a fixture database, derives a model from it, runs the suite
python3 conquer/conquer.py .work/company.ccm.json --db .work/company.sqlite \
    "LIST n, s FROM Employee has EmployeeName n AND ALSO has EmployeeSalary s > 100000"
```

Point the reverse engineer at a database of your own:

```sh
python3 reverse/reverse.py yours.sqlite -o out/ -n yours --infer-domains --infer-json
python3 conquer/conquer.py out/yours.ccm.json --schema        # what it lets you ask
python3 conquer/conquer.py --primer                           # the language on one page
```

Pure standard library on the main path; Python 3, no install step.

## Documentation

**[docs/](docs/)** — seven pages, from zero. [What a conceptual model
is](docs/01-conceptual-models.md) · [Modelling in ORM](docs/02-modelling-in-orm.md) · [Writing
ConQuer](docs/03-writing-conquer.md) · [Reverse
engineering](docs/04-reverse-engineering.md) · [The toolchain](docs/05-the-toolchain.md) ·
[Inside the compiler](docs/06-inside-the-compiler.md) · [What we
measured](docs/07-what-we-measured.md)

```
core/          the model format: spec, JSON Schema, shared index, validator, verbalisation
reverse/       relational catalogue -> draft model, .orm export, refinement report
conquer/       the query language -> SQL, a runner, --explain and --normalise
render/        model -> an ORM diagram in the browser
examples/      Chinook and Northwind, end to end, checked against reference SQL
bench/         the measurements, and the tooling that produced them
docs/          the documentation
reference/     the notes behind the design; the sources they cite are fetched or kept locally
```

## Status

Finished rather than abandoned: faithful to the report's grammar, ~2,150 assertions, property
tests over generated queries, a round-trip proof that `--normalise` is a fixed point, a corpus
of 2,175 recorded queries that must compile to the same SQL and parameters after every
change, and 162 recorded findings with what each cost
([`bench/pilot/findings.md`](bench/pilot/findings.md)). It is **not** a production query
engine — the emitted SQL is readable and correct, not fast — and no NORMA has ever opened a
generated `.orm`.

Contributions welcome; [CONTRIBUTING.md](CONTRIBUTING.md) says what a claim has to satisfy
here, which is unusual enough to be worth reading first.

## Licence

Apache-2.0 ([LICENSE](LICENSE)). Nothing written by anyone else is distributed here: the 1994
report and its transcription, NORMA's schema, the benchmarks and every listing derived from
them, and the sample databases are fetched by script or kept locally. [NOTICE](NOTICE) says
where each comes from and under what terms.
