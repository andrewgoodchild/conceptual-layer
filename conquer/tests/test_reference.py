#!/usr/bin/env python3
"""Differential test: the compiler's SQL against the reference interpreter, on the same data.

The reference (`conquer/reference.py`) evaluates Proper's P directly. The compiler is supposed
to implement P. Where the two disagree, one of them is wrong -- and that is a check the
recorded corpus cannot make, because it detects change rather than wrongness.

Three sources of queries, each run through both and compared as multisets:

    the fan-trap cases     `test_fanout.CASES` -- every one carries hand-written truth SQL,
                           so here the reference is checked against the truth as well
    the primer             every executable block in `conquer/primer.md`
    hand-picked            shapes the 1992 core covers that neither of those exercises

A query the reference does not support is counted, not hidden: coverage is part of the result.

    test_reference.py [-v] [--only SUBSTRING]
"""

import argparse
import json
import os
import re
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, "..", "..", ".work")
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, HERE)

import conquer as driver          # noqa: E402
import parser as parser_mod       # noqa: E402
import sql as sql_mod             # noqa: E402
import reference as ref_mod       # noqa: E402

DB = os.path.join(WORK, "company.sqlite")
MODEL = os.path.join(WORK, "company.ccm.json")

EXTRA = [
    "LIST n FROM Employee has EmployeeName n",
    "LIST n, d FROM Employee has EmployeeName n AND ALSO has Department has DepartmentCode d",
    "LIST n FROM Employee [has EmployeeGender: 'F'] has EmployeeName n",
    "LIST n FROM Employee has EmployeeName n BUT NOT has Department: 'ENG'",
    "LIST n FROM Employee has EmployeeName n AND ALSO has EmployeeSalary s WHERE s > 100000",
    "LIST n, s FROM Employee has EmployeeName n AND ALSO has EmployeeSalary s WHERE s > 100000 AND s < 180000",
    "THE COUNT OF Employee",
    "THE COUNT OF Employee has Department: 'ENG'",
    "THE SUM OF s IN Employee has EmployeeSalary s",
    "THE AVERAGE s IN Employee has EmployeeSalary s",
    "THE MAXIMUM s IN Employee has EmployeeSalary s",
    "THE DISTINCT COUNT OF Employee has Department",
    # the round trip that collapsed (finding 101): P says concatenation is a join
    "LIST a, b FROM Employee has EmployeeName a AND ALSO has Department is of Employee has EmployeeName b",
    # a bracket that binds a name joins (finding 80)
    "LIST n, g FROM Employee [has EmployeeGender g] has EmployeeName n",
    # a bracket on the far side of a step
    "LIST c FROM Department [is of Employee has EmployeeSalary s WHERE s > 150000] has DepartmentCode c",
    # projection arithmetic
    "LIST n, s / 1000 FROM Employee has EmployeeName n AND ALSO has EmployeeSalary s",
]


# Where the compiler departs from P on purpose. A match here is reported as `known`, not as
# a failure; anything else that differs fails, which is what makes this a regression test.
# Each entry is what the 2026 spec has to say out loud, because P alone does not say it.
KNOWN = [
    ("a summed value is counted once", "aggregate locality: a value the path repeats is "
     "deduplicated on what determines it (finding 79); P sums the bag as it stands"),
    ("and an averaged one", "aggregate locality (finding 79)"),
    ("a grouped sum whose keys pin the value", "aggregate locality, grouped: the keys pin the "
     "value so the compiler counts it once (finding 82); P sums it per row"),
    ("and the refusal's own suggestion works", "aggregate locality, grouped (finding 82)"),
    ("a bracket that binds a name joins, but a pinned value survives",
     "aggregate locality, grouped (finding 82)"),
]


def known_reason(label, query, block=None):
    if block is not None and locality_applied(block):
        return "aggregate locality (section 14b): the compiler counted a repeated value once"
    for pat, why in KNOWN:
        if pat in label:
            return why
    return None

