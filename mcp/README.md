# The conceptual layer as an MCP server

Every number in [`bench/`](../bench/README.md) was produced by an agent that had, beside the
question, two commands — `./schema`, describing the database in its model's terms, and
`./try`, running a candidate and showing rows — and a page of instructions. This server is
those tools over the [Model Context Protocol](https://modelcontextprotocol.io), for any client
that speaks it: Claude Code, Claude Desktop, an agent framework.

```sh
pip install 'mcp<2'                               # mcp 2 renamed FastMCP; psycopg for PostgreSQL,
                                                  # sqlglot for the SQL checker
python3 mcp/server.py --sqlite examples/db/chinook.sqlite       # one database
python3 mcp/server.py --config mcp/databases.json               # several; see the example
```

For Claude Code: `claude mcp add conceptual-layer -- python3 /path/to/mcp/server.py --config
/path/to/mcp/databases.json`. For Claude Desktop, the same command and arguments under
`mcpServers` in its configuration file. `databases.example.json` is the shape of the config:
a name, a `sqlite` path or a `dsn`, and optionally the `model` — for a SQLite database the
model is built on demand.

## What it offers

| | |
|---|---|
| `list_databases` | what is configured, and whether each has a model |
| `build_model` | reverse engineer the model from a SQLite database: keys, references, value domains, identifiers, the schema inside JSON columns ([4](../docs/04-reverse-engineering.md)) |
| `describe_schema` | the description, narrowed to a question: what identifies each thing, what is inside the documents, the value domains, the cautions from profiling, every relationship as a sentence; `relational=True` puts the table, column, JSON field or foreign key beside each entry |
| `explain_query` | a ConQuer query read back in English, with its risks, without running it |
| `run_query` | a ConQuer query compiled and run, read-only: the reading, the SQL, the rows — or the refusal and how to write it instead |
| `run_sql` | plain SQL, read-only, for an agent that writes SQL with the description beside it — with what the model says about its joins above the rows, when it says anything |
| `check_sql` | the same check without running: an aggregate over rows a join multiplies, rows a join repeats, a join on columns the model does not relate, a cross product, SUM(DISTINCT), a sum of a non-additive value — each with what to write instead (`conquer/sqlcheck.py`, needs `sqlglot`) |
| prompt `writing_brief` | how to work with the tools: `sql`, the default, or `conquer` (with the one-page primer) |

Every SQLite connection is opened read-only and may not open another file (`ATTACH`, `VACUUM
INTO`), and a query is stopped after two minutes. `build_model` takes only the flags that choose
a pass, not the ones that name a file. `list_databases` shows a DSN's host and database, never
its user or password. On
PostgreSQL read-only is a session default, with the same timeout, and it holds only as far as the login's grants: `run_sql` takes the
caller's SQL as written, and `BEGIN READ WRITE`, or a DO block that commits, lifts the default.
So give the DSN a login with only SELECT, as below; the server refuses one that can write.

## What a caller may see

**SQLite:** a database's entry can restrict it -- `"tables": [...]` shows only those, `"hide":
["audit_log", "employee.salary"]` hides tables or columns -- and the connection gets an
authorizer that refuses reads of anything hidden, through views, the catalogue and the
pragmas too.

**PostgreSQL:** nothing to configure. The database is described as the DSN's *login* sees it
-- the tables and columns it may SELECT -- because the login is the one identity the server
enforces whatever SQL the caller sends; row-level security filters the rows, and on a table
under a policy the profiled value domains and cautions are left out, since they were read from
rows the login may not see. There is no `role` key: a role set after connecting is undone by
the caller's own `RESET ROLE` or `set_config('role', ...)`. `tables` and `hide` are refused
here for the same reason -- nothing would enforce them; grant SELECT to a login instead. A
login that can see past its own grants -- a superuser, BYPASSRLS, or one that can SET ROLE to
a role whose privileges it does not inherit -- is refused unless its entry says
`"trusted": true`, for its owner's own use, and so is one that can write to a table, create in
a schema, or holds `pg_execute_server_program`, `pg_read_server_files` or
`pg_write_server_files`. If any of this cannot be read, nothing is described or run. Grants
are read again after a minute, so the description can lag a `REVOKE` by that long; the
database refuses the read itself at once.

Those checks cannot see two things. A SELECT-only login can still lift the default and make a
temporary table or a large object, and a large object outlives the connection: `REVOKE TEMP ON
DATABASE` from `PUBLIC`, and `REVOKE EXECUTE` on `lo_create(oid)`, `lo_creat(integer)` and
`lo_from_bytea(oid, bytea)`, if that matters. And a SECURITY DEFINER function it may execute writes as its owner.

Either way the restriction is applied to the model before anything reads it, so a hidden
table is absent from the description -- never in the "not shown" list, never in a caution.
The server has no notion of who its client is; the identity is the DSN's, so serve each login
from its own server. `access.py` has the detail and `tests/test_access.py` the cases; the
PostgreSQL half runs against a stand-in connection, and `tests/test_pg_access.py` against a live
server when `CONCEPTUAL_LAYER_TEST_DSN` names one.

## What the SQL checker is worth

`bench/pilot/sqlcheck_eval.py` ran it over the 1,200 SQL answers the pilot's twelve SQL arms
recorded, each scored when it was made. Of the 13 it called fan traps, 11 were wrong (85%)
against 31% of the answers it said nothing about -- but those 13 are three questions, so it
is a signal, not a rate. Cross products: 15 of 22 wrong (68%, five questions). Repeated rows
showed nothing (28% wrong), as it cannot on BIRD, whose scorer compares sets; it is printed
as a note for that reason. On BIRD's own gold SQL it flags 30 of 500 as fan traps, many of
them real (`AVG` of a patient's age over every laboratory row), and its one join-key finding
is q571, the wrong gold sqlsure reported. Whether showing the findings changes what a writer
does is not measured: no arm has run with them.

## What to expect from it

Read [7 — What we measured](../docs/07-what-we-measured.md) before choosing between the two
query tools. The description is where the measured value is: written-down definitions were
worth about +8 points to a writer in either language, and on LiveSQLBench, saying what
identifies a thing and what is inside the JSON columns took re-run ConQuer writers from 71 to 82
of 180 (no re-run control; docs/07 has the caveats). The language was not:
ConQuer and SQL land within a question of each other on every benchmark tried, and ConQuer
costs about half again the tokens over a session, because there is a primer to read and a
listing to search. What `run_query` adds is the reading back and the fan trap handled from
the model — a value summed once, an ambiguous count refused — and the honest finding is that writers rarely produce the shapes
they guard. So: `describe_schema(relational=True)` and `run_sql` is the configuration the
numbers recommend; `run_query` is there for a query you want checked and read back.

One round cut against that and then did not repeat. On BIRD's October 2026 release, with Sonnet
writers, SQL from the description scored 79 of 100 against 88 for SQL from the DDL (finding 176),
then 90 against 88 on 100 new questions (finding 177). Neither is a difference by the rule set in
advance. There is no measured case for carrying the DDL too; a loss of a few points is not ruled out.

The build flags are the ones the benchmark models were built with, and a model wants the
data: every pass past the catalogue reads the rows. A PostgreSQL database needs its model
built beforehand (`reverse/reverse.py --dsn`) and named in the config.

## Tested end to end

Twenty-two blind writers answered BIRD's 100-question sample with nothing but `client.py`
and this server -- the brief, the description and the runner all over the protocol, the SQL
writers with no DDL at all (finding 164). ConQuer scored **76 of 100** and SQL **75**,
the same verdict as the recorded shell-script arms on 96 and 97 questions; the SQL arm with
the description alone matched the recorded arm that had the DDL. Every writer said the brief
and the tool descriptions were enough. What they asked for and did not get -- profiling
cautions, domains for every column -- is what a model built with `build_model`'s default
flags has and BIRD's did not; and the one defect fourteen of them named, a narrowed
description hiding the table they needed, is fixed.

`tests/test_server.py` calls each tool against the company fixture and then speaks the
protocol to the server over stdio; `run-tests.sh` runs it and says so when `mcp` is absent.
`client.py` is the command-line client the writers used.
