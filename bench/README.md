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
| Questions ConQuer can express | 30/70 → **53/70 (76%)** | |
| Accuracy within that | 29/53 (55%) | **34/53 (64%)** |
| All 70 | **40/70 (57%)** | 34/70 (49%) |

The first row is the real change. Coverage went from 43% to 74% once the operators the 1994
report already specified were implemented — scalar expressions, grouped aggregates, `AS`,
the function library, and `OPTIONALLY` for an optional traversal — and three defects the
re-measurement itself turned up were fixed.

### What re-measuring changed

The models under `models/` had been generated before `standard_functions()` existed and
carried `functions: []`, so several recorded "cannot express" reasons were stale rather than
true. Regenerating and re-auditing moved two questions into scope, and both scored correct:

- **Q25** — recorded as needing `GROUP BY` with `HAVING` over an aggregate. That has worked
  since HAVING routing landed. Its `LIKE 'Riverside%'` is expressible as
  `substr(dn,1,9) = 'Riverside'`.
- **Q281** — recorded as needing a pattern on the identifier. `substr` and `length` are in
  the function library; `substr(a,-1) = '4' AND length(a) = 7` is a direct translation.

A third, **Q28**, was recorded as needing arithmetic inside an aggregate — which works. The
real blocker was a defect: an aggregate over an expression reusing the enclosing block's
variables emitted a **FROM-less correlated subquery**, rejected by SQLite as a misuse of
`AVG`. Fixed (below); Q28 is now in scope and scored correct on the first attempt, with no
tuning.

One reason was wrong while the question stays out of scope, now recorded against the blocker
actually found rather than the one guessed:

- **Q234** — `substr` and `concat` cover the identifier matching. The real blocker is
  needing both directions of the `Connected` ring fact type in one condition. (Its gold is
  also mis-parenthesised, `A AND B OR C`, and returns 1041 rows for one molecule's bonds.)

Regeneration alone changed no score: the stale library blocked *new* questions rather than
breaking answered ones.

### Three bugs the re-measurement found

**A conjunction routed whole into `HAVING`.** A condition mixing a grouped aggregate with
a plain column — `c > 400 AND substr(dn,1,9) = 'Riverside'` — was routed **whole** into
`HAVING`, because the conjunction as a unit named an aggregate. SQL does not reject a bare
column in `HAVING`; it evaluates it against an arbitrary row of each group, so the query
returned 1 row where the gold returned 6, with no error. Conjunctions are now split and each
part routed on its own, which is sound because `AND` distributes across the two clauses.
`conquer/tests/test_operators.py` covers it.

**An ungrouped aggregate with no bag to range over.** `THE AVERAGE (k - a)` aggregates an
expression over variables the *enclosing* block bound, so lowering walked no path and the
aggregate's block came out empty — the emitter wrote `(SELECT AVG(outer.x - outer.y))`, a
subquery with no `FROM`, aggregating the enclosing row. Without a `GROUPED BY` an aggregate
is uncorrelated, so it now ranges over a copy of the enclosing block's derivation, conditions
included: "the average difference for locally funded schools" has to keep the funding-type
filter or it averages the wrong population. This is what moved Q28 into scope.

**A node joined to nothing, rendered as a cartesian product.** `LIST e, c FROM Atom has
AtomElement e AND ALSO THE COUNT OF Atom GROUPED BY e AS c` emitted `FROM atom AS atom1, atom
AS atom2` with no join condition, counting (atoms with element e) × (all atoms) and saying
nothing. `core/validate.py` has always rejected this as `rooted`; the compiler was emitting
SQL for IR its own validator failed, because `test_lowered_valid.py` only checks a fixed list
of queries and this shape was not among them. The invariant is now enforced at lowering, so
the refusal names the fix — bind a variable and count that.

A fourth, smaller one: two paths reaching the same fact from the same row joined its table
twice under two aliases. Sound but wasteful; the join is now reused when the target is
reached by its own identifying columns, which is what makes it functional and the second copy
redundant.

**The accuracy comparison is no longer blind and should not be read as one.** The ConQuer arm
was revised three times after seeing which queries failed to compile, and rewritten for the twenty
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

The one language-specific defect the first run exposed did not change any score, because the
direct arm failed the same question for an unrelated reason: on Q27 the ConQuer arm returned
**zero** rows because `core/binding-sql92.md` §6.1a makes an `exit` assert the role is filled,
and the question needs schools that have *no* `ClosedDate`. The CCM supported optional
traversal (`join: "outer"`) but the surface language had no syntax to ask for it. That gap is
closed: `OPTIONALLY has X` is the prefix B.2 leaves room for, and Q25's answer above uses it.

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

## What is left, and what it is worth

Of the 17 questions still out of scope:

| | |
|---|---|
| **14** | **top-N** — `ORDER BY … LIMIT n`, six of them the argmax shape (`GROUP BY x … ORDER BY count DESC LIMIT 1`), two needing `OFFSET` |
| 1 | window function (`RANK() OVER (PARTITION BY …)`) |
| 1 | both directions of a ring fact type in one condition (Q234 above) |
| 1 | a multi-part question whose gold answers only half of it |

Top-N is 82% of what remains, and it is closer than it looks: **ordering by an aggregate
already works.**

```
LIST e, c FROM Atom has AtomElement e AND ALSO THE COUNT OF Atom GROUPED BY e AS c
             ORDERED WITH c DESCENDING
→ … GROUP BY atom1."element" ORDER BY COUNT(…) DESC
```

Only the row limit is missing. Adding it would take this sample to **67/70 (96%)**. The work
is not the SQL — it is that ConQuer-92 has no such construct to implement: §6.13 defines only
Ω, which sorts and no more, and the grammar's `HEAD`/`TAIL` are sort *keys* naming the ends of
the path, not a limit. So it needs a new construct, sited alongside Ω as a presentation-level
extension rather than a path operator, plus a tie-breaking rule the report never had to write.

## Caveats worth stating plainly

- **Q25's answer was tuned against the gold output.** It was written, run, found to return 1
  row against gold's 6, and revised twice — once by fixing the WHERE/HAVING split in the
  compiler, once by adding `OPTIONALLY` so schools with a null funding type survived. The
  compiler fix stands on its own (it is a defect either way, with its own regression test),
  but the query itself was fitted to a known answer and should not be read as a blind result.
  Q281 was written once and matched first time.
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
