# Apache Superset 6.1 (Apache-2.0) for the M6 dashboards (ADR 0008, post-MVP, profile `bi`).
# Adds the Trino driver (Apache-2.0) to query the lakehouse and psycopg2 (LGPL-3.0) for the
# metadata database `superset` in PostgreSQL. No Redis/Celery: one gunicorn worker (RAM, ADR 0007).
ARG SUPERSET_IMAGE=apache/superset:6.1.0-py311
FROM ${SUPERSET_IMAGE}
USER root
RUN uv pip install --no-cache --python /app/.venv/bin/python \
      "trino[sqlalchemy]==0.340.0" "psycopg2-binary==2.9.10"
USER superset
