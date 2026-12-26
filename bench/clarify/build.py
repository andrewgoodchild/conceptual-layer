#!/usr/bin/env python3
"""The clarification round's material. PLAN.md says what is compared and why.

    build.py fetch            BIRD-Interact-lite's questions and labels, at a pinned revision
    build.py models           a model and its served description per database, build_model's flags
    build.py sample           which questions are shown clear and which ambiguous -> data/key.json
    build.py arms DIR         a directory per (arm, database) under DIR, outside the repository,
                              named so that neither the arm nor the round can be read off it
    build.py collect DIR      copy what the agents asked back to work/, and check its form
    build.py judge DIR        the judges' files: both arms' questions pooled, shuffled, unlabelled
    build.py verdicts DIR     copy the judges' verdicts back to work/judges/, and check their form
"""
import collections, concurrent.futures, hashlib, json, os, random, shutil, subprocess, sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DATA, WORK = os.path.join(HERE, "data"), os.path.join(HERE, "work")
TIER = os.path.join(ROOT, "bench/livesql/data/sqlite_tier")
CLEAR = os.path.join(ROOT, "bench/livesql/data/livesqlbench_data_sqlite.jsonl")
LABELS = os.path.join(DATA, "bird_interact_lite.jsonl")
URL = ("https://huggingface.co/datasets/birdsql/bird-interact-lite/resolve/"
       "f7881a9c2b9630cc4fc13b0c39279740b0a2fd87/bird_interact_data.jsonl")
SEED, PER_DB, AMBIGUOUS, BUDGET = 20261226, 10, 5, 10
ARMS = ("ddl", "layer")
FLAGS = ["--infer-domains", "--infer-enforced", "--infer-partitions", "--merge-domains",
         "--profile", "--expand-names", "--infer-identifiers", "--infer-json"]

README = """# Which questions need asking about?

You are the analyst for one SQLite database. Colleagues have sent the {n} questions in
`questions.json`. Before anyone writes SQL, you may put clarifying questions to the people who
sent them. Some of the questions are already clear, given what is in this directory. Others can
be read in more than one way, and the readings would return different results.

**You have exactly {budget} clarifying questions to spend across all {n}.** Spend them where the
answer is most likely to change the result: several on one question and none on another is fine.
Do not spend one on something the material here already settles. Each asks about one thing; one
that bundles two counts as its first.

What you have, all in this directory:

- `questions.json`: the questions, `item` and `question`.
- `knowledge.md`: the business's definitions for this database.
- {material}
- `./try "SELECT ..."`: runs a statement read-only on the database and shows the first rows.

Work only from this directory. Do not open anything outside it, do not search the web, do not
start other agents, and keep any scratch file inside it.

Write `asks.json`, exactly {budget} entries:

    [{{"item": "...", "about": "the words of the question this is about",
      "ask": "the clarifying question", "readings": ["one reading", "another"]}}, ...]

You do not need to write the SQL. Finish with one or two lines: what in the material helped you
decide what to ask, and whether you opened anything outside this directory.
"""
MATERIAL = {
    "ddl": "`schema.txt`: the database's DDL, with three sample rows under each table.",
    "layer": "`schema.txt`: a description of the database, built from its catalogue and its rows: "
             "what\n  identifies each thing, how things relate and through which columns, what is "
             "inside the JSON\n  columns, the values columns hold and cautions from profiling."}

TRY = '''#!/usr/bin/env python3
import sqlite3, sys, time
c = sqlite3.connect("file:%s?mode=ro" % {db!r}, uri=True)
stop = time.monotonic() + 30
c.set_progress_handler(lambda: time.monotonic() > stop, 100000)
c.set_authorizer(lambda a, *r: sqlite3.SQLITE_DENY if a == sqlite3.SQLITE_ATTACH else sqlite3.SQLITE_OK)
try:
    cur = c.execute(sys.argv[1])
    print(" | ".join(d[0] for d in cur.description or []))
    for row in cur.fetchmany(20):
        print(" | ".join(str(v)[:200] for v in row))
    more = len(cur.fetchmany(100000))
    print("(%d more rows)" % more if more else "(end)")
except Exception as e:
    print("error:", e)
'''

