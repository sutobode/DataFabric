"""Build a snapshot-pinned, create-only TPEHG signal Gold candidate."""

# SQL identifiers are constants or assembled from validated isolated schema names.
# ruff: noqa: S608, S603

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

SILVER_NAMESPACE = "silver_030"
PACKAGE_SHA256 = "994c4d95def5a02ab62a30d6c688e537b058685ba0bd7546e2601a7eb1931850"
SNAPSHOTS = {
    "signal_record": 2330340160857076772,
    "signal_sample": 2064890195327157217,
}
SOURCE_RELATIONS = {
    "signal_record": "lakehouse.silver_030.signal_record",
    "signal_sample": "lakehouse.silver_030.signal_sample",
}
PRODUCTS = (
    "dim_signal_channel",
    "fact_signal_record",
    "fact_signal_sample",
    "mart_signal_record_profile",
    "mart_signal_quality_coverage",
    "mart_signal_window_summary",
)
WINDOW_SECONDS = 60
SAMPLES_PER_SECOND = 20
EXPECTED_RECORDS = 300
EXPECTED_SAMPLES = 63_444
EXPECTED_CHANNELS = (
    "1",
    "1_DOCFILT-4-0.08-4",
    "1_DOCFILT-4-0.3-3",
    "1_DOCFILT-4-0.3-4",
    "2",
    "2_DOCFILT-4-0.08-4",
    "2_DOCFILT-4-0.3-3",
    "2_DOCFILT-4-0.3-4",
    "3",
    "3_DOCFILT-4-0.08-4",
    "3_DOCFILT-4-0.3-3",
    "3_DOCFILT-4-0.3-4",
)
RECORD_COLUMNS = (
    ("record_id", "varchar"),
    ("source_system", "varchar"),
    ("country_iso3", "varchar"),
    ("gestational_age_at_birth_weeks", "double"),
    ("is_preterm", "boolean"),
    ("ga_method", "varchar"),
    ("gestational_age_at_recording_weeks", "double"),
    ("recording_group", "varchar"),
    ("mother_age_years", "double"),
    ("mother_age_years_status", "varchar"),
    ("parity", "double"),
    ("parity_status", "varchar"),
    ("prior_abortions", "double"),
    ("prior_abortions_status", "varchar"),
    ("mother_weight_kg", "double"),
    ("mother_weight_kg_status", "varchar"),
    ("hypertension", "boolean"),
    ("hypertension_status", "varchar"),
    ("diabetes", "boolean"),
    ("diabetes_status", "varchar"),
    ("bleeding_first_trimester", "boolean"),
    ("bleeding_first_trimester_status", "varchar"),
    ("bleeding_second_trimester", "boolean"),
    ("bleeding_second_trimester_status", "varchar"),
    ("smoker", "boolean"),
    ("smoker_status", "varchar"),
    ("placental_position", "varchar"),
    ("cervical_funneling", "boolean"),
    ("n_signals", "integer"),
    ("sampling_frequency_hz", "double"),
    ("n_samples", "integer"),
    ("duration_seconds", "double"),
    ("dat_file", "varchar"),
    ("dat_sha256", "varchar"),
    ("streamed_seconds", "bigint"),
    ("is_stream_complete", "boolean"),
    ("_source_version", "varchar"),
    ("_source_file", "varchar"),
    ("_batch_id", "varchar"),
    ("silver_contract_version", "varchar"),
    ("_silver_loaded_at", "timestamp(6) with time zone"),
)
SAMPLE_COLUMNS = (
    ("record_id", "varchar"),
    ("second_index", "integer"),
    ("signal_name", "varchar"),
    ("start_sample", "integer"),
    ("sampling_frequency_hz", "double"),
    ("adc_values", "array(integer)"),
    ("values_mv", "array(double)"),
    ("n_samples", "bigint"),
    ("is_filtered", "boolean"),
    ("in_filter_transient", "boolean"),
    ("replay_session", "varchar"),
    ("n_deliveries", "bigint"),
    ("kafka_timestamp", "timestamp(6) with time zone"),
    ("_batch_id", "varchar"),
    ("source_system", "varchar"),
    ("silver_contract_version", "varchar"),
    ("_silver_loaded_at", "timestamp(6) with time zone"),
)
Query = Callable[[str], list[tuple[Any, ...]]]


def validate_candidate_schema(schema: str) -> None:
    if not re.fullmatch(r"gold_test_tpehg_signal_030_[0-9]{2}", schema):
        raise ValueError("Only a fresh gold_test_tpehg_signal_030_NN schema is allowed")


def validate_code_commit(code_commit: str) -> None:
    if not re.fullmatch(r"[0-9a-f]{40}", code_commit):
        raise ValueError("A full Git commit hash is required for durable evidence")


def channel_metadata(
    signal_name: str, is_filtered: bool, sampling_frequency_hz: float
) -> dict[str, Any]:
    match = re.fullmatch(r"([123])(?:_(DOCFILT-.+))?", signal_name)
    if match is None or bool(match.group(2)) != is_filtered or sampling_frequency_hz != 20.0:
        raise ValueError(f"Unrecognized TPEHG channel metadata: {signal_name}")
    number = int(match.group(1))
    labels = {1: ("S1", "E2-E1"), 2: ("S2", "E2-E3"), 3: ("S3", "E4-E3")}
    label, electrode_pair = labels[number]
    return {
        "signal_name": signal_name,
        "channel_number": number,
        "channel_label": label,
        "electrode_pair": electrode_pair,
        "is_filtered": is_filtered,
        "filter_specification": match.group(2) or "unfiltered",
        "sampling_frequency_hz": sampling_frequency_hz,
        "raw_unit": "ADC_count",
        "physical_unit": "mV",
    }


def validate_completed_dbt_build(results: dict[str, Any]) -> dict[str, int]:
    entries = results.get("results", [])
    models = {
        entry["unique_id"].split(".")[-1]
        for entry in entries
        if entry["unique_id"].startswith("model.") and entry["status"] == "success"
    }
    tests = [entry for entry in entries if entry["unique_id"].startswith("test.")]
    if models != set(PRODUCTS) or not tests or any(entry["status"] != "pass" for entry in tests):
        raise ValueError(
            "All six TPEHG models and every selected dbt test must pass; "
            f"models={sorted(models)}, tests={len(tests)}"
        )
    return {"successful_models": len(models), "passing_tests": len(tests)}


