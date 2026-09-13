# ConQuer-92 path expressions vs. ORMCore role paths

Written 6 September 2026, to settle the question left open at the end of `orm-metamodel.md`:
*before committing to an internal query representation, compare ConQuer-92 path expressions
(Proper §6) directly against the role-path algebra in `ORM2Core.xsd`.*

Sources compared: `conquer-92-semantics-s6a-path-expressions.md` and
`-s6b-` (§6.1–§6.13, printed pages 18–39) against `orm-metamodel/ORM2Core.xsd`
lines 1367–2370 (`QueryType`, `FunctionType`, `RolePathType`, `PathedRoleType`,
`LeadRolePathType`, `ObjectUnifierType`, `CalculatedValueType`,
`FactTypeDerivationPathType`, `QueryDerivationPathType`, `SubtypeDerivationPathType`,
`ConstraintRoleSequenceJoinPathType`, and the projection types) plus the path error
types at lines 3846–4120.

**Verdict up front.** They are close enough to compile between, and they are close for a
reason: both are conjunctive queries over an ORM schema with explicit variable
correlation. But they are not the same *kind* of object.

- A ConQuer-92 path expression is a **term in a binary-relation algebra**. Every expression
  denotes a multiset with a distinguished `hd` and `tl` column, and the operators compose
  expressions into larger expressions.
- An ORMCore role path is a **rooted tree of path nodes plus a separate projection list**.
  Nothing composes two role paths into a role path; branching is the only combinator, and
  what comes *out* is decided outside the path by `DerivationProjection`.

The recommendation is therefore a split: keep ConQuer's algebra as the front-end AST,
because the report's typing rules 𝕋 and 𝕃 and its denotational semantics ℙ are stated over
exactly that tree; normalise it into an ORMCore-shaped role-path IR for the middle, because
that shape is already a SQL `SELECT` block in disguise. Details in §7.

---

## 1. The two shapes side by side

### ConQuer-92 (§6)

```
PathExpr ::= x                            type
           | p  |  P←                     role-entry, reversal (role-exit)
           | P ∘ Q                        head/tail concatenation
           | Fr P | Ds P                  front, distinct
           | P × Q | P ∪ Q | P ∩ Q | P − Q
           | P ⊆ Q | P ⊇ Q | P ≡ Q | P ⊗ Q    multiset comparators
           | P R Q                        R ∈ {<,≤,=,≠,≥,>}
           | Path(P, a₁,…,aₙ)             projection / shuffle
           | Where(P, C)                  selection
           | [a₁:Q₁:x₁,…,aₙ:Qₙ:xₙ; P]     confluence ("gathering")
           | [Q₁,…,Qₙ]                    sub-expression = Ds(Fr Q₁ ∩ … ∩ Fr Qₙ)
           | G{Count,DsCount,Sum,DsSum,Min,Max,Avg}(P, X [, a])
           | f(P₁,…,Pₙ)                   scalar expression
           | α(P₁,…,Pₙ)                   macro application
```

Semantics: ℙ⟦P⟧(T,B) → relational algebra, where `T ⊆ Attrs × 𝒯𝒫` is the typing relation and
`B ⊆ Attrs` the already-bound attributes. Result always has `hd` and `tl`; named attributes
add columns.

### ORMCore (`ORM2Core.xsd`)

```
LeadRolePath
├── RootObjectType   → ObjectType  [+ ValueRestriction, IsNegated]
├── PathedRoles      → PathedRole* → Role
│                       @Purpose ∈ {StartRole†, SameFactType, PostInnerJoin, PostOuterJoin}
│                       @IsNegated, ValueRestriction
├── SubPaths         → RoleSubPath*  (each is itself a RolePath)
│                       parent @SplitCombinationOperator ∈ {And, Or, Xor}, @SplitIsNegated
├── ObjectUnifiers   → ObjectUnifier*  (≥2 of PathRoot | PathedRole = same instance)
├── CalculatedValues → CalculatedValue*  (Function, AggregationContext | Universal…, Inputs)
├── Conditions       → CalculatedCondition* (refs a boolean CalculatedValue)
└── SubqueryParameterInputs → binds this path's nodes to a stepped-into Subquery's parameters

RolePathOwner                       (FactTypeDerivationPath | QueryDerivationPath
├── PathComponents → RolePath*       | SubtypeDerivationPath | ConstraintRoleSequenceJoinPath)
├── Subqueries    → Query*
└── DerivationProjections → DerivationProjection(ref = one RolePath)
                              → RoleProjection(ref = a role of the derived fact type)
                                   → DerivationSource ∈ {PathRoot | PathedRole
                                                        | CalculatedValue | Constant}
```