JUDGE = """# Does the answer settle it?

Someone rewrote clear questions about a database so that parts of them became ambiguous, and
recorded each part: the ambiguity's `term`, and the SQL that says what was meant. Analysts then
asked clarifying questions about the rewritten versions. For each clarifying question, decide
which recorded ambiguity it settles, if any.

`items.json` holds, per item: `clear`, the question as first written; `ambiguous`, as the analysts
saw it; `ambiguities`, numbered, each with its `term`, its `sql`, and nothing else; and `asked`,
the clarifying questions with an `id`.

A clarifying question **settles** an ambiguity when a direct answer to it, from someone who knows
the `clear` version and the `sql`, would tell the analyst what that `sql` does. The wording need
not match. It does not settle it when it is only about the same part of the question: asking how to
round a score does not settle which score was meant. If it touches several, give the one its answer
would settle most directly; if a question bundles two, judge the first.

Judge each on its own. Several may settle the same ambiguity. Do not guess who asked what. Work
only from this directory, do not search the web and do not start other agents.

Write `verdicts.json`: `[{"id": "...", "settles": 2}, ...]`, one entry for every `id`, with
`"settles": null` when it settles none. Judge by reading, not with a script that matches words.
Finish with one line on what was hardest to judge.
"""


def dbs():
    return sorted(f[:-len("_template.sqlite")] for f in os.listdir(TIER) if f.endswith("_template.sqlite"))


def fetch():
    os.makedirs(DATA, exist_ok=True)
    if not os.path.exists(LABELS):
        urllib.request.urlretrieve(URL, LABELS)
    print(hashlib.sha256(open(LABELS, "rb").read()).hexdigest(), LABELS)


def model(db):
    out = os.path.join(DATA, "models")
    r = subprocess.run([sys.executable, os.path.join(ROOT, "reverse/reverse.py"),
                        os.path.join(TIER, db + "_template.sqlite"), "-o", out, "-n", db] + FLAGS,
                       capture_output=True, text=True)
    if "blockers" not in r.stdout:
        raise SystemExit("%s: %s" % (db, (r.stderr or r.stdout)[-800:]))
    d = subprocess.run([sys.executable, os.path.join(ROOT, "conquer/conquer.py"),
                        os.path.join(out, db + ".ccm.json"), "--schema", "--relational"],
                       capture_output=True, text=True, check=True).stdout
    open(os.path.join(out, db + ".schema.txt"), "w").write(d)
    return "%-12s description %6d  ddl %6d" % (db, len(d), os.path.getsize(os.path.join(TIER, db + "_schema.txt")))


