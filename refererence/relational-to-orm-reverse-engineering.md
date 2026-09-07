# Reverse engineering a conceptual model from existing tables

Compiled 6 September 2026. The question behind this note: can a ConQuer-92 compiler take an
existing SQL database and derive the ORM schema it needs, instead of being handed one?

The short answer is that this is an orthodox ORM procedure, not a workaround. Halpin's own
tooling shipped it, his own specification lists it as part of the method, and the definitive
treatment came out of the same department that produced ConQuer-92. What the literature is
equally clear about is that the output is a **draft** requiring human refinement, and it is
worth being precise about which parts are sound and which are guesses.

## 1. It is part of the method

The ORM normative specification lists reverse engineering among ORM's procedures:

> "ORM includes graphical and textual languages for modeling and querying information at the
> conceptual level, as well as procedures for designing conceptual models, transforming between
> different conceptual representations, forward engineering ORM schemas to implementation
> schemas (e.g. relational database schemas, ontologies, object-oriented schemas, XML schemas)
> and **reverse engineering implementation schemas to ORM schemas**."
>
> — Franconi & Halpin, *ORM Abstract Syntax and Semantics*, BETA 3, 17 March 2020, Introduction

## 2. The shipped implementation: Visio for Enterprise Architects

**Halpin, T., Evans, K., Hallock, P. & MacLean, B. (2003).
*Database Modeling with Microsoft Visio for Enterprise Architects.* Morgan Kaufmann.
Chapter 8, "Reverse Engineering and Importing to ORM".**

VEA's ORM source model provided "forward and reverse engineering to/from physical database
schemas" (Halpin, *Microsoft's new database modeling tool: Part 2*, Journal of Conceptual
Modeling, August 2001, `orm.net/pdf/JCM2001Aug.pdf`). The chapter states the mapping rules:

| Relational construct | ORM result |
|---|---|
| Simple primary key | "displays as the reference mode of the entity type" |
| Composite key, all key fact types shown | "appears as a primary, external uniqueness constraint" |
| Foreign key | fact type whose relationship name has "FK *n*" appended |
| Column that is neither simple PK nor FK | "its underlying fact type is displayed as a relationship from the table entity type to a value type" |
| View | fact type marked `**`, which the chapter concedes "is not strictly correct, since views are typically not materialized" |

And the honest caveat, which is the sentence to quote at anyone who calls the approach
sacrilege, because it is Halpin conceding the point himself:

> "In practice, any draft ORM schema obtained by reverse engineering usually needs many
> refinements."

The refinements the chapter names: rename predicates, consolidate redundant value types,
replace injective (one-to-one) relationships with subtyping, and add missing constraints.
The chapter also notes an asymmetry: the tool "cannot further reverse engineer a logical
database model created in this way to an ORM schema."

## 3. The definitive academic treatment, from UQ

**Bird, L. J. (1997). *Data Reverse Engineering: from a Relational Database System to a
3-Dimensional Conceptual Schema.* PhD thesis, Department of Computer Science and Electrical
Engineering, The University of Queensland.**

Same department and same period as ConQuer-92 itself and as the 1998 multi-database thesis
discussed in `conquer-history.md`. Cited by Halpin in *Fact-Oriented Modeling: Past, Present
and Future*. The "3-dimensional" conceptual schema is the ORM/NIAM fact-based model.

Related, by the same group: **Bird, L., Goodchild, A. & Halpin, T. (2000). "Object Role
Modelling and XML-Schema."** *Proc. ER 2000*, Salt Lake City, LNCS, 309–322 — the forward
direction, ORM to XML Schema.

## 4. The classical relational reverse-engineering literature

- **Shoval, P. & Shreiber, N. (1993). "Database reverse engineering: from the relational to the
  binary relationship model."** *Data & Knowledge Engineering* 10, 293–315. The closest fit of
  the classical papers, because the binary-relationship model *is* NIAM's model. Algorithmic
  transformation of a relational schema to a binary-relationship schema.
