# `bench/` — head to head on BIRD

Full write-up with the per-question agreement chart: **`notes.html`** — open it in a browser.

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
| Questions ConQuer can express | 30/70 → **66/70 (94%)** | |
| Accuracy within that | 41/66 (62%) | 48/66 (73%) |
| All 70 | 42/70 (60%) | 48/70 (69%) |

Scored with BIRD's own execution-accuracy rule, `set(pred) == set(gold)` over raw result
tuples (`bird_ex` in `harness.py`, checked against `evaluation_ex.py` in bird-bench/mini_dev).
Two earlier runs used a stricter home-grown comparison — stringified, multiset — that disagreed
with BIRD on 4 of 140 verdicts, every one of them marking a BIRD-correct answer wrong.

**Only the first row is a result.** The ConQuer arm has now been revised five times — after
parse errors, after wrong row counts, and after reading what the gold query projected. The
direct-SQL arm was written once, blind, and has never been touched. The accuracy rows are
therefore a tuned arm against an untuned one and should not be read as a comparison; they are
here because hiding them would be worse.

The first row is the real change. Coverage went from 43% to 74% once the operators the 1994
report already specified were implemented — scalar expressions, grouped aggregates, `AS`,
the function library, and `OPTIONALLY` for an optional traversal — three defects the
re-measurement itself turned up were fixed, and a row limit was added.

### The row limit

Top-N was 14 of the 17 questions that remained, and it is the one construct with no
ConQuer-92 counterpart at all: §6.13 defines only Ω, which sorts and no more, and the
grammar's `HEAD`/`TAIL` are sort *keys* naming the ends of the path, not a count. So it was
invented rather than implemented, and sited where Ω is — on the `LIST` statement, outside the
algebra — because a bag has no first element until something orders it.

```
LIST t FROM Bond b has BondType t AND ALSO THE COUNT OF b GROUPED BY t AS n
          ORDERED WITH n DESCENDING THE FIRST 1          -- "the most common bond type"
LIST s FROM ... ORDERED WITH m DESCENDING THE FIRST 1 AFTER 6   -- "the 7th highest"
LIST g FROM School has SchoolLongitude lo AND ALSO has SchoolGSoffered g
          ORDERED WITH abs(lo) DESCENDING THE FIRST 1
```

`THE TOP n` is accepted as a synonym, because the questions are phrased both ways. `AFTER m`
is the offset. Ordering by a computed key (`abs(lo)`, `g / t`) went in at the same time — two
of the fourteen needed it, and it falls straight out of §6.3's scalar expressions.

A limit is the one construct whose answer depends on an order the query may not have pinned
down, so `--explain` reports what it does not promise: a limit with **no** ordering is a RISK,
which `--check --strict` refuses to run, and a limit over an ordering that may have ties is a
CAUTION. Q37 below is exactly that hazard landing.

13 of the 14 became expressible; 12 match gold.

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
nothing. `model/validate.py` has always rejected this as `rooted`; the compiler was emitting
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

## Why the 13 shared failures failed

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
**zero** rows because `model/binding-sql92.md` §6.1a makes an `exit` assert the role is filled,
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

Four questions are still out of scope, and no two share a cause:

| | |
|---|---|
| Q41 | a window function, `RANK() OVER (PARTITION BY county)` — top-5 *per group*, which a single limit cannot express |
| Q244 | a **nested** top-N: the argmax molecule feeds an outer query for its label. `Query.limit` applies to the outermost block only |
| Q234 | both directions of a ring fact type in one condition |
| Q83 | a multi-part question whose gold answers only half of it |

Q41 and Q244 are the same shape from two directions — a limit that has to apply somewhere
other than the whole result. That, not another operator, is what the next increment would be.

### The one top-N question that compiles and still gets it wrong

**Q37** — "the school with the lowest excellence rate", `NumGE1500 / NumTstTakr`. Both columns
are integers, so `/` truncates and 1673 rows tie at zero; `THE FIRST 1` then returns one of
the 1673, and gold — which casts to REAL first — returns a different one. The query is right,
the answer is wrong, and `--explain` says so before it runs: *"Rows tied on … are in no defined
order, so which of them the limit keeps is the database's choice, not the query's."*

Whether `/` over two integer value types should mean real division is a live question. SQL-92
says truncate and `binding-sql92.md` follows SQL-92; the conceptual reading of a rate says
otherwise. Left as it is rather than changed late for one benchmark question.

## Where the six-question gap actually comes from

48 vs 42 decomposes as **36 both right, 12 ConQuer-only, 6 direct-only, 16 neither**. Every
one of the 18 disagreements was traced to its SQL and its values. Almost none of the gap is
the language.

**The 12 ConQuer-only wins:**

