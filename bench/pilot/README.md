# The blind pilot

One hundred BIRD mini-dev questions, stratified by difficulty and database, answered by
fresh Sonnet agents that had never seen this repository, in eight arms with identical attempt
budgets and feedback loops. The gold SQL was absent from every working directory. Each arm's
`try` command runs a candidate and shows rows, never correctness.

| Arm | Sees | Writes |
|---|---|---|
| `direct` | the DDL | SQL |
| `conquer` | the model's schema listing and a one-page primer | ConQuer |
| `modelled` | the DDL and the report's FORML excerpt | SQL |
| `conquer_forml` | as `conquer`, plus the full FORML verbalisation | ConQuer |
| `modelled_full` | the DDL and the full FORML verbalisation | SQL |
| `direct_noev` | the DDL, **no evidence** | SQL |
| `conquer_noev` | the schema listing and the primer, **no evidence** | ConQuer |
| `conquer_sem` | as `conquer_noev`, against a model in which separate modeller agents encoded the evidence as derived fact types, subtypes and macros (`semantic/`); the FORML states each as `... IFF ...` | ConQuer |
| `modelled_sem` | the control for `conquer_sem`: the DDL plus the same definitions as English, evidence withheld | SQL |
| `conquer_run2`, `conquer_run3` | `conquer` again, two more independent writers | ConQuer |
| `conquer_vote` | no agent: `vote.py` keeps, per question, the candidate of the three writers whose result set the most of them share | ConQuer |
| `conquer_select` | a selector agent given the three writers' candidates, choosing one | ConQuer |
| `conquer_verified` | a verifier agent given the `conquer` arm's answers as drafts, accepting or revising each | ConQuer |
| `conquer_opus`, `direct_opus` | `conquer` and `direct` with Opus as the writer | ConQuer, SQL |
| `conquer_logged` | `conquer` again, with `try` recording **every** query tried and not only the one kept (finding 57-58). `refusals.py` replays each refused attempt under `--permissive` and runs the SQL it would have produced, which is how "do the refusals help?" gets an answer instead of an argument | ConQuer |
| `conquer_dc`, `conquer_plan`, `conquer_shots` | three writers differing in **strategy** rather than in sampling: divide-and-conquer, plan-before-writing, self-made exemplars. Finding 68: 77, 76, 75 against the base arm's 71 in one session, and the diversity the claim rests on does not appear — they agree *more* than three same-prompt writers did. **Finding 76**: re-running the first of these gave 64 and 62 with the primer, compiler and scorer each exonerated, so the *size* is not established — compare arms within a session, never across | ConQuer |
| `conquer_chase_vote` | the execution-consistency vote over those three: 76, a point below simply taking the best of them | ConQuer |
| `modelled_abstract`, `conquer_abstract` | the model's English said at Bird's second level of abstraction (`model/abstract.py`) rather than flat — a third the length. Finding 69: 68 and 65 | SQL, ConQuer |
| `modelled_full_v2`, `direct_v2` | the controls that make those two mean anything: the flat arm and the baseline re-run under the *same* prompt, since the recorded arms' prompt could not be reproduced. 70 and 68 — so the prompt was worth two points and the shaping nothing | SQL |
| `conquer_noev_lookup` | `conquer_noev` plus `./lookup "<text>"`, which finds where a literal lives in the data (`lookup.py`) | ConQuer |

| | |
|---|---|
| `questions.json` | the sample, with gold SQL (never copied into a working directory). A verbatim subset of BIRD, so not distributed: `sample.py` rebuilds it from the download |
| `material/` | per-database DDL, schema listing, FORML; the strategy prompts. The per-database files are listings of BIRD's schemas, so they are not distributed either: `material.py` regenerates them from `bench/models/`, and `../ablation/models.py` the three `schema-refs-*` variants. The primer now comes from `conquer/primer.md`, so an arm reads what `conquer.py --primer` prints; each arm's `work/` copy records the text that run was given |
| `build.py` | makes one scratch directory per (arm, database) under `work/` |
| `work/<arm>/<db>/answers.json` | what each agent wrote; `answers-before-*.json` the earlier runs |
| `score.py` | BIRD's execution accuracy, plus loud vs quiet failure, per arm |
| `results-before-fkfix.json` | as run |
| `results-before-gaps.json` | after the foreign-key join fix, two databases re-run |
| `results-three-arms.json` | after the four coverage gaps, four databases re-run |
| `results-five-arms.json` | all five arms, the two FORML arms added |
| `results.json` | all eight arms: the three no-evidence arms added, every ConQuer arm re-scored with the compiler as of findings 20-35 |
| `semantic/` | the modellers' how-to and checker, plus `build.sh`, which merges every fragment into `bench/models/<db>.semantic.ccm.json` — run it after `bench/run.sh`, because the merge is against the base model that builds. `work/semantic/<db>/` holds each modeller's fragment, their merged model, and the copy of `check.py` they actually ran (the copies differ from `semantic/check.py` only in how they locate the repository root; that one is canonical) |
| `lookup.py`, `vote.py`, `ablation.py` | the ablation round's tooling: the value-lookup tool, the execution-consistency vote, and the table of each arm against its base with the per-question flips and the oracle |
| `refusals.py` | the refusal experiment: 143 attempts, 7 refused, **0 of them a judgement about meaning**. What fires is parse-level, and the one real fan trap in the run compiled cleanly because the check guards aggregates and that one multiplied a projection |
| `corpus.py`, `corpus-baseline.json` | every ConQuer query the pilot wrote, recompiled against a recorded baseline: the SQL diffed character for character, and with `--rows` the old and the new run side by side to say whether the answer moved. Eleven hundred queries over eleven schemas, in under a second. Run it after any compiler change, and `--update` when the change is intended |
| `results-eight-arms.json` | the eight arms before the ablation round; `results.json` is all sixteen, every ConQuer arm scored with the compiler as of finding 40 |
| `findings.md` | every defect the pilot exposed, with its status |

The numbers and what they mean are in `../README.md` under "The blind pilot".
