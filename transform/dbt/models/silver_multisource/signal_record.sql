{#- silver.signal_record: one row per PhysioNet TPEHG recording (300), with the PTB label,
    recording time and the clinical fields of the header (docs/silver/multisource.md,
    contract 0.3.0 section 5.8). Source token 'None' -> NULL with status unknown.
    A selected research sample (38/300 preterm): never used to estimate a PTB rate. -#}
{{ config(materialized='table') }}

{%- set yes_no = [
    ('hypertension', 'hypertension'),
    ('diabetes', 'diabetes'),
    ('bleeding_first_trimester', 'bleeding_first_trimester'),
    ('bleeding_second_trimester', 'bleeding_second_trimester'),
    ('smoker', 'smoker'),
] -%}
{%- set numbers = [
    ('mother_age_years', 'age'),
    ('parity', 'parity'),
    ('prior_abortions', 'abortions'),
    ('mother_weight_kg', 'weight'),
] %}

WITH rec AS (
    SELECT *
    FROM {{ source('bronze', 'physionet__tpehg_records') }}
    WHERE _source_version = {{ latest_source_version('physionet__tpehg_records') }}
),

streamed AS (
    SELECT
        record_id,
        count(DISTINCT second_index) AS streamed_seconds
    FROM {{ ref('signal_sample') }}
    GROUP BY record_id
)

SELECT
    trim(r.record_name) AS record_id,
    'physionet_tpehg' AS source_system,
    'SVN' AS country_iso3,
    -- gestation at birth: header rounds weeks+days/7 to one decimal (36.6 = 36 w 4 d)
    try_cast(trim(r.gestation) AS DOUBLE) AS gestational_age_at_birth_weeks,
    try_cast(trim(r.gestation) AS DOUBLE) < 37 AS is_preterm,
    'unknown' AS ga_method,
    try_cast(trim(r.rectime) AS DOUBLE) AS gestational_age_at_recording_weeks,
    IF(try_cast(trim(r.rectime) AS DOUBLE) < 26, 'early', 'late') AS recording_group,
    {%- for name, col in numbers %}
        try_cast(nullif(trim(r.{{ col }}), 'None') AS DOUBLE) AS {{ name }},
        CASE
            WHEN r.{{ col }} IS NULL OR trim(r.{{ col }}) IN ('', 'None') THEN 'unknown'
            WHEN try_cast(trim(r.{{ col }}) AS DOUBLE) IS NULL THEN 'invalid'
            ELSE 'valid'
        END AS {{ name }}_status,
    {%- endfor %}
    {%- for name, col in yes_no %}
        CASE lower(trim(r.{{ col }})) WHEN 'yes' THEN TRUE WHEN 'no' THEN FALSE END AS {{ name }},
        CASE
            WHEN r.{{ col }} IS NULL OR trim(r.{{ col }}) IN ('', 'None') THEN 'unknown'
            WHEN lower(trim(r.{{ col }})) IN ('yes', 'no') THEN 'valid'
            ELSE 'invalid'
        END AS {{ name }}_status,
    {%- endfor %}
    nullif(trim(r.placental_position), 'None') AS placental_position,
    CASE lower(trim(r.funneling)) WHEN 'positive' THEN TRUE WHEN 'negative' THEN FALSE END
        AS cervical_funneling,
    try_cast(trim(r.n_signals) AS INTEGER) AS n_signals,
    try_cast(trim(r.sampling_frequency) AS DOUBLE) AS sampling_frequency_hz,
    try_cast(trim(r.n_samples) AS INTEGER) AS n_samples,
    try_cast(trim(r.n_samples) AS DOUBLE) / try_cast(trim(r.sampling_frequency) AS DOUBLE)
        AS duration_seconds,
    trim(r.dat_file) AS dat_file,
    trim(r.dat_sha256) AS dat_sha256,
    coalesce(s.streamed_seconds, 0) AS streamed_seconds,
    coalesce(
        s.streamed_seconds = CAST(ceiling(
            try_cast(trim(r.n_samples) AS DOUBLE) / try_cast(trim(r.sampling_frequency) AS DOUBLE)
        ) AS BIGINT),
        FALSE
    ) AS is_stream_complete,
    r._source_version,
    r._source_file,
    r._batch_id,
    '{{ var("silver_contract_version") }}' AS silver_contract_version,
    CAST(current_timestamp AS TIMESTAMP(6) WITH TIME ZONE) AS _silver_loaded_at
FROM rec AS r
LEFT JOIN streamed AS s ON trim(r.record_name) = s.record_id
