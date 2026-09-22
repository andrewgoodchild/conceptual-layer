# 3 — Writing ConQuer

ConQuer is a query language you write in the model's own sentences. It was specified in 1994
by H. A. Proper (*ConQuer-92 — the revised report on the conceptual query language LISA-D*,
Asymetrix Report 94-5, now [arXiv:2105.11926](https://arxiv.org/abs/2105.11926)); the report
defines the language and promises an SQL mapping it never delivers. This repository is that
mapping.

Everything below runs. Build the fixture first:

```sh
./run-tests.sh          # writes .work/company.sqlite and .work/company.ccm.json
alias cq='python3 conquer/conquer.py .work/company.ccm.json --db .work/company.sqlite'
```

And before writing anything, ask the model what it lets you say:

```sh
cq --schema
```

## A query is a path

The smallest query is a sentence from the model:

```sh
cq "Employee has EmployeeName"
```
```
Employee  EmployeeName
--------  ---------------
1         Ada Lovelace
2         Alan Turing
...
```

That is a **path**: it starts at a type, walks a fact type, and ends at another type. The
result is the pairs the path reaches — its *head* and its *tail*.

Paths keep going. Each step is read as English, and the verb alone is enough once the type is
established:

```sh
cq "Employee has Department has DepartmentName"
```

## Naming what you want back

`LIST … FROM …` picks which parts of the path come back, by binding names to positions:

```sh
cq "LIST n, s FROM Employee has EmployeeName n AND ALSO has EmployeeSalary s > 100000"
```
```
n              s
-------------  ------
Ada Lovelace   185000
Alan Turing    172000
Grace Hopper   164000
Kay Antonelli  101500
```

`n` and `s` are **variables**, bound where they appear in the path. A comparison can sit
directly on a step (`s > 100000`) or in a `WHERE` clause at the end — the two are the same
thing, and `--normalise` will show you:

```sh
cq --normalise "LIST n, s FROM Employee has EmployeeName n AND ALSO has EmployeeSalary s > 100000"
```
```
LIST n, s FROM Employee has EmployeeName n AND ALSO has EmployeeSalary s WHERE s > 100000
```

## Branching: `AND ALSO`, `OR OTHERWISE`, `BUT NOT`

A path is a line. To say more than one thing about the same instance, branch:

```sh
cq "LIST n FROM Employee has EmployeeName n AND ALSO has manager Employee has EmployeeName: 'Ada Lovelace'"
cq "LIST n FROM Employee has EmployeeName n BUT NOT has Assignment"
```

`Type: value` is a **denotation** — `Employee: 3`, `Department: 'ENG'` — naming one instance by
its identifier rather than walking to it.

The three connectives come from the report's §7.3: `AND ALSO` keeps instances satisfying both
branches, `OR OTHERWISE` either, `BUT NOT` the first without the second.

## Brackets: the difference between filtering and joining

This is the distinction that matters most, and the one with no clean equivalent in SQL syntax.

```
Employee has Project                    a join: one row per (employee, project)
Employee [has Project] has EmployeeName a filter: employees that have some project,
                                        one row each
```

```sh
cq "LIST n, p FROM Employee has EmployeeName n AND ALSO has Project has ProjectName p"   # 7 rows
cq "Employee [has Project] has EmployeeName"                                             # 5 rows
```

A bracketed sub-expression tests that the path exists — it becomes an `EXISTS` — and cannot
multiply rows. An unbracketed one joins, and multiplies. Choosing wrongly is the most common
way to get a plausible wrong answer out of any query language; here it is one character.

## Aggregates

`THE COUNT OF`, `THE SUM OF`, `THE AVERAGE`, `THE MINIMUM`, `THE MAXIMUM`, each with a
`DISTINCT` variant:

```sh
cq "THE COUNT OF Employee"
cq "THE DISTINCT SUM OF Employee has EmployeeSalary"
```

An aggregate applies to the **value the path ends at**. When a branch makes the head the
subject again, the aggregate applies to the head — which is rarely what you meant, and
`--explain` says so:

```sh
cq --explain "THE SUM OF Employee has Project AND ALSO has EmployeeSalary"
```
```
?  This takes the sum of Employee -- an entity type -- which means the sum of its
   identifier. If you meant a value the Employee has, name it: `... has EmployeeSomething v`
   and take the sum of v.
```

**Grouped aggregates** use `GROUPED BY`, and `AS` names the result so it can be listed beside
its group key:

```sh
cq "LIST d, c FROM Employee e has Department has DepartmentName d AND ALSO THE COUNT OF e GROUPED BY d AS c"
cq "LIST d, t FROM Employee [has EmployeeSalary s] has Department has DepartmentName d AND ALSO THE SUM OF s GROUPED BY d AS t"
```

`GROUPED BY` **collapses**: one row per group. When you want the group's figure *beside* each
row rather than instead of them — to compare a row with its own group — say `WITHIN`:

```sh
cq "LIST n, d, c FROM Employee e has EmployeeName n AND ALSO has Department has DepartmentCode d AND ALSO THE COUNT OF e WITHIN d AS c"
cq "LIST n FROM Employee has EmployeeName n AND ALSO has Department has DepartmentCode d AND ALSO has EmployeeSalary s AND ALSO THE AVERAGE s WITHIN d AS a WHERE s > a"
```

The second reads "everyone paid above their own department's average", and it is the same
question the correlated `!d` form in example 14 asks — `WITHIN` is the one that scales, because
it computes every group's figure once instead of once per row. In SQL this is
`OVER (PARTITION BY …)`; the compiler wraps the query itself when you filter on the result,
since SQL evaluates windows after `WHERE`.
```
d            t
-----------  ------
Engineering  521000
People       88000
Sales        199500
```

### The refusal you will meet first

Write that sum with an extra join and the compiler stops:

```sh
cq "LIST d, t FROM Employee has Assignment AND ALSO has EmployeeSalary s
    AND ALSO has Department has DepartmentName d AND ALSO THE SUM OF s GROUPED BY d AS t"
```
```
THE SUM OF here is computed over rows this query multiplies: one Employee has many Project,
and nothing in the model says otherwise, so the value is counted once per Project rather
than once per Employee. Put the multiplying path in brackets -- `[Employee has Project]`
matches without joining, so it cannot multiply -- or aggregate over Project itself.
```

That is the fan trap, caught from the model's uniqueness constraints rather than from the
data. Bracket the multiplying path and it compiles:

```sh
cq "LIST d, t FROM Employee [has Assignment] [has EmployeeSalary s] has Department has DepartmentName d
    AND ALSO THE SUM OF s GROUPED BY d AS t"
```

How often that refusal actually saves anyone is a measured question, and the answer is
sobering: [7 — What we measured](07-what-we-measured.md).

## Ordering and limits

```sh
cq "LIST n, h FROM Employee has EmployeeName n AND ALSO has Assignment has AssignmentHours h
    ORDERED WITH h DESCENDING THE FIRST 3"
```

`THE FIRST n PER x` cuts within each group — "the top 3 in each department" — and compiles to
`ROW_NUMBER() OVER (PARTITION BY …)`. Ordering is the report's §6.13; the limit is not in the
report at all, and is one of the additions recorded in
[`core/conquer-2026.md`](../core/conquer-2026.md).

## Set comparison and division

Whole result sets can be compared. `WHICH ARE ALL IN` is relational division, emitted directly
rather than as a double-negation:

```sh
cq "LIST n FROM Employee has EmployeeName n AND ALSO has Project
    WHICH ARE ALL IN (Employee: 3 has Project)"
```
```
n
---------------
Alan Turing
Grace Hopper
Betty Holberton
```

Betty Holberton has no projects at all, and so is vacuously included — which is what "all of
hers are among his" means, and worth knowing before you ship the query.

The family also has `IS A SUBSET OF`, `IS A SUPERSET OF`, `EQUALS`, `IS DISJOINT FROM`,
`EXCLUDES`, and `UNITED WITH` / `INTERSECTED WITH` / `MINUS` over whole queries.

## Gathering side values: `EACH`

A path is one line through the model; `EACH` gathers extra values onto it without turning them
into more rows:

```sh
cq "LIST n, s FROM has EmployeeSalary AS s EACH Employee has EmployeeName n"
```

When the model says the gathered value is **at most one** per instance, it is flattened onto
the row — an outer join. When the model says it can be **many**, it comes back *nested*:

```sh
cq "LIST n, h FROM has Assignment has AssignmentHours AS h EACH Employee has EmployeeName n"
```
```
n                h
---------------  --------
Ada Lovelace     [120,40]
Alan Turing      [80]
Grace Hopper     [60,100]
Betty Holberton  []
```

Six employees, six rows, however many assignments each has — and the employee with none
gathers the empty bag rather than a null. The report flattened this case to an outer join
"because SQL-92 is not able to deal with nested relations"; SQLite can, so this restores what
LISA-D's confluence originally meant.

## `DEFINE`: naming an intermediate result

ConQuer-92 can name a derived concept in the *model* (§6.11) but has no way to name one inside
a query. That gap shows up the moment two grouped results have to sit on one row:

```sh
cq "DEFINE TopEarner ::= LIST d, e FROM Employee e [has EmployeeSalary s] has Department d
        ORDERED WITH s DESCENDING THE FIRST 1 PER d
    DEFINE FirstHired ::= LIST d, e FROM Employee e [has EmployeeHired h] has Department d
        ORDERED WITH h ASCENDING THE FIRST 1 PER d
    LIST c, a, b FROM Department has DepartmentName c
        AND ALSO has TopEarner has EmployeeName a
        AND ALSO has FirstHired has EmployeeName b"
```
```
c            a                b
-----------  ---------------  ---------------
Engineering  Ada Lovelace     Grace Hopper
People       Betty Holberton  Betty Holberton
Sales        Kay Antonelli    Jean Bartik
```

One thing listed defines a **subtype** you can walk from; two or more define a **fact type**
read `has <Name>`. Each becomes a common table expression. A definition may build on an
earlier one. A listed column that is *computed* rather than reached gets a value type named
`<Name><Column>` — `DEFINE Headcount ::= LIST d, c …` gives you `has Headcount HeadcountC x`.

## Read it back before you run it

```sh
cq --explain "THE AVERAGE Employee has EmployeeSalary"
```
```
  the average each Employee has EmployeeSalary

  Resolved
    Employee has            -> the fact type EmployeeHasSalary, reaching EmployeeSalary

  This query requires
    !  Employee must actually have an EmployeeSalary -- rows where it is absent are dropped.
```

`--explain` says which fact type each verb resolved to, what the query assumes, and what is
worth checking (an unordered limit, a possibly-tied ordering, an aggregate over an identifier).
`--normalise` prints the query in the report's §8 normal form, which is also how you find out
what the compiler thinks you wrote. `--sql-only` prints the SQL without running it.

## What is not there

No update sublanguage (the report has none). No `NTILE`, no `LEAD`, no window offset
(`THE PREVIOUS` reaches one row back; a `DEFINE` reaches two). The full list of what was added beyond the 1994 report — real division, a scalar
conditional, date functions, `THE FIRST n`, `DEFINE` — is in
[`core/conquer-2026.md`](../core/conquer-2026.md), and the full supported-syntax table is in
[`conquer/README.md`](../conquer/README.md).

## Exercises

1. Write the query for "employees earning more than the average for their own department"
   two ways: with a bracketed correlated sub-expression, and with `DEFINE`. Compare the SQL.
2. `cq "LIST n, p FROM Employee has EmployeeName n AND ALSO has Project has ProjectName p"`
   returns 7 rows for 6 employees. Add `THE COUNT OF` to it so that the answer is wrong, then
   explain — before running it — whether the compiler will refuse it.
3. Turn the nested `EACH` example into one row per assignment instead of one per employee.
   Which single character changes?
4. Ask for the three highest-paid employees in each department. Then ask `--explain` what it
   thinks is worth checking, and fix the query so the caution goes away.

---

Next: [4 — Reverse engineering](04-reverse-engineering.md).
