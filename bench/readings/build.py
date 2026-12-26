#!/usr/bin/env python3
"""The readings round's material. PLAN.md says what is compared and why.

    build.py arms DIR         a directory per writer under DIR, outside the repository
    build.py collect DIR      copy the writers' SQL back to work/, and check its form
    build.py run              run every reading's SQL -> work/outcomes.json
    build.py --self-test      the comparison of answers, on a made-up table

The questions are the ones `bench/clarify` agents asked, with that round's verdicts on them, so
its `data/` must be there first (`bench/clarify/build.py fetch`, then `sample`).
"""
import collections, hashlib, importlib.util, json, os, random, re, shutil, sqlite3, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, "work")
_spec = importlib.util.spec_from_file_location("clarify", os.path.join(HERE, "../clarify/build.py"))
clarify = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(clarify)
SEED, REPEATS, SECONDS, ROWS = 20261227, 3, 30, 200000

README = """# Write the SQL for each reading

You are the SQL writer for one SQLite database. Colleagues sent the requests in `questions.json`.
For some of them an analyst thought of a clarifying question to send back, with the readings its
answer would choose between. There are {n} of those. Write the SQL each reading would lead to.

What you have, all in this directory:

- `questions.json`: per entry an `id`, the `request`, the analyst's question (`ask`), the words it
  is `about`, and its `readings`.
- `knowledge.md`: the business's definitions for this database.
- `schema.txt`: the database's DDL, with three sample rows under each table.
- `./try "SELECT ..."`: runs a statement read-only and shows the first rows.

**First, before writing any SQL**, go through all {n} and decide `settled` for each: true if the
request's own wording, with `knowledge.md`, already answers the analyst's question, and false if
someone would have to be asked. Do not change these afterwards.

**Then write one query per reading**, in the order the readings are given:

- Write every reading as it is stated, even one you think the request rules out.
- The queries for one entry differ **only** in the choice the analyst asked about. Settle anything
  else that is open in the request once, and the same way in each.
- Return the columns the request asks for. Where the request or the reading asks for an order,
  ORDER BY that and then by every output column, so that ties fall the same way each time. Where
  neither does, leave ORDER BY out, unless a LIMIT needs it.
- Use `null` in place of a query the database cannot answer or a reading too vague to write.
- Check that each query runs. Do not adjust a query to make its answer agree or disagree with
  another's: report what the readings lead to.

Work only from this directory. Do not open anything outside it, do not search the web, do not
start other agents, and keep any scratch file inside it.

Write `sql.json`, one entry for each `id`:

    [{{"id": "...", "settled": false, "sql": ["SELECT ...", "SELECT ...", null]}}, ...]

Finish with one or two lines: what was hardest to write, and whether you opened anything outside
this directory.
"""


def known():
    """{id: (group, db, arm, item, ask)}: `useful` when both judges named one recorded ambiguity
    it settles, critical or minor; `wasted` when the item was shown clear; else `unrecorded`."""
    key = {k["item"]: k for k in json.load(open(os.path.join(clarify.DATA, "key.json")))}
    said = {r: {v["id"]: v.get("settles") for part in range(clarify.JUDGES) for v in json.load(open(
        os.path.join(clarify.WORK, "judges", "j%d%s" % (part + 1, r), "verdicts.json")))} for r in "ab"}
    out = {}
    for cid, arm, item, a in clarify.asked():
        one, two = said["a"].get(cid), said["b"].get(cid)
        group = ("wasted" if key[item]["shown"] == "clear" else
                 "useful" if one is not None and one == two else "unrecorded")
        out[cid] = group, key[item]["db"], arm, item, a
    return out


def writers():
    """(folder, database, pass): one writer a database, and a second for REPEATS drawn at random."""
    dbs = clarify.dbs()
    rng = random.Random(SEED)
    out = [(db, "first") for db in dbs] + [(db, "second") for db in sorted(rng.sample(dbs, REPEATS))]
    names = list(range(201, 201 + len(out)))
    rng.shuffle(names)
    return [("w%d" % n, db, which) for n, (db, which) in zip(names, out)]


def material(db):
    """The useful and wasted questions of a database, shuffled. Which is which is not in them."""
    key = {k["item"]: k for k in json.load(open(os.path.join(clarify.DATA, "key.json")))}
    rows = [{"id": cid, "request": key[item][key[item]["shown"]], "ask": a["ask"],
             "about": a.get("about"), "readings": a["readings"]}
            for cid, (group, d, _, item, a) in sorted(known().items())
            if d == db and group != "unrecorded"]
    random.Random(SEED + clarify.dbs().index(db)).shuffle(rows)
    return rows


def arms(where):
    for folder, db, _ in writers():
        d, rows = os.path.join(where, folder), material(db)
        os.makedirs(d)
        put = lambda f, t: open(os.path.join(d, f), "w").write(t)
        put("questions.json", json.dumps(rows, indent=1))
        put("knowledge.md", clarify.knowledge(db))
        shutil.copy(os.path.join(clarify.TIER, db + "_schema.txt"), os.path.join(d, "schema.txt"))
        put("README.md", README.format(n=len(rows)))
        shutil.copy(os.path.join(clarify.TIER, db + "_template.sqlite"), os.path.join(d, "db.sqlite"))
        put("try", clarify.TRY.format(db=os.path.join(d, "db.sqlite")))
        os.chmod(os.path.join(d, "try"), 0o755)
    print("%d directories under %s" % (len(writers()), where))


