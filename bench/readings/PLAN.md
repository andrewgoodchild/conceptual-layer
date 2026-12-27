# Plan: does running both readings tell a useful question from a wasted one?

Committed before any agent runs. Nothing above "What actually happened" is changed after an
answer is seen; any departure is recorded there with the result.

**The question.** In the clarify round (finding 187) agents spent 30% of their clarifying questions
on requests that were already clear. AskWise (arXiv 2611.27474) asks about a choice only when two
queries that differ in that choice alone return different answers. Its evidence is generated sales
tasks and one swapped pair of values, with the right reading among the candidates; it does not
test whether the check spares a real asker a pointless question. That can be tested here on
questions already asked. If the readings of a wasted question mostly return the same rows, and
those of a useful one do not, the server could offer the check as a tool. If not, the idea ends
here. It is not a way to find the ambiguities nobody asked about, 152 of 250 in that round.

**Material.** No new questions and no new judging. The 360 questions of the clarify round, each
with the two to four readings its asker wrote, in three groups fixed by that round's files:

| Group | What it is | Questions |
|---|---|---|
| useful | both judges named the same recorded ambiguity that it settles, critical or minor | 187 |
| wasted | asked about a request shown in its clear wording | 108 |
| unrecorded | about an ambiguous request, settling nothing recorded | 65 |

The unrecorded are left out: some are real ambiguities nobody wrote down, so neither answer about
them would be right or wrong. That leaves **295 questions with 688 readings in 18 databases**.

**Writers.** One fresh blind Sonnet agent per database, the harness's `sonnet`, 18 in all, and a
second, independent one for three databases drawn at random (`credit`, `cross_db`, `museum`: 53
questions). At most 20 at once. Each gets the requests as the askers saw them, the questions and
readings of both arms shuffled together, the knowledge base, the DDL, and a read-only runner. The
files do not say which arm asked, which requests are clear, or that this is about dropping
questions. Before writing any SQL the writer marks each question `settled` or not: does the
request's own wording, with the definitions, already answer it? Then it writes one query per
reading, the queries for a question differing in that choice alone.

**Outcome.** `build.py run` runs every query, read-only, for up to 30 seconds. A question's
readings `differ` if any two that ran return different rows. Duplicates count, column names do
not, numbers are compared to nine digits, and row order counts only between two queries that both
state one. If none differ, the question is `untested` when a query is missing or failed, `empty`
when no reading returned a row, and otherwise `same`. The check **drops** a question only when it
is `same`: an untested one, or two empty answers, say nothing either way.

**Primary, and the rule.** The share of wasted questions dropped, and the share of useful ones.
**The check passes only if it drops at least 30% of the wasted, at most 10% of the useful, and
the 95% interval of the difference, resampling whole databases, excludes zero.** Anything else is
a fail. At exactly that line it would save 9 questions in 100 and lose 5, so a pass near it
is a small gain.

**Control.** The same rule applied to `settled`, which needs no SQL. A tool is not worth building
for what a sentence in the brief would do.

**Secondary**, reported and not decided on: counting `empty` as the same; dropping only what is
both `same` and `settled`; each arm's questions alone; how far the two writers agree, which bounds
how much any of this can be trusted.

**Predictions.**

- `same` drops 20% of the wasted questions, within 10 to 35, and 10% of the useful, within 4 to 18.
- **The difference is +10, within 0 to +22: the check fails**, on the wasted share. A
  different reading usually returns different rows whether or not the wording had ruled it out,
  and a query cannot see the wording. Many askers had also probed the data first, so the
  questions that check would have caught were partly never asked.
- `settled` drops 45% of the wasted, within 25 to 65, and 12% of the useful, within 5 to 25: a
  larger difference than the check's, and a fail too, on the useful share.
- The two writers agree on `same` for 85% of their 53 questions.

**What follows from it.**

- The check passes and the control does not: one small MCP tool that runs two or more readings and
  says whether the answers differ, tested on new questions before anything is claimed for it.
- The control passes, whatever the check does: a line in the `writing_brief`, no tool.
- Neither passes: nothing is built, and AskWise is recorded as looked at and not taken up.

**Not claimed in advance.**

- This is a second look at questions whose verdicts are known. The author has seen the clarify
  round's results and its askers' closing remarks; no reading had been run when this was written.
- A useful question whose readings agree on today's rows is counted as a loss, though its asker
  would have got the same answer. Whether the readings would part on other data is AskWise's other
  idea and is not tested.
- "Wasted" means the benchmark's authors thought the wording clear, not that every reader would.
- The other choices in an ambiguous request are settled by the writer, so a choice that matters
  only together with another can look as if it does not.
- Writers, askers and judges are one model family, and may know the benchmark. Keeping writers in
  their directories rests on instruction, and each reports on it.

**Cost.** About 1.8 to 2.9M tokens, 21 agents, some $6 to $10 on the October plan's assumption. The
askers averaged 61k with the same DDL and wrote no SQL; a writer has some 33 to 40 queries to write
and run. Usage is recorded per agent in `ledger.jsonl`.

## What actually happened

Added after scoring; everything above is as committed. The check dropped 8.3% of the wasted
questions (9 of 108) and 2.7% of the useful (5 of 187), +5.7 points with an interval of -1.4 to
+15.1: **it fails**, as predicted, and by more than predicted, since both shares are below their
ranges. The control fails too: `settled` dropped 38.0% of the wasted and 34.2% of the useful, +3.7
points (-8.4 to +16.6). The prediction for the useful share was 5 to 25, so that one is wrong: a
writer reading the wording could not tell the groups apart. The two writers agreed on `same` for
all 53 of their questions, of which only 4 were `same`, and on `settled` for 83%.

So, by the consequence fixed above: nothing is built, and AskWise is recorded as looked at and not
taken up. No departure from the plan. The cost was 1.47M tokens, under the estimate of 1.8 to 2.9M.
Finding 188, which also has an audit of the `differ` verdicts that the plan did not name.
