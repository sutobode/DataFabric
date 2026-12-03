#!/bin/bash
# Render spark-defaults.conf from env (secrets stay in .env), then run the Spark Connect server
# in local mode (ADR 0007). Iceberg catalog "lakehouse" -> Polaris REST, data on SeaweedFS.
set -euo pipefail
CONF="${SPARK_HOME}/conf/spark-defaults.conf"
cat > "$CONF" <<CONF
spark.master                                   local[${SPARK_LOCAL_CORES:-4}]
spark.driver.memory                            ${SPARK_DRIVER_MEMORY:-2g}
spark.sql.shuffle.partitions                   ${SPARK_SHUFFLE_PARTITIONS:-8}
spark.sql.session.timeZone                     UTC
spark.ui.port                                  4040
spark.connect.grpc.binding.port                15002
spark.sql.extensions                           org.apache.iceberg.spark.extensions.IcebergSparkSessionExtensions
spark.sql.defaultCatalog                       lakehouse
spark.sql.catalog.lakehouse                    org.apache.iceberg.spark.SparkCatalog
spark.sql.catalog.lakehouse.type               rest
spark.sql.catalog.lakehouse.uri                ${POLARIS_URI}
spark.sql.catalog.lakehouse.warehouse          ${POLARIS_CATALOG}
spark.sql.catalog.lakehouse.credential         ${POLARIS_CLIENT_ID}:${POLARIS_CLIENT_SECRET}
spark.sql.catalog.lakehouse.scope              PRINCIPAL_ROLE:ALL
spark.sql.catalog.lakehouse.token-refresh-enabled true
spark.sql.catalog.lakehouse.io-impl            org.apache.iceberg.aws.s3.S3FileIO
spark.sql.catalog.lakehouse.s3.endpoint        ${S3_ENDPOINT}
spark.sql.catalog.lakehouse.s3.path-style-access true
spark.sql.catalog.lakehouse.s3.access-key-id   ${S3_ACCESS_KEY}
spark.sql.catalog.lakehouse.s3.secret-access-key ${S3_SECRET_KEY}
spark.sql.catalog.lakehouse.client.region      ${S3_REGION}
spark.hadoop.fs.s3a.endpoint                   ${S3_ENDPOINT}
spark.hadoop.fs.s3a.endpoint.region            ${S3_REGION}
spark.hadoop.fs.s3a.path.style.access          true
spark.hadoop.fs.s3a.connection.ssl.enabled     false
spark.hadoop.fs.s3a.access.key                 ${S3_ACCESS_KEY}
spark.hadoop.fs.s3a.secret.key                 ${S3_SECRET_KEY}
spark.hadoop.fs.s3a.aws.credentials.provider   org.apache.hadoop.fs.s3a.SimpleAWSCredentialsProvider
spark.hadoop.fs.s3a.impl                       org.apache.hadoop.fs.s3a.S3AFileSystem
CONF
chmod 600 "$CONF"
exec "${SPARK_HOME}/sbin/start-connect-server.sh"
