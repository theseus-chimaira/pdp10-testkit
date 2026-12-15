#!/bin/sh
set -eu
. "$(dirname "$0")/aap-direct-testlib.sh"
aap_direct_run pulse-cancel
echo 'AAP delta queue cancellation: PASS'