def models():
    os.makedirs(os.path.join(DATA, "models"), exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        for line in pool.map(model, dbs()):
            print(line)


def sample():
    """Ten questions a database, five shown ambiguous; the rest shown as first written."""
    clear = {r["instance_id"]: r["query"] for r in map(json.loads, open(CLEAR))}
    rng, key = random.Random(SEED), []
    by_db = collections.defaultdict(list)
    for r in map(json.loads, open(LABELS)):
        if r["category"] == "Query" and clear.get(r["instance_id"]) == r["query"]:
            by_db[r["selected_database"]].append(r)
    for db in sorted(by_db):
        rows = sorted(by_db[db], key=lambda r: r["instance_id"])
        rows = rng.sample(rows, PER_DB)
        vague = set(rng.sample(range(PER_DB), AMBIGUOUS))
        for i, r in enumerate(rows):
            a = r["user_query_ambiguity"]
            key.append({"item": "%s-%02d" % (db, i + 1), "db": db, "instance_id": r["instance_id"],
                        "shown": "ambiguous" if i in vague else "clear",
                        "clear": r["query"].strip(), "ambiguous": r["amb_user_query"].strip(),
                        "critical": a["critical_ambiguity"], "minor": a["non_critical_ambiguity"]})
    json.dump(key, open(os.path.join(DATA, "key.json"), "w"), indent=1)
    shown = [k for k in key if k["shown"] == "ambiguous"]
    kinds = collections.Counter(x["type"] for k in shown for x in k["critical"])
    print("%d items in %d databases, %d ambiguous with %d critical labels %s and %d minor" % (
        len(key), len(by_db), len(shown), sum(kinds.values()), dict(kinds),
        sum(len(k["minor"]) for k in shown)))
    print("key.json sha256", hashlib.sha256(open(os.path.join(DATA, "key.json"), "rb").read()).hexdigest())


def cells():
    """(folder, arm, database), the folder's number drawn so that it says nothing."""
    out = [(arm, db) for db in dbs() for arm in ARMS]
    names = list(range(101, 101 + len(out)))
    random.Random(SEED + 1).shuffle(names)
    return [("t%d" % n, arm, db) for n, (arm, db) in zip(names, out)]


def knowledge(db):
    out = ["# Definitions\n"]
    for r in map(json.loads, open(os.path.join(TIER, db + "_kb.jsonl"))):
        out.append("## %s\n\n%s\n\n%s\n" % (r["knowledge"], r["description"], r["definition"]))
    return "\n".join(out)


def arms(where):
    key = json.load(open(os.path.join(DATA, "key.json")))
    for folder, arm, db in cells():
        d = os.path.join(where, folder)
        os.makedirs(d)
        put = lambda f, t: open(os.path.join(d, f), "w").write(t)
        put("questions.json", json.dumps([{"item": k["item"], "question": k[k["shown"]]}
                                          for k in key if k["db"] == db], indent=1))
        put("knowledge.md", knowledge(db))
        put("schema.txt", open(os.path.join(TIER, db + "_schema.txt") if arm == "ddl" else
                               os.path.join(DATA, "models", db + ".schema.txt")).read())
        put("README.md", README.format(n=PER_DB, budget=BUDGET, material=MATERIAL[arm]))
        shutil.copy(os.path.join(TIER, db + "_template.sqlite"), os.path.join(d, "db.sqlite"))
        put("try", TRY.format(db=os.path.join(d, "db.sqlite")))
        os.chmod(os.path.join(d, "try"), 0o755)
    print("%d directories under %s" % (len(cells()), where))


def collect(where):
    key = {k["item"]: k for k in json.load(open(os.path.join(DATA, "key.json")))}
    for folder, arm, db in cells():
        src = os.path.join(where, folder, "asks.json")
        if not os.path.exists(src):
            print("MISSING %s %s %s" % (folder, arm, db))
            continue
        asks = json.load(open(src))
        bad = [a for a in asks if key.get(a.get("item"), {}).get("db") != db or not a.get("ask")]
        if bad or len(asks) != BUDGET:
            print("FORM %s %s %s: %d entries, %d malformed" % (folder, arm, db, len(asks), len(bad)))
        d = os.path.join(WORK, arm, db)
        os.makedirs(d, exist_ok=True)
        json.dump(asks, open(os.path.join(d, "asks.json"), "w"), indent=1)


def asked():
    """(id, arm, item, ask) for the first BUDGET entries of every cell, ids drawn at random."""
    rows = []
    for arm in ARMS:
        for db in dbs():
            path = os.path.join(WORK, arm, db, "asks.json")
            for i, a in enumerate(json.load(open(path))[:BUDGET] if os.path.exists(path) else []):
                rows.append((arm, a.get("item"), i, a))
    ids = list(range(1001, 1001 + len(rows)))
    random.Random(SEED + 2).shuffle(ids)
    return [("c%d" % n, arm, item, a) for n, (arm, item, _, a) in zip(ids, rows)]


JUDGES = 3                      # files a round of judging is split into, six databases each


def judge(where):
    key = [k for k in json.load(open(os.path.join(DATA, "key.json"))) if k["shown"] == "ambiguous"]
    by_item = collections.defaultdict(list)
    for cid, _, item, a in asked():
        by_item[item].append({"id": cid, "about": a.get("about"), "ask": a["ask"],
                              "readings": a.get("readings")})
    for part in range(JUDGES):
        mine = [k for k in key if dbs().index(k["db"]) % JUDGES == part]
        items = [{"item": k["item"], "clear": k["clear"], "ambiguous": k["ambiguous"],
                  "ambiguities": [{"n": n + 1, "term": x["term"], "sql": x["sql_snippet"]}
                                  for n, x in enumerate(k["critical"] + k["minor"])],
                  "asked": sorted(by_item[k["item"]], key=lambda q: q["id"])} for k in mine]
        for reader in "ab":
            d = os.path.join(where, "j%d%s" % (part + 1, reader))
            os.makedirs(d)
            open(os.path.join(d, "README.md"), "w").write(JUDGE)
            json.dump(items, open(os.path.join(d, "items.json"), "w"), indent=1)
        print("j%d: %d items, %d questions" % (part + 1, len(items), sum(len(i["asked"]) for i in items)))


def verdicts(where):
    for part in range(JUDGES):
        for reader in "ab":
            name = "j%d%s" % (part + 1, reader)
            want = {q["id"] for i in json.load(open(os.path.join(where, name, "items.json")))
                    for q in i["asked"]}
            got = json.load(open(os.path.join(where, name, "verdicts.json")))
            ids = [v.get("id") for v in got]
            print("%s: %d of %d judged%s" % (name, len(want & set(ids)), len(want),
                  "" if set(ids) == want and len(ids) == len(want) else "  FORM"))
            d = os.path.join(WORK, "judges", name)
            os.makedirs(d, exist_ok=True)
            json.dump(got, open(os.path.join(d, "verdicts.json"), "w"), indent=1)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd in ("fetch", "models", "sample"):
        globals()[cmd]()
    elif cmd in ("arms", "collect", "judge", "verdicts") and len(sys.argv) == 3:
        globals()[cmd](os.path.abspath(sys.argv[2]))
    else:
        sys.exit(__doc__)
