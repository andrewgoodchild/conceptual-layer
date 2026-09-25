# conceptual-layer

**A description of what your database means — derived from the database, checked against
its rows, written in sentences — for the people and agents who query it. With the
measurements of what that is worth.**

```
Fund               identified by FundProductnum
                   other tables refer to it as performance.productref, holdings.instrumentref,
                   bond_allocations.fundlink — five of them by the ticker, not the key
FundRiskMeasures   a JSON document; inside it: alpha_3y, alpha_5y, beta_3y, volatility_3y ...
CaseStatus         holds 'Certified', 'certified', 'CERTIFIED' (a filter must spell one exactly)
NetWorth           Client has NetWorth IFF ... assets minus liabilities (a definition, as a sentence)
```

## What a conceptual layer is

A schema records how data is *stored*. It does not say which of three id-shaped columns is
"the customer", whether an order has one customer or many, what is inside an undocumented
JSON column, that a status is spelled three ways, or what *net worth* means here.

A conceptual layer is that missing description, kept as a model above the tables: the
domain as *facts* — `Employee has EmployeeSalary`, `each Employee has at most one
Department`, `Client has NetWorth IFF …` — with what identifies each thing, which
relationships are one-to-many, what the derived terms mean, and what the values are like.
Every fact reads as a sentence, so a domain expert can check it and a query writer can be
handed the part a question needs. The method is [Object-Role
Modeling](docs/01-conceptual-models.md); what is new here is deriving the layer from a real
database and measuring what it is worth.

## Beside the semantic layers

Malloy, MetricFlow, LookML and Cube are the same idea one level down — definitions written
once, above the tables, so every query uses the same *revenue* and the same join path. A
conceptual model can generate one: a derived fact type *is* a metric, with its grain stated.
What it adds:

- **Derived, not authored.** Reverse-engineered from the schema *and the data* — keys and
  references where none are declared, value domains, identifiers, the schema inside JSON
  columns, where the rows contradict the documentation — then refined.
- **Facts, not measures.** What identifies a customer, that an assignment has one employee
  and one project, which values are optional. Measures follow from that.
- **Sentences**, checkable by the people who know the business, and the same sentences a
  query writer is shown.
- **Checked queries.** Knowing the cardinalities, the compiler refuses the fan trap that
  double-counts and reads any query back in English ([`bench/malloy-probe`](bench/malloy-probe)
  puts this beside Malloy's approach).
- **Measured**, with control arms and blind writers — including the results that went
  against it.

## The pieces

| | | |
|---|---|---|
| **The model** | ORM facts, constraints, definitions and a relational mapping in one JSON file, verbalised into controlled English; exports to NORMA's `.orm`. | [1](docs/01-conceptual-models.md), [2](docs/02-modelling-in-orm.md), [`model/`](model/) |
| **Reverse engineering** | The model from any SQLite or PostgreSQL database: catalogue for structure, rows for the rest — keys and foreign keys (94% and 81% recall on BIRD with theirs stripped), domains, identifiers, JSON schema, profiling cautions — with a report of what it guessed. | [4](docs/04-reverse-engineering.md), [`reverse/`](reverse/) |
| **The description** | `--schema`, narrowed to a question, in the model's sentences or with table, column, JSON field and foreign key beside each entry. | [5](docs/05-the-toolchain.md) |
| **Querying, two ways** | *SQL*, with the description beside you. Or *ConQuer* (Proper, 1994): a path through the model's sentences, compiled to SQL for SQLite, DuckDB or PostgreSQL, read back, refused when it would multiply what it sums. | [3](docs/03-writing-conquer.md), [6](docs/06-inside-the-compiler.md) |
| **The MCP server** | The description and both runners for any agent, read-only: `describe_schema`, `run_sql`, `run_query`, `explain_query`, `build_model`, a brief. | [`mcp/`](mcp/README.md) |
| **CLI, diagram, examples** | Every piece is a dependency-free command; the model draws as an ORM diagram; Chinook and Northwind run end to end against reference SQL. | [`render/`](render/), [`examples/`](examples/) |
| **The measurements** | Harnesses, every writer's answers, 163 findings. | [7](docs/07-what-we-measured.md), [`bench/`](bench/) |

## What it is worth, measured

Blind writers on public text-to-SQL benchmarks, with control arms; the method and numbers
are in [7](docs/07-what-we-measured.md).

- **Definitions written down: about +8 points** to a writer, in SQL or ConQuer alike.
- **What identifies a thing, and what is in the documents: +11 of 180** on LiveSQLBench, to
  writers who had nothing but the description — the right figures had been in the wrong
  column.
- **The query language: nothing measurable over SQL** (71 v 70, 82 v 85, 20 v 21; 76 v 75
  through the MCP server) at 1.3–1.5× the tokens. ConQuer is for a query you want checked,
  not for points.
- **The description is worth the DDL when it carries what the rows say, and nothing beside
  the DDL when it does not.** Over the MCP server, SQL writers with the description alone —
  domains included — scored 75 of 100 against 74 with the DDL (finding 164). On the
  PostgreSQL tier, beside the DDL, it scored 19 of 48 unprofiled and 23 profiled against 21
  without it — within noise either way (findings 163, 165).
- **About a third of the gold is wrong**, identically for every arm.

The layer earns its keep with what people wrote down and what the rows say, delivered at
the moment of asking.

## Try it

```sh
./run-tests.sh
python3 reverse/reverse.py yours.sqlite -o out/ -n yours --infer-domains --profile --infer-identifiers --infer-json
python3 conquer/conquer.py out/yours.ccm.json --schema --relational
pip install mcp && python3 mcp/server.py --sqlite yours.sqlite
```

Python 3, standard library only; `mcp` is the one dependency, for the server.

## Documentation

[docs/](docs/): [conceptual models](docs/01-conceptual-models.md) · [modelling in
ORM](docs/02-modelling-in-orm.md) · [reverse engineering](docs/04-reverse-engineering.md) ·
[the toolchain](docs/05-the-toolchain.md) · [writing ConQuer](docs/03-writing-conquer.md) ·
[inside the compiler](docs/06-inside-the-compiler.md) · [what we
measured](docs/07-what-we-measured.md) · [where ConQuer came from](docs/08-history.md). Layout:
`model/` the model, `reverse/` the reverse engineer, `conquer/` the description and the
compiler, `mcp/` the server, `render/` the diagram, `examples/`, `bench/` the measurements.

## Status and licence

~2,150 assertions, property tests, a round-trip proof that `--normalise` is a fixed point, a
corpus of 2,175 recorded queries that must compile identically after every change, and 163
findings ([`bench/pilot/findings.md`](bench/pilot/findings.md)). Not a production query
engine: the SQL is correct and readable, not fast. [CONTRIBUTING.md](CONTRIBUTING.md) says
what a claim has to satisfy here.

Apache-2.0 ([LICENSE](LICENSE)). Nothing written by anyone else is distributed here; the
benchmarks, the sources and the sample databases are fetched by script or kept locally
([NOTICE](NOTICE)).
