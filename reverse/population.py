#!/usr/bin/env python3
"""Bird's Step 9: mine the data for constraints the catalogue does not declare.

§3.3.9 of *Data Reverse Engineering: from a Relational Database System to a 3-Dimensional
Conceptual Schema* (L. J. Bird, UQ, 1997). Her extraction methodology reads seven sources --
catalogue, check clauses, assertions, table triggers, user-interface code, program code, and
the data itself. `derive.py` reads the first two. This module adds the seventh, which is the
only one of the remaining five that a database connection can supply on its own.

Three of her algorithms are implemented, chosen because each answers a question the catalogue
left open in a measured way:

    3.9-a  nullable roles          a column declared nullable that is never null
    3.9-b  uniqueness constraints  a column combination with no duplicates
    3.9-g  subset constraints      one column's values contained in another's -- which, when
                                   the target is a key, is a candidate foreign key

A fourth is ours rather than Bird's, and is the same kind of claim: a column holding a handful
of distinct values over a large population is a candidate *value constraint* -- ORM's fourth
constraint kind, and the one a query author needs most, since a model that does not say a
status is one of 'A', 'B', 'C' or 'D' leaves them guessing at the spelling. It obeys the same
rule as the rest: proposed with its population attached, never sound.

The third is the one that matters. Bird's own case study declares no foreign keys at all
(Appendix G.3), and `derive.py` reading only the catalogue turns its 16 tables into 16
unrelated entity types. An inclusion dependency is the evidence that recovers them.

**Nothing here is ever sound.** Bird is explicit, and the sentence is worth keeping next to
the code:

    "if the population is not significant, trends or constraints may be detected which hold by
    coincidence rather than by necessity. The decision as to which of the constraints
    identified in this step necessarily hold in the information system is ultimately the job
    of a domain expert."

So every finding carries the population it was drawn from, and findings below `MIN_ROWS` are
reported as weak rather than suppressed -- suppressing them would hide the evidence along with
the doubt. Data can refute a constraint outright; it can only ever make one plausible.
"""

from __future__ import annotations

import bisect
import sqlite3
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

# Below this, Bird's "coincidence rather than necessity". Her Table 3.1 says *significant*
# populations throughout, and never fixes a number -- this one is ours, and arbitrary. It is
# here so the threshold is visible and arguable rather than implied.
MIN_ROWS = 50

# An inclusion dependency over very few distinct values is nearly free: every column whose
# only value is 1 is "contained in" every key that contains 1.
MIN_DISTINCT = 3

# A value domain: few enough values to enumerate, over a population large enough that seeing
# no others means something, and values short enough to be codes rather than prose. The ratio
# is what separates a domain from a column that is nearly unique -- 25 values over 30 rows is
# not an enumeration, it is a sample.
DOMAIN_MAX_VALUES = 25
DOMAIN_MIN_RATIO = 4
DOMAIN_MAX_LENGTH = 120


@dataclass
class Finding:
    """One constraint the data supports, with the evidence it rests on."""
    kind: str            # never-null | unique | inclusion | inclusion-1to1 | violated |
                         # value-domain | junk | column-type
    table: str
    columns: List[str]
    rows: int                       # the population it was drawn from
    distinct: Optional[int] = None
    target_table: Optional[str] = None
    target_columns: Optional[List[str]] = None
    score: float = 0.0              # how much the signals of _rank agree, 0..6
    signals: List[str] = field(default_factory=list)
    preferred: bool = False         # the best-scoring target for this column
    values: Optional[List[str]] = None   # value-domain: the values the population holds;
                                        # column-type: the one type they are stored as

    @property
    def corroborated(self) -> bool:
        """The strongest single signal: the column's name points where its values do.

        Measured alone at 100% precision across four databases, and the one signal Zhang et
        al. found their value-distribution feature does *not* subsume."""
        return any(s in ("name_pk_table", "name_pk_col") for s in self.signals)

    @property
    def significant(self) -> bool:
        if self.rows < MIN_ROWS:
            return False
        if self.kind.startswith("inclusion") and (self.distinct or 0) < MIN_DISTINCT:
            return False
        if self.kind == "value-domain" and self.rows < (self.distinct or 0) * DOMAIN_MIN_RATIO:
            return False
        return True

    @property
    def evidence(self) -> str:
        n = "%d row%s" % (self.rows, "" if self.rows == 1 else "s")
        if self.distinct is not None:
            n += ", %d distinct value%s" % (self.distinct, "" if self.distinct == 1 else "s")
        return n if self.significant else n + " -- too few to be evidence"


@dataclass
class Analysis:
    row_counts: Dict[str, int] = field(default_factory=dict)
    findings: List[Finding] = field(default_factory=list)
    skipped: List[str] = field(default_factory=list)

    def of_kind(self, kind: str) -> List[Finding]:
        return [f for f in self.findings if f.kind == kind]


def summarise(names: Sequence[str], limit: int = 6) -> str:
    """Name a column list without printing all of it."""
    names = list(names)
    if len(names) <= limit:
        return ", ".join(names)
    return "%s, ... %s (%d columns)" % (", ".join(names[:limit - 1]), names[-1], len(names))


def _q(names: Sequence[str]) -> str:
    return ", ".join('"%s"' % n.replace('"', '""') for n in names)


def _t(name: str) -> str:
    return '"%s"' % name.replace('"', '""')


def analyse(conn: sqlite3.Connection, catalog, tables=None,
            include_declared: bool = False, ignore_names: bool = False) -> Analysis:
    """Run the three algorithms over a live connection. Read-only throughout.

    `include_declared` keeps columns that already carry a declared foreign key in the
    inclusion search, which is useless in production and essential for evaluation: a database
    that declares its foreign keys is the only place this analysis can be *scored*, by asking
    how many of them it rediscovers and how much else it claims besides.

    `ignore_names` scores on the shape of the data alone. Worth reaching for when a schema
    names its references for the concept and its keys for the identifier, as Bird's case study
    does -- there string comparison is not weak evidence, it is no evidence, and including it
    only adds noise.
    """
    out = Analysis()
    live = [t for t in (tables or catalog.tables) if not t.is_view]

    for t in live:
        try:
            out.row_counts[t.name] = conn.execute(
                "SELECT COUNT(*) FROM %s" % _t(t.name)).fetchone()[0]
        except sqlite3.Error as e:
            out.skipped.append("%s: %s" % (t.name, e))

    _junk_dimensions(conn, live, out)
    _never_null(conn, live, out)
    _unique(conn, live, out)
    _inclusions(conn, live, out, include_declared,
                *(( SHAPE_ONLY, SHAPE_ONLY_THRESHOLD) if ignore_names else (None, None)))
    _violations(conn, live, out)
    _value_domains(conn, live, out)      # after inclusions: a candidate key is not a domain
    _undeclared_types(conn, live, out)
    return out


