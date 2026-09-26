# conceptual-layer

**A description of what your database means, in sentences, for the people and agents who
query it.**

## What a conceptual layer is

A schema records how data is *stored*. It does not say which of three id-shaped columns is
"the customer", whether an order has one customer or many, what is inside an undocumented
JSON column, that a status is spelled three ways, or what *net worth* means here.

A conceptual layer is that missing description, kept as a model above the tables: the domain as
*facts* — `Employee has EmployeeSalary`, `each Employee has at most one Department`, `Client
has NetWorth IFF …` — with what identifies each thing, which relationships are one-to-many,
what the derived terms mean, and what the values are like. Every fact reads as a sentence, so a
domain expert can check it and a query writer can be handed the part a question needs. The
method is [Object-Role Modeling](docs/01-conceptual-models.md), a language modellers author, as
diagrams and as sentences. This project drafts the model from a real database for them to
refine, and measures what it is worth.

## Relationship to semantic layers

Malloy, MetricFlow, LookML and Cube are the same idea one level down — definitions written
once, above the tables, so every query uses the same *revenue* and the same join path. A
conceptual model can generate one: a derived fact type *is* a metric, with its grain stated.
Where it differs:

- **Drafted from the data as well as the schema.** Some semantic-layer tools generate a
  starting model from the tables; this one also reads the rows — keys and references where
  none are declared, value domains, identifiers, the schema inside JSON columns, where the
  rows contradict the documentation — and says which of its claims are guesses, for a
  modeller to refine.
- **Facts first, measures from them.** What identifies a customer, that an assignment has one
  employee and one project, which values are optional, all stated as constraints.
- **Sentences**, checkable by the people who know the business, and the same sentences a
  query writer is shown.
- **A different answer to the fan trap.** Malloy and LookML compute a fanned-out aggregate
  correctly by deduplicating; this compiler refuses or rewrites it, and reads any query back
  in English. [`bench/malloy-probe`](bench/malloy-probe) puts the two side by side.
- **Measured**, with control arms and blind writers — including the results that went
  against it.

## The pieces

| | | |
|---|---|---|
| **The model** | ORM facts, constraints, definitions and a relational mapping in one JSON file, verbalised into controlled English; exports to NORMA's `.orm`. | [1](docs/01-conceptual-models.md), [2](docs/02-modelling-in-orm.md), [`model/`](model/) |
| **Reverse engineering** | The model from a SQLite or PostgreSQL database (PostgreSQL through SQLAlchemy): catalogue for structure, rows for the rest — keys and foreign keys (94% and 81% recall on BIRD with theirs stripped), domains, identifiers, JSON schema, profiling cautions — with a report of what it guessed. | [4](docs/04-reverse-engineering.md), [`reverse/`](reverse/) |
| **The description** | `--schema`, narrowed to a question, in the model's sentences or with table, column, JSON field and foreign key beside each entry. | [5](docs/05-the-toolchain.md) |
| **Querying, two ways** | *SQL*, with the description beside you. Or *ConQuer* (Proper, 1994): a path through the model's sentences, compiled to SQL for SQLite or PostgreSQL (and DuckDB's dialect, untested against DuckDB), read back, refused when it would multiply what it sums. | [3](docs/03-writing-conquer.md), [6](docs/06-inside-the-compiler.md) |
| **The MCP server** | The description and both runners for any agent, read-only: `describe_schema`, `run_sql`, `run_query`, `explain_query`, `build_model`, a brief. | [`mcp/`](mcp/README.md) |
| **CLI, diagram, examples** | Every piece is a command needing only the standard library for SQLite; the model draws as an ORM diagram; Chinook and Northwind run end to end against reference SQL. | [`render/`](render/), [`examples/`](examples/) |
| **The measurements** | Harnesses, every writer's answers, 165 findings. | [7](docs/07-what-we-measured.md), [`bench/`](bench/) |

## What it is worth, measured

Blind writers on public text-to-SQL benchmarks, with control arms; the method and numbers
are in [7](docs/07-what-we-measured.md).

- **Definitions written down: about +8 points** to a writer, in SQL or ConQuer alike.
- **What identifies a thing, and what is in the documents:** on LiveSQLBench's SQLite tier,
  ConQuer writers re-run with a description that said both went from 71 to 82 of 180 (77
  through the benchmark's own harness) — on the eight databases that had lost to SQL, chosen
  after the fact, with no re-run of the other ten as a control.
- **The query language: nothing measurable over SQL** (71 v 70 on BIRD, 82 v 85 and 20 v 21
  on LiveSQLBench; 76 v 75 through the MCP server) at 1.3–1.5× the tokens. The ConQuer
  figures are the best of re-runs, the SQL ones single runs. ConQuer is for a query you want
  checked, not for points.
- **The description matched the DDL; beside it, no detectable effect.** Over the MCP server,
  SQL writers with the description alone — value domains included — scored 75 of 100 against
  74 with the DDL (finding 164). On the PostgreSQL tier, beside the DDL, 19 of 48 unprofiled
  and 23 profiled against 21 without it — within noise either way (findings 163, 165).
- **Much of the gold looks wrong.** On LiveSQLBench's SQLite tier, 59 of 180 questions got
  the same answer, byte for byte, from the SQL and ConQuer arms and were scored wrong; the
  ones checked by hand were the gold's error.

The layer earns its keep with what people wrote down and what the rows say, delivered at
the moment of asking.

## Try it

```sh
./run-tests.sh
python3 reverse/reverse.py yours.sqlite -o out/ -n yours --infer-domains --profile --infer-identifiers --infer-json
python3 conquer/conquer.py out/yours.ccm.json --schema --relational
pip install mcp && python3 mcp/server.py --sqlite yours.sqlite
```

`reverse.py` exits 1 when its report lists blockers — tables it could not model — and still
writes the model; the report says what each one needs.

Python 3.9 or later, standard library only for SQLite. Optional: `mcp` for the server (Python
3.10 or later), `psycopg` and `SQLAlchemy` for PostgreSQL, `jsonschema` for the schema half of
`model/validate.py`.

## Documentation

[docs/](docs/): [conceptual models](docs/01-conceptual-models.md) · [modelling in
ORM](docs/02-modelling-in-orm.md) · [reverse engineering](docs/04-reverse-engineering.md) ·
[the toolchain](docs/05-the-toolchain.md) · [writing ConQuer](docs/03-writing-conquer.md) ·
[inside the compiler](docs/06-inside-the-compiler.md) · [what we
measured](docs/07-what-we-measured.md) · [where ConQuer came from](docs/08-history.md). Layout:
`model/` the model, `reverse/` the reverse engineer, `conquer/` the description and the
compiler, `mcp/` the server, `render/` the diagram, `examples/`, `bench/` the measurements.

## Tests, proofs and benchmarks

~2,200 assertions, property tests, a round-trip proof that `--normalise` is a fixed point, a
corpus of 2,175 recorded queries that must compile identically after every change, and 165
findings ([`bench/findings.md`](bench/findings.md)). Not a production query
engine: the SQL is meant to be readable, not fast, and the findings include wrong answers the
compiler gave silently until a test caught them. [CONTRIBUTING.md](CONTRIBUTING.md) says
what a claim has to satisfy here.

## Licence

Apache-2.0 ([LICENSE](LICENSE)). The benchmarks, the sources and the sample databases are
fetched by script or kept locally, not distributed. What of other people's work is included —
models derived from the benchmark schemas, short quotations, the 1994 report's keyword table —
is listed with its terms in [NOTICE](NOTICE).
