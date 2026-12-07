{#- Every evaluated gate in sim__gate_metrics must reach 100 % recall and 100 % precision
    against the controlled ground-truth manifest. -#}
SELECT
    rule_id,
    scope,
    true_positives,
    false_positives,
    false_negatives,
    recall_pct,
    precision_pct
FROM {{ ref('sim__gate_metrics') }}
WHERE
    injected_positives = 0
    OR recall_pct < 100.0
    OR precision_pct < 100.0
