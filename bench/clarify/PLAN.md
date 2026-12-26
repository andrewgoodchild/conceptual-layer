# Plan: does the description help an agent see what to ask about?

Committed before any agent runs. Nothing above "What actually happened" is changed after an
answer is seen; any departure is recorded there with the result.

**The question.** What is left in the wrong answers is how a question is read (REPORT.md, "Why it
failed"), and no description of a schema settles that. Asking does. Published gains from
clarification are 15 to 24 points, all with simulated users who answer from the gold, so they
are upper bounds. Before building a layer that asks, there is a cheaper thing to know: does the
layer's description help an agent *see* that a question has more than one reading, better than
the DDL does? If it does not, clarification is something an agent does, not something this layer
contributes, and the idea ends here.

**Material.** BIRD-Interact-lite (CC BY-SA 4.0, revision `f7881a9c`, file sha256 `d155fa08…`)
takes LiveSQLBench questions, rewrites each so that parts of it become ambiguous, and records
each part: a term, a type and the SQL that was meant. Of its 195 `Query` questions, 180 have a
clear version identical to the one in the SQLite tier this repository already holds. `build.py
sample` (seed 20261226) draws ten per database over all 18, and shows five of each ten in the
ambiguous wording and five as first written. That is **180 items: 90 clear, and 90 ambiguous with
250 critical labels** (121 knowledge linking, 52 schema linking, 36 intent, 32 semantic, 8
lexical, 1 syntactic) and 162 minor ones (order, rounding, nulls). `key.json` sha256
`b102fc89…`. No question is shown in both wordings.

**Arms.** One fresh blind Sonnet agent per (arm, database), 36 in all, the harness's `sonnet`. Both
arms of a database get the same ten items in the same order, the whole knowledge base, and a
read-only runner. The README differs in the one line that says what `schema.txt` is.

| Arm | `schema.txt` |
|---|---|
| `ddl` | the benchmark's DDL, with three sample rows under each table (10 to 24 kB) |
| `layer` | what `describe_schema(relational=True)` serves for a model built today with `build_model`'s default flags, and no DDL (23 to 68 kB) |

**The task.** Each agent has **exactly ten clarifying questions to spend across its ten items**, in
any split. It is told that some items are clear and not how many. A fixed budget, because an
agent that asks about everything would otherwise look perceptive. Directories are outside the
repository under names that say neither the arm nor the round.

**Judging.** Both arms' questions on the ambiguous items are pooled, shuffled and stripped of
their arm. A judge sees the clear wording, the ambiguous one and the recorded SQL, and says which
recorded ambiguity each question would settle, or none. Two independent blind Sonnet judges read
every question, six agents in all. A question counts only where both name the same label.

**Metric.** A *hit* is a critical label settled by some question of the arm, counted once. The
budget is 180 questions an arm. A question spent on a clear item cannot hit. `compare.py` is the
whole analysis; its `--self-test` checks it against answers worked by hand.

**Primary comparison.** Hits of `layer` minus hits of `ddl`, as points of the budget. It counts as
a difference only if it is at least 10 points (18 hits) either way and the 95% interval,
resampling whole databases, excludes zero. Otherwise: no difference shown.

**Secondary**, reported and not decided on: hits including minor labels; questions spent on clear
items; hits by type of label, schema linking above all, since that is where a description of the
schema should show; how far the judges agree, and each judge's result alone.

**Predictions.**

- `ddl` hits with 45% of its budget, within 30 to 60, and spends 22% on clear items, within 10 to 40.
- `layer` hits with 47%.
- **`layer` minus `ddl` +2, within -6 to +9: no difference shown.** Every round so far has ended
  there. Most labels are a loosened business term, which the knowledge base settles for both arms
  alike. The description lists two columns that could both be the "score", but so does the DDL.
- On the 52 schema-linking labels `layer` finds more, by 0 to 8.

**What follows from it.** A difference for `layer`: worth a round where the questions are answered
and the SQL is scored. No difference, or one against it: no clarification feature in the layer.
In that case a high hit rate in both arms is still a result: the agent can do this unaided.

**Not claimed in advance.** This tests reading the description the server serves today, not an
ambiguity detector built on the model, which does not exist. The ambiguities were injected by
rewriting, so they are not how people are naturally vague, and the clear wordings often give a
term its capitals and its abbreviation, a tell both arms share. A real ambiguity nobody recorded
scores nothing. The benchmark deletes some knowledge-base entries; here both arms keep them
all. Agents may have seen the benchmark. Detectors and judges are one model family. Keeping
agents inside their directories rests on instruction, and each reports on it.

**Cost.** About 1.5 to 2.3M tokens, 42 agents, some $5 to $8 on the October plan's assumption.
Usage is recorded per agent in `ledger.jsonl`.

## What actually happened

Added after scoring; everything above is as committed. `ddl` hit with 41.1% of its budget (74 of
180) and `layer` with 45.6% (82); each spent 54 questions, 30%, on clear items. The primary
comparison is +4.4 points with an interval of -0.6 to +8.9: no difference shown, as predicted.
Every prediction that had a range fell inside it; on the schema-linking labels `layer` found
11 and `ddl` 9. The judges agreed on 97% of 252 questions. So, by the consequence fixed above: no
clarification feature in the layer. One departure, the cost: 2.85M tokens against an estimate of
1.5 to 2.3M. Finding 187.