† `StartRole` is marked deprecated in the error documentation
(`PathStartRoleFollowsRootObjectTypeErrorType`: *"StartRole is no longer used"*).

The asymmetry is immediate. ConQuer's output is intrinsic (`hd`, `tl`); ORMCore's is
extrinsic (`DerivationProjection`). ConQuer's variables are names; ORMCore's are
`ObjectUnifier` sets. ConQuer composes expressions; ORMCore grows one tree.

---

## 2. Step-for-step: navigation

ConQuer has exactly two primitives and one reversal. A role `p` used as a path expression is
a **role-entry**, running `Player(p) → Rel(p)`; its reversal `p←` is a **role-exit**, running
`Rel(p) → Player(p)`. Traversing a fact type `f` from role `p` to role `q` is `p ∘ q←`.

ORMCore's `PathedRolePurposeType` is the same alternation, with the intermediate fact
instance elided:

| ConQuer-92 | ORMCore | Note |
|---|---|---|
| `x` at the start of a path | `RootObjectType ref=x` | `PathRequiresRootObjectTypeError` if absent |
| role-entry `p`, first step | `PathedRole(p) @Purpose=PostInnerJoin` (formerly `StartRole`) | |
| role-entry `r`, later step | `PathedRole(r) @Purpose=PostInnerJoin` | player of `r` must be compatible with the previous node |
| role-exit `q←` | `PathedRole(q) @Purpose=SameFactType` | must follow an entry — `PathSameFactTypeRoleFollowsJoinError` |
| `p ∘ q←` (traverse `f`) | `PostInnerJoin(p)` then `SameFactType(q)` | the canonical two-node step |
| left outer join `⟕` | `PathedRole @Purpose=PostOuterJoin` | ORM makes it a first-class step kind |
| subtype step | `PathedRole` over a `SubtypeFact` meta-role | ConQuer handles subtyping through `~` and `RootsOf` |

Two restrictions ORM imposes that ConQuer does not:

- **`PathSameFactTypeRoleFollowsJoinError`** — *"A role within a single fact type cannot be
  reused in a path without first joining to another instance of the same fact type."*
  ConQuer freely writes `p ∘ p←` (identity on the players of `p`).
- **`PathOuterJoinRequiresOptionalRoleError`** — an outer join onto a mandatory role is an
  error. ConQuer's `⟕` appears only inside the definitions of `∪`, `Where` and confluence
  and is never checked.

Both are static checks worth adopting; neither costs expressiveness.

---

## 3. Step-for-step: everything else

