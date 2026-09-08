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


@dataclass
class Finding:
    """One constraint the data supports, with the evidence it rests on."""
    kind: str            # "never-null" | "unique" | "inclusion" | "inclusion-1to1"
    table: str
    columns: List[str]
    rows: int                       # the population it was drawn from
    distinct: Optional[int] = None
    target_table: Optional[str] = None
    target_columns: Optional[List[str]] = None
    corroborated: bool = False      # the column name agrees with the data

    @property
    def significant(self) -> bool:
        if self.rows < MIN_ROWS:
            return False
        if self.kind.startswith("inclusion") and (self.distinct or 0) < MIN_DISTINCT:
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


def _q(names: Sequence[str]) -> str:
    return ", ".join('"%s"' % n.replace('"', '""') for n in names)


def _t(name: str) -> str:
    return '"%s"' % name.replace('"', '""')


def analyse(conn: sqlite3.Connection, catalog, tables=None,
            include_declared: bool = False) -> Analysis:
    """Run the three algorithms over a live connection. Read-only throughout.

    `include_declared` keeps columns that already carry a declared foreign key in the
    inclusion search, which is useless in production and essential for evaluation: a database
    that declares its foreign keys is the only place this analysis can be *scored*, by asking
    how many of them it rediscovers and how much else it claims besides.
    """
    out = Analysis()
    live = [t for t in (tables or catalog.tables) if not t.is_view]

    for t in live:
        try:
            out.row_counts[t.name] = conn.execute(
                "SELECT COUNT(*) FROM %s" % _t(t.name)).fetchone()[0]
        except sqlite3.Error as e:
            out.skipped.append("%s: %s" % (t.name, e))

    _never_null(conn, live, out)
    _unique(conn, live, out)
    _inclusions(conn, live, out, include_declared)
    return out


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


# -- 3.9-g: subset constraints, i.e. candidate foreign keys -----------------------------

def _inclusions(conn, tables, out: Analysis, include_declared: bool = False) -> None:
    """Bird's Algorithm 3.9-g, narrowed to the case that recovers relationships.

    A subset constraint says one role's population is contained in another's. When the
    containing role is a key, that is the evidence for a foreign key the catalogue never
    declared -- and an undeclared foreign key is the single thing that turns a list of tables
    into a conceptual schema.

    Only columns that are not already part of a declared foreign key are considered, and only
    against a key of matching arity in another table. The test is `EXCEPT`: every non-null
    value on the left must appear on the right.
    """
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
                    corroborated=_name_agrees(col.name, target.name, key[0])))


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

def report_into(analysis: Analysis, report) -> None:
    """Turn findings into refinements on the derivation report.

    Confidence is `population` for every one of them, a class of its own alongside sound,
    heuristic and guess. Those three are claims about the *schema*, which does not change when
    somebody inserts a row. This one is a claim about the data, and it can go stale.
    """
    for f in sorted(analysis.of_kind("inclusion"), key=lambda x: not x.corroborated):
        report.refine(
            "rule 9d", "population" + ("+name" if f.corroborated else ""),
            "%s.%s -> %s.%s" % (f.table, f.columns[0], f.target_table, f.target_columns[0]),
            "Every value of %s.%s appears in %s.%s (%s), so the data supports a foreign key "
            "the catalogue does not declare. Bird's Step 9 subset constraint (§3.3.9)."
            % (f.table, f.columns[0], f.target_table, f.target_columns[0], f.evidence),
            + (" The column name agrees with the data, which is the two independent signals "
               "of §3.6 and §3.3.9 pointing the same way." if f.corroborated
               else " The column name does NOT suggest this target, so containment is the "
                    "only evidence."),
            "Confirm with someone who knows the domain, then declare the foreign key and "
            "re-run. Containment in the current data is evidence, not a constraint: it can "
            "hold by coincidence, and an insert tomorrow can refute it."
            + ("" if f.significant else " This population is too small to rely on."))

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

    for f in analysis.of_kind("unique"):
        report.refine(
            "rule 9b", "population", "%s (%s)" % (f.table, ", ".join(f.columns)),
            "No primary key is declared, but %s has no duplicate values (%s), so it is a "
            "candidate identifier. Bird's Step 9 uniqueness constraint (§3.3.9)."
            % (", ".join(f.columns), f.evidence),
            "Confirm and declare the key. Uniqueness in the current population is not "
            "uniqueness."
            + ("" if f.significant else " This population is too small to rely on."))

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
    for kind, label in (("inclusion", "candidate foreign keys (subset constraints)"),
                        ("inclusion-1to1", "candidate 1:1 / subtype links (weaker)"),
                        ("unique", "candidate identifiers"),
                        ("never-null", "candidate mandatory roles")):
        found = a.of_kind(kind)
        print("\n%s: %d" % (label, len(found)))
        for f in found:
            if kind.startswith("inclusion"):
                print("  %-34s -> %-24s %s"
                      % ("%s.%s" % (f.table, f.columns[0]),
                         "%s.%s" % (f.target_table, f.target_columns[0]), f.evidence))
            else:
                print("  %-34s %s" % ("%s (%s)" % (f.table, ", ".join(f.columns)), f.evidence))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
