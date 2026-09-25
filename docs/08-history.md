# 8 — Where ConQuer came from

The complete record of the language, and what became of it. Sources: all three ConQuer
papers, Halpin's ORM white paper, DBLP for both authors, and the Wayback Machine for
infomodelers.com. Every work named here is listed in [`CITATION.cff`](../CITATION.cff).

## 0. Before LISA-D: the method, the language, and who borrowed from whom

Added 13 September 2026, prompted by the question "so Nijssen borrowed from Meersman?" He did
not, and the direction is worth writing down, because this file used to begin at LISA-D — one
generation late and in the wrong country.

**The method came first, and Nijssen's own debt is to Falkenberg.**

| year | who | what |
|---|---|---|
| 1973 | E. Falkenberg | generalises binary relationships to n-ary |
| 1974 | J.R. Abrial | a binary semantic model |
| 1975 | M.E. Senko | binary relationships (DIAM) |
| 1976 | E. Falkenberg | proposes the framework he calls the **object-role model** — where the name ORM comes from |
| 1976 | G.M. (Sjir) Nijssen | adapts it with the circle-box notation, a linguistic orientation and a design procedure, as **ENALIM** (Evolving NAtural Language Information Model) → **NIAM** |

Nijssen joined Control Data in 1970 at its European headquarters in Brussels, and developed
fact-based modelling there through the mid-1970s. NIAM first stood for *Nijssen's* Information
Analysis Methodology and was generalised later to *Natural language*, since he was one of many
contributors. Sources: Halpin's *Object-Role Modeling (ORM/NIAM)* (orm.net/pdf/springer.pdf),
Wikipedia's ORM and G. M. Nijssen articles, and the PNA Group's own history page.

**The language came second, from a colleague in the same building.**

> R. Meersman. *The RIDL Conceptual Language*. International Centre for Information
> Analysis Services, Control Data Belgium Inc., Brussels, 1982.

**RIDL** — *Reference and IDea Language* — is the first query language of this family, written
over NIAM schemas. So Meersman built a language *for* Nijssen's method; the influence does not
run the other way.

It covered **querying, updating and integrity rules** in one conceptual vocabulary. The lineage
then narrowed as it formalised: LISA-D and ConQuer-92 are query-only, and this project inherits
that — `README.md` says there is no update sublanguage because the report has none.

**RIDL\*, the workbench — and the direction `reverse/` runs backwards.**

> O. De Troyer, R. Meersman, P. Verlinden. *RIDL\* on the CRIS Case: A Workbench for NIAM*.
> Proc. IFIP WG 8.1 Working Conference on Computerized Assistance during the Information
> Systems Life Cycle (CRIS), 1988.
>
> O. De Troyer et al. *RIDL\*: a tool for the computer-assisted engineering of large databases
> in the presence of integrity constraints*. **ACM SIGMOD Record 18(2):418–429**, June 1989.
> doi:10.1145/66926.66965 — Crossref's record lists only the first author.

It captured NIAM schemas graphically, analysed them, and transformed them into relational
designs under the control of a rule base, **carrying the integrity constraints through** — Rmap
with a CASE tool around it, and the forward direction of what `reverse/` does in reverse. The
CRIS case was the standard conference-registration problem CASE tools were compared on.

**Then both halves moved to Queensland.** In the 1980s Falkenberg and Nijssen both went to the
University of Queensland, where the method was developed further. That is why Halpin's PhD is
UQ, why Bloesch's is UQ, and why the Asymetrix Research Laboratory that published report 94-5
sits inside UQ's Department of Computer Science. Two institutions carry the entire chain:
Control Data Brussels, then UQ.

**RIDL outlived the tooling.** Meersman went to VUB and founded STARLab, where fact-based
modelling became ontology engineering (**DOGMA**; a fact type becomes a *lexon*), and RIDL came
back as an ontology commitment language:

