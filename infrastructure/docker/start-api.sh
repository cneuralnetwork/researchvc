#!/bin/sh
# Container entrypoint for single-process deployments (e.g. Render free plan): migrate, then serve.
set -e
cd /srv
alembic upgrade head
exec rvc-api