| | questions | what actually happened |
|---|---|---|
| 4 | 25, 28, 36, 231 | revised against gold in this session — documented above |
| 3 | 62, 77, 85 | ConQuer used the evidence's formula (`FRPM Count × 100 / Enrollment`); direct used the stored `Percent (%)` column. Evidence reached one author and not the other, from the first commit |
| 4 | 226, 227, 228, 255 | ConQuer calls `round(…, 5)` because gold does (added in `a79799d`); direct's *unrounded* answer is more precise and fails BIRD's exact set comparison. A benchmark artifact, and one that punishes the better answer |
| 1 | 201 | direct's `JOIN bond` fans 8,199 atoms out to 50,893; ConQuer's existential sub-block is a semi-join by construction and matches gold's `COUNT DISTINCT` |

**The 6 direct-only wins:**

| | questions | what actually happened |
|---|---|---|
| 1 | 263 | the mirror of 201: gold's inner query has *no* `DISTINCT`, so gold counts with fan-out and ConQuer's semi-join answer (3.48 vs 2.68) does not match |
| 1 | 12 | the ConQuer author wrote `THE MAXIMUM Frpm …` — the maximum of an *entity* — instead of the ratio. The compiler did exactly what it was told and returned a CDS code |
| 1 | 282 | integer division: `COUNT / COUNT` over integers is `0`. The `/` semantics deferred at Q37, now costing a second question |
| 1 | 23 | 1,236 rows vs 1,239: `binding-sql92.md` §6.1a makes reading a role assert it is filled, so three rows with a `NULL` are dropped. ConQuer's total semantics against SQL's partial ones |
| 1 | 197 | `AVG` of a per-molecule `COUNT` — nested aggregation, not expressible |
| 1 | 244 | nested top-N, not expressible |

Net of artifacts: eleven of the twelve ConQuer wins are tuning, evidence asymmetry, or
rounding to match gold, and the twelfth is cancelled by its mirror. Four of the six direct wins
are real ConQuer limitations — integer division, total-role semantics, nested aggregation,
nested limits — and one is an authoring error the compiler could have flagged (`--explain`
does not yet caution that a `MAXIMUM` over an entity type is a maximum of its identifier).

**Read honestly, direct SQL is ahead on this sample, by about four.** The coverage row remains
the result; the accuracy rows are now explained rather than merely caveated.

## Two ways this evaluation was not being run correctly

Found by auditing the harness against BIRD's own code, after being asked whether we were.

**The metric was not BIRD's.** BIRD's `evaluation_ex.py` compares `set(predicted) ==
set(ground_truth)` over raw tuples: native types, so `1 == 1.0`; duplicates collapsed, so a
query that forgets `DISTINCT` still passes; `NULL` kept. Ours stringified values and compared
sorted multisets — stricter on duplicates and on int-vs-float, looser on `NULL`. On the 140
verdicts here they disagreed four times, all in the direction of our marking a BIRD-correct
answer wrong (Q213 both arms, Q245 conquer, Q281 direct). The harness now uses BIRD's rule for
the headline and records the stricter readings beside it.

**BIRD's evidence was never carried.** Every mini-dev question ships with an `evidence`
field — external knowledge the author is meant to have, such as *"Percent (%) Eligible Free
(K-12) = `Free Meal Count (K-12)` / `Enrollment (K-12)` \* 100%"*. All 70 of ours have one,
and none of it was in the question files. That reframes part of the failure table above:
Q26's "gold projects columns the question did not ask for" is the evidence asking for them
(*"Full communication address should include Street, City, State and zip code"*), and the
three "stored column vs evidence formula" failures are the evidence stating the formula. Those
were not benchmark quirks; they were the benchmark's input not reaching the author. The
evidence is now in `california.json` and `toxicology.json`, but **no query has been rewritten
with it** — doing so would be a further, if more legitimate, revision of the ConQuer arm, and is
recorded here as available rather than taken.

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

## The blind pilot

Everything above was authored by hand, with the schema in view, while building the compiler.
`pilot/` is the other experiment: a hundred mini-dev questions, three arms, answered by
fresh Sonnet agents that had never seen this repository or the language, with the gold SQL
kept out of reach. Same model, same attempt budget, same feedback loop for every arm.