# -- undeclared column types ------------------------------------------------------------

def _undeclared_types(conn, tables, out: Analysis) -> None:
    """What a column with no declared type actually holds.

    SQLite lets a column be created with no type at all, and several of Spider 2.0's local
    databases do it -- `drives.drive_id` in f1 is one. `conceptual_type` had nothing to read
    and fell back to text, so the model said text, `--schema` printed the domain as `'1'`,
    and `Drive has DriveId: '1'` compared a string with an integer in a column with no
    affinity to convert either: zero rows, no error, no warning. Exactly the silent wrong
    answer this compiler exists to make impossible.

    A declared type is never second-guessed here, however badly it fits: the catalogue is a
    statement about the universe of discourse and the population is only today's data. This
    speaks only where the catalogue is silent, which is Bird's Step 9 working as intended.
    """
    for t in tables:
        if not out.row_counts.get(t.name):
            continue
        for col in t.columns:
            if getattr(col, "declared", True):
                continue
            try:
                rows = conn.execute(
                    "SELECT typeof(%s), COUNT(*) FROM %s WHERE %s IS NOT NULL "
                    "GROUP BY 1 ORDER BY 2 DESC"
                    % (_q([col.name]), _t(t.name), _q([col.name]))).fetchall()
            except sqlite3.Error:
                continue
            if not rows:
                continue
            kinds = {k: n for k, n in rows}
            seen = sum(kinds.values())
            # one type, or integers among reals: a column holding both is a number either way
            if set(kinds) <= {"integer", "real"}:
                name = "real" if kinds.get("real") else "integer"
            elif len(kinds) == 1:
                name = {"text": "text", "blob": "blob"}.get(rows[0][0], rows[0][0])
            else:
                continue                      # mixed storage: text is the honest description
            out.findings.append(Finding("column-type", t.name, [col.name],
                                        out.row_counts[t.name], distinct=seen,
                                        values=[name]))


# -- value domains ----------------------------------------------------------------------

def _value_domains(conn, tables, out: Analysis) -> None:
    """A column whose population holds a handful of distinct values: ORM's value constraint,
    proposed from the data.

    Identifiers and references are excluded by construction. A key's values are not a domain,
    they are the things being identified; a foreign key's are the target's keys, so the
    constraint that matters there is the inclusion dependency, not an enumeration. Anything
    the earlier algorithms have already claimed as either is skipped, declared or proposed.
    """
    referencing = {(t.name, c) for t in tables for fk in t.foreign_keys for c in fk.columns}
    referencing |= {(f.table, f.columns[0]) for f in out.of_kind("inclusion")
                    if f.preferred and len(f.columns) == 1}
    for t in tables:
        n = out.row_counts.get(t.name, 0)
        if not n:
            continue
        for col in t.columns:
            if t.is_key(col.name) or (t.name, col.name) in referencing:
                continue
            try:
                distinct = conn.execute(
                    "SELECT COUNT(DISTINCT %s) FROM %s" % (_q([col.name]), _t(t.name))
                ).fetchone()[0]
            except sqlite3.Error:
                continue
            if not 2 <= distinct <= DOMAIN_MAX_VALUES:
                continue
            try:
                rows = conn.execute(
                    "SELECT DISTINCT %s FROM %s WHERE %s IS NOT NULL ORDER BY 1"
                    % (_q([col.name]), _t(t.name), _q([col.name]))).fetchall()
            except sqlite3.Error:
                continue
            values = [str(r[0]) for r in rows if r[0] is not None]
            if not values or any(len(v) > DOMAIN_MAX_LENGTH for v in values):
                continue
            out.findings.append(Finding("value-domain", t.name, [col.name], n,
                                        distinct=distinct, values=values))


# -- warehouse shapes -------------------------------------------------------------------

# A junk dimension's columns are flags and codes: a handful of values each, and a handful of
# columns. The upper bound on columns is what separates it from a wide dimension -- 199
# low-cardinality attributes is a denormalised customer table, not a bundle of leftovers, and
# `rows <= product` is vacuously true once the product has 199 factors.
JUNK_MAX_DISTINCT = 12
JUNK_MIN_COLUMNS = 3
JUNK_MAX_COLUMNS = 12
JUNK_MAX_ROWS = 1000


def _junk_dimensions(conn, tables, out: Analysis) -> None:
    """A table that is a bundle of unrelated flags behind a surrogate key.

    Kimball's junk dimension: the low-cardinality leftovers of a fact row -- is_gift, channel,
    payment_type -- collected into one table so the fact has one key instead of five. It is a
    storage device, and reverse engineering turns it into an entity type, which asserts that
    the business has a concept called OrderJunkDim. It does not. The flags are attributes of
    the *fact*, and the surrogate key identifies a combination rather than a thing.

    The catalogue cannot see this: the shape is an ordinary table with a surrogate primary key.
    The data can, because every non-key column has a handful of distinct values and the row
    count is near their product -- it enumerates combinations rather than describing entities.
    """
    for t in tables:
        if len(t.primary_key) != 1 or t.foreign_keys:
            continue
        rows = out.row_counts.get(t.name, 0)
        others = [c for c in t.columns if not t.is_key(c.name)]
        if rows < 2 or not (JUNK_MIN_COLUMNS <= len(others) <= JUNK_MAX_COLUMNS):
            continue
        if rows > JUNK_MAX_ROWS:
            continue
        product, cards = 1, []
        for c in others:
            d = _distinct(conn, t, c.name)
            if d == 0 or d > JUNK_MAX_DISTINCT:
                product = 0
                break
            cards.append(d)
            product *= d
        if not product or not cards:
            continue
        # Every column is low-cardinality, and there are no more rows than combinations of
        # them. A real dimension describes entities and outgrows its own attribute space.
        if rows <= product:
            out.findings.append(Finding("junk", t.name, [c.name for c in others],
                                        rows, max(cards)))


