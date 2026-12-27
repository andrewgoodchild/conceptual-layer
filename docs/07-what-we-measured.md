# 7 — What we measured

The project had a thesis: that routing a question through a conceptual model, in a query
language that can only say things the model supports, would help a language model write
correct queries — and that the queries it *refused* would be the difference.

It was tested. The thesis did not survive. This page is what was actually found, including the
parts that argue against the thing being built. It is in four parts: the benchmarks used, what
is wrong with them, what the published research says, and then how the conceptual layer and
the language did against that background.

## The benchmarks

Three public text-to-SQL benchmarks were used, all from the field's standard set. None of their
questions, databases or gold queries are in this repository; `NOTICE` says why and
[`bench/README.md`](../bench/README.md) says how to fetch them.

**BIRD** ([Li et al., NeurIPS 2023](https://bird-bench.github.io/)) is the benchmark most
text-to-SQL work reports on: natural-language questions over real SQLite databases, each paired
with a gold SQL statement and scored by *execution accuracy* -- the answer is right when it
returns the same rows as the gold. Each question also ships a line of "evidence": what a code
means, which column a term is, sometimes the formula. This project used the **mini-dev** set --
500 questions over 11 databases of about seven tables each -- and took 100 of them, stratified
across the eleven, for every arm. BIRD's schemas are small and tidy enough for a writer to read
whole. Every BIRD number here is on the **2025-07-04 annotations**. BIRD re-released mini-dev
in October 2026, with 0 of 500 rows the same in question, evidence and SQL and 96 of this
project's 100 questions gone, so these are not scores on the current set; `bench/fetch.sh`
pins the old one. The one round on the new release is [`bench/minidev2026/`](../bench/minidev2026/PLAN.md).

**LiveSQLBench** (from the BIRD team; [`bench/livesql/`](../bench/livesql/README.md)) is the
enterprise kind, built to be contamination-free and refreshed over time. Its databases are
larger and messier -- undocumented `jsonb` columns, codes spelled several ways, filler tables
-- and instead of per-question evidence each database ships a **hierarchical knowledge base**
of 30 to 95 business definitions, many as formulas, and a description of every column. Two
tiers were used. The **SQLite tier** (base-lite): 180 `SELECT` questions over 18 databases,
with a gold that the benchmark sends on request and that can be scored offline. The
**PostgreSQL tier** (Large-v1): about 54 tables and 980 columns per database -- 30,000 to
55,000 tokens of DDL -- where a writer has to find the part of the schema a question needs.
Its gold is private, sent on request, and never leaves the local machine here.

**Spider 2.0** ([Lei et al., ICLR 2025](https://github.com/xlang-ai/Spider2)) is the
enterprise-workflow benchmark, most of it on Snowflake and BigQuery. Only its 30 local SQLite
databases were used, offline ([`bench/spider2-trial/`](../bench/spider2-trial/README.md)): to
test the reverse engineer on schemas nobody here had seen, and to ask whether the gold
reproduces itself. It was not run as a scored benchmark.

**How every round was run.** Each arm is a set of fresh agent writers that have never seen this
repository, one per database, given the questions, the benchmark's own knowledge (evidence or
knowledge base), whatever the arm adds, and a read-only runner to try their queries on the real
database -- never the gold. Arms differ in one thing each and share questions, so they are
compared *paired*, with McNemar's exact test on the questions where they disagree. From the
PostgreSQL tier on, every round's plan, prediction and kill criterion was committed before any
writer ran. Everything is reproducible from the scripts under [`bench/`](../bench/README.md).

**Two numbers to read everything else by.** Three writers with an identical prompt on BIRD
scored 71, 69 and 68 of 100: **run-to-run noise is about three points**, and at the
disagreement rates seen here a true one-point difference would need on the order of 1,500
questions to detect. On the PostgreSQL tier's rounds of 40 to 100 questions, a difference under
about five is not distinguishable from noise.

## What is wrong with the benchmarks

A score is only as good as the gold it is scored against, and the field has been finding out
how poor the gold is. Jin, Choi, Zhu and Kang re-annotated two of the most-used benchmarks and
found errors -- a wrong gold query, an ambiguous question, a gold that contradicts its own
evidence -- in **52.8% of BIRD mini-dev** and **66.1% of Spider 2.0-Snow** (62.8% in their
[arXiv companion](https://arxiv.org/abs/2601.08778)); re-scoring five
leading BIRD systems on the corrected set moved them by −3% to +31% relative and reordered the
leaderboard by up to three places ([*Text-to-SQL Benchmarks are Broken*, CIDR
2026](https://www.vldb.org/cidrdb/papers/2026/p5-jin.pdf)). Wretblad et al. found noise in up
to 49% of one BIRD domain's questions, enough to underestimate a system's accuracy by up to
17.6% ([ACL 2024](https://aclanthology.org/2024.acl-short.34/)). And Shkapenyuk et al. point out
that BIRD's per-question evidence is an oracle no real deployment has -- the hint is often the
query ([arXiv:2505.19988](https://arxiv.org/abs/2505.19988)).

This project measured the same thing on every benchmark it touched.

- **Spider 2.0's gold does not reproduce itself.** Running its own gold SQL on its own
  databases and grading with its own evaluator, it matches its recorded answer on **14 of 23**
  gradable local tasks. For one task the shipped answer file holds championship winners and the
  shipped SQL sums points; another ships two accepted answers that contradict each other.
  `bench/spider2-trial/calibrate.py` asks that question of any benchmark.
- **BIRD's ceiling is the gold's reading.** The oracle over every arm run on the hundred
  questions is 82: eighteen questions no arm ever got right, most of them the gold's reading of
  an ambiguous question rather than an authoring failure.
- **LiveSQLBench's SQLite tier.** Of the 98 questions both arms still got wrong, a SQL writer
  and a ConQuer writer -- two languages, no contact -- returned *byte-identical* wrong rows on
  59. The ones checked by hand were the gold's error: a variance labelled a standard deviation,
  integer division that truncates on every row, join rows counted as entities.
- **LiveSQLBench's PostgreSQL tier, question by question** (finding 171). Every wrong answer in
  the last round was set beside the gold, the data and the model, and its cause found:

  | cause | wrong answers, of 132 |
  |---|---|
  | the gold contradicts the question or the knowledge base, or has a defect | 71 |
  | the scorer failed a right answer on tie order, rounding or an extra column | 25 |
  | the knowledge base leaves the deciding term undefined | 16 |
  | the question admits several readings; the gold took one | 15 |
  | the writer's error (four of five: one writer the tooling blocked) | 5 |

  The gold's defects are ordinary ones: a definition that says "greater than" answered with
  "at least"; a formula that divides by *n* answered with the sample deviation; a key misspelt
  inside a JSON path, so one rating always scores zero; integer division that truncates a
  quantity; missing data scored as zero; a probability returned as a percentage. The scorer's
  are execution accuracy's: rows tied on the sort key compared in an arbitrary order, and a
  float sum that differs in the ninth significant figure. Upstream's May 2026 change to its
rounding fixes none of these: replayed over all four rounds it changes one question, and that
one goes from right to wrong (finding 175). The knowledge bases are closer to
  reality than per-question hints and have their own faults -- terms used and never defined,
  and in one database thirteen definitions from an unrelated domain.

So absolute scores on these benchmarks understate what the writers did, and differences
between systems of a few points are as likely to be which gold errors each happened to match
as anything about the systems. Everything below is therefore reported as *paired* comparisons
on the same questions in the same run, never against a leaderboard number.

## What the research says

**Describing the database helps a writer that cannot look at it.** Sequeda, Allemang and Jacob
put an ontology and mappings -- a conceptual layer by another name -- over an enterprise
insurance schema and took GPT-4 zero-shot from 16% to 54% ([GRADES-NDA
2024](https://arxiv.org/abs/2311.07509)). BIRD's own evidence raises accuracy by double
digits. Shkapenyuk et al. topped BIRD without hints on metadata extracted automatically:
49.8% with no column descriptions, 59.6 with BIRD's, 61.2 with descriptions an LLM wrote from a
column profile, 63.2 with both ([arXiv:2505.19988](https://arxiv.org/abs/2505.19988)).
Descriptions that only restate the schema gain under a point (Gao and Luo,
[arXiv:2502.20657](https://arxiv.org/abs/2502.20657)).

**Picking the right part of the schema is the lever the leaderboards agree on.** Every system at
the front of BIRD and Spider 2.0 spends most of its effort on schema linking -- CHESS retrieves
values and prunes the schema before writing ([Talaei et al.,
2024](https://arxiv.org/abs/2405.16755)); Shkapenyuk et al. link by drafting the query and
report 63.2 for their linking against 69.0 for perfect linking. **How you ask matters too:**
CHASE-SQL generates candidates with different reasoning strategies and has a selector choose.

**What these share** is a writer that generates from the prompt alone, for which the
description and the linked schema are the only window onto the database. The condition this
repository adds is the other one -- an agent with a runner, that can query the catalogue, look
at the values and try its answer before giving it -- and that turns out to be the condition
under which most of the published gains shrink.

## How the conceptual layer did

What follows is measured against that background: paired arms on the benchmarks above, the gold
withheld from every writer, and every claim read against three points of noise on BIRD and
about five on the PostgreSQL tier's rounds.

### On BIRD: the experiment

A hundred questions from BIRD mini-dev, stratified across the eleven databases, each answered
by a fresh agent that had never seen this repository. Every arm
got the same attempt budget and the same test-your-answer loop; the gold SQL was withheld.
Arms differ in exactly one thing each, which is what makes them comparable.

Everything below is reproducible: `bench/fetch.sh`, `bench/run.sh`, then `bench/pilot/`.

### The head-to-head is a tie

| arm | of 100 |
|---|---|
| direct SQL from the DDL | 70 |
| ConQuer from the conceptual model | **71** |
| the same two, written by a stronger model (Opus, not Sonnet) | 74 / **76** |
| SQL from the DDL **plus the model verbalised as English** | 73–74 |
| ConQuer plus the model verbalised as English | 66 |
| ConQuer plus a verifier pass | 73 |
| three writers, voted / selected | 71 / 70 |
| **three writers given three different *strategies*** | **77 / 76 / 75** — one session; the first of these re-ran at 64 and 62, see below |
| oracle over every arm | 82 |

71 against 70. The arms are paired, so the statistic is McNemar's test on the questions where
they disagree — 5 against 6, **p = 1.00**. At that rate of disagreement, detecting a true
one-point difference would need on the order of 1,500 questions.

**Run-to-run noise is three points.** Three writers with an identical prompt scored 71, 69 and
68. That single fact retires most two-point readings in the literature, including several of
this project's own earlier ones.

Only 11 of 100 questions discriminate the two languages at all. A model taught ConQuer from a
one-page primer wrote it about as accurately as it wrote SQL, in 1.71 attempts against 1.25.

### The semantic-layer gain is real, and it is not the language's

Every BIRD question ships a line of "evidence" — what a code means, which column a term is,
sometimes a formula. Withholding it costs **14 points** for a SQL writer and 16 for a ConQuer
writer. That is the size of the prize a semantic layer claims.

Encoding those definitions *into the conceptual model* — as derived fact types, subtypes and
macros, by separate modeller agents who saw the evidence but never the questions — recovers
**+8**.

Handing the same definitions to a **SQL** writer as plain English sentences also recovers
**+8**.

| arm | of 100 |
|---|---|
| SQL, evidence withheld | 56 |
| ConQuer, evidence withheld | 55 |
| ConQuer + the definitions in the model | 63 |
| **SQL + the same definitions as English** | **64** |

So the gain belongs to *writing the definitions down*, not to the conceptual model and not to
the compiler. The first write-up of this round attributed it to ConQuer — the control arm had
not been run yet, and the control overturned the claim. That is finding 43, and it is the
methodological lesson of the whole project: **run the control before writing the claim down**,
especially when the result flatters the thing you are building.

Two details worth keeping:

- Half the definition arm's answers use a definition and half do not, and accuracy is the same
  in each half. Definitions are used where they fit and do no harm where they do not.
- A *wrong* definition is wrong everywhere it is used. Three answers were lost that way. A
  definition that compiles and runs is not yet a definition that is right.

### How you ask

Every arm above changes the *inputs* — the language, the definitions, the writer. One arm
changes the **method**, and it is the only thing in this project that moved accuracy by more
than noise without changing the model.

The literature's version of this is CHASE-SQL: generate candidates with *different reasoning
strategies*, then have a selector pick between them. An earlier arm here scored that at zero —
but it sampled **one prompt three times**, which is the configuration the paper itself says
fails. So three more writers, same hundred questions, differing only in strategy:

| strategy | of 100 | attempts |
|---|---|---|
| divide and conquer — split the question, verify each part with `try`, compose last | **77** | 2.73 |
| plan first — say what is measured, which filters bracket, what one row *is*; then write | **76** | 1.72 |
| self-made exemplars — build worked queries in *this* schema, then adapt the closest | **75** | 1.69 |
| the same prompt, three times | 71, 69, 68 | 1.71, 1.68, 1.60 |

Every strategy arm beats every same-prompt arm, and the weakest beats the base by four. Two of
them spend no more attempts than the base did, so it is method and not iteration.

**A later round undercut the size of this.** Re-running the divide-and-conquer arm twice more —
once with the byte-identical frozen primer, to rule that out — gave **64 and 62 against the
recorded 77**, with the compiler, the scorer and the primer each separately exonerated. The
arm's honest range is 62 to 77, so "worth six points" is not established: what survives is that
the strategy arms beat the base *within the session they were run in*, which is the only
comparison that holds. The ±3 noise band on this page was measured on the base arm at 1.7
attempts per question; an arm that averages 2.7 and explores far more has roughly five times
that spread.

**But the mechanism the claim rests on is not there.** Diverse strategies are supposed to make
complementary mistakes for a selector to exploit. These agree *more* than the same-prompt trio
did — all three right on 72 questions against 62 — and the headroom from best arm to oracle is
**+3, and +4 before** (77→80, against 71→75). Voting over the trio scores 76,
a point *below* simply taking the best of them.

So the ingredient transfers and the mechanism does not: better strategies raised the floor
rather than spreading the candidates. If you are choosing where to spend effort, spend it on
one good method rather than on three samples and a referee.

### The refusals never fire

This was the architectural argument for the whole exercise: a conceptual query language can
refuse queries that are well-formed and meaningless — the fan trap, a value equated with an
instance, a node joined to nothing — and a SQL writer gets no such warning.

`--permissive` was built to measure it: every refusal is suppressible, so the query it blocked
can be run and scored. Then a logging arm recorded *every attempt* a writer made, not just the
one it kept.

| | |
|---|---|
| attempts logged | **143** |
| compiled | 136 |
| refused | **7** |
| of those, a judgement about meaning | **0** |

All seven refusals were parse-level: unconsumed input, an ambiguous verb, a name not in the
schema. Not one was a claim about meaning. The instrument works — a planted fan trap is
classified, replayed and judged wrong end to end — and this is the third independent
measurement agreeing: the locality check fires on 0 of the 1,186 queries the corpus then held, 0 of the
generated metamorphic queries, and 0 of 143 real authoring attempts.

**And the one real fan trap in the run compiled cleanly.** A writer produced a genuine fan
trap that returned 3,738 rows where the right shape returns 623 — and the compiler said
nothing, because the locality check guards *aggregates* and this multiplied a *projection*.
The author caught it by reading the row count.

The honest conclusion is the opposite of the thesis: **what helps the author is the loop — run
it, look at the rows — not the refusals.**

### The reverse engineering is measured like the literature measures it

Strip the declared keys out of a schema that has them, ask the inference to recover them, and
score it. Jiang & Naumann's HoPF (JIIS 54:439–461, 2020) is the bar: 88% recall on primary
keys, and on foreign keys 91% recall, 63% precision and F1 73, the means of its Table 7 over
five corpora, none of them run here. Set beside the table below, those are figures from other
corpora, not a head-to-head.

```sh
python3 reverse/tests/test_inference.py --db bench/bird/minidev/MINIDEV/dev_databases/*/*.sqlite
```

| corpus | primary keys | foreign keys |
|---|---|---|
| BIRD mini-dev, 11 schemas, 75 tables | 94% recall, 97% precision | 81% recall, 100% precision |
| Spider 2.0, 11 key-declaring schemas, 156 tables | 83% recall, 98% precision | 69% recall, 97% precision |
| AdventureWorks OLTP, 71 tables | 70% recall, 77% precision | 77% recall, 91% precision |
| The same, every table and column renamed | 20% recall, 78% precision | 46% recall, 59% precision |
| MusicBrainz sample, 236 tables | 88% recall, 98% precision | 44% recall, 89% precision |

**Name the corpus whenever you quote these.** The same code scores 94% and 83% on primary keys
depending on which schemas it is asked about, because the inference leans on naming convention
and conventions differ. An earlier selection of Spider schemas gave 91% and 75%; it was not a
better algorithm, it was an easier eleven.

The two AdventureWorks rows are the same rows of data, and the gap between them is how much of this
recovery is reading names. AdventureWorks is the schema the recent papers share, though the
best of those, DBAutoDoc at 90% precision and 99% recall with an LLM, reports a different
release. On the other shared corpus, MusicBrainz's 469 references, rule 9c gets 44% at 100%
precision, in 8 minutes a run (finding 180). With names destroyed the search now stops reading
them, and data-only recall on AdventureWorks went from 27% to 63%; on MusicBrainz, held back to
test it, only from 32% to 38%, against a prediction of at least 15 points.

A blind LLM judge over everything the gates discard, which the tool runs only when given a judge's
verdicts (finding 184), reaches
91% recall at 95% precision on AdventureWorks and 85% at 95% on MusicBrainz (finding 182). Both
schemas are famous, so a judge may simply know them.
On a much less known schema, the Byzantine Book Epigrams archive, the same judge reaches 70% at
95%, with almost all it could not reach in empty tables, so it was not mainly memory; with the
names destroyed it does no better than the rules (finding 183).

Precision is the number that matters. A missing key costs one table; a wrong key is a wrong
identity in every query that walks it, and a wrong foreign key is a join that answers a
different question without saying so.

Recall on foreign keys is the weak spot, and scoring against *declared* references understates
it: dozens more proposals land on columns the schema declares nothing for, and some of those
are omissions in the schema rather than mistakes in the inference. They are counted apart.

### Schema linking: the lever the leaderboards agree on

A conceptual model is a better thing to link against than a DDL, for three reasons that cost nothing: the readings
are English, the value domains are *in* the model (so a literal in the question says which
column the filter is on), and the model is a graph, so keeping the answer connected is a walk
rather than a guess.

`conquer/link.py` does it with token overlap and a bounded walk — nothing learned, fetched or
fitted — and `bench/pilot/linking.py` scores it against the tables BIRD's gold SQL actually
touches, over all 500 mini-dev questions:

| setting | every gold table kept | of the model kept |
|---|---|---|
| 20 seeds, no hop | 67% | 8% |
| **40 seeds, no hop** | **94%** | **27%** |
| 20 seeds, one hop | 98% | 69% |

The shape of that curve is the finding: **more seeds beats more hops.** A hop is
indiscriminate — it takes everything adjacent — where a seed is a word the question actually
used. Forty seeds and no hop keep every table the answer needs for 94% of questions while
dropping three quarters of the model.

Two cautions worth more than the numbers. Tuning on the first 120 questions said the knee was
at twenty seeds; the full 500 said forty, because the first 120 covered three of the eleven
databases. And the method's first hour produced 87% recall for a reason that had nothing to do
with method: the tokeniser did not split camelCase, so `IncomeAmount` matched no question ever
asked. Fixing that was worth ten points, and no amount of tuning would have found it.

### Shortening the English removes what was helping

The English description of the model is the input that helps a SQL writer, and it is the one
that does not scale: flat verbalisation is one sentence per elementary fact, 55 KB across the
eleven BIRD models and 18 KB for a single Spider 2.0 schema. `model/abstract.py` implements
Bird's 1997 abstraction — twelve weighting rules, major object types, clustering — and says the
same model at a higher level in a third of the space, keeping which values may be absent.

It does not work.

| | DDL only | + flat English | + level-2 English |
|---|---|---|---|
| one prompt | 70 | **73** | — |
| another prompt | 68 | **70** | **68** |

Two things fall out of that table, and the second one needed *two* control arms to see.

**The English gained +2 to +3 under both prompts.** Two independent prompts, same direction,
same size, same asymmetric paired split — each inside the ±3 noise band on its own, so what
the repetition shows is a direction, not a size.

**The abstraction gives a SQL writer nothing over the DDL alone** — 68 against 68, four
questions lost and four won. Three times shorter, and the help is gone with the length.

Two more arms then tested *why*, against a prediction written down first. The flat text is 82%
"each X has at most one Y", so the guess was that a SQL writer reads join cardinality off it.
Strip those sentences and the arm should fall to 68.

| the English it saw | size | of 100 |
|---|---|---|
| none | — | 68 |
| the level-2 summary | 17.5 KB | 68 |
| flat, complete | 54.2 KB | 70 |
| the summary plus cardinality | 21.2 KB | 70 |
| **flat minus cardinality** | **7.8 KB** | **72** |

It went *up*. Removing 82% of the sentences cost nothing, so cardinality is not the ingredient;
and since the best arm is also the smallest, neither is length. What survives is duller and
better supported: **any English description of the model is worth about +2 to +4 over the DDL,
and what it says matters little** — five arms, one prompt, materials differing seven-fold in
size, all inside a four-point band against three-point noise.

The first cut of this experiment ran only the abstract arm and read it against the recorded
flat arms: 68 against 73 and 74, six lost and none won. "Shaping costs five points" is what
that says, and it is wrong. The recorded arms' prompt could not be reproduced verbatim, so the
flat arm was run again under the new prompt (70), and then the baseline under it too (68). The
prompt was worth two points wherever it was applied; the shaping was worth the rest of nothing.
**Two of the four arms in this experiment exist only to make the other two mean something.**

### On LiveSQLBench's SQLite tier, where the schemas are worse

Here the knowledge base of definitions is handed to *every* competitor -- 1,090 entries across
the tier -- so the definitions that were worth +8 above are table stakes. Same method:
fresh blind writers, one per database, the gold withheld from them.

| ConQuer arm | of 180 | what changed |
|---|---|---|
| as first recorded | 71 | |
| after the listing said what identifies each type | 79 | finding 156 |
| after it opened the JSON columns, and `log10` was spelled natively | **82** | finding 157 |
| after the four query forms writers kept asking for | 82 | finding 158 — used everywhere they applied, moved nothing |
| the same 82 through the benchmark's own harness | 77 | it strips the `DISTINCT` our `DEFINE` bodies rely on, and checks order on ties |
| **plain SQL from the DDL, same knowledge base** | **85** | |

Two cautions on reading that column. The rows after the first come from fresh writers re-run
on the eight databases the SQL arm had won, swapped into the recorded arm — databases chosen
after the fact, with no re-run of the other ten to say what re-running alone is worth. And the
scores are as recorded at each step: re-scored with today's compiler, the first row is 70 and
the 82 is 81.

**The eleven points were description, not language.** Nine of the seventeen questions the SQL
arm had won were one mistake: asked for a customer's id, the writer listed the wrong one of two
id-shaped columns, with every other figure right. The model had the right identifier all along;
`--schema` had never printed a reference scheme, so it was one `has` among 115. An
*Identification* section fixed it, blind: credit 2→6, cross_db 4→7, crypto 2→3. The next three
were JSON columns the model had left opaque. Then the four forms writers had asked for in every
round — an object keyed by a value, a joined string, a percent rank, a median on SQLite — were
built, and three fresh writers reached for all four exactly where they applied and scored what
the previous round had: they had already built the same by hand. The forms bought effort, not
points.

**The gap that is left is not the language's either.** Of the 98 still wrong when this was
counted, the two arms produced *byte-identical* wrong answers on 59 (64 of 99, re-scored with
today's compiler) — two writers, two languages, no contact, converging on the same rows. That
is suggestive rather than proof, since the writers share a model and a knowledge base and can
share a misreading; the ones checked by hand were the gold's error: a variance labelled a
standard deviation, integer division that truncates on every row, join rows counted as
entities. So perhaps a third of this benchmark is unwinnable by anyone, and the addressable
pool is the questions where the arms disagree.

**And it costs tokens rather than saving them**, which is not what the upfront modelling
suggests. Per question, the SQL writer's static prompt (DDL + knowledge base) averages 34.5k
characters; the ConQuer writer's (primer + narrowed listing + knowledge base) 55k. The primer
is 5k tokens SQL never needs, and the listing is *richer* than the DDL it came from — readings,
domains, identification, cautions — which is exactly what the eleven points were. Output is the
one place the language is terser: 690 characters per answer against 755 for hand-written SQL,
and a third of the SQL it compiles to. The reverse engineering and profiling are a one-time
cost per database; they never appear in a prompt except as that larger listing.

**The tier the benchmark is graded on says the same, for the whole conversation.** Large-v1
is PostgreSQL, and nothing here had ever run on one: the recorded answers had run on SQLite
copies, and the SQL arm's were SQLite dialect. With the dataset's dumps loaded into a server,
both arms were written fresh — six databases, 48 questions, twelve blind writers — with the
engine named to the SQL writers and the ConQuer writers told nothing (finding 162). **SQL 21
of 48, ConQuer 20**, both right on 17, and on 14 of the 24 neither gets, the two arms return
*identical* rows against a gold that read the question the other way. Per database they are
within one everywhere. The cost this time is the writers' whole sessions: SQL 640k tokens
and 41 minutes, ConQuer 946k and 76 — 1.5× the tokens, 1.9× the time — spent reading the
primer, searching the listing and trying more before the rows looked right. What the server
did find was the compiler's: eleven dialect defects the copies had hidden, from a comma-join
PostgreSQL scopes differently to a `CAST` that rounds where SQLite's truncates, every one
fixed before the score above (findings 161–162), and a twelfth — a DEFINE joined on the wrong column — fixed since.

**The layer without the language had no detectable effect on a SQL writer who has the DDL.** The arm the
reframing of this repository depended on: the same SQL writers, with the DDL, the knowledge
base *and* the conceptual description in relational terms — table, column, JSON field and
foreign key beside every entry — scored **19 of 48** against 21 without it, and on 23 of
their 29 misses returned the rows the plain arm returned (finding 163). All six said what
they used: the JSON paths spelled out, and which column other tables refer to a thing by.
All six said what they missed: the value domains and cautions, which those models did not
have, because the tier's builder runs no profiling. Read with the +8 and the LiveSQLBench re-runs above, the
layer's value narrows to two things: what people wrote down, and what the rows say. The
structure said twice is not information to someone who can read a DDL.

**Profiled, the same arm scored 23.** The tier's models rebuilt with what the rows say —
domains, cautions, alternate identifiers — and six fresh writers: 23 of 48 against 19 and
21, for 526k tokens (finding 165). But the gains were judgement calls (a stored column taken
over the knowledge base's table, nulls filtered first), none tied to a domain or a caution,
and a swing of four on 48 questions is inside the noise. The writers used the domains and
listed what the profiler still does not say: a column null in every row, three date formats
in one table, snapshots dated before their plant existed. Beside the DDL, the description is
worth somewhere between nothing and a few questions; no measurement here says which.

**Through the MCP server, on BIRD, the description alone matched the DDL.** Twenty-two
writers with nothing but a client to [`mcp/server.py`](../mcp/README.md) — the brief, the
description and the runner all over the protocol, the SQL writers with no DDL — scored
**76 of 100 in ConQuer and 75 in SQL**, the same verdict as the recorded shell-script arms
on 96 and 97 questions (finding 164). The protocol is not a variable. And the SQL arm with
the description alone matched the recorded arm that had the DDL, because BIRD's models carry
the value domains and the writers named the answers those decided. Read with the paragraph
above: the layer matched the DDL when it carried what the rows say, and showed no detectable
effect beside the DDL when it did not — both within the noise band, and read with the
writers' own accounts of what they used.

That match did not repeat on BIRD's October 2026 release. With 100 new questions and Sonnet
writers, SQL from the description scored 79, SQL from the DDL 88 and ConQuer from the description
88 (finding 176). By the rule fixed in advance the 79 is no difference shown, the
database-resampled interval touching zero, but it was a nine-point gap on the wrong side of the
prediction. It did not repeat. On 100 more questions from that release, with the same writers and
the same text, the description scored 90 and the DDL 88 (finding 177). Both rounds pooled are -7 of
200, with an interval from -18.8 to +3.2. So one draw of this size can move the comparison by nine
points, and a small loss is not ruled out.

Nor did the description pull ahead where the database is undocumented. With every foreign key
and line of evidence removed and every table and column renamed, the DDL writer still scored 75
of 100 against 78 with the names (finding 185). The writers read the rows and matched the
question's own words to values, so destroying the names cost time, not answers. The description
scored 78 there, no difference shown. BIRD is famous enough that a writer may know it, which a
renamed copy blunts and does not remove.

Nor did the English read-back help someone check a query. Twenty blind checkers judged 144
ConQuer answers that earlier writers had written, 76 of them wrong, by reading them without
running them. Without the read-back they caught 84% of the wrong answers, and with it 79%, no
difference shown (finding 186). In the four answers the read-back arm passed and the other
caught, the read-back corrected the checker's misreading of the syntax, and the query was still
wrong for another reason. Each checker saw several answers to the same question, so it could
compare them, which may be why both arms caught so many.

Nor was it shown to help an agent notice that a question is ambiguous. On 180 BIRD-Interact items,
half of them reworded to be vague, 36 blind agents each had ten clarifying questions to spend
across ten items. With the description 46% of the questions landed on an ambiguity the benchmark
had recorded, and with the DDL 41%: +4.4 points, interval -0.6 to +8.9, no difference shown
(finding 187). Both arms spent 30% of their questions on items that were already clear. Whether
the answers would have led to better SQL was not measured.

Running the readings does not find those wasted questions either. AskWise (arXiv 2611.27474) asks
about a choice only when the queries on each side of it return different answers. Blind writers
wrote SQL for all 688 readings of 295 of the questions above, and dropping those whose readings
agreed would have removed 8% of the wasted questions and 3% of the useful ones, against the 30%
and at most 10% the plan asked for (finding 188). A different reading nearly always returns
different rows, even when the wording had already ruled it out.

### At scale, nothing beat the DDL

Every result above had schemas small enough for a writer to take in whole. On LiveSQLBench's
PostgreSQL tier a database is about 54 tables and 980 columns, 30,000 to 55,000 tokens of
DDL, and a writer has to find the part a question needs. That is where a conceptual layer has
a structural reason to help, so four pre-registered rounds tested it, each with its plan
committed before any writer ran and every arm writing SQL with the knowledge base and a
read-only runner.

| round | what the layer gave | layer | DDL arms |
|---|---|---|---|
| [SCALE.md](../bench/livesql/SCALE.md), 100 questions | the profiled description, narrowed to the question | 26 | 29 narrowed, 28 full |
| [SCALE2.md](../bench/livesql/SCALE2.md), 40 questions | the same, with the gaps the writers named filled in | 12 (old: 14) | 13 narrowed |
| [SCALE3.md](../bench/livesql/SCALE3.md), 60 questions | the DDL chosen by the model and annotated with what profiling found; then every business term derived and checked | 25, 25 | 22 plain, same size |
| [SCALE4.md](../bench/livesql/SCALE4.md), 60 questions | the benchmark's own column meanings; then descriptions an LLM wrote from a column profile; then a value index and linking by draft queries | 28, 26, 26 | 28 plain, same size |

**The first round** (finding 166). The model's linking kept every table the gold needed more
often than a DDL retriever of the same size (72 against 51 of 100) before anyone wrote a
query, and the answers did not follow. Writers that can query the database found the tables
anyway; the description, at about 80 kB narrowed, was too large to read; and the misses were
the benchmark's meaning, which profiling cannot supply. It also cost the most.

**The second** (finding 167) filled in what those writers said was missing: value lists and
cautions inside JSON, percentages stored as text, mixed date formats, near-duplicate
spellings, whether several join routes agree, and business terms mapped to columns by shared
words. Writers credited the route and date cautions; all four named the business-term hints
as wrong, and they were removed. The score did not move.

**The third** (finding 168) cut the layer to its difference from the DDL -- the model
choosing the tables, the profiling as comments beside each column, a fifth of the size -- and
added every knowledge-base term derived once, by an agent that never saw a question, and
checked by running it. Writers called the derivations "decisive" and finished in 48 minutes
of writer time against 76 for the plain DDL. The answers came out the same: the annotated
arms' three-point lead is one database where the plain-DDL writer was blocked by the
permission system and submitted nothing; without it, 19 and 18 against 22 of 50. Thirty of
the sixty questions were wrong in every arm and seventeen right in every arm.

**The fourth** (finding 169) tested what Shkapenyuk et al. used to top BIRD without hints
and no round here had: the benchmark's own description of every column, which LiveSQLBench
ships and no writer had been given; one-sentence descriptions an LLM wrote from a column
profile; an index of every text value; and tables chosen by drafting the query first.
Writers credited the descriptions more than anything before -- "the column comments were
essential" -- and the scores did not move: 28 with the meanings and 28 without, 26 with
everything. Without the one blocked cell the full set was 26 of 50 against 24 for the plain
DDL, the only direction in four rounds that favours the layer, inside the noise.

**Retrieval was not the bottleneck** (finding 170). Of 538 wrong answers across the four
rounds, 53% used every table, column and JSON field the gold used and still answered
something else. The rest did leave out a gold table or column -- but on those same questions
the writer with the whole DDL in front of it made the same kind of miss 50 times in 55 and
got the question right once: the misses are choices of which table or column holds the
answer, not failures to find one. A better selector of the model's parts -- BM25, a Steiner
tree, Bird's abstraction -- would help a one-shot writer that cannot widen its view, not these.

**And most of the misses were not the writers'** (finding 171, and *What is wrong with the
benchmarks* above). Of the fourth round's 132 wrong answers, three quarters were the
benchmark's gold or scorer; none was caused by something the reverse-engineered model stated
falsely, or by a fact it lacked.

Read together: at this scale, for agents that can query the database, the layer tells them
what they would have found, and what is left is the benchmark's own errors and how a question
is meant to be read -- the grain of a result, the base of a percentage, age at the event or
today, a sort order left open -- which a description of the schema, however good, does not
settle. The profiling is
right about the data and is kept; `conquer/annotate.py` and `bench/livesql/terms.py` are kept
as tools, measured and not recommended as an accuracy lever. Each round had cells compromised
by tooling (writers blocked by the permission system, once the database going down); each is
reported with and without them, and none changes the reading.

### Where the ceiling is

The oracle over every arm is **82**. Eighteen questions no arm ever got right, and most of
them are the gold's reading of an ambiguous question rather than an authoring failure.
Thirty-four arms and three strategies moved that ceiling by one question.

So the residual is mostly not about how the query was written. That, more than any single arm,
is why the thesis is not rescued by a better compiler.

## What this means if you are building with LLMs in 2026

- **The definitions are the asset.** +8 points, to any writer, in any language. Where they live
  matters much less than whether they exist and are right. A conceptual model is a good place —
  checkable, verbalisable, versioned — but it is not a magic one.
- **How you ask beats how many times you ask.** A reasoning strategy — decompose, plan first,
  build your own examples — beat the base arm by four to six points in the session it was run
  in, at the same attempt cost; re-run, one strategy scored 64 and 62, so the size is not
  established. Sampling one prompt three times and voting is worth 0. Selection stays worth about 3 whatever you feed it.
- **A conceptual query language is not a lever on accuracy.** A stronger writer gained 4–5
  points, at the edge of the ±3 noise band; a verifier pass gained 2, inside it. The language choice is worth nothing
  measurable, and a strong SQL writer given the same knowledge still leads.
- **A conceptual *model* is a lever exactly where the schema is bad.** What identifies a
  thing, what is inside a document, how a code is spelled: on schemas that hide those, saying
  them was worth eleven points, and it was the model that knew. On seven tidy tables there is
  nothing to say that the DDL does not; on a thousand columns, to agents that can query the
  database, nothing we said beat the DDL either.
- **It is not a token saving.** The knowledge that helps is more description, not less, and
  the writer has to be taught the language. Budget for it; cache the constant parts.
- **Refusals sound better than they measure.** Static judgements about meaning almost never
  fire on real authoring, and the one time the trap actually occurred, the check did not cover
  the shape it took. Cheap execution feedback caught what static analysis did not.
- **Score on cleaned data or your number is noise.** Half the gold in the benchmarks the field
  reports on is contestable. Ask whether the gold reproduces itself before you compare systems.
- **Run the control first.** The most instructive mistake here was writing up a real +8 as a
  win for the architecture before running the arm that showed the same +8 without it.

---

The pilot's write-up, arm by arm, is [`bench/pilot/README.md`](../bench/pilot/README.md); the
LiveSQLBench rounds are in [`bench/livesql/README.md`](../bench/livesql/README.md), and
[`bench/README.md`](../bench/README.md) indexes every experiment, and
[`REPORT.md`](../REPORT.md) is the short version. All 188 findings the work
produced, with what each cost and how it was found, are in
[`bench/findings.md`](../bench/findings.md).

---

Next: [8 — Where ConQuer came from](08-history.md).
