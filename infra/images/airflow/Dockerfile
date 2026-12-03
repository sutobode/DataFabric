# Airflow 3.4 (standalone: api-server + scheduler + dag-processor + triggerer in one container)
# + ingestion tooling (7zip for NCHS Deflate64 zips, Spark Connect client, GX Core, Trino client).
# One image for orchestration AND ingestion tasks to keep RAM minimal (ADR 0007).
ARG AIRFLOW_IMAGE=apache/airflow:3.4.0-python3.11
FROM ${AIRFLOW_IMAGE}
ARG AIRFLOW_VERSION=3.4.0
USER root
RUN apt-get update \
 && apt-get install -y --no-install-recommends 7zip \
 && rm -rf /var/lib/apt/lists/*
USER airflow
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir "apache-airflow==${AIRFLOW_VERSION}" -r /tmp/requirements.txt
ENV PYTHONPATH=/opt/datafabric
