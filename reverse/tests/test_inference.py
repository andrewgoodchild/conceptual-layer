#!/usr/bin/env python3
"""How good are the inferred keys? Take a schema that declares them, hide them, ask again.

Rule 9b guesses a primary key where the catalogue declares none, and rule 9 guesses a foreign
key from column names. Both are guesses, and until now the only evidence they worked was that
more tables derived. More tables is not better tables: a wrong identifier is a wrong identity
in every query that walks it, and a wrong foreign key is a join that silently answers the
wrong question.

So this measures. A database that *does* declare its keys is a labelled set: strip the
declarations out of the catalogue, run the inference against the data alone, and compare what
comes back with what was there. That gives precision and recall for both, which is what the
literature reports -- Jiang & Naumann's HoPF (JIIS 54:439-461, 2020) retrieves 88% of primary
keys and 91% of foreign keys, and is the bar to aim at.

Recall says how many tables stop being blocked. **Precision is the one that matters**, because
a missing key costs a table and a wrong key costs every answer drawn through it.

    test_inference.py [-v]                    the fixture, with thresholds asserted
    test_inference.py --db X.sqlite [...]     measured against real schemas
"""

import argparse
import copy
import os
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))

import catalog as catalog_mod      # noqa: E402
import derive as derive_mod        # noqa: E402
import population as pop           # noqa: E402

# What the fixture must reach. Set from measured behaviour, and meant to be raised: they are
# a ratchet against regression, not a target.
WANT = {"pk_recall": 0.90, "pk_precision": 1.0, "fk_recall": 0.90, "fk_precision": 1.0}


def stripped(cat):
    """The same catalogue with every declared key and foreign key removed -- what reverse
    engineering sees on the half of Spider 2.0's tables that declare nothing."""
    out = copy.deepcopy(cat)
    for t in out.tables:
        t.primary_key, t.uniques, t.foreign_keys = [], [], []
    return out


def truth(cat):
    """(primary keys, foreign keys) as the catalogue declares them, case-folded."""
    pks, fks = {}, set()
    for t in cat.tables:
        if t.is_view:
            continue
        if t.primary_key:
            pks[t.name.casefold()] = tuple(c.casefold() for c in t.primary_key)
        for fk in t.foreign_keys:
            fks.add((t.name.casefold(), tuple(c.casefold() for c in fk.columns),
                     fk.ref_table.casefold()))
    return pks, fks


def infer(conn, cat):
    """What the two rules propose, given no declarations at all."""
    blind = stripped(cat)
    # the order the rules need rather than the order they were written in: keys, then the
    # references that point at them, then the names that agree with neither
    analysis = pop.analyse_keys(conn, blind)
    keys = pop.apply_keys(analysis, blind, conn=conn)
    analysis = pop.analyse(conn, blind)
    pop.apply_references(analysis, blind)
    deriver = derive_mod.Deriver(blind, infer_undeclared_fks=True)
    deriver.infer_foreign_keys()
    pks = {t.casefold(): tuple(c.casefold() for c in cols) for t, cols, _ in keys}
    fks = set()
    for t in blind.tables:
        for fk in t.foreign_keys:
            fks.add((t.name.casefold(), tuple(c.casefold() for c in fk.columns),
                     fk.ref_table.casefold()))
    return pks, fks


