{#- Verify G01/G02/D6 invariants on simulated tables:
    1. Row reconciliation: count(sim__birth_event) + count(DISTINCT excluded) = count(sim__stg_nchs)
    2. 1-1 key match between sim__birth_event and sim__maternal_factor
    3. Every D6 conflict winner in sim__birth_event matches the true 2021 birth_weight_g in
       silver.birth_event via origin_record_key. -#}
WITH row_reconcile AS (
    SELECT
        'g01_reconcile_mismatch' AS check_failed,
        (SELECT count(*) FROM {{ ref('sim__stg_nchs') }}) AS expected_n,
        (SELECT count(*) FROM {{ ref('sim__birth_event') }})
        + (
            SELECT count(DISTINCT record_key)
            FROM {{ ref('sim__quarantine') }}
            WHERE action = 'excluded'
        ) AS actual_n
),

key_match AS (
    SELECT
        'g02_maternal_key_mismatch' AS check_failed,
        (SELECT count(*) FROM {{ ref('sim__birth_event') }}) AS expected_n,
        (
            SELECT count(*)
            FROM {{ ref('sim__birth_event') }} AS b
            INNER JOIN {{ ref('sim__maternal_factor') }} AS m
                ON b.record_key = m.record_key
        ) AS actual_n
),

d6_origin_match AS (
    SELECT
        'd6_conflict_resolution_mismatch' AS check_failed,
        50 AS expected_n,
        count_if(s.birth_weight_g = o.origin_birth_weight_g) AS actual_n
    FROM {{ ref('sim__birth_event') }} AS s
    INNER JOIN {{ ref('sim__stg_nchs') }} AS o
        ON s.record_key = o.record_key
    WHERE contains(s.quality_flags, 'cross_source_conflict')
),

all_checks AS (
    SELECT * FROM row_reconcile
    UNION ALL
    SELECT * FROM key_match
    UNION ALL
    SELECT * FROM d6_origin_match
)

SELECT *
FROM all_checks
WHERE expected_n <> actual_n
