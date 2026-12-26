#!/usr/bin/env python3
"""The comparisons PLAN.md fixed in advance. `--self-test` runs them on made-up answers.

A hit is a critical label that some question of the arm settles, by both judges, counted once
however many questions settle it. Both arms spend the same number of questions, so hits compare
directly, and a question spent on a clear item or on nothing recorded is a question lost. The
interval resamples whole databases, because one agent's budget is shared across a database.
"""
import collections, json, os, random, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build                                                            # noqa: E402

RESAMPLES, SEED = 10000, 20261226


def agreed(a, b):
    """The label both judges name for a question, or None."""
    return a if a is not None and a == b else None


def score(key, asked, one, two):
    """{arm: {db: Counter}} over the asked questions, and the set of labels each arm hit."""
    items = {k["item"]: k for k in key}
    out = {arm: collections.defaultdict(collections.Counter) for arm in build.ARMS}
    hit = {arm: set() for arm in build.ARMS}
    for cid, arm, item, _ in asked:
        k = items.get(item)
        if k is None:
            continue
        c = out[arm][k["db"]]
        c["asked"] += 1
        if k["shown"] == "clear":
            c["on clear"] += 1
            continue
        n = agreed(one.get(cid), two.get(cid))
        if n is None or not 1 <= n <= len(k["critical"]) + len(k["minor"]):
            c["nothing recorded"] += 1
        elif (item, n) in hit[arm]:
            c["repeated"] += 1
        else:
            hit[arm].add((item, n))
            c["hit" if n <= len(k["critical"]) else "minor"] += 1
    return out, hit


def interval(per_db):
    rng, dbs = random.Random(SEED), sorted(per_db)
    draws = sorted(sum(per_db[rng.choice(dbs)] for _ in dbs) for _ in range(RESAMPLES))
    return draws[int(.025 * RESAMPLES)], draws[int(.975 * RESAMPLES)]


def kappa(pairs):
    n = len(pairs)
    same = sum(a == b for a, b in pairs) / n
    left, right = (collections.Counter(p[i] for p in pairs) for i in (0, 1))
    chance = sum(left[v] * right[v] for v in left) / n / n
    return same, (same - chance) / (1 - chance) if chance < 1 else 1.0


def report(key, asked, one, two):
    out, hit = score(key, asked, one, two)
    dbs = sorted({k["db"] for k in key})
    budget = build.BUDGET * len(dbs)
    kinds = {(k["item"], n + 1): x["type"] for k in key if k["shown"] == "ambiguous"
             for n, x in enumerate(k["critical"])}
    for arm in build.ARMS:
        t = sum((out[arm][db] for db in dbs), collections.Counter())
        print("%-6s asked %3d  hits %3d (%.1f%% of the budget)  minor %d  nothing recorded %d  "
              "repeated %d  on clear items %d" % (arm, t["asked"], t["hit"], 100 * t["hit"] / budget,
                                                t["minor"], t["nothing recorded"], t["repeated"],
                                                t["on clear"]))
    result = {}
    for name, value in (("hits (primary)", lambda c: c["hit"]),
                        ("hits and minor", lambda c: c["hit"] + c["minor"]),
                        ("spent on clear items", lambda c: c["on clear"])):
        d = {db: value(out["layer"][db]) - value(out["ddl"][db]) for db in dbs}
        low, high = (100 * x / budget for x in interval(d))
        point = 100 * sum(d.values()) / budget
        result[name] = point, low, high
        print("%-21s layer minus ddl %+5.1f points of the budget, 95%% [%+.1f, %+.1f], "
              "databases %d up %d down" % (name, point, low, high, sum(v > 0 for v in d.values()),
                                           sum(v < 0 for v in d.values())))
    for kind, n in collections.Counter(kinds.values()).most_common():
        print("  %-28s of %3d labels: ddl %3d, layer %3d" % (
            kind, n, *(sum(kinds.get(h) == kind for h in hit[arm]) for arm in build.ARMS)))
    pairs = [(one.get(c), two.get(c)) for c, _, item, _ in asked
             if any(k["item"] == item and k["shown"] == "ambiguous" for k in key)]
    if pairs:
        print("judges agree on %.0f%% of %d questions, kappa %.2f" % (
            100 * kappa(pairs)[0], len(pairs), kappa(pairs)[1]))
    point, low, high = result["hits (primary)"]
    shown = abs(point) >= 10 and (low > 0 or high < 0)
    print("verdict: %s" % ("a difference" if shown else "no difference shown"))
    return result, out


def self_test():
    """Two databases' worth of known answers: every number below is worked by hand."""
    label = {"type": "t", "term": "", "sql_snippet": ""}
    key = [{"item": "%s-%d" % (db, i), "db": db, "shown": "ambiguous" if i < 2 else "clear",
            "critical": [label, label], "minor": [label]} for db in "xy" for i in range(3)]
    asked, one, two = [], {}, {}

    def ask(arm, item, a, b):
        cid = "c%d" % len(asked)
        asked.append((cid, arm, item, {}))
        one[cid], two[cid] = a, b
    for db in "xy":
        ask("layer", db + "-0", 1, 1), ask("layer", db + "-0", 2, 2)       # two hits
        ask("layer", db + "-0", 2, 2), ask("layer", db + "-1", 3, 3)       # repeated, minor
        ask("ddl", db + "-0", 1, 2), ask("ddl", db + "-1", 1, 1)           # judges split; one hit
        ask("ddl", db + "-2", 1, 1), ask("ddl", db + "-1", None, None)     # clear item; nothing
    build.BUDGET = 4
    result, out = report(key, asked, one, two)
    assert result["hits (primary)"] == (25.0, 25.0, 25.0), result          # 2-1 of 4, both
    assert result["hits and minor"][0] == 50.0 and result["spent on clear items"][0] == -25.0
    assert out["layer"]["x"] == {"asked": 4, "hit": 2, "repeated": 1, "minor": 1}
    assert out["ddl"]["y"] == {"asked": 4, "hit": 1, "nothing recorded": 2, "on clear": 1}
    print("self-test passed")


def main():
    if "--self-test" in sys.argv:
        return self_test()
    key = json.load(open(os.path.join(build.DATA, "key.json")))
    readers = {}
    for r in "ab":
        readers[r] = {v["id"]: v.get("settles") for part in range(build.JUDGES) for v in json.load(
            open(os.path.join(build.WORK, "judges", "j%d%s" % (part + 1, r), "verdicts.json")))}
    result, out = report(key, build.asked(), readers["a"], readers["b"])
    for name, r in (("judge a alone", "a"), ("judge b alone", "b")):
        o, _ = score(key, build.asked(), readers[r], readers[r])
        print("%s: hits ddl %d, layer %d" % (name, *(sum(c["hit"] for c in o[a].values())
                                                   for a in build.ARMS)))
    json.dump({"result": result, "per_db": out}, open(os.path.join(HERE, "results.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