def measure(path):
    """(counts, notes) for one database."""
    cat = catalog_mod.from_sqlite(path)
    conn = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
    conn.text_factory = lambda b: b.decode("utf-8", "replace")
    try:
        want_pk, want_fk = truth(cat)
        got_pk, got_fk = infer(conn, cat)
    finally:
        conn.close()
    # A table the catalogue never keyed cannot be scored either way: it has no answer.
    scored_pk = {t: k for t, k in got_pk.items() if t in want_pk}
    # as sets: the order of a composite key's columns does not change which rows it
    # identifies, and neither the catalogue nor the search has an opinion worth scoring
    right_pk = {t for t, k in scored_pk.items() if set(k) == set(want_pk[t])}
    wrong_pk = [(t, scored_pk[t], want_pk[t]) for t in scored_pk if t not in right_pk]
    missed_pk = sorted(t for t in want_pk if t not in got_pk)
    right_fk = got_fk & want_fk
    # A schema that declares no foreign key at all is not a labelled set for them: every
    # proposal is unscoreable rather than wrong, and counting them as wrong said
    # `deliveries.driver_id -> drivers` was a false positive.
    #
    # Within a schema that does declare them, a proposal is only *contradicted* when the
    # schema declares a different target for the same columns. Where it declares nothing for
    # those columns the proposal may well be a real reference the schema never wrote down --
    # `match_games.winningteamid -> teams` is not a mistake, it is an omission in
    # BowlingLeague. Counting those as wrong understates precision, so they are counted
    # apart, and precision over the contradicted ones is the number to trust.
    declared_for = {(f[0], f[1]) for f in want_fk}
    scored_fk = {f for f in got_fk if (f[0], f[1]) in declared_for} if want_fk else set()
    wrong_fk = sorted(scored_fk - want_fk)
    undeclared_fk = sorted({f for f in got_fk if f[2] in want_pk} - scored_fk - want_fk) \
        if want_fk else []
    missed_fk = sorted(want_fk - got_fk)
    return {
        "tables": len([t for t in cat.tables if not t.is_view]),
        "pk_declared": len(want_pk), "pk_found": len(scored_pk), "pk_right": len(right_pk),
        "fk_declared": len(want_fk), "fk_found": len(scored_fk), "fk_right": len(right_fk),
        "fk_undeclared": len(undeclared_fk),
    }, (wrong_pk, wrong_fk, missed_pk, missed_fk, undeclared_fk)


def rates(c):
    def div(a, b):
        return a / b if b else 1.0
    return (div(c["pk_right"], c["pk_declared"]), div(c["pk_right"], c["pk_found"]),
            div(c["fk_right"], c["fk_declared"]), div(c["fk_right"], c["fk_found"]))


FIXTURE = """
CREATE TABLE artist   (artist_id INTEGER PRIMARY KEY, name TEXT NOT NULL, country TEXT);
CREATE TABLE album    (album_id INTEGER PRIMARY KEY, title TEXT NOT NULL,
                       artist_id INTEGER NOT NULL REFERENCES artist(artist_id),
                       label TEXT, released TEXT);
CREATE TABLE track    (track_id INTEGER PRIMARY KEY, title TEXT NOT NULL,
                       album_id INTEGER NOT NULL REFERENCES album(album_id),
                       seconds INTEGER NOT NULL);
CREATE TABLE venue    (venue_id INTEGER PRIMARY KEY, venue_name TEXT NOT NULL, city TEXT);
-- an association: neither column identifies a row, both together do
CREATE TABLE gig      (artist_id INTEGER NOT NULL REFERENCES artist(artist_id),
                       venue_id INTEGER NOT NULL REFERENCES venue(venue_id),
                       PRIMARY KEY (artist_id, venue_id));
-- a natural key that names nothing else in the schema
CREATE TABLE pressing (catalogue_no TEXT PRIMARY KEY,
                       album_id INTEGER NOT NULL REFERENCES album(album_id), plant TEXT);
-- an event log: no identity of its own, and nothing should invent one
CREATE TABLE play     (album_id INTEGER NOT NULL REFERENCES album(album_id),
                       station TEXT NOT NULL, played_on TEXT NOT NULL);
"""