# -- the refutation direction -----------------------------------------------------------

def _violations(conn, tables, out: Analysis) -> None:
    """Declared foreign keys the data does not satisfy.

    The one direction in which data is conclusive. Everything else here proposes a constraint
    the catalogue omitted, and can only ever be plausible; this *refutes* one the catalogue
    asserts, and a counter-example is proof. Bird makes the point herself:

        "identifying constraints which hold in the Universe of Discourse but are contradicted
        by the existing data is of great value when the quality of the existing system is
        being assessed."

    It is not rare. Across a 90-database Spider sample, 33 of 118 declared single-column
    foreign keys -- 28% -- are violated by the data they constrain, which is also the ceiling
    on what any data-based method can rediscover.
    """
    for t in tables:
        for fk in t.foreign_keys:
            if len(fk.columns) != 1:
                continue
            try:
                orphans = conn.execute(
                    'SELECT COUNT(*) FROM (SELECT DISTINCT %s FROM %s WHERE %s IS NOT NULL '
                    'EXCEPT SELECT %s FROM %s)'
                    % (_q(fk.columns), _t(t.name), _q(fk.columns),
                       _q(fk.ref_columns), _t(fk.ref_table))).fetchone()[0]
            except sqlite3.Error:
                continue
            if orphans:
                out.findings.append(Finding(
                    "violated", t.name, list(fk.columns),
                    out.row_counts.get(t.name, 0), orphans,
                    target_table=fk.ref_table, target_columns=list(fk.ref_columns)))


# -- 3.9-a: a column declared nullable that never is ------------------------------------

def _never_null(conn, tables, out: Analysis) -> None:
    """Bird's Algorithm 3.9-a, inverted.

    Hers classifies a role as optional when its population contains a null, which the
    catalogue already tells us. The useful direction here is the other one: a column the
    catalogue permits to be null but which never is, so the role may really be mandatory. That
    is a *candidate*, not a fact -- an insert tomorrow can refute it, which is exactly why it
    is a finding rather than a constraint.
    """
    for t in tables:
        n = out.row_counts.get(t.name, 0)
        if not n:
            continue
        for col in t.columns:
            if not col.nullable or t.is_key(col.name):
                continue
            try:
                nulls = conn.execute("SELECT COUNT(*) FROM %s WHERE %s IS NULL"
                                     % (_t(t.name), _q([col.name]))).fetchone()[0]
            except sqlite3.Error:
                continue
            if nulls == 0:
                out.findings.append(Finding("never-null", t.name, [col.name], n))


# -- 3.9-b: unique column combinations --------------------------------------------------

def _unique(conn, tables, out: Analysis) -> None:
    """Bird's Algorithm 3.9-b, over a restricted search space.

    Hers starts by assuming every role unique and weakens the assumption against each pair of
    rows -- O(|Pop|²·|Roles|²), which is the shape TANE and its successors exist to improve on.
    That machinery earns its keep on wide tables; ours are narrow, and only tables *without* a
    declared key are worth asking about, so single columns and the foreign-key column set
    cover the useful cases in a handful of `COUNT(DISTINCT …)` queries.

    Only keyless tables are examined. A table that already declares a key does not need a
    second opinion from its data.
    """
    for t in tables:
        if t.primary_key or t.is_view:
            continue
        n = out.row_counts.get(t.name, 0)
        if not n:
            continue
        candidates: List[List[str]] = [[c.name] for c in t.columns]
        for fk in t.foreign_keys:
            if len(fk.columns) > 1:
                candidates.append(list(fk.columns))
        if len(t.foreign_keys) > 1:
            joined = [c for fk in t.foreign_keys for c in fk.columns]
            if len(joined) == len(set(x.casefold() for x in joined)):
                candidates.append(joined)
        seen = set()
        for cols in candidates:
            key = tuple(c.casefold() for c in cols)
            if key in seen:
                continue
            seen.add(key)
            try:
                distinct = conn.execute(
                    "SELECT COUNT(*) FROM (SELECT DISTINCT %s FROM %s)"
                    % (_q(cols), _t(t.name))).fetchone()[0]
            except sqlite3.Error:
                continue
            if distinct == n:
                out.findings.append(Finding("unique", t.name, list(cols), n, distinct))

        # An association table names two things and is identified by both, and its foreign
        # keys are exactly what it is short of: `customercustomerdemo(customerid,
        # customertypeid)` in Spider 2.0's northwind declares no key, no foreign key, and no
        # single unique column, so every candidate above misses it. The columns that *look*
        # like references are the ones to try together.
        if not any(f.table == t.name and f.kind == "unique" for f in out.findings):
            refs = [c.name for c in t.columns if _looks_like_a_reference(c.name)]
            if len(refs) >= 2:
                try:
                    distinct = conn.execute(
                        "SELECT COUNT(*) FROM (SELECT DISTINCT %s FROM %s)"
                        % (_q(refs), _t(t.name))).fetchone()[0]
                except sqlite3.Error:
                    distinct = -1
                if distinct == n:
                    out.findings.append(Finding("unique", t.name, refs, n, distinct))


_KEY_SUFFIXES = ("id", "_id", "no", "_no", "nr", "_nr", "code", "_code", "key", "_key")


def _looks_like_a_reference(column: str) -> bool:
    low = column.casefold()
    return any(low.endswith(sfx) and len(low) > len(sfx) for sfx in _KEY_SUFFIXES)


# -- 3.9-g: subset constraints, i.e. candidate foreign keys -----------------------------

