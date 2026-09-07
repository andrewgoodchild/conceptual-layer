# `bench/` — head to head on BIRD

Full write-up with the per-question agreement chart: **`notes.html`** (also published at
<https://claude.ai/code/artifact/06561149-4c3b-4b9a-8573-cef64f7e21d3>).

Does routing a question through a reverse-engineered **conceptual model** help an LLM answer
it, compared with writing SQL straight from the DDL?

```
./fetch.sh    # BIRD mini-dev: 500 questions with gold SQL, 11 SQLite databases (800 MB)
./run.sh      # reverse engineer, then score both arms against the gold SQL
```

Two arms answer the same question against the same database:

| | |
|---|---|
| **A · direct** | an LLM writes SQL from the DDL and the question |
| **B · conquer** | an LLM writes ConQuer-92 from the reverse-engineered model, and `conquer/` transpiles it |

Scored the way BIRD scores: execution accuracy against the gold query's result set.

## Result

70 questions, two databases — `california_schools` (30, mostly arithmetic over a wide
denormalised table) and `toxicology` (40, mostly structural navigation over molecules, atoms
and bonds).

| | direct | conquer |
|---|---|---|
| Questions ConQuer can express | 30/70 → **50/70 (71%)** | |
| Accuracy within that | 29/50 (58%) | **31/50 (62%)** |
| All 70 | **40/70 (57%)** | 31/70 (44%) |

The first row is the real change. Coverage went from 43% to 71% once the operators the 1994
report already specified were implemented — scalar expressions, grouped aggregates, `AS`,
the function library, and `OPTIONALLY` for an optional traversal.

**The accuracy comparison is no longer blind and should not be read as one.** The ConQuer arm
was revised twice after seeing which queries failed to compile, and rewritten for the twenty
questions that only became expressible later; the direct-SQL arm was written once, blind, and
never touched. The one subset where nothing was revised is `california_schools`' original ten:
there the two arms remain **6 and 6, question for question**, which is the same tie the first
run found.

Read the coverage number as a result and the accuracy number as an observation.

## What the first run measured

On the original blind comparison — 30 questions, before any of this work — the two arms were
not merely equal but **identical question by question**: the same 17 right, the same 13 wrong,
across two databases of opposite shape, with zero disagreements. That finding stands, and it
is what motivated everything since: the query language was not the bottleneck.

## Why the 13 shared failures failed## Why the 13 shared failures failed

Not one is attributable to the query language. Every one is upstream — reading the question,
reading the schema, or a convention of the benchmark.

| Cause | Questions | |
|---|---|---|
| Stored column vs. the evidence's formula | 62, 77, 85 | `Percent (%) Eligible Free (K-12)` holds a **fraction**; the evidence defines the value as `Free Meal Count * 100 / Enrollment`, a **percent**. A factor of 100, so `< 0.18` selects 201 rows instead of 1. |
| Gold projects columns the question did not ask for | 17, 87, 215 | Q17 asks for charter numbers; gold returns the number, the score *and* a `RANK()`. Same rows, different arity, scored wrong. |
| NL ambiguity resolved differently | 26, 213, 247 | "between atoms A and B" is symmetric and gold ORs both directions; "elements of atoms that cannot bond" — gold excludes *elements* seen bonded anywhere, not *atoms*. |
| Benchmark identifier conventions | 239, 242 | "atom 19" means `SUBSTR(atom_id,-2) = '19'` across every molecule, not `TR000_19`. |
| Join-path choice | 27, 207 | Gold uses `LEFT JOIN` where the question does not say so; and for Q207 joins atoms by *molecule* rather than through the bond. |

The one language-specific defect the run exposed did not change any score, because the direct
arm failed the same question for an unrelated reason: on Q27 the ConQuer arm returned **zero**
rows because `core/binding-sql92.md` §6.1a makes an `exit` assert the role is filled, and the
question needs schools that have *no* `ClosedDate`. The CCM supports optional traversal
(`join: "outer"`); **the surface language has no syntax to ask for it.** That is a real gap.

## What the first toxicology run exposed

The first pass scored **3 / 17** on toxicology, against direct SQL's 11. Eleven of the twelve
failures were one cause: `connected(atom_id, atom_id2)` derives as a **ring** fact type —
`Connected: Atom | Atom` — and nothing in the query text could say *which* of the two roles was
meant. Appendix B.2 of the transcribed grammar has `<role reference> ::= [<postfix>] <role
name>` for exactly this; it had never been implemented, and `reverse/derive.py` was not naming
roles at all.

Implementing it (role names in `derive.py`, a `RoleSpec` in the parser, role-directed steps in
the lowering) took toxicology from 3/17 to 11/17. The numbers above are the second pass.

**That second pass is not blind.** The ConQuer arm was revised after seeing which queries
failed to compile; the direct arm was written once and never revised. The revision fixed
*tooling* gaps rather than answers — no query was changed after seeing a wrong result, only
after seeing a parse error — but the asymmetry is real and the 3/17 figure is the honest blind
number for that database.

## Caveats worth stating plainly

- **One model wrote both arms.** There is no cross-model variance here, and the author of the
  ConQuer implementation wrote the ConQuer. The clean per-question agreement is evidence
  *against* that biasing the result, but it does not eliminate it.
- **n = 70**, two databases. The coverage figure is corroborated by the feature profile over
  all 500 questions; the accuracy figure is not.
- **Arm A is not a serious text-to-SQL baseline.** Published BIRD systems use schema linking,
  retrieval and self-correction. 57% is in the right region for a single-pass answer, but this
  is a comparison between two arms, not a leaderboard entry.

## Files

| | |
|---|---|
| `harness.py` | Runs both arms and the gold query, compares result sets, reports by difficulty and by failure stage. |
| `california.json`, `toxicology.json` | The 70 questions with both arms' answers, and a reason recorded for every question ConQuer cannot express. |
| `results-*.json` | Scored output, including the SQL the transpiler produced. |
