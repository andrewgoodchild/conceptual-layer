# conceptual-layer

**A description of what your database means, derived from the database itself, for the
people and agents who query it — with the measurements of what it is worth.**

```
Fund               identified by FundProductnum
                   other tables refer to it as performance.productref, holdings.instrumentref,
                   bond_allocations.fundlink — five of them by the ticker, not the key
FundRiskMeasures   a JSON document; inside it: alpha_3y, alpha_5y, beta_3y, volatility_3y ...
CaseStatus         holds 'Certified', 'certified', 'CERTIFIED' (a filter must spell one exactly)
NetWorth           Client has NetWorth IFF ... assets minus liabilities (a definition, as a sentence)
```

A schema says how data is *stored*. It does not say which of three id-shaped columns is the
one a person means by "the customer", what is inside an undocumented JSON column, that a
status is spelled three ways, or what *net worth* means here. Text-to-SQL systems paper over
that gap with prompts; this repository writes the missing knowledge down, as a model it
builds from the database and checks against the rows, and hands it to whoever is writing
the query.

## What it is

**A conceptual model**, in [Object-Role Modeling](docs/01-conceptual-models.md): the business
as *facts* rather than tables — `Employee has EmployeeSalary`, `each Employee has at most one
Department`, `Client has NetWorth IFF ...` — in sentences a domain expert can read and
reject. It carries what a schema cannot: what identifies each thing, which relationships are
one-to-many, what a derived term means, what the values are actually like.

**Derived, not authored.** The reverse engineer builds the model from the catalogue and the
data: keys and references where none are declared, value domains, identifiers, the schema
inside JSON columns, and the places the rows contradict their own documentation
([4](docs/04-reverse-engineering.md)). You refine it; you do not start from a blank file.

**Delivered to whoever is asking.** `describe_schema`, narrowed to a question, in the model's
sentences or with the table, column, JSON field and foreign key beside each entry for a SQL
writer; through the CLI, or through the [MCP server](mcp/README.md) to any agent.

**And a query language on top, if you want one checked.** ConQuer (H. A. Proper's 1994
report, on Halpin's ORM) writes a query as a path through the model's sentences; the
compiler supplies the joins, reads the query back in English, and refuses the fan trap that
double-counts. Three engines from one query: SQLite, DuckDB, PostgreSQL.

## Beside the semantic layers you know

Malloy, MetricFlow, LookML and Cube define measures and joins by hand, in their own files,
for their own query engines. This one differs in three ways. The layer is *derived* from the
schema and the rows and then refined, not written from scratch. It speaks in *sentences* —
identification, cardinality, definitions — that a person who has never seen SQL can check.
And it was *measured*: blind writers, control arms, a corpus of 2,175 recorded queries, 163
findings with what each cost. [`bench/malloy-probe`](bench/malloy-probe) puts the two
approaches to the fan trap side by side.

## What the measurements say

Every claim was tested with blind writers on public text-to-SQL benchmarks, with control
arms; the numbers are in [7 — What we measured](docs/07-what-we-measured.md).

- **Written-down definitions are worth about +8 points** to a writer — in ConQuer *and* in
  plain SQL, given the same sentences. The model is the place to keep them.
- **Saying what identifies a thing and what is inside the documents was worth +11 of 180**
  on LiveSQLBench, to writers who had nothing but the model's listing: every one of those
  questions had the right figures already, in the wrong column.
- **The query language is worth nothing measurable over SQL**, three times running: BIRD 71
  against 70, LiveSQLBench's SQLite tier 82 against 85, its PostgreSQL tier 20 against 21 —
  at about 1.5× the tokens over a session, for the primer to read and the listing to search.
- **Re-stating the schema does not help a SQL writer who has the DDL.** With the DDL, the
  knowledge base *and* the description in relational terms, SQL writers scored 19 of 48
  against 21 without it, returning the same rows on 23 of their misses. What they used was
  the JSON paths and which column other tables refer to a thing by; what they asked for and
  did not get was the profiling — domains, nulls, three spellings of a status — because
  those models were built without it. That experiment is open (finding 163).
- **About a third of the benchmark gold is wrong**, in ways every arm hits identically. The
  ceiling is the benchmark's.

So the layer's measured value is in what people wrote down and what the rows say, delivered
to the writer — not in the language, and not in the structure said twice.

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
conquer/       the description (--schema), and the query language -> SQL, --explain, --normalise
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
