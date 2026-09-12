# A trial of the ConQuer toolchain on Spider 2.0's local slice

Spider 2.0-Lite has 135 tasks over 30 SQLite databases that run with no cloud account. This
is not a benchmark run -- there is no blind arm and no agent writing answers -- it is a
**trial**: reverse engineer the databases, point the property suite at the result, and write
a handful of the visible-gold tasks by hand to see what the language can and cannot say.

The point is that the schemas are unseen. Everything the compiler had been tested against was
either the eleven-table company fixture or BIRD's eleven databases, and both had been used to
find the bugs that shaped the compiler. A new corpus is the only way to find out what the old
one was hiding.

## Getting the data

The Spider 2.0 clone (`bench/spider2/`, gitignored) carries DDL and sample JSON but **not the
databases**: those are a separate 435 MB download named in `spider2-lite/README.md`, unzipped
into `spider2-lite/resource/databases/spider2-localdb/`. Then:

    python3 reverse/reverse.py <db>.sqlite -o bench/spider2-models -n <name> \
            --infer-fks --infer-domains
    python3 conquer/tests/test_metamorphic.py --model bench/spider2-models/<name>.ccm.json \
            --db <db>.sqlite
    python3 bench/spider2-trial/try.py local039 --query "LIST ..."

`try.py` compiles one ConQuer query, runs it, and scores it against **every** result set the
task accepts -- 91 of the 135 local tasks accept more than one, which is a better design than
BIRD's single gold and is why the harness reports which one matched.

## What the property suite found on unseen schemas

Five models (BowlingLeague, EntertainmentAgency, IPL, Pagila, f1), about 2,300 generated
assertions. Four defects, every one of them a *silent wrong answer* rather than a crash, and
none of them reachable from the fixture or from BIRD:

| | what happened | why the old corpus hid it |
|---|---|---|
| a schema shadowing a keyword | reverse engineering reads an n-ary table as `{0} has {1} and {2}`, contributing **`and`** as a verb part, so `... has RaceName v AND ALSO ...` consumed the `AND` as a step and refused at `ALSO` -- on every f1 query | neither the fixture nor any BIRD database has an n-ary fact type |
| an undeclared column type | SQLite lets a column be created with no type; `conceptual_type` fell back to text, so `--schema` printed the domain as `'1'` and `Drive has DriveId: '1'` compared a string with an integer in a column with no affinity to convert either. Zero rows, no error | every BIRD column declares a type |
| a bracket leaking its disjunction | `Employee [has Department: 'ENG'] [has Gender: 'M' OR OTHERWISE has Gender: 'F']` returned every employee, because `binds_nothing` did not know about `Binary`, so the alternatives were lowered into the *enclosing* block and the OR bound across the earlier bracket | finding 41 fixed this shape at the head of a chain; nobody had written two brackets in a row, one of them disjunctive |
| a calculation out of scope | a grouped aggregate whose argument is a value bound with `AS` outside, reached from inside a condition block, raised `KeyError` out of the emitter | the shape needs a `WHERE` with a disjunction between the `AS` and the aggregate |

The first three are fixed; the fourth is now a refusal that names the problem. The suite also
had one oracle bug of its own: a column *declared* `NUMERIC` may hold dates (SQLite gives
DATE numeric affinity), and the law that compares `THE SUM OF` against adding the listed
values was comparing SQL's coercion with Python's. It asks the data now.

## The tasks

Four of the 24 visible-gold local tasks, written by hand against the reverse-engineered
models. Three match a gold result set exactly.

| task | db | needs | result |
|---|---|---|---|
| local038 | Pagila | five filters over four joins, top 1 by count | **match** |
| local039 | Pagila | a computed measure summed per group, top 1 | **match** |
| local131 | EntertainmentAgency | three conditional counts pivoted per row, zeros kept | **match** |
| local210 | delivery_center | two grouped counts compared: a CTE joined to a CTE | **match** |
| local309 | f1 | top 1 *per year*, for a driver **and** a constructor, in one row | partial |

The first pass through these four settled what the gap actually is. It is **not**
expressibility -- three went in on the first or second attempt, one of them a five-predicate
filter across four joins -- it is **composition**. `local210` and `local309` both want two
whole grouped results side by side, and `THE FIRST n PER x` gives you either one while
`THE LIST OF` gives you both as nested bags.

§6.11 already names an intermediate and the emitter already renders one as a common table
expression, so the fix was to let a query declare a rule without editing the model:
**`DEFINE <Name> ::= <query>`**, `conquer-2026.md` §11. `local210` now matches gold exactly --
two monthly counts per hub, joined, compared:

```
DEFINE FebFinished ::= LIST h, orders FROM Order [has OrderStatus: 'FINISHED']
         [has OrderCreatedMonth: 2] has Store has Hub h
         AND ALSO THE COUNT OF Order GROUPED BY h AS orders
DEFINE MarFinished ::= … the same for month 3 …

LIST i, n, f, m, p FROM Hub has HubId i AND ALSO Hub has HubName n
     AND ALSO has FebFinished FebFinishedOrders f
     AND ALSO has MarFinished MarFinishedOrders m
     AND ALSO round((m - f) * 100 / f, 2) AS p
     WHERE p > 20 ORDERED WITH p DESCENDING
```

`local309` is still partial, and for a different reason than it looked. The per-year top 1 is
exactly what `THE FIRST 1 PER y` is for and it agrees with gold on **73 of 75 years** (1964 and
1988 are years where the championship and the raw points total disagree, and gold is not
computing a raw sum either). Composing the two halves needs them joined on Season -- and in
this model **`Race has Season` is ambiguous**, because `races` and the denormalised
`races_ext` both connect Race to Season and both carry the generic reading. Rule 10
disambiguates two binary fact types between the same pair by reading an adjective off the
foreign key column; `races_ext` is ternary, so it is outside that rule. The compiler refuses
loudly and says which two fact types it cannot tell apart, which is the right behaviour, but
it means the question cannot be asked of this model. That is a reverse-engineering gap, not a
language one, and it is the honest residue of the trial.
