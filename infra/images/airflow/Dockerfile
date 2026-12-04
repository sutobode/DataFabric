# Airflow 3.4 (standalone: api-server + scheduler + dag-processor + triggerer in one container)
# + ingestion tooling (7zip for NCHS Deflate64 zips, Spark Connect client, GX Core, Trino client)
# + dbt (Trino adapter) for Silver/Gold ELT, in its own virtualenv so its pins never fight
# Airflow's. One image for orchestration, ingestion and transforms to keep RAM minimal (ADR 0007).
ARG AIRFLOW_IMAGE=apache/airflow:3.4.0-python3.11
FROM ${AIRFLOW_IMAGE}
ARG AIRFLOW_VERSION=3.4.0
USER root
RUN apt-get update \
 && apt-get install -y --no-install-recommends 7zip \
 && rm -rf /var/lib/apt/lists/*
RUN python -m venv /opt/dbt-venv && chown -R airflow: /opt/dbt-venv \
 && ln -s /opt/dbt-venv/bin/dbt /usr/local/bin/dbt
USER airflow
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir "apache-airflow==${AIRFLOW_VERSION}" -r /tmp/requirements.txt
COPY requirements-dbt.txt /tmp/requirements-dbt.txt
RUN /opt/dbt-venv/bin/pip install --no-cache-dir -r /tmp/requirements-dbt.txt
ENV PYTHONPATH=/opt/datafabric