- **Chiang, R., Barron, T. & Storey, V. (1994). "Reverse engineering of relational databases:
  extraction of an EER model from a relational database."** *Data & Knowledge Engineering* 12,
  107–142. Combines schema analysis with **data instance analysis**, which is how you recover
  what the catalog does not declare.
- **Premerlani, W. & Blaha, M. (1994). "An approach for reverse engineering of relational
  databases."** *Communications of the ACM* 37(5), 42–49. With the companion
  **Blaha & Premerlani (1995), "Observed idiosyncrasies of relational database designs,"**
  *WCRE 1995*, 116 — a catalogue of the ways real schemas violate the assumptions.

## 5. Current tools that do it

- **FactEngine "Boston"** reverse engineers a database into ORM and imports NORMA `.orm` files.
  <https://factengine.ai>
- **ActiveFacts / CQL** (Clifford Heath). The Microsoft AdventureWorks schema was reverse
  engineered into CQL: <https://github.com/infinuendo/AdventureWorks>. Endorsed on orm.net.
- **CaseTalk**, **ORM Studio** — both listed under tools at <https://www.orm.net/resources.html>.

## 6. Proposed derivation rules for this project

Inverting Halpin's Rmap, targeting the ORM functions the ConQuer-92 semantics need (§2 of the
report). Confidence column matters: only the first three are sound, the rest are heuristics that
belong in a review step.

| # | Catalog input | ORM output | Confidence |
|---|---|---|---|
| 1 | Table with its own primary key | `EntityType`, `PreferredIdentifier` = the key columns | sound |
| 2 | Non-key column `c` of table `T` | binary `FactType` T–c, `Player` = the column's value type; mandatory iff `NOT NULL`; uniqueness on the T role | sound |
| 3 | Foreign key column | binary `FactType`, `Player` of the far role = the referenced `EntityType` | sound |
| 4 | Table whose key is wholly foreign keys | n-ary `FactType`; objectified if anything references it | sound if keys declared |
| 5 | `UNIQUE` constraint on a non-key column | uniqueness constraint on that role | sound |
| 6 | `CHECK (c IN (…))` | `ValueRestriction` on the value type | sound |
| 7 | One-to-one FK between two primary keys | candidate `SubtypeFact` | heuristic |
| 8 | Discriminator column plus nullable column groups | candidate subtype with a `SubtypeDerivationRule` | heuristic |
| 9 | Undeclared FK inferred from naming or from data | fact type | guess — must be confirmed |
| 10 | Column naming, plurals, prefixes | `TNm`, `PNm`, `RNm`, `Pre`, `Post`, `MFix` | guess — this is the naming overlay |

Rows 1 to 6 are recoverable from `information_schema` alone. Row 4 fails silently on databases
without declared foreign keys, which is the single hard prerequisite. Rows 7 to 10 are exactly
the "many refinements" Halpin warns about.

Note that rules 1 and 2 collapse two pieces of ConQuer-92 machinery: because entity instances
are already their key values, the `Denote` function of §7.13 and the entity-to-value expansion
of §5.9 become no-ops. That is a simplification of the compiler, not a compromise of it.

## 7. Recommended pipeline

Do not have the compiler read the catalog. Have a generator read the catalog and emit a `.orm`
file, then let a human refine it in NORMA or Boston, then have the compiler consume the refined
`.orm`.

```
information_schema ──► derive (rules 1–6, flag 7–10) ──► draft .orm
                                                            │
                                          human refinement ─┤ NORMA / Boston
                                                            ▼
                                     refined .orm ──► ConQuer-92 compiler ──► SQL
```

This answers the orthodox objection directly. The conceptual schema stays a human artefact and
keeps its independence from the table layout, which is the argument Proper makes on page 3 of
the report. The generator only removes the blank-page problem. It is precisely the workflow
chapter 8 of the Visio book prescribes.

Schema and metamodel files are in `orm-metamodel/`; see `orm-metamodel.md`.
