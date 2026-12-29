#!/bin/sh
# Apply migrations, optionally load the demo workspace, then start the server.
set -eu

alembic upgrade head

if [ "${SEED_DEMO:-false}" = "true" ]; then
  python -m app.seed
fi

exec "$@"
