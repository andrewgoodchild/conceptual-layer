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

| | |
|---|---|
| `questions.json` | the sample, with gold SQL (never copied into a working directory) |
| `material/` | per-database DDL, schema listing, FORML; the primer |
| `build.py` | makes one scratch directory per (arm, database) under `work/` |
| `work/<arm>/<db>/answers.json` | what each agent wrote; `answers-before-*.json` the earlier runs |
| `score.py` | BIRD's execution accuracy, plus loud vs quiet failure, per arm |
| `results-before-fkfix.json` | as run |
| `results-before-gaps.json` | after the foreign-key join fix, two databases re-run |
| `results-three-arms.json` | after the four coverage gaps, four databases re-run |
| `results-five-arms.json` | all five arms, the two FORML arms added |
| `results.json` | all eight arms: the three no-evidence arms added, every ConQuer arm re-scored with the compiler as of findings 20-35 |
| `semantic/` | the modellers' how-to and checker; `work/semantic/<db>/` holds each modeller's fragment and merged model, copied to `../models/<db>.semantic.ccm.json` |
| `findings.md` | every defect the pilot exposed, with its status |

The numbers and what they mean are in `../README.md` under "The blind pilot".