def _json_default(value: object) -> str:
    if isinstance(value, (datetime, Path, Decimal)):
        return value.isoformat() if isinstance(value, datetime) else str(value)
    raise TypeError(f"Cannot serialize {type(value).__name__} to JSON")


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _quote(identifier: str) -> str:
    if not re.fullmatch(r"[a-z0-9_]+(?:\$refs)?", identifier):
        raise ValueError(f"Unsafe SQL identifier: {identifier}")
    return f'"{identifier}"'


def _capture_heads(query: Query) -> dict[str, int]:
    tables = query(
        "SELECT table_schema,table_name FROM lakehouse.information_schema.tables "
        "WHERE table_catalog='lakehouse' AND table_type='BASE TABLE' "
        "AND (table_schema IN ('silver','silver_030','gold') "
        "OR substr(table_schema,1,5)='gold_') ORDER BY 1,2"
    )
    heads: dict[str, int] = {}
    for schema, table in tables:
        refs = query(
            f"SELECT snapshot_id FROM {_quote(str(schema))}."
            f"{_quote(str(table) + '$refs')} WHERE name='main'"
        )
        if len(refs) != 1:
            raise RuntimeError(f"Could not capture Iceberg main head: {schema}.{table}")
        heads[f"{schema}.{table}"] = int(refs[0][0])
    return heads


def _capture_input(query: Query, table: str) -> dict[str, Any]:
    expected_columns = RECORD_COLUMNS if table == "signal_record" else SAMPLE_COLUMNS
    expected_snapshot = SNAPSHOTS[table]
    current_head = query(
        f"SELECT snapshot_id FROM {_quote(SILVER_NAMESPACE)}."
        f"{_quote(table + '$refs')} WHERE name='main'"
    )
    if current_head != [(expected_snapshot,)]:
        raise RuntimeError(f"Reviewed Silver head changed for {table}: {current_head}")
    columns = query(
        "SELECT column_name,data_type FROM lakehouse.information_schema.columns "
        f"WHERE table_schema='{SILVER_NAMESPACE}' AND table_name='{table}' "
        "ORDER BY ordinal_position"
    )
    if columns != list(expected_columns):
        raise ValueError(f"Silver schema changed for {table}: {columns}")
    versions = query(
        f"SELECT DISTINCT silver_contract_version FROM "
        f"{SOURCE_RELATIONS[table]} FOR VERSION AS OF {expected_snapshot}"
    )
    if versions != [("0.3.0",)]:
        raise ValueError(f"Silver contract mismatch for {table}: {versions}")
    row_count = query(
        f"SELECT COUNT(*) FROM {SOURCE_RELATIONS[table]} FOR VERSION AS OF {expected_snapshot}"
    )[0][0]
    return {
        "relation": SOURCE_RELATIONS[table],
        "snapshot_id": expected_snapshot,
        "row_count": row_count,
        "columns": columns,
        "schema_sha256": hashlib.sha256(json.dumps(columns).encode()).hexdigest(),
        "contract_versions": versions,
    }