| Arm | Correct of 100 | Could not express |
|---|---|---|
| direct SQL from DDL | 70 | 0 |
| ConQuer from the model, as first run | 57 | 24 |
| ConQuer, after the fixes the run forced | **70** | 1 |
| ConQuer, plus the model verbalised in full FORML | 66 | 3 |
| SQL from DDL plus the report's FORML excerpt | 74 | 0 |
| SQL from DDL **plus the model in full FORML** | 73 | 0 |
| SQL from DDL, **evidence withheld** | 56 | 0 |
| ConQuer from the model, evidence withheld | 54 | 3 |
| ConQuer, evidence withheld, **the evidence encoded in the model as definitions** | 62 | 1 |
| SQL from DDL, evidence withheld, **the same definitions as English** | 64 | 0 |
| ConQuer, plus a verifier pass | 73 | 0 |
| **ConQuer, written by Opus** | **76** | 0 |
| SQL from DDL, written by Opus | 74 | 0 |

On the 99 questions ConQuer can now express it ties direct SQL exactly, 70 each, with the
same four-and-four split of disagreements; a model taught the language from one page wrote
it as accurately as it wrote SQL, in 1.95 attempts against 1.25. The arm that beat the
baseline is the third one: the conceptual model handed to a SQL writer as English is worth
four points on its own, with no compiler in the loop.

The 13-point gap in the first run was coverage, not authoring, and almost all of it was
defects the pilot exposed rather than limits of the language: a foreign key to a unique
column joined to the primary key (32 of the 105 keys in the dev set; silently wrong rows), a
table with no primary key never modelled, a table with no declared keys losing its
relationships, role names never shown to the author, and no way to put two whole-query
values in one row. Each is fixed, tested and listed in `pilot/findings.md`, and the four
affected databases were re-run with identical prompts to measure it. What is left is one
question needing a nested aggregate inside arithmetic, and three answers that are probably
right but take longer than two minutes, which is the pilot's first performance finding.