def _inclusions(conn, tables, out: Analysis, include_declared: bool = False,
                weights=None, threshold=None) -> None:
    """Bird's Algorithm 3.9-g, narrowed to the case that recovers relationships.

    A subset constraint says one role's population is contained in another's. When the
    containing role is a key, that is the evidence for a foreign key the catalogue never
    declared -- and an undeclared foreign key is the single thing that turns a list of tables
    into a conceptual schema.

    Only columns that are not already part of a declared foreign key are considered, and only
    against a key of matching arity in another table. The test is `EXCEPT`: every non-null
    value on the left must appear on the right.
    """
    weights = weights or WEIGHTS
    threshold = THRESHOLD if threshold is None else threshold
    vcache: Dict[Tuple[str, str], object] = {}
    targets: List[Tuple[object, List[str]]] = []
    for t in tables:
        for key in ([t.primary_key] if t.primary_key else []) + list(t.uniques):
            if key:
                targets.append((t, list(key)))

    for t in tables:
        n = out.row_counts.get(t.name, 0)
        if not n:
            continue
        declared = set() if include_declared else {
            c.casefold() for fk in t.foreign_keys for c in fk.columns}
        for col in t.columns:
            if col.name.casefold() in declared:
                continue
            for target, key in targets:
                if len(key) != 1 or target.name.casefold() == t.name.casefold():
                    continue
                if not out.row_counts.get(target.name):
                    continue
                found = _contained(conn, t, [col.name], target, key)
                if found is None:
                    continue
                parent = _distinct(conn, target, key[0])
                spread = _spread(conn, t.name, col.name, target.name, key[0], vcache)
                score, signals = _rank(t, col, target, key[0], found, parent, spread, weights)
                # A column that identifies its OWN table is a weaker signal, because two
                # independent surrogate sequences nest whenever one is shorter: `Album.AlbumId`
                # is "contained in" `Invoice.InvoiceId` for no reason but that there are fewer
                # albums than invoices. It is not noise either -- a primary key that really
                # does reference another table is the 1:1 subtype shape, which is how
                # `frpm.CDSCode` relates to `schools.CDSCode`. So it is kept and separated,
                # rather than dropped with the noise or mixed in with the evidence.
                own_key = [c.casefold() for c in t.primary_key] == [col.name.casefold()]
                out.findings.append(Finding(
                    "inclusion-1to1" if own_key else "inclusion",
                    t.name, [col.name], n, found,
                    target_table=target.name, target_columns=list(key),
                    score=score, signals=signals))

    # Motl & Kordík gain as much from resolving the assignment globally as from any single
    # feature, and the reason is visible in the raw output: one column is "contained in" eight
    # different keys and references at most one of them. Keep the best-scoring target for each
    # column as the proposal; the rest stay in the analysis but are summarised, not listed.
    best: Dict[Tuple[str, str], Finding] = {}
    for f in out.findings:
        if not f.kind.startswith("inclusion"):
            continue
        k = (f.table.casefold(), f.columns[0].casefold())
        if k not in best or f.score > best[k].score:
            best[k] = f
    for f in best.values():
        f.preferred = f.score >= threshold


# Weights and threshold for _rank. Both were fitted on half of a 90-database Spider sample
# and scored on the other half, where they took inclusion-dependency F1 from 0.31 to 0.72
# (89% precision, 61% recall). They are not sacred; they are what measured best, and
# `reverse/tests/test_population.py` pins the behaviour rather than the numbers.
#
# The shape agrees with the published work. Rostin et al. (2009) rank inclusion dependencies
# by ten heuristics; Zhang et al. (2010) show a value-distribution feature subsumes most of
# them *except* column names; Motl & Kordík measure name features as the three strongest and
# containment itself as the WEAKEST, and gain as much again from a global assignment step as
# from any feature. That last point is why `preferred` exists.
WEIGHTS = {"not_own_key": 1.0, "name_pk_table": 2.0, "name_pk_col": 1.0,
           "name_not_own": 1.0, "type_agree": 0.5, "coverage": 0.5, "spread": 1.5}
THRESHOLD = 4.25

# The same model with every name signal removed. Bird's own case study is the reason it
# exists: her schema names references for the concept and keys for the identifier, so
# `Rating.paper` faces `Paper.number` and no amount of string comparison helps. Measured at
# F1 0.73 on the Spider sample -- better than the *named* model was before `spread` was added.
SHAPE_ONLY = {"not_own_key": 1.0, "coverage": 1.0, "spread": 2.0, "type_agree": 0.5}
SHAPE_ONLY_THRESHOLD = 2.6

_KEY_WORDS = ("id", "code", "no", "nr", "num", "key", "ref")


def _levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a or not b:
        return max(len(a), len(b))
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def _similar(a: str, b: str) -> float:
    a, b = a.casefold(), b.casefold()
    if not a or not b:
        return 0.0
    return 1.0 - _levenshtein(a, b) / max(len(a), len(b))


def _stem(name: str) -> str:
    n = name.casefold()
    return n[:-1] if n.endswith("s") and len(n) > 3 else n


def _sorted_values(conn, table: str, col: str, cache: dict, cap: int = 50000):
    """The column's distinct non-null values, sorted, or None if they cannot be ordered."""
    k = (table.casefold(), col.casefold())
    if k in cache:
        return cache[k]
    out = None
    try:
        rows = conn.execute("SELECT DISTINCT %s FROM %s WHERE %s IS NOT NULL"
                            % (_q([col]), _t(table), _q([col]))).fetchall()
        vs = [r[0] for r in rows]
        if vs and len(vs) <= cap:
            kinds = {type(v) for v in vs}
            if kinds <= {int, float}:
                out = sorted(float(v) for v in vs)
            elif kinds == {str}:
                out = sorted(vs)
    except sqlite3.Error:
        out = None
    cache[k] = out
    return out


