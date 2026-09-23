#!/bin/sh
# Restore the reference material that is downloaded rather than authored here. The analysis
# notes in this folder are authored here and versioned; the sources they cite are not -- the
# two below are fetched, and the transcription of the report is kept locally (README.md).
#
#   the report   H.A. Proper, ConQuer-92, Asymetrix Report 94-5 (arXiv:2105.11926)
#   the metamodel  NORMA's ORM2Core.xsd and friends, zlib/libpng licence -- see
#                  orm-metamodel.md for the licence text and what each file is
set -e
here=$(cd "$(dirname "$0")" && pwd)

[ -f "$here/2105.11926v1.pdf" ] || {
  echo "fetch  the ConQuer-92 report"
  curl -sfL -o "$here/2105.11926v1.pdf" "https://arxiv.org/pdf/2105.11926v1"
}

mkdir -p "$here/orm-metamodel"
base="https://raw.githubusercontent.com/ormsolutions/NORMA/main"
for f in "ORMModel/ObjectModel/ORM2Core.xsd:ORM2Core.xsd" \
         "ORMModel/Load/ORM2Root.xsd:ORM2Root.xsd" \
         "Documentation/ORMCoreMetaModel.orm:ORMCoreMetaModel.orm" \
         "Documentation/OrmMetaModel.orm:OrmMetaModel.orm"; do
  src=${f%%:*}; dst=${f##*:}
  [ -f "$here/orm-metamodel/$dst" ] || {
    echo "fetch  $dst"
    curl -sfL -o "$here/orm-metamodel/$dst" "$base/$src"
  }
done
ls -la "$here/orm-metamodel"