def collect(where):
    for folder, db, which in writers():
        src = os.path.join(where, folder, "sql.json")
        if not os.path.exists(src):
            print("MISSING %s %s %s" % (folder, which, db))
            continue
        want = {r["id"]: len(r["readings"]) for r in material(db)}
        got = json.load(open(src))
        bad = [e.get("id") for e in got if len(e.get("sql") or []) != want.get(e.get("id"))
               or not isinstance(e.get("settled"), bool)]
        if bad or sorted(e.get("id") for e in got) != sorted(want):
            print("FORM %s %s %s: %d of %d entries, malformed %s" % (folder, which, db, len(got), len(want), bad))
        d = os.path.join(WORK, which, db)
        os.makedirs(d, exist_ok=True)
        json.dump(got, open(os.path.join(d, "sql.json"), "w"), indent=1)


def ordered(sql):
    """Whether ORDER BY stands outside every parenthesis and string: the answer's own order."""
    sql = re.sub(r"--[^\n]*|/\*.*?\*/|'(?:[^']|'')*'|\"[^\"]*\"", " ", sql, flags=re.S)
    depth, flat = 0, []
    for ch in sql:
        depth += (ch == "(") - (ch == ")")
        flat.append(ch if depth == 0 and ch != ")" else " ")
    return bool(re.search(r"\border\s+by\b", "".join(flat), re.I))


def plain(v):
    """Numbers to nine significant digits, so that the order of a sum does not make a difference."""
    return "%.9g" % v if isinstance(v, (int, float)) else repr(v)


def answer(path, sql):
    """{rows, ordered, list, bag} of one query, or None when there is none or it does not finish."""
    if not sql:
        return None
    c = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
    stop = time.monotonic() + SECONDS
    c.set_progress_handler(lambda: time.monotonic() > stop, 100000)
    c.set_authorizer(lambda a, *r: sqlite3.SQLITE_DENY if a == sqlite3.SQLITE_ATTACH else sqlite3.SQLITE_OK)
    try:
        cur = c.execute(sql)
        rows = [tuple(map(plain, r)) for r in cur.fetchmany(ROWS + 1)]
        if cur.description is None or len(rows) > ROWS:
            return None
    except (sqlite3.Error, sqlite3.Warning):
        return None
    finally:
        c.close()
    digest = lambda r: hashlib.sha256(repr((len(cur.description), r)).encode()).hexdigest()[:16]
    return {"rows": len(rows), "ordered": ordered(sql), "list": digest(rows), "bag": digest(sorted(rows))}


def outcome(answers):
    """`differ` if two readings that ran disagree; otherwise `untested` if one did not run, `empty`
    if none returned a row, and `same`. Order counts only between two answers that both have one."""
    ran = [a for a in answers if a]
    for i, a in enumerate(ran):
        for b in ran[i + 1:]:
            how = "list" if a["ordered"] and b["ordered"] else "bag"
            if a[how] != b[how]:
                return "differ"
    if len(ran) < len(answers) or len(ran) < 2:
        return "untested"
    return "same" if any(a["rows"] for a in ran) else "empty"


def run():
    out = {}
    for _, db, which in writers():
        path = os.path.join(WORK, which, db, "sql.json")
        for e in json.load(open(path)) if os.path.exists(path) else []:
            got = [answer(os.path.join(clarify.TIER, db + "_template.sqlite"), s) for s in e["sql"]]
            out.setdefault(which, {})[e["id"]] = {
                "settled": e.get("settled"), "outcome": outcome(got), "rows": [a and a["rows"] for a in got]}
    json.dump(out, open(os.path.join(WORK, "outcomes.json"), "w"), indent=1)
    print({w: len(v) for w, v in out.items()})


def self_test():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "t.sqlite")
        c = sqlite3.connect(path)
        c.executescript("CREATE TABLE t(a, b); INSERT INTO t VALUES (1, 0.1), (2, 0.2), (3, 0.3);")
        c.close()
        of = lambda *sqls: outcome([answer(path, s) for s in sqls])
        up, down = "SELECT a FROM t ORDER BY a", "SELECT a FROM t ORDER BY a DESC"
        assert of(up, down) == "differ"                                   # both ordered: order counts
        assert of("SELECT a FROM t", down) == "same"                      # one is not: it does not
        assert of("SELECT a FROM (SELECT a FROM t ORDER BY a)", down) == "same"
        assert of("SELECT 0.1+0.2+0.3", "SELECT 0.3+0.2+0.1") == "same"   # float order
        assert of("SELECT a FROM t", "SELECT a FROM t WHERE a > 1") == "differ"
        assert of("SELECT a FROM t", "SELECT a, b FROM t") == "differ"
        assert of("SELECT a FROM t WHERE a > 8", "SELECT a FROM t WHERE a > 9") == "empty"
        assert of(up, None) == of(up, "SELECT nope FROM t") == of(up, up, None) == "untested"
        assert of(up, down, None) == "differ"
        assert of(up, "DELETE FROM t") == of(up, "ATTACH 'x' AS x") == "untested"
        assert ordered("SELECT ')' FROM t ORDER BY 1") and not ordered("SELECT ' order by ' FROM t")
    print("self-test passed")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "run":
        run()
    elif cmd == "--self-test":
        self_test()
    elif cmd in ("arms", "collect") and len(sys.argv) == 3:
        globals()[cmd](os.path.abspath(sys.argv[2]))
    else:
        sys.exit(__doc__)