| ConQuer-92 (§) | ORMCore | Fit |
|---|---|---|
| attribute name shared across occurrences (§6.10 typing patterns) | `ObjectUnifier` listing ≥2 `PathRoot`/`PathedRole` | **exact** — a variable is an equivalence class of occurrences; ORM names the class by id instead of by name |
| `Fr P` (§6.2) | a `SubPath` branching off a node | **exact** — a branch constrains its attachment node without contributing output |
| `[Q₁,…,Qₙ]` sub-expression (§6.7) | `SubPaths` with `@SplitCombinationOperator="And"` | **exact** — and `∪ᶠ`, `∩ᶠ`, `−ᶠ` (§6.2) are literally `Or` / `And` / `Xor` |
| `Path(P, a₁,…,aₙ)` (§6.2) | `DerivationProjection` → `RoleProjection` per output | **exact**, and ORM is more uniform: every output column is a projection, whereas ConQuer privileges `hd`/`tl` |
| `[a₁:Q₁:x₁,…; P]` confluence (§6.5) | `SubPath` unified at `xᵢ`, leaf projected, `PostOuterJoin` for the left join | **exact**, and more general — ORM can project any node, ConQuer's `Qᵢ` contribute one column each |
| `Where(P, C)` (§6.4) | `LeadRolePath/Conditions` → boolean `CalculatedValue`s (conjunctive) | **good** — see §4 for the boolean-structure mismatch |
| `G{Sum,Min,Max,Avg,Count}(P, X, a)` (§6.6) | `CalculatedValue` with a `BagInput` parameter + `AggregationContext` = X | **exact** — ConQuer names the grouping set, ORM names the context held fixed; same set |
| `GDsCount`, `GDsSum` | the same, with `Input/@DistinctValues="true"` | **exact** |
| grand total (X = ∅) | `@UniversalAggregationContext="true"` | **exact** |
| `f(P₁,…,Pₙ)` scalar expressions (§6.3) | `Function` (`@Name`, `@OperatorSymbol`, `@IsBoolean`) + nested `CalculatedValue` inputs | **exact**, ORM more general: the function table is open, declared in `ORMModel/Functions`; ConQuer's is fixed by the grammar |
| macros `α(a₁,…,aₙ) ::= E` (§6.9) | `Query` + `QueryParameter` + `SubqueryParameterInputsFor` | **ORM better founded** — a named relation with a `_Signature` stepped into like a fact type, not textual substitution. ConQuer's fresh-attribute trick (rule 3) exists only because it *is* substitution; ORM's parameter binding makes it unnecessary. Neither supports recursion |
| denotation `x:(d₁,…,dₗ)` (§6.8) | `PathConstant` on a node, or `ValueRestriction` | **abbreviation only** — ConQuer's composite denotation expands via `Idf(x)` into exactly the steps ORM would spell out |
| `x:!a` (abstract instance) (§6.8) | the default — every ORM path node *is* the abstract instance | **inverted default**, see §5 |
| `HdCoerce` / `TlCoerce` (§6.2) | no equivalent; must be expanded into real `PathedRole`s | **lowering pass**, see §5 |
| derivation rule `f(p₁:a₁,…) ::= P` (§6.11) | `FactTypeDerivationPath` with one `RoleProjection` per role of `f` | **exact** |
| derivation rule `t ::= P` for a type (§6.11) | `SubtypeDerivationPath` | **exact** for subtypes; ORM has no derived *value* type |
| constraint `Val⟦ℙ⟦P⟧⟧ ≠ ∅` (§6.12) | `ConstraintRoleSequenceJoinPath` + `JoinPathProjection` | ORM's is narrower — join paths for set-comparison constraints, not free textual constraints |
| ordering `Ω(P, a:o;…)` (§6.13) | **nothing** | ConQuer itself puts ordering outside the path language, so this is a presentation concern either way |

---

## 4. The five real gaps

Everything above either matches or is an abbreviation. Five things do not.

**G1. Fact-instance path nodes.** ConQuer's `𝕃⟦p⟧ = {⟨u,v⟩ | u ∼ Player(p) ∧ v ∼ Rel(p)}` —
a role-entry legitimately *ends at a fact instance*, and §6.10's typing pattern
`p ∘ a ⟹ ⟨a, Rel(p)⟩` types an attribute by a fact type. An ORMCore path node is always an
object-type instance; there is no node whose value is an un-objectified fact. Round-tripping
such a path through `.orm` requires the fact type to be objectified.

**G2. No composition of two paths.** There is no ORMCore operator taking two role paths to a
role path. `P ∘ Q`, `P × Q` and `P R Q` all have to be flattened at lowering time into a
single tree with the join expressed as an `ObjectUnifier`. This is always possible for
conjunctive fragments and is the normalisation described in §7; it is not a *representational*
gap so much as a statement that ORMCore is already normalised.

**G3. Set operations between independent paths.** `P ∪ Q`, `P ∩ Q`, `P − Q` (§6.2, with
`DefMap` schema coercion) have no mid-path ORM form. Two partial substitutes:
- `SplitCombinationOperator` ∈ {And, Or, Xor} combines *branches of one rooted path* — enough
  for `∩ᶠ`, `∪ᶠ`, `−ᶠ`, i.e. the `Fr`-ed forms, which are the ones ConQuer says will be used
  "much" in practice;
- `PathComponents` holds several `RolePath` elements, each with its own
  `DerivationProjection` (`RoleBasedDerivationProjectionType` carries a `ref` to its path).
  That is a union of alternatives, but only at the top of a derivation.

Full mid-path `∪`/`−` between differently-rooted paths does not survive export to `.orm`.

