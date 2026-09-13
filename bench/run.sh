#!/bin/sh
# Reverse engineer the benchmark databases, then score both arms against the gold SQL.
set -e
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/.." && pwd)
bird=${1:-$here/bird}
dbs="$bird/minidev/MINIDEV/dev_databases"

[ -d "$dbs" ] || "$here/fetch.sh" "$bird"
mkdir -p "$here/models"

# Every dev database, with rule 9 applied (--infer-fks) and the value domains the data
# supports put on the value types (--infer-domains), so the schema listing tells a query
# author how a code is spelled instead of leaving them to probe for it.
# debit_card_specializing declares no
# foreign keys at all, and without the guess half its questions cannot be asked. Each
# inferred key is listed in the database's report as the guess it is.
for db in "$dbs"/*/; do
  db=$(basename "$db")
  python3 "$root/reverse/reverse.py" "$dbs/$db/$db.sqlite" -o "$here/models" -n "$db" \
          --infer-fks --infer-domains || true
done

# The semantic-layer arms read a merged model, not the base one. Rebuilt from the tracked
# fragments here so a clone can reproduce those arms too.
"$root/bench/pilot/semantic/build.sh" || echo "semantic models not rebuilt (see the output above)"

for cases in california toxicology; do
  echo
  echo "=== $cases ==="
  python3 "$here/harness.py" "$here/$cases.json" --db-dir "$dbs" --models-dir "$here/models"
done
