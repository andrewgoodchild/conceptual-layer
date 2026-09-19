#!/usr/bin/env python3
"""Score answers against LiveSQLBench-Base-Lite-SQLite's ground truth.

The tier that needs no server: 18 databases shipped as `.sqlite` files, 180 SELECT tasks,
solution SQL rewritten for SQLite, ground truth by email. Execution accuracy as BIRD defines
it -- the answer is right when its result set equals the gold's.

**Through the system's sqlite3 binary, not Python's.** Python 3.10 bundles SQLite 3.35.5,
which predates the JSON operators (3.38) and right joins (3.39); 41 of the 180 golds use one
or the other and cannot run through it at all (finding 142). Both sides go through the same
binary so a difference is never the engine.

    score_sqlite.py --arm DIR [--db NAME] [-v]

`DIR` holds one `<database>/answers.json` per database, the same shape the pilot writes.
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
DBS = os.path.join(DATA, "sqlite_tier")
SQLITE = os.environ.get("SQLITE3", "/usr/local/opt/sqlite/bin/sqlite3")
TIMEOUT = 120


def rows(db, sql):
    """The gold's or a candidate's result set, as a sorted multiset of row tuples."""
    path = os.path.join(DBS, "%s_template.sqlite" % db)
    try:
        r = subprocess.run([SQLITE, "-readonly", "-separator", "\x1f", path, sql],
                           capture_output=True, text=True, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        return "timeout"
    if r.returncode != 0:
        return "sqlite: %s" % r.stderr.strip().split("\n")[0][:80]
    return sorted(line.split("\x1f") for line in r.stdout.splitlines())


def gold_sql(entry):
    s = entry.get("sol_sql")
    if isinstance(s, list):
        s = s[0] if s else None
    return s


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--arm", required=True, help="directory of <database>/answers.json")
    p.add_argument("--db")
    p.add_argument("--sql", action="store_true", help="answers are SQL, not ConQuer")
    p.add_argument("--model-dir", default=os.path.join(HERE, "work", "models-sqlite-tier"))
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args(argv)

    gt = {r["instance_id"]: r for r in
          (json.loads(l) for l in open(os.path.join(DATA,
                                                    "livesqlbench_base_lite_sqlite_gt.jsonl")))}
    qs = {q["instance_id"]: q for q in
          (json.loads(l) for l in open(os.path.join(DATA, "livesqlbench_data_sqlite.jsonl")))}

    if not args.sql:
        sys.path.insert(0, os.path.join(HERE, "..", "..", "conquer"))
    counts = {"ok": 0, "wrong": 0, "failed": 0, "not_answered": 0, "no_gold": 0}
    misses = []
    for db in sorted(os.listdir(args.arm)):
        if args.db and db != args.db:
            continue
        path = os.path.join(args.arm, db, "answers.json")
        if not os.path.exists(path):
            continue
        model = None
        if not args.sql:
            mp = os.path.join(args.model_dir, "%s.ccm.json" % db)
            if os.path.exists(mp):
                model = json.load(open(mp))
        for a in json.load(open(path)):
            q = qs.get(a["question_id"])
            entry = gt.get(a["question_id"])
            if not q or not entry or not gold_sql(entry):
                counts["no_gold"] += 1
                continue
            if not a.get("answer"):
                counts["not_answered"] += 1
                continue
            if args.sql:
                sql = a["answer"]
            else:
                import conquer as driver
                try:
                    _, sql, params = driver.transpile(model, a["answer"])
                    for v in params:                    # the CLI takes no parameters
                        sql = sql.replace("?", repr(v) if isinstance(v, str) else str(v), 1)
                except Exception as e:                                        # noqa: BLE001
                    counts["failed"] += 1
                    misses.append((db, a["question_id"], "refused: %s" % str(e)[:60]))
                    continue
            got, want = rows(db, sql), rows(db, gold_sql(entry))
            if isinstance(got, str) or isinstance(want, str):
                counts["failed"] += 1
                misses.append((db, a["question_id"], str(got if isinstance(got, str) else want)))
            elif got == want:
                counts["ok"] += 1
            else:
                counts["wrong"] += 1
                misses.append((db, a["question_id"], "%d rows, gold %d" % (len(got), len(want))))
    n = sum(counts.values()) - counts["no_gold"]
    print("%-12s %s" % (os.path.basename(args.arm.rstrip("/")), counts))
    if n:
        print("execution accuracy: %d of %d = %.0f%%" % (counts["ok"], n, 100.0 * counts["ok"] / n))
    if args.verbose:
        for m in misses[:30]:
            print("   %-16s %-28s %s" % m)
    return 0


if __name__ == "__main__":
    sys.exit(main())
