#!/usr/bin/env python3
"""The reference interpreter against the recorded corpus: does the compiler implement P?

`corpus.py` recompiles every recorded query and reports what changed since the baseline. It
cannot say whether the baseline was right -- it accepted the self-join collapse (finding 101)
for weeks. This runs each recorded query through `conquer/reference.py`, which evaluates
Proper's semantics directly from the data, and compares the two result sets. A disagreement
is a compiler bug, a reference bug, or a deliberate departure from P that the 2026 spec ought
to name. All three are worth knowing.

The reference is a proof of concept over the 1992 core, so most recorded queries fall outside
it; the count of those is part of the result, not a thing to hide.

    reference_check.py [--arm ARM] [-v]
"""

import argparse
import collections
import json
import os
import sqlite3
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "conquer"))
sys.path.insert(0, HERE)

import corpus                      # noqa: E402
import conquer as driver           # noqa: E402
import parser as parser_mod        # noqa: E402
import sql as sql_mod              # noqa: E402
import reference as ref_mod        # noqa: E402


import re

# Known departures from P, named so that only a NEW disagreement is reported as one.
KNOWN = [
    (re.compile(r"\bDISTINCT\b"),
     "DISTINCT is lifted to the whole projection (lower.py sets block['distinct']); "
     "P's Ds applies where it is written, and at the head it removes nothing"),
]


def known_reason(text):
    for pat, why in KNOWN:
        if pat.search(text):
            return why
    return None


def canon(rows):
    out = []
    for r in rows:
        out.append(tuple(round(v, 4) if isinstance(v, float) else
                         (float(v) if isinstance(v, int) and not isinstance(v, bool) else v)
                         for v in r))
    return sorted(out, key=lambda t: tuple(str(x) for x in t))


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--arm", default="conquer")
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args(argv)

    loaded = {}
    tally = collections.Counter()
    reasons = collections.Counter()
    diffs = []
    t0 = time.time()
    for arm, db, qid, text in corpus.answers([args.arm]):
        if db not in loaded:
            model = json.load(open(os.path.join(corpus.MODELS, "%s.ccm.json" % db)))
            conn = sqlite3.connect("file:%s?mode=ro"
                                   % os.path.join(corpus.DBS, db, db + ".sqlite"), uri=True)
            lex = parser_mod.Lexicon(model)
            loaded[db] = (model, conn, lex, sql_mod.Emitter(model),
                          ref_mod.Reference(model, conn, lex))
        model, conn, lex, em, ref = loaded[db]
        try:
            _, sql, params = driver.transpile(model, text, lex, em)
            got = canon(conn.execute(sql, params).fetchall())
        except Exception as e:                                          # noqa: BLE001
            tally["compiler refused/failed"] += 1
            continue
        try:
            want = canon(ref.query(parser_mod.Parser(lex, text).parse_query()))
        except ref_mod.Unsupported as e:
            tally["outside the reference's scope"] += 1
            reasons[str(e).split(" resolves")[0][:60]] += 1
            continue
        except Exception as e:                                          # noqa: BLE001
            tally["reference crashed"] += 1
            reasons["CRASH %s: %s" % (type(e).__name__, str(e)[:50])] += 1
            continue
        if got == want:
            tally["agree"] += 1
        elif known_reason(text):
            tally["known departure from P"] += 1
            reasons["KNOWN: " + known_reason(text)[:70]] += 1
        else:
            tally["DIFFER"] += 1
            diffs.append((db, qid, text, got, want))

    n = sum(tally.values())
    print("%s arm: %d recorded queries in %.0fs\n" % (args.arm, n, time.time() - t0))
    for k, v in sorted(tally.items(), key=lambda kv: -kv[1]):
        print("   %-34s %4d" % (k, v))
    if reasons:
        print("\nwhy queries fall outside the reference's scope:")
        for k, v in reasons.most_common(12):
            print("   %3d  %s" % (v, k))
    if diffs:
        print("\nDIFFER -- the compiler and P disagree:")
        for db, qid, text, got, want in diffs:
            print("\n   %s/%s\n     %s\n     compiler  %s\n     reference %s"
                  % (db, qid, text[:120], str(got[:3])[:100], str(want[:3])[:100]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