> D. Trog, Y. Tang, R. Meersman. *Towards Ontological Commitments with Ω-RIDL Markup Language*.
> Springer LNCS, 2007, pp. 92–106. doi:10.1007/978-3-540-75975-1_8
>
> N. Bach, R. Meersman, P. Spyns, D. Trog. *Mapping OWL-DL into ORM/RIDL*. Springer LNCS, 2007,
> pp. 742–751. doi:10.1007/978-3-540-76888-3_96

Meersman also co-founded the **OTM** conference series — which is where Clifford Heath's
Constellation Query Language (2009) and *A Simple Metamodel for Fact-Based Queries* (2013)
appeared. The nearest living successor to ConQuer publishes at the conference founded by the
author of its oldest ancestor.

**LISA-D had a tool, and the history of this family has never mentioned it.** [HPW94] §3 is
*"Doolittle: A Provisional LISA-D Tool"* — a CASE tool with verify-schema, redraw and zoom, an
interactive prompt where `ADD` and `DELETE` statements are typed and answered, and a feature
`render/` does not have: **the same schema drawn in either ER or PSM/NIAM conventions**, the
user's choice. The name is presumably deliberate; the window title in the screenshots reads
*Lisa-Doolittle*.

Its surface language, for comparison with a ConQuer path:

    Political-entity having-as Air-force CONTAINING Squadron known-as Squadron-name '316'

`conquer/conquer-2026.md` lists what ConQuer-92 restricted away from it: updates with a
minimal-population semantics, the complex object types and the `CONTAINING` / `COMPRISING`
operators that walk them, constraints written in the language itself, and explicit universal
quantification.

**What the report itself says about any of this: nothing.** ConQuer-92's twelve references
([Bar84] to [Sto77], at the end of the report)
cite ter Hofstede, Proper & van der Weide for LISA-D and Halpin for ORM, and **name RIDL,
Meersman, Nijssen and Falkenberg not once**. Everything in this section is reconstructed from
the literature around the report rather than from it.

**The grammar was written down, and some of the syntax survives.** There is a second Control
Data report, and Christophe Debruyne's 2013 VUB thesis cites it:

> O. De Troyer, R. Meersman, F. Ponsaert. *RIDL user guide*. Research report, International
> Centre for Information Analysis Services, Control Data, 1983.

No copy of either report was found, but the thesis quotes RIDL constraints directly —

    EACH A IS IDENTIFIED BY (B S A) AND (D W C U A).

— and its **R-RIDL**, a dialect *"based on the original RIDL language (see [DTMP83])"* for
querying RDF, ships a full ANTLR grammar (Appendix C) whose top rule is
`LIST setExpression | FOR setExpression LIST … AS …`, with worked examples:

    LIST Artist
    LIST Name of Artist
    LIST Name of Artist with Gender with Code = 'F'

Debruyne also records what RIDL was for — *"formal syntactic support for information and
process analysis, semantic specification, and constraint definition as well as a query/update
language at a conceptual level"*, over binary fact types only — and one claim that lands on
this project: citing Halpin (1989) and Halpin & Morgan (2008), that **RIDL is more expressive
than an ORM diagram for external uniqueness constraints**, because the diagram cannot say which
join path does the identifying. `model/model.md` §2.4 now records that the CCM cannot say it
either.

⚠️ **Still not verified.** The 1982 and 1983 reports themselves: everything above is quoted at
one remove, through a 2013 thesis and a dialect descended from RIDL rather than from the
grammar. The 2007 Ω-RIDL entry is D. Trog, Y. Tang & R. Meersman, RuleML, **LNCS 4824**, pp.
92–106 — Crossref carries the authors and pages but no date parts, and the volume is from
Debruyne's bibliography. DBLP, which §1 used for the publication counts, was behind a bot check
on the day this section was written.

## 1. There was never a ConQuer-III

**Three publications, ever. The last is 1998.**

