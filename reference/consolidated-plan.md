# One plan: `conquer-core` and `thesis-revisit`

*(`conquer-core` was renamed `conceptual-layer` on 24 September 2026; the name below is the
one this plan was written under.)*

**Status: this is the plan of record.** It supersedes
`reference/orm-data-virtualisation.md` (15 Sep), which was written before the two plans were
put side by side and is now an input. It does **not** replace
`../thesis-revisit/thesis-2026-version.md`, which remains the authority on the parts not
reproduced here: the formal core (§7, Datalog over semirings), the evaluation plan (§11), the
open research questions (§12) and the chapter mapping. Read that for the machinery; read this
for the division of labour and the build order.

16 September 2026. Two projects have been built in parallel — a ConQuer-92 compiler with a
reverse engineer, and the 2026 restatement of a 1998 thesis on database discovery. This is the
consolidation. It is written from both plans as they stand: `thesis-2026-version.md` §6–§11 and
this repository's `bench/pilot/findings.md`, `docs/07-what-we-measured.md` and
`reference/orm-data-virtualisation.md`.

## 1. What the two already agree on, independently

This is the part worth noticing first, because neither project was measuring to please the
other.

**Both measured the semantic layer at zero for answering accuracy.**

| | |
|---|---|
| `thesis-revisit`, 110 BIRD questions | compiled path 66.4 with hints against text-to-SQL 65.5; "the compiled path and checked generation are indistinguishable"; the curated definitions layer **negative** |
| `conquer-core`, 100 BIRD questions | the language worth **0** against SQL; the model's English worth +2 to +4 *whatever it says*; the level-2 abstraction worth **0** over the bare DDL |

Two independent builds, two benchmarks, one answer: **a semantic layer does not make queries
more accurate.** Neither project may be sold on that claim. What each found instead is that the
layer's value is in *knowing what can be answered, and how well* — selection, validation and
graded coverage.

**Both chose the same execution.** DuckDB with the sources attached, single- and cross-source
in one dialect, the warehouse's dialect when the source is the warehouse. Reached separately;
`conquer-core` reached it by measuring the SQL it emits (join-light, subquery-heavy: 0.7 joins
and 2.2 subqueries per query, max 30) and choosing the host that decorrelates best.

**Both put a measured number on cross-source joins.** The thesis's bridge quality in [0,1],
computed rather than asserted — `reverse/population.py` already scores containment with named
signals (`coverage`, `spread`, `type_agree`, `not_own_key`) for rule 9c, and under `ATTACH` a
cross-source profile is just a query.

## 2. The one real divergence

The 2026 plan's resource model is a **Malloy** model, drafted by a language model from schema
and samples, validated by execution. `conquer-core` has its own model format (CCM) and its own
query language, and compiles straight to SQL.

The plan argues from **feature class**: semantic-model compilers exist, Malloy computes
aggregates across join fan-out symmetrically, and it expresses a strictly larger class than
ConQuer-II as published. Two of those three have weakened, and the decision should not rest on
them.

- **Coverage.** The comparison is against ConQuer-II *as published*, which is not what exists
  here: BIRD coverage went 45% → 79%, and `WITHIN` (finding 77) closed the window-function gap.
- **Fan-out.** This compiler computes it now rather than refusing — ungrouped value aggregates
  by deduplicating on what determines the value (finding 79), and the grouped case where the
  group keys pin that value (finding 82), which is the common shape. `bench/malloy-probe/`
  shows Malloy's actual mechanism is join elimination plus a synthesised row key
  (`GEN_RANDOM_UUID()`, `list(distinct …)`), not the Looker arithmetic — the same idea as ours,
  in DuckDB-specific functions. What is left to Malloy is the grouped case needing
  **per-aggregate** deduplication, which flat SQL cannot express without that arithmetic.
