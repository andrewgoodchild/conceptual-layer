#!/usr/bin/env python3
"""Does anything the compiler accepts go unrecorded in the documents?

Three documents describe this language and none of them is generated from the code:

    reference/conquer-92-grammar.ebnf   ConQuer-92 as Proper published it, appendices A and B
    core/conquer-2026.md               what this project added, and why
    conquer/primer.md                  the one page a query writer is given

A language grows by someone adding a keyword to a table in `parser.py`, and nothing has ever
noticed when the documents did not follow. This is that check, as a test: every multi-word
phrase the parser will recognise has to appear in the original grammar or in one of the two
documents, and every function in the standard library that is not an operator or an internal
has to be named in the primer. A writer cannot use what nothing tells them exists -- one
reported string concatenation as impossible because the primer's function list omitted
`concat`, and it had always worked (finding 99).

Adding a keyword and documenting it are now one task, because leaving the second undone fails.

    test_spec.py [-v]
"""

import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "reverse"))

import parser as parser_mod       # noqa: E402
import derive as derive_mod       # noqa: E402

DOCS = {
    "grammar": os.path.join(ROOT, "reference", "conquer-92-grammar.ebnf"),
    "spec": os.path.join(ROOT, "core", "conquer-2026.md"),
    "primer": os.path.join(ROOT, "conquer", "primer.md"),
}

# Operators are spelled as symbols and read as such; the primer documents `+ - * /` rather
# than `add`. These three are the mapping's business, never written by a query author.
OPERATOR_ONLY = {"add", "subtract", "multiply", "divide", "negate", "concat"}
INTERNAL = {"jsonPath", "castNumber", "castInteger"}
# Group functions a query names by keyword (`THE SUM OF`), checked as phrases instead.
BY_KEYWORD = {"count", "sum", "min", "max", "avg", "list", "median", "rank", "lag"}


def phrases():
    """Every multi-word upper-case phrase the parser will recognise."""
    out = set()
    for table in ("AGGREGATES", "FR_SET", "SET_OP", "SET_CMP", "VALUE_CMP", "LOGIC",
                  "UNLOWERED"):
        out |= {k for k in getattr(parser_mod, table, {}) if re.match(r"^[A-Z][A-Z ]*$", k)}
    src = open(os.path.join(HERE, "..", "parser.py")).read()
    for call in re.finditer(r"(?:try_phrase|at_phrase)\(([^)]*)\)", src):
        out |= set(re.findall(r'"([A-Z][A-Z ]*)"', call.group(1)))
    return {p for p in out if len(p) > 1}


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args(argv)

    text = {k: open(v).read() for k, v in DOCS.items()}
    passed = failed = 0

    for phrase in sorted(phrases()):
        where = [k for k, t in text.items() if phrase in t]
        if where:
            passed += 1
            if args.verbose:
                print("ok    %-30s %s" % (phrase, ", ".join(where)))
        else:
            failed += 1
            print("FAIL  %-30s the parser accepts this and no document names it" % phrase)

    lib = derive_mod.standard_functions("sqlite")
    for f in lib:
        name = f["id"].split(".")[-1]
        if name in OPERATOR_ONLY or name in INTERNAL or name in BY_KEYWORD:
            continue
        if name in text["primer"]:
            passed += 1
            if args.verbose:
                print("ok    %-30s primer" % name)
        else:
            failed += 1
            print("FAIL  %-30s in the function library and not named in the primer" % name)

    # The other direction: a function the primer promises had better exist. A primer that
    # names something absent is worse than one that omits something present.
    have = {f["id"].split(".")[-1] for f in lib}
    promised = re.search(r"\*\*12 — functions\*\*:(.+?)A boolean", text["primer"], re.S)
    if promised:
        for name in re.findall(r"[a-z_]+", promised.group(1)):
            if name in ("a", "b", "c", "if", "function", "stands", "alone", "as", "condition",
                        "call", "them", "by", "name", "joins", "two", "strings", "and",
                        "there", "is", "no", "infix", "the", "or"):
                continue
            if name in have:
                passed += 1
            else:
                failed += 1
                print("FAIL  %-30s the primer names it and the library has no such function"
                      % name)

    print("\n%d passed, %d failed, %d total" % (passed, failed, passed + failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
