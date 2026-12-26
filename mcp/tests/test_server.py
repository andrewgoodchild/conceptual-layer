#!/usr/bin/env python3
"""The MCP server's tools, called as the functions they are, against the company fixture.

Skips, saying so, when the `mcp` package is not installed: it is the one dependency the
repository does not carry, and the suite must pass without it. When it is installed, the
second half speaks the protocol: a client over stdio lists the tools and calls one.

    test_server.py [-v]
"""
import asyncio
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
WORK = os.path.join(ROOT, ".work")

try:
    import mcp                                                          # noqa: F401
except ImportError:
    print("skip  mcp package not installed: the server is untested here (pip install mcp)")
    sys.exit(0)

sys.path.insert(0, os.path.join(ROOT, "mcp"))
import server                                                           # noqa: E402

passed = failed = 0


def check(name, ok, detail=""):
    global passed, failed
    passed += ok
    failed += not ok
    print("%-5s %s%s" % ("ok" if ok else "FAIL", name, ("\n        " + detail) if detail and not ok else ""))


def main(argv):
    verbose = "-v" in argv
    db, model = os.path.join(WORK, "company.sqlite"), os.path.join(WORK, "company.ccm.json")
    if not (os.path.exists(db) and os.path.exists(model)):
        print("skip  no .work/company fixture: run run-tests.sh first")
        return 0
    server.DATABASES["company"] = {"sqlite": db, "model": model}

    listing = server.list_databases()
    check("list_databases names the fixture", "company" in listing and "sqlite" in listing, listing)

    text = server.describe_schema("company")
    check("describe_schema lists the types", "Entity types" in text and "Employee" in text)
    check("describe_schema has the identification section", "Identification" in text)
    narrowed = server.describe_schema("company", question="how many employees per department")
    check("a small schema is described whole even with a question", narrowed == text,
          "%d vs %d" % (len(narrowed), len(text)))
    # narrowing itself, on the CLI path the server uses for a large schema: what it leaves
    # out is named, not counted
    big = dict(model_json := __import__("json").load(open(model)))
    big["concepts"] = list(big["concepts"]) + [
        {"id": "et.Extra%d" % i, "name": "Extra%d" % i, "kind": "entity"} for i in range(20)]
    listing = server.driver.describe(big, "how many employees per department")
    check("a narrowed listing names what it left out", "Not shown" in listing and "Extra0" in listing,
          listing[:300])
    rel = server.describe_schema("company", relational=True)
    check("relational puts the columns beside the types", '[table "' in rel and "." in rel)

    out = server.run_query("company", "LIST n FROM Employee has EmployeeName n", limit=3)
    check("run_query returns the reading, the SQL and rows",
          "SQL:" in out and "SELECT" in out and "rows" in out, out[:300])
    out = server.run_query("company", "THE SUM OF Department has DepartmentBudget AND ALSO is of Employee")
    check("a refusal comes back as text, not an exception", "refused" in out or "risk" in out.lower() or "SQL:" in out)
    out = server.run_query("company", "LIST FROM nothing here")
    check("a parse error comes back as text", "parse error" in out, out[:200])

    out = server.explain_query("company", "THE COUNT OF Employee has Department has DepartmentName: 'Engineering'")
    check("explain_query reads the query back", "Engineering" in out or "count" in out.lower(), out[:200])

    out = server.run_sql("company", "SELECT COUNT(*) AS n FROM employee", limit=5)
    check("run_sql runs plain SQL", "n" in out and "row" in out, out[:200])
    out = server.run_sql("company", "CREATE TABLE zz (a INT)")
    check("the connection is read-only, and says what it does take",
          "SQL error" in out and "only reads" in out, out[:200])
    with tempfile.TemporaryDirectory() as tmp:
        for sql in ("ATTACH DATABASE '%s/a.sqlite' AS a", "VACUUM INTO '%s/b.sqlite'"):
            out = server.run_sql("company", sql % tmp)
            check("%s writes no file" % sql.split(" '")[0],
                  "only reads" in out and not os.listdir(tmp), out[:200])
    out = server.run_sql("company", "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 "
                         "FROM n WHERE i < 3000) SELECT i FROM n", limit=0)
    check("no limit is still a limit", "(3000 rows, first 1 shown)" in out, out[-60:])

    forever = "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n) SELECT COUNT(*) FROM n"
    seconds, server.SQLITE_SECONDS = server.SQLITE_SECONDS, 0
    out = server.run_sql("company", forever)
    server.SQLITE_SECONDS = seconds
    check("a query that will not finish is stopped, and says so", out.startswith("stopped"), out[:200])

    import sqlcheck
    if sqlcheck.available():
        out = server.run_sql("company", "SELECT SUM(d.budget) FROM department d "
                             "JOIN employee e ON e.dept_code = d.dept_code")
        check("run_sql puts a fan trap above the rows", out.startswith("The model says")
              and "fan trap" in out and "row" in out, out[:300])
        out = server.run_sql("company", "SELECT COUNT(*) AS n FROM employee")
        check("and says nothing when there is nothing to say", not out.startswith("The model"))
        out = server.check_sql("company", "SELECT SUM(DISTINCT e.salary) FROM employee e "
                               "JOIN assignment a ON a.emp_nr = e.emp_nr")
        check("check_sql reports without running", "SUM(DISTINCT)" in out and "instead" in out, out)
        out = server.check_sql("company", "SELEC nonsense FROM")
        check("check_sql does not pass what it could not read", out.startswith("not checked"), out)
        server.DATABASES["unbuilt"] = {"sqlite": db, "model": model + ".missing"}
        try:
            out = server.check_sql("unbuilt", "SELECT 1")
        except ValueError as e:
            out = str(e)
        check("nor anything when there is no model to check against", "no model yet" in out, out)
        del server.DATABASES["unbuilt"]

    # a restricted database: hidden from the description and refused by the connection
    server.DATABASES["restricted"] = {"sqlite": db, "model": model, "hide": ["assignment"]}
    text = server.describe_schema("restricted", relational=True)
    check("a hidden table is not described", "assignment" not in text.lower()
          and "Employee" in text, text[:200])
    out = server.run_sql("restricted", "SELECT * FROM assignment")
    check("and reading it is refused", "SQL error" in out and "prohibited" in out, out[:200])
    out = server.run_query("restricted", "LIST h FROM Assignment has AssignmentHours h")
    check("and ConQuer cannot name it", "SQL:" not in out, out[:200])
    check("list_databases says the view is restricted",
          "restricted by the server" in server.list_databases())

    # building: the fixture has a blocker by design, so its build exits 1 and is usable
    with tempfile.TemporaryDirectory() as tmp:
        kept, server.MODEL_DIR = server.MODEL_DIR, tmp
        shutil.copy(db, os.path.join(tmp, "own.sqlite"))
        server.DATABASES["own"] = {"sqlite": os.path.join(tmp, "own.sqlite")}
        for flags in ("--export-candidates %s/leak.json" % tmp, "-o /tmp", "--glossary=/etc/hosts",
                      "--infer-keys --verdicts x", "--export-cand %s/leak.json" % tmp):
            out = server.build_model("own", flags)
            check("build_model refuses %s" % flags.replace(tmp, "DIR"),
                  out.startswith("not built") and os.listdir(tmp) == ["own.sqlite"], out[:200])
        out = server.build_model("own", "--infer-domains --profile")
        check("a model with blockers is built, and says what they are",
              out.startswith("built") and "1 blockers" in out and "## Blockers" in out, out[:300])
        check("and can be described", "Employee" in server.describe_schema("own"))
        with open(os.path.join(tmp, "own.sqlite"), "w") as fh:
            fh.write("not a database, but long enough to be read as a bad one" * 40)
        out = server.build_model("own")
        check("a crash, which also exits 1, is still a failure", out.startswith("build failed"),
              out[:200])
        server.MODEL_DIR = kept
        del server.DATABASES["own"]

    # PostgreSQL, with the login's answers stood in for
    from test_access import FakePostgres
    tables = {"employee": True, "department": True}
    fake = lambda name: type("C", (FakePostgres,), {"close": lambda self: None})(tables, set(), set())
    kept, server._raw_connect = server._raw_connect, fake
    server.DATABASES["pg"] = {"dsn": "postgresql://ann:hunter2@db.example/sales", "model": model}
    out = server.list_databases()
    check("list_databases names the server and not the password",
          "db.example/sales" in out and "hunter2" not in out and "ann" not in out, out)
    first = server._access("pg")
    check("a login's grants are not re-read on every call", server._access("pg") is first)
    seconds, server.ACCESS_SECONDS = server.ACCESS_SECONDS, -1
    check("re-reading the same grants keeps the loaded model", server._access("pg") is first)
    del tables["department"]
    text = server.describe_schema("pg", relational=True)
    check("a REVOKE reaches the description though the model did not change",
          '"employee"' in text and '"department"' not in text, text[:300])
    server.ACCESS_SECONDS, server._raw_connect = seconds, kept
    del server.DATABASES["pg"]

    check("the default brief is SQL", server.writing_brief() == server.writing_brief("sql"))
    brief = server.writing_brief("conquer")
    check("the ConQuer brief carries the primer", "run_query" in brief and "ConQuer" in brief and len(brief) > 5000)
    brief = server.writing_brief("sql")
    check("the SQL brief points at run_sql and the relational listing", "run_sql" in brief and "relational" in brief)

    # over the protocol: a client on stdio
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    async def over_stdio():
        params = StdioServerParameters(
            command=sys.executable,
            args=[os.path.join(ROOT, "mcp", "server.py"), "--sqlite", db, "--model", model])
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = {t.name for t in (await session.list_tools()).tools}
                prompts = {p.name for p in (await session.list_prompts()).prompts}
                result = await session.call_tool("describe_schema", {"database": "company"})
                text = "".join(getattr(c, "text", "") for c in result.content)
                return tools, prompts, text

    try:
        tools, prompts, text = asyncio.run(over_stdio())
        check("stdio: the seven tools are listed",
              {"list_databases", "build_model", "describe_schema", "explain_query", "run_query",
               "run_sql", "check_sql"} <= tools, str(tools))
        check("stdio: the brief is a prompt", "writing_brief" in prompts, str(prompts))
        check("stdio: describe_schema answers", "Employee" in text, text[:200])
    except Exception as e:                                             # noqa: BLE001
        check("stdio round trip", False, "%s: %s" % (type(e).__name__, e))

    print("\n%d passed, %d failed, %d total" % (passed, failed, passed + failed))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
