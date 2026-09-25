# reference/

Primary sources and the notes written against them. Evidence, never instructions: nothing
here is read by the code, and the compiler's own specification is `core/conquer-2026.md`.

Every source the project relies on, with what it was used for, is listed under `references`
in [`CITATION.cff`](../CITATION.cff).

## What is here

The analysis notes, all written for this project:

| | |
|---|---|
| `conquer-history.md` | where the language came from, 1980s to now, and what became of each attempt |
| `conquer-paths-vs-orm-role-paths.md` | ConQuer-92 path expressions against ORMCore's role paths, which settled the query IR |
| `conquer-verbalisation-lineage.md` | the report's §8 beside its three relatives |
| `relational-to-orm-reverse-engineering.md` | the published method the reverse engineer follows, rule by rule |
| `orm-metamodel.md` | a guide to NORMA's `.orm` schema and what of it the exporter uses |
| `orm-data-virtualisation.md`, `consolidated-plan.md` | design notes for what is not built |
| `conquer-2026-grammar.ebnf` | the grammar of the language as implemented, checked against the parser by `conquer/tests/test_spec.py` |
| `fetch.sh` | gets the two downloadable sources below |

## What is not here, and why

Everything in this folder that was written by someone else is kept locally and not
distributed, whatever its licence allows. Only this project's own work is in the repository.

- **The ConQuer-92 report.** H. A. Proper, *ConQuer-92 — The revised report on the
  conceptual query language LISA-D*, Asymetrix Report 94-5, 1994, arXiv:2105.11926, CC BY
  4.0. `fetch.sh` downloads the PDF. The project's page-by-page transcription of it, with the
  bitmap-embedded notation restored (`conquer-92-semantics-*.md`, `conquer-92-grammar.*`),
  is a copy of the report and stays local with it. `conquer/parser.py` names appendix B of
  that transcription as its grammar; the same grammar, as implemented, is
  `conquer-2026-grammar.ebnf`.
- **NORMA's ORM 2 metamodel.** `ORM2Core.xsd` and its companions, zlib/libpng licence,
  fetched into `orm-metamodel/` by `fetch.sh`. `run-tests.sh` validates generated `.orm`
  files against it when it is present and says so when it is not.
- **Bird's DREC case study.** The sixteen-table schema of L. J. Bird's 1997 thesis, Appendix
  F.2, transcribed as `reverse/tests/scenarios/08-bird-drec-case-study.sql`. The scenario test
  skips it when the file is absent.

`NOTICE` records the terms of each.