def _source_profile(query: Query) -> dict[str, Any]:
    record = f"{SOURCE_RELATIONS['signal_record']} FOR VERSION AS OF {SNAPSHOTS['signal_record']}"
    sample = f"{SOURCE_RELATIONS['signal_sample']} FOR VERSION AS OF {SNAPSHOTS['signal_sample']}"
    record_totals = query(
        "SELECT COUNT(*),COUNT(DISTINCT record_id),COUNT_IF(is_preterm),"
        "COUNT_IF(NOT is_preterm),COUNT_IF(streamed_seconds>0),COUNT_IF(is_stream_complete),"
        "SUM(streamed_seconds),MIN(sampling_frequency_hz),MAX(sampling_frequency_hz),"
        "MIN(n_samples),MAX(n_samples),MIN(duration_seconds),MAX(duration_seconds),"
        "COUNT(DISTINCT _source_version),COUNT(DISTINCT silver_contract_version),"
        "SUM(n_samples*n_signals) "
        f"FROM {record}"
    )[0]
    record_status = query(
        f"SELECT is_stream_complete,streamed_seconds,COUNT(*) FROM {record} "
        "GROUP BY 1,2 ORDER BY 1,2"
    )
    label_distribution = query(
        f"SELECT is_preterm,recording_group,COUNT(*) FROM {record} GROUP BY 1,2 ORDER BY 1,2"
    )
    clinical_missingness = query(
        "SELECT COUNT_IF(mother_age_years_status='unknown'),"
        "COUNT_IF(parity_status='unknown'),COUNT_IF(prior_abortions_status='unknown'),"
        "COUNT_IF(mother_weight_kg_status='unknown'),COUNT_IF(hypertension_status='unknown'),"
        "COUNT_IF(diabetes_status='unknown'),COUNT_IF(bleeding_first_trimester_status='unknown'),"
        "COUNT_IF(bleeding_second_trimester_status='unknown'),COUNT_IF(smoker_status='unknown') "
        f"FROM {record}"
    )[0]
    streamed_records = query(
        "SELECT record_id,is_preterm,recording_group,gestational_age_at_recording_weeks,"
        "n_samples,duration_seconds,streamed_seconds,is_stream_complete,n_signals,"
        "sampling_frequency_hz FROM "
        f"{record} WHERE streamed_seconds>0 ORDER BY record_id"
    )
    sample_totals = query(
        "SELECT COUNT(*),COUNT(DISTINCT record_id),COUNT(DISTINCT signal_name),"
        "MIN(second_index),MAX(second_index),MIN(sampling_frequency_hz),"
        "MAX(sampling_frequency_hz),MIN(start_sample),MAX(start_sample),"
        "MIN(n_samples),MAX(n_samples),SUM(n_samples),"
        "COUNT_IF(CARDINALITY(adc_values)<>n_samples),"
        "COUNT_IF(CARDINALITY(values_mv)<>n_samples),"
        "COUNT_IF(CARDINALITY(FILTER(values_mv,x->x IS NULL))>0),"
        "COUNT_IF(in_filter_transient) "
        f"FROM {sample}"
    )[0]
    channel_coverage = query(
        "SELECT signal_name,is_filtered,COUNT(*),COUNT(DISTINCT record_id),"
        "MIN(second_index),MAX(second_index),COUNT(DISTINCT second_index),"
        "MIN(n_samples),MAX(n_samples),SUM(n_samples),COUNT_IF(in_filter_transient) "
        f"FROM {sample} GROUP BY 1,2 ORDER BY 1"
    )
    frame_integrity = query(
        "WITH grouped AS (SELECT s.record_id,s.signal_name,COUNT(*) AS frames,"
        "COUNT(DISTINCT s.second_index) AS seconds,MIN(s.second_index) AS first_second,"
        "MAX(s.second_index) AS last_second,SUM(s.n_samples) AS observed_samples,"
        "r.n_samples AS expected_samples,CEILING(r.duration_seconds) AS expected_seconds,"
        "COUNT_IF(s.start_sample<>s.second_index*s.sampling_frequency_hz) AS bad_start,"
        "COUNT_IF(CARDINALITY(s.adc_values)<>s.n_samples "
        "OR CARDINALITY(s.values_mv)<>s.n_samples) AS bad_array "
        f"FROM {sample} s JOIN {record} r ON s.record_id=r.record_id "
        "GROUP BY 1,2,r.n_samples,r.duration_seconds) "
        "SELECT COUNT(*),COUNT_IF(seconds<>expected_seconds),"
        "COUNT_IF(first_second<>0),COUNT_IF(last_second<>expected_seconds-1),"
        "COUNT_IF(observed_samples<>expected_samples),SUM(bad_start),SUM(bad_array) "
        "FROM grouped"
    )[0]
    replay_summary = query(
        "WITH logical_seconds AS (SELECT record_id,second_index,MAX(n_deliveries) deliveries,"
        "COUNT(*) AS channel_rows FROM "
        f"{sample} GROUP BY 1,2) SELECT COUNT(*),SUM(deliveries),SUM(deliveries-1),"
        "COUNT_IF(deliveries>1),COUNT_IF(channel_rows<>12),MAX(deliveries) "
        "FROM logical_seconds"
    )[0]
    replay_distribution = query(
        "WITH logical_seconds AS (SELECT record_id,second_index,MAX(n_deliveries) deliveries "
        f"FROM {sample} GROUP BY 1,2) "
        "SELECT deliveries,COUNT(*) FROM logical_seconds GROUP BY 1 ORDER BY 1"
    )
    sample_versions = query(
        f"SELECT silver_contract_version,source_system,COUNT(*) FROM {sample} GROUP BY 1,2"
    )
    bronze_stream_relation = query(
        "SELECT table_type FROM lakehouse.information_schema.tables "
        "WHERE table_catalog='lakehouse' AND table_schema='bronze' "
        "AND table_name='stream__tpehg_signal'"
    )

    channel_names = tuple(str(row[0]) for row in channel_coverage)
    streamed_ids = {str(row[0]) for row in streamed_records}
    checks = {
        "record_count_and_label": (
            int(record_totals[0]) == EXPECTED_RECORDS
            and int(record_totals[1]) == EXPECTED_RECORDS
            and int(record_totals[2]) == 38
            and int(record_totals[3]) == 262
        ),
        "stream_coverage": (
            int(record_totals[4]) == 3
            and int(record_totals[5]) == 3
            and int(record_totals[6]) == 5_287
            and streamed_ids == {"tpehg1007", "tpehg1137", "tpehg546"}
        ),
        "sample_payload": (
            int(sample_totals[0]) == EXPECTED_SAMPLES
            and int(sample_totals[1]) == 3
            and int(sample_totals[2]) == 12
            and int(sample_totals[3]) == 0
            and int(sample_totals[4]) == 1_764
            and float(sample_totals[5]) == SAMPLES_PER_SECOND
            and float(sample_totals[6]) == SAMPLES_PER_SECOND
            and int(sample_totals[10]) == SAMPLES_PER_SECOND
            and int(sample_totals[11]) == 1_268_880
            and int(sample_totals[12]) == 0
            and int(sample_totals[13]) == 0
            and int(sample_totals[14]) == 0
            and int(sample_totals[15]) == 9_720
        ),
        "source_channel_set": channel_names == EXPECTED_CHANNELS,
        "frame_order_and_completeness": tuple(int(value) for value in frame_integrity)
        == (36, 0, 0, 0, 0, 0, 0),
        "replay_deduplication_provenance": tuple(int(value) for value in replay_summary)
        == (5_287, 21_148, 15_861, 5_287, 0, 4)
        and replay_distribution == [(4, 5_287)],
        "contract_and_source": sample_versions
        == [("0.3.0", "physionet_tpehg_stream", EXPECTED_SAMPLES)],
    }
    if not all(checks.values()):
        raise RuntimeError(
            "Pinned Silver TPEHG profile differs from reviewed data: "
            f"checks={checks}, record_totals={record_totals}, sample_totals={sample_totals}, "
            f"frame_integrity={frame_integrity}, replay_summary={replay_summary}"
        )
    return {
        "record_totals": record_totals,
        "expected_sample_point_total": record_totals[15],
        "record_stream_status": record_status,
        "record_label_distribution": label_distribution,
        "clinical_unknown_field_counts": clinical_missingness,
        "streamed_record_details": streamed_records,
        "sample_totals": sample_totals,
        "channel_coverage": channel_coverage,
        "frame_integrity_by_record_channel": frame_integrity,
        "replay_delivery_summary": replay_summary,
        "replay_delivery_distribution": replay_distribution,
        "sample_source_profile": sample_versions,
        "replay_payload_conflict_assessment": {
            "status": "not_assessable",
            "bronze_stream_relation_available": bool(bronze_stream_relation),
            "reason": (
                "The active Trino catalog has no bronze.stream__tpehg_signal table. "
                "Silver retains the selected first delivery, replay_session and n_deliveries, "
                "but discarded payload variants cannot be compared."
            ),
        },
        "checks": checks,
    }