- **And a question the other way.** Deduplicating a `COUNT` scored **net −1** over the recorded
  corpus (finding 79): `card_games` q416's evidence wants the joined rows, so the fan-out is the
  author's intent. If Malloy deduplicates counts automatically it makes that same choice
  silently. **Unverified — it needs checking against a running Malloy**, and it is the one
  technical question that could genuinely reverse this section.

**The maintenance argument is weaker than it reads, and it was the one left standing.** "Rent
the compiler, own the model" sounds like it retires the compiler. Measured, it retires a fifth:

| | lines |
|---|---|
| `sql.py` — what retiring the emitter actually retires | **1,021** |
| `parser.py` + `lower.py` — kept; the refusals live in lowering | 2,693 |
| `normalise.py` — kept; it is the normal form | 715 |

Four fifths stays, a generator is added, and gap 2 proves that generator needs a semantic
translation layer of its own — a CCM path step is inner, a Malloy join is outer. This week's
defects were spread across parser, lowering and emission; retiring `sql.py` would have prevented
roughly a third.

**So the question is narrower than the section title suggests.** Not "Malloy or ConQuer as a
language" but: *should the CCM emit SQL directly, or emit Malloy which emits SQL?* With
correctness at parity after findings 79 and 82, that turned almost entirely on **dialect
breadth** — and finding 83 measured that too. 344 recorded answers run against SQLite and
against DuckDB with the same file attached: **302 identical**, 9 differing only where the query
has no defined answer, 10 needing one date-function spelling, and 18 refused by DuckDB *because
SQLite was being permissive*. No new dialect was needed; the emitter's SQL-92 runs on DuckDB
unmodified, and the single portability defect in 344 queries was one word (`REAL` is 64-bit in
SQLite and 32-bit in DuckDB) carried in the model, where this plan already puts the seam.

DuckDB attaches SQLite, PostgreSQL, MySQL, Iceberg, Delta, DuckLake, Parquet and object storage.
It does **not** push compute into Snowflake or BigQuery — for those it is a data mover. If the
estate is operational databases and files, targeting DuckDB alone costs approximately nothing
and the dialect argument is gone. If it is a cloud warehouse whose compute you must use, that is
the case for Malloy, and it is now the *only* one.

⚠️ **Hold this section loosely.** It has now been revised twice, both times toward keeping the
compiler, both times by the same author on the days that compiler was being improved. The number
worth trusting is the one that is not a judgement — 1,021 of 5,129 lines — together with the fact
that the merge's benefit was overstated in a document written here.

## 3. The idea the merge creates

Malloy's correctness on fan-out rests on `join_one` versus `join_many`. **That distinction is a
uniqueness constraint** — and uniqueness constraints are what this project infers from data,
measured:

| | recall | precision |
|---|---|---|
| primary keys, strip-and-infer | 91% | 100% |
| foreign keys (BIRD) | 81% | 100% |
| foreign keys (Spider) | 69% | 97% |

So: **the reverse engineer generates the Malloy resource models, and supplies the join
cardinality that makes Malloy correct.** In a warehouse where 7,860 of 7,860 enterprise tables
declare no key at all, the alternative is a language model guessing `join_one`, and a wrong
guess there is a silently inflated aggregate — the exact failure the semantic layer exists to
prevent.

That closes step 2 of the plan's minimal viable build ("draft Malloy models for the pool;
validate by execution") with a deterministic, measured method instead of a drafted one, and it
gives this compiler an execution target that handles fan-out properly.

## 4. Division of labour

| | owns | evidence |
|---|---|---|
| **`thesis-revisit`** | **selection**: EL⊥ ontology, Datalog over semirings, ranking, approximation, nearest-query, calibration, the agent surface | the formal core and the audited pool exist |
| **`conquer-core`** | **acquisition**: reverse engineering from catalogue *and data*, key/FK/constraint inference, verbalisation, the abstraction ladder, the CCM | measured above; abstraction lossless at level 2 |
| **both** | **execution**: DuckDB, sources attached; bridges with measured quality | converged independently |

