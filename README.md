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

A database schema records how data is *stored*: tables, columns, types, the keys someone
remembered to declare. It says nothing about what the data *means* — which of three
id-shaped columns is the one a person means by "the customer", whether an order has one
customer or many, what is inside a JSON column nobody documented, that a status is spelled
three ways, what *net worth* means in this business.

A **conceptual layer** is that missing description, kept as a model above the tables. It
describes the domain as *facts* — `Employee has EmployeeSalary`, `each Employee has at most
one Department`, `Client has NetWorth IFF …` — with what identifies each thing, which
relationships are one-to-many, what the derived terms mean, and what the values are actually
like. Every fact reads as a sentence, so a domain expert can check it without reading SQL,
and a query writer — human or agent — can be handed exactly the part of it a question
needs. The modelling method is [Object-Role Modeling](docs/01-conceptual-models.md), which
has done this since the 1980s; what is new here is deriving the layer from a real database
and measuring what it is worth.

## How it relates to a semantic layer, and how it differs

Semantic layers — Malloy, MetricFlow, LookML, Cube — are the same idea one level down:
definitions written once, above the tables, so every query uses the same *revenue* and the
same join path. They are the nearest relatives of this work, and a conceptual model can
generate one: a derived fact type *is* a metric definition, with its grain stated.

The differences are what the conceptual layer adds.

- **Derived, not authored.** A semantic layer is a file someone writes. This one is
  reverse-engineered from the schema *and the data* — keys and references where none are
  declared, value domains, identifiers, the schema inside JSON columns, the places the rows
  contradict the documentation — and then refined. You start from a draft, not a blank file.
- **Facts, not measures.** A semantic layer defines measures and dimensions over tables it
  takes as given. A conceptual layer describes the things themselves: what identifies a
  customer, that an assignment has one employee and one project, which values are optional.
  Measures follow from that; the reverse is not true.
- **Sentences, checkable by the people who know the business** — not YAML, not a DSL. The
  same sentences are what a query writer is shown.
- **Queries can be checked against it.** Because the model knows the cardinalities, a query
  that is well-formed and wrong — the fan trap that double-counts — can be refused with the
  reason, and any query read back in English before it runs.
  [`bench/malloy-probe`](bench/malloy-probe) puts this beside Malloy's approach.
- **Measured.** Blind writers, control arms, a corpus of 2,175 recorded queries, 163 findings
  with what each cost. Semantic layers are sold; this one is measured, and the measurements
  include the ones that went against it.

## The pieces