def _run_dbt(schema: str, evidence_dir: Path, project_dir: Path) -> dict[str, Any]:
    dbt = shutil.which("dbt") or "/opt/dbt-venv/bin/dbt"
    target_path = evidence_dir / "dbt" / "target"
    target_path.mkdir(parents=True, exist_ok=False)
    vars_json = json.dumps(
        {
            "tpehg_signal_enabled": True,
            "tpehg_signal_schema": schema,
            "tpehg_signal_silver_namespace": SILVER_NAMESPACE,
            "tpehg_signal_package_sha256": PACKAGE_SHA256,
            "tpehg_signal_snapshots": SNAPSHOTS,
            "infant_mortality_enabled": True,
            "infant_mortality_schema": "gold_test_infant_mortality_030_03",
            "infant_mortality_silver_namespace": "silver_030",
            "infant_mortality_foundation_schema": "gold_test_history_2021_2024_030_01",
            "infant_mortality_snapshots": {
                "infant_outcome": 4894865713247272759,
                "foundation_fact": 1590019405525355981,
            },
        },
        separators=(",", ":"),
    )
    command = [
        dbt,
        "build",
        "--project-dir",
        str(project_dir),
        "--profiles-dir",
        str(project_dir),
        "--select",
        "tag:tpehg_signal",
        "--threads",
        "1",
        "--target-path",
        str(target_path),
        "--vars",
        vars_json,
    ]
    result = subprocess.run(
        command, cwd=project_dir, check=False, capture_output=True, text=True, timeout=1800
    )
    stdout_path = evidence_dir / "dbt-build.stdout.log"
    stderr_path = evidence_dir / "dbt-build.stderr.log"
    stdout_path.write_text(result.stdout, encoding="utf-8")
    stderr_path.write_text(result.stderr, encoding="utf-8")
    return {
        "command": command,
        "returncode": result.returncode,
        "stdout": str(stdout_path),
        "stderr": str(stderr_path),
        "run_results": str(target_path / "run_results.json"),
    }


def _source_mismatch_count(query: Query, schema: str, table: str) -> int:
    columns = RECORD_COLUMNS if table == "signal_record" else SAMPLE_COLUMNS
    predicates = " OR ".join(
        f"f.{_quote(name)} IS DISTINCT FROM s.{_quote(name)}" for name, _ in columns
    )
    fact_table = f"{_quote(schema)}.{_quote('fact_' + table)}"
    source = f"{SOURCE_RELATIONS[table]} FOR VERSION AS OF {SNAPSHOTS[table]}"
    if table == "signal_record":
        join = "f.record_id=s.record_id"
        key_missing = "f.record_id IS NULL OR s.record_id IS NULL"
    else:
        join = (
            "f.record_id=s.record_id AND f.second_index=s.second_index "
            "AND f.signal_name=s.signal_name"
        )
        key_missing = (
            "f.record_id IS NULL OR s.record_id IS NULL "
            "OR f.second_index IS NULL OR s.second_index IS NULL "
            "OR f.signal_name IS NULL OR s.signal_name IS NULL"
        )
    return int(
        query(
            f"SELECT COUNT(*) FROM {fact_table} f FULL OUTER JOIN {source} s ON {join} "
            f"WHERE {key_missing} OR {predicates}"
        )[0][0]
    )


def _validate_window_aggregates(query: Query, schema: str) -> int:
    sample = f"{SOURCE_RELATIONS['signal_sample']} FOR VERSION AS OF {SNAPSHOTS['signal_sample']}"
    record = f"{SOURCE_RELATIONS['signal_record']} FOR VERSION AS OF {SNAPSHOTS['signal_record']}"
    return int(
        query(
            "WITH expanded AS (SELECT s.record_id,s.signal_name,s.second_index,"
            "CAST(FLOOR(s.second_index/60.0) AS BIGINT) AS window_index,v.value_mv "
            f"FROM {sample} s JOIN {record} r ON s.record_id=r.record_id "
            "CROSS JOIN UNNEST(s.values_mv) AS v(value_mv) "
            "WHERE r.is_stream_complete AND NOT s.in_filter_transient), "
            "expected AS (SELECT record_id,signal_name,window_index*60 AS window_start_second,"
            "COUNT(DISTINCT second_index) AS observed_second_count,COUNT(value_mv) AS sample_count,"
            "MIN(value_mv) AS sample_min_mv,MAX(value_mv) AS sample_max_mv,"
            "AVG(value_mv) AS sample_mean_mv,STDDEV_POP(value_mv) AS sample_stddev_pop_mv "
            "FROM expanded GROUP BY 1,2,3 HAVING COUNT(DISTINCT second_index)=60 "
            "AND COUNT(value_mv)=1200), "
            f"actual AS (SELECT record_id,signal_name,window_start_second,"
            f"observed_second_count,signal_sample_count AS sample_count,sample_min_mv,"
            f"sample_max_mv,sample_mean_mv,sample_stddev_pop_mv "
            f"FROM {_quote(schema)}.mart_signal_window_summary) "
            "SELECT COUNT(*) FROM expected e FULL OUTER JOIN actual a "
            "ON e.record_id=a.record_id AND e.signal_name=a.signal_name "
            "AND e.window_start_second=a.window_start_second "
            "WHERE e.record_id IS NULL OR a.record_id IS NULL "
            "OR e.observed_second_count IS DISTINCT FROM a.observed_second_count "
            "OR e.sample_count IS DISTINCT FROM a.sample_count "
            "OR ABS(e.sample_min_mv-a.sample_min_mv)>1e-12 "
            "OR ABS(e.sample_max_mv-a.sample_max_mv)>1e-12 "
            "OR ABS(e.sample_mean_mv-a.sample_mean_mv)>1e-12 "
            "OR ABS(e.sample_stddev_pop_mv-a.sample_stddev_pop_mv)>1e-12"
        )[0][0]
    )