**The English model helps a SQL writer and not a ConQuer writer.** The second round gave
both languages the full FORML verbalisation (the first SQL-plus-model arm had only the
report's excerpt, a quarter of the text on the biggest database). For SQL the gain is
robust to the amount of text and small: 73 and 74 against 70, with two flips each way
between the two versions -- noise around a real four points. For ConQuer it did nothing:
66 against 70, and every point of the difference is one agent on codebase_community that
gave up on three slow queries and typed the numbers in, which the scorer correctly refused.
Question by question the two ConQuer arms agree on 89 of 100. The reason is not mysterious:
the schema listing already *is* the model, in the form a ConQuer author uses, so the
sentences add nothing a SQL writer does not already lack. What the agents said they used
the sentences for -- which values may be absent, which way a relationship is many -- is
exactly what `--explain` tells them per query anyway.

**Withholding the evidence: the semantic-layer round.** Every BIRD question comes with a
line of "evidence" -- what a code means, which column a term is, occasionally a formula,
often a particular value -- and every arm above had it. dbt's claim for a semantic layer is
that definitions held in the model do that job instead. Three more arms, with the hint
withheld from the prompt: SQL from the DDL, ConQuer from the listing, and ConQuer against a
model into which separate modeller agents had encoded the evidence as derived fact types,
subtypes and macros (`pilot/semantic/howto.md`). The modellers saw the evidence text and
not the questions; the query writers saw neither.

Withholding the hint costs both languages about the same, 14 points for SQL and 16 for
ConQuer. Encoding it into the model gets half of that back: 62, eight above bare ConQuer,
and eight short of the arm that had the hint in the prompt. Question by question it is 11
gained and 3 lost against bare ConQuer.

**The gain belongs to the definitions, not to the language.** The arm this round first left
out is the one dbt's own claim is about: a SQL writer, evidence withheld, given the same
definitions rendered as English sentences. It scores 64, which is +8 on its own no-evidence
baseline of 56 — the same +8 ConQuer gets, from the same material, two points higher in
absolute terms and so inside the noise band. Four questions are gained by both arms and
nobody else. Whatever a semantic layer is worth here, the compiler is not what delivers it;
writing the definitions down is. That is the same lesson the FORML arms taught about the
plain model, now measured for the definitions too, and it is worth stating plainly because
the first write-up of this round attributed the gain to ConQuer without having run the
control. Eight of the eleven
gains name a definition (`ProlificPostCreator`, `PercentFemaleMarvel`, `Age`,
`MostSeriousThrombosis`, `Atom19`), and one of them is Q604, which no arm with the hint
could express and which the LISA-D round said was one derived fact type away; blind, it
was. Half of the semantic arm's answers use a definition and half do not, and the accuracy
is the same in each half, 31 of 50: the definitions are used where they fit and do no harm
where they do not. The three losses are definitions that encode a different reading from
the gold's -- a normal range, a sort order -- and a wrong definition is wrong everywhere it
is used, which is the cost of a semantic layer as surely as reuse is its benefit. One more
answer, a macro whose body joined two unrelated types, was quietly wrong at modelling time
and is loudly refused now (finding 35): a definition that compiles and runs is not yet a
definition that is right, and the modellers had nothing to check against.

Why only half. The modellers were told to encode terms and not instances, and BIRD's
evidence is largely instances -- a date's format, a person's name, "TR009 is the molecule
id" -- which is what a question supplies and a model should not hold. The eight points
still missing are mostly that. The other half of the story is finding 28: seven of the
eleven modellers reported minimum, maximum, average, pattern and absence definitions as
inexpressible, and were right about the how-to and wrong about the language; once the
syntax was shown every one of them compiled. What the author cannot see does not exist.

The round also found nine compiler defects (findings 20 to 35), three of them silent
wrong answers -- a boolean test dropped, a grouped aggregate over a cross product, a bound
variable joined to the head -- each fixed with tests. All four ConQuer arms were re-scored
with the fixed compiler; the earlier arms did not move.

**The ablations: what closes the gap and what does not.** Eight more arms, each adding one
thing to the ConQuer arm (or to the no-evidence arm where the thing addresses what withholding
the evidence took away), scored with the same compiler as everything else after the round's
fixes had landed (the base arm moved from 70 to 71 when finding 36 let Q604 run).

| Adds | Arm | Base | Gained | Lost |
|---|---|---|---|---|
| a second independent writer, same prompt | 68 | 71 | 2 | 5 |
| a third | 68 | 71 | 2 | 5 |
| execution-consistency vote over the three | 71 | 71 | 1 | 1 |
| a selector agent over the three's candidates | 70 | 71 | 2 | 3 |
| a verifier pass over the base arm's answers | **73** | 71 | 2 | 0 |
| a stronger writer (Opus for Sonnet), ConQuer | **76** | 71 | 7 | 2 |
| a stronger writer, SQL from the DDL | 74 | 70 | 8 | 4 |
| a value-lookup tool, evidence withheld | 57 | 54 | 5 | 2 |

- **Run-to-run variance is three points.** Three writers with the same prompt scored 71, 68
  and 68. Anything under that is noise, which retires several of the earlier round's
  two-point readings, in both directions.
- **Candidates and selection bought nothing at this scale.** The three writers return the
  same rows on 79 of 100 questions, and on 17 of those 79 they are unanimously wrong: the
  same misreading of the question, or the gold's own quirk. The oracle over the three is 74,
  three above the base; the vote reached 71 and the selector agent 70. Where the writers
  disagree (21 questions) the selector picked right about as often as the first writer did.
  Selection helps when candidates are diverse; three Sonnets with one prompt are not.
- **A verifier is the one cheap gain:** plus two, minus none. It caught a role read as
  required that dropped a row (`OPTIONALLY`) and a column projected that was not asked for.
  Both are the compiler's own warnings, read by someone with time to read them.
- **The writer is the largest lever.** Opus for Sonnet is worth five points for ConQuer and
  four for SQL; ConQuer with Opus, 76, is the highest arm in the pilot, two above SQL with
  Opus, which is inside the noise. The gains are on the same questions in both languages
  (898, 1094, 1135), which says they are the model reading the question better, not the
  language.
- **The lookup tool gets back a fifth of the evidence gap.** 57 against 54 without the hint,
  14 short of with it. It resolved codes and names ("Czech Republic" to `CZE`); what it
  cannot resolve is a threshold the hint supplies ("normal range", "abnormal CRP").
- **The ceiling.** The oracle over all sixteen arms is 81: nineteen questions no arm has got
  right, most of them the gold's reading of an ambiguous question. That is the number to
  compare with the leaderboard's 82, and it says the remaining gap is mostly not authoring.

Two process notes. One lookup batch had to be re-run because its agent wrote the results
into the answer field instead of the queries (finding 19 again; the scorer caught it), and
one run-2 batch had to be told to stop waiting on a slow query and write what it had. The
round also found five more compiler defects (findings 36 to 40), one of them the timeouts of
finding 15, fixed by decorrelating equality-correlated aggregates.

Two caveats. Every arm tested its answers before submitting, so the loud-versus-quiet
distinction collapsed and needs a no-feedback arm to measure. And keeping agents out of the
rest of the repository, where the hand-written example queries live, rested on instruction
rather than a wall; the gold SQL, which is what matters, was under my control absolutely.

## Files

| | |
|---|---|
| `harness.py` | Runs both arms and the gold query, compares result sets, reports by difficulty and by failure stage. |
| `california.json`, `toxicology.json` | The 70 questions with both arms' answers, and a reason recorded for every question ConQuer cannot express. Each record carries BIRD's question, evidence and gold, so these are kept locally, not distributed. |
| `results-*.json` | Scored output, including the SQL the transpiler produced. Local for the same reason. |
| `pilot/` | The blind three-arm run: sample, materials, every agent's answers, scorer, results at each stage, and the defects it found. |
