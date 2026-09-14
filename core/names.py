#!/usr/bin/env python3
"""How a schema spells things: camelCase, snake_case, plurals, abbreviations.

One place, because there were two. `reverse/derive.py` has understood `InvoiceLineId`,
`dept_code` and `emp` for `employee` since rule 10 was written -- that knowledge is how a
column becomes a concept name. `conquer/link.py` then grew its own splitter and its own
stemmer for schema linking, and the private stemmer was immediately wrong in a way the shared
one is not: it took `employees` to `employe` while `Employee` stayed `Employee`, so the one
word a question and a model had in common stopped matching.

Nothing here is specific to either direction. A name is split the same way whether it is being
turned into a concept or matched against a question, so both import from here.
"""

from __future__ import annotations

import re
from typing import List

_SEPARATOR = re.compile(r"[^0-9a-zA-Z]+")
_HUMP = re.compile(r"[A-Z]+(?![a-z])|[A-Z][a-z0-9]*|[a-z0-9]+")


def words(name: str) -> List[str]:
    """Split on separators and on CamelCase humps. `InvoiceLineId` -> [Invoice, Line, Id],
    `dept_code` -> [dept, code], `CustomerTypeID` -> [Customer, Type, ID]."""
    out = []
    for chunk in _SEPARATOR.split(name or ""):
        out.extend(_HUMP.findall(chunk))
    return out


def pascal(name: str) -> str:
    out = []
    for w in words(name):
        out.append(w if (w.isupper() and len(w) <= 3) else w[:1].upper() + w[1:].lower())
    return "".join(out) or "X"


def singular(name: str) -> str:
    low = (name or "").casefold()
    for suffix, repl in (("ies", "y"), ("ches", "ch"), ("shes", "sh"),
                         ("sses", "ss"), ("xes", "x"), ("zes", "z")):
        if low.endswith(suffix):
            return name[: -len(suffix)] + repl
    if low.endswith("s") and not low.endswith("ss") and not low.endswith("us"):
        return name[:-1]
    return name


def is_abbrev(short: str, long: str) -> bool:
    """`emp` for `employee` (a prefix), `dept` for `department` (a contraction: d-e-p-t are
    in order but not contiguous, since `department` starts `depa`).

    Subsequence with a matching first letter, three characters minimum -- below that every
    column prefix in the schema matches something. Still a guess: `dot` is a subsequence of
    `department` too. Every name derived from one is reported.
    """
    s, l = (short or "").casefold(), (long or "").casefold()
    if len(s) < 3 or len(s) >= len(l) or s[0] != l[0]:
        return False
    it = iter(l)
    return all(ch in it for ch in s)
