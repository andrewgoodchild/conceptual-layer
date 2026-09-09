# Verbalising a query: the report's §8 and its relatives

Four systems turn a query, or its compiled form, back into words. They differ in what they
read from, what they write, and what the words are *for*. This note sets them side by side
because `conquer/normalise.py` implements the first, `conquer/verbalise.py` the last, and the
two in between are the nearest prior work.

| | reads | writes | deterministic | aggregates | optional steps | for |
|---|---|---|---|---|---|---|
| **ConQuer-92 §8, `PVerb`** (Proper 1994) | path expression | normalised ConQuer | yes, rules [V1]–[V46] | [V29] `GROUPED BY` | [V33]-ish gathering | regenerating the text from the stored artifact |
| **CQL `verbalise_query`** (Heath, ActiveFacts, ≤2018) | query graph | English from readings | yes | none in the verbaliser | `raise "REVISIT: Need to emit 'maybe' here"` | reading a conceptual query aloud |
| **GBV-SQL** (Chen et al., arXiv 2509.12612, Sep 2025) | generated SQL | prose, by an LLM | no | whatever the LLM says | whatever the LLM says | a self-check the same LLM then judges |
| **`--explain`** (this project) | ConQuer AST | English from readings + findings | yes | named (`THE COUNT OF …`) | a RISK finding | telling an author what will silently go wrong |

FORML 2 (Halpin & Curland, ORM2-02, 2006) is not in the table because it verbalises
*constraints and fact types*, not queries; `core/forml.py` does that for the reverse-engineering
report. Its hyphen binding and modal forms are about the schema, and a query verbaliser reads
the schema's readings the same way whichever of the four it is.

## §8: text is a view of the path expression

Figure 1 of the report has two arrows between ConQuer-92 and the path-expression level:
parsing down and verbalisation up. §8 defines the second as

    PVerb : PathExpr × ℘(TP) × ℘(Attr × TP) → Σ+

over a path expression already normalised by §7.12's rules, with an environment `L` (the types
to the left, so a verbalisation cannot be ambiguous) and `T` (the typing of variables). §10
names the consequence: two languages, *"a non-ambiguous subset of ConQuer-92 which is used to
verbalise path-expressions in a normalised form"* and *"a more liberal ConQuer-92 language from
a user's point of view"*. The liberal one is what people type; the normalised one is what the
system says back. Nothing the user typed is stored; the path expression is.

`normalise.py` is this arrow from the lowered block (`core/model.md`'s CCM, this project's
path-expression level). What "normalised" comes to in practice is listed in
`conquer/README.md` under `--normalise`; the transcription of the rules themselves is
`conquer-92-semantics-s8-verbalisation-rules.md`. Two departures from the report are worth
recording:

- The report verbalises *before* denotations are expanded; the block has them expanded, so
  `Department: 'ENG'` comes back as `has Department has DepartmentCode: 'ENG'`. That is more
  explicit than [V2] would have produced, and it is the one place the normal form is longer
  than a user would write.
- `!x` ([V6], B.2) is what a unification with a node of the enclosing block becomes. The
  report has it as a denotation the user writes; here it is also what the compiler *says* when
  a correlated sub-query was written some other way.

The check that this is §8 and not a paraphrase is the round trip in
`conquer/tests/test_normalise.py`: 127 operator-suite queries and all 66 BIRD answers compile,
normalise, recompile to the same rows, and normalise again to the same text.

## CQL: the same idea, stopped at the same two places

Clifford Heath's ActiveFacts (`activefacts-cql`, Ruby, MIT) carries fact types with ordered
reading templates (`{0} serves in {1}`) and a `verbalise_query` (verbaliser.rb, line 671 in
the last revision, 2018-11-28) that walks a query graph and either *contracts* — emits `that`
plus the next reading with its first placeholder stripped, when the last noun phrase is that
placeholder — or conjoins with `and`, with `it is not the case that` for negation, adjectives,
role names and stable subscripts. It is the same arrow as §8, from a different intermediate
form, aimed at English rather than at a normal form of its own language.

It stops at exactly two constructs. Optional steps hit `raise "REVISIT: Need to emit 'maybe'
here"` (line 709 of the same file); aggregation has no handling in the verbaliser at all.
Those are, to the construct, the two additions ConQuer-II made over ConQuer-I (Halpin &
Bloesch 1996–97: `maybe` for the left outer join, and the group functions — see
`conquer-history.md` §3–4). `normalise.py` covers both: `OPTIONALLY` for a step whose join is
outer, `THE COUNT OF x GROUPED BY … AS c` for a grouped aggregate and `THE AVERAGE v IN (…)`
for one over its own path.

What `normalise.py` does not attempt that CQL does: contraction into one running sentence,
and choosing among several readings of a fact type for the smoother join. A normal form wants
one step per fact type and the first reading, so neither applies to it; `--explain`'s English
would benefit from the first, and does not yet do it.

## GBV-SQL: the arrow without a model to read from

Chen et al. (2025) have an LLM paraphrase its own generated SQL back into a natural-language
description and have the same LLM judge that description against the original question —
"grounded back-verbalisation". No template, no published prompt, no code; because the
paraphrase step is itself unreliable they add a binary selector that also looks at execution
results. The abstract reports 63.23% execution accuracy on BIRD, +5.8 absolute over their
baseline; on the reading of the paper's ablation that prompted this note, the back-translation
step on its own accounts for about +1.4 of that and the selector for the rest (not
independently checked here).

The point of setting it beside §8 is that it is the same instinct — *read the compiled thing
back and compare it with what was meant* — done without a conceptual model, so the reading
back has to be done by the same fallible component that did the writing, and then judged by
it again. With a model, the reading back is a function: the readings are in the schema, the
path is in the block, and the verbaliser cannot mis-describe a join because it does not
describe anything it did not find. That is the whole difference between `--explain` finding
*"Satscore must actually have a SchoolClosedDate — rows where it is absent are dropped"* on
BIRD Q41 and a paraphrase that might or might not mention it. The cost is the model, which is
what `reverse/` exists to supply.

## `--explain` is not §8

`verbalise.py` walks the ConQuer AST, not the block, and writes English of its own wording
with findings attached (RISK / CAUTION / NOTE). It is the report's *idea* of reading the query
back, applied where it pays on a text-to-SQL workload: at the misreadings — a dropped optional
fact, a verb ambiguity resolved by taking the first reading, an aggregate over an entity type.
It now prints the §8 form too, under **Normalised**, so the two stand together: English for a
reader who does not know ConQuer, normalised ConQuer for one who wrote the query and wants to
see what the compiler made of it.