def build(path):
    conn = sqlite3.connect(path)
    conn.executescript(FIXTURE)
    conn.executemany("INSERT INTO artist VALUES (?,?,?)",
                     [(i, "artist %d" % i, "AU" if i % 3 else "NZ") for i in range(1, 81)])
    conn.executemany("INSERT INTO album VALUES (?,?,?,?,?)",
                     [(i, "album %d" % i, 1 + (i * 7) % 80, "label %d" % (i % 6),
                       "19%02d-01-01" % (60 + i % 40)) for i in range(1, 161)])
    conn.executemany("INSERT INTO track VALUES (?,?,?,?)",
                     [(i, "track %d" % i, 1 + (i * 13) % 160, 120 + i % 300)
                      for i in range(1, 401)])
    conn.executemany("INSERT INTO venue VALUES (?,?,?)",
                     [(i, "venue %d" % i, "city %d" % (i % 7)) for i in range(1, 91)])
    conn.executemany("INSERT INTO gig VALUES (?,?)",
                     sorted({(1 + (i * 11) % 80, 1 + (i * 17) % 90) for i in range(300)}))
    conn.executemany("INSERT INTO pressing VALUES (?,?,?)",
                     [("CAT-%04d" % i, 1 + (i * 3) % 160, "plant %d" % (i % 4))
                      for i in range(1, 121)])
    conn.executemany("INSERT INTO play VALUES (?,?,?)",
                     [(1 + (i * 19) % 160, "station %d" % (i % 11), "2026-01-%02d" % (i % 28 + 1))
                      for i in range(1, 241)])
    conn.commit()
    conn.close()


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--db", nargs="*", help="measure against real databases instead")
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args(argv)

    if args.db:
        print("%-26s %7s %-18s %-18s" % ("database", "tables", "primary keys", "foreign keys"))
        totals = {k: 0 for k in ("pk_declared", "pk_found", "pk_right", "fk_declared",
                                 "fk_found", "fk_right", "fk_undeclared", "tables")}
        for path in args.db:
            try:
                counts, (wrong_pk, wrong_fk, missed_pk, missed_fk, extra_fk) = measure(path)
            except sqlite3.Error as e:
                print("%-26s %s" % (os.path.basename(path)[:26], e))
                continue
            for k in totals:
                totals[k] += counts[k]
            pr, pp, fr, fp = rates(counts)
            print("%-26s %7d  R %3.0f%% P %3.0f%%     R %3.0f%% P %3.0f%%"
                  % (os.path.basename(path)[:-7][:26], counts["tables"],
                     100 * pr, 100 * pp, 100 * fr, 100 * fp))
            if args.verbose:
                for t, got, want in wrong_pk:
                    print("      wrong key   %-22s proposed %s, declared %s" % (t, got, want))
                for f in wrong_fk[:4]:
                    print("      wrong ref   %s.%s -> %s" % (f[0], ",".join(f[1]), f[2]))
                for t in missed_pk[:6]:
                    print("      no key for  %s" % t)
                for f in missed_fk[:4]:
                    print("      missed ref  %s.%s -> %s" % (f[0], ",".join(f[1]), f[2]))
                for f in extra_fk[:4]:
                    print("      extra ref   %s.%s -> %s  (schema declares none here)"
                          % (f[0], ",".join(f[1]), f[2]))
        pr, pp, fr, fp = rates(totals)
        print("\n%d tables: primary keys recall %.0f%% precision %.0f%% (%d of %d declared); "
              "foreign keys recall %.0f%% precision %.0f%% (%d of %d), and %d more onto a "
              "column the schema declares nothing for"
              % (totals["tables"], 100 * pr, 100 * pp, totals["pk_right"],
                 totals["pk_declared"], 100 * fr, 100 * fp, totals["fk_right"],
                 totals["fk_declared"], totals["fk_undeclared"]))
        return 0

    path = os.path.join(HERE, ".inference.sqlite")
    if os.path.exists(path):
        os.remove(path)
    build(path)
    try:
        counts, (wrong_pk, wrong_fk, missed_pk, missed_fk, extra_fk) = measure(path)
        pr, pp, fr, fp = rates(counts)
        got = {"pk_recall": pr, "pk_precision": pp, "fk_recall": fr, "fk_precision": fp}
        passed = failed = 0
        for name, floor in sorted(WANT.items()):
            ok = got[name] >= floor
            passed += ok
            failed += not ok
            print("%s  %-14s %3.0f%%  (floor %.0f%%)"
                  % ("ok   " if ok else "FAIL ", name, 100 * got[name], 100 * floor))
        for t, g, w in wrong_pk:
            print("      wrong key on %s: proposed %s, declared %s" % (t, g, w))
        for f in wrong_fk:
            print("      wrong reference %s.%s -> %s" % (f[0], ",".join(f[1]), f[2]))
        print("\n%d passed, %d failed, %d total" % (passed, failed, passed + failed))
        return 1 if failed else 0
    finally:
        if os.path.exists(path):
            os.remove(path)


if __name__ == "__main__":
    sys.exit(main())
