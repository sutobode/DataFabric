# Utility image for one-shot init jobs and integration tests (Python 3.11, boto3, Spark Connect + Trino clients).
ARG PYTHON_IMAGE=python:3.11-slim
FROM ${PYTHON_IMAGE}
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
WORKDIR /opt/toolbox
COPY scripts/ /opt/toolbox/
RUN useradd --create-home --uid 10001 toolbox
USER toolbox
ENTRYPOINT ["python", "-u"]
