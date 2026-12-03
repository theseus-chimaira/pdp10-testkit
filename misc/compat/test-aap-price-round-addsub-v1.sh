#!/bin/sh
set -eu
exec sh "$(dirname "$0")/test-aap-price-round-v1.sh" addsub
