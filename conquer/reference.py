"""A reference interpreter for the ConQuer-92 core: Proper's P, evaluated rather than compiled.

    P : PathExpr x (Attrs x TP) x P(Attrs) -> RA

`reference/conquer-92-semantics-s6*.md` defines the meaning of a path expression as a
translation to relational algebra over multisets, in which every expression denotes a
relation with a head column `hd`, a tail column `tl`, and one further column per bound
name. `lower.py` and `sql.py` are supposed to implement that translation. Nothing has ever
checked that they do -- the recorded corpus detects *change*, not *wrongness*, and accepted
the self-join collapse (finding 101) as its baseline for weeks.

This is the check. It takes the same parsed AST the compiler takes, builds the relation P
says it denotes directly from the data, and hands back rows. `tests/test_reference.py` runs
the compiler's SQL and this side by side; where they differ, one of them is wrong.

**This is a proof of concept over the 1992 core**: a typed head, verb-part steps,
denotations, brackets, `AND ALSO` / `BUT NOT`, `WHERE`, projection, and the whole-query group
functions. Everything else raises `Unsupported`, so the harness counts coverage honestly
rather than guessing. It is written for clarity over speed and reads whole tables into
memory; that is fine for the fixtures and the BIRD corpus, and would not be for LiveSQLBench.
"""

from __future__ import annotations

import sqlite3
from typing import Dict, List, Optional, Tuple

import parser as cq


class Unsupported(Exception):
    """A construct the reference does not define yet. Not a bug: a scope boundary."""


Row = Dict[str, object]