def _run_acceptance(query: Query, schema: str, inputs: dict[str, Any]) -> dict[str, Any]:
    exact_record_mismatches = _source_mismatch_count(query, schema, "signal_record")
    exact_sample_mismatches = _source_mismatch_count(query, schema, "signal_sample")
    record_fact = query(
        f"SELECT COUNT(*),COUNT(DISTINCT record_id),COUNT_IF(source_relation IS DISTINCT FROM "
        "'lakehouse.silver_030.signal_record'),COUNT_IF(source_snapshot_id IS DISTINCT FROM "
        f"{SNAPSHOTS['signal_record']}),COUNT_IF(silver_contract_version IS DISTINCT FROM "
        "'0.3.0'),COUNT_IF(is_safe_for_public_serving) "
        f"FROM {_quote(schema)}.fact_signal_record"
    )[0]
    sample_fact = query(
        f"SELECT COUNT(*),COUNT(DISTINCT sample_frame_key),"
        "COUNT_IF(source_relation IS DISTINCT FROM 'lakehouse.silver_030.signal_sample'),"
        f"COUNT_IF(source_snapshot_id IS DISTINCT FROM {SNAPSHOTS['signal_sample']}),"
        "COUNT_IF(silver_contract_version IS DISTINCT FROM '0.3.0'),"
        "COUNT_IF(is_safe_for_public_serving),"
        f"COUNT_IF(CARDINALITY(adc_values)<>n_samples OR CARDINALITY(values_mv)<>n_samples "
        f"OR CARDINALITY(FILTER(values_mv,v->v IS NULL))>0 OR n_deliveries<1 "
        f"OR start_sample<>second_index*sampling_frequency_hz) + "
        f"COUNT_IF(channel_key IS DISTINCT FROM TO_HEX(SHA256(TO_UTF8(CONCAT_WS("
        f"'|','physionet_tpehg_stream',signal_name)))) OR sample_frame_key IS DISTINCT FROM "
        f"TO_HEX(SHA256(TO_UTF8(CONCAT_WS('|',record_id,CAST(second_index AS VARCHAR),"
        f"signal_name))))) "
        f"FROM {_quote(schema)}.fact_signal_sample"
    )[0]
    duplicate_sample_keys = query(
        f"SELECT COUNT(*) FROM (SELECT record_id,second_index,signal_name "
        f"FROM {_quote(schema)}.fact_signal_sample GROUP BY 1,2,3 HAVING COUNT(*)<>1)"
    )[0][0]
    expected_channels = query(
        "SELECT DISTINCT signal_name,is_filtered,sampling_frequency_hz,"
        "TO_HEX(SHA256(TO_UTF8(CONCAT_WS('|','physionet_tpehg_stream',signal_name)))) "
        f"FROM {SOURCE_RELATIONS['signal_sample']} "
        f"FOR VERSION AS OF {SNAPSHOTS['signal_sample']} ORDER BY 1"
    )
    expected_channel_metadata = []
    for name, filtered, frequency, channel_key in expected_channels:
        metadata = channel_metadata(str(name), bool(filtered), float(frequency))
        expected_channel_metadata.append(
            (
                channel_key,
                metadata["signal_name"],
                metadata["channel_number"],
                metadata["channel_label"],
                metadata["electrode_pair"],
                metadata["is_filtered"],
                metadata["filter_specification"],
                metadata["sampling_frequency_hz"],
                metadata["raw_unit"],
                metadata["physical_unit"],
                "0.3.0",
                "lakehouse.silver_030.signal_sample",
                SNAPSHOTS["signal_sample"],
                False,
            )
        )
    actual_channels = query(
        f"SELECT channel_key,signal_name,channel_number,channel_label,electrode_pair,is_filtered,"
        f"filter_specification,sampling_frequency_hz,raw_unit,physical_unit,"
        f"silver_contract_version,source_relation,source_snapshot_id,"
        f"is_safe_for_public_serving FROM {_quote(schema)}.dim_signal_channel ORDER BY signal_name"
    )
    channel_mismatches = int(actual_channels != expected_channel_metadata)
    dimension_joins = query(
        f"SELECT COUNT(*),COUNT_IF(r.record_id IS NULL),COUNT_IF(c.channel_key IS NULL),"
        f"COUNT_IF(c.signal_name IS DISTINCT FROM s.signal_name),"
        f"COUNT_IF(s.is_safe_for_public_serving) "
        f"FROM {_quote(schema)}.fact_signal_sample s "
        f"LEFT JOIN {_quote(schema)}.fact_signal_record r ON s.record_id=r.record_id "
        f"LEFT JOIN {_quote(schema)}.dim_signal_channel c ON s.channel_key=c.channel_key"
    )[0]
    lineage_mismatches = query(
        f"SELECT "
        f"(SELECT COUNT(*) FROM {_quote(schema)}.dim_signal_channel "
        f"WHERE source_relation<>'lakehouse.silver_030.signal_sample' "
        f"OR source_snapshot_id<>{SNAPSHOTS['signal_sample']} "
        f"OR silver_contract_version<>'0.3.0') + "
        f"(SELECT COUNT(*) FROM {_quote(schema)}.mart_signal_record_profile "
        f"WHERE record_source_relation<>'lakehouse.silver_030.signal_record' "
        f"OR record_source_snapshot_id<>{SNAPSHOTS['signal_record']} "
        f"OR sample_source_relation<>'lakehouse.silver_030.signal_sample' "
        f"OR sample_source_snapshot_id<>{SNAPSHOTS['signal_sample']} "
        f"OR silver_contract_version<>'0.3.0') + "
        f"(SELECT COUNT(*) FROM {_quote(schema)}.mart_signal_quality_coverage "
        f"WHERE record_source_relation<>'lakehouse.silver_030.signal_record' "
        f"OR record_source_snapshot_id<>{SNAPSHOTS['signal_record']} "
        f"OR sample_source_relation<>'lakehouse.silver_030.signal_sample' "
        f"OR sample_source_snapshot_id<>{SNAPSHOTS['signal_sample']} "
        f"OR silver_contract_version<>'0.3.0') + "
        f"(SELECT COUNT(*) FROM {_quote(schema)}.mart_signal_window_summary "
        f"WHERE record_source_relation<>'lakehouse.silver_030.signal_record' "
        f"OR record_source_snapshot_id<>{SNAPSHOTS['signal_record']} "
        f"OR sample_source_relation<>'lakehouse.silver_030.signal_sample' "
        f"OR sample_source_snapshot_id<>{SNAPSHOTS['signal_sample']} "
        f"OR silver_contract_version<>'0.3.0')"
    )[0][0]
    record_profile = query(
        f"SELECT COUNT(*),COUNT_IF(stream_coverage_status='complete'),"
        f"COUNT_IF(stream_coverage_status='not_streamed'),"
        f"COUNT_IF(stream_coverage_status='partial'),SUM(expected_sample_points),"
        f"SUM(observed_sample_points),SUM(n_duplicate_replay_deliveries),"
        f"SUM(duplicated_logical_second_count),MAX(max_deliveries_per_second),"
        f"SUM(clinical_unknown_field_count),"
        f"COUNT_IF(is_safe_for_public_serving) "
        f"FROM {_quote(schema)}.mart_signal_record_profile"
    )[0]
    quality_profile = query(
        f"SELECT COUNT(*),COUNT_IF(quality_status='complete'),"
        f"COUNT_IF(quality_status='not_streamed'),"
        f"COUNT_IF(quality_status='partial_or_irregular'),SUM(observed_frame_count),"
        f"SUM(observed_sample_points),SUM(filter_transient_frame_count),"
        f"SUM(null_physical_value_count),SUM(array_length_mismatch_count),"
        f"COUNT_IF(is_safe_for_public_serving) "
        f"FROM {_quote(schema)}.mart_signal_quality_coverage"
    )[0]
    window_checks = query(
        f"SELECT COUNT(*),COUNT(DISTINCT window_key),"
        f"COUNT_IF(window_duration_seconds<>60 OR observed_second_count<>60 "
        f"OR signal_sample_count<>1200 OR window_start_second%60<>0 "
        f"OR window_end_second-window_start_second<>60 "
        f"OR sample_min_mv>sample_mean_mv OR sample_mean_mv>sample_max_mv "
        f"OR sample_stddev_pop_mv<0 OR is_safe_for_public_serving) "
        f"FROM {_quote(schema)}.mart_signal_window_summary"
    )[0]
    filtered_transient_windows = query(
        f"SELECT COUNT(*) FROM {_quote(schema)}.mart_signal_window_summary w "
        f"JOIN {_quote(schema)}.fact_signal_sample s ON w.record_id=s.record_id "
        f"AND w.signal_name=s.signal_name "
        "AND s.second_index>=w.window_start_second AND s.second_index<w.window_end_second "
        "WHERE s.in_filter_transient"
    )[0][0]
    window_aggregate_mismatches = _validate_window_aggregates(query, schema)

    expected_record_count = inputs["signal_record"]["row_count"]
    expected_sample_count = inputs["signal_sample"]["row_count"]
    failures = {
        "record_fact": (
            exact_record_mismatches != 0
            or tuple(record_fact[:5]) != (expected_record_count, expected_record_count, 0, 0, 0)
            or record_fact[5] != 0
        ),
        "sample_fact": (
            exact_sample_mismatches != 0
            or tuple(sample_fact[:6])
            != (
                expected_sample_count,
                expected_sample_count,
                0,
                0,
                0,
                0,
            )
            or sample_fact[6] != 0
            or sample_fact[6] != 0
            or duplicate_sample_keys != 0
        ),
        "channel_dimension": channel_mismatches != 0
        or len(actual_channels) != len(EXPECTED_CHANNELS),
        "dimension_relationships": (tuple(dimension_joins) != (expected_sample_count, 0, 0, 0, 0)),
        "fully_qualified_lineage": int(lineage_mismatches) != 0,
        "record_profile": (
            int(record_profile[0]) != 300
            or int(record_profile[1]) != 3
            or int(record_profile[2]) != 297
            or int(record_profile[3]) != 0
            or int(record_profile[4])
            != int(inputs["source_profile"]["expected_sample_point_total"])
            or int(record_profile[5]) != 1_268_880
            or int(record_profile[6]) != 15_861
            or int(record_profile[7]) != 5_287
            or int(record_profile[8]) != 4
            or int(record_profile[9])
            != sum(
                int(value) for value in inputs["source_profile"]["clinical_unknown_field_counts"]
            )
            or int(record_profile[10]) != 0
        ),
        "quality_coverage": tuple(int(value) for value in quality_profile)
        != (3_600, 36, 3_564, 0, expected_sample_count, 1_268_880, 9_720, 0, 0, 0),
        "window_summary": (
            int(window_checks[0]) == 0
            or window_checks[0] != window_checks[1]
            or window_checks[2] != 0
            or filtered_transient_windows != 0
            or window_aggregate_mismatches != 0
        ),
    }
    if any(failures.values()):
        raise RuntimeError(
            "TPEHG Gold acceptance failed: "
            f"failures={failures}, record_fact={record_fact}, sample_fact={sample_fact}, "
            f"dimension_joins={dimension_joins}, lineage_mismatches={lineage_mismatches}, "
            f"record_profile={record_profile}, "
            f"quality_profile={quality_profile}, window_checks={window_checks}, "
            f"window_aggregate_mismatches={window_aggregate_mismatches}"
        )

    rows = {
        table: query(f"SELECT COUNT(*) FROM {_quote(schema)}.{_quote(table)}")[0][0]
        for table in PRODUCTS
    }
    snapshots = {
        table: query(
            f"SELECT snapshot_id FROM {_quote(schema)}.{_quote(table + '$refs')} WHERE name='main'"
        )[0][0]
        for table in PRODUCTS
    }
    return {
        "exact_record_source_mismatches": exact_record_mismatches,
        "exact_sample_source_mismatches": exact_sample_mismatches,
        "fact_record_checks": record_fact,
        "fact_sample_checks": sample_fact,
        "duplicate_sample_key_groups": duplicate_sample_keys,
        "channel_dimension_mismatches": channel_mismatches,
        "channel_dimension_rows": len(actual_channels),
        "fact_dimension_relationship_checks": dimension_joins,
        "fully_qualified_lineage_mismatches": lineage_mismatches,
        "record_profile_checks": record_profile,
        "quality_coverage_checks": quality_profile,
        "window_summary_checks": window_checks,
        "filtered_transient_windows": filtered_transient_windows,
        "window_aggregate_mismatches": window_aggregate_mismatches,
        "table_rows": rows,
        "candidate_snapshots": snapshots,
        "published": False,
        "is_safe_for_public_serving": False,
    }