**G4. Multiset comparators `⊆ ⊇ ≡ ⊗` are not primitive.** ORMCore has no relational-division
or universal-quantification construct. `P ⊆ Q` — *"a president who has a hobby WHICH ARE ALL
IN hobby of president: 'Clinton'"* — is encodable as ¬∃¬ using `@IsNegated` on a subpath
(negation-as-failure over a branch), but the encoding loses the surface reading, which matters
because §8's verbalisation rules are supposed to run over the same structure. Keep the
comparator in the AST; lower it, don't erase it. *This encoding should be checked against
NORMA's verbalizer before being relied on.*

**G5. No mid-path `Ds`.** ORMCore has `@SetProjection` on `FactTypeDerivationPathType` (the
whole derivation yields a set, not a bag) and `@DistinctValues` on an aggregate input. ConQuer's
`Ds` can appear anywhere. Inspection of where `Ds` actually occurs in §6 — inside the
definitions of `∩`, `∪`, `−` and of the sub-expression `[Q₁,…,Qₙ]` — shows these are artefacts
of the multiset relational-algebra translation, not constructs the query author writes. The two
ORM flags cover the surface uses.

### What ORM has that ConQuer lacks

Worth listing, because it argues for the ORM shape:

- **`PostOuterJoin` as an explicit step kind.** ConQuer only gets `⟕` implicitly, buried in the
  definitions of `∪`, `Where` and confluence.
- **`ValueRestriction` on a path node.** ConQuer needs a `Where` plus a comparison.
- **`DerivationCompleteness`** (FullyDerived / PartiallyDerived) and **`DerivationStorage`**
  (Stored / NotStored) — a materialisation policy ConQuer has no notion of, and one a SQL
  back end wants (view vs. materialised view vs. computed on demand).
- **Dynamic rules** — `DynamicRuleNodeState` ∈ {Current, Initial, Added, Deleted, Add, Delete}
  annotating path nodes. An entire extra dimension (state-change rules) outside ConQuer's scope.
  A ConQuer compiler should reject any path carrying a non-`Current` state rather than ignore it.
- **The error taxonomy.** ConQuer states its static requirement once
  (`⟨a,x⟩,⟨a,y⟩ ∈ T ⇒ x ∼ y`, §6 and §6.11) and leaves it there. ORMCore names each failure:

  | ORMCore error type | The check it names |
  |---|---|
  | `PathRequiresRootObjectTypeError` | every path is rooted |
  | `JoinedPathRoleRequiresCompatibleRolePlayerError` | **this is ConQuer's `x ∼ y` type-relatedness requirement, per join** |
  | `ObjectUnifierRequiresCompatibleObjectTypesError` | the same requirement, per variable |
  | `PathSameFactTypeRoleFollowsJoinError` | exit must follow an entry; no role reuse without a rejoin |
  | `PathOuterJoinRequiresOptionalRoleError` | outer join onto a mandatory role is pointless |
  | `CalculatedPathValueRequiresFunctionError` | every calculation has a function |
  | `CalculatedPathValueRequiresAggregationContextError` | every aggregate has a context or is universal |
  | `CalculatedPathValueMustBeConsumedError` | no dead calculations |
  | `CalculatedPathValueParameterBindingError` | arity/binding check on function inputs |
  | `JoinPathRequiredError`, `JoinPathRequiresProjectionError`, `PartialJoinPathProjectionError` | projections total over the target role sequence |
  | `FactTypeDerivationRequiresProjectionError`, `PartialFactTypeDerivationProjectionError`, `QueryDerivationRequiresProjectionError`, `PartialQueryDerivationProjectionError` | every role of a derived fact type / query is projected |
  | `DerivedFactTypeRoleProjectionCompatibilityError`, `QueryRoleProjectionCompatibilityError`, `JoinedConstraintRoleProjectionCompatibilityError` | projected node's type is compatible with the target role player |
  | `QueryParameterBindingError` (`ParameterRequiresInput`) | stepping into a subquery binds all its parameters |

  Adopt this list verbatim as the compiler's semantic-analysis checklist.

---

## 5. Two design consequences that fall straight out

**Reference-scheme expansion happens at lowering, not at SQL emission.**
ConQuer's `HdCoerce`/`TlCoerce` (§6.2) let you write `Salary > 1000` instead of
`Salary of Amount > 1000` by repeatedly splicing in `s ∘ r←` where `Idf(X) = [⟨r,s⟩]`. In
ORMCore there is no coercion: a path node is the abstract instance, and reaching its
identifying value means walking the reference-scheme fact type as real `PathedRole`s. Same for
the composite denotation `x:(d₁,…,dₗ) ≜ x ∘ [p₁ ∘ q₁← ∘ Player(q₁):d₁, …]` (§6.8) — that
right-hand side *is* the ORM form.