def _spread(conn, child_table, child_col, parent_table, parent_col, cache) -> Optional[float]:
    """Zhang et al. (2010): does the child's population look like a *sample* of the parent's?

    A real foreign key scatters across the key it references -- every album has some artist,
    and the artists used are spread through the artist table. A coincidental inclusion is
    clustered: 347 album ids sit in the first eighth of 3503 track ids because both start at 1
    and one is shorter, which says nothing about albums and tracks.

    Measured as the 1-Wasserstein distance between where the child's values fall in the
    parent's sorted order and the uniform distribution they would follow if drawn at random.
    Returned as 1 (indistinguishable from a random sample) down to 0 (tightly clustered).

    This is the one signal that does not depend on naming, which is what makes it the answer
    for schemas like Bird's -- and on the Spider sample it is the strongest single feature of
    any kind, name-based ones included.
    """
    parent = _sorted_values(conn, parent_table, parent_col, cache)
    child = _sorted_values(conn, child_table, child_col, cache)
    if not parent or not child or len(parent) < 5 or len(child) < 3:
        return None
    if type(parent[0]) is not type(child[0]):
        return None
    n_p, n = len(parent), len(child)
    pos = sorted(bisect.bisect_left(parent, v) / n_p for v in child)
    w1 = sum(abs(p - (i + 0.5) / n) for i, p in enumerate(pos)) / n
    return max(0.0, 1.0 - 2.0 * w1)


def _rank(table, column, target, key, distinct, parent_distinct,
          spread=None, weights=None) -> Tuple[float, List[str]]:
    """Score one inclusion dependency as a candidate foreign key.

    Containment says the values *could* reference; these say whether they plausibly *do*.
    Each signal is 0..1 and its weight is above; the returned list names the ones that fired,
    so the report can say why rather than showing a number.
    """
    weights = weights or WEIGHTS
    col, tname, keyname = column.name, target.name, key
    feats = {
        "spread": 0.5 if spread is None else spread,
        "name_pk_table": max(_similar(col, tname), _similar(col, _stem(tname)),
                             1.0 if _stem(tname) in col.casefold() else 0.0),
        "name_pk_col": _similar(col, keyname),
        "name_not_own": 1.0 - _similar(col, table.name),
        "type_agree": 1.0 if _same_type(column, target.column(keyname)) else 0.0,
        "not_own_key": 0.0 if [c.casefold() for c in table.primary_key] == [col.casefold()]
                       else 1.0,
        "coverage": min(1.0, distinct / parent_distinct) if parent_distinct else 0.0,
    }
    score = sum(w * feats[k] for k, w in weights.items() if k in feats)
    return score, [k for k, v in feats.items()
                   if v >= 0.5 and weights.get(k)]


# Feature key -> what it means in words, for the report.
SIGNAL_PROSE = {
    "name_pk_table": "the column is named after the table it points at",
    "name_pk_col": "the column is named like the key it points at",
    "name_not_own": "the column is not named after its own table",
    "type_agree": "the declared types agree",
    "not_own_key": "the column does not identify its own table",
    "coverage": "its values cover much of the target",
    "spread": "its values sit in the target like a random sample, not a clustered run",
}


def _same_type(a, b) -> bool:
    if a is None or b is None:
        return False
    norm = lambda c: (c.data_type or "").split("(")[0].strip().upper()
    return norm(a) == norm(b)


def _name_agrees(column: str, target_table: str, target_key: str) -> bool:
    """Does the column's *name* point at the same place its values do?

    The two signals fail in opposite directions. Name matching (derive.py rule 9) is precise
    and blind: it found nothing at all in Bird's case study, where references are named for the
    concept and keys for the identifier. Containment is the reverse -- it finds nearly every
    real reference and a pile of arithmetic coincidences besides. Where both agree the finding
    is worth much more than either alone, so it is marked, and the report leads with those.
    """
    col, tbl, key = column.casefold(), target_table.casefold(), target_key.casefold()
    if col == key:
        return True
    stem = tbl[:-1] if tbl.endswith("s") and len(tbl) > 3 else tbl
    return stem in col or col in tbl


def _dense_integer_run(conn, table, col) -> bool:
    """Do this column's values form a contiguous run of integers?

    Surrogate keys are 1..N, and 1..N is contained in 1..M whenever N <= M. Containment
    between two such columns is therefore arithmetic, not evidence: `Album.AlbumId` is
    "contained in" `Invoice.InvoiceId` for no reason but that there are fewer albums than
    invoices. Rejecting the pair when *both* sides are contiguous runs removes that whole
    class without touching a real foreign key, whose child column is a scattered subset
    rather than a run.
    """
    try:
        row = conn.execute(
            "SELECT MIN(%s), MAX(%s), COUNT(DISTINCT %s), "
            "       SUM(CASE WHEN typeof(%s) = 'integer' THEN 0 ELSE 1 END) "
            "FROM %s WHERE %s IS NOT NULL"
            % (_q([col]), _q([col]), _q([col]), _q([col]), _t(table.name), _q([col]))
        ).fetchone()
    except sqlite3.Error:
        return False
    lo, hi, distinct, non_int = row
    if lo is None or non_int:
        return False
    return hi - lo + 1 == distinct


def _distinct(conn, table, col) -> int:
    try:
        return conn.execute('SELECT COUNT(DISTINCT %s) FROM %s'
                            % (_q([col]), _t(table.name))).fetchone()[0] or 0
    except sqlite3.Error:
        return 0


def _contained(conn, table, cols, target, key) -> Optional[int]:
    """Is every non-null value of `table.cols` present in `target.key`?

    Returns the number of distinct values behind the claim, or None when it does not hold.
    A column that is entirely null proves nothing and is rejected rather than counted as a
    vacuous subset.
    """
    where = " AND ".join("%s IS NOT NULL" % _q([c]) for c in cols)
    try:
        distinct = conn.execute(
            "SELECT COUNT(*) FROM (SELECT DISTINCT %s FROM %s WHERE %s)"
            % (_q(cols), _t(table.name), where)).fetchone()[0]
        if not distinct:
            return None
        missing = conn.execute(
            "SELECT COUNT(*) FROM (SELECT DISTINCT %s FROM %s WHERE %s "
            "EXCEPT SELECT %s FROM %s)"
            % (_q(cols), _t(table.name), where, _q(key), _t(target.name))).fetchone()[0]
    except sqlite3.Error:
        return None
    return distinct if missing == 0 else None


# -- reporting --------------------------------------------------------------------------

