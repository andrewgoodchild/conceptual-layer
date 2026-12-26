#!/usr/bin/env python3
"""What of a connection string is shown. The password is `hunter2` in every case, sometimes
badly escaped, and no case may let any part of it through.

    test_dsn.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import dsn                                                              # noqa: E402

CASES = [
    ("postgresql://ann:hunter2@db.example.com:5432/sales", "postgresql://db.example.com:5432/sales"),
    ("postgresql+psycopg://ann:hunter2@h/sales?sslmode=require", "postgresql+psycopg://h/sales"),
    ("postgresql://h/sales?user=ann&password=hunter2", "postgresql://h/sales"),
    ("postgresql://ann:hunter2@[::1]:5432/sales", "postgresql://[::1]:5432/sales"),
    ("postgresql://ann:hunter2@h1:1,h2:2/sales", "postgresql://h1:1,h2:2/sales"),
    ("postgresql:///sales", "postgresql:///sales"),
    ("postgresql://localhost", "postgresql://localhost"),
    # not percent-encoded, as people write them
    ("postgresql://ann:hun/ter2@h/sales", "postgresql://h/sales"),
    ("postgresql://ann:hun#ter2@h/sales", "postgresql://h/sales"),
    ("postgresql://ann:hun@ter2@h/sales", dsn.HIDDEN),
    ("postgresql://ann:hun?ter2@h/sales", dsn.HIDDEN),
    ("postgresql://h/sales?password=hun@ter2", dsn.HIDDEN),
    # libpq's other form
    ("host=h port=5432 dbname=sales user=ann password=hunter2", "host=h port=5432 dbname=sales"),
    ("host=h password='hun ter2 dbname=x' dbname=sales", "host=h dbname=sales"),
    ("host = h password = hunter2", "host=h"),
    ("user=ann password=hunter2", dsn.HIDDEN),
    ("dbname='postgresql://ann:hunter2@h/sales'", dsn.HIDDEN),
    ("host=h password='hunter2", dsn.HIDDEN),
    ("hunter2", dsn.HIDDEN),
    ("", dsn.HIDDEN),
    (None, dsn.HIDDEN),
]


def main():
    failed = 0
    for given, want in CASES:
        got = dsn.shown(given)
        ok = got == want and not any(p in got for p in ("hunter2", "ter2", "hun", "ann"))
        failed += not ok
        print("%-5s %s%s" % ("ok" if ok else "FAIL", want if ok else given,
                             "" if ok else "\n        got %s, expected %s" % (got, want)))
    print("\n%d passed, %d failed, %d total" % (len(CASES) - failed, failed, len(CASES)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