So the compiler expands `HdCoerce`, `TlCoerce`, `x:d` and `x:!a` while lowering the ConQuer AST
to the role-path IR, and the IR is always fully explicit. This is the same expansion §5.9 and
§7.13's `Denote` describe. Note the interaction with
`relational-to-orm-reverse-engineering.md` §6: when the schema came from rules 1–2, those
expanded steps land on the same column, so the extra path nodes cost nothing in the emitted SQL
— but they must exist in the IR, because that is what makes the IR exportable.

Note also that ORM's default is ConQuer's `!a`. In `Person:!x` the variable ranges over
`Person` instances; in `Person:x` over `PersonName`. Every ORM node behaves like `!x`. The
plain form is the one needing extra steps, not the other way round.

**`Rel(p)` needs an IR node kind that `.orm` cannot hold.**
Per G1. Give the IR a fact-instance node, and have the `.orm` exporter either require the fact
type to be objectified or refuse the export with a specific diagnostic. Do not try to avoid the
node kind: §6.10's typing patterns require attributes to be typable by a fact type, so the
front end will produce them.

---

## 6. Provenance note

Neither vendored `.orm` file exercises any of this. `ORMCoreMetaModel.orm` and
`OrmMetaModel.orm` contain **zero** occurrences of `LeadRolePath`, `PathedRole` or
`CalculatedValue`; their three `DerivationRule` elements are informal
`DerivationExpression` bodies reading *"See Subtype Textual Constraints"*. That is consistent
with `conquer-history.md`: NORMA carries the role-path algebra to serve derivation rules, with
no editor, no execution engine, and 0 of 114 sample files using it.

**There is, however, a published calculus behind the schema.** Curland, Halpin & Stirewalt,
*A Role Calculus for ORM* (OTM 2009 Workshops, LNCS 5872, pp. 692–701) sets out a role calculus
meant to underpin textual languages for ORM — business rules and queries written so a business
reader can check them — and argues that being role-based rather than attribute-based buys
*semantic stability*: a rule survives the renaming that an attribute-based reference would not.
That is the same argument this note reaches in §7 from a different direction, and it is prior
art for the two-level representation recommended below, by NORMA's own author. Springer
paywalls the paper; this is from the indexed abstract, so the comparison in §4 is against the
XSD, not against their formalisation.

Practical consequence: **`ORM2Core.xsd` is the specification, and there is no corpus.** Any
role-path XML this project emits will be the first real instance data of its kind, so it must
be validated against the schema mechanically, and — before the format is trusted — round-tripped
through NORMA to confirm the tool actually accepts it. Treat the schema as normative and the
absence of examples as a risk, not as licence.

---

## 7. Recommendation: a two-level representation

Do not pick one. The two languages are good at different jobs.

```
ConQuer-92 text
    │  schema-driven ambiguous parse (§7, still an open design point)
    ▼
Path-expression AST                    ← ConQuer's algebra, faithful to §6
    │  · the operator set of §1 above, unreduced
    │  · 𝕋⟦P⟧ typing (§6.10) and 𝕃⟦P⟧ head/tail type combinations run here
    │  · §8 verbalisation rules run here, over the surface operators
    │
    │  LOWERING: flatten ∘/×/R into unifiers (G2); expand HdCoerce/TlCoerce,
    │  denotations and reference schemes (§5); lower ⊆/⊇/≡/⊗ to negated
    │  subpaths (G4); hoist Ds to @SetProjection / @DistinctValues (G5)
    ▼
Role-path IR                           ← ORMCore's shape, plus the G1/G3 extensions
    │  · root + node list + ObjectUnifiers + Conditions + CalculatedValues
    │    + SubPaths(And/Or/Xor) + Projections
    │  · the §4 error taxonomy is the validation pass over this
    │
    ├──────────────► .orm export / import  (round-trips with NORMA; the
    │                                       extensions are what may not survive)
    ▼
SQL-92
```

Three reasons for the split.