def apply_keys(analysis: Analysis, catalog, tables=None) -> List[tuple]:
    """Give a keyless table the identifier its data supports. Returns what was applied, as
    (table, columns, why) -- the caller reports it, because the report does not exist yet.

    Rule 1 needs a primary key or a foreign key to read any shape at all, and **223 of the
    412 tables in Spider 2.0's local databases declare neither**: sixteen of those thirty
    databases derived to nothing. Bird's Step 9 has mined the candidate identifiers all
    along (§3.3.9, `_unique` above) and the report has always listed them; it just never
    applied one. This applies one, and it must run *before* the derivation, because rule 9's
    name-based foreign keys need a target key to point at.

    Choosing between candidates is the whole difficulty, and the rule is deliberately timid:
    a column named after its own table is what a schema means by an identifier, and where
    nothing is named that way the guess is only taken when one candidate stands clear of the
    rest. A wrong key is a wrong identity for every query that walks the table, so a refusal
    here costs one table and a bad guess costs the schema.
    """
    applied = []
    by_table = {t.name: t for t in (tables or catalog.tables)}
    # what the schema calls its tables: a column whose name points at one of *them* is a
    # reference, whatever the population says about its uniqueness
    from derive import singular, words                             # noqa: PLC0415
    elsewhere = {" ".join(w.casefold() for w in words(singular(n))) for n in by_table}
    for f in analysis.of_kind("unique"):
        t = by_table.get(f.table)
        if t is None or t.primary_key or t.is_view:
            continue
        candidates = [g for g in analysis.of_kind("unique") if g.table == f.table]
        if f is not candidates[0]:
            continue                                  # scored once per table
        never_null = {g.columns[0] for g in analysis.of_kind("never-null") if g.table == f.table}
        scored = []
        for g in candidates:
            cols = [c for c in t.columns if c.name in g.columns]
            if len(cols) != len(g.columns):
                continue
            if any(c.nullable and c.name not in never_null for c in cols):
                continue                              # an identifier cannot be absent
            score = _key_score(t, g.columns, elsewhere)
            # Bird's significance rule guards a constraint inferred from the data *alone*.
            # A column named after its own table is not that: the name makes the claim and
            # the population is only asked not to refute it, which an eight-row lookup table
            # does as well as a large one. Everything weaker still needs the population.
            if score < NAMED_FOR_ITS_TABLE and not g.significant:
                continue
            scored.append((score, g.columns, g.evidence))
        if not scored:
            continue
        scored.sort(key=lambda x: (-x[0], len(x[1]), x[1]))
        if scored[0][0] < NAMED_FOR_ITS_TABLE:
            # A single column is taken only when it carries its own table's name. The
            # fixture's `played` has a unique `album_id` -- a reference that happens not to
            # repeat -- and making that the identity would assert the table is one-to-one
            # with album, which is an artefact of this population and a claim nobody made.
            continue
        if len(scored) > 1 and scored[1][0] == scored[0][0]:
            continue                                  # two equally good: say so, guess neither
        t.primary_key = list(scored[0][1])
        applied.append((t.name, list(scored[0][1]), scored[0][2]))
    return applied


# `categories.categoryid`: the score a column gets for carrying its own table's name plus an
# identifier suffix, which is what a schema means when it means "this is the key".
NAMED_FOR_ITS_TABLE = 5


def _key_score(table, columns: Sequence[str], elsewhere=frozenset()) -> int:
    """How much a column set reads like the table's identifier. Naming is rule 10's signal
    and it is the only one available before the model exists.

    The discriminating question is not "is this column unique" -- the population answers that
    and answers it wrongly as often as not -- but "does this name point at *another* table".
    `played.album_id` does, so it is a reference that happens not to repeat, and making it the
    identity would assert a one-to-one with album that nobody claimed. `collisions.case_id`
    points at nothing in the schema, so it is this table's own natural key. Rule 9 reads the
    same signal in the other direction to find foreign keys.
    """
    from derive import singular, strip_key_suffix, words          # noqa: PLC0415
    own = {w.casefold() for w in words(singular(table.name))}
    score = 0
    if len(columns) > 1:
        # A composite of reference-looking columns is an association's identifier, and that
        # is the only composite this proposes. It meets the single-column threshold because
        # the shape itself is the evidence: every column a reference, and the whole set
        # unique over a population large enough to mean something.
        return NAMED_FOR_ITS_TABLE if all(_looks_like_a_reference(c) for c in columns) else 0
    col = columns[0]
    parts = [w.casefold() for w in words(strip_key_suffix(col))]
    stem = set(parts)
    if not _looks_like_a_reference(col):
        return 0                                      # not spelled like an identifier at all
    score += 2
    if stem and stem <= own:
        score += 3                                    # `categories.categoryid`: its own name
    elif not stem:
        score += 2                                    # bare `id`
    elif " ".join(parts) in elsewhere or singular(" ".join(parts)) in elsewhere:
        return 0                                      # it names another table: a reference
    else:
        score += 2                                    # a natural key: `collisions.case_id`
    if table.columns and table.columns[0].name == col:
        score += 1
    kind = (getattr(table.columns[[c.name for c in table.columns].index(col)],
                    "data_type", "") or "").casefold()
    if "int" in kind:
        score += 1
    return score


