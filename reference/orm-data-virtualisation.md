# An ORM data virtualisation layer over many databases

**Superseded by `reference/consolidated-plan.md` (16 Sep)**, which merges this with the 2026
restatement of the 1998 thesis. What survives from here and is not repeated there: the taxonomy
of how virtualization layers work, the homonym evidence against name-matching, and the argument
for graded coverage over exactness. What changed: execution is DuckDB with sources attached, and
the resource model is generated rather than hand-written.

Design note, 15 September 2026. Nothing here is built. It is written down because the question
keeps arriving — "how would you query 300 databases through one conceptual model?" — and
because the answer is largely *already settled* in this lineage and worth not re-deriving.

The prior art is two pieces, and they disagree in a way that matters.

**Balsters & Halpin, "Modeling Data Federations in ORM" (ORM workshop, OTM 2007).** Each
component database is modelled in ORM; the federated schema is defined by **exact views** over
those components, so the global schema is itself a proper ORM model carrying its own
constraints. The federation is either right or it is not.

**The 1998 thesis (`../thesis-revisit`).** A query written in **ConQuer notation** against a
coarse enterprise model of 10–400 strategically important concepts is translated to a
conceptual schema, *approximated* against each component database's **resource model** by
description-logic subsumption, disjointness and type-relatedness, and the databases **ranked**
by a relevance function in [0,1]; where a mapping exists the query is translated down to the
chosen database. Two constructs carry the mess: a **bridging model** describes a *partial*
integration across two or more databases with a **bridge quality** in [0,1] — the thesis's
BM-1 joins on a customer number that matches about 80% of the time and records `0.8` — and a
**resource ranking model** is a query fragment plus a weighted partial order over resources,
applying to any query it subsumes.

For a warehouse nobody will ever integrate exactly, the graded design is the one that survives
contact. Build that, and treat exactness as the special case where the bridge quality is 1.

## The shape

**One global model, N resource models.** A CCM already separates `concepts` from `mapping` as
independent top-level keys, which is exactly the indirection this needs and costs nothing:

| | |
|---|---|
| global model | a CCM with concepts and **no** mapping — purely conceptual |
| resource model | a fragment of the global model's concepts, plus its own `mapping` block |

A query is written once against the global model and means the same thing over every source.

**The one format change.** A mapping table is `{"id": "t.circuits", "name": "circuits"}`. It
needs a `source`. That also closes a hole that exists today: nothing checks that a model and
its `--db` correspond, so pointing a model at the wrong database emits SQL that can silently
return wrong rows rather than failing.

## Planning is source selection

Given a query over the global model, compute which sources can answer which parts — the
thesis's `approx`/`ans` — and rank them. Three outcomes, all first-class:

1. **One source answers all of it.** Push the whole query down. The common case, and it must
   stay exactly as fast as today.
2. **Several sources are needed.** Push down maximally per source in that source's dialect
   (`core/binding-sql92.md` is already the dialect seam), then join the residue locally — and
   only on an identifier a bridge declares.
3. **No source can.** Say so, and say what is missing. Failing loudly here is the point of
   having a conceptual layer at all.

## Bridge quality should be measured, not asserted

This is the one place to go beyond the thesis. There, bridge quality is a number a human
supplies. `reverse/population.py` already computes value containment for rule 9c — coverage,
type agreement, name evidence, and the value-distribution test from Zhang et al. (VLDB 2010).
Point that at two columns in *different* databases rather than two in one, and the bridge
quality falls out of the data.

Then every federated answer carries its number: *this joined across a bridge that matches 80%
of rows*. Without it you have built a machine that produces confident wrong totals, which is
the failure this project keeps finding in every other guise.

## What the measurements say not to do

- **Do not expect the conceptual layer to make query writing more accurate.** Measured
  repeatedly on BIRD at **0** — the language is worth nothing over SQL, the model's English is
  worth +2 to +4 whatever it says, and the level-2 abstraction is worth nothing at all
  (findings 43, 69, 73). The layer's value in a federation is **source selection and
  explanation** — which databases can answer this, and how well. Selling it as accuracy would
  be selling something already disproved here.
- **Do not integrate by matching names.** Across the eleven BIRD models there are exactly two
  entity-name collisions, `Card` and `Race`, and **both are pure homonyms**: a bank card and a
  Magic card; a species and a Grand Prix. Two out of two are false friends.
- **Do not assume declared keys.** 7,860 tables across Spider 2.0's 152 real Snowflake
  databases declare no primary or foreign key at all — the format has no field for one. Rule 1
  derives nothing from any of them without inference, and inference on Spider runs 69% recall
  at 97% precision, so roughly a third of references stay missing.

## Build order

1. `source` on mapping tables, a connection registry, and a **loud refusal** for a query
   spanning sources. Useful on its own: it fixes the wrong-database hole.
2. **Source selection across N models, no federation.** Answer "which database can answer this,
   and how well?" Highest value, lowest risk, and independently useful as data discovery —
   which is what the 1998 thesis was for.
3. Federated execution for the easy case: both sides pushed down, merged locally on a declared
   bridge key.
4. Bridge quality computed from the data, replacing the asserted number.

Steps 1 and 2 are worth committing to. Steps 3 and 4 are where it becomes hard, and step 2
should be measured before spending on them.
