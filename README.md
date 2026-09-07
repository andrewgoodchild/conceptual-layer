# conquer-core

A compiler from **ConQuer-92** — the conceptual query language of H.A. Proper's 1994 Asymetrix
report — to SQL, over an ORM conceptual schema.

The report promised an SQL-92 mapping and never delivered one, so the back end is designed
here rather than transcribed. `refererence/` holds the primary sources, including a full
transcription of the report's 87 pages, because the PDF renders every formula as per-glyph
bitmaps.

```
core/         the Common Core Model: the spec, its JSON Schema, a shared index, a validator
refererence/  primary sources and transcriptions -- evidence, never instructions
reverse/      relational catalog -> draft ORM model, .orm export, refinement report
conquer/      ConQuer-92 -> SQL, a runner, and `--explain`
render/       CCM -> an ORM 2 diagram in the browser
examples/     Chinook and Northwind, end to end, checked against reference SQL
bench/        a head-to-head against BIRD: conceptual model vs direct text-to-SQL
```

## Running it

```sh
./run-tests.sh          # fixture pipeline, reverse-engineering rules and scenarios,
                        # every ConQuer operator, and the verbalisation report
./examples/run.sh       # Chinook + Northwind: derive, validate, render, query
./bench/run.sh          # the BIRD comparison (needs bench/fetch.sh first, 800 MB)
./refererence/fetch.sh  # restore the two downloaded reference files
```

## The pipeline

```
SQL catalog ─► draft .orm ─► refine in NORMA ─► refined model
                                                     │
ConQuer-92 text ─► AST ─► Common Core Model block ─► SQL ─► rows
                    │                                   
                    └─► --explain: the query in English, and how it was interpreted
```

## What is known, and what is not

- 189 tests pass: 35 reverse-engineering rules, 7 messy-schema scenarios, 80 ConQuer
  operators, 29 verbalisation assertions, 38 queries checked against reference SQL.
- Generated `.orm` validates against the vendored `ORM2Core.xsd`. **No NORMA has opened one.**
- ConQuer's implemented subset expresses **79%** of BIRD's 500 gold queries. The remaining
  gap is top-N, which ConQuer-92 does not define — §6.13 puts ordering outside the algebra.
- On the questions it can express, routing through a machine-derived conceptual model scored
  **exactly the same as writing SQL directly**, question for question. See `bench/README.md`;
  the errors that remain are about understanding the domain, not the query language.
