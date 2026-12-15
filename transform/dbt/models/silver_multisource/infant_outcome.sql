{#- silver.infant_outcome: one row per linked infant death record of NCHS Linked Birth/Infant
    Death (numerator files, period 2023 and 2024, US + territories PR/GU).
    docs/silver/multisource.md, contract 0.3.0 section 5.7.

    Not UNIONed with birth_event: the Linked denominator file is the same births as Natality
    (docs/handoff.md trap 2). Infant mortality = sum(sample_weight) here / births in
    silver.birth_event of the same year and cohort. RECWT is a period weight only.
    Column names differ from Natality (BRTHWGT, not DBWT): mapped explicitly. -#}
{{ config(materialized='table') }}

{%- set kinds = [('us', 'nchs__linked_num_us'), ('territories', 'nchs__linked_num_territories')] %}
{#- The territory file has 18 more columns (ADDENDUM geography): select the shared ones. -#}
{%- set cols = [
    'restatus', 'dob_yy', 'dob_mm', 'oegest_comb', 'brthwgt', 'bwtimp', 'sex', 'dplural',
    'dod_yy', 'dod_mm', 'agedx', 'ucod', 'ucodr130', 'recwt', 'co_seqnum', 'co_yod',
    '_source_version', '_source_file', '_batch_id', 'data_year',
] %}

WITH raw AS (
    {%- for kind, tbl in kinds %}
        SELECT
            '{{ kind }}' AS source_file_kind,
            to_hex({{ nchs_row_sha256(source('bronze', tbl), 'n') }}) AS source_row_hash,
            {% if kind == 'territories' %}n.ostate{% else %}CAST(NULL AS VARCHAR) AS ostate{% endif %},
            {%- for c in cols %}
                n.{{ c }}{% if not loop.last %},{% endif %}
            {%- endfor %}
        FROM {{ source('bronze', tbl) }} AS n
        {%- if not loop.last %}
            UNION ALL
        {%- endif %}
    {%- endfor %}
),

keyed AS (
    SELECT
        r.*,
        row_number() OVER (
            PARTITION BY r.data_year, r.source_file_kind, r.source_row_hash
            ORDER BY r.source_row_hash
        ) AS dup_ordinal,
        count(*) OVER (
            PARTITION BY r.data_year, r.source_file_kind, r.source_row_hash
        ) > 1 AS is_exact_duplicate
    FROM raw AS r
),

decoded AS (
    SELECT
        to_hex(sha256(to_utf8(concat_ws(
            '|',
            'nchs_linked', k.source_file_kind, CAST(k.data_year AS VARCHAR), k._source_version,
            k.source_row_hash, CAST(k.dup_ordinal AS VARCHAR)
        )))) AS record_key,
        k.data_year,
        k.source_file_kind,
        IF(k.source_file_kind = 'us', 'US', 'TERRITORY') AS geo_scope,
        IF(k.source_file_kind = 'territories', nullif(trim(k.ostate), '')) AS territory_code,
        {{ nchs_code('k.restatus', ['1', '2', '3', '4']) }} AS residence_status,

        -- birth (from the linked birth certificate)
        try_cast(trim(k.dob_yy) AS INTEGER) AS birth_year,
        {{ nchs_int('k.dob_mm', 1, 12) }} AS birth_month,
        {{ nchs_int('k.oegest_comb', 17, 47, ['99']) }} AS gestational_age_weeks,
        {{ nchs_int_status('k.oegest_comb', 17, 47, ['99']) }} AS gestational_age_status,
        {{ nchs_int('k.brthwgt', 227, 8165, ['9999']) }} AS birth_weight_g,
        {{ nchs_int_status(
            'k.brthwgt', 227, 8165, ['9999'], imputed="trim(k.bwtimp) = '1'"
        ) }} AS birth_weight_status,
        {{ nchs_code('k.sex', ['M', 'F']) }} AS infant_sex,
        {{ nchs_int('k.dplural', 1, 5) }} AS plurality,

        -- death (from the linked death certificate)
        try_cast(trim(k.dod_yy) AS INTEGER) AS death_year,
        {{ nchs_int('k.dod_mm', 1, 12) }} AS death_month,
        {{ nchs_int('k.agedx', 0, 364) }} AS age_at_death_days,
        {{ nchs_int_status('k.agedx', 0, 364) }} AS age_at_death_status,
        nullif(trim(k.ucod), '') AS underlying_cause_icd10,
        nullif(trim(k.ucodr130), '') AS cause_recode_130,
        try_cast(trim(k.recwt) AS DOUBLE) AS sample_weight,
        nullif(trim(k.co_seqnum), '') AS cohort_seqnum,
        try_cast(trim(k.co_yod) AS INTEGER) AS cohort_death_year,

        trim(k.bwtimp) = '1' AS is_birth_weight_imputed,
        k.is_exact_duplicate,
        k._source_version,
        k._source_file,
        k._batch_id,
        k.source_row_hash
    FROM keyed AS k
)

SELECT
    d.record_key,
    d.data_year,
    d.source_file_kind,
    d.geo_scope,
    d.territory_code,
    d.residence_status,
    d.birth_year,
    d.birth_month,
    d.gestational_age_weeks,
    d.gestational_age_status,
    IF(d.gestational_age_weeks IS NOT NULL, 'obstetric_estimate', 'unknown') AS ga_method,
    d.gestational_age_weeks < 37 AS is_preterm,
    CASE
        WHEN d.gestational_age_weeks < 28 THEN 'extremely_preterm'
        WHEN d.gestational_age_weeks < 32 THEN 'very_preterm'
        WHEN d.gestational_age_weeks < 34 THEN 'moderate_preterm'
        WHEN d.gestational_age_weeks < 37 THEN 'late_preterm'
        WHEN d.gestational_age_weeks < 42 THEN 'term'
        WHEN d.gestational_age_weeks >= 42 THEN 'post_term'
    END AS gestational_age_category,
    d.birth_weight_g,
    d.birth_weight_status,
    -- BRTHWGT can be imputed by NCHS (BWTIMP = 1): only a non-imputed weight is "measured"
    IF(d.birth_weight_status = 'valid', 'measured', 'unknown') AS bw_method,
    d.birth_weight_g < 2500 AS is_lbw,
    d.birth_weight_g < 1500 AS is_vlbw,
    d.birth_weight_g < 1000 AS is_elbw,
    d.infant_sex,
    d.plurality,
    d.death_year,
    d.death_month,
    d.age_at_death_days,
    d.age_at_death_status,
    CASE
        WHEN d.age_at_death_days < 7 THEN 'early_neonatal'
        WHEN d.age_at_death_days < 28 THEN 'late_neonatal'
        WHEN d.age_at_death_days <= 364 THEN 'postneonatal'
    END AS age_at_death_group,
    d.age_at_death_days < 28 AS is_neonatal_death,
    d.underlying_cause_icd10,
    d.cause_recode_130,
    d.sample_weight,
    d.cohort_seqnum,
    d.cohort_death_year,
    d.geo_scope = 'US' AS in_us_total,
    coalesce(d.residence_status <> '4', TRUE) AS in_cohort_resident,
    filter(ARRAY[
        IF(d.is_birth_weight_imputed, 'bw_imputed'),
        IF(d.is_exact_duplicate, 'exact_duplicate_row')
    ], x -> x IS NOT NULL) AS quality_flags,
    'nchs_linked' AS source_system,
    d._source_version,
    d._source_file,
    d._batch_id,
    d.source_row_hash,
    '{{ var("silver_contract_version") }}' AS silver_contract_version,
    CAST(current_timestamp AS TIMESTAMP(6) WITH TIME ZONE) AS _silver_loaded_at
FROM decoded AS d
