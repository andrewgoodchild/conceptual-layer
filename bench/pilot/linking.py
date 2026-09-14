#!/usr/bin/env python3
"""Does schema linking over the conceptual model find the tables the answer needs?

The leaderboards agree that picking the right subset of a schema is the largest single lever in
text-to-SQL, and BIRD hands us a labelled set for it for free: the gold SQL names the tables the
answer touches. So the question has an answer that needs no agent, no scoring run and no
judgement -- for each question, does `conquer/link.py`'s subset contain every table the gold
uses, and how much of the schema did it drop to do it?

Two numbers, and both matter only together:

    recall        the share of questions whose gold tables are ALL kept. A method that keeps
                  everything scores 100% and is worthless.
    kept          the share of the model's concepts it kept. A method that keeps nothing
                  scores 0% and is worthless.

Reported against the baseline of keeping the whole model, which is what every arm of the pilot
did.

    linking.py [--questions N] [--seeds N] [--hops N] [-v]
"""

import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "conquer"))

import link as link_mod               # noqa: E402

MODELS = os.path.join(ROOT, "bench/models")
MINIDEV = os.path.join(ROOT, "bench/bird/mini_dev_sqlite.json")


def gold_tables(sql: str, tables):
    """Which of the model's tables the gold SQL names. Word-boundary matching against the
    known table names, which is blunt but cannot invent a table the schema does not have."""
    low = sql.lower()
    return {t for t in tables if re.search(r"\b%s\b" % re.escape(t.lower()), low)}


def tables_of(model):
    return {t["id"]: t["name"] for t in model.get("mapping", {}).get("tables", [])}


def concept_tables(model):
    """concept id -> the tables it reads. A concept the query needs is a table the SQL needs."""
    tabs = tables_of(model)
    out = {}
    for m in model.get("mapping", {}).get("conceptMap", []):
        if m.get("table") in tabs:
            out.setdefault(m["concept"], set()).add(tabs[m["table"]])
    roles = {}
    for c in model.get("concepts", []):
        for r in c.get("roles", []):
            roles[r["id"]] = c["id"]
    for m in model.get("mapping", {}).get("roleMap", []):
        cid = roles.get(m.get("role"))
        if cid and m.get("table") in tabs:
            out.setdefault(cid, set()).add(tabs[m["table"]])
    return out


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--questions", type=int, default=0, help="stop after this many")
    p.add_argument("--seeds", type=int, default=40)
    p.add_argument("--hops", type=int, default=0)
    p.add_argument("--connect", type=int, default=2,
                   help="how far apart two seeds may be and still be joined")
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args(argv)

    if not os.path.exists(MINIDEV):
        print("no BIRD mini-dev here: run bench/fetch.sh")
        return 2
    questions = json.load(open(MINIDEV))
    linkers, models = {}, {}
    n = kept_all = recalled = 0
    kept_concepts = total_concepts = kept_tables = total_tables = 0
    misses = []
    for q in questions:
        db = q["db_id"]
        path = os.path.join(MODELS, "%s.ccm.json" % db)
        if not os.path.exists(path):
            continue
        if db not in linkers:
            models[db] = json.load(open(path))
            linkers[db] = link_mod.Linker(models[db])
        model, linker = models[db], linkers[db]
        tabs = set(tables_of(model).values())
        want = gold_tables(q["SQL"], tabs)
        if not want:
            continue
        n += 1
        keep = linker.relevant(q["question"] + " " + (q.get("evidence") or ""),
                               args.seeds, args.hops, args.connect)
        ct = concept_tables(model)
        got = set().union(*[ct.get(c, set()) for c in keep]) if keep else set()
        total_concepts += len(model["concepts"])
        kept_concepts += len(keep)
        total_tables += len(tabs)
        kept_tables += len(got)
        if want <= got:
            recalled += 1
        else:
            misses.append((db, q["question_id"], sorted(want - got)))
        if args.questions and n >= args.questions:
            break

    if not n:
        print("no questions scored: are the models built? (bench/run.sh)")
        return 2
    print("%d questions over %d databases" % (n, len(linkers)))
    print("  every gold table kept   %3.0f%%  (%d of %d)" % (100.0 * recalled / n, recalled, n))
    print("  concepts kept           %3.0f%%  (%d of %d)"
          % (100.0 * kept_concepts / total_concepts, kept_concepts, total_concepts))
    print("  tables kept             %3.0f%%  (%d of %d)"
          % (100.0 * kept_tables / total_tables, kept_tables, total_tables))
    if args.verbose:
        for db, qid, lost in misses[:20]:
            print("    missed %-24s q%-6s %s" % (db, qid, ", ".join(lost)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