| | | |
|---|---|---|
| **The model** | ORM facts, constraints, definitions and a relational mapping in one JSON file (CCM), validated by a schema and verbalised into controlled English (FORML). Exports to NORMA's `.orm`. | [1](docs/01-conceptual-models.md), [2](docs/02-modelling-in-orm.md), [`core/`](core/) |
| **Reverse engineering** | Builds the model from any SQLite or PostgreSQL database: the catalogue for structure, the rows for what is not declared — keys and foreign keys (94% and 81% recall on BIRD's schemas with theirs stripped, at 97–100% precision), value domains, identifiers, JSON schema, profiling cautions — with a refinement report of what it guessed. | [4](docs/04-reverse-engineering.md), [`reverse/`](reverse/) |
| **The description** | What a writer is shown: `--schema`, narrowed to a question, in the model's sentences or with table, column, JSON field and foreign key beside each entry for a SQL writer. | [5](docs/05-the-toolchain.md) |
| **Querying, two ways** | *SQL*, written by the person or agent with the description beside them. Or *ConQuer* — H. A. Proper's 1994 conceptual query language — a path through the model's sentences, compiled to SQL for SQLite, DuckDB or PostgreSQL, read back in English, refused when the model says it would multiply what it sums. | [3](docs/03-writing-conquer.md), [6](docs/06-inside-the-compiler.md), [`conquer/`](conquer/) |
| **The MCP server** | The description and both runners for any agent: `describe_schema`, `run_sql`, `run_query`, `explain_query`, `build_model`, and a brief. Read-only. | [`mcp/`](mcp/README.md) |
| **The CLI, the diagram, the examples** | Every piece is a command with no dependencies; the model renders as an ORM diagram in the browser; Chinook and Northwind run end to end against reference SQL. | [5](docs/05-the-toolchain.md), [`render/`](render/), [`examples/`](examples/) |
| **The measurements** | The benchmark harnesses, every writer's answers, and the findings. | [7](docs/07-what-we-measured.md), [`bench/`](bench/) |

## What it is worth, measured

Every claim was tested with blind writers on public text-to-SQL benchmarks, with control
arms; [7 — What we measured](docs/07-what-we-measured.md) has the numbers and the method.

- **Written-down definitions are worth about +8 points** to a query writer — in plain SQL as
  much as in ConQuer, given the same sentences. The layer is the place to keep them.
- **Saying what identifies a thing and what is inside the documents was worth +11 of 180** on
  LiveSQLBench, to writers who had nothing but the model's description: every one of those
  questions had the right figures already, in the wrong column.
- **The query language is worth nothing measurable over SQL** — BIRD 71 against 70, the
  SQLite tier 82 against 85, the PostgreSQL tier 20 against 21 — at about 1.5× the tokens
  over a session. ConQuer is here for a query you want checked and read back, not for points.
- **Re-stating the schema does not help a writer who has the DDL.** SQL writers given the
  DDL, the knowledge base *and* the description scored 19 of 48 against 21 without it,
  returning the same rows on 23 of their misses. What they used was the JSON paths and which
  column other tables refer to a thing by; what they asked for and did not get was the
  profiling — domains, nulls, the three spellings — because those models were built without
  it. That is the open experiment (finding 163).
- **About a third of the benchmark gold is wrong**, in ways every arm hits identically. The
  ceiling on these benchmarks is the benchmark's.

So the layer earns its keep with what people wrote down and what the rows say, delivered to
the writer at the moment of asking — not with a new language, and not with the structure
said twice.

## Try it

```sh
./run-tests.sh                                     # fixture, model, suite
python3 reverse/reverse.py yours.sqlite -o out/ -n yours \
    --infer-domains --profile --infer-identifiers --infer-json
python3 conquer/conquer.py out/yours.ccm.json --schema --relational   # the description
python3 conquer/conquer.py out/yours.ccm.json --db yours.sqlite \
    "LIST n, s FROM Employee has EmployeeName n AND ALSO has EmployeeSalary s > 100000"

pip install mcp && python3 mcp/server.py --sqlite yours.sqlite    # the same, for an agent
```

Pure standard library on the main path; Python 3, no install step. `mcp` is the one
dependency, and only for the server.

## Documentation

**[docs/](docs/)** — seven pages, from zero: [What a conceptual model
is](docs/01-conceptual-models.md) · [Modelling in ORM](docs/02-modelling-in-orm.md) · [Reverse
engineering](docs/04-reverse-engineering.md) · [The toolchain](docs/05-the-toolchain.md) ·
[Writing ConQuer](docs/03-writing-conquer.md) · [Inside the
compiler](docs/06-inside-the-compiler.md) · [What we measured](docs/07-what-we-measured.md)

```
core/          the model format: spec, JSON Schema, shared index, validator, verbalisation
reverse/       relational catalogue and data -> the model, .orm export, refinement report
conquer/       the description (--schema), the query language -> SQL, --explain, --normalise
mcp/           the description and the runners as an MCP server
render/        model -> an ORM diagram in the browser
examples/      Chinook and Northwind, end to end, checked against reference SQL
bench/         the measurements, and the tooling that produced them
docs/          the documentation
reference/     the notes behind the design; the sources they cite are fetched or kept locally
```

## Status

Finished rather than abandoned: ~2,150 assertions, property tests over generated queries, a
round-trip proof that `--normalise` is a fixed point, a corpus of 2,175 recorded queries that
must compile to the same SQL and parameters after every change, and 163 recorded findings
with what each cost ([`bench/pilot/findings.md`](bench/pilot/findings.md)). It is **not** a
production query engine — the emitted SQL is readable and correct, not fast — and no NORMA
has ever opened a generated `.orm`.

Contributions welcome; [CONTRIBUTING.md](CONTRIBUTING.md) says what a claim has to satisfy
here, which is unusual enough to be worth reading first.

## Licence

Apache-2.0 ([LICENSE](LICENSE)). Nothing written by anyone else is distributed here: the 1994
report and its transcription, NORMA's schema, the benchmarks and every listing derived from
them, and the sample databases are fetched by script or kept locally. [NOTICE](NOTICE) says
where each comes from and under what terms.