def apply_column_types(analysis: Analysis, model: dict, report) -> None:
    """Give a value type reached only by undeclared columns the type its data has.

    Same discipline as `apply_domains`: a value type reached by more than one column is left
    alone unless every one of them agrees, because two columns sharing a name do not share a
    population. A value type any *declared* column reaches is left alone outright -- the
    declaration wins.
    """
    mined = {(f.table, f.columns[0]): f.values[0]
             for f in analysis.of_kind("column-type") if f.significant and f.values}
    if not mined:
        return
    player = {r["id"]: r["player"] for c in model.get("concepts", []) for r in c.get("roles", [])}
    concepts = {c["id"]: c for c in model.get("concepts", [])}
    columns = {c["id"]: c for c in model["mapping"]["columns"]}
    tables = {t["id"]: t for t in model["mapping"]["tables"]}
    reached: Dict[str, set] = {}
    for rm in model["mapping"]["roleMap"]:
        cid = player.get(rm["role"])
        if not cid or concepts.get(cid, {}).get("kind") != "value":
            continue
        for col in rm.get("columns", []):
            c = columns.get(col)
            if c:
                reached.setdefault(cid, set()).add((tables[c["table"]]["name"], c["name"]))

    applied = []
    for cid, pairs in reached.items():
        found = {mined.get(p) for p in pairs}
        if len(found) != 1 or None in found:
            continue                     # some column declares a type, or they disagree
        name = found.pop()
        if concepts[cid].get("dataType", {}).get("name") == name:
            continue
        concepts[cid]["dataType"] = {"name": name}
        for p in pairs:
            for c in model["mapping"]["columns"]:
                if tables[c["table"]]["name"] == p[0] and c["name"] == p[1]:
                    c["dataType"] = {"name": name}
        applied.append("%s (%s)" % (concepts[cid]["name"], name))
    if applied:
        report.refine("rule 6c", "population", "%d undeclared column types read from the data"
                      % len(applied),
                      "These columns are declared with no type at all, so the conceptual type "
                      "fell back to text and every filter on them compared a string with a "
                      "number: zero rows, silently. The population says what they hold: %s."
                      % ", ".join(sorted(applied)[:12]),
                      "Check them. A column with no declared type is a defect in the source "
                      "schema, and the right repair is there, not here.")


def apply_domains(analysis: Analysis, model: dict, report) -> None:
    """Put the significant value domains on the value types they belong to.

    A value type may be reached from more than one column -- `derive.py` shares one by name --
    and two columns sharing a name do not share a population. Where that happens the domain is
    reported and not applied, because a union would assert values a column never holds and
    picking one would assert a column's values of the other.
    """
    player = {r["id"]: r["player"] for c in model.get("concepts", []) for r in c.get("roles", [])}
    concepts = {c["id"]: c for c in model.get("concepts", [])}
    columns = {c["id"]: c for c in model["mapping"]["columns"]}
    tables = {t["id"]: t for t in model["mapping"]["tables"]}
    # value type -> the (table, column) pairs that reach it
    reached: Dict[str, set] = {}
    for rm in model["mapping"]["roleMap"]:
        cid = player.get(rm["role"])
        if not cid or concepts.get(cid, {}).get("kind") != "value":
            continue
        for col in rm.get("columns", []):
            c = columns.get(col)
            if c:
                reached.setdefault(cid, set()).add((tables[c["table"]]["name"], c["name"]))

    applied, shared = 0, []
    for f in analysis.of_kind("value-domain"):
        if not f.significant:
            continue
        here = (f.table, f.columns[0])
        for cid, pairs in reached.items():
            if here not in pairs:
                continue
            if len(pairs) > 1:
                shared.append("%s.%s (%s)" % (f.table, f.columns[0], concepts[cid]["name"]))
                continue
            if concepts[cid].get("restriction"):
                continue                      # a declared CHECK is sound; do not overwrite it
            # A domain mined from a column whose type the data supplied (rule 6c) holds
            # that column's values, not their spelling: `DriveId: '1'` against an integer
            # column with no affinity matches nothing, so the listing has to print 1.
            name = (concepts[cid].get("dataType") or {}).get("name")
            values = list(f.values)
            if name in ("integer", "real"):
                cast = int if name == "integer" else float
                try:
                    values = [cast(v) for v in values]
                except (TypeError, ValueError):
                    pass
            concepts[cid]["restriction"] = {"values": values}
            applied += 1
    if applied:
        report.refine("rule 6b", "population", "%d value constraints applied" % applied,
                      "Each value type reached by exactly one column, and whose column holds "
                      "few enough distinct values over a large enough population, now carries "
                      "the values seen as an ORM value constraint. The schema listing shows "
                      "them, which is the point: a domain nobody can see is a domain nobody "
                      "can use.",
                      "Check them against the domain. Every one is an observation of today's "
                      "data, not a rule, and `--infer-domains` is opt-in for that reason.")
    if shared:
        report.refine("rule 6b", "population", "%d domains not applied" % len(shared),
                      "These columns have a domain worth recording, but their value type is "
                      "reached by more than one column: %s. Two columns that share a value "
                      "type do not share a population, and ORM would need a role-level value "
                      "constraint to tell them apart."
                      % summarise(sorted(set(shared)), limit=8),
                      "Split the value type, or declare the CHECK on the column that needs it.")


