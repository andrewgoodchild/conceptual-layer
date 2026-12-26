#!/usr/bin/env python3
"""The comparison PLAN.md fixed in advance. `--self-test` runs it on made-up outcomes.

A check drops a question when it says asking is pointless. The check under test drops one whose
readings all return the same rows; the control drops one its writer called settled by the wording.
"""
import collections, json, os, random, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build                                                            # noqa: E402

RESAMPLES, SEED = 10000, 20261227
LEAST_WASTE, MOST_USEFUL = 30, 10           # the rule: per cent of each group dropped


def shares(rows):
    """Per cent of wasted and of useful questions dropped, from (group, db, dropped)."""
    out = []
    for g in ("wasted", "useful"):
        mine = [d for group, _, d in rows if group == g]
        out.append(100 * sum(mine) / len(mine) if mine else 0.0)
    return out


def judge(name, rows):
    """Print one check's shares and whether it passes. The interval resamples whole databases."""
    wasted, useful = shares(rows)
    by_db = collections.defaultdict(list)
    for r in rows:
        by_db[r[1]].append(r)
    rng, dbs, draws = random.Random(SEED), sorted(by_db), []
    for _ in range(RESAMPLES):
        w, u = shares([r for _ in dbs for r in by_db[rng.choice(dbs)]])
        draws.append(w - u)
    draws.sort()
    low, high = draws[int(.025 * RESAMPLES)], draws[int(.975 * RESAMPLES)]
    passed = wasted >= LEAST_WASTE and useful <= MOST_USEFUL and low > 0
    print("%-22s drops %4.1f%% of wasted, %4.1f%% of useful: %+5.1f points, 95%% [%+.1f, %+.1f]  %s" % (
        name, wasted, useful, wasted - useful, low, high, "PASS" if passed else "fail"))
    return passed, wasted, useful, low, high


def report(known, outcomes):
    first = outcomes["first"]
    asked = {c: k for c, k in known.items() if k[0] != "unrecorded"}
    get = lambda c: first.get(c, {"outcome": "untested", "settled": False})
    for g in ("wasted", "useful"):
        n = collections.Counter(get(c)["outcome"] for c, k in asked.items() if k[0] == g)
        print("%-7s %3d questions: %s" % (g, sum(n.values()), dict(n.most_common())))
    rows = lambda drop, keep=lambda k: True: [(k[0], k[1], drop(get(c))) for c, k in asked.items() if keep(k)]
    same = lambda o: o["outcome"] == "same"
    result = {"primary": judge("same rows (primary)", rows(same)),
              "control": judge("settled (control)", rows(lambda o: bool(o["settled"])))}
    judge("same or empty", rows(lambda o: o["outcome"] in ("same", "empty")))
    judge("same rows and settled", rows(lambda o: same(o) and bool(o["settled"])))
    for arm in build.clarify.ARMS:
        judge("same rows, %s asked" % arm, rows(same, lambda k: k[2] == arm))
    both = [c for c in outcomes.get("second", {}) if c in first]
    if both:
        agree = lambda f: 100 * sum(f(first[c]) == f(outcomes["second"][c]) for c in both) / len(both)
        print("two writers, %d questions: agree on `same` %.0f%%, on `settled` %.0f%%" % (
            len(both), agree(same), agree(lambda o: bool(o["settled"]))))
    print("verdict:", "build the check" if result["primary"][0] and not result["control"][0] else
          "say it in the brief, no tool" if result["control"][0] else "drop the idea")
    return result


def self_test():
    """Four databases, ten wasted and ten useful questions in each, worked by hand."""
    known, first = {}, {}
    for db in "wxyz":
        for i in range(20):
            c, group = "%s%d" % (db, i), "wasted" if i < 10 else "useful"
            known[c] = group, db, "ddl" if i % 2 else "layer", "", {}
            # 4 of 10 wasted return the same rows, 1 of 10 useful; the writer calls every tenth settled
            first[c] = {"outcome": "same" if i < 4 or i == 10 else "differ", "settled": i % 10 == 9}
    known["n"] = "unrecorded", "w", "ddl", "", {}
    result = report(known, {"first": first, "second": {"w0": first["w0"]}})
    assert result["primary"] == (True, 40.0, 10.0, 30.0, 30.0), result
    assert result["control"][:3] == (False, 10.0, 10.0), result
    first["w11"]["outcome"] = "same"                                    # 5 of 40 useful: over the line
    assert not report(known, {"first": first})["primary"][0]
    print("self-test passed")


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        self_test()
    else:
        report(build.known(), json.load(open(os.path.join(build.WORK, "outcomes.json"))))
