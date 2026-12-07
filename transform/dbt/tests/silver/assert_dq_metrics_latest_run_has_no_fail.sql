{#- The latest dq_metrics run must not contain a failed check (G10 today). -#}
WITH latest AS (
    SELECT max_by(run_id, measured_at) AS run_id
    FROM {{ ref('dq_metrics') }}
)

SELECT
    d.data_year,
    d.source_file_kind,
    d.variable,
    d.metric,
    d.metric_value,
    d.threshold
FROM {{ ref('dq_metrics') }} AS d
INNER JOIN latest AS l ON d.run_id = l.run_id
WHERE d.status = 'fail'
