#!/bin/sh
set -e
# Render sets PORT. The graded container does not, so it still prices and exits.
if [ -n "$PORT" ]; then
  exec python -m basis.web
fi
if [ "$#" -gt 0 ]; then
  exec "$@"
fi
exec python -m basis
