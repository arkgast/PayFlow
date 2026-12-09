#!/bin/sh
# Runs migrations, then replaces itself with the container command.
# set -e: a failed migration stops the container instead of serving on a stale schema.
# exec: the command becomes PID 1 and receives SIGTERM directly.
# Single-replica only: Django does not lock around migrate, so concurrent replicas can race.
set -eu

python manage.py migrate --noinput
python manage.py createcachetable

exec "$@"