def report_into(analysis: Analysis, report) -> None:
    """Turn findings into refinements on the derivation report.

    Confidence is `population` for every one of them, a class of its own alongside sound,
    heuristic and guess. Those three are claims about the *schema*, which does not change when
    somebody inserts a row. This one is a claim about the data, and it can go stale.
    """
    proposed = [f for f in analysis.of_kind("inclusion") if f.preferred]
    rejected = [f for f in analysis.of_kind("inclusion") if not f.preferred]

    for f in sorted(proposed, key=lambda x: -x.score):
        report.refine(
            "rule 9d", "population",
            "%s.%s -> %s.%s" % (f.table, f.columns[0], f.target_table, f.target_columns[0]),
            "Every value of %s.%s appears in %s.%s (%s), and %s. Bird's Step 9 subset "
            "constraint (§3.3.9), ranked as the best target for this column."
            % (f.table, f.columns[0], f.target_table, f.target_columns[0], f.evidence,
               "; ".join(SIGNAL_PROSE[s] for s in f.signals) or "nothing else agrees"),
            "Confirm with someone who knows the domain, then declare the foreign key and "
            "re-run. Containment in the current data is evidence, not a constraint: it can "
            "hold by coincidence, and an insert tomorrow can refute it."
            + ("" if f.significant else " This population is too small to rely on."))

    if rejected:
        # One line, not one per candidate. Chinook alone yields 65 of these, and a report
        # nobody finishes reading is the same as no report.
        report.refine(
            "rule 9d", "population", "%d weaker containments" % len(rejected),
            "%d further column pairs are contained but score below the threshold, usually "
            "because the column's name points somewhere else or it is already contained in a "
            "better-matching key. Containment alone runs at about 17%% precision; ranked and "
            "resolved to one target per column it runs at 100%% on the same four databases, "
            "which is why these are counted rather than listed." % len(rejected),
            "Run `python3 reverse/population.py DB` to see them all, if the proposals above "
            "missed something you expected.")

    for f in analysis.of_kind("inclusion-1to1"):
        report.refine(
            "rule 9e", "population",
            "%s.%s -> %s.%s" % (f.table, f.columns[0], f.target_table, f.target_columns[0]),
            "%s.%s identifies its own table and every value also appears in %s.%s (%s). That "
            "is the shape of a one-to-one relationship or subtyping -- but it is equally the "
            "shape of two unrelated surrogate sequences, where the shorter nests inside the "
            "longer for no reason at all."
            % (f.table, f.columns[0], f.target_table, f.target_columns[0], f.evidence),
            "Weaker than the other subset findings: check this one against the domain before "
            "anything else. If it is real, rule 7 will read it once the foreign key is "
            "declared.")

    for f in analysis.of_kind("value-domain"):
        report.refine(
            "rule 6b", "population", "%s.%s in {%s}"
            % (f.table, f.columns[0], ", ".join(repr(v) for v in f.values[:6])
               + (", ..." if len(f.values) > 6 else "")),
            "%s.%s holds only %d distinct value%s across %s. ORM records that as a value "
            "constraint on the value type, which is what tells whoever writes a query that "
            "the code is spelled %r and not something else."
            % (f.table, f.columns[0], f.distinct, "" if f.distinct == 1 else "s", f.evidence,
               f.values[0]),
            "Seen, not permitted: a domain drawn from a population says what is there, never "
            "what is allowed. Declare a CHECK constraint if the set really is closed, and "
            "rule 6 will read it as sound instead."
            + ("" if f.significant else " This population is too small to rely on."))

    for f in analysis.of_kind("unique"):
        report.refine(
            "rule 9b", "population", "%s (%s)" % (f.table, ", ".join(f.columns)),
            "No primary key is declared, but %s has no duplicate values (%s), so it is a "
            "candidate identifier. Bird's Step 9 uniqueness constraint (§3.3.9)."
            % (", ".join(f.columns), f.evidence),
            "Confirm and declare the key. Uniqueness in the current population is not "
            "uniqueness."
            + ("" if f.significant else " This population is too small to rely on."))

    for f in analysis.of_kind("junk"):
        report.refine(
            "rule 11", "population", f.table,
            "Every non-key column here has at most %d distinct values (%s), and %d rows is no "
            "more than the number of combinations of them. That is the shape of a junk "
            "dimension: low-cardinality flags gathered behind a surrogate key so a fact table "
            "can carry one key instead of several. It has become an entity type, which claims "
            "the business has a concept by this name."
            % (f.distinct, summarise(f.columns), f.rows),
            "If it is a junk dimension, these are attributes of the fact it hangs off, not a "
            "thing in their own right: move the fact types onto the fact and delete the entity "
            "type. If the business really does name this concept, keep it and rename it.")

    for f in analysis.of_kind("violated"):
        report.refine(
            "rule 9v", "refuted",
            "%s.%s -> %s.%s" % (f.table, f.columns[0], f.target_table, f.target_columns[0]),
            "This foreign key IS declared, and the data does not satisfy it: %d value%s in "
            "%s.%s appear%s in no row of %s.%s. The only finding here that is proof rather "
            "than evidence -- a counter-example settles it."
            % (f.distinct, "" if f.distinct == 1 else "s", f.table, f.columns[0],
               "s" if f.distinct == 1 else "", f.target_table, f.target_columns[0]),
            "Either the data is wrong or the constraint is. Worth knowing before the model "
            "is trusted: the derivation believed the declaration.")

    for f in analysis.of_kind("never-null"):
        report.refine(
            "rule 9a", "population", "%s.%s" % (f.table, f.columns[0]),
            "Declared nullable but never null in %s, so the role may be mandatory. Bird's "
            "Step 9 (§3.3.9)." % f.evidence,
            "Confirm before making the role mandatory; a single later insert refutes it."
            + ("" if f.significant else " This population is too small to rely on."))


def main(argv=None):
    import argparse
    import os
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import catalog as catalog_mod

    global MIN_ROWS
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("sqlite")
    p.add_argument("--min-rows", type=int, default=MIN_ROWS)
    args = p.parse_args(argv)

    MIN_ROWS = args.min_rows
    conn = sqlite3.connect(args.sqlite)
    cat = catalog_mod.from_sqlite(args.sqlite)
    a = analyse(conn, cat)

    print("%d tables, %d rows in total"
          % (len(a.row_counts), sum(a.row_counts.values())))
    for kind, label in (("junk", "tables shaped like junk dimensions"),
                        ("violated", "DECLARED foreign keys the data contradicts (proof)"),
                        ("inclusion", "candidate foreign keys (subset constraints)"),
                        ("inclusion-1to1", "candidate 1:1 / subtype links (weaker)"),
                        ("unique", "candidate identifiers"),
                        ("never-null", "candidate mandatory roles"),
                        ("value-domain", "candidate value constraints")):
        found = a.of_kind(kind)
        if kind == "inclusion":
            found = sorted(found, key=lambda x: (not x.preferred, -x.score))
        print("\n%s: %d" % (label, len(found)))
        for f in found:
            mark = " *" if getattr(f, "preferred", False) else "  "
            if kind.startswith("inclusion") or kind == "violated":
                print("%s %-32s -> %-24s %s"
                      % (mark, "%s.%s" % (f.table, f.columns[0]),
                         "%s.%s" % (f.target_table, f.target_columns[0]), f.evidence))
            elif kind == "value-domain":
                print("%s %-32s %-22s %s"
                      % (mark, "%s.%s" % (f.table, f.columns[0]),
                         f.evidence, summarise([repr(v) for v in f.values], limit=5)))
            else:
                print("%s %-32s %s" % (mark, "%s (%s)" % (f.table, summarise(f.columns)),
                                       f.evidence))
        if kind == "inclusion" and any(x.preferred for x in found):
            print("  * = proposed: best-scoring target for that column, above the threshold.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
