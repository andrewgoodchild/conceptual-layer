# Defects the pilot exposed in the ConQuer toolchain

Recorded as the arms ran, fixed only after scoring so the run stays comparable.

1. **`--schema` prints the FORML binding hyphen.** The listing shows
   `Superhero has skin- Colour`, but the query form is `has skin Colour`; writing the hyphen
   is a parse error. Introduced by the rule-10 reading work earlier today. Affects every
   database with a ring or disambiguated reading (superhero, codebase_community,
   european_football_2, and any ring). Cost the ConQuer arm attempts.

2. **A denotation on an entity silently resolves against its reference scheme.**
   `Superpower: 'Death Touch'` compares against `SuperpowerId`, returns zero rows, and
   nothing warns. The author has to know to write
   `has Superpower has SuperpowerPowerName: 'Death Touch'`. Two arms hit this independently
   (superhero, student_club). This is a *quiet wrong answer* in a language whose selling
   point is that it does not produce them. `--explain` should flag a denotation whose
   reference scheme is a surrogate id.

3. **Compiler crash: `KeyError: 'calc13'`.** A `WHERE` sitting mid-path, before an
   `AND ALSO` carrying a grouped aggregate, raises a bare KeyError instead of a message.
   Reported on california_schools Q79. A crash is not a refusal; it needs a real error.

4. **A grouped aggregate that restates its path silently cross-joins.** Writing the
   aggregate branch as a fresh filtered path rather than reusing a bound variable produces
   two uncorrelated aliases, so every group gets the same total. It compiles, runs, and is
   wrong. Reported on student_club Q1404. The lowering has a `check_rooted` for the
   uncorrelated case; this shape slips past it.

5. **`THE AVERAGE x IN <path>` rejects an arithmetic expression as its target.** So
   "the average of (a - b)" cannot be written directly and has to be decomposed by
   linearity. Reported on california_schools Q28. `THE AVERAGE v IN (... AND ALSO (a - b)
   AS v)` is the form that works and the primer does not teach it.

6. **`THE COUNT OF <path> BUT NOT <path>` does not parse.** The Fr operators are available
   inside `LIST ... FROM` but not after an aggregate word, so "count the X that are not Y"
   has to be written as a difference of two counts. Reported on thrombosis_prediction Q1256.
   §6.2's Fr is an operator on paths and an aggregate takes a path, so this looks like a
   grammar oversight rather than a design decision.

7. **The `Examination` table is not in the model at all**, because it has no primary key and
   only one foreign key, so no derivation rule identifies it. It cost the ConQuer arm five of
   the ten thrombosis_prediction questions, recorded honestly as unanswerable. The modelled
   arm noticed the same hole from the other side: its FORML file verbalises Patient and
   Laboratory and says nothing about Examination. Population analysis can find the key
   `(ID, Examination Date)` from the data but by design only reports it.

8. **A table with no declared foreign keys loses its relationships entirely.**
   `debit_card_specializing.transactions_1k` declares none, so `Transactions1kCustomerID`
   became a plain value type rather than a role facing Customer, and three of that
   database's six questions could not be expressed at all. This is the prerequisite the
   reference note already names ("row 4 fails silently on databases without declared foreign
   keys"), now measured: it costs half the questions on an affected database. `--infer-fks`
   and the population analysis both exist and neither was used in the pilot, which used the
   default pipeline. Re-running that database with inference is the obvious next experiment.

9. **Independent scalar aggregates cannot be projected side by side.** "Give me A - B, B - C
   and C - A" needs three whole-query aggregates in one result row, and ConQuer has no
   multi-column projection without a shared FROM path. Reported on
   debit_card_specializing Q1481. Not on the conquer-2026 list; it should be.

10. **A foreign key that targets a unique column, not the primary key, is joined wrongly —
    silently.** `Player_Attributes.player_api_id REFERENCES Player(player_api_id)` compiles
    to `Player.id = Player_Attributes.player_api_id`. The catalogue records `ref_columns`
    correctly; the mapping ignores it and uses the target's identity instead. Rows come back,
    they are just the wrong rows: a player whose `id` happens to collide with somebody's
    `player_api_id` gets that stranger's attributes.

    **32 of the 105 declared foreign keys in the BIRD dev set do this** — every
    `Match`/`Player_Attributes`/`Team_Attributes` link in european_football_2, and the
    `uuid` links in card_games. It cost the ConQuer arm six of ten questions on
    european_football_2, where the agent diagnosed it correctly from `--sql-only` rather
    than trusting the rows.

    This is the worst defect the pilot found, because it is exactly the failure the project
    exists to prevent: a wrong join that nobody sees. It is a mapping bug, not a language
    one, and the direct-SQL arms were unaffected because they read the DDL themselves.

11. **Role names are not discoverable.** `--schema` lists types and readings, never role
    names, so Appendix B.2's `<role reference>` -- the only way to say which role of a ring
    fact type you mean -- cannot be found from the material a query author is given. The
    toxicology agent needed it to reach both atoms of a bond, tried about a dozen invented
    spellings, and gave up, recording the question as unanswerable. `ConnectedAtom` and
    `ConnectedAtomid2` would have worked and were never on screen. This is the cheapest fix
    on the list and it converts an "unanswerable" straight into an answer.

12. **`is of` cannot be disambiguated.** When two fact types connect the same pair of types
    (`PlayerAttribute` to `Player`, by api id and by fifa api id), the forward reading is now
    distinct after the rule-10 work, but the *inverse* is not: `is of` fails with "no fact
    type reads 'is of'" and there is no spelling that says which. Reported on the
    european_football_2 re-run. The inverse verb is synthesised in `Lexicon._inverse_of` and
    inherits nothing from the disambiguation; it should.

13. **`DISTINCT` plus an ordering on a value that is not projected gives wrong rows
    silently.** SQL's `SELECT DISTINCT` cannot order by a column outside the select list, and
    the emitter does not notice. Reported on the european_football_2 re-run.