class Reference:
    def __init__(self, model: dict, conn: sqlite3.Connection, lexicon=None):
        self.model = model
        self.conn = conn
        self.lex = lexicon or cq.Lexicon(model)
        mp = model["mapping"]
        self.tables = {t["id"]: t["name"] for t in mp["tables"]}
        self.columns = {c["id"]: c for c in mp["columns"]}
        self.role_map = {e["role"]: e for e in mp["roleMap"]}
        self.concept_map = {e["concept"]: e for e in mp["conceptMap"]}
        self._pop: Dict[Tuple[str, str, str], List[Tuple[object, object]]] = {}
        self._instances: Dict[str, List[object]] = {}

    # -- the population, read once per fact type -------------------------------------------

    def _col_expr(self, cid: str) -> str:
        c = self.columns[cid]
        if c.get("path"):
            raise Unsupported("a path into a document (rule 12)")
        return '"%s"' % c["name"].replace('"', '""')

    def _read(self, table_id: str, col_groups: List[List[str]], require_all=True):
        """Rows of a table as tuples of (possibly composite) values, one per column group."""
        exprs = [self._col_expr(c) for g in col_groups for c in g]
        where = " AND ".join("%s IS NOT NULL" % e for e in exprs) if require_all else "1=1"
        sql = 'SELECT %s FROM "%s" WHERE %s' % (", ".join(exprs), self.tables[table_id], where)
        n = self.conn.execute('SELECT COUNT(*) FROM "%s"' % self.tables[table_id]).fetchone()[0]
        # A proof of concept that reads whole tables into Python dicts. 200k rows across a
        # few passes is seconds; the card_games tables at 230k-430k rows turned one corpus
        # arm into a 2.3-hour run. A check that takes hours is a check nobody runs.
        if n > 120000:
            raise Unsupported("a %d-row table is more than this proof of concept reads" % n)
        out = []
        for raw in self.conn.execute(sql):
            i, vals = 0, []
            for g in col_groups:
                n = len(g)
                vals.append(raw[i] if n == 1 else tuple(raw[i:i + n]))
                i += n
            out.append(tuple(vals))
        return out

    def population(self, fact: str, r_from: str, r_to: str) -> List[Tuple[object, object]]:
        """The fact type as pairs (from-role value, to-role value), both filled."""
        key = (fact, r_from, r_to)
        if key not in self._pop:
            a, b = self.role_map.get(r_from), self.role_map.get(r_to)
            if a is None or b is None:
                raise Unsupported("role %s or %s has no relational mapping" % (r_from, r_to))
            if a["table"] != b["table"]:
                raise Unsupported("a fact type whose roles are mapped to different tables")
            if a.get("references") or b.get("references"):
                raise Unsupported("a reference to a non-identifier column")
            self._pop[key] = self._read(a["table"], [a["columns"], b["columns"]])
        return self._pop[key]

    def instances(self, concept: str) -> List[object]:
        """Every instance of an entity type, by identifier."""
        if concept not in self._instances:
            entry = self.concept_map.get(concept)
            if entry is None:
                raise Unsupported("%s is not mapped to a table" % concept)
            self._instances[concept] = [r[0] for r in
                                        self._read(entry["table"], [entry["identifyingColumns"]])]
        return self._instances[concept]

    # -- resolution: the same rule as lower.resolve_verb, ordinary case only -----------------

    def resolve(self, verb: str, head: str, target) -> Tuple[str, str, str]:
        cands = self.lex.verbs.get(verb.casefold(), [])
        viable = [c for c in cands if self.lex.compatible(self.lex.roles[c[1]]["player"], head)]
        if isinstance(target, cq.TypeSpec):
            narrowed = [c for c in viable
                        if self.lex.compatible(self.lex.roles[c[2]]["player"], target.concept)]
            if narrowed:
                viable = narrowed
        if len(viable) != 1:
            raise Unsupported("verb %r from %s resolves to %d fact types"
                              % (verb, head, len(viable)))
        fact, r_from, r_to = viable[0]
        if self.lex.fact_behind(head) is not None or \
                len(self.lex.concepts[fact].get("roles", [])) != 2:
            raise Unsupported("objectified or n-ary fact type")
        return fact, r_from, r_to

    # -- the semantics --------------------------------------------------------------------

    def head_of(self, spec: cq.TypeSpec) -> Tuple[List[Row], str]:
        """A typed head denotes {hd = x, tl = x} for each instance x (rule P1)."""
        if spec.denotation is not None:
            v = self.constant(spec.denotation)
            rows = [{"hd": v, "tl": v}]
        else:
            rows = [{"hd": x, "tl": x} for x in self.instances(spec.concept)]
        if spec.var:
            for r in rows:
                r[spec.var] = r["tl"]
        return rows, spec.concept

    def eval_seq(self, seq: cq.Seq, start: Optional[Tuple[List[Row], str]]):
        parts = list(seq.parts)
        if isinstance(parts[0], cq.TypeSpec):
            rows, concept = self.head_of(parts[0])
        elif isinstance(parts[0], cq.ImplicitHead):
            if start is None:
                raise Unsupported("an implicit head with nothing to inherit")
            rows, concept = [dict(r) for r in start[0]], start[1]
        else:
            raise Unsupported("head of kind %s" % type(parts[0]).__name__)
        for part in parts[1:]:
            if isinstance(part, cq.Step):
                rows, concept = self.step(rows, concept, part)
            elif isinstance(part, cq.Filter):
                rows = self.restrict(rows, concept, part)
            else:
                raise Unsupported("path part of kind %s" % type(part).__name__)
        return rows, concept

    def step(self, rows: List[Row], concept: str, part: cq.Step):
        """Concatenation (rule P-concat): join on tl = the fact's from-role."""
        if part.optional:
            raise Unsupported("OPTIONALLY")
        if not isinstance(part.target, (cq.TypeSpec, type(None))):
            raise Unsupported("a step target of kind %s" % type(part.target).__name__)
        fact, r_from, r_to = self.resolve(part.verb, concept, part.target)
        by_from: Dict[object, List[object]] = {}
        for a, b in self.population(fact, r_from, r_to):
            by_from.setdefault(a, []).append(b)
        want = None
        if isinstance(part.target, cq.TypeSpec) and part.target.denotation is not None:
            want = self.constant(part.target.denotation)
        out = []
        for r in rows:
            for nxt in by_from.get(r["tl"], ()):
                if want is not None and not _eq(nxt, want):
                    continue
                r2 = dict(r)
                r2["tl"] = nxt
                if isinstance(part.target, cq.TypeSpec) and part.target.var:
                    r2[part.target.var] = nxt
                out.append(r2)
        return out, self.lex.roles[r_to]["player"]

    def restrict(self, rows: List[Row], concept: str, part: cq.Filter) -> List[Row]:
        """A bracket restricts the position so far. One that binds a name joins (finding 80);
        one that binds nothing is a semijoin."""
        inner = part.expr
        parts = inner.parts if isinstance(inner, cq.SubExpr) else [inner]
        if len(parts) != 1:
            raise Unsupported("a bracket with several parts")
        fronts = {}
        for r in rows:
            fronts.setdefault(r["tl"], {"hd": r["tl"], "tl": r["tl"]})
        sub, _ = self.eval_any(parts[0], (list(fronts.values()), concept))
        bound = [k for k in (sub[0].keys() if sub else ()) if k not in ("hd", "tl")]
        if bound:
            by_hd: Dict[object, List[Row]] = {}
            for s in sub:
                by_hd.setdefault(s["hd"], []).append(s)
            out = []
            for r in rows:
                for s in by_hd.get(r["tl"], ()):
                    r2 = dict(r)
                    r2.update({k: s[k] for k in bound})
                    out.append(r2)
            return out
        keep = {s["hd"] for s in sub}
        return [r for r in rows if r["tl"] in keep]

    def eval_any(self, node, start):
        if isinstance(node, cq.Seq):
            return self.eval_seq(node, start)
        if isinstance(node, cq.TypeSpec):
            return self.head_of(node)
        if isinstance(node, cq.Binary):
            return self.binary(node, start)
        if isinstance(node, cq.Where):
            rows, concept = self.eval_any(node.path, start)
            return [r for r in rows if self.truth(node.condition, r)], concept
        if isinstance(node, cq.Named):
            if isinstance(node.path, (cq.Arith, cq.Constant, cq.VarRef, cq.Call)):
                if start is None:
                    raise Unsupported("a computed value with nothing to compute it over")
                rows = [dict(r) for r in start[0]]
                for r in rows:
                    r[node.name] = self.scalar(node.path, r)
                return rows, start[1]
            rows, concept = self.eval_any(node.path, start)
            for r in rows:
                r[node.name] = r["tl"]
            return rows, concept
        if isinstance(node, cq.Distinct):
            rows, concept = self.eval_any(node.path, start)
            seen, out = set(), []
            for r in rows:
                k = tuple(sorted((k, _key(v)) for k, v in r.items()))
                if k not in seen:
                    seen.add(k)
                    out.append(r)
            return out, concept
        if isinstance(node, cq.SubExpr):
            if len(node.parts) != 1:
                raise Unsupported("a parenthesised expression with several parts")
            return self.eval_any(node.parts[0], start)
        raise Unsupported("node of kind %s" % type(node).__name__)

    def binary(self, node: cq.Binary, start):
        """Fr operators (section 6.4): AND ALSO intersects fronts, BUT NOT subtracts them.
        Both operands begin at the same head, so the right is evaluated from the left's."""
        left, concept = self.eval_any(node.left, start)
        head_concept = start[1] if start is not None else self._head_concept(node.left)
        if isinstance(node.right, cq.Named) and \
                isinstance(node.right.path, (cq.Arith, cq.Constant, cq.VarRef, cq.Call)):
            # A computed element is evaluated over the left's rows, bindings and all.
            fronts = [dict(r, tl=r["hd"]) for r in left]
        else:
            heads = {}
            for r in left:
                heads.setdefault(r["hd"], {"hd": r["hd"], "tl": r["hd"]})
            fronts = list(heads.values())
        # the right operand's implicit head is the head the left started from
        right, _ = self.eval_any(node.right, (fronts, head_concept))
        if node.op == "and":
            by_hd: Dict[object, List[Row]] = {}
            for r in right:
                by_hd.setdefault(r["hd"], []).append(r)
            out = []
            for l in left:
                for r in by_hd.get(l["hd"], ()):
                    merged = dict(l)
                    merged.update({k: v for k, v in r.items() if k not in ("hd", "tl")})
                    out.append(merged)
            return out, concept
        if node.op == "butnot":
            gone = {r["hd"] for r in right}
            return [l for l in left if l["hd"] not in gone], concept
        raise Unsupported("Fr operator %r" % node.op)

    def _head_concept(self, node) -> str:
        while True:
            if isinstance(node, cq.TypeSpec):
                return node.concept
            if isinstance(node, cq.Seq):
                node = node.parts[0]
            elif isinstance(node, (cq.Where, cq.Named, cq.Distinct)):
                node = node.path
            elif isinstance(node, cq.Binary):
                node = node.left
            elif isinstance(node, cq.SubExpr):
                node = node.parts[0]
            else:
                raise Unsupported("cannot find the head of %s" % type(node).__name__)

    # -- scalars and conditions -------------------------------------------------------------

    def constant(self, c):
        if isinstance(c, cq.Constant):
            return float(c.lexical) if c.numeric else c.lexical
        raise Unsupported("a denotation of kind %s" % type(c).__name__)

    def scalar(self, node, row: Row):
        if isinstance(node, cq.Constant):
            return self.constant(node)
        if isinstance(node, cq.Aggregate):
            return self.aggregate(node)          # a whole-query scalar, item 10
        if isinstance(node, cq.SubExpr) and len(node.parts) == 1:
            return self.scalar(node.parts[0], row)
        if isinstance(node, cq.VarRef):
            if node.name not in row:
                raise Unsupported("%r is not bound here" % node.name)
            return row[node.name]
        if isinstance(node, cq.Arith):
            a, b = self.scalar(node.left, row), self.scalar(node.right, row)
            if a is None or b is None:
                return None
            a, b = float(a), float(b)
            # The parser names the operation, not the symbol; and division is real
            # (conquer-2026 item 1), which float division already is.
            return {"add": a + b, "subtract": a - b, "multiply": a * b,
                    "divide": (a / b if b else None)}[node.op]
        raise Unsupported("scalar of kind %s" % type(node).__name__)

    def truth(self, cond, row: Row) -> bool:
        if isinstance(cond, cq.Compare):
            a, b = self.scalar(cond.left, row), self.scalar(cond.right, row)
            if a is None or b is None:
                return False                       # SQL's three-valued logic: unknown is not true
            return _cmp(cond.op, a, b)
        if isinstance(cond, cq.Logical):
            vals = [self.truth(o, row) for o in cond.operands]
            return all(vals) if cond.op == "and" else any(vals) if cond.op == "or" \
                else _unsupported("logical %r" % cond.op)
        if isinstance(cond, cq.Not):
            return not self.truth(cond.operand, row)
        raise Unsupported("condition of kind %s" % type(cond).__name__)

    # -- a whole query ----------------------------------------------------------------------

    def query(self, q: cq.Query) -> List[tuple]:
        if isinstance(q.body, (cq.Aggregate, cq.Arith)):
            if q.ordering or q.limit:
                raise Unsupported("an ordered or cut scalar")
            return [(self.scalar(q.body, {}),)]
        if q.body is None:
            raise Unsupported("whole-query scalars side by side")
        rows, _ = self.eval_any(q.body, None)
        # Order (B.2's order specification), then cut (2026 item 8). Sorting a multiset does
        # not change it; a cut after a sort is the first n of that order. Ties are left in
        # the order the population came in, which is the same "no defined answer" the corpus
        # notes for ORDER BY ... LIMIT 1 (finding 83).
        for item in reversed(q.ordering):
            if item.expr is not None or item.end is not None or item.key is None:
                raise Unsupported("a computed or unnamed sort key")
            if any(item.key not in r for r in rows):
                raise Unsupported("sort key %r is not bound on every row" % item.key)
            rows.sort(key=lambda r: _sortkey(r[item.key]), reverse=(item.direction == "desc"))
        if q.limit is not None:
            if q.limit.per is not None:
                raise Unsupported("THE FIRST n PER")
            rows = rows[q.limit.offset:q.limit.offset + q.limit.count]
        if not q.projections:
            return [(r["tl"],) for r in rows]
        out = []
        for r in rows:
            out.append(tuple(self.scalar(expr, r) if expr is not None else r.get(name)
                             for name, expr in q.projections))
        return out

    def aggregate(self, agg: cq.Aggregate):
        if agg.group_by or agg.windowed or agg.ordering or agg.limit:
            raise Unsupported("GROUPED BY / WITHIN / an ordered bag")
        rows, _ = self.eval_any(agg.path, None)
        vals = [r[agg.over] if agg.over else r["tl"] for r in rows]
        vals = [v for v in vals if v is not None]
        if agg.distinct:
            vals = list({_key(v): v for v in vals}.values())
        if agg.func == "count":
            return len(vals)
        nums = [float(v) for v in vals]
        if agg.func == "sum":
            return sum(nums) if nums else None
        if agg.func == "avg":
            return sum(nums) / len(nums) if nums else None
        if agg.func == "min":
            return min(nums) if nums else None
        if agg.func == "max":
            return max(nums) if nums else None
        raise Unsupported("group function %r" % agg.func)


def _unsupported(msg):
    raise Unsupported(msg)


def _sortkey(v):
    """Nulls first, then numbers, then text -- SQLite's collation order for a mixed column."""
    if v is None:
        return (0, 0)
    try:
        return (1, float(v))
    except (TypeError, ValueError):
        return (2, str(v))


def _key(v):
    return round(v, 6) if isinstance(v, float) else v


def _eq(a, b) -> bool:
    try:
        return float(a) == float(b)
    except (TypeError, ValueError):
        return a == b


def _cmp(op, a, b) -> bool:
    try:
        a, b = float(a), float(b)
    except (TypeError, ValueError):
        pass
    return {"=": a == b, "<>": a != b, "!=": a != b, "<": a < b, "<=": a <= b,
            ">": a > b, ">=": a >= b}[op]