**The report's semantics are stated over the AST, not the IR.** ℙ⟦·⟧, 𝕋⟦·⟧ and 𝕃⟦·⟧ are all
defined by structural recursion on the ConQuer operator tree. Discarding that tree means
re-deriving the typing rules and the verbalisation rules against a different structure, for no
gain. §8's verbalisation in particular needs the surface operator (`WHICH ARE ALL IN`,
`INCLUDING ALL`, `EXCLUDING`), which G4's lowering destroys.

**The IR is already a SQL `SELECT` block.** The mapping is close to mechanical, which is the
whole point of not compiling the algebra directly:

| Role-path IR | SQL-92 |
|---|---|
| `RootObjectType` + each `PathedRole` | a `FROM` entry |
| `@Purpose=PostInnerJoin` / `PostOuterJoin` | `JOIN` / `LEFT JOIN` |
| `ObjectUnifier` | an equijoin predicate (or a shared alias) |
| `ValueRestriction`, `Conditions` | `WHERE` |
| `SubPath` (`And`) | correlated `EXISTS` |
| `SubPath` (`@IsNegated`) | `NOT EXISTS` |
| `SubPath` (`Or` / `Xor`) | disjunction / exclusive-or over `EXISTS` |
| `CalculatedValue` + `AggregationContext` | aggregate + `GROUP BY` over the context nodes |
| `@UniversalAggregationContext` | aggregate with no `GROUP BY` |
| `Input/@DistinctValues` | `COUNT(DISTINCT …)`, `SUM(DISTINCT …)` |
| `DerivationProjection` / `RoleProjection` | `SELECT` list |
| `@SetProjection` | `SELECT DISTINCT` |
| `Subquery` + parameter inputs | correlated subquery / CTE |
| multiple `RolePath` under one owner | `UNION` of alternatives |
| `@DerivationStorage` | view vs. materialised view |

Compiling the ConQuer algebra directly would instead mean implementing the report's multiset
relational algebra faithfully — including `DefMap` schema coercion on every `∪`/`∩`/`−` and a
rename on every operator, because of the privileged `hd`/`tl` — and then optimising the result
back into something a database will execute. The normalisation to the IR *is* that
optimisation, done once, structurally.

**It buys the second consumer for free.** With the IR in ORMCore's shape, NORMA's own
derivation rules compile through the same back end, which is what §6.11 anticipates and what
NORMA has never had. That doubles the value of the back end at close to zero extra cost, and
it gives the project a way to test the compiler on input that did not come from its own front
end — which matters given §6's finding that no corpus of role-path instance data exists.

### Where to be careful

- Keep the IR a **documented superset** of `ORM2Core.xsd`, with the extension points named:
  fact-instance nodes (G1) and mid-path set operations between independent roots (G3).
  Everything else should be plain ORMCore, so that "does this export cleanly to `.orm`?" is a
  meaningful and usually-affirmative question.
- Validate every emitted `.orm` against the XSD **and** open it in NORMA before trusting the
  format (§6).
- Reject, don't ignore, `DynamicState` annotations other than `Current` on any imported path.
- Re-check G4's negated-subpath encoding of `⊆`/`⊇`/`≡`/`⊗` against NORMA's verbalizer before
  relying on it; it is the one correspondence here inferred rather than read off the schema.

---

## Open questions this did not settle

1. **The ambiguous surface parser** (§7 of the report) is untouched by any of this. It remains
   the largest open design point, as recorded in the project memory.
2. **`𝕃⟦P⟧` at the IR level.** The report uses `𝕃` to prune impossible paths
   (`𝕃⟦P⟧(T) = ∅` ⇒ empty result in any population) and to disambiguate verbalisations. Nothing
   in ORMCore computes it; the compatibility errors in §4 are a per-edge approximation. Decide
   whether `𝕃` runs only on the AST, or whether the IR carries enough type information to
   recompute it.
3. **Recursion.** ConQuer defers it (§6.9) because SQL-92 has none; ORMCore neither forbids nor
   marks it. SQL:1999 `WITH RECURSIVE` is universally available now, so this is a deliberate
   choice to make rather than a constraint to inherit.
4. **Derived value types.** ConQuer's `t ::= P` (§6.11) covers any `t ∈ 𝒯𝒫 − ℛℒ`; ORMCore only
   has `SubtypeDerivationPath`. Check whether a derived value type is needed, and if so where
   it goes in the `.orm`.