| Title | Authors | Venue | Year |
|---|---|---|---|
| ConQuer: A Conceptual Query Language | Bloesch & Halpin | ER'96, LNCS **1157**, pp. 121–133 | 1996 |
| Conceptual Queries using ConQuer–II | Bloesch & Halpin | ER'97, LNCS **1331**, pp. 113–126 | 1997 |
| Conceptual Queries | Halpin (sole) | *Database Newsletter* 26(2), Mar/Apr | **1998** |

The 1998 item is a practitioner summary of ConQuer–II, not a new version.
Negative evidence: **DBLP** for Halpin (106 entries, 1989–2021) and
Bloesch (6 entries, record **ends 1999**) list only the two ER papers;
**OpenAlex** full-text search returns only those two; and Halpin's own
curated *Conceptual Queries* page at orm.net lists exactly these three.

## 1b. There IS a full ConQuer specification — with BNF grammars

Not from Bloesch or Halpin, and not where anyone looks:

> **H. A. Proper, "ConQuer-92 — Revised report on the conceptual query
> language LISA-D", Asymetrix Report 94-5** (marked *Confidential*),
> Asymetrix Research Laboratory, Dept of Computer Science, University of
> Queensland. 87 pages. Public since 2021: **arXiv:2105.11926**

Verified — downloaded and read. Its abstract:

> *"the conceptual query language ConQuer-92 is introduced. This query
> language serves as the backbone of **InfoAssistant's** query
> facilities… This report is solely concerned with a formal definition."*

**It contains Appendix A "Grammar of Path Expressions" and Appendix B
"Grammar of ConQuer-92" — concrete syntax in BNF**, with hierarchical
record structures for storing expressions, plus ORM formalisation,
multisets, a multiset relational algebra, denotational semantics,
verbalisation rules, parsing and ambiguity handling, and normalisation.

⚠️ `pdftotext` drops the operator glyphs from the grammar productions —
the non-terminals (`<group function>`, `<logical connector>`,
`<set comparitor>`) extract fine but the terminals are empty. **Read the
PDF visually to use the grammar.**

Its layered architecture is a compiler stack:

```
        ConQuer-92           <- concrete syntax, parsing, verbalisation
   Path Expression Queries   <- abstract language
 Multiset Relational Algebra <- semantics          --> SQL-92 (implementation)
          NULLs              <- multisets, populations
```

**The SQL-92 mapping was promised and never delivered.** The report says
*"The implementation of ConQuer-92 in SQL-92 will be treated in a
separate report"* — that report does not appear in Proper's own
publication list and cannot be found. So the *language* is fully
specified in public; the *SQL compiler* never was.

This also corrects the lineage. ER'96's acknowledgements thank **Erik
Proper** for *"formalizing an alternative version of the language and…
suggesting the name 'ConQuer'."* The real chain is:

