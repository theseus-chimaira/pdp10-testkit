#!/bin/sh
# External implementation: no current in-tree UTF-9 converter.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
: "${UTF9_S6REC:?set UTF9_S6REC to the external executable}"
: "${S6REC_UTF9:?set S6REC_UTF9 to the external executable}"
: "${UTF9_FILE:?set UTF9_FILE to the external executable}"
exec python3 "$here/test-s6rec-utf9.py" "$UTF9_S6REC" "$S6REC_UTF9" "$UTF9_FILE"