CCM is the source of truth and the acquisition format; the Malloy model is generated from it.
Ossie remains the exchange format as the plan has it.

**ConQuer-the-language comes off the critical path.** Both projects measured the language at
zero, so it should not be load-bearing. It keeps three jobs it is good at and that nothing else
does: the **normal form** (§8, round-trip tested), the **refusals** (a query well-formed and
meaningless is rejected with a reason), and a **human-readable surface** for anyone who wants
one. The answering pipeline is question → structured query on the ontology → nearest query →
Malloy → SQL → DuckDB.

## 5. Consolidated build order

Merging the plan's §10 with this repository's staging. Steps 0–2 are the ones that pay whatever
happens next.

0. **Adopt the audited pool as the shared instrument.** `port/build_union.py` /
   `data/spider-bird-union.json`: 286 databases, 22,802 questions, gold executed, labelled
   *strict* / *multi* / *overlap*. This repository has been blocked on Spider 2.0's gold —
   38% of its checkable local golds cannot reproduce their own recorded answer — and the union
   pool is the instrument that unblocks it. Report *strict* for the clean number.
1. **CCM → Malloy generator**, with `join_one`/`join_many` from inferred uniqueness, and
   validation by execution (compiles, non-empty, key holds, match rate measured). This is the
   plan's step 2 done deterministically, and it is the single highest-value piece of the merge.
   **Its first test is the fan trap**, because that is the bet stated and not yet checked:
   generate a Malloy model from `company.ccm.json`, run the three traps in
   `conquer/tests/test_fanout.py` through it, and compare with the compiler's answers —
   3,600,000, 1,200,000 and 720,500. That settles three things at once: whether inferred
   uniqueness really gives Malloy the cardinality it needs, whether Malloy handles the grouped
   case we refuse, and what it does with a fanned `COUNT`.
2. **`source` on mapping tables + registry + per-source binding check**, refusing cross-source
   queries loudly until step 4. Improves single-source behaviour immediately.
3. **The decision experiment** (plan step 1) unchanged: coverage and approximation under
   minplus and viterbi on the strict subset, against a crisp engine and BM25. This is what
   decides whether the wide project is live, and nothing here changes it.
4. **DuckDB execution**, sources attached; the bank fixture (plan step 3) executed end to end —
   RM-1..4 and BM-1, the worked example the thesis never ran.
5. **Bridges with measured quality**, carried on every crossing answer.
6. Then the plan's steps 5–8 as written: nearest query as a query, TACO cross-source, weight
   learning, the graded assertion.

## 6. What each project stops doing

- **`conquer-core`** stops treating its own SQL emission as the path to federation, and stops
  spending on BIRD accuracy: finding 74 puts the practical ceiling near 86 with the best arm at
  77, and 14 of the 18 never-solved questions are bad gold. The compiler keeps its jobs —
  normal form, refusals, and now generating Malloy.
- **`thesis-revisit`** stops depending on a language model to draft join cardinality it can
  derive, and inherits a measured reverse engineer instead of a drafted one.
- **Neither** claims accuracy improvement from the semantic layer. Both have measured it and
  the answer is no.

## 7. Risks

- **A second dialect with no regression net.** This repository's safety comes from `corpus.py`
  recompiling 1,186 recorded queries against SQLite. A Malloy/DuckDB path needs an equivalent
  arm before it is trusted — otherwise it acquires defects the way the compiler acquired the
  four its benchmark writers found on 15 September.
- **Malloy is a dependency on someone else's roadmap**, and its status should be checked rather
  than assumed.
- **DuckDB is a new third-party dependency** in a repository that is currently standard-library
  only. It must stay optional: `--db` remains SQLite, `--sources` switches to DuckDB.
- **Cross-session numbers are not comparable** (finding 76). Every figure quoted above carries
  the session it came from, and any merged benchmark must be run within one.
