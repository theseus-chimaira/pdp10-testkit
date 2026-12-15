#!/bin/sh
# External implementation: no current in-tree UTF-9 converter.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
: "${UTF9_FILE:?set UTF9_FILE to the external executable}"
: "${UTF9_S6REC:?set UTF9_S6REC to the external executable}"
: "${CSIX:?set CSIX to the external executable}"
exec python3 "$here/test-utf9-s6rec.py" "$UTF9_FILE" "$UTF9_S6REC" "$CSIX"