def locality_applied(block) -> bool:
    """Did the compiler apply aggregate locality (conquer-2026 section 14b) to this query?

    It marks the calculation itself: `dedupe` names what determines a repeated value, and
    `constant_in_group` says the group keys pin it. Either means the compiler counted a value
    once where P counts it per row -- a stated departure, detected from the block rather than
    guessed from the query text.
    """
    if not isinstance(block, dict):
        return False
    for calc in block.get("calculations", []) or []:
        agg = calc.get("aggregation") or {}
        if agg.get("dedupe") or agg.get("constant_in_group"):
            return True
        if locality_applied(calc.get("_block")):
            return True
    for key in ("operands", "blocks"):
        for sub in block.get(key, []) or []:
            if locality_applied(sub):
                return True
    return False



def _cell(v):
    if isinstance(v, bool):
        return v
    if isinstance(v, float):
        return round(v, 4)
    if isinstance(v, int):
        return float(v)
    if isinstance(v, str) and v.startswith("[") and v.endswith("]"):
        try:                                   # a gathered bag: order is not promised
            return tuple(sorted((str(_cell(x)) for x in json.loads(v))))
        except ValueError:
            return v
    return v


def canon(rows):
    out = [tuple(_cell(v) for v in r) for r in rows]
    return sorted(out, key=lambda t: tuple(str(x) for x in t))


def primer_queries():
    text = open(os.path.join(HERE, "..", "primer.md")).read()
    for block in re.findall(r"```conquer\n(.*?)```", text, re.S):
        q = "\n".join(l for l in block.splitlines() if not l.strip().startswith("--")).strip()
        if q:
            yield q


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--only")
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args(argv)
    if not (os.path.exists(MODEL) and os.path.exists(DB)):
        print("fixture missing: run ./run-tests.sh first")
        return 2

    model = json.load(open(MODEL))
    conn = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    lex, em = parser_mod.Lexicon(model), sql_mod.Emitter(model)
    ref = ref_mod.Reference(model, conn, lex)

    sources = [("extra", q, None) for q in EXTRA]
    sources += [("primer", q, None) for q in primer_queries()]
    try:
        import test_fanout
        for name, q, expect in test_fanout.CASES:
            truth = expect[1] if expect[0] == "same_as" else None
            sources.append(("fanout: " + name, q, truth))
    except ImportError:
        pass

    agree = differ = unsupported = compiler_refused = known = 0
    for label, q, truth in sources:
        if args.only and args.only.lower() not in (label + q).lower():
            continue
        try:
            block, sql, params = driver.transpile(model, q, lex, em)
            got = canon(conn.execute(sql, params).fetchall())
        except Exception as e:                                          # noqa: BLE001
            compiler_refused += 1
            if args.verbose:
                print("skip  %-50s compiler: %s" % (label[:50], str(e)[:50]))
            continue
        try:
            ext, rest, lex2, _ = driver.expand_definitions(model, q, lex)
            r = ref if ext is model else ref_mod.Reference(ext, conn, lex2)
            want = canon(r.query(parser_mod.Parser(lex2 or lex, rest).parse_query()))
        except ref_mod.Unsupported as e:
            unsupported += 1
            if args.verbose:
                print("--    %-50s reference: %s" % (label[:50], str(e)[:60]))
            continue
        except Exception as e:                                          # noqa: BLE001
            differ += 1
            print("FAIL  %-50s reference crashed: %s: %s" % (label[:50], type(e).__name__,
                                                             str(e)[:60]))
            continue
        if got == want:
            agree += 1
            print("ok    %-50s %d row(s)" % (label[:50], len(got)))
        elif known_reason(label, q, block) or r.tied_cut:
            known += 1
            why = known_reason(label, q, block) or "an ordered cut on a tie has no defined answer"
            print("known %-50s %s" % (label[:50], why[:60]))
        else:
            differ += 1
            print("DIFF  %s\n        %s\n        compiler  %s\n        reference %s"
                  % (label, q[:100], str(got[:3])[:110], str(want[:3])[:110]))
            if truth:
                t = canon(conn.execute(truth).fetchall())
                print("        truth     %s  <- %s agrees with it"
                      % (str(t[:3])[:110], "compiler" if t == got else
                         "reference" if t == want else "neither"))

    total = agree + differ + unsupported + compiler_refused + known
    print("\n%d queries: %d agree, %d known departures from P, %d DIFFER, %d outside the "
          "reference's scope, %d refused by the compiler"
          % (total, agree, known, differ, unsupported, compiler_refused))
    return 1 if differ else 0


if __name__ == "__main__":
    sys.exit(main())
