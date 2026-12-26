"""A connection string as it may be shown: which server and database, never who or with what.

`list_databases` printed the DSN as configured, password included, to whatever agent asked, and
reverse.py wrote it into the report and the review file, which people commit.
"""
import re

_HOST = r"(?:[\w.\-]+|\[[0-9A-Fa-f:.]+\])?(?::\d*)?"
# The user part stops at a `?`, and nothing after the host may hold an `@`: a password that was
# not percent-encoded otherwise puts its own tail where the host should be.
_URL = re.compile(r"([A-Za-z][\w+.\-]*)://(?:[^@?]*@)?(%s(?:,%s)*)(?:/([\w.\-%%]*))?(?:[?#][^@]*)?"
                  % (_HOST, _HOST))
_PAIR = re.compile(r"(\w+)\s*=\s*('(?:\\.|[^'\\])*'|(?:\\.|[^\s'\\])*)\s*")

HIDDEN = "(connection string not shown)"


def shown(dsn):
    """`scheme://host:port/database`, or for `key=value` form the host, port and dbname. What is
    kept is listed, not what is removed, and a string that does not parse is not shown at all."""
    dsn = (dsn or "").strip()
    m = _URL.fullmatch(dsn)
    if m:
        return "%s://%s%s" % (m.group(1), m.group(2), "/" + m.group(3) if m.group(3) else "")
    if "://" in dsn or not dsn:
        return HIDDEN
    pairs, at = {}, 0
    while at < len(dsn):
        m = _PAIR.match(dsn, at)
        if not m:
            return HIDDEN
        pairs[m.group(1)] = m.group(2)
        at = m.end()
    kept = ["%s=%s" % (k, pairs[k]) for k in ("host", "port", "dbname") if pairs.get(k)]
    # `dbname` may itself be a whole connection string
    return " ".join(kept) if kept and "@" not in "".join(kept) and "://" not in "".join(kept) \
        and "password" not in "".join(kept) else HIDDEN
