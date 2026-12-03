# Spark 4.1.4 + Python 3.11 (the official apache/spark image ships without Python).
# JDK 17 and the Spark distribution are copied from the official image; JARs come from Maven Central.
ARG SPARK_BASE_IMAGE=apache/spark:4.1.4-scala2.13-java17-ubuntu
ARG PYTHON_IMAGE=python:3.11-slim
FROM ${SPARK_BASE_IMAGE} AS spark

FROM ${PYTHON_IMAGE}
ARG ICEBERG_VERSION=1.12.0
ARG HADOOP_AWS_VERSION=3.4.2
ARG SPARK_VERSION=4.1.4
ARG KAFKA_CLIENTS_VERSION=3.9.1
ARG COMMONS_POOL2_VERSION=2.12.1
# Must equal the AWS SDK v2 version bundled in iceberg-aws-bundle (hadoop-aws s3a needs the transfer manager).
ARG AWS_SDK_VERSION=2.54.17

ENV JAVA_HOME=/opt/java/openjdk \
    SPARK_HOME=/opt/spark \
    PYSPARK_PYTHON=python3 \
    SPARK_NO_DAEMONIZE=1
ENV PATH="${JAVA_HOME}/bin:${SPARK_HOME}/bin:${SPARK_HOME}/sbin:${PATH}"

RUN apt-get update \
 && apt-get install -y --no-install-recommends procps tini curl \
 && rm -rf /var/lib/apt/lists/*

COPY --from=spark /opt/java/openjdk /opt/java/openjdk
COPY --from=spark /opt/spark /opt/spark

RUN set -eux; M=https://repo1.maven.org/maven2; cd /opt/spark/jars; \
  for a in \
    org/apache/iceberg/iceberg-spark-runtime-4.1_2.13/${ICEBERG_VERSION}/iceberg-spark-runtime-4.1_2.13-${ICEBERG_VERSION}.jar \
    org/apache/iceberg/iceberg-aws-bundle/${ICEBERG_VERSION}/iceberg-aws-bundle-${ICEBERG_VERSION}.jar \
    org/apache/hadoop/hadoop-aws/${HADOOP_AWS_VERSION}/hadoop-aws-${HADOOP_AWS_VERSION}.jar \
    org/apache/spark/spark-sql-kafka-0-10_2.13/${SPARK_VERSION}/spark-sql-kafka-0-10_2.13-${SPARK_VERSION}.jar \
    org/apache/spark/spark-token-provider-kafka-0-10_2.13/${SPARK_VERSION}/spark-token-provider-kafka-0-10_2.13-${SPARK_VERSION}.jar \
    org/apache/kafka/kafka-clients/${KAFKA_CLIENTS_VERSION}/kafka-clients-${KAFKA_CLIENTS_VERSION}.jar \
    org/apache/commons/commons-pool2/${COMMONS_POOL2_VERSION}/commons-pool2-${COMMONS_POOL2_VERSION}.jar \
    software/amazon/awssdk/s3-transfer-manager/${AWS_SDK_VERSION}/s3-transfer-manager-${AWS_SDK_VERSION}.jar \
    software/amazon/awssdk/apache-client/${AWS_SDK_VERSION}/apache-client-${AWS_SDK_VERSION}.jar ; \
  do \
    f=$(basename "$a"); curl -fsSL --retry 5 -o "$f" "$M/$a"; \
    curl -fsSL --retry 5 "$M/$a.sha1" | awk '{print $1"  '"$f"'"}' | sha1sum -c -; \
  done

# Python side of pyspark (for Python UDFs / mapInPandas executed by the server) + signal libs.
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt \
 && ln -s "$(ls /opt/spark/python/lib/py4j-*.zip)" /opt/spark/python/lib/py4j.zip
ENV PYTHONPATH=/opt/spark/python:/opt/spark/python/lib/py4j.zip

RUN groupadd --gid 185 spark && useradd --uid 185 --gid 185 --home-dir /opt/spark/work-dir spark \
 && mkdir -p /opt/spark/work-dir /opt/spark/conf /tmp/spark-events \
 && chown -R spark:spark /opt/spark/work-dir /opt/spark/conf /tmp/spark-events
COPY entrypoint.sh /opt/entrypoint.sh
USER spark
WORKDIR /opt/spark/work-dir
ENTRYPOINT ["/usr/bin/tini", "--", "bash", "/opt/entrypoint.sh"]