**LISA-D → ConQuer-92 (Proper, Asymetrix, 1994) → ConQuer-I (ER'96) →
ConQuer-II (ER'97)**

and §0 puts the three generations before LISA-D in front of it:
**Falkenberg's object-role model → Nijssen's NIAM → Meersman's RIDL**.

Companion Asymetrix reports, all free on arXiv: Query By Navigation
(2105.09562), Spider Queries (2105.10349), Point to Point Queries
(2102.01411), Computer Supported Query Formulation (2105.09009),
Proper & Halpin Conceptual Schema Optimisation (2105.12647).

## 1c. ActiveQuery itself — no manual survives

Searched thoroughly and found nothing: the Wayback Machine holds only 59
infomodelers.com URLs, all crawled *before* ActiveQuery shipped, with
zero hits for "ActiveQuery" or "ConQuer"; asymetrix.com's tool pages
exist only as 404 stubs; visio.com has no product pages; archive.org's
software collection has no InfoAssistant, ActiveQuery or VisioModeler.

Two primary sources nevertheless exceed the ER papers:

**How it actually shipped** — Bloesch's own *Journal of Conceptual
Modeling* column, June 1998:

> *"Visio's Preferred Customer Edition of InfoModeler includes the
> prototype tool ActiveQuery. ActiveQuery is an **Excel add-in and an
> ActiveX control** that can be used to build English like database
> queries from your InfoModeler models."*

**The engine mechanism** — **US Patent 5,590,322**, *"Method and
apparatus for the modeling and query of database structures using natural
language-like constructs"*, Harding & McCormack, assignee **Asymetrix**
(later Visio), filed 1995, issued 1996; continuation of US 5,495,604
(1993). 36 pages, 27 claims. Specifies the **Fact Compiler / Tree
Interpreter / Query Mapper**, the fact-tree outline query form, and a
recursive **`Node.ToSQL`** mapping algorithm. It never says "ConQuer",
but it is the patent covering that engine. No ConQuer or ActiveQuery
patent exists (Google Patents: "Terry Halpin" → 0 hits; WIPO applicant
`InfoModelers` → 0).

## 2. What happened — Halpin's own account

From *"Object-Role Modeling: an overview"* (Halpin, **Microsoft
Corporation**), orm.net/pdf/ORMwhitePaper.pdf:

> "In 1997, InfoModelers Inc. released a restricted version of a powerful
> ORM query tool, named 'ActiveQuery' … **With the acquisition of
> InfoModelers by Visio Corporation, which in turn was acquired by
> Microsoft Corporation, the ActiveQuery product is no longer available.**
> However Microsoft has made VisioModeler available as a free download,
> and it is possible that the technology underlying ActiveQuery may
> appear in some later tool."

The chain:

- **Asymetrix Corporation** (Paul Allen) Database Division → spun off
  **October 1996 as InfoModelers, Inc.**, Bellevue WA. InfoModeler
  shipped February 1994; **InfoAssistant** was the ConQuer–I tool.
- **ActiveQuery** = the ConQuer–II tool, due *"late-1997 … as an OLE
  control for Windows applications"* — shipped as an **Excel add-in and
  ActiveX control** bundled with Visio's Preferred Customer Edition of
  InfoModeler, never as a standalone product.
- **20 January 1998**: Visio agrees to acquire *"substantially all the
  assets of InfoModelers, **including its InfoModeler and ActiveQuery
  technology**"*; 15 employees including Halpin transfer.
- **13 May 1997**: InfoModelers–Visio partnership. By 1998 both authors
  are at Visio — Halpin *Director of Database Strategy*, **Bloesch
  *Director of Database Software Modeling***.
- **2000**: Microsoft acquires Visio. Halpin's affiliation becomes
  Microsoft.
- **ActiveQuery never shipped in a Microsoft product.** Halpin's 2001
  three-part series on Visio for Enterprise Architects describes VEA's
  ORM support in detail; the string "quer" appears **once**, noting only
  that nested object types generate derived predicates "mainly designed
  to facilitate conceptual queries." The hook survived; the tool did not.
  Separately: *"Although automatic translation from ConQuer to SQL is
  provided in ActiveQuery, VisioModeler does not currently support this."*
- **VEA** shipped with Visual Studio .NET (2002), .NET 2003 and **VS 2005**,
  and not after — the last build with a real ORM source model. Visio 2010
  was the last with the legacy DB solution; Microsoft removed it in
  **Visio 2013**.
- **NORMA**, Halpin's current open-source ORM tool, has **no usable query
  capability** — internally it carries a relationally complete
  `QueryBase`/`Subquery`/`QueryParameter` role-path algebra, but only to
  serve derivation rules: no editor, no execution, 0 of 114 sample `.orm`
  files use it, and zero occurrences of "quer" in 18 years of release
  notes. ORM 2 Technical Report 1 (2005) promised *"ORM queries"* in a
  planned textual language; never delivered.
- **Closest living successor**: Clifford Heath's **CQL / ActiveFacts**
  (github.com/cjheath/activefacts) — executes multi-hop conceptual joins
  as natural-language paths, but SQL generation for queries was never
  finished and it has been dormant since ~2018. Halpin endorses it on
  orm.net. It claims no ConQuer lineage. Its query verbaliser is set
  beside the report's §8 in §7 below.
- **Bloesch's path**: UQ PhD 1993 — *Signed Tableaux: a Basis for Automated
  Theorem Proving in Nonclassical Logics*, extending analytic tableaux to
  relevant and paraconsistent logics — → SVRC
  Cogito → Asymetrix → **VP Engineering, InfoModelers** → Visio 1998 →
  **Microsoft** via the 2000 acquisition, where his patents show work on
  **"Oslo" / the M language / SQL Server Modeling**, later **Microsoft
  Graph**. On ORM programme committees until 2013.

**Where the query story actually went: datalog — and it is still going.**
The last ORM-native attempt at a textual language is **Curland, Halpin &
Stirewalt, *A Role Calculus for ORM*, OTM 2009 Workshops, LNCS 5872,
pp. 692–701**: a role calculus to underpin textual languages for ORM, so
that *"business rules and queries"* can be written in a language business
users can read, claiming an advantage in **semantic stability** from being
role-based rather than attribute-based. That is the published prior art for
the role-path level this project lowers through — see
`model/conquer-paths-vs-orm-role-paths.md`. (Springer paywalls it; this is the
indexed abstract, not the paper.)

Then "Mapping ORM to Datalog: An Overview" (Halpin, Curland, Stirewalt,
Viswanath, McGill & Beck, OTM 2010), then the 14-part *Logical Data
Modeling* series using **LogiQL**, *"a leading edge deductive database
language based on extended datalog"*, explicitly *"using a single
language to both create and query data models."* The irony is exact:
datalog supplies the recursion ConQuer–II was documented as lacking.

**A third strand at the same company: making ORM analysable.** McGill, Dillon & Stirewalt,
*Scalable analysis of conceptual data models* (ISSTA 2011, pp. 56–66) attacks consistency
checking and test-data generation from conceptual models, which the expressiveness of the
popular notations makes intractable. It builds on an empirical study of the models actually
built at **LogicBlox** — Smaragdakis, Csallner & Subramanian — which defined **ORM⁻**, a
restricted subset of ORM that *"includes the vast majority of constraints used in practice
and, moreover, allows scalable analysis"*.

That is the same move this project makes for a different reason: `model/model.md` §2.4 consumes
`uniqueness` and `mandatory` and carries the rest for round-tripping only. ORM⁻ is the
principled version of that decision, with a corpus behind it rather than a compiler's
convenience.

**And the personnel line reaches a company that exists today.** Matthew
Curland wrote NORMA; Kurt Stirewalt was VP and software architect at
**LogicBlox** from 2009 to 2016, and has been VP of Application Development
at **RelationalAI** since 2019. The three 2009–2010 ORM papers are not an
academic postscript — they are the bridge from NORMA's role paths into the
commercial datalog line, carried by the same people. Stirewalt is also
first author of the design method for what that company sells: *The RAI Way:
A Technical Analysis and Design Method for Building Enterprise Semantic
Layers* (Stirewalt & Búr, LNBIP, 2023, pp. 74–79).

**The line's living end is a shipping language, and it says so in print.**
RelationalAI's **Rel** — *Rel: A Programming Language for Relational Data*,
Aref et al., [arXiv:2504.10323](https://arxiv.org/abs/2504.10323), April
2025 — is built on ORM, explicitly:

> "Rel is also heavily influenced by the fact-based modeling paradigm,
> particularly by Object-Role Modeling (ORM) (Halpin and Morgan, 2008).
> Unlike traditional relational query languages, Rel is geared towards
> working with facts about abstract ORM-style attribute-free entities rather
> than records representing ER-style entities with attributes. Unnamed
> columns, partial application, last-column aggregation, and the null-free
> set semantics are largely consequences of this. Also the rich language of
> integrity constraints—in place of a more classical database schema—reflects
> the ORM philosophy."

Its *"indivisibility of facts"* is ORM's elementary fact, formalised as
**6NF** and named Graph Normal Form; its documentation draws relational
knowledge graphs as ORM diagrams; and it answers head-on the objection this
project's emitter runs straight into — *"The ORM-inspired approach to data
modeling entails splitting data into many relations and performing many
joins. This can be done without sacrificing performance by embracing
factorized representations and worst-case optimal joins."*

**What died, then, is narrower than "ORM querying".** RIDL, ConQuer,
ActiveQuery and Heath's CQL are all *controlled natural languages*: a surface
syntax meant to be readable by a business user. Every one of them is dead or
dormant. Rel is a programming language, and nobody would mistake it for
English — and it is the one that shipped. Four data points in one direction
is not a proof, but it is the same answer this project's own measurement
gives from the other end: the fact-based *model* keeps paying, and the
business-readable *language* over it keeps not surviving contact with a
product (`bench/README.md`, `docs/07-what-we-measured.md`).

Third-party successors: Clifford Heath's **Constellation Query Language**
(OTM 2009) and *A Simple Metamodel for Fact-Based Queries* (OTM 2013).

⚠️ Unverified: an "Anthony Bloesch" appears on WIPO **WO2016176160**,
*"Aggregation and federation of distributed service entities and
associations"*, with known Microsoft engineers — consistent with a move
to Microsoft via Visio, but the patent databases blocked verification.

## 3. Expressive power, measured against our benchmarks

Corrected capability set from all three papers. ConQuer–II **has**:
aggregation (count/sum/avg/max/min), grouping via for-clauses, HAVING,
correlated subqueries of arbitrary complexity, named subqueries (= CTEs),
negation, `maybe` (left outer join), subtyping, arbitrary arithmetic
expressions, quantifiers, and query reuse as derived predicates.

It **lacks**, per the papers themselves: **ORDER BY and top-k** (never
mentioned in any of the three), user-level **set operations** (and/or give
*internal* union/intersection only), **recursion**, and **collection
types**.

| query model | BIRD dev | BIRD train | Spider |
|---|---|---|---|
| ~~conjunctive SPJ (my first, wrong reading)~~ | ~~19.0%~~ | ~~23.2%~~ | ~~23.6%~~ |
| **ConQuer–II as published** | **57.1%** | **64.8%** | **69.3%** |
| + ORDER BY / LIMIT | 74.0% | 82.6% | 92.5% |
| + CAST / CASE / string functions | 95.3% | 99.6% | 92.5% |

**ConQuer–II expresses roughly two-thirds of these benchmarks as
published**, and 74–93% with ordering and top-k — which it omitted as
presentation concerns, not expressiveness limits.

Its own stated ceiling, ER'97: *"The main extension planned … is
recursive completeness. First-order languages like ConQuer–II lack the
expressive power of recursive languages."* Never delivered. And the 1998
article is blunt about the practical bound: *"ActiveQuery was designed to
translate ConQuer queries into a sequence of SQL statements on the back
end DBMS, and hence is limited in practice by the power of the chosen SQL
back end."*

## 4. Federation — the gap this thesis actually filled

Grepping all three ConQuer papers for `federat`, `heterogen`, `multiple
database`, `multi-database`, `distributed`, `integration`: **zero hits in
all three.** ConQuer is single-model, single-backend by design — the
engine targets one of eleven SQL dialects at a time (Informix, Oracle,
DB2, SQL Server, Sybase, Access, FoxPro, Paradox, dBase, SQL Anywhere,
ODBC) via an abstract SQL intermediate representation.

Halpin did later work on **"Modeling Data Federations in ORM"** (Balsters
& Halpin, OTM 2007) — a global schema over heterogeneous component
schemas via exact views — but it contains **no mention of ConQuer**. He
never connected his federation work back to his query language.

**So the multi-database extension of ConQuer exists only in this thesis.**
That is a genuine, verifiable gap in the Bloesch/Halpin line, and the
1998 thesis is on the correct side of it: it took ConQuer's query model
and asked which of many databases could answer it — a question ConQuer
itself never posed.

Worth being specific, because "exists only in this thesis" reads as
*unbuilt* and it is not (`../thesis-revisit/thesis-1998-reference.md`).
The user poses a query **in ConQuer notation** against an enterprise
model — a coarse global schema of 10 to 400 strategically important
concepts. Chapter 5 translates that ConQuer query into a conceptual
schema, then *approximates* it against each component database's
**resource model** using description-logic subsumption, disjointness and
type-relatedness, **ranks** the databases by a relevance function in
[0,1], and — where a mapping exists — translates the query down to the
chosen database. A ~500-line SICStus Prolog prototype implements the
catalogue and the search.

Two constructs answer exactly the questions a single-model compiler
cannot. A **bridging model** describes a *partial* integration across two
or more component databases and carries a **bridge quality** in [0,1] —
BM-1 in the thesis joins two databases on a customer number that matches
about 80% of the time, and says so as `0.8` rather than pretending the
join is clean. A **resource ranking model** is a query fragment plus a
weighted partial order over resources, which applies to any query it
subsumes: it encodes "when the question is about accounts, prefer RM-1
(1.0) over RM-4 (0.8)" for the case where several databases hold
overlapping information in different shapes.

So the design answer to "what if two databases overlap, and disagree
about how to represent it" already exists in this lineage, and it is
neither "integrate perfectly" nor "give up": it is *graded* coverage —
rank the sources, quantify how well the bridge holds, and tell the user.


## 5. How each generation handled a fact that might not be there

Asked, while deciding whether a projected role should keep rows that lack it: did Halpin or
the LISA-D team ever cover this? Both did, and neither did it by inference.

**Proper, ConQuer-92 (1994).** §3 declines to define NULL semantics — *"we do not explicitly
concern ourselves with a proper definition of the semantics of NULL values … In practice we
will stick as much as possible to the standards dictated by SQL-92."* But the algebra itself
draws the line, at the operator level. Concatenation (§6.1) is a natural join over fact
populations: an absent fact has no row, so a traversal *requires* the fact. And in exactly two
places the report uses a **left outer join** — the ⟕ glyph, confirmed at
400 DPI: the `Where` selection (§6.4) and **confluence** (§6.5), the operator for gathering
side information onto a base path:

> `LIST Budget VIA g, Firstname of, Surname given to EACH Person working for Group g part of Department: 'CS'`

The base path is required; the gathered values are shown if present. The distinction is
*syntactic* — `EACH` separates what the query is about from what it wants displayed — and it
is the report's own answer to the question.

**Halpin & Bloesch, ConQuer-II (1996–97).** An explicit `maybe` keyword for the left outer
join (§3 above). Per role, every time, by the author.

**Bird (1997).** §2.3.6, *Functional Dependencies over Partial Information*, citing Codd that
FD theory *"was developed without considering missing db-values"* and building on Maier's
permissible completions. Optional roles are first-class in her IDL (Table 3.1). Constraints
rather than queries, but the same recognition that partial information is the normal case.

**What this project did with it.** `model/binding-sql92.md` §6.1a renders traversal as the natural
join it is — `IS NOT NULL` on an absorbed fact — which is faithful. Confluence was refused
until September 2026; it is now built (`conquer/lower.py`, `lower_confluence`), with the
outer join the report specifies. A proposal to infer the reading from use — outer when only
projected, inner when tested — was considered and set aside: both predecessors chose explicit
over inferred, and that is a considered choice, not an oversight. `OPTIONALLY` remains as the
per-role escape hatch, which is `maybe` by another name.

One restriction, stated plainly: the report's dangling-verb element (`Firstname of`) reads a
fact type from the *value's* side and needs an inverse reading to exist. Reverse-engineered
models carry only the forward reading, so on those the element is written from the junction
(`has Firstname`). Adding inverse readings is among the refinements Halpin's chapter 8 lists.

## 6. ConQuer-3, thirty-two years late (September 2026)

The 1994 report's own words: ConQuer-92 is LISA-D "restricted in the sense that certain
restrictions had to be made to ensure that the language can be implemented on top of
SQL-92 … The resulting language can later be extended further when SQL-3 can be used as a
target platform, leading to ConQuer-3. Using SQL-3 as the target platform will in
particular allow us to define recursive queries." SQLite has had recursive common table
expressions since 2014. This project lifted the restrictions the report itself marked as
temporary, and built the two sections it had specified but nobody had implemented:

| | in the report | built |
|---|---|---|
| §6.2 `UNITED WITH`, `INTERSECTED WITH`, `MINUS` over whole paths | defined | as the CCM's `SetExpr`; a compound `SELECT` |
| §6.9 macros | defined, "basically an abbreviation", non-recursive | by substitution at parse time; `--normalise` shows the expansion |
| §6.11 derivation rules: derived fact types `f(p:a,…) ::= P` and subtypes `t ::= P` | defined, with the `IFF` verbalisation | as rules in the model, walked like readings, emitted as CTEs, verbalised by FORML as `… IFF …` |
| recursion in a rule | deferred to ConQuer-3 | `WITH RECURSIVE` over the rule's `UNITED WITH`; the least fixpoint |
| `LIST e1, e2` of whole-query scalars | absent | added, `conquer/conquer-2026.md` §10 |

What this amounts to is the semantic layer the metric-layer vendors sell, in ORM's own
terms: a metric is a derived fact type with a reading, a rule, and a sentence. ConQuer-II's
"derived predicates" and Halpin's later LogiQL work are the same construct with a Datalog
semantics; the 1994 report gives it a relational one and, now, a fixpoint. Nothing here was
invented. What is still not built from LISA-D proper: power types (a set as an object), the
update language, and schema-level queries.

## 7. Verbalising a query: the report's §8 and its relatives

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
*constraints and fact types*, not queries; `model/forml.py` does that for the reverse-engineering
report. Its hyphen binding and modal forms are about the schema, and a query verbaliser reads
the schema's readings the same way whichever of the four it is.

### §8: text is a view of the path expression

Figure 1 of the report has two arrows between ConQuer-92 and the path-expression level:
parsing down and verbalisation up. §8 defines the second as

    PVerb : PathExpr × ℘(TP) × ℘(Attr × TP) → Σ+

over a path expression already normalised by §7.12's rules, with an environment `L` (the types
to the left, so a verbalisation cannot be ambiguous) and `T` (the typing of variables). §10
names the consequence: two languages, *"a non-ambiguous subset of ConQuer-92 which is used to
verbalise path-expressions in a normalised form"* and *"a more liberal ConQuer-92 language from
a user's point of view"*. The liberal one is what people type; the normalised one is what the
system says back. Nothing the user typed is stored; the path expression is.

`normalise.py` is this arrow from the lowered block (`model/model.md`'s CCM, this project's
path-expression level). What "normalised" comes to in practice is listed in
`conquer/README.md` under `--normalise`; the rules themselves are the report's §8. Two departures from the report are worth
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

### CQL: the same idea, stopped at the same two places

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
§3 and §5 above). `normalise.py` covers both: `OPTIONALLY` for a step whose join is
outer, `THE COUNT OF x GROUPED BY … AS c` for a grouped aggregate and `THE AVERAGE v IN (…)`
for one over its own path.

What `normalise.py` does not attempt that CQL does: contraction into one running sentence,
and choosing among several readings of a fact type for the smoother join. A normal form wants
one step per fact type and the first reading, so neither applies to it; `--explain`'s English
would benefit from the first, and does not yet do it.

### GBV-SQL: the arrow without a model to read from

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

### `--explain` is not §8

`verbalise.py` walks the ConQuer AST, not the block, and writes English of its own wording
with findings attached (RISK / CAUTION / NOTE). It is the report's *idea* of reading the query
back, applied where it pays on a text-to-SQL workload: at the misreadings — a dropped optional
fact, a verb ambiguity resolved by taking the first reading, an aggregate over an entity type.
It now prints the §8 form too, under **Normalised**, so the two stand together: English for a
reader who does not know ConQuer, normalised ConQuer for one who wrote the query and wants to
see what the compiler made of it.