def _implementation_files(repository_root: Path) -> list[Path]:
    dbt = repository_root / "transform" / "dbt"
    return [
        dbt / "macros" / "gold_tpehg_signal.sql",
        *sorted((dbt / "models" / "gold" / "tpehg_signal").glob("*")),
        *sorted((dbt / "tests" / "gold_tpehg").glob("*.sql")),
        repository_root / "transform" / "jobs" / "gold_tpehg_signal.py",
        repository_root / "tests" / "unit" / "test_gold_tpehg_signal.py",
    ]


def main() -> None:
    from trino.dbapi import connect

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schema", required=True)
    parser.add_argument("--evidence-dir", required=True, type=Path)
    parser.add_argument("--code-commit", required=True)
    parser.add_argument("--validate-existing", type=Path)
    args = parser.parse_args()
    validate_candidate_schema(args.schema)
    validate_code_commit(args.code_commit)
    if args.evidence_dir.exists():
        raise FileExistsError(f"Evidence directory already exists: {args.evidence_dir}")
    args.evidence_dir.mkdir(parents=True, exist_ok=False)
    start_clock = time.monotonic()
    repository_root = Path(__file__).resolve().parents[2]
    project_dir = Path(os.environ.get("DBT_PROJECT_DIR", repository_root / "transform" / "dbt"))
    code_files = _implementation_files(repository_root)
    manifest: dict[str, Any] = {
        "phase": "6F",
        "state": "candidate_unvalidated",
        "started_at_utc": datetime.now(UTC).isoformat(),
        "schema": args.schema,
        "products": list(PRODUCTS),
        "silver_namespace": SILVER_NAMESPACE,
        "silver_package_sha256": PACKAGE_SHA256,
        "silver_snapshots": SNAPSHOTS,
        "silver_relations": SOURCE_RELATIONS,
        "code_commit": args.code_commit,
        "implementation_files": {
            str(path.relative_to(repository_root)): _sha256_file(path) for path in code_files
        },
        "publication_created": False,
        "published": False,
        "is_safe_for_public_serving": False,
        "threads": 1,
        "validation_only": args.validate_existing is not None,
    }
    (args.evidence_dir / "inputs.json").write_text(
        json.dumps(manifest, indent=2, default=_json_default), encoding="utf-8"
    )
    connection = connect(
        host=os.environ.get("TRINO_HOST", "trino"),
        port=int(os.environ.get("TRINO_PORT", "8080")),
        user="gold_tpehg_signal",
        catalog="lakehouse",
        schema=SILVER_NAMESPACE,
    )

    def query(sql: str) -> list[tuple[Any, ...]]:
        return [tuple(row) for row in connection.cursor().execute(sql).fetchall()]

    try:
        manifest["inputs"] = {
            table: _capture_input(query, table) for table in ("signal_record", "signal_sample")
        }
        manifest["source_profile"] = _source_profile(query)
        if args.validate_existing is not None:
            original = json.loads(
                (args.validate_existing / "failure.json").read_text(encoding="utf-8")
            )
            if (
                original.get("schema") != args.schema
                or original.get("code_commit") != args.code_commit
                or original.get("dbt_build", {}).get("returncode") != 0
                or not original.get("existing_heads_before")
            ):
                raise ValueError("Existing build evidence does not match a completed candidate")
            original_dbt_files = {
                path: digest
                for path, digest in original.get("implementation_files", {}).items()
                if path.startswith("transform/dbt/")
            }
            current_dbt_files = {
                path: digest
                for path, digest in manifest["implementation_files"].items()
                if path.startswith("transform/dbt/")
            }
            if current_dbt_files != original_dbt_files:
                raise ValueError(
                    "dbt model or test code changed; validate with a new create-only candidate"
                )
            for name, captured in manifest["inputs"].items():
                prior = original.get("inputs", {}).get(name, {})
                if any(
                    captured.get(key) != prior.get(key)
                    for key in ("snapshot_id", "row_count", "schema_sha256")
                ):
                    raise RuntimeError(f"Pinned Silver input differs from completed build: {name}")
            results_path = Path(original["dbt_build"]["run_results"])
            results = json.loads(results_path.read_text(encoding="utf-8"))
            manifest["dbt_summary"] = validate_completed_dbt_build(results)
            manifest["build_evidence"] = str(args.validate_existing)
            manifest["initial_runner_failure"] = original.get("failure")
            heads_before = _capture_heads(query)
            candidate_before = {
                relation: snapshot
                for relation, snapshot in heads_before.items()
                if relation.startswith(f"{args.schema}.")
            }
            preserved_before = {
                relation: snapshot
                for relation, snapshot in heads_before.items()
                if not relation.startswith(f"{args.schema}.")
            }
            if preserved_before != original["existing_heads_before"]:
                raise RuntimeError("Pre-existing Silver/Gold heads differ from build baseline")
            expected_candidate = {f"{args.schema}.{table}" for table in PRODUCTS}
            if set(candidate_before) != expected_candidate:
                raise RuntimeError("Existing candidate table set is incomplete")
            acceptance = _run_acceptance(
                query,
                args.schema,
                {**manifest["inputs"], "source_profile": manifest["source_profile"]},
            )
            heads_after = _capture_heads(query)
            candidate_after = {
                relation: snapshot
                for relation, snapshot in heads_after.items()
                if relation.startswith(f"{args.schema}.")
            }
            preserved_after = {
                relation: snapshot
                for relation, snapshot in heads_after.items()
                if not relation.startswith(f"{args.schema}.")
            }
            if candidate_after != candidate_before or preserved_after != preserved_before:
                raise RuntimeError("Iceberg heads changed during read-only validation")
            silver_heads_after = {
                table: query(
                    f"SELECT snapshot_id FROM {_quote(SILVER_NAMESPACE)}."
                    f"{_quote(table + '$refs')} WHERE name='main'"
                )[0][0]
                for table in SNAPSHOTS
            }
            if silver_heads_after != SNAPSHOTS:
                raise RuntimeError(f"Pinned Silver heads changed: {silver_heads_after}")
            manifest.update(
                {
                    "state": "candidate_validated_not_published",
                    "completed_at_utc": datetime.now(UTC).isoformat(),
                    "elapsed_seconds": round(time.monotonic() - start_clock, 3),
                    "acceptance": acceptance,
                    "candidate_heads_before": candidate_before,
                    "candidate_heads_after": candidate_after,
                    "existing_heads_before": preserved_before,
                    "existing_heads_after": preserved_after,
                    "silver_heads_after": silver_heads_after,
                    "preservation": {
                        "existing_head_count": len(preserved_after),
                        "mismatches": 0,
                        "unchanged": True,
                    },
                    "publication_created": False,
                    "published": False,
                    "is_safe_for_public_serving": False,
                }
            )
            (args.evidence_dir / "acceptance.json").write_text(
                json.dumps(manifest, indent=2, default=_json_default), encoding="utf-8"
            )
            print(
                json.dumps(
                    {
                        "state": manifest["state"],
                        "schema": args.schema,
                        "table_rows": acceptance["table_rows"],
                        "candidate_snapshots": acceptance["candidate_snapshots"],
                        "preserved_heads": len(preserved_after),
                        "elapsed_seconds": manifest["elapsed_seconds"],
                        "evidence": str(args.evidence_dir),
                        "validation_only": True,
                    },
                    default=_json_default,
                ),
                flush=True,
            )
            return

        existing_schema = query(
            "SELECT COUNT(*) FROM lakehouse.information_schema.schemata "
            f"WHERE schema_name='{args.schema}'"
        )[0][0]
        if existing_schema:
            raise RuntimeError(
                f"Candidate schema already exists; choose a fresh namespace: {args.schema}"
            )
        heads_before = _capture_heads(query)
        manifest["existing_heads_before"] = heads_before
        manifest["target_schema_existed_before"] = False
        (args.evidence_dir / "inputs.json").write_text(
            json.dumps(manifest, indent=2, default=_json_default), encoding="utf-8"
        )

        dbt_build = _run_dbt(args.schema, args.evidence_dir, project_dir)
        manifest["dbt_build"] = dbt_build
        if dbt_build["returncode"] != 0:
            raise RuntimeError(
                f"dbt build exited {dbt_build['returncode']}; logs={dbt_build['stdout']},"
                f"{dbt_build['stderr']}"
            )
        results = json.loads(Path(dbt_build["run_results"]).read_text(encoding="utf-8"))
        manifest["dbt_summary"] = validate_completed_dbt_build(results)

        acceptance = _run_acceptance(
            query,
            args.schema,
            {**manifest["inputs"], "source_profile": manifest["source_profile"]},
        )
        heads_after = _capture_heads(query)
        candidate_heads = {
            relation: snapshot
            for relation, snapshot in heads_after.items()
            if relation.startswith(f"{args.schema}.")
        }
        preserved_after = {
            relation: snapshot
            for relation, snapshot in heads_after.items()
            if not relation.startswith(f"{args.schema}.")
        }
        expected_candidate = {f"{args.schema}.{table}" for table in PRODUCTS}
        if set(candidate_heads) != expected_candidate:
            raise RuntimeError(
                f"Candidate table set differs: expected={expected_candidate}, "
                f"actual={set(candidate_heads)}"
            )
        if preserved_after != heads_before:
            raise RuntimeError("Pre-existing Silver/Gold Iceberg heads changed")
        silver_heads_after = {
            table: query(
                f"SELECT snapshot_id FROM {_quote(SILVER_NAMESPACE)}."
                f"{_quote(table + '$refs')} WHERE name='main'"
            )[0][0]
            for table in SNAPSHOTS
        }
        if silver_heads_after != SNAPSHOTS:
            raise RuntimeError(f"Pinned Silver heads changed during build: {silver_heads_after}")

        manifest.update(
            {
                "state": "candidate_validated_not_published",
                "completed_at_utc": datetime.now(UTC).isoformat(),
                "elapsed_seconds": round(time.monotonic() - start_clock, 3),
                "acceptance": acceptance,
                "candidate_heads_after": candidate_heads,
                "existing_heads_after": preserved_after,
                "silver_heads_after": silver_heads_after,
                "preservation": {
                    "existing_head_count": len(preserved_after),
                    "mismatches": 0,
                    "unchanged": True,
                },
            }
        )
        (args.evidence_dir / "acceptance.json").write_text(
            json.dumps(manifest, indent=2, default=_json_default), encoding="utf-8"
        )
        print(
            json.dumps(
                {
                    "state": manifest["state"],
                    "schema": args.schema,
                    "table_rows": acceptance["table_rows"],
                    "candidate_snapshots": acceptance["candidate_snapshots"],
                    "preserved_heads": len(preserved_after),
                    "elapsed_seconds": manifest["elapsed_seconds"],
                    "evidence": str(args.evidence_dir),
                },
                default=_json_default,
            ),
            flush=True,
        )
    except Exception as error:
        manifest.update(
            {
                "state": "failed",
                "failure": f"{type(error).__name__}: {error}",
                "elapsed_seconds": round(time.monotonic() - start_clock, 3),
            }
        )
        (args.evidence_dir / "failure.json").write_text(
            json.dumps(manifest, indent=2, default=_json_default), encoding="utf-8"
        )
        raise
    finally:
        connection.close()


if __name__ == "__main__":
    main()
